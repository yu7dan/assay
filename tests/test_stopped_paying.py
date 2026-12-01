"""A paid set that emptied is not a rounding step on the way down.

On 2026-12-02 the panel's largest structural event printed as ``-3``. netuid 2
read ``3 · 3 · 2 · 2 · 10 · 0`` paid miners across six passes, so the window's
delta was 0 - 3, and the row carried the same label as netuid 18 falling 33 to
32. At the last read 249 miners were registered and seven validators, and a live
re-read hours later found the same state: zero earning, every unit of emission
going to validators. Ten paid miners to none is the observation; -3 is what the
difference between the two endpoints happens to equal.

Nothing here is a chosen constant. The label is the arithmetic of zero. What it
needed was the guard that separates "the payout is zero" from "the read came
back empty" — the distinction 0.9.33 exists to keep — because without it the
block-1 rows that 0.9.33 removed would have been reported as subnets that
stopped paying.
"""
from __future__ import annotations

from assay import render_report
from assay.history import (
    MIN_POINTS_FOR_TREND,
    REVERSAL_CLOSING,
    REVERSAL_HEADING,
    REVERSAL_INTRO,
    READING_SUMMARY,
    STABLE_READING,
    STOPPED_PAYING,
    Trend,
    _is_narrowing,
    reading_breakdown,
    render_report as render_markdown,
    reversal_sentences,
    stable_breakdown,
    stopped_paying_sentence,
)


def series(*paids, registered=249, top1=None, name="Test", netuid=2) -> Trend:
    """A Trend whose paid-side series is exactly the one given."""
    tops = top1 if top1 is not None else tuple(0.3 for _ in paids)
    assert len(tops) == len(paids)
    span = 2.5
    return Trend(
        netuid=netuid, name=name, points=len(paids), span_days=span,
        first_ts=0.0, last_ts=span * 86400,
        earning_now=paids[-1], earning_then=paids[0],
        top1_now=tops[-1], top1_then=tops[0],
        gini_now=0.3, gini_then=0.3, retained_uids=0, new_uids=0,
        top1_min=min(tops), top1_max=max(tops),
        earning_min=min(paids), earning_max=max(paids),
        registered_now=registered,
        paid_series=tuple(paids), top1_series=tuple(tops),
    )


# the real series: 249 miners registered at the last read, ten paid at the one
# before it
DANILABS = series(
    3, 3, 2, 2, 10, 0,
    name="DaniLabs",
    top1=(0.336, 0.338, 0.505, 0.503, 0.124, 0.0),
)

# the contrast: a subnet that lost a miner and kept paying the rest
ZEUS = series(33, 33, 33, 33, 33, 32, name="Zeus", netuid=18)


def test_an_emptied_paid_set_gets_its_own_reading():
    assert DANILABS.stopped_paying
    assert DANILABS.reading == STOPPED_PAYING
    # the value the table used to print as the whole story
    assert DANILABS.delta_earning == -3


def test_losing_one_miner_is_still_the_old_label():
    """The label draws a line at zero, not at a magnitude."""
    assert not ZEUS.stopped_paying
    assert ZEUS.reading == "fewer paid miners"


def test_a_read_that_came_back_empty_is_not_a_subnet_that_stopped_paying():
    """Without the registered-count guard this is the 0.9.33 defect again.

    Three reads with no neurons at all would satisfy "paid nothing at the last
    read, paid something earlier" if the earlier reads were poisoned rows. The
    label has to be a fact about the payout, and a zero registered count says
    the read itself has nothing to report.
    """
    empty = series(3, 3, 2, 2, 10, 0, registered=0)
    assert not empty.stopped_paying
    assert empty.reading == "fewer paid miners"


def test_a_subnet_that_never_paid_keeps_its_own_bucket():
    """The other zero. Nobody paid on any read is not "stopped"."""
    never = series(0, 0, 0, 0, 0, 0, registered=250)
    assert never.paid_nobody
    assert not never.stopped_paying
    assert never.reading == STABLE_READING
    assert stable_breakdown([never])["nobody"] == [never]


def test_it_is_not_counted_as_held():
    buckets = stable_breakdown([DANILABS])
    assert all(rows == [] for rows in buckets.values())


