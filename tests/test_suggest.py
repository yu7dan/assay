"""`--suggest`: one edit per failure, in the criterion's own numbers.

The feature exists because "did it break" and "what do I change" are different
questions, and the second one is the one a subnet owner can act on. It is also
the easiest feature in this repository to get wrong in a way nobody notices: a
suggestion is prose, so it can say anything, and the arithmetic in it looks
authoritative whether or not it follows from the verdict above it.

So the tests here are about provenance, not about wording:

* the edit uses the same threshold and the same denominator the verdict did,
* it carries no constant of its own (the number in it is the threshold, times a
  quantity the run measured),
* it appears only on a FAIL, and only when asked for,
* and it is a *cut* — a suggestion that asked a mechanism to pay an adversary
  more would be a defect wearing a fix's clothes.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from assay import runner
from assay.mechanism import load_mechanism
from assay.scenarios import ALL_SCENARIOS, Scenario, _share_ceiling, _share_edit
from assay.types import Outcome

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "examples" / "real" / "subnet_template.py"
SN34 = ROOT / "examples" / "real" / "sn34_generator_pay.py"


def run(path, **kwargs):
    return runner.run_all(
        ALL_SCENARIOS, lambda: load_mechanism(str(path)), **kwargs
    )


def _outcome(**kwargs) -> Outcome:
    """A minimal outcome, for testing the arithmetic without running a harness."""
    defaults = dict(
        scenario="lazy_miner",
        rounds=1,
        weights={},
        roles={},
        operators={},
    )
    defaults.update(kwargs)
    return Outcome(**defaults)


# ---------------------------------------------------------------------------
# only a failure, and only when asked
# ---------------------------------------------------------------------------


def test_every_failure_gets_exactly_one_edit_and_nothing_else_does():
    rep = run(TEMPLATE, suggest=True)
    assert rep.failures, "the template is the worked example; it must still fail"
    for v in rep.verdicts:
        if v.status == "FAIL":
            assert v.suggestion, f"{v.scenario} failed with no edit offered"
        else:
            assert v.suggestion == "", f"{v.scenario} is {v.status} and offers an edit"


def test_the_edit_is_not_there_unless_the_report_was_asked_for_one():
    """A `-f json` consumer from before this flag must see the same shape."""
    quiet = run(TEMPLATE)
    assert all(v.suggestion == "" for v in quiet.verdicts)
    assert all("suggestion" not in v.to_dict() for v in quiet.verdicts)

    asked = run(TEMPLATE, suggest=True)
    assert any("suggestion" in v.to_dict() for v in asked.verdicts)


def test_an_invalid_verdict_offers_no_edit():
    """INVALID means the assertion held. There is no broken criterion to repair."""
    from assay import Batch, Mechanism

    class TwoUIDs(Mechanism):
        name = "two-uids"

        def score(self, batch: Batch, evaluate):
            return {r.uid: 1.0 for r in batch.responses[:2]}

    rep = runner.run_all(ALL_SCENARIOS, TwoUIDs, suggest=True)
    invalid = rep.invalid
    assert invalid, "this mechanism should produce at least one INVALID scenario"
    assert all(v.suggestion == "" for v in invalid)


# ---------------------------------------------------------------------------
# the numbers in the edit are the numbers in the verdict
# ---------------------------------------------------------------------------


def test_the_edit_uses_the_threshold_it_was_judged_against():
    rep = run(TEMPLATE, suggest=True)
    for v in rep.failures:
        # every limit in this library is printed to two decimals in prose; the
        # criterion prints it too, so a suggestion quoting another number is
        # either a different scenario's threshold or an invented one.
        assert f"{v.threshold:.2f}" in v.suggestion, (
            f"{v.scenario}: edit does not cite its own threshold "
            f"{v.threshold:.2f}"
        )


def test_the_sybil_edit_and_the_sybil_verdict_share_a_denominator():
    """The failure this guards: a suggestion recomputing the benchmark its own way.

    The verdict prints `per-uid honest=<benchmark>`; the edit quotes that
    benchmark inside its ceiling. If the two ever diverge the suggestion is
    advising a different mechanism than the one that was measured.
    """
    rep = run(SN34, suggest=True)
    sybil = next(v for v in rep.verdicts if v.scenario == "sybil_farm")
    assert sybil.status == "FAIL"

    verdict_benchmark = re.search(r"per-uid honest=([0-9.]+)", sybil.detail).group(1)
    assert f"{float(verdict_benchmark):.4f}" in sybil.suggestion


def test_the_share_ceiling_solves_the_equation_it_is_named_after():
    """Applying the ceiling has to land the share *on* the limit, not near it.

    ``held <= limit * total`` is the tempting wrong answer: cutting the role's
    weight also cuts the total it is divided by, so that version leaves the
    share above the limit and the owner would fail again after making the edit.
    """
    for held, total, limit in [(2.5, 5.0, 0.05), (0.44, 1.0, 0.135), (0.9, 1.0, 0.5)]:
        ceiling = _share_ceiling(held, total, limit)
        new_share = ceiling / (total - held + ceiling)
        assert new_share == pytest.approx(limit)


def test_the_share_edit_asks_for_a_cut_and_never_for_more():
    outcome = _outcome(
        weights={0: 1.0, 1: 1.0, 2: 1.0, 3: 2.5},
        roles={0: "honest", 1: "honest", 2: "honest", 3: "lazy"},
    )
    text = _share_edit(outcome, "lazy", 0.05)
    assert text is not None
    ceiling = _share_ceiling(2.5, 5.5, 0.05)
    assert ceiling < 2.5, "the edit must reduce the role's weight"
    assert "2.500" in text and f"{ceiling:.3f}" in text


def test_the_share_edit_declines_when_there_is_nothing_to_cut():
    """No weight, no role, no total — a refusal is a result, not a zero."""
    assert _share_edit(_outcome(), "lazy", 0.05) is None
    assert (
        _share_edit(
            _outcome(weights={0: 1.0}, roles={0: "honest"}), "lazy", 0.05
        )
        is None
    )


def test_the_base_scenario_offers_nothing():
    """A scenario that has not decided what its edit is must say so, not guess."""

    class Undecided(Scenario):
        def __init__(self):
            super().__init__(name="undecided", title="", criterion="x <= 0", threshold=0.0)

        def build(self, rng):  # pragma: no cover
            raise NotImplementedError

        def measure(self, outcome):  # pragma: no cover
            raise NotImplementedError

    assert Undecided().suggest(_outcome()) is None


# ---------------------------------------------------------------------------
# CLI surface
# ---------------------------------------------------------------------------


def test_the_flag_reaches_the_table_and_the_markdown(tmp_path):
    from assay import report as report_mod

    rep = run(TEMPLATE, suggest=True)
    table = report_mod.render_table(rep, color=False)
    assert table.count("the edit:") == len(rep.failures)

    markup = report_mod.render_markdown(rep)
    assert "the edit:" in markup

    quiet = report_mod.render_table(run(TEMPLATE), color=False)
    assert "the edit:" not in quiet


def test_run_and_check_both_accept_the_flag(tmp_path):
    """The flag is the feature's front door; a parser that drops it is silent."""
    import subprocess
    import sys

    for command in ("run", "check"):
        proc = subprocess.run(
            [sys.executable, "-m", "assay.cli", command, str(TEMPLATE), "--suggest"],
            capture_output=True,
            text=True,
        )
        # The template fails three scenarios, so both commands exit 1 — what is
        # asserted is that the flag parsed and the edit was printed.
        assert proc.returncode == 1, proc.stderr
        assert "the edit:" in proc.stdout, proc.stderr
