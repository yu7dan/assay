"""Tests for the fidelity check.

The load-bearing test here is `test_non_permit_rows_must_be_excluded`. The chain
stores weight rows for any hotkey that submits them, but only rows from
permit-holding validators enter consensus. Counting a non-permit row is the
single easiest way to make a reconstruction look wrong — it produced a TVD of
0.37 on a real subnet before the filter existed.
"""

from __future__ import annotations

import json

import pytest

from assay import fidelity as f
from assay.fidelity import WeightSnapshot

TOL = 1e-6


def _snap(
    *,
    rows: dict[int, dict[int, float]],
    stake: dict[int, float],
    incentive: dict[int, float],
    permitted: set[int] | None = None,
    netuid: int = 1,
    block: int | None = None,
) -> WeightSnapshot:
    return WeightSnapshot(
        netuid=netuid,
        network="fixture",
        mechid=0,
        fetched_at=0.0,
        rows=rows,
        stake=stake,
        incentive=incentive,
        permitted=frozenset(permitted) if permitted is not None else frozenset(),
        block=block,
    )


# ---------------------------------------------------------------------------
# the model
# ---------------------------------------------------------------------------


def test_reconstruct_is_stake_weighted_average():
    """Two validators, 3:1 stake, disagreeing on the split."""
    snap = _snap(
        rows={0: {1: 0.8, 2: 0.2}, 1: {1: 0.0, 2: 1.0}},
        stake={0: 300.0, 1: 100.0},
        incentive={1: 0.6, 2: 0.4},
        permitted={0, 1},
    )
    recon = f.reconstruct(snap)
    # uid1: (300*0.8 + 100*0.0) / 400 = 0.6 ; uid2: (300*0.2 + 100*1.0)/400 = 0.4
    assert recon[1] == pytest.approx(0.6, abs=TOL)
    assert recon[2] == pytest.approx(0.4, abs=TOL)
    assert sum(recon.values()) == pytest.approx(1.0, abs=TOL)


def test_reconstruct_normalises_to_one():
    snap = _snap(
        rows={0: {1: 0.5, 2: 0.5}, 1: {1: 0.5, 2: 0.5}},
        stake={0: 10.0, 1: 90.0},
        incentive={1: 0.5, 2: 0.5},
        permitted={0, 1},
    )
    assert sum(f.reconstruct(snap).values()) == pytest.approx(1.0, abs=TOL)


def test_reconstruct_empty_when_no_stake():
    snap = _snap(rows={0: {1: 1.0}}, stake={0: 0.0}, incentive={1: 1.0}, permitted={0})
    assert f.reconstruct(snap) == {}


def test_zero_stake_validator_row_contributes_nothing():
    snap = _snap(
        rows={0: {1: 1.0}, 1: {2: 1.0}},
        stake={0: 100.0, 1: 0.0},
        incentive={1: 1.0, 2: 0.0},
        permitted={0, 1},
    )
    recon = f.reconstruct(snap)
    assert recon[1] == pytest.approx(1.0, abs=TOL)
    assert 2 not in recon


# ---------------------------------------------------------------------------
# the bug that mattered
# ---------------------------------------------------------------------------


def test_non_permit_rows_must_be_excluded():
    """A hotkey without a validator permit must not influence consensus.

    This mirrors a real mainnet subnet: one permitted validator with real stake,
    plus a large-stake hotkey that submitted a full weight vector but holds no
    permit. Including its row flips the reconstruction entirely.
    """
    rows = {
        10: {100: 1.0},              # permitted validator, low stake
        11: {200: 1.0},              # NO permit, huge stake, submitted weights
    }
    stake = {10: 100.0, 11: 1_000_000.0}
    # the chain pays only uid 100 — because row 11 never counted
    incentive = {100: 1.0, 200: 0.0}

    naive = _snap(rows=rows, stake=stake, incentive=incentive, permitted=set())
    # with no permit information we fall back to using every row (documented)
    assert f.measure_fidelity(naive).tvd > 0.4

    correct = _snap(rows=rows, stake=stake, incentive=incentive, permitted={10})
    result = f.measure_fidelity(correct)
    assert result.tvd == pytest.approx(0.0, abs=TOL)
    assert result.validators_with_weights == 1
    assert result.excluded_validators == 1
    assert result.excluded_stake == pytest.approx(1_000_000.0)


def test_qualifying_and_excluded_rows_partition_the_rows():
    snap = _snap(
        rows={0: {1: 1.0}, 1: {1: 1.0}, 2: {1: 1.0}},
        stake={0: 1.0, 1: 2.0, 2: 4.0},
        incentive={1: 1.0},
        permitted={0, 2},
    )
    assert set(snap.qualifying_rows) == {0, 2}
    assert set(snap.excluded_rows) == {1}
    assert snap.total_validator_stake == pytest.approx(5.0)
    assert snap.excluded_stake == pytest.approx(2.0)


def test_excluded_stake_is_not_in_the_denominator():
    """The whole point: an excluded row's stake must not dilute the total."""
    snap = _snap(
        rows={0: {1: 1.0}, 1: {2: 1.0}},
        stake={0: 10.0, 1: 990.0},
        incentive={1: 1.0, 2: 0.0},
        permitted={0},
    )
    recon = f.reconstruct(snap)
    assert recon[1] == pytest.approx(1.0, abs=TOL)
    assert 2 not in recon


# ---------------------------------------------------------------------------
# the agreement measure
# ---------------------------------------------------------------------------


def test_tvd_identical_distributions_is_zero():
    assert f.total_variation_distance({1: 0.5, 2: 0.5}, {1: 0.5, 2: 0.5}) == 0.0


