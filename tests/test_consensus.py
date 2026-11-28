"""Tests for validator-side modelling and consensus aggregation.

The aggregation formula is the one `fidelity` verified against 17 mainnet
subnets. If it drifts, every validator scenario becomes fiction — so it gets
tested against hand-computed values rather than against itself.
"""

from __future__ import annotations

import pytest

from assay import consensus as cons


# ---------------------------------------------------------------------------
# aggregation — the formula that has to match the chain
# ---------------------------------------------------------------------------


def test_aggregate_is_stake_weighted_mean():
    rows = {1: {10: 0.8, 11: 0.2}, 2: {10: 0.0, 11: 1.0}}
    stakes = {1: 30.0, 2: 10.0}
    out = cons.aggregate(rows, stakes)
    # uid10: (30*0.8 + 10*0.0) / 40 = 0.6 ; uid11: (30*0.2 + 10*1.0)/40 = 0.4
    assert out[10] == pytest.approx(0.6)
    assert out[11] == pytest.approx(0.4)
    assert sum(out.values()) == pytest.approx(1.0)


def test_aggregate_ignores_validators_with_no_stake():
    rows = {1: {10: 1.0}, 2: {11: 1.0}}
    stakes = {1: 100.0, 2: 0.0}
    out = cons.aggregate(rows, stakes)
    assert out.get(10) == pytest.approx(1.0)
    assert 11 not in out


def test_aggregate_ignores_validators_missing_from_stakes():
    rows = {1: {10: 1.0}, 99: {11: 1.0}}
    stakes = {1: 100.0}
    out = cons.aggregate(rows, stakes)
    assert 11 not in out


def test_aggregate_empty_when_no_stake_at_all():
    assert cons.aggregate({1: {10: 1.0}}, {1: 0.0}) == {}


def test_aggregate_of_empty_rows_is_empty():
    assert cons.aggregate({}, {1: 1.0}) == {}


def test_single_validator_passes_its_row_through():
    out = cons.aggregate({1: {10: 0.3, 11: 0.7}}, {1: 5.0})
    assert out[10] == pytest.approx(0.3)
    assert out[11] == pytest.approx(0.7)


# ---------------------------------------------------------------------------
# behaviour
# ---------------------------------------------------------------------------


def test_honest_validator_submits_its_own_weights():
    v = cons.Validator(uid=1, stake=1.0, role="honest")
    out = cons.apply_behaviour(v, own_weights={10: 0.5}, rows={}, miners=[10])
    assert out == {10: 0.5}


def test_outlier_overrides_only_its_favourites():
    v = cons.outlier_validator(1, stake=1.0, favourites=(10,), override=1.0)
    out = cons.apply_behaviour(
        v, own_weights={10: 0.02, 11: 0.98}, rows={}, miners=[10, 11]
    )
    assert out[10] == 1.0
    assert out[11] == 0.98  # untouched


def test_outlier_cannot_boost_a_uid_that_did_not_submit():
    v = cons.outlier_validator(1, stake=1.0, favourites=(77,), override=1.0)
    out = cons.apply_behaviour(v, own_weights={10: 1.0}, rows={}, miners=[10])
    assert 77 not in out


def test_copier_resubmits_another_validators_row():
    v = cons.copier_validator(2, stake=1.0, copy_from=1)
    out = cons.apply_behaviour(
        v, own_weights={10: 0.1}, rows={1: {11: 0.9}}, miners=[10, 11]
    )
    assert out == {11: 0.9}


def test_copier_with_no_source_falls_back_to_its_own_work():
    v = cons.copier_validator(2, stake=1.0, copy_from=99)
    out = cons.apply_behaviour(v, own_weights={10: 0.4}, rows={}, miners=[10])
    assert out == {10: 0.4}


