"""Tests for live-chain replay.

Everything here runs offline against a fixture snapshot, so the suite never
needs network access or a funded wallet. The fixture is shaped like a real
mainnet metagraph: many registered UIDs, a handful earning, a few validators —
which is what `assay live` shows in practice.
"""

from __future__ import annotations

import json

import pytest

from assay import live
from assay.live import MetagraphSnapshot, Neuron

UIDS = 40
EARNING_UIDS = 6
VALIDATOR_UIDS = 4


def _fixture() -> MetagraphSnapshot:
    neurons: list[Neuron] = []
    for uid in range(UIDS):
        is_validator = uid >= UIDS - VALIDATOR_UIDS
        if is_validator:
            incentive = 0.0
        elif uid < EARNING_UIDS:
            incentive = 0.5 ** (uid + 1)  # steeply skewed, sums to < 1
        else:
            incentive = 0.0
        neurons.append(
            Neuron(
                uid=uid,
                hotkey=f"hot{uid}",
                coldkey=f"cold{uid // 3}",  # some operators own several hotkeys
                incentive=incentive,
                emission=max(0.0, incentive * 100.0),
                rank=0.0,
                trust=0.0,
                consensus=0.0,
                stake=float(uid * 10),
                validator_permit=is_validator,
                active=incentive > 0,
            )
        )
    return MetagraphSnapshot(
        netuid=99,
        network="fixture",
        block=123456,
        fetched_at=0.0,
        neurons=tuple(neurons),
        name="FixtureNet",
        symbol="ش",
        price=0.01,
    )


# ---------------------------------------------------------------------------
# snapshot statistics
# ---------------------------------------------------------------------------


def test_miners_excludes_validators():
    snap = _fixture()
    assert len(snap.validators) == VALIDATOR_UIDS
    assert len(snap.miners) == UIDS - VALIDATOR_UIDS
    assert all(not n.validator_permit for n in snap.miners)


def test_miners_are_not_filtered_by_active_flag():
    """`active` is about weight-setting, not about being a registered miner.

    Filtering on it hides the fact that most registered UIDs earn nothing,
    which is the single most interesting thing about a live subnet.
    """
    snap = _fixture()
    inactive = [n for n in snap.miners if not n.active]
    assert inactive, "fixture should contain inactive miners"
    assert len(snap.miners) > len(snap.earning_miners)


def test_earning_fraction_reflects_reality():
    inc = _fixture().incentive_distribution()
    expected = EARNING_UIDS / (UIDS - VALIDATOR_UIDS)
    assert inc["earning_fraction"] == pytest.approx(expected)
    assert inc["earning_count"] == pytest.approx(EARNING_UIDS)
    assert inc["count"] == pytest.approx(UIDS - VALIDATOR_UIDS)


def test_gini_is_near_one_for_skewed_distribution():
    inc = _fixture().incentive_distribution()
    assert inc["gini"] > 0.9, inc


def test_gini_of_even_split_is_zero():
    assert live._gini([1.0, 1.0, 1.0, 1.0]) == pytest.approx(0.0)


def test_gini_of_single_holder_is_high():
    # one holder out of ten, Gini = 1 - 1/n = 0.9
    assert live._gini([1.0] + [0.0] * 9) == pytest.approx(0.9)


def test_gini_handles_empty_and_zero():
    assert live._gini([]) == 0.0
    assert live._gini([0.0, 0.0]) == 0.0


def test_top5_share_is_computed_over_all_miners():
    inc = _fixture().incentive_distribution()
    assert 0.0 < inc["top5_share"] <= 1.0
    assert inc["top1_share"] <= inc["top5_share"]


# ---------------------------------------------------------------------------
# Balance coercion
# ---------------------------------------------------------------------------


class _FakeBalance:
    """Mimics the SDK's Balance: unit-aware, and reading the wrong unit raises."""

    def __init__(self, amount: float, unit: str = "alpha") -> None:
        self._amount = amount
        self.unit = unit

    @property
    def amount(self) -> float:
        return self._amount

    @property
    def rao(self) -> int:
        return int(self._amount * 1e9)

    @property
    def alpha(self) -> float:
        if self.unit != "alpha":
            raise AttributeError("not alpha")
        return self._amount

    @property
    def tao(self) -> float:
        if self.unit != "tao":
            raise RuntimeError("UnitMismatchError: this balance is subnet alpha")
        return self._amount


def test_to_float_reads_alpha_balance():
    assert live._to_float(_FakeBalance(41.5283, "alpha")) == pytest.approx(41.5283)


def test_to_float_reads_tao_balance():
    assert live._to_float(_FakeBalance(2.5, "tao")) == pytest.approx(2.5)


def test_to_float_survives_mismatched_unit():
    """Reading `.tao` on an alpha balance raises; we must not propagate that."""
    assert live._to_float(_FakeBalance(7.0, "alpha")) == pytest.approx(7.0)


