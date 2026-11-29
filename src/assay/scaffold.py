"""When `check` cannot call a rule, hand back something to edit.

The refusal is correct: a subnet rule that takes `(label, responses, uids,
axons, trackers)` cannot be called by a generic wrapper without inventing four
of its five arguments, and a verdict about invented input is worse than no
verdict. What was wrong was the ending — "write an adapter by hand" asks the
reader to reconstruct a signature the scanner already parsed out of the source.

So the refusal now writes `assay_adapter.py`: the rule's real signature, the
arguments assay *can* derive from its own batch filled in, and a `_need()` call
on exactly the arguments it cannot, each with the reason. That file imports
cleanly and raises at the first TODO when scored, which is the one failure mode
this module has to guarantee.
"""

from __future__ import annotations

import ast
from pathlib import Path

from .check import Candidate, Discovery, _find_def, _mapping_depth


#: Argument names assay can fill from its own Batch. Everything else is the
#: subnet's data model and becomes a TODO — naming precisely what is missing is
#: the entire point; a scaffold that quietly filled `axons` with a plausible
#: object would be the same lie as a wrapper.
RESPONSE_ARGS = {"response", "responses", "submission", "submissions", "answer", "answers"}
UID_ARGS = {"uid", "uids", "index", "indices", "idx"}
VALUE_ARGS = {
    "score", "scores", "quality", "qualities", "reward", "rewards",
    "value", "values", "share", "shares", "pred", "prediction",
    "qualifier", "qualifiers",
}
TRUTH_ARGS = {"label", "labels", "ground_truth", "truth", "reference", "target", "targets"}


def _rendered(arg: ast.arg) -> str:
    return ast.unparse(arg.annotation) if arg.annotation is not None else ""


def prefill(arg: ast.arg) -> tuple[str, str] | None:
    """How assay would supply this argument: (expression, note), or None.

    Names that are unambiguous get an expression. `label` is deliberately not one
    of them: the scenario's ground truth exists, but handing a subnet's rule the
    harness's label is a modelling decision the reader has to make, not one this
    file can make for them.
    """
    name = arg.arg.lower()
    rendered = _rendered(arg)
    if name in RESPONSE_ARGS:
        return "responses", "assay's own Response objects — payload is bytes, see _payload_text()"
    if name in UID_ARGS:
        return "uids", "uids in batch order"
    if name in VALUE_ARGS:
        if _mapping_depth(rendered) >= 2:
            return None
        if any(word in rendered for word in ("list", "Sequence", "ndarray")):
            return "list(qualities.values())", "one measured quality per submission"
        return "qualities", "uid (as str) -> measured quality"
    return None


def _why_missing(arg: ast.arg) -> str:
    rendered = _rendered(arg)
    name = arg.arg.lower()
    if name in TRUTH_ARGS:
        return "ground truth for the round — which label the scenario means is your call"
    if name in {"hotkey", "hotkeys", "key", "keys", "neuron"}:
        return "identifiers — assay has uids, not hotkeys; decide how they map"
    if rendered:
        return f"annotated {rendered}, which assay has no value for"
    return "no annotation — read the rule's body for what it wants"


def _load_body(candidate: Candidate) -> str:
    """The body of `_load()`, indented one level.

    The import is lazy on purpose: done at module level it would run the subnet's
    dependency graph before the stub machinery is in play, which is the bug this
    fixed — the scaffold was only importable on the machine that already had
    bittensor.
    """
    rel = repr(str(candidate.path))
    lines = [
        "    silence_logging()  # bittensor v11 removed bt.logging; subnets still call it",
        f"    module = load_module(REPO / {rel})",
    ]
    if candidate.owner:
        lines += [
            f"    cls = getattr(module, {candidate.owner!r}, None)",
            "    if cls is None:",
            f"        raise ImportError(f\"{{REPO / {rel}}} has no class {candidate.owner!r}\")",
            f"    return getattr(cls(), {candidate.function!r})",
        ]
    else:
        lines += [
            f"    fn = getattr(module, {candidate.function!r}, None)",
            "    if fn is None:",
            f"        raise ImportError(f\"{{REPO / {rel}}} has no function {candidate.function!r}\")",
            "    return fn",
        ]
    return "\n".join(lines)


