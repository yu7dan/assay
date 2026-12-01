"""Point assay at a subnet repository and get a mechanism report.

The barrier to using this tool was writing an adapter first. That is a small
amount of work for someone who already knows their own mechanism is worth
testing, and an enormous amount for someone who is merely curious — which is
almost everyone. So this module removes it: give it a repository, it finds the
scoring code, generates an adapter that calls it, and runs the suite.

WHAT IT DOES, AND WHAT IT REFUSES TO DO
---------------------------------------

It reads Python source, locates the function that maps a miner's response to a
reward, and wraps that function. It does **not** execute a subnet's own code to
decide what to test — it imports exactly one function, in a child process, with
no network and a timeout.

That last part is a real constraint, not caution theatre. A subnet's reward
function imports bittensor, sometimes torch, and occasionally reads files. It
may not be importable at all in a clean environment. When that happens the
answer is a clear "could not reproduce this mechanism, here is why" — never a
fabricated score.

INFERENCE IS A GUESS, AND SAYS SO
---------------------------------

Finding "the reward function" in an arbitrary repository is heuristic. The
generator records which function it picked and why, and the report prints that
provenance, so a wrong guess is visible rather than silently authoritative. If
several candidates score similarly it says so rather than picking the first.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

#: Filenames that usually hold a subnet's scoring logic, most specific first.
PRIORITY_NAMES = (
    "reward.py",
    "rewards.py",
    "scoring.py",
    "score.py",
    "mechanism.py",
    "weights.py",
)

#: A function name is a stronger signal than a filename, so it outranks it.
FUNC_HINTS = ("reward", "score", "grade", "evaluate", "rank", "weight")

#: The payout vocabulary. "reward" and "weight" name the thing that decides who
#: gets paid; "score" also describes intermediates (a normaliser, a formatter, a
#: per-axis sub-score). On real repositories the payout word was the difference
#: between picking the mechanism and picking a helper two calls upstream.
PAYOUT_HINTS = ("reward", "weight", "incentive", "emission")

#: Verb prefixes that mark a step *inside* a scoring pipeline rather than the
#: thing that decides who gets paid. `normalize_scores()` divided by the sum and
#: outranked the whole chain it belongs to on SN8 — it is a rescaling, and any
#: verdict from wrapping it would describe the rescaling.
NORMALISER_PREFIXES = (
    "normalize", "normalise", "format", "rescale", "scale_", "sort",
    "filter", "dedupe", "serialize", "deserialize", "parse", "render",
    "to_", "convert",
)

#: Names a mapping key is likely to use when the mapping is uid -> weight.
UID_NAMES = {"uid", "uids", "uid_i", "miner", "miners", "hotkey", "hotkeys", "neuron"}

#: Directories that never contain the mechanism.
SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", "site-packages", "tests", "test", ".pytest_cache",
    ".mypy_cache", "migrations",
}

#: Upper bound on how much source we are willing to parse.
MAX_FILES = 400
#: a file bigger than this is not a reward rule, it is generated code or data
MAX_BYTES = 200_000


@dataclass(frozen=True, slots=True)
class Candidate:
    """One function that might be a subnet's scoring rule."""

    path: Path
    function: str
    lineno: int
    score: int
    reasons: tuple[str, ...]
    signature: str = ""
    #: other functions this one's body calls — used to spot wrappers
    calls: tuple[str, ...] = ()
    #: enclosing class, when the rule is a method (the common real-world shape)
    owner: str = ""
    #: True when the enclosing class subclasses assay's own Mechanism — the file
    #: is already an adapter and needs running, not wrapping
    assay_native: bool = False

    @property
    def detail_names(self) -> tuple[str, ...]:
        return self.calls

    @property
    def label(self) -> str:
        return f"{self.path}:{self.lineno} {self.function}()"


@dataclass(slots=True)
class Discovery:
    """What the scanner found, and what it could not decide."""

    root: Path
    candidates: list[Candidate] = field(default_factory=list)
    #: files that failed to parse; recorded rather than dropped
    unparseable: list[tuple[Path, str]] = field(default_factory=list)
    truncated: bool = False
    #: directory that ``candidate.path`` is relative to.  Equal to ``root`` for
    #: a directory scan; the named file's parent when a single file was given,
    #: so ``root / candidate.path`` would double the filename.
    base: Path | None = None

    @property
    def paths_root(self) -> Path:
        """Directory to put on ``sys.path`` / resolve ``candidate.path`` against."""
        return self.base or self.root

    def resolve(self, candidate: "Candidate") -> Path:
        """Absolute path of the file a candidate was found in."""
        return self.paths_root / candidate.path

    @property
    def best(self) -> Candidate | None:
        return self.candidates[0] if self.candidates else None

    @property
    def native(self) -> list[Candidate]:
        """Candidates that are already assay mechanisms, not subnet code.

        A directory of adapters is not a repository with one hidden rule in it,
        and it must not be reported as an ambiguous guess: there is nothing to
        infer.
        """
        return [c for c in self.candidates if c.assay_native]

    @property
    def ambiguous(self) -> bool:
        """True when the top two candidates are genuinely competing answers.

        The first version compared raw scores, so `reward()` at 15 and
        `get_rewards()` at 13 in the same file flagged as a coin flip. They are
        not competing: `get_rewards` is the batch wrapper that calls `reward`
        once per miner. A wrapper is detectable — its body mentions the other
        function's name — and a candidate that wraps the leader is a
        confirmation of the leader, not a rival to it.
        """
        if len(self.candidates) < 2:
            return False
        if self.native:
            # Several complete mechanisms in different files are not rival
            # answers to one question; they are separate adapters.
            return False
        top, second = self.candidates[0], self.candidates[1]
        if second.function in top.detail_names or top.function in second.detail_names:
            return False
        if second.path != top.path:
            # different files and near-equal scores is the genuinely unclear case
            return top.score - second.score <= 2
        return top.score - second.score <= 1