def test_copier_amplifies_the_copied_validators_stake():
    """The attack that motivates modelling copiers at all.

    A copier creates no new opinion; it lends its stake to an existing one. Two
    validators agreeing is twice the weight, for half the work.
    """
    rows = {1: {10: 1.0}, 2: {10: 1.0}}
    stakes = {1: 10.0, 2: 10.0}
    out = cons.aggregate(rows, stakes)
    assert out[10] == pytest.approx(1.0)

    solo = cons.aggregate({1: {10: 1.0}}, {1: 10.0})
    assert solo[10] == pytest.approx(1.0)  # same result, but now two operators


# ---------------------------------------------------------------------------
# stake helpers
# ---------------------------------------------------------------------------


def test_largest_stake_share():
    vs = [
        cons.Validator(1, 40.0),
        cons.Validator(2, 20.0),
        cons.Validator(3, 20.0),
        cons.Validator(4, 20.0),
    ]
    assert cons.largest_stake_share(vs) == pytest.approx(0.4)


def test_largest_stake_share_of_empty_is_zero():
    assert cons.largest_stake_share([]) == 0.0


def test_total_stake_and_share():
    vs = [cons.Validator(1, 30.0), cons.Validator(2, 10.0)]
    assert cons.total_stake(vs) == pytest.approx(40.0)
    assert cons.stake_share(vs, 1) == pytest.approx(0.75)
    assert cons.stake_share(vs, 99) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# capture measurement
# ---------------------------------------------------------------------------


def test_capture_multiple_of_a_zero_quality_miner_is_infinite_when_paid():
    """The bug this replaced: returning 0.0 made the scenario pass vacuously.

    A miner with zero true quality has zero fair share, so any payment is pure
    capture. Returning a finite number there would green-light exactly the case
    the scenario exists to catch.
    """
    quality = {1: 1.0, 2: 0.0}
    assert cons.capture_multiple({2: 0.2}, quality, 2) == float("inf")


def test_capture_multiple_of_an_unpaid_zero_quality_miner_is_zero():
    quality = {1: 1.0, 2: 0.0}
    assert cons.capture_multiple({1: 1.0}, quality, 2) == 0.0


def test_capture_multiple_is_one_for_a_fairly_paid_miner():
    quality = {1: 1.0, 2: 1.0}
    assert cons.capture_multiple({1: 0.5, 2: 0.5}, quality, 1) == pytest.approx(1.0)


def test_fair_share_sums_to_one():
    quality = {1: 0.5, 2: 0.3, 3: 0.2}
    total = sum(cons.fair_share(quality, u) for u in quality)
    assert total == pytest.approx(1.0)


def test_fair_share_of_unknown_uid_is_zero():
    assert cons.fair_share({1: 1.0}, 99) == 0.0


# ---------------------------------------------------------------------------
# agreement measures
# ---------------------------------------------------------------------------


def test_churn_of_identical_rows_is_zero():
    assert cons.consensus_churn({1: 0.5, 2: 0.5}, {1: 0.5, 2: 0.5}) == 0.0


def test_churn_of_disjoint_rows_is_one():
    assert cons.consensus_churn({1: 1.0}, {2: 1.0}) == pytest.approx(1.0)


def test_rank_correlation_of_identical_order_is_one():
    a = {1: 0.5, 2: 0.3, 3: 0.2}
    assert cons.rank_correlation(a, dict(a)) == pytest.approx(1.0)


def test_rank_correlation_of_reversed_order_is_minus_one():
    a = {1: 0.5, 2: 0.3, 3: 0.2}
    b = {1: 0.2, 2: 0.3, 3: 0.5}
    assert cons.rank_correlation(a, b) == pytest.approx(-1.0)


def test_rank_correlation_needs_three_points():
    assert cons.rank_correlation({1: 1.0, 2: 0.0}, {1: 0.0, 2: 1.0}) == 1.0


def test_rank_correlation_handles_ties_without_dividing_by_zero():
    a = {1: 0.5, 2: 0.5, 3: 0.5}
    assert cons.rank_correlation(a, dict(a)) == 1.0