TEMPLATE = '''"""Starting point written by `assay check`.

Source   : @@REPO@@
Rule     : @@LABEL@@@@OWNER@@
Signature: (@@SIGNATURE@@)
Picked because: @@REASONS@@

assay will not call this rule on its own. It takes @@ARITY@@ arguments, and the
ones below describe this subnet's own data model; filling them with something
plausible would produce a verdict about assay's invention rather than about your
mechanism.

Arguments assay cannot supply:
@@DETAIL@@

Fill those, then run:

    assay run assay_adapter.py

`evaluate(response)` gives the scenario's measured quality for a submission, and
`batch.responses` carries the payload, latency and uid. Delete this file if you
would rather write the adapter from scratch — the interface is

    score(batch, evaluate) -> {uid: weight}
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(@@REPO_REPR@@)
sys.path.insert(0, str(REPO))

from assay import Batch, Mechanism  # noqa: E402

# The rule's own module imports its subnet's dependencies (bittensor, torch, the
# subnet's package tree), which this machine may not have. assay.stubs swaps a
# missing module for a placeholder and reports which ones it had to — a rule
# that actually computes with a placeholder fails loudly instead of scoring
# against an invention. Delete this import if you would rather run the scaffold
# on the machine that has the subnet installed.
from assay.stubs import STUBBED, load_module, silence_logging  # noqa: E402,F401


def _need(name: str):
    raise NotImplementedError(
        "assay adapter scaffold: `" + name + "` is still a placeholder. Replace "
        "the _need(...) line with the value your rule expects."
    )


def _as_weights(produced, keys):
    """Read the rule's answer as {uid: weight}: a mapping, or a vector."""
    out = {int(k): 0.0 for k in keys}
    if isinstance(produced, dict):
        for key, value in produced.items():
            try:
                out[int(key)] = float(value)
            except (TypeError, ValueError):
                continue
        return out
    if hasattr(produced, "tolist"):
        produced = produced.tolist()
    for key, value in zip(list(keys), produced):
        try:
            out[int(key)] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _payload_text(response) -> str:
    """assay's payload as text.

    The payload is bytes on the wire, and nearly every reward rule compares it
    to a str. Decoding is one line, but it is one line nobody expects: matching
    a label against a bytes payload raises `TypeError: a bytes-like object is
    required, not 'str'` from inside the subnet's code, which reads as a bug in
    the subnet rather than a conversion left undone here.
    """
    raw = getattr(response, "payload", b"") or b""
    return raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)


def _load():
@@LOAD@@


class Adapter(Mechanism):
    name = @@NAME@@

    def score(self, batch: Batch, evaluate):
        rule = _load()
@@BODY@@


MECHANISM = Adapter()


def _self_check():
    stubbed = ", ".join(STUBBED)
    return (
        "this rule takes @@ARITY@@ arguments and @@NMISSING@@ of them (@@TODOS@@) "
        "describe the subnet's own data model, which assay does not invent. This "
        "file is a scaffold: it imports cleanly, and raises at the first _need()."
        + (f" Missing dependencies replaced by placeholders: {stubbed}." if stubbed else "")
    )
'''


def scaffold_source(found: Discovery, candidate: Candidate) -> str:
    """Render the adapter skeleton for a rule assay cannot call on its own."""
    target = _find_def(candidate, found.paths_root)
    positional: list[ast.arg] = []
    signature = ""
    if target is not None:
        positional = [a for a in target.args.args if a.arg not in ("self", "cls")]
        signature = ast.unparse(target.args)

    supplied: list[tuple[str, str, str]] = []
    missing: list[tuple[str, str]] = []
    for arg in positional:
        found_prefill = prefill(arg)
        if found_prefill is None:
            missing.append((arg.arg, _why_missing(arg)))
        else:
            supplied.append((arg.arg, found_prefill[0], found_prefill[1]))
    variadic = target is not None and (target.args.vararg or target.args.kwarg)
    if variadic:
        missing.append(("*args", "the signature is variadic — bind the names yourself"))

    body: list[str] = []
    needs_qualities = any("qualities" in expr for _, expr, _ in supplied)
    needs_uids = any("uids" in expr for _, expr, _ in supplied)
    # A local declared here is already the value, so the argument line below must
    # not re-assign it to itself (`responses = responses`) — the note travels on
    # the declaration instead.
    declared: set[str] = set()
    if needs_uids:
        note = next((n for _, e, n in supplied if e == "uids"), "")
        body.append(f"uids = [r.uid for r in batch.responses]  # {note}".rstrip())
        declared.add("uids")
    if any(expr == "responses" for _, expr, _ in supplied):
        note = next((n for _, e, n in supplied if e == "responses"), "")
        body.append(f"responses = list(batch.responses)  # {note}".rstrip())
        declared.add("responses")
    if needs_qualities:
        body.append("qualities = {str(r.uid): float(evaluate(r)) for r in batch.responses}")
        declared.add("qualities")
    for name, expr, note in supplied:
        if expr in declared:
            continue
        body.append(f"{name} = {expr}  # {note}")
    for name, why in missing:
        safe = name.lstrip("*")
        body.append(f"{safe} = _need({safe!r})  # TODO: {why}")
    if not variadic:
        call = ", ".join(f"{a.arg}={a.arg}" for a in positional)
        body.append(f"produced = rule({call})")
        body.append("return _as_weights(produced, [r.uid for r in batch.responses])")
    else:
        body.append("# Bind the arguments above, then call rule(...) and return weights.")
        body.append("raise NotImplementedError('variadic rule — bind the call yourself')")

    detail = "\n".join(f"  {name:<10} {why}" for name, why in missing)
    source = TEMPLATE
    for key, value in {
        "@@REPO_REPR@@": repr(str(found.paths_root.resolve())),
        "@@REPO@@": str(found.paths_root.resolve()),
        "@@LABEL@@": candidate.label,
        "@@OWNER@@": f" (method of {candidate.owner})" if candidate.owner else "",
        "@@SIGNATURE@@": signature,
        "@@REASONS@@": "; ".join(candidate.reasons) or "highest heuristic score",
        "@@ARITY@@": str(len(positional)),
        "@@DETAIL@@": detail,
        "@@LOAD@@": _load_body(candidate),
        "@@NAME@@": repr(candidate.function),
        "@@BODY@@": "\n".join("        " + line for line in body),
        "@@NMISSING@@": str(len(missing)),
        "@@TODOS@@": ", ".join(name.lstrip("*") for name, _ in missing) or "none",
    }.items():
        source = source.replace(key, value)
    return source


def write_scaffold(found: Discovery, candidate: Candidate, out: Path) -> Path | None:
    """Write the scaffold unless something is already at that path."""
    if out.exists():
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(scaffold_source(found, candidate), encoding="utf-8")
    return out
