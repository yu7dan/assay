"""Tests for the empty-submission probe.

The probe exists because `assay check` could judge nothing it did not write. It
asks one question that needs no knowledge of a subnet's data model — does this
rule pay a submission that carries nothing — by building the emptiest instance of
each argument and reading the return value.

Two things here are load-bearing and easy to break silently:

  * **Reading annotations.** A `Mapping` filled with `[]` makes a rule raise for
    a reason unrelated to emptiness, and the probe then reports "refuses" about a
    mechanism that never got a fair question.
  * **Not overclaiming.** A rule that raises is refusing, which is good; a rule
    that returns zeros may simply not have noticed. Neither is a verdict on a
    mechanism, and the classifier must not say it is.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

from assay import probe


def slots(source: str) -> list[probe.Slot]:
    node = ast.parse(source).body[0]
    assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    return probe.slots_for(node)


# --------------------------------------------------------------------------
# reading annotations
# --------------------------------------------------------------------------


def test_optional_is_passed_as_none():
    """`X | None` admits no data at all, which is the strongest form of empty."""
    (slot,) = slots("def f(rows: list[dict] | None): ...")
    assert slot.value == "None"
    assert "optional" in slot.why


def test_mapping_is_an_empty_dict_not_a_list():
    """A rule that calls `.get()` on a list raises, and the probe would report a
    refusal about a question it never asked properly."""
    (slot,) = slots("def f(scores: Mapping[str, float]): ...")
    assert slot.value == "{}"


def test_sequence_is_an_empty_list():
    (slot,) = slots("def f(hotkeys: list[str]): ...")
    assert slot.value == "[]"


def test_nested_mapping_is_still_a_dict():
    (slot,) = slots("def f(shares: dict[str, dict[str, float]]): ...")
    assert slot.value == "{}"


def test_int_and_float_and_str_and_bool():
    got = {s.name: s.value for s in slots(
        "def f(a: int, b: float, c: str, d: bool): ..."
    )}
    assert got == {"a": "0", "b": "0.0", "c": '""', "d": "False"}


def test_array_like_is_built_not_passed_as_none():
    """`np.zeros(0)` and `None` are not interchangeable: a rule that reads
    `.shape` raises on the latter for a reason unrelated to emptiness."""
    (slot,) = slots("def f(weights: np.ndarray): ...")
    assert slot.value == "_empty_array()"
    assert slot.built


def test_an_unknown_type_is_admitted_rather_than_guessed():
    (slot,) = slots("def f(thing: SomeVendorObject): ...")
    assert not slot.built
    assert "cannot build" in slot.why


def test_self_is_dropped():
    got = [s.name for s in slots("def f(self, uid: int): ...")]
    assert got == ["uid"]


def test_arguments_with_defaults_are_left_alone():
    """Overriding a default the author chose is a decision the probe has no
    business making — an empty value is not more truthful than their value."""
    got = {s.name: s.value for s in slots("def f(a: int, b: int = 7): ...")}
    assert got["a"] == "0"
    assert got["b"] == ""


def test_kwargs_make_the_probe_decline():
    """`**kwargs` means the signature does not say what the rule needs."""
    assert slots("def f(**kwargs): ...") == []


# --------------------------------------------------------------------------
# the generated script
# --------------------------------------------------------------------------


def test_the_call_carries_every_built_slot():
    source = probe.script_for(
        "/repo", "/repo/x.py", "f", None, slots("def f(a: int, b: str): ...")
    )
    assert "fn(a=0, b=\"\")" in source


def test_an_unbuildable_slot_produces_no_call():
    """A partial call is worse than none: the rule would raise about the missing
    argument and the probe would read that as a refusal."""
    slots_ = slots("def f(a: VendorThing): ...")
    source = probe.script_for("/repo", "/repo/x.py", "f", None, slots_)
    assert "fn()" in source


def test_the_module_is_registered_before_execution():
    """A `@dataclass` resolves its own module through sys.modules while the
    decorator runs. Without the registration the import dies with
    "'NoneType' object has no attribute '__dict__'" — which is a bug in the
    probe, not in the subnet."""
    assert "sys.modules[spec.name] = module" in probe.SCRIPT


# --------------------------------------------------------------------------
# reading the answer
# --------------------------------------------------------------------------


def test_an_exception_is_a_refusal():
    outcome, detail = probe.classify({"phase": "call", "error": "ValueError: no rows"})
    assert outcome == "refuses"
    assert "no rows" in detail


def test_a_wrong_call_shape_is_not_a_refusal():
    """`TypeError: f() missing 1 required argument` means the probe built the
    call wrong. Reporting that as "the mechanism refuses empty input" would be a
    verdict about the probe wearing the mechanism's clothes."""
    outcome, _ = probe.classify(
        {"phase": "call", "error": "TypeError: f() missing 1 required argument: 'x'"}
    )
    assert outcome == "unknown"