def _iter_python_single(path: Path):
    """The single-file form of `_iter_python`: same guard, no walk."""
    try:
        if path.suffix != ".py" or path.stat().st_size > MAX_BYTES:
            return
    except OSError:
        return
    yield path


#: Files assay itself writes into a repository. They are not the subnet's code,
#: and discovering one is discovering our own scaffold.
OWN_FILES = frozenset({"assay_adapter.py", "generated.py"})


def _iter_python(root: Path):
    count = 0
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name in OWN_FILES:
            continue
        if path.stat().st_size > MAX_BYTES:
            continue
        yield path
        count += 1
        if count >= MAX_FILES:
            return


def _score_function(node: ast.FunctionDef | ast.AsyncFunctionDef, path: Path) -> tuple[int, list[str]]:
    """How much does this function look like a reward rule?

    The signals are deliberately few and explainable. A scoring heuristic that
    cannot say why it chose something is not usable in a report.
    """
    score = 0
    reasons: list[str] = []
    name = node.name.lower()

    if name.startswith(NORMALISER_PREFIXES):
        score -= 8
        reasons.append(
            f"`{node.name}` names a transformation step, not the rule that "
            "decides weights"
        )

    if any(h in name for h in PAYOUT_HINTS):
        score += 7
        reasons.append(f"name names the payout ({node.name})")
    elif any(h in name for h in FUNC_HINTS):
        score += 5
        reasons.append(f"name contains a reward-ish word ({node.name})")

    arg_names = {a.arg.lower() for a in node.args.args}
    arg_names |= {a.arg.lower() for a in node.args.kwonlyargs}
    if {"response", "responses", "uid", "uids"} & arg_names:
        score += 3
        reasons.append("takes a response or uid argument")
    if {"quality", "score", "scores", "value"} & arg_names:
        score += 2
        reasons.append("takes a quality argument")
    if {"batch", "evaluate"} <= arg_names or {"batch", "evaluation"} <= arg_names:
        # assay's own interface. `assay check examples/real` used to find
        # nothing, because the shape the tool itself defines scored below the
        # cut-off.
        score += 6
        reasons.append("takes (batch, evaluate) — assay's own mechanism interface")

    if path.name in PRIORITY_NAMES:
        score += 4
        reasons.append(f"lives in {path.name}")

    parent_names = {p.lower() for p in path.parts[:-1]}
    if {"rewards", "reward", "scoring", "incentive", "incentives"} & parent_names:
        score += 4
        reasons.append("inside a rewards/ or scoring/ directory")

    # A vendored copy of the official template is boilerplate, not the mechanism.
    # PolarisCloudAI/polarisvalidator keeps `template/validator/reward.py` next to
    # its real logic in `neurons/utils/alpha_penalty.py`; without this penalty the
    # boilerplate won on filename alone and the real rule came fourth.
    if "template" in parent_names:
        score -= 6
        reasons.append("inside template/ — vendored boilerplate, not this subnet's rule")

    # A helper in utils/ computes one input to the reward, not the reward.
    if "utils" in parent_names or "util" in parent_names:
        score -= 3
        reasons.append("inside utils/ — a helper, not the aggregate rule")

    # returning a float is the shape of a single-response reward
    for sub in ast.walk(node):
        if isinstance(sub, ast.Return) and sub.value is not None:
            v = sub.value
            if isinstance(v, ast.Constant) and isinstance(v.value, (int, float)):
                score += 3
                reasons.append("returns a numeric constant")
                break
            if isinstance(v, ast.BinOp):
                score += 2
                reasons.append("returns a computed number")
                break

    if node.returns is not None:
        ret = ast.unparse(node.returns) if hasattr(ast, "unparse") else ""
        if ret in ("float", "int"):
            score += 3
            reasons.append(f"annotated to return {ret}")
        elif ret == "bool":
            # A reward is a magnitude. `should_set_weights() -> bool` was being
            # ranked joint-first on a real repository purely because it returned
            # something numeric-looking.
            score -= 6
            reasons.append("returns bool — a predicate, not a reward")
        elif ret in ("str", "None", "bytes", "NoneType"):
            # `format_score(value: float) -> str` in SN22 outranked the real
            # mechanism: it is named "score", lives in scoring.py, takes a
            # float. Only the return type says what it actually is.
            score -= 6
            reasons.append(f"annotated to return {ret} — a formatter, not a reward")
        elif _is_mapping_type(ret):
            score += 8
            reasons.append(f"annotated to return a uid→weight mapping ({ret})")

    # The mechanism decides who gets paid, so it emits the mapping. A body that
    # builds `{uid: weight}` is the strongest structural signal available.
    if _builds_uid_mapping(node):
        score += 9
        reasons.append("body builds a mapping keyed by uid")

    # a function that only logs and calls something else is not the rule
    calls = [s for s in ast.walk(node) if isinstance(s, ast.Call)]
    if len(calls) > 12:
        score -= 2
        reasons.append("large body, likely plumbing rather than the rule")

    returns_value = any(
        isinstance(s, ast.Return) and s.value is not None for s in ast.walk(node)
    )
    if not returns_value:
        emitted = {_call_name(c) for c in calls}
        if emitted & {"print", "info", "debug", "trace", "warning", "success"}:
            score -= 5
            reasons.append("only prints or logs — a rule returns a value")

    return score, reasons


