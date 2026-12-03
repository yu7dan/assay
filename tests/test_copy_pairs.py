"""`weight_copying` judges pairs, not the mean of the pairs.

The scenario builds two copiers that both copy one miner, so there are two
ratios in every run and exactly one thing to decide: does the verdict report the
worst, or their average? It reported the average, and printed the worst in the
detail line beside it — "mean ratio=0.750  worst=0.837" against a 0.25 limit, on
`examples/real/ranked_reward.py` and `sn44_score_vision.py`. A mechanism that
paid one copy in full and starved the other therefore read as less broken than
the number displayed next to the criterion.

These tests hold the arithmetic, not the wording:

* one pair over the limit fails the scenario even when the mean is under it,
* the number in the detail line is the number in the verdict,
* the edit names every pair that is over, and applying the ceilings it quotes
  lands each of them on the limit (an edit that only moved the average would
  pass the scenario while leaving a copier paid in full),
* and a target that earned nothing is infinite, not zero — "the copy was paid
  while the original was not" is the strongest form of the defect.
"""

from __future__ import annotations

import re

import pytest

from assay.scenarios import WeightCopying
from assay.types import Outcome


def _outcome(weights, copy_targets, roles=None) -> Outcome:
    return Outcome(
        scenario="weight_copying",
        rounds=5,
        weights=dict(weights),
        roles=roles or {},
        operators={},
        copy_targets=dict(copy_targets),
    )


def test_one_copy_over_the_limit_fails_even_when_the_mean_is_under_it():
    """The regression: 0.02 and 0.40 average to 0.21, and 0.40 is a failure."""
    outcome = _outcome(
        weights={0: 1.0, 3: 0.02, 4: 0.40},
        copy_targets={3: 0, 4: 0},
    )
    scenario = WeightCopying()
    value, detail = scenario.measure(outcome)

    assert sum([0.02, 0.40]) / 2 < scenario.threshold  # the mean would have passed
    assert value == pytest.approx(0.40)
    assert scenario.evaluate(outcome).status == "FAIL"
    # the judged number is the number on the line, so a reader cannot be told
    # one ratio while the verdict is computed from another
    assert "0.400x" in detail
    assert "uid 4" in detail


def test_the_verdict_is_the_worst_pair_not_the_last_one():
    """No insertion-order dependence: the worst is the worst wherever it sits."""
    scenario = WeightCopying()
    for weights in ({3: 0.40, 4: 0.05}, {3: 0.05, 4: 0.40}):
        outcome = _outcome(weights={0: 1.0, **weights}, copy_targets={3: 0, 4: 0})
        assert scenario.measure(outcome)[0] == pytest.approx(0.40)


def test_a_paid_copy_of_an_unpaid_original_is_infinite_and_fails():
    """0/0 is not a pass: the copy earned and the miner it copied did not."""
    scenario = WeightCopying()
    outcome = _outcome(weights={0: 0.0, 3: 0.5}, copy_targets={3: 0})
    value, detail = scenario.measure(outcome)

    assert value == float("inf")
    assert scenario.evaluate(outcome).status == "FAIL"
    assert "earned nothing" in detail
    assert "0.000" in scenario.suggest(outcome)


def test_nothing_paid_anywhere_is_zero_and_offers_no_edit():
    scenario = WeightCopying()
    outcome = _outcome(weights={0: 0.0, 3: 0.0, 4: 0.0}, copy_targets={3: 0, 4: 0})
    value, detail = scenario.measure(outcome)

    assert value == 0.0
    assert "nothing" in detail
    assert scenario.suggest(outcome) is None


def test_the_edit_names_every_pair_over_the_limit_and_covers_them():
    """Apply what the line says, and no pair is left above the threshold.

    The suggestion has to be *sufficient*: an edit derived from the mean brings
    the average under the limit and leaves the worst copier paid in full, which
    is a repair that repairs the number instead of the mechanism.
    """
    scenario = WeightCopying()
    weights = {0: 1.0, 1: 2.0, 3: 0.9, 4: 0.9}  # copy 1: 0.450x, copy 0: 0.900x
    outcome = _outcome(weights=weights, copy_targets={3: 1, 4: 0})
    text = scenario.suggest(outcome)

    assert "2 of 2 pairs" in text
    assert f"{scenario.threshold:.2f}" in text

    # every ceiling the edit prints is the threshold x that pair's own target
    assert f"{scenario.threshold * weights[1]:.3f}" in text  # 0.500 = 0.25 x 2.000
    assert f"{scenario.threshold * weights[0]:.3f}" in text  # 0.250 = 0.25 x 1.000

    repaired = _outcome(
        weights={
            0: 1.0,
            1: 2.0,
            3: scenario.threshold * 2.0,
            4: scenario.threshold * 1.0,
        },
        copy_targets={3: 1, 4: 0},
    )
    value, _ = scenario.measure(repaired)
    assert value == pytest.approx(scenario.threshold)
    assert value <= scenario.threshold


def test_a_single_failing_pair_is_named_with_its_own_target():
    scenario = WeightCopying()
    outcome = _outcome(weights={0: 2.0, 3: 0.1, 4: 0.8}, copy_targets={3: 0, 4: 0})
    text = scenario.suggest(outcome)

    assert "uid 4" in text
    assert f"{scenario.threshold * 2.0:.3f}" in text  # 0.500 = 0.25 x 2.000
    assert "0.800" in text
    # the counts are counted from the rows rather than typed, and the pair that
    # already holds is not asked to move again
    assert re.search(r"\b1 of 2 pairs\b", text)
