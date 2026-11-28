"""Scenario-level tests for the validator-side library.

The property that matters: the gate must catch a mechanism that concentrates,
and the informational scenarios must never fail a mechanism for something no
scoring rule can prevent.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from assay import runner
from assay.mechanism import load_mechanism
from assay.validator_scenarios import (
    ALL_CONSENSUS_SCENARIOS,
    ValidatorCapture,
    ValidatorOutlier,
    WeightConcentration,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def run(mech: str, scenarios=ALL_CONSENSUS_SCENARIOS):
    return runner.run_all_consensus(
        scenarios, lambda: load_mechanism(EXAMPLES / f"{mech}.py"), seed=0
    )


# ---------------------------------------------------------------------------
# the gate
# ---------------------------------------------------------------------------


def test_winner_take_all_is_caught_by_concentration():
    rep = run("winner_take_all", [WeightConcentration])
    verdict = rep.verdicts[0]
    assert verdict.status == "FAIL"
    assert verdict.value == pytest.approx(1.0)
    assert "100.0%" in verdict.detail


def test_spreading_mechanism_passes_concentration():
    rep = run("hardened", [WeightConcentration])
    assert rep.verdicts[0].status == "PASS"
    assert rep.verdicts[0].value < 0.30


def test_concentration_uses_the_worst_round_not_the_average():
    """Averaging a winner-takes-all mechanism across rounds halves its figure.

    Per round one UID takes 100%; averaged over four rounds with four different
    winners that reads as 25–50% and would slip under a 0.60 threshold. The
    measurement has to be the worst round, because that is when a single
    validator's opinion controls the whole subnet.
    """
    rep = run("winner_take_all", [WeightConcentration])
    assert rep.verdicts[0].value == pytest.approx(1.0)
    assert "worst round" in rep.verdicts[0].detail


def test_concentration_of_a_zero_output_mechanism_fails_closed():
    class Empty:
        name = "empty"

        def score(self, batch, evaluate):
            return {}

    rep = runner.run_all_consensus(
        [WeightConcentration], lambda: Empty(), seed=0
    )
    assert rep.verdicts[0].status == "FAIL"


# ---------------------------------------------------------------------------
# informational scenarios must never gate
# ---------------------------------------------------------------------------


def test_validator_outlier_is_informational_not_a_gate():
    for mech in ("hardened", "quality_only", "winner_take_all"):
        rep = run(mech, [ValidatorOutlier])
        assert rep.verdicts[0].status == "SKIP", mech
        assert rep.exit_code() == 0, mech


def test_validator_capture_is_informational_not_a_gate():
    for mech in ("hardened", "quality_only", "winner_take_all"):
        rep = run(mech, [ValidatorCapture])
        assert rep.verdicts[0].status == "SKIP", mech
        assert rep.exit_code() == 0, mech


def test_a_lone_outlier_cannot_take_the_whole_pot():
    """1 of 6 validators should move the needle, not own it."""
    rep = run("hardened", [ValidatorOutlier])
    share = rep.verdicts[0].value
    assert 0.0 < share < 0.30, share


def test_majority_bloc_takes_more_than_a_lone_outlier():
    lone = run("hardened", [ValidatorOutlier]).verdicts[0].value
    bloc = run("hardened", [ValidatorCapture]).verdicts[0].value
    assert bloc > lone, "a 60% bloc must capture more than 1/6 of stake"


def test_informational_detail_names_the_mechanism_it_cannot_prevent():
    rep = run("hardened", [ValidatorOutlier])
    detail = rep.verdicts[0].detail
    assert "zero-work miner" in detail
    assert "validator" in detail


# ---------------------------------------------------------------------------
# the whole library
# ---------------------------------------------------------------------------


def test_full_library_passes_for_a_healthy_mechanism():
    rep = run("hardened")
    assert rep.failures == []
    assert rep.exit_code() == 0


def test_full_library_fails_only_on_concentration_for_winner_take_all():
    rep = run("winner_take_all")
    assert [v.scenario for v in rep.failures] == ["weight_concentration"]
    assert rep.exit_code() == 1


def test_scenario_names_are_unique():
    names = [c().name for c in ALL_CONSENSUS_SCENARIOS]
    assert len(names) == len(set(names))


def test_every_scenario_declares_what_it_maps_to():
    for cls in ALL_CONSENSUS_SCENARIOS:
        assert cls().maps_to, cls.__name__


def test_structural_scenarios_are_exactly_the_informational_ones():
    for cls in ALL_CONSENSUS_SCENARIOS:
        scenario = cls()
        assert scenario.structural == (scenario.evaluate(
            runner.run_consensus_scenario(
                scenario, lambda: load_mechanism(EXAMPLES / "hardened.py"), seed=0
            )
        ).status == "SKIP"), cls.__name__