def test_a_rejection_dict_is_a_refusal():
    """SN22's score() returns `verdict: fail, reason: unreadable` rather than
    raising. Same meaning, different shape."""
    outcome, detail = probe.classify(
        {"phase": "returned", "value": "dict(verdict='fail', reason='unreadable')"}
    )
    assert outcome == "refuses"
    assert "rejection" in detail


def test_a_positive_number_is_a_payment():
    outcome, detail = probe.classify({"phase": "returned", "value": "0.75"})
    assert outcome == "pays"
    assert "0.75" in detail


def test_zero_is_emptiness_not_a_payment():
    outcome, _ = probe.classify({"phase": "returned", "value": "0"})
    assert outcome == "nothing"


def test_an_empty_mapping_is_emptiness():
    outcome, _ = probe.classify({"phase": "returned", "value": "{}"})
    assert outcome == "nothing"


def test_an_empty_array_is_emptiness():
    outcome, _ = probe.classify({"phase": "returned", "value": "array(len=0) []"})
    assert outcome == "nothing"


def test_a_load_failure_is_not_judged():
    outcome, _ = probe.classify(
        {"phase": "load", "error": "ModuleNotFoundError: No module named 'torch'"}
    )
    assert outcome == "unknown"


def test_unreadable_output_is_not_guessed_at():
    outcome, _ = probe.classify({"phase": "returned", "value": "<SomeObject at 0x1>"})
    assert outcome == "unknown"


# --------------------------------------------------------------------------
# end to end, on a real file
# --------------------------------------------------------------------------


def test_a_rule_that_rejects_emptiness(tmp_path: Path):
    module = tmp_path / "rule.py"
    module.write_text(
        "def score(rows):\n"
        "    if rows is None:\n"
        "        raise ValueError('no rows')\n"
        "    return 1.0\n",
        encoding="utf-8",
    )
    slots_ = slots("def score(rows: list[dict] | None): ...")
    result = probe.run(
        repo=str(tmp_path), path=str(module), function="score", owner=None,
        slots=slots_, timeout=60,
    )
    assert result.outcome == "refuses", result.detail


def test_a_rule_that_pays_for_nothing(tmp_path: Path):
    module = tmp_path / "rule.py"
    module.write_text(
        "def score(rows):\n"
        "    return 0.9\n",
        encoding="utf-8",
    )
    slots_ = slots("def score(rows: list[dict] | None): ...")
    result = probe.run(
        repo=str(tmp_path), path=str(module), function="score", owner=None,
        slots=slots_, timeout=60,
    )
    assert result.outcome == "pays", result.detail


def test_a_rule_that_returns_nothing(tmp_path: Path):
    module = tmp_path / "rule.py"
    module.write_text(
        "def score(rows):\n"
        "    return {}\n",
        encoding="utf-8",
    )
    slots_ = slots("def score(rows: list[dict] | None): ...")
    result = probe.run(
        repo=str(tmp_path), path=str(module), function="score", owner=None,
        slots=slots_, timeout=60,
    )
    assert result.outcome == "nothing", result.detail


def test_an_unbuildable_argument_never_runs_the_rule(tmp_path: Path):
    module = tmp_path / "rule.py"
    module.write_text(
        "def score(thing):\n"
        "    raise AssertionError('must not be called')\n",
        encoding="utf-8",
    )
    slots_ = slots("def score(thing: VendorObject): ...")
    result = probe.run(
        repo=str(tmp_path), path=str(module), function="score", owner=None,
        slots=slots_, timeout=60,
    )
    assert result.outcome == "unknown"
    assert "no empty value" in result.detail
