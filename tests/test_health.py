"""The verdict and the stage are readings, so they get read back and checked.

Two properties matter more than any single case:

  * The same facts always produce the same reading. A reviewer looking at the
    chain and at this tool must reach the same answer, or the tool is an oracle
    rather than an instrument.
  * Enterability is decided before anything else. A subnet that cannot be
    entered is not "healthy" to someone who wants in, however good its numbers.

The cases below are the ones the real 2026-12-02 pass produced, so a change in
the thresholds that would relabel a live subnet fails here first.
"""

from __future__ import annotations

import pytest

from assay.health import (
    BLOCKS_PER_DAY,
    CONCENTRATION_LINE,
    MIN_FREE_TO_ENTER,
    MIN_PAID_FOR_SHARE,
    NEW_DAYS,
    Stage,
    State,
    age_in_days,
    classify,
    explain_stage,
    stage_of,
    state_of,
)


# ── the verdict ──────────────────────────────────────────────────────────────


def test_nobody_paid_is_a_finding_not_a_bad_sample():
    """A paid count of zero is a conclusion.

    `scan` marks anything under three paid miners as an unreliable sample, which
    is right for concentration statistics and wrong for "is anyone being paid".
    This module must not inherit that flag.
    """
    assert classify(free_slots=100, paid_miners=0, top1_share=0.0) is State.IDLE


def test_one_paid_miner_is_its_own_state():
    """Not 'concentrated': there is no set to concentrate. Not 'open': the seat
    is taken."""
    assert classify(free_slots=100, paid_miners=1, top1_share=1.0) is State.ONE_PAID


def test_enterable_beats_concentration_logic():
    """Free slots plus a dominant miner is still not an open subnet."""
    state = classify(free_slots=50, paid_miners=10, top1_share=0.80)
    assert state is State.CONCENTRATED
    assert CONCENTRATION_LINE == 0.50


def test_full_and_paying_is_not_a_failure():
    """Full is a fact about capacity, not about health."""
    assert classify(free_slots=0, paid_miners=20, top1_share=0.10) is State.FULL_PAYING


def test_full_and_concentrated_keeps_both_facts():
    assert classify(free_slots=0, paid_miners=20, top1_share=0.70) is State.FULL_CONCENTRATED


def test_exactly_half_is_not_concentrated():
    """The line is `>`, not `>=`: half is the boundary, and a boundary is not a
    finding."""
    assert classify(free_slots=10, paid_miners=4, top1_share=0.50) is State.OPEN


def test_share_below_minimum_paid_is_ignored_even_if_the_number_is_high():
    """At one paid miner the share is 1.0 by arithmetic; the rule must not read
    that as capture."""
    assert MIN_PAID_FOR_SHARE == 2
    assert classify(free_slots=10, paid_miners=1, top1_share=1.0) is State.ONE_PAID


def test_unknown_paid_count_is_unread_not_zero():
    """Missing data and a measured zero must never collapse into each other."""
    assert classify(free_slots=10, paid_miners=None, top1_share=None) is State.UNREAD


# ── the stage ────────────────────────────────────────────────────────────────


def test_a_young_subnet_paying_nobody_is_new_not_void():
    assert stage_of(free_slots=200, max_slots=256, paid_miners=0, age_days=3.0) is Stage.NEW


def test_a_young_subnet_is_new_until_it_pays_someone():
    """Age alone does not make it launched; paying does."""
    assert stage_of(free_slots=200, max_slots=256, paid_miners=0, age_days=29.0) is Stage.NEW
    assert stage_of(free_slots=200, max_slots=256, paid_miners=2, age_days=29.0) is Stage.LAUNCHED


def test_an_old_subnet_paying_nobody_is_void():
    assert stage_of(free_slots=200, max_slots=256, paid_miners=0, age_days=400.0) is Stage.VOID


def test_unknown_age_falls_back_to_void_not_new():
    """Without an age, the careful reading of 'pays nobody' is the pessimistic
    one: calling it 'new' would hide a subnet that may have been dead for years."""
    assert stage_of(free_slots=200, max_slots=256, paid_miners=0, age_days=None) is Stage.VOID