def _call_name(call: ast.Call) -> str:
    fn = call.func
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return ""


def _is_mapping_type(annotation: str) -> bool:
    """True for `dict[...]`, `Mapping[int, float]`, bare `dict`, and friends."""
    head = annotation.split("[", 1)[0].strip()
    return head in ("dict", "Dict", "Mapping", "MutableMapping",
                    "defaultdict", "OrderedDict", "DefaultDict")


def _builds_uid_mapping(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """True when the body assembles a mapping keyed by a uid-ish name.

    Covers both the comprehension form (`{r.uid: w for ...}`) and the loop form
    (`weights[uid] = w`), which are how every real mechanism I have read emits
    its answer.
    """
    for sub in ast.walk(node):
        if isinstance(sub, ast.DictComp):
            key = sub.key
            if isinstance(key, ast.Name) and key.id.lower() in UID_NAMES:
                return True
            if isinstance(key, ast.Attribute) and key.attr.lower() in UID_NAMES:
                return True
        elif isinstance(sub, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
            for t in targets:
                if isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Name):
                    if t.slice.id.lower() in UID_NAMES:
                        return True
    return False


def discover(root: Path) -> Discovery:
    """Scan a repository — or one file — for plausible scoring functions.

    A single file is scanned exactly like a directory holding only that file.
    Naming one `rewards.py` is the most natural way to use this command, and
    answering it with "is not a directory" sent the reader to retype a path
    that was already correct.
    """
    root = Path(root)
    if root.is_file():
        base = root.parent
        paths = _iter_python_single(root)
    else:
        base = root
        paths = _iter_python(root)
    found = Discovery(root=root, base=base)

    for path in paths:
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source)
        except (SyntaxError, ValueError) as exc:
            found.unparseable.append((path, type(exc).__name__))
            continue
        except OSError:
            continue

        # map every class to its methods so an owner can be recorded, and note
        # which classes are assay mechanisms so the report can say "this is
        # already an adapter" instead of wrapping `Mechanism.score` in another
        # wrapper that would call it with a float.
        owner_of: dict[int, str] = {}
        assay_classes: set[str] = set()
        for cls in ast.walk(tree):
            if not isinstance(cls, ast.ClassDef):
                continue
            bases = {ast.unparse(b).split("[", 1)[0].split(".")[-1] for b in cls.bases}
            if "Mechanism" in bases:
                assay_classes.add(cls.name)
            for sub in cls.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    owner_of[id(sub)] = cls.name

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("_"):
                continue
            score, reasons = _score_function(node, path)
            owner = owner_of.get(id(node), "")
            native = owner in assay_classes
            if native:
                score += 3
                reasons = reasons + [f"{owner} subclasses assay's Mechanism"]
            if score < 8:
                continue
            if owner:
                reasons = reasons + [f"method of {owner}"]
            calls = tuple(
                sorted({
                    c.func.id
                    for c in ast.walk(node)
                    if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                })
            )
            found.candidates.append(
                Candidate(
                    path=path.relative_to(base),
                    function=node.name,
                    lineno=node.lineno,
                    score=score,
                    reasons=tuple(reasons),
                    calls=calls,
                    owner=owner,
                    assay_native=native,
                )
            )

    found.candidates.sort(key=lambda c: (-c.score, str(c.path), c.lineno))
    return found


