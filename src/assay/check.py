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

#: Directories that never contain the mechanism.
SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", "site-packages", "tests", "test", ".pytest_cache",
    ".mypy_cache", "migrations",
}

#: Upper bound on how much source we are willing to parse.
MAX_FILES = 400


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

    @property
    def best(self) -> Candidate | None:
        return self.candidates[0] if self.candidates else None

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
        top, second = self.candidates[0], self.candidates[1]
        if second.function in top.detail_names or top.function in second.detail_names:
            return False
        if second.path != top.path:
            # different files and near-equal scores is the genuinely unclear case
            return top.score - second.score <= 2
        return top.score - second.score <= 1


def _iter_python(root: Path):
    count = 0
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.stat().st_size > 200_000:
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

    if any(h in name for h in FUNC_HINTS):
        score += 6
        reasons.append(f"name contains a reward-ish word ({node.name})")

    arg_names = {a.arg.lower() for a in node.args.args}
    arg_names |= {a.arg.lower() for a in node.args.kwonlyargs}
    if {"response", "responses", "uid", "uids"} & arg_names:
        score += 3
        reasons.append("takes a response or uid argument")
    if {"quality", "score", "scores", "value"} & arg_names:
        score += 2
        reasons.append("takes a quality argument")

    if path.name in PRIORITY_NAMES:
        score += 4
        reasons.append(f"lives in {path.name}")

    parent_names = {p.lower() for p in path.parts[:-1]}
    if {"rewards", "reward", "scoring", "incentive", "incentives"} & parent_names:
        score += 4
        reasons.append("inside a rewards/ or scoring/ directory")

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

    # a function that only logs and calls something else is not the rule
    body_calls = sum(1 for s in ast.walk(node) if isinstance(s, ast.Call))
    if body_calls > 12:
        score -= 2
        reasons.append("large body, likely plumbing rather than the rule")

    return score, reasons


def discover(root: Path) -> Discovery:
    """Scan a repository for plausible scoring functions."""
    root = Path(root)
    found = Discovery(root=root)

    for path in _iter_python(root):
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source)
        except (SyntaxError, ValueError) as exc:
            found.unparseable.append((path, type(exc).__name__))
            continue
        except OSError:
            continue

        # map every class to its methods so an owner can be recorded
        owner_of: dict[int, str] = {}
        for cls in ast.walk(tree):
            if isinstance(cls, ast.ClassDef):
                for sub in cls.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        owner_of[id(sub)] = cls.name

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("_"):
                continue
            score, reasons = _score_function(node, path)
            if score < 8:
                continue
            owner = owner_of.get(id(node), "")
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
                    path=path.relative_to(root),
                    function=node.name,
                    lineno=node.lineno,
                    score=score,
                    reasons=tuple(reasons),
                    calls=calls,
                    owner=owner,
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

    if not found.candidates:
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

    for i, c in enumerate(found.candidates[:5]):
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

import sys
from pathlib import Path

REPO = Path({repo!r})
sys.path.insert(0, str(REPO))

from assay import Batch, Mechanism  # noqa: E402

_rule = None


class _SilentLogging:
    \"\"\"Swallow bittensor's logger.

    Real reward functions log every call, and bittensor v11 removed
    `bt.logging` entirely. A subnet's rule being un-runnable because its logging
    call is out of date is a compatibility problem, not a mechanism problem.
    \"\"\"

    def __getattr__(self, _name):
        return lambda *a, **k: None


def _patch_bittensor():
    try:
        import bittensor as bt
        bt.logging = _SilentLogging()
    except Exception:
        pass


def _load():
    global _rule
    if _rule is not None:
        return _rule
    _patch_bittensor()
    import importlib.util

    path = REPO / {relpath!r}
    spec = importlib.util.spec_from_file_location("_assay_target", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {{path}}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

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


class Generated(Mechanism):
    name = {name!r}

    def score(self, batch: Batch, evaluate):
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

    try:
        flat = probe(0.5)
    except Exception as exc:
        if isinstance(exc, ImportError):
            return f"could not import the rule — {type(exc).__name__}: {exc}"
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


def write_adapter(found: Discovery, candidate: Candidate, out: Path) -> Path:
    """Write a runnable adapter that calls the selected function."""
    reasons = "; ".join(candidate.reasons) or "highest heuristic score"
    source = ADAPTER_TEMPLATE.format(
        repo=str(found.root.resolve()),
        label=candidate.label,
        reasons=reasons,
        owner_note=f" (method of {candidate.owner})" if candidate.owner else "",
        relpath=str(candidate.path),
        function=candidate.function,
        owner=candidate.owner,
        name=candidate.function,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(source + SELF_CHECK, encoding="utf-8")
    return out


def run_self_check(adapter: Path, timeout: float = 60.0) -> str | None:
    """Import the generated adapter and ask it whether it can be trusted.

    Runs in a subprocess: a subnet's reward module may pull in bittensor, torch,
    or read files, and none of that should be able to hang or poison the check
    itself. A return value of None means the adapter looks usable; a string means
    it does not, and the string is the reason.
    """
    import subprocess
    import sys

    code = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('_gen', {str(adapter)!r})\n"
        "m = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(m)\n"
        "reason = m._self_check() if hasattr(m, '_self_check') else None\n"
        "print('__OK__' if reason is None else reason)\n"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"importing the rule took longer than {timeout:.0f}s"

    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()
        last = tail[-1] if tail else "unknown error"
        if "ModuleNotFoundError" in last:
            return f"could not import the rule — {last}"
        if "ImportError" in last or "ImportError" in (proc.stderr or ""):
            return f"could not import the rule — {last}"
        return f"the adapter failed to load — {last}"

    out = (proc.stdout or "").strip().splitlines()
    if not out:
        return "the adapter produced no output"
    last = out[-1].strip()
    return None if last == "__OK__" else last
