"""The band that turns a top-1 delta into a word, and the page that never stated it.

`_reading_of` has always decided "more concentrated" with two numbers — a rise
had to clear ten points, a fall two. They were literals inside the function and
no page printed them, so a reader met netuid 24's `+2.5%` beside "fewer paid
miners" with nothing to say why 2.5 points is not a direction, while 0.9.12's
own changelog entry claims this project refuses to choose such a tolerance at
all. The band is a reporting convention, not a measurement, and a convention a
reader cannot see is indistinguishable from a number that was invented.

These tests hold two things: the labels follow the named constants, and the
sentence both pages print names the same constants.
"""
from __future__ import annotations

from assay import history, render_report
from assay.history import (
    Trend,
    _reading_of,
    direction_band_sentence,
    render_report as render_markdown,
)


def make(netuid=1, name="Test", *, earning_then=10, earning_now=10,
         top1_then=0.20, top1_now=0.20, points=4, span=1.5) -> Trend:
    """A Trend whose window range is its endpoints, like the fixtures next door."""
    return Trend(
        netuid=netuid, name=name, points=points, span_days=span,
        first_ts=0.0, last_ts=span * 86400,
        earning_now=earning_now, earning_then=earning_then,
        top1_now=top1_now, top1_then=top1_then,
        gini_now=0.3, gini_then=0.3, retained_uids=8, new_uids=1,
        top1_min=min(top1_then, top1_now), top1_max=max(top1_then, top1_now),
        earning_min=min(earning_then, earning_now),
        earning_max=max(earning_then, earning_now),
    )


# --------------------------------------------------------------------------
# the band decides the word


def test_a_move_inside_the_band_is_not_a_direction():
    # +8 points and +5 points: both print a delta, neither earns a word.
    assert _reading_of(10, 10, 0.20, 0.28) is None
    assert _reading_of(10, 10, 0.20, 0.25) is None


def test_a_rise_past_the_band_is_more_concentrated():
    assert _reading_of(10, 10, 0.20, 0.31) == "more concentrated"


def test_a_fall_past_the_band_is_less_concentrated():
    assert _reading_of(10, 10, 0.20, 0.17) == "less concentrated"


def test_a_fall_smaller_than_the_rise_band_needs_only_its_own_band():
    """The asymmetry, pinned: -5 points is a direction, +5 points is not.

    This is the part a reader is most likely to misread, so it is stated on the
    page and fixed here — not because it is obviously right, but because a
    convention that can move without anyone noticing is the defect.
    """
    assert _reading_of(10, 10, 0.20, 0.15) == "less concentrated"
    assert _reading_of(10, 10, 0.20, 0.25) is None


def test_the_labels_read_the_named_constants(monkeypatch):
    """Retune the constants and the words must follow — no second literal."""
    monkeypatch.setattr(history, "TOP1_RISE_BAND", 0.02)
    monkeypatch.setattr(history, "TOP1_FALL_BAND", 0.05)
    assert _reading_of(10, 10, 0.20, 0.23) == "more concentrated"  # +3, above 2
    assert _reading_of(10, 10, 0.20, 0.17) is None  # -3, inside 5


# --------------------------------------------------------------------------
# the sentence both pages print


def test_the_sentence_names_the_bands_the_code_applies(monkeypatch):
    default = direction_band_sentence()
    assert "10 points" in default
    assert "2 points" in default

    monkeypatch.setattr(history, "TOP1_RISE_BAND", 0.25)
    monkeypatch.setattr(history, "TOP1_FALL_BAND", 0.05)
    retuned = direction_band_sentence()
    assert "25 points" in retuned
    assert "5 points" in retuned


def test_the_sentence_says_the_bands_are_a_convention_not_a_measurement():
    sentence = direction_band_sentence()
    assert "own line" in sentence
    assert "CSV" in sentence


def test_both_pages_print_the_sentence():
    trend = make(24, "ms.computer", earning_then=978, earning_now=867,
                 top1_then=0.0069, top1_now=0.0317)
    md = render_markdown([trend], as_of="2026-12-02", color=False)
    page = render_report.render([trend], as_of="2026-12-02")
    assert "more than **10 points**" in md
    assert "<b>10 points</b>" in page
    # Both, or a reader on one page is told a rule the other does not state.
    for text in (md, page):
        assert "own line for when the word is worth printing" in text


# --------------------------------------------------------------------------
# the row that made the gap visible


def test_netuid_24s_2_5_point_rise_is_not_called_more_concentrated():
    """The real row: 978 -> 867 paid miners, top-1 0.69% -> 3.17% (+2.5 points).

    The label is about the count, and the share moved less than the rise band —
    which the page now says out loud instead of leaving to be inferred.
    """
    assert _reading_of(978, 867, 0.0069, 0.0317) == "fewer paid miners"
    assert 0.0317 - 0.0069 < history.TOP1_RISE_BAND


def test_the_trend_label_and_the_helper_agree():
    trend = make(24, "ms.computer", earning_then=978, earning_now=867,
                 top1_then=0.0069, top1_now=0.0317)
    assert trend.reading == _reading_of(978, 867, 0.0069, 0.0317)