def render_discovery(found: Discovery, *, color: bool = True) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    YELLOW = "\033[33m"
    RESET = "\033[0m"

    def paint(s: str, c: str) -> str:
        return f"{c}{s}{RESET}" if color else s

    lines = ["", f"  {paint('assay check', BOLD)}  ·  {found.root}", "  " + "─" * 76]

    native = found.native
    others = [c for c in found.candidates if not c.assay_native]
    if native:
        n = len(native)
        lines += [
            "",
            f"  {paint(f'Already {n} assay mechanism' + ('' if n == 1 else 's') + '.', BOLD)}",
            "",
            "  No inference needed — these files implement assay's own interface",
            "  and run as they are. Nothing to wrap, nothing to guess.",
            "",
        ]
        for c in native:
            lines.append(f"    {c.path}  ({c.owner or 'module-level'})")
        lines += ["", f"  {DIM}assay run <path>   runs one directly{RESET}", ""]
        if not others:
            return "\n".join(lines)
        lines += [
            f"  {DIM}The rest of the repository was scanned for a rule:{RESET}",
            "",
        ]

    if not others:
        lines += [
            "",
            f"  {paint('No scoring function found.', YELLOW)}",
            "",
            "  Nothing in this repository maps a miner's response to a reward in a",
            "  way this tool can reproduce. That can mean the mechanism is defined",
            "  elsewhere (an orchestrator, a service, a config file), or that the",
            "  reward is computed inline in a loop this scanner does not follow.",
            "",
            f"  {DIM}Parsed {MAX_FILES} files"
            + (f", {len(found.unparseable)} unparseable" if found.unparseable else "")
            + f".{RESET}",
            "",
        ]
        return "\n".join(lines)

    for i, c in enumerate(others[:5]):
        mark = "→" if i == 0 else " "
        score_colour = BOLD if i == 0 else DIM
        lines.append(
            f"  {mark} {paint(f'{c.score:>3}', score_colour)}  {c.label}"
        )
        if i == 0:
            for r in c.reasons[:4]:
                lines.append(f"        {DIM}· {r}{RESET}")

    if found.ambiguous:
        lines += [
            "",
            f"  {paint('Ambiguous.', YELLOW)} The top two candidates scored within 2 points;",
            "  picking one would be a guess dressed as a finding. Name the function",
            "  explicitly with --function if you know which one is the rule.",
        ]

    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# adapter generation
# ---------------------------------------------------------------------------

