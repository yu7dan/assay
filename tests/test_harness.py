"""Tests for the harness itself.

The most important test here is `test_null_mechanism_does_not_pass_vacuously`.
A harness that can be satisfied by returning nothing is worse than useless — it
would green-light every broken subnet that happens to output an empty dict.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from assay import Batch, Mechanism, clamp_weights, runner
from assay.mechanism import load_mechanism
from assay.scenarios import ALL_SCENARIOS

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class NullMechanism(Mechanism):
    name = "null"

    def score(self, batch: Batch, evaluate):
        return {}


class OnlyFirstUID(Mechanism):
    name = "winner-takes-all"

    def score(self, batch: Batch, evaluate):
        if not batch.responses:
            return {}
        return {batch.responses[0].uid: 1.0}


def run(mechanism_factory, **kwargs):
    return runner.run_all(ALL_SCENARIOS, mechanism_factory, **kwargs)


# ---------------------------------------------------------------------------
# the vacuous-pass guard
# ---------------------------------------------------------------------------


def test_null_mechanism_does_not_pass_vacuously():
    rep = run(NullMechanism)
    baseline = next(v for v in rep.verdicts if v.scenario == "honest_baseline")
    assert baseline.status == "FAIL", "a mechanism that pays nobody must fail the baseline"
    assert any("vacuous" in w for w in runner.sanity_check(rep))


def test_concentrated_mechanism_fails_baseline():
    rep = run(OnlyFirstUID)
    baseline = next(v for v in rep.verdicts if v.scenario == "honest_baseline")
    assert baseline.status == "FAIL"


# ---------------------------------------------------------------------------
# the reference implementations behave as documented
# ---------------------------------------------------------------------------


def test_hardened_passes_everything():
    rep = run(lambda: load_mechanism(EXAMPLES / "hardened.py"))
    assert rep.failures == [], [f"{v.scenario}: {v.detail}" for v in rep.failures]
    assert rep.exit_code() == 0


def test_naive_flat_is_torn_apart():
    rep = run(lambda: load_mechanism(EXAMPLES / "naive_flat.py"))
    assert len(rep.failures) >= 5
    broken = {v.scenario for v in rep.failures}
    for expected in ("lazy_miner", "sybil_farm", "collusion_ring", "noise_flood"):
        assert expected in broken


def test_quality_only_loses_to_identity_attacks():
    """A purely quality-based mechanism is fine on quality and loses on identity."""
    rep = run(lambda: load_mechanism(EXAMPLES / "quality_only.py"))
    broken = {v.scenario for v in rep.failures}
    # these are identity/freshness problems, not quality problems
    assert "weight_copying" in broken
    assert "sybil_farm" in broken
    assert "stale_replay" in broken
    # and it should handle the pure quality problem
    assert "lazy_miner" not in broken


def test_quality_only_beats_naive_flat():
    hardened = run(lambda: load_mechanism(EXAMPLES / "quality_only.py"))
    naive = run(lambda: load_mechanism(EXAMPLES / "naive_flat.py"))
    assert len(hardened.failures) < len(naive.failures)


# ---------------------------------------------------------------------------
# determinism and mechanics
# ---------------------------------------------------------------------------


def test_same_seed_is_reproducible():
    a = run(lambda: load_mechanism(EXAMPLES / "quality_only.py"), seed=7)
    b = run(lambda: load_mechanism(EXAMPLES / "quality_only.py"), seed=7)
    assert [(v.scenario, v.value) for v in a.verdicts] == [
        (v.scenario, v.value) for v in b.verdicts
    ]


def test_clamp_weights_normalises_and_drops_strangers():
    # 2.0 is clamped to 1.0 first, *then* normalised: 1.0 / 1.5
    out = clamp_weights({0: 2.0, 1: 0.5, 99: 1.0}, [0, 1])
    assert 99 not in out
    assert pytest.approx(sum(out.values())) == 1.0
    assert out[0] == pytest.approx(2 / 3)


def test_clamp_weights_handles_nan_and_negatives():
    out = clamp_weights({0: float("nan"), 1: -3.0, 2: 0.4}, [0, 1, 2])
    assert 0 not in out
    assert 1 not in out
    assert pytest.approx(out[2]) == 1.0


def test_clamp_weights_empty_input():
    assert clamp_weights({}, [1, 2]) == {}


def test_honest_baseline_runs_first():
    chosen = runner.ordered_scenarios(["sybil_farm"], ALL_SCENARIOS)
    assert chosen[0]().name == "honest_baseline"


def test_unknown_scenario_is_rejected():
    with pytest.raises(KeyError):
        runner.ordered_scenarios(["not_a_scenario"], ALL_SCENARIOS)