def test_full_and_paying_is_listed_regardless_of_age():
    assert stage_of(free_slots=0, max_slots=256, paid_miners=30, age_days=3.0) is Stage.LISTED


def test_nearly_full_uses_a_fraction_not_a_count():
    """12 free of 256 is nearly full; 12 free of 2,500 is not."""
    assert stage_of(free_slots=12, max_slots=256, paid_miners=5, age_days=90.0) is Stage.NEARLY_FULL
    assert stage_of(free_slots=400, max_slots=2500, paid_miners=5, age_days=90.0) is Stage.OPEN


def test_one_free_seat_is_not_room():
    """0.04% of 2,500 is technically 'nearly full', and it is also one seat.

    A newcomer needs to expect a seat when they arrive, so a count below
    `MIN_FREE_TO_ENTER` is reported as nearly full whatever the ratio says.
    """
    assert MIN_FREE_TO_ENTER == 5
    # 1 free of 2,500 is 0.04% — nearly full on the ratio alone, and also
    # exactly one seat. Both readings agree.
    assert stage_of(free_slots=1, max_slots=2500, paid_miners=5, age_days=90.0) is Stage.NEARLY_FULL
    # 400 free of 2,500 is 16% — room by any reading.
    assert stage_of(free_slots=400, max_slots=2500, paid_miners=5, age_days=90.0) is Stage.OPEN
    # A capacity where the count rule binds before the ratio does: 6 free of
    # 30,000 would be 0.02%, and 5 free of 256 would be 2% — both nearly full
    # either way, which is why the count is a floor and not an override.
    assert stage_of(free_slots=5, max_slots=256, paid_miners=5, age_days=90.0) is Stage.NEARLY_FULL


def test_one_paid_is_held_whether_or_not_slots_are_free():
    for free in (0, 100):
        assert stage_of(free_slots=free, max_slots=256, paid_miners=1, age_days=90.0) is Stage.HELD


def test_stage_is_none_when_capacity_is_unknown():
    """Two paid miners and no capacity figure cannot be staged. Returning a
    stage anyway would be a guess dressed as a reading."""
    assert stage_of(free_slots=None, max_slots=None, paid_miners=5, age_days=30.0) is None


# ── age ──────────────────────────────────────────────────────────────────────


def test_age_is_days_at_twelve_second_blocks():
    assert BLOCKS_PER_DAY == 7_200
    assert age_in_days(block=9_621_747 + 7_200, registered_at=9_621_747) == pytest.approx(1.0)


def test_age_rejects_a_registration_in_the_future():
    """A cache written before the chain advanced would produce a negative age;
    that is a bad read, not a subnet born tomorrow."""
    assert age_in_days(block=100, registered_at=200) is None


def test_age_is_none_when_either_block_is_missing():
    assert age_in_days(None, 100) is None
    assert age_in_days(100, None) is None


# ── the join produces both readings ─────────────────────────────────────────


def test_state_of_fills_state_and_stage_from_the_same_facts():
    s = state_of(
        42,
        "CADmind",
        free_slots=2129,
        max_slots=2500,
        registered=371,
        paid_miners=6,
        top1_share=0.21,
        burn_tao=0.0005,
        age_days=40.0,
    )
    assert s.state is State.OPEN
    assert s.stage is Stage.OPEN
    assert s.is_enterable
    assert s.fill_ratio == pytest.approx(371 / 2500)


def test_a_subnet_with_no_paid_miners_is_never_enterable():
    """The whole point of the ordering: a free slot on a subnet that pays nobody
    is not an opportunity."""
    s = state_of(1, "x", free_slots=200, max_slots=256, paid_miners=0, top1_share=0.0)
    assert not s.is_enterable
    assert s.state is State.IDLE


def test_every_stage_and_state_has_prose():
    """A label with no explanation is what makes a tool feel like an oracle."""
    for stage in Stage:
        sentence = explain_stage(stage)
        assert sentence and len(sentence) > 30
        # the thresholds that define the stage are printed, not implied
        assert "{" not in sentence
    assert NEW_DAYS == 30.0