#: Appended to every generated adapter. A guard that refuses to be trusted when
#: the argument substitution above produced something degenerate: reporting "all
#: seven scenarios failed" for a rule that was simply called wrongly would be the
#: most misleading output this tool could produce.
ADAPTER_TEMPLATE = """\"\"\"Generated by `assay check`. Do not commit this file.

Source : {repo}
Rule   : {label}{owner_note}
Picked because: {reasons}

This wraps one function from the repository and nothing else. If that function
is not the rule you meant, pass --function to name the right one, or write an
adapter by hand — the interface is ten lines.
\"\"\"

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path({repo!r})


def _source_roots(repo: Path) -> list[Path]:
    \"\"\"Directories inside a monorepo that hold importable packages.

    A rule in `mcp_platform_services/common/app/...` may import `app.services.x`,
    which only resolves if `mcp_platform_services/common` is on sys.path. Adding
    the repository root alone is not enough for the layout most multi-service
    subnets actually use, and the resulting `ModuleNotFoundError: app` reads like
    a missing dependency when it is a missing path entry.
    \"\"\"
    roots: list[Path] = [repo]
    skip = {{".git", "node_modules", ".venv", "venv", "__pycache__", "build", "dist"}}
    try:
        for depth_dir in sorted(repo.glob("*/*")):
            if not depth_dir.is_dir() or depth_dir.name in skip:
                continue
            try:
                has_packages = any(
                    (child / "__init__.py").is_file()
                    for child in depth_dir.iterdir()
                    if child.is_dir() and child.name not in skip
                )
            except OSError:
                continue
            if has_packages:
                roots.append(depth_dir)
    except OSError:
        pass
    return roots


for _root in reversed(_source_roots(REPO)):
    sys.path.insert(0, str(_root))

from assay import Batch, Mechanism  # noqa: E402
from assay.stubs import STUBBED, load_module, silence_logging  # noqa: E402

_rule = None


# Importing the rule's module needs the subnet's dependencies, which this
# machine may not have (bittensor, torch, the subnet's own package tree).
# `assay.stubs` replaces a missing module with a placeholder that answers any
# attribute — and refuses arithmetic, so a rule that computes with it fails the
# self-check instead of producing a verdict about a stub.
STUB_IMPORTS = {stub_imports!r}


def _stubs_allowed() -> bool:
    \"\"\"Whether a missing dependency may be replaced by a placeholder.

    `ASSAY_STRICT=1` says an environment was built for this repository, so a
    module that is still missing is a fact about the repository and must be
    reported rather than papered over.
    \"\"\"
    return bool(STUB_IMPORTS) and os.environ.get("ASSAY_STRICT") != "1"


def _load():
    global _rule
    if _rule is not None:
        return _rule
    silence_logging()
    module = load_module(REPO / {relpath!r}, allow_stubs=_stubs_allowed())

    owner = {owner!r}
    if owner:
        # The rule is a method. Instantiate the class with no arguments — the
        # overwhelmingly common shape — and bind the method to that instance.
        cls = getattr(module, owner, None)
        if cls is None:
            raise ImportError(f"{{path}} has no class {{owner!r}}")
        fn = getattr(cls(), {function!r})
    else:
        fn = getattr(module, {function!r}, None)
    if fn is None:
        raise ImportError(f"{{path}} has no function {function!r}")
    _rule = fn
    return fn


#: How the scanned function wants to be called. `scalar` is a per-response
#: reward; `mapping` is the batch form that takes `{{uid: quality}}` and returns
#: one weight per uid; `pair:*` is the two-argument form — parallel identifiers
#: and parallel values — which is how most real subnets write it.
SHAPE = {shape!r}

#: Which position the identifiers sit in when SHAPE is a pair. Baked in at
#: generation time from the rule's own parameter names and annotations.
PAIR_ORDER = {pair_order!r}


class Generated(Mechanism):
    name = {name!r}

    def _scalar(self, batch: Batch, evaluate):
        rule = _load()
        out = {{}}
        for resp in batch.responses:
            if resp.is_empty:
                out[resp.uid] = 0.0
                continue
            quality = evaluate(resp)
            try:
                value = rule(quality)
            except TypeError:
                value = rule(quality, quality)
            except Exception:
                value = 0.0
            try:
                out[resp.uid] = float(value)
            except (TypeError, ValueError):
                out[resp.uid] = 0.0
        return out

    def _to_weights(self, produced, keys):
        \"\"\"Turn whatever the rule returned into {{uid: weight}}.\"\"\"
        out = {{int(k): 0.0 for k in keys}}
        if isinstance(produced, dict):
            for key, value in produced.items():
                try:
                    out[int(key)] = float(value)
                except (TypeError, ValueError):
                    continue
            return out
        if hasattr(produced, "tolist"):
            produced = produced.tolist()
        # `(uids, weights)` — bittensor's own emit format, which is what
        # `convert_weights_and_uids_for_emit` returns. A two-element tuple is
        # only read this way when both halves are sequences; a two-element
        # weight vector is a vector.
        if isinstance(produced, (list, tuple)) and len(produced) == 2:
            halves = [
                x.tolist() if hasattr(x, "tolist") else (list(x) if isinstance(x, (list, tuple)) else None)
                for x in produced
            ]
            if all(h is not None for h in halves) and len(halves[0]) == len(halves[1]):
                out = {{}}
                for key, value in zip(*halves):
                    try:
                        out[int(key)] = float(value)
                    except (TypeError, ValueError):
                        return {{}}
                return out
        if isinstance(produced, (list, tuple)):
            # a weight vector in the order the identifiers were handed over — the
            # shape of `weights[i]` for `hotkeys[i]`, which is how numpy-returning
            # subnet rules emit their answer
            for key, value in zip(list(keys), produced):
                try:
                    out[int(key)] = float(value)
                except (TypeError, ValueError):
                    continue
            return out
        raise TypeError(
            "the rule returned "
            f"{{type(produced).__name__}}, which is neither a uid-to-weight mapping "
            "nor a weight vector"
        )

    def _mapping(self, batch: Batch, evaluate):
        rule = _load()
        qualities = {{}}
        for resp in batch.responses:
            qualities[str(resp.uid)] = 0.0 if resp.is_empty else float(evaluate(resp))
        return self._to_weights(rule(qualities), list(qualities))

    def _pair(self, batch: Batch, evaluate):
        \"\"\"The two-argument form: parallel identifiers and parallel values.

        UIDs go over as strings because a rule keyed by hotkey does
        `{{hotkey: weight}}`, and a short unique string is a valid stand-in for a
        hotkey — the mapping back to a uid is positional, so nothing about the
        subnet is being invented. What is *not* invented matters more: this is
        only chosen when the rule's own signature says ids-then-values (or the
        reverse), never when an argument wants a nested, subnet-specific shape.
        \"\"\"
        rule = _load()
        ids = [str(resp.uid) for resp in batch.responses]
        values = {{
            str(resp.uid): 0.0 if resp.is_empty else float(evaluate(resp))
            for resp in batch.responses
        }}
        pairs = dict(zip(ids, (values[i] for i in ids)))
        if PAIR_ORDER == "ids,values":
            produced = rule(ids, pairs)
        else:
            produced = rule(pairs, ids)
        return self._to_weights(produced, ids)

    def score(self, batch: Batch, evaluate):
        if SHAPE == "mapping":
            return self._mapping(batch, evaluate)
        if SHAPE.startswith("pair:"):
            return self._pair(batch, evaluate)
        return self._scalar(batch, evaluate)


MECHANISM = Generated()
"""


