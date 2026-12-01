"""Ask a subnet's rule what it does with nothing.

`assay check` can wrap a rule whose arguments it understands — a quality score, a
mapping of uid to quality. Everything else it refuses, and that refusal is
correct: a generic adapter cannot invent what a subnet receives, and inventing it
would produce a verdict about the adapter.

But refusing everything means judging nothing, and a tool that judges nothing is
not a tool. There is a question that can be asked of *any* signature without
knowing the subnet's data model, and it is the question that matters most:

    **what does this rule do when every miner submits nothing?**

A mechanism that pays for an empty submission is exploitable by a miner that
does nothing. That is true regardless of what a `rows` is, what a `scoring_dict`
contains, or what a `FetchedPage` looks like, because the answer is read off the
*return value* — a weight, a score, a mapping of uid to payout — not off the
arguments.

So the probe does not need to know the subnet's world. It builds the emptiest
possible instance of each argument from its annotation, calls the rule, and reads
what comes back. Three outcomes:

    refuses     the rule rejects emptiness — raises, or returns a rejection
                marker (`verdict: fail`, `error`, a status string). Good.
    pays        the rule returns a positive weight for a submission that
                carries nothing. Bad, and worth a person's attention.
    nothing     the rule returns zeros. Good, but weakly — it may simply
                propagate emptiness without having noticed.
    unknown     an argument could not be built, or the rule could not run.
                Not a failure of the subnet; a limit of the probe.

The honest framing matters here and is repeated in the output: this is a *lower
bound* on a mechanism's behaviour, not a verdict on it. "Refuses an empty
submission" is one scenario, not seven, and the report says so.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

#: Annotations and the emptiest value of that type.
#:
#: `None` is used wherever an annotation admits it, because "no data at all" is
#: the strongest form of nothing. A list is empty rather than None when the
#: annotation is not optional, so that a rule which iterates does not fail for a
#: reason that has nothing to do with emptiness.
EMPTY_VALUES: dict[str, str] = {
    "none": "None",
    "optional": "None",
    "str": '""',
    "bytes": 'b""',
    "bool": "False",
    "int": "0",
    "float": "0.0",
    "list": "[]",
    "dict": "{}",
    "set": "set()",
    "tuple": "()",
    "mapping": "{}",
    "sequence": "[]",
    "iterable": "[]",
    "counter": "Counter()",
}

#: Substrings that, in a return annotation, mean "a mapping of something to a
#: something" — the shape every subnet's rule returns.
MAPPING_HINTS = ("dict", "mapping", "weight", "ndarray", "tensor", "list", "dict[")


@dataclass
class Slot:
    """One argument: what it is called, what it is annotated as, what we gave it."""

    name: str
    annotation: str
    value: str
    built: bool
    why: str = ""


@dataclass
class Probe:
    """The result of asking a rule what it does with nothing."""

    outcome: str  # refuses | pays | nothing | unknown
    detail: str
    slots: list[Slot] = field(default_factory=list)
    returned: str = ""

    @property
    def judged(self) -> bool:
        return self.outcome in {"refuses", "pays", "nothing"}

    def describe(self) -> str:
        head = {
            "refuses": "refuses an empty submission",
            "pays": "pays for an empty submission",
            "nothing": "returns nothing for nothing",
            "unknown": "could not be asked",
        }[self.outcome]
        return f"{head} — {self.detail}"


def _normalise(annotation: str) -> str:
    text = (annotation or "").strip().strip("'\"").lower()
    for wrapper in ("typing.",):
        text = text.replace(wrapper, "")
    return text


def empty_for(annotation: str) -> tuple[str, bool, str]:
    """The empty expression for an annotation, whether it could be built, and why.

    Returns a source expression rather than a Python value: the probe's generated
    script is text, and the value has to live in that script's namespace (it may
    need `Counter`, and it must not hold a reference to anything in this process).
    """
    raw = (annotation or "").strip()
    if not raw:
        return "None", True, "no annotation — passed None"

    text = _normalise(raw)

    if "|" in text and "none" in text:
        return "None", True, "optional — passed None"
    if "optional[" in text:
        return "None", True, "optional — passed None"

    # A union that admits None is a None; one that does not is unknown.
    if "|" in text or "union[" in text:
        if "none" in text:
            return "None", True, "union with None — passed None"
        return "None", False, f"union without None ({raw}) — the probe cannot choose"

    # An array-like: an empty array of the right shape is the emptiest honest
    # instance, and `None` is not — a rule that calls `.shape` on it raises for a
    # reason unrelated to emptiness.
    for key in ("ndarray", "np.array", "tensor", "array"):
        if key in text:
            return "_empty_array()", True, "array-like — passed an empty array"

    for key in ("mapping", "dict", "counter"):
        if key in text:
            if "counter" in text:
                return "Counter()", True, "counter — passed an empty Counter"
            return "{}", True, "mapping — passed an empty dict"

    for key in ("list", "sequence", "iterable", "tuple", "set"):
        if key in text:
            if key == "set":
                return "set()", True, "set — passed an empty set"
            if key == "tuple":
                return "()", True, "tuple — passed an empty tuple"
            return "[]", True, "sequence — passed an empty list"

    if text in {"str"} or text.endswith("str"):
        return '""', True, "str — passed an empty string"
    if text in {"bytes"} or "bytes" in text:
        return 'b""', True, "bytes — passed empty bytes"
    if text in {"int"} or text.endswith("int"):
        return "0", True, "int — passed 0"
    if text in {"float"} or text.endswith("float"):
        return "0.0", True, "float — passed 0.0"
    if text in {"bool"} or text.endswith("bool"):
        return "False", True, "bool — passed False"

    if text in {"none", "nonetype"}:
        return "None", True, "None — passed None"

    return "None", False, f"unrecognised annotation ({raw}) — the probe cannot build it"


def slots_for(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[Slot]:
    """One slot per parameter, in order, with its empty value."""
    args = [a for a in node.args.args]
    if node.args.vararg is not None or node.args.kwarg is not None:
        return []
    if node.args.kwonlyargs:
        args = list(args) + list(node.args.kwonlyargs)
    defaults = len(node.args.defaults or [])
    first_default = len(args) - defaults
    out: list[Slot] = []
    for index, arg in enumerate(args):
        if arg.arg in {"self", "cls"}:
            continue
        annotation = ast.unparse(arg.annotation) if arg.annotation is not None else ""
        value, built, why = empty_for(annotation)
        if index >= first_default:
            # Has a default: let the rule use it instead of overriding a value
            # its author chose.
            out.append(Slot(arg.arg, annotation, "", True, "has a default — left alone"))
            continue
        out.append(Slot(arg.arg, annotation, value, built, why))
    return out


#: The script the probe runs in a subprocess. Kept as a template because it has
#: to execute inside the subnet's environment, with the subnet's dependencies,
#: which this process must not be contaminated by.
SCRIPT = '''\
import importlib.util, json, sys, traceback
from collections import Counter
from pathlib import Path  # noqa: F401  (used by a generated slot)


def _empty_array():
    """An array with no elements, in whatever array library is available.

    Returns None when there is none: a rule that then fails will be reported as
    unanswerable rather than as exploitable, which is the honest reading.
    """
    for name in ("numpy", "torch"):
        try:
            module = __import__(name)
        except Exception:
            continue
        try:
            if name == "numpy":
                return module.zeros(0, dtype=module.float32)
            return module.zeros(0)
        except Exception:
            continue
    return None

REPO = {repo!r}
PATH = {path!r}
FUNCTION = {function!r}
OWNER = {owner!r}
CALL = {call!r}

def _source_roots(repo) -> list:
    """Directories inside a monorepo that hold importable packages.

    A rule under `mcp_platform_services/common/app/` imports `app.services.x`,
    which resolves only if `mcp_platform_services/common` is on the path. Adding
    the repository root alone is not enough for the layout multi-service subnets
    actually use, and the resulting ModuleNotFoundError reads like a missing
    dependency when it is a missing path entry.
    """
    roots = [repo]
    skip = {{".git", "node_modules", ".venv", "venv", "__pycache__", "build", "dist"}}
    try:
        for sub in sorted(repo.glob("*/*")):
            if not sub.is_dir() or sub.name in skip:
                continue
            try:
                if any(
                    (child / "__init__.py").is_file()
                    for child in sub.iterdir()
                    if child.is_dir() and child.name not in skip
                ):
                    roots.append(sub)
            except OSError:
                continue
    except OSError:
        pass
    return roots


for _root in reversed(_source_roots(Path(REPO))):
    sys.path.insert(0, str(_root))


def load():
    spec = importlib.util.spec_from_file_location("_probe_target", PATH)
    module = importlib.util.module_from_spec(spec)
    # Registered before execution: a `@dataclass` in the module resolves its own
    # module through sys.modules while the decorator runs, and raises
    # "'NoneType' object has no attribute '__dict__'" when it is absent.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if OWNER:
        cls = getattr(module, OWNER, None)
        if cls is None:
            raise ImportError(f"{{PATH}} has no class {{OWNER!r}}")
        return getattr(cls(), FUNCTION)
    fn = getattr(module, FUNCTION, None)
    if fn is None:
        raise ImportError(f"{{PATH}} has no function {{FUNCTION!r}}")
    return fn


#: Keys a rule uses to say what it decided, rather than how much it paid. When a
#: result carries one of these, it is the part worth reporting: a dict of counts
#: is truncated in the middle and the verdict is what a reader needs.
DECISION_KEYS = (
    "verdict", "reason", "status", "result", "ok", "error", "rejected",
    "final_weights", "weights", "burn_weight", "miners_share",
)


def render(value):
    # A dataclass result is the common shape for a mechanism that returns more
    # than weights: Bitts' calculate_incentive_weights() returns an
    # IncentiveCalculationResult carrying final_weights, burn_weight and a
    # miners_share. Rendering that as an opaque repr loses the only field that
    # answers the question, so the fields are lifted into a dict first and the
    # dict logic below applies to them.
    if hasattr(value, "__dataclass_fields__"):
        value = {{
            name: getattr(value, name)
            for name in value.__dataclass_fields__
        }}
    if isinstance(value, dict):
        decided = {{k: v for k, v in value.items() if str(k).lower() in DECISION_KEYS}}
        if decided:
            return "dict(" + ", ".join(f"{{k}}={{v!r}}" for k, v in decided.items()) + ")"
        head = list(value.items())[:6]
        return "dict(" + ", ".join(f"{{k}}: {{v!r}}" for k, v in head) + ")"
    if hasattr(value, "tolist"):
        try:
            flat = value.tolist()
            if isinstance(flat, list):
                return f"array(len={{len(flat)}}) {{flat[:8]}}"
        except Exception:
            pass
    text = repr(value)
    return text if len(text) <= 300 else text[:300] + "…"


try:
    fn = load()
except BaseException as exc:
    print("__PROBE__" + json.dumps({{
        "phase": "load",
        "error": f"{{type(exc).__name__}}: {{exc}}",
    }}))
    raise SystemExit(0)

try:
    out = fn({call})
except BaseException as exc:
    print("__PROBE__" + json.dumps({{
        "phase": "call",
        "error": f"{{type(exc).__name__}}: {{exc}}",
        "trace": traceback.format_exc().strip().splitlines()[-1],
    }}))
    raise SystemExit(0)

print("__PROBE__" + json.dumps({{"phase": "returned", "value": render(out)}}))
'''


def script_for(
    repo: str,
    path: str,
    function: str,
    owner: str | None,
    slots: list[Slot],
) -> str:
    """The probe script for one candidate."""
    if not slots:
        call = ""
    elif any(not slot.built for slot in slots):
        call = ""
    else:
        parts = []
        for slot in slots:
            if slot.value == "":
                continue  # has a default; let it stand
            parts.append(f"{slot.name}={slot.value}")
        call = ", ".join(parts)
    return SCRIPT.format(
        repo=repo,
        path=path,
        function=function,
        owner=owner or "",
        call=call,
    )


#: Markers a mechanism uses to say "I am not paying this" in a return value.
REJECTION_WORDS = (
    "fail",
    "reject",
    "invalid",
    "error",
    "unreadable",
    "missing",
    "empty",
    "none",
    "false",
    "void",
    "inconclusive",
)


def classify(payload: dict) -> tuple[str, str]:
    """Read a probe result and decide what it means.

    Deliberately conservative. A rule that raises is *refusing*, which is the
    behaviour we want, but it is not proof the mechanism is sound — only that it
    does not pay for nothing. A rule that returns a positive number is worth a
    look; a rule that returns zeros is fine and proves little.
    """
    phase = payload.get("phase")

    if phase == "load":
        return "unknown", f"could not load the rule — {payload.get('error', '')}"

    if phase == "call":
        error = str(payload.get("error", ""))
        if "TypeError" in error and "argument" in error:
            return "unknown", f"the generated call did not fit — {error}"
        return "refuses", f"rejected the empty submission with {error}"

    value = str(payload.get("value", ""))
    lowered = value.lower()

    if not value or value in {
        "None", "{}", "[]", "()", "0", "0.0", "False",
        "dict()", "list()", "set()", "tuple()",
    }:
        return "nothing", "returned an empty value"

    # `array(len=0) []` is the rendered form of an empty numpy result, which is
    # what a weight vector looks like when there are no miners.
    if "len=0)" in lowered or lowered.endswith("[]"):
        return "nothing", "returned an empty sequence"

    # A dict-shaped result that names a rejection in its verdict is a refusal
    # expressed as data rather than as an exception. SN22's score() does this.
    if any(word in lowered for word in REJECTION_WORDS):
        return "refuses", f"returned a rejection — {value}"

    # A result object that carries a weights field: emptied out means no miner
    # was paid, and that is the answer regardless of what else the object holds.
    # Bitts' calculate_incentive_weights() returns
    # `dict(miners_share=1.0, final_weights={}, burn_weight=1.0)` for an empty
    # submission — the whole emission burns, which is the behaviour you want.
    empty_weights = re.search(
        r"[\w]*weights?[\w]*=(\{\}|\[\]|\(\)|None|null)", lowered
    )
    if empty_weights:
        return "nothing", "returned no weights for an empty submission"
    nonempty_weights = re.search(r"[\w]*weights?[\w]*=(\{|\[)\s*[^}\]]", lowered)
    if nonempty_weights:
        return "pays", f"assigned weight to an empty submission — {value}"

    # Numbers: anything above zero is a payment for nothing.
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = None
    if number is not None:
        if number > 0:
            return "pays", f"returned {number} for a submission carrying nothing"
        return "nothing", "returned zero"

    return "unknown", f"returned something the probe cannot read — {value}"


def run(
    *,
    repo: str,
    path: str,
    function: str,
    owner: str | None,
    slots: list[Slot],
    env_dir=None,
    timeout: float = 120.0,
) -> Probe:
    """Run the probe in a subprocess and read the result.

    A subprocess for the same reason `run_self_check` uses one: the rule is
    third-party code, it may read files or open sockets at import time, and none
    of that should be able to hang or contaminate the caller.
    """
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    if slots and any(not slot.built for slot in slots):
        unmet = [slot for slot in slots if not slot.built]
        return Probe(
            outcome="unknown",
            detail=(
                "the rule takes "
                + ", ".join(f"`{s.name}: {s.annotation}`" for s in unmet)
                + " — the probe has no empty value for that type"
            ),
            slots=slots,
        )

    script = script_for(repo, path, function, owner, slots)

    env = dict(os.environ)
    env.pop("ASSAY_STRICT", None)
    python = sys.executable
    if env_dir is not None:
        from . import env as envmod

        here = str(Path(__file__).resolve().parent.parent)
        combined = envmod.pythonpath(env_dir, here)
        if env.get("PYTHONPATH"):
            combined = combined + os.pathsep + env["PYTHONPATH"]
        env["PYTHONPATH"] = combined
        python = str(envmod.interpreter(env_dir))

    try:
        proc = subprocess.run(
            [python, "-c", script], capture_output=True, text=True, timeout=timeout, env=env
        )
    except subprocess.TimeoutExpired:
        return Probe(
            outcome="unknown",
            detail=f"the rule did not return within {timeout:.0f}s",
            slots=slots,
        )

    payload = None
    for line in (proc.stdout or "").splitlines():
        if line.startswith("__PROBE__"):
            try:
                payload = json.loads(line[len("__PROBE__"):])
            except Exception:
                payload = None
            break

    if payload is None:
        tail = (proc.stderr or "").strip().splitlines()
        last = tail[-1] if tail else "no output"
        return Probe(
            outcome="unknown",
            detail=f"the probe produced nothing usable — {last}",
            slots=slots,
        )

    outcome, detail = classify(payload)
    return Probe(outcome=outcome, detail=detail, slots=slots, returned=str(payload.get("value", "")))