def test_tvd_disjoint_distributions_is_one():
    assert f.total_variation_distance({1: 1.0}, {2: 1.0}) == pytest.approx(1.0)


def test_tvd_handles_missing_keys():
    assert f.total_variation_distance({1: 1.0}, {1: 0.5, 2: 0.5}) == pytest.approx(0.5)


def test_tvd_of_empty_inputs_is_zero():
    assert f.total_variation_distance({}, {}) == 0.0


def test_perfect_agreement_is_verdict_exact():
    snap = _snap(
        rows={0: {1: 0.7, 2: 0.3}},
        stake={0: 100.0},
        incentive={1: 0.7, 2: 0.3},
        permitted={0},
    )
    result = f.measure_fidelity(snap)
    assert result.tvd == pytest.approx(0.0, abs=TOL)
    assert result.verdict == "exact"


def test_large_mismatch_is_verdict_diverged():
    snap = _snap(
        rows={0: {1: 0.2, 2: 0.8}},
        stake={0: 100.0},
        incentive={1: 0.9, 2: 0.1},
        permitted={0},
    )
    result = f.measure_fidelity(snap)
    assert result.verdict == "diverged"
    assert "disagree" in result.explanation or "timing" in result.explanation


def test_worst_rows_are_sorted_by_absolute_delta():
    snap = _snap(
        rows={0: {1: 0.5, 2: 0.3, 3: 0.2}},
        stake={0: 100.0},
        incentive={1: 0.9, 2: 0.3, 3: 0.0},
        permitted={0},
    )
    result = f.measure_fidelity(snap, worst_n=10)
    deltas = [abs(d) for _, _, _, d in result.worst]
    assert deltas == sorted(deltas, reverse=True)


def test_worst_respects_the_limit():
    snap = _snap(
        rows={0: {i: 1 / 20 for i in range(20)}},
        stake={0: 100.0},
        incentive={i: 1 / 20 for i in range(20)},
        permitted={0},
    )
    assert len(f.measure_fidelity(snap, worst_n=5).worst) == 5


# ---------------------------------------------------------------------------
# serialisation and rendering
# ---------------------------------------------------------------------------


def test_weight_snapshot_roundtrips_including_permits():
    snap = _snap(
        rows={0: {1: 0.5, 2: 0.5}, 1: {3: 1.0}},
        stake={0: 10.0, 1: 20.0},
        incentive={1: 0.5, 2: 0.5},
        permitted={0},
        netuid=42,
    )
    restored = WeightSnapshot.from_dict(json.loads(json.dumps(snap.to_dict())))
    assert restored.netuid == 42
    assert restored.permitted == frozenset({0})
    assert set(restored.excluded_rows) == {1}
    assert f.reconstruct(restored) == f.reconstruct(snap)

    # and the derived result agrees too, including the permit bookkeeping
    assert f.measure_fidelity(restored) == f.measure_fidelity(snap)
    assert f.measure_fidelity(restored).excluded_validators == 1


def test_table_renders_and_states_the_thresholds():
    snap = _snap(
        rows={0: {1: 0.7, 2: 0.3}},
        stake={0: 100.0},
        incentive={1: 0.7, 2: 0.3},
        permitted={0},
    )
    text = f.render_fidelity(f.measure_fidelity(snap), color=False)
    assert "assay fidelity" in text
    assert "TVD" in text
    assert "exact" in text
    assert "model" in text


def test_colour_can_be_disabled():
    snap = _snap(
        rows={0: {1: 1.0}}, stake={0: 1.0}, incentive={1: 1.0}, permitted={0}
    )
    result = f.measure_fidelity(snap)
    assert "\033[" not in f.render_fidelity(result, color=False)
    assert "\033[" in f.render_fidelity(result, color=True)


def test_json_output_is_parseable():
    snap = _snap(
        rows={0: {1: 1.0}}, stake={0: 1.0}, incentive={1: 1.0}, permitted={0}
    )
    payload = json.loads(f.render_fidelity_json(f.measure_fidelity(snap)))
    assert payload["netuid"] == 1
    assert payload["verdict"] == "exact"
    assert "model" in payload
    assert payload["tvd"] == pytest.approx(0.0, abs=TOL)


# ---------------------------------------------------------------------------
# the state the read was taken at
# ---------------------------------------------------------------------------


def test_the_block_travels_from_the_read_to_the_output():
    """A snapshot is a state, not a date: the header and the JSON name the block."""
    snap = _snap(
        rows={0: {1: 1.0}}, stake={0: 1.0}, incentive={1: 1.0}, permitted={0}, block=9_648_451
    )
    result = f.measure_fidelity(snap)
    assert result.block == 9_648_451
    assert "9,648,451" in f.render_fidelity(result, color=False)
    assert json.loads(f.render_fidelity_json(result))["block"] == 9_648_451

    restored = WeightSnapshot.from_dict(json.loads(json.dumps(snap.to_dict())))
    assert restored.block == 9_648_451


def test_a_snapshot_written_before_the_field_says_so_instead_of_printing_zero():
    """0 is genesis, not "unrecorded" — the two must not render the same."""
    written = _snap(rows={0: {1: 1.0}}, stake={0: 1.0}, incentive={1: 1.0}, permitted={0})
    old = written.to_dict()
    del old["block"]  # exactly the bytes 0.9.49 wrote

    restored = WeightSnapshot.from_dict(old)
    assert restored.block is None
    text = f.render_fidelity(f.measure_fidelity(restored), color=False)
    assert "not recorded in this snapshot" in text
    assert json.loads(f.render_fidelity_json(f.measure_fidelity(restored)))["block"] is None