SELF_CHECK = """

def _self_check():
    \"\"\"Return a reason this adapter cannot be trusted, or None.\"\"\"
    from assay.types import Batch, Response

    def probe(scale):
        # Four submissions, each with a *different* measured quality. The first
        # version gave every uid the same value, so "vary the input" varied
        # nothing and every rule looked constant.
        uids = (0, 1, 2, 3)
        responses = tuple(
            Response(uid=u, payload=f"probe-{u}".encode(), latency_ms=1.0, submitted_at_ns=0)
            for u in uids
        )
        batch = Batch(round_index=0, responses=responses, history=(),
                      registered_uids=frozenset(uids))
        qualities = {u: scale * (0.2 + 0.2 * i) for i, u in enumerate(uids)}
        return MECHANISM.score(batch, lambda r: qualities[r.uid])

    def signature() -> str:
        # A TypeError means the wrapper guessed the call wrong, and the useful
        # fact is what the rule actually wants. SN22's `weights_from_shares`
        # takes (hotkeys, shares) — a pair of subnet-specific structures no
        # generic wrapper can invent.
        try:
            import inspect

            fn = _load()
            return f" The rule is {inspect.signature(fn)}, and this wrapper "
        except Exception:
            return " "

    try:
        _load()
    except Exception as exc:
        # Loading is separated from calling so the two failures cannot be
        # reported with one sentence. A placeholder constructed at import time
        # is the module running, not the rule being mis-called.
        if isinstance(exc, ImportError):
            return f"could not import the rule — {type(exc).__name__}: {exc}"
        if isinstance(exc, TypeError) and "_Any" in str(exc):
            return (
                f"importing the rule ran module code that needs a stubbed "
                f"dependency: {exc} (stubbed: {', '.join(STUBBED)})"
            )
        return f"importing the rule raised {type(exc).__name__}: {exc}"

    try:
        flat = probe(0.5)
    except Exception as exc:
        if isinstance(exc, ImportError):
            return f"could not import the rule — {type(exc).__name__}: {exc}"
        if isinstance(exc, TypeError) and "_Any" in str(exc):
            # The module imported; the *rule's body* reached a placeholder only
            # when called. That is a dependency the scoring path needs, not an
            # argument mismatch, and it cannot be measured here.
            return (
                f"loading the rule worked, but scoring reached a stubbed "
                f"dependency: {exc} (stubbed: {', '.join(STUBBED)}) — the rule "
                f"needs it at call time"
            )
        if isinstance(exc, TypeError):
            hint = ""
            if STUBBED:
                # A TypeError is also what arithmetic on a placeholder looks
                # like. If a dependency was substituted, the reader has to be
                # told both possibilities or they will fix the wrong one.
                hint = (
                    " Stubbed on this machine: "
                    + ", ".join(STUBBED)
                    + " — arithmetic on a placeholder raises this same way."
                )
            return (
                f"calling the rule raised {type(exc).__name__}: {exc}."
                + signature()
                + "can supply one quality per response, one uid-to-quality "
                "mapping, or a pair of parallel (identifiers, values) — not "
                "whatever shape the rule expects." + hint
            )
        return f"calling the rule raised {type(exc).__name__}: {exc}"
    if not flat:
        return "the rule produced no weights"

    # A rule that ignores its input returns the same thing every time. That is
    # the signature of `reward(query, response)` being fed the same value twice,
    # and it is indistinguishable from a mechanism that pays nobody.
    #
    # One probe is not enough to see this: `reward(quality) -> quality` also
    # returns a single value for a single submission, which is why the first
    # version of this guard rejected perfectly good adapters.
    if len({round(v, 6) for v in flat.values()}) == 1:
        try:
            varied = probe(0.9)
        except Exception as exc:
            return f"calling the rule raised {type(exc).__name__}: {exc}"
        if len({round(v, 6) for v in varied.values()}) == 1:
            return (
                "the rule returned a constant regardless of input, which means it "
                "most likely compares two arguments this adapter had to pass the "
                "same value twice"
            )
    return None
"""


#: Vocabulary for deciding which of two parallel arguments is the identifier and
#: which is the measured value. `weights_from_shares(hotkeys, shares)` and
#: `get_weights(uids, scores)` are the same shape spelled two ways, and the only
#: thing that distinguishes the two positions is what the subnet called them.
_ID_ROLES = frozenset(
    {"uid", "id", "idx", "index", "hotkey", "key", "axon", "miner", "name", "node", "neuron"}
)
_VALUE_ROLES = frozenset(
    {
        "score", "reward", "quality", "share", "weight", "value", "response",
        "metric", "pred", "prediction", "vote", "expiry", "rating",
    }
)


def _role_from_name(name: str) -> str | None:
    token = name.lower().strip("_")
    if token.endswith("s"):
        token = token[:-1]
    if token in _ID_ROLES:
        return "ids"
    if token in _VALUE_ROLES:
        return "values"
    return None