def test_the_summary_sentence_leads_with_it():
    """The one clause a reader who stops early reads."""
    parts = reading_breakdown([DANILABS, ZEUS])
    assert parts[0] == (1, "stopped paying their miners entirely")
    assert sum(n for n, _ in parts) == 2


def test_the_phrase_table_and_the_hoist_use_the_same_string():
    """A second spelling of the phrase would split the count in two."""
    assert dict(READING_SUMMARY)[STOPPED_PAYING] == (
        "stopped paying their miners entirely"
    )
    parts = dict((phrase, n) for n, phrase in reading_breakdown([DANILABS]))
    assert parts == {"stopped paying their miners entirely": 1}


def test_the_definition_names_the_numbers_it_used():
    sentence = stopped_paying_sentence([DANILABS])
    assert "10 paid at an earlier read" in sentence
    assert "249 miners still registered" in sentence
    assert "netuid 2" in sentence


def test_no_definition_without_a_row():
    """A page must not define a label it does not show."""
    assert stopped_paying_sentence([ZEUS]) == ""
    assert stopped_paying_sentence([]) == ""


def test_a_contraction_is_still_a_contraction():
    """The reversal check asks whether the window moved the other way later.

    A paid set that emptied belongs to the narrowing family; if it were in
    neither family the netuid 2 reversal — five reads that looked like widening,
    a last read with nothing left — would silently stop being reported.
    """
    assert _is_narrowing(STOPPED_PAYING) is True
    reversal = DANILABS.reversal
    assert reversal is not None
    assert reversal[2] == STOPPED_PAYING


def test_both_pages_print_the_label_and_put_it_first():
    trends = [ZEUS, DANILABS]
    md = render_markdown(trends, as_of="2026-12-02", color=False)
    page = render_report.render(trends, as_of="2026-12-02")
    assert STOPPED_PAYING in md
    assert "stopped paying" in page
    assert "10 paid at an earlier read" in md
    assert "10 paid at an earlier read" in page
    # the emptied set is the first row on both pages
    assert md.index("DaniLabs") < md.index("Zeus")
    assert page.index("DaniLabs") < page.index("Zeus")


def test_the_html_has_a_short_label_for_the_cell():
    """The table cell is not a paragraph: READINGS gives it a short form."""
    assert render_report.READINGS[STOPPED_PAYING][0] == "stopped paying"
    assert render_report.READINGS[STOPPED_PAYING][1] == "bad"


# --------------------------------------------------------------------------
# the reversal section, on both pages

def test_the_html_page_carries_the_reversal_section():
    """It was markdown-only, which is the page nobody opens.

    The reversal is the argument for recording instead of sampling: an earlier
    read whose direction the window overturned. The HTML report — the one a
    stranger reaches without cloning anything — did not have the section at all.
    """
    page = render_report.render([DANILABS, ZEUS], as_of="2026-12-02")
    assert REVERSAL_HEADING in page
    assert "the reading is" in page
    assert "<i>supply base widening</i>" in page
    assert REVERSAL_CLOSING in page


def test_both_pages_state_the_same_reversal():
    trends = [DANILABS, ZEUS]
    md = render_markdown(trends, as_of="2026-12-02", color=False)
    page = render_report.render(trends, as_of="2026-12-02")
    assert reversal_sentences(trends)
    for sentence in reversal_sentences(trends):
        assert sentence in md
    # the same wording reaches the HTML page with its emphasis translated
    assert REVERSAL_INTRO in md and REVERSAL_INTRO in page
    assert "after 5 of 6 reads it looked like" in md
    assert "after 5 of 6 reads it looked like" in page


def test_no_reversal_section_without_a_reversal():
    page = render_report.render([ZEUS], as_of="2026-12-02")
    md = render_markdown([ZEUS], as_of="2026-12-02", color=False)
    assert REVERSAL_HEADING not in page
    assert REVERSAL_HEADING not in md
    assert reversal_sentences([ZEUS]) == []


def test_the_threshold_for_a_trend_is_still_three_points():
    """This label did not move the point floor."""
    assert MIN_POINTS_FOR_TREND == 3