def test_to_float_handles_plain_and_missing_values():
    assert live._to_float(3) == 3.0
    assert live._to_float(None, 99.0) == 99.0
    assert live._to_float("not a number", 1.5) == 1.5


# ---------------------------------------------------------------------------
# population construction
# ---------------------------------------------------------------------------


def test_population_uses_only_earning_miners_as_honest():
    snap = _fixture()
    population = live.population_from_snapshot(snap, adversaries=False)
    assert len(population) == EARNING_UIDS
    assert all(m.role == "honest" for m in population.miners)


def test_population_quality_is_incentive_normalised_to_one():
    population = live.population_from_snapshot(_fixture(), adversaries=False)
    qualities = [m.true_quality for m in population.miners]
    assert max(qualities) == pytest.approx(1.0)
    assert all(0.0 <= q <= 1.0 for q in qualities)


def test_population_injects_adversaries_with_non_colliding_uids():
    snap = _fixture()
    clean = live.population_from_snapshot(snap, adversaries=False)
    loaded = live.population_from_snapshot(snap, adversaries=True)
    assert len(loaded) > len(clean)

    clean_uids = {m.uid for m in clean.miners}
    extra_uids = {m.uid for m in loaded.miners} - clean_uids
    assert extra_uids, "adversaries should occupy fresh UIDs"
    assert max(clean_uids) < min(extra_uids), "adversary UIDs must not collide"


def test_population_honours_honest_count():
    population = live.population_from_snapshot(_fixture(), honest_count=3, adversaries=False)
    assert len(population) == 3


def test_population_falls_back_when_subnet_has_no_miners():
    empty = MetagraphSnapshot(
        netuid=1, network="x", block=None, fetched_at=0.0, neurons=()
    )
    population = live.population_from_snapshot(empty, adversaries=False)
    assert len(population) == 8
    assert all(m.role == "honest" for m in population.miners)


# ---------------------------------------------------------------------------
# end-to-end replay
# ---------------------------------------------------------------------------


def test_replay_runs_and_keeps_baseline_clean():
    """honest_baseline must receive an adversary-free population.

    This is the bug the live integration shipped with the first time: with
    adversaries injected into every population, the baseline failed on every
    live subnet and every downstream PASS was vacuous.
    """
    from assay import runner
    from assay.mechanism import load_mechanism
    from assay.scenarios import ALL_SCENARIOS
    from pathlib import Path

    snap = _fixture()

    def builder(scenario_name: str):
        return live.population_from_snapshot(
            snap, adversaries=(scenario_name != "honest_baseline")
        )

    hardened = Path(__file__).resolve().parent.parent / "examples" / "hardened.py"
    rep = runner.run_all(
        ALL_SCENARIOS,
        lambda: load_mechanism(hardened),
        population_builder=builder,
    )
    baseline = next(v for v in rep.verdicts if v.scenario == "honest_baseline")
    assert baseline.status == "PASS", baseline.detail


def test_skewed_live_population_still_catches_copying():
    """A live-shaped population must not blind the harness.

    On a subnet where most miners earn nothing, a quality-only mechanism pays a
    copier nearly what its target earns. That must register as a failure — an
    average-based comparison used to hide it.
    """
    from assay import runner
    from assay.mechanism import load_mechanism
    from assay.scenarios import ALL_SCENARIOS
    from pathlib import Path

    snap = _fixture()
    quality_only = (
        Path(__file__).resolve().parent.parent / "examples" / "quality_only.py"
    )
    rep = runner.run_all(
        ALL_SCENARIOS,
        lambda: load_mechanism(quality_only),
        population_builder=lambda name: live.population_from_snapshot(
            snap, adversaries=(name != "honest_baseline")
        ),
    )
    broken = {v.scenario for v in rep.failures}
    assert "weight_copying" in broken
    assert "stale_replay" in broken


# ---------------------------------------------------------------------------
# serialisation
# ---------------------------------------------------------------------------


def test_snapshot_roundtrips_through_json():
    snap = _fixture()
    restored = MetagraphSnapshot.from_dict(json.loads(json.dumps(snap.to_dict())))
    assert restored.netuid == snap.netuid
    assert restored.name == snap.name
    assert len(restored.neurons) == len(snap.neurons)
    assert restored.neurons[0].incentive == pytest.approx(snap.neurons[0].incentive)
    assert restored.incentive_distribution()["gini"] == pytest.approx(
        snap.incentive_distribution()["gini"]
    )


def test_chain_unavailable_message_mentions_the_proxy_fix():
    exc = live.ChainUnavailable("RpcConnectionError")
    text = str(exc)
    assert "chain" in text
    assert "proxy" in text.lower() or "snapshot" in text.lower()