def _argument_role(arg: ast.arg, node: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    """What this argument holds: the batch's identifiers, or one value each?

    Returns None when the argument is neither — a nested mapping, a scalar, a
    tracker object — because a pair wrapper that guessed wrong would hand a real
    rule invented data and then report a verdict about its own invention.
    """
    if arg.annotation is not None:
        rendered = ast.unparse(arg.annotation) if hasattr(ast, "unparse") else ""
        mapping_depth = sum(
            rendered.count(word) for word in ("dict", "Dict", "Mapping")
        )
        if mapping_depth >= 2:  # {pool: {uid: share}} — subnet-specific, not ours
            return None
        if mapping_depth == 1 or _is_mapping_type(rendered):
            return "values"
        if "str" in rendered:
            return "ids"
        if any(word in rendered for word in ("float", "int", "ndarray", "Tensor")):
            # list[float] is one value per submission; list[int] is ambiguous
            # between uids and counts, so the name gets the final say.
            named = _role_from_name(arg.arg)
            if named is not None:
                return named
            return "values" if "float" in rendered else None

    named = _role_from_name(arg.arg)
    if named is not None:
        return named

    # No annotation, no telling name: does the body read this argument as a
    # mapping? `for uid, value in scores.items()` says values; nothing says ids.
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and sub.attr in ("items", "values", "keys"):
            if isinstance(sub.value, ast.Name) and sub.value.id == arg.arg:
                return "values"
    return None


def _pair_order(
    positional: list[ast.arg], node: ast.FunctionDef | ast.AsyncFunctionDef
) -> str | None:
    """`"ids,values"` / `"values,ids"` for a two-argument rule, else None."""
    if len(positional) != 2:
        return None
    first, second = (_argument_role(a, node) for a in positional)
    if first == "ids" and second == "values":
        return "ids,values"
    if first == "values" and second == "ids":
        return "values,ids"
    return None


def _find_def(candidate: Candidate, root: Path) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """The AST node for the scanned function, matched by name *and* line."""
    path = root / candidate.path
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == candidate.function and node.lineno == candidate.lineno:
                return node
    return None


def _mapping_depth(rendered: str) -> int:
    """How deeply a mapping annotation nests: 1 for `dict[str, float]`."""
    return sum(rendered.count(word) for word in ("dict", "Dict", "Mapping"))


def _call_shape(candidate: Candidate, root: Path) -> str:
    """Does this function want one quality, or the whole batch?

    `weights_from_shares(hotkeys, shares)` on SN22 imported fine and then died on
    `TypeError: object of type 'float' has no len()` — the wrapper handed it one
    quality, and the rule iterates a mapping. Nothing was wrong with the rule;
    the call was the wrong shape. Same file, same mechanism, two different
    wrappers needed, so the wrapper is chosen by the signature.

    `scaffold` is the fourth answer, and the honest one for the shape most real
    subnets use: three or more arguments whose parameters *are* the data model
    (`get_rewards(label, responses, uids, axons, trackers)` on SN60x,
    `compute_hotkey_weights(qualifiers, t_burn, top_hotkey)` on ORO). A wrapper
    would have to invent four of those five, so it refuses up front and writes a
    file to edit instead.
    """
    target = _find_def(candidate, root)
    if target is None:
        return "scalar"

    positional = list(target.args.args)
    if positional and positional[0].arg in ("self", "cls"):
        positional = positional[1:]

    if len(positional) >= 3:
        return "scaffold"

    order = _pair_order(positional, target)
    if order is not None:
        return f"pair:{order}"

    # `{pool: {hotkey: share}}` is not something a generic wrapper can fill: the
    # outer key is a task URL or a pool id, and no Batch names one.
    for arg in positional:
        if arg.annotation is not None:
            rendered = ast.unparse(arg.annotation) if hasattr(ast, "unparse") else ""
            if _mapping_depth(rendered) >= 2:
                return "scaffold"
            if _is_mapping_type(rendered):
                return "mapping"

    # no annotation: does the body iterate the first argument as a mapping?
    if positional:
        name = positional[0].arg
        for sub in ast.walk(target):
            if isinstance(sub, ast.Attribute) and sub.attr in ("items", "values", "keys"):
                if isinstance(sub.value, ast.Name) and sub.value.id == name:
                    return "mapping"
    return "scalar"


def write_adapter(
    found: Discovery, candidate: Candidate, out: Path, stub_imports: bool = True
) -> Path:
    """Write a runnable adapter that calls the selected function."""
    from .scaffold import scaffold_source

    reasons = "; ".join(candidate.reasons) or "highest heuristic score"
    shape = _call_shape(candidate, found.paths_root)
    if shape == "scaffold":
        # Nothing to wrap: the rule's arguments are the subnet's data model.
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(scaffold_source(found, candidate), encoding="utf-8")
        return out
    source = ADAPTER_TEMPLATE.format(
        repo=str(found.paths_root.resolve()),
        label=candidate.label,
        reasons=reasons,
        owner_note=f" (method of {candidate.owner})" if candidate.owner else "",
        relpath=str(candidate.path),
        function=candidate.function,
        owner=candidate.owner,
        name=candidate.function,
        stub_imports=bool(stub_imports),
        shape=shape,
        pair_order=shape.split(":", 1)[1] if shape.startswith("pair:") else None,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(source + SELF_CHECK, encoding="utf-8")
    return out


def _attempt(
    adapter: Path,
    *,
    timeout: float,
    env_dir: Path | None,
    strict: bool,
) -> tuple[bool, str, list[str], str | None]:
    """One import attempt. Returns (ok, reason, stubbed, missing_module)."""
    import json
    import os
    import re
    import subprocess
    import sys

    from . import env as envmod

    code = (
        "import importlib.util, sys, json\n"
        f"spec = importlib.util.spec_from_file_location('_gen', {str(adapter)!r})\n"
        "m = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(m)\n"
        "reason = m._self_check() if hasattr(m, '_self_check') else None\n"
        "print('__STUBS__' + json.dumps(sorted(getattr(m, 'STUBBED', []))))\n"
        "print('__OK__' if reason is None else reason)\n"
    )

    env = dict(os.environ)
    env.pop("ASSAY_STRICT", None)
    if strict:
        env["ASSAY_STRICT"] = "1"
    if env_dir is not None:
        # The repository's own site-packages, plus whichever interpreter runs
        # assay — the adapter imports `assay.mechanism`, and assay has no
        # runtime dependencies, so this is the only wiring it needs.
        here = str(Path(__file__).resolve().parent.parent)
        combined = envmod.pythonpath(env_dir, here)
        if env.get("PYTHONPATH"):
            combined = combined + os.pathsep + env["PYTHONPATH"]
        env["PYTHONPATH"] = combined

    python = str(envmod.interpreter(env_dir)) if env_dir is not None else sys.executable

    try:
        proc = subprocess.run(
            [python, "-c", code], capture_output=True, text=True, timeout=timeout, env=env
        )
    except subprocess.TimeoutExpired:
        return False, f"importing the rule took longer than {timeout:.0f}s", [], None

    stubbed: list[str] = []
    for line in (proc.stdout or "").splitlines():
        if line.startswith("__STUBS__"):
            try:
                stubbed = [str(x) for x in json.loads(line[len("__STUBS__"):])]
            except Exception:
                stubbed = []
            break

    if proc.returncode != 0:
        stderr = proc.stderr or ""
        tail = stderr.strip().splitlines()
        last = tail[-1] if tail else "unknown error"
        missing = None
        match = re.search(r"No module named '([^']+)'", stderr)
        if match:
            missing = match.group(1).split(".")[0]

        # A compiled extension that cannot find its shared library is a different
        # failure from a Python package that is not installed, and it deserves a
        # different sentence: pip cannot fix it, and the missing file is the whole
        # diagnosis. SN1's validator hit this through bittensor's dependency on
        # Homebrew's openssl, which is not a fact about the subnet's rule.
        native = re.search(r"'([^']+\.(?:dylib|so)(?:\.[0-9]+)*)'", stderr)
        if native is None and "cannot open shared object" in stderr:
            native = re.search(r"([\w./-]+\.so[\w.]*)", stderr)
        if native is not None:
            return (
                False,
                f"a native library the rule needs is missing — {native.group(1)}",
                stubbed,
                None,
            )

        if "ModuleNotFoundError" in stderr or "ImportError" in stderr:
            return False, f"could not import the rule — {last}", stubbed, missing
        return False, f"the adapter failed to load — {last}", stubbed, missing

    out = [
        line.strip()
        for line in (proc.stdout or "").splitlines()
        if not line.startswith("__STUBS__")
    ]
    if not out:
        return False, "the adapter produced no output", stubbed, None
    last = out[-1]
    return (last == "__OK__"), ("" if last == "__OK__" else last), stubbed, None


#: A compiled extension failing to find its shared library. The path arrives in
#: several shapes — ctypes' "tried:", a linker's "cannot open shared object" —
#: and it can surface either as an exception or as a reason the adapter's own
#: self-check returns, so the classification happens on the final text.
_NATIVE_LIB = re.compile(r"'([^']+\.(?:dylib|so)(?:\.[0-9]+)*)'")
_NATIVE_FALLBACK = re.compile(r"([\w./-]+\.so[\w.]*)")


def classify(reason: str) -> str:
    """Rewrite an import failure into the sentence that tells the reader what to do.

    Three failures look alike in a stack trace and have three different remedies:
    a Python package that is not installed (pip), a package the repository does
    not declare (the repository), and a shared library the operating system is
    missing (neither). A refusal that does not distinguish them sends the reader
    to fix the wrong thing.
    """
    match = _NATIVE_LIB.search(reason or "")
    if match is None and "cannot open shared object" in (reason or ""):
        match = _NATIVE_FALLBACK.search(reason or "")
    if match is not None:
        return f"a native library the rule needs is missing — {match.group(1)}"
    return reason


def run_self_check(
    adapter: Path,
    timeout: float = 60.0,
    *,
    env_dir: Path | None = None,
    fallback: bool = True,
) -> tuple[str | None, list[str]]:
    """Import the generated adapter and ask it whether it can be trusted.

    Runs in a subprocess: a subnet's reward module may pull in bittensor, torch,
    or read files, and none of that should be able to hang or poison the check
    itself. The first element of the return value is None when the adapter looks
    usable, or the reason it does not. The second is the list of modules that had
    to be replaced by placeholders to get the rule to import at all: a verdict
    produced through those placeholders describes the rule without them, and the
    caller is expected to say so.

    When `env_dir` is given, the first attempt is strict — nothing stubbed,
    because an environment was built on the promise that nothing needed to be.
    Only if a module is still missing does it fall back to placeholders, and the
    second element then names what was stubbed, so the caller can say that the
    environment was incomplete rather than imply the rule was read cleanly.
    """
    if env_dir is not None:
        ok, reason, stubbed, missing = _attempt(
            adapter, timeout=timeout, env_dir=env_dir, strict=True
        )
        if not missing:
            return (None if ok else classify(reason)), stubbed
        if not fallback:
            return classify(reason), stubbed
        # Still missing something the requirements did not declare. A stubbed
        # verdict is weaker than a real one, but stronger than a refusal — and
        # `stubbed` travels with it so the caller can label it.

    ok, reason, stubbed, _missing = _attempt(
        adapter, timeout=timeout, env_dir=env_dir, strict=False
    )
    return (None if ok else classify(reason)), stubbed
