"""Two pages, one report — and the numbers they state about their own window.

Every sentence below used to carry a hand-typed window: "four reads over two
days" in both renderers, "a little over a day" in the empty branch, "over a day
and a half" in the closing paragraph. Four sentences, one quantity, four
answers, all of them stale within a day of being written — because the recorder
adds a pass twice a day and prose does not. Coverage printed the true window a
few lines above the sentence that contradicted it.

These tests hold the shape of the fix: the number comes from the series, and the
summary sentence is a partition of the table it summarises.
"""
from __future__ import annotations

import re

from assay import render_report
from assay.history import (
    READING_SUMMARY,
    STABLE_READING,
    STABLE_SUMMARY,
    Trend,
    reading_breakdown,
    reading_breakdown_sentence,
    stable_breakdown,
    render_report as render_markdown,
    unchanged_sentences,
    window_reach,
)


def make(netuid=1, name="Test", *, earning_then=10, earning_now=10,
         top1_then=0.20, top1_now=0.20, points=4, span=1.5) -> Trend:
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


def narrowed(netuid=2, name="Narrow") -> Trend:
    """Paid set shrinks and top-1 rises past the reading threshold."""
    return make(netuid, name, earning_then=9, earning_now=4,
                top1_then=0.20, top1_now=0.55)


# --------------------------------------------------------------------------
# the window number comes from the series


def test_window_reach_is_the_longest_series_not_a_constant():
    trends = [make(1, points=5, span=2.0), make(2, points=6, span=2.8)]
    assert window_reach(trends) == (6, 2.8)


def test_window_reach_is_none_without_a_series():
    assert window_reach([]) is None


def test_markdown_states_the_window_the_series_has():
    # A different series must produce a different sentence. A typed constant
    # would pass the first assertion below and fail the second.
    short = render_markdown([make(points=4, span=1.5)], as_of="2026-12-01", color=False)
    long = render_markdown([make(points=9, span=7.3)], as_of="2026-12-01", color=False)
    assert "4 reads over 1.5 days" in short
    assert "9 reads over 7.3 days" in long
    assert "4 reads over 1.5 days" not in long


def test_both_pages_state_the_same_window():
    trends = [make(points=9, span=7.3), narrowed()]
    md = render_markdown(trends, as_of="2026-12-01", color=False)
    page = render_report.render(trends, as_of="2026-12-01")
    assert "9 reads over 7.3 days" in md
    assert "9 reads over 7.3 days" in page


def test_no_sentence_still_carries_a_typed_window():
    """The four strings that were typed by hand, gone from both renderers."""
    trends = [make(netuid=3, points=5, span=2.0)]
    for text in (
        render_markdown([narrowed()], as_of="2026-12-01", color=False),
        render_report.render([narrowed()], as_of="2026-12-01"),
        render_markdown(trends, as_of="2026-12-01", color=False),
        render_report.render(trends, as_of="2026-12-01"),
    ):
        assert "four reads over two days" not in text
        assert "a little over a day" not in text
        assert "day and a half" not in text


# --------------------------------------------------------------------------
# the summary sentence is a partition of the table


def test_breakdown_counts_every_subnet_it_is_given():
    trends = [
        make(1),
        make(2, earning_then=9, earning_now=4, top1_then=0.2, top1_now=0.55),
        make(3, earning_then=5, earning_now=9, top1_then=0.5, top1_now=0.2),
    ]
    parts = reading_breakdown(trends)
    assert sum(n for n, _ in parts) == len(trends)


def test_every_reading_the_report_can_print_has_a_summary_phrase():
    """A reading missing from the phrase tables must fail here, not vanish from
    the sentence and silently make it stop adding up."""
    named = {key for key, _ in READING_SUMMARY}
    # The labels trend.reading can return, verbatim from the property, minus the
    # one that is not a single case: STABLE_READING is counted as three buckets.
    assert named == {
        "stopped paying miners",
        "supply base narrowing on both measures",
        "supply base narrowing",
        "fewer paid miners",
        "more concentrated",
        "mixed — more miners, but more concentrated",
        "more paid miners, no share to compare against",
        "supply base widening",
        "less concentrated",
    }
    assert {key for key, _ in STABLE_SUMMARY} == set(stable_breakdown([make()]))
    assert STABLE_READING == make().reading


def test_the_summary_sentence_accounts_for_every_rated_subnet():
    trends = [make(1), narrowed(), make(4, earning_then=3, earning_now=2,
                                       top1_then=0.30, top1_now=0.31)]
    sentence = reading_breakdown_sentence(trends)
    counts = [int(n) for n in re.findall(r"(\d+) ", sentence)]
    assert sum(counts[1:]) == len(trends)


def test_a_subnet_that_paid_nobody_is_not_summarised_as_holding_structure():
    """The 2026-12-01 page printed "Of the 30 subnets with a direction here, 17
    held their structure" over an Unchanged section whose own text says six of
    them have no payout structure to hold. Both readings of that set were on the
    same page, one paragraph apart."""
    silent = make(10, "Pareton", earning_then=0, earning_now=0,
                  top1_then=0.0, top1_now=0.0)
    held = make(1, "Held")
    trends = [held, silent]
    parts = dict((phrase, n) for n, phrase in reading_breakdown(trends))
    assert parts["paid no miner on any read"] == 1
    assert parts["held their structure"] == 1
    assert sum(parts.values()) == len(trends)

    sentence = reading_breakdown_sentence(trends)
    # Both of them used to be counted as "2 held their structure".
    assert "2 held their structure" not in sentence
    assert "1 held their structure" in sentence
    assert "1 paid no miner on any read" in sentence
    # And it cannot call all of them directional either.
    assert "with a direction" not in sentence


def test_the_summary_and_the_unchanged_section_count_the_same_rows():
    """One partition, two readings of it. These drifted apart once; the counts
    in the sentence must be the counts of the sentences under the heading."""
    silent = make(10, "Pareton", earning_then=0, earning_now=0,
                  top1_then=0.0, top1_now=0.0)
    grew = make(42, "CADmind", earning_then=5, earning_now=6,
                top1_then=0.20, top1_now=0.204)
    held = make(1, "Held")
    trends = [held, grew, silent, narrowed()]
    summary = dict((phrase, n) for n, phrase in reading_breakdown(trends))
    section = " ".join(unchanged_sentences(trends))
    for phrase, count, needle in (
        ("held their structure", summary["held their structure"], "finished the window"),
        ("gained paid miners while the share held", summary["gained paid miners while the share held"], "gained paid miners"),
        ("paid no miner on any read", summary["paid no miner on any read"], "paid no miner at all"),
    ):
        assert f"{count} subnet(s)" in section or f"**{count} more" in section
        assert needle in section
        assert phrase in summary


def test_summary_does_not_say_zero_narrowed_above_narrowed_rows():
    """The sentence used to count only narrowed/widened, so it printed
    "0 subnet(s) narrowed" over a table holding six "fewer paid miners" rows."""
    trends = [narrowed()]
    md = render_markdown(trends, as_of="2026-12-01", color=False)
    assert "narrowed on both measures" in md
    assert "0 subnet(s) narrowed" not in md
    assert "0 narrowed" not in md


# --------------------------------------------------------------------------
# Unchanged says what actually happened to each one


def test_a_count_that_moved_is_not_called_moved_by_nothing():
    """42 went 5 -> 6 and 31 went 245 -> 250 under the old heading "moved by
    nothing measurable", which the CSV beside it contradicted."""
    grew = make(42, "CADmind", earning_then=5, earning_now=6,
                top1_then=0.20, top1_now=0.204)
    assert grew.reading == "stable over this window"
    md = render_markdown([grew], as_of="2026-12-01", color=False)
    assert "moved by nothing measurable" not in md
    assert "5 → 6" in md


def test_unchanged_sentences_sum_to_the_stable_set():
    kept = make(1)
    grew = make(2, earning_then=5, earning_now=6, top1_then=0.20, top1_now=0.204)
    silent = make(3, earning_then=0, earning_now=0, top1_then=0.0, top1_now=0.0)
    sentences = unchanged_sentences([kept, grew, silent])
    assert len(sentences) == 3
    assert "1 subnet(s) finished the window with the same paid count" in sentences[0]
    assert "1 subnet(s) gained paid miners" in sentences[1]
    assert "1 more paid no miner at all" in sentences[2]


def test_markdown_moving_table_holds_no_stable_row():
    """A row whose reading says "stable over this window" must not sit under a
    heading that says Moving. The two renderers disagreed on this; the HTML one
    was fixed first and the markdown one kept the second predicate."""
    grew = make(42, "CADmind", earning_then=5, earning_now=6,
                top1_then=0.20, top1_now=0.204)
    md = render_markdown([grew, narrowed()], as_of="2026-12-01", color=False)
    moving = md[md.find("## Moving"):md.find("## Unchanged")]
    assert "Narrow" in moving
    assert "stable over this window" not in moving


def test_html_shows_the_grown_count_too():
    grew = make(42, "CADmind", earning_then=5, earning_now=6,
                top1_then=0.20, top1_now=0.204)
    page = render_report.render([grew], as_of="2026-12-01")
    assert "5 → 6" in page


# --------------------------------------------------------------------------
# which window a sentence is talking about

def test_the_longest_series_is_named_so_a_reader_can_find_it():
    """"6 reads over 2.8 days" was true and unfindable: the only series that
    long is in Unchanged, where the page prints a name and no numbers."""
    trends = [make(1, points=5, span=2.0), make(8, points=6, span=2.8), narrowed()]
    md = render_markdown(trends, as_of="2026-12-01", color=False)
    page = render_report.render(trends, as_of="2026-12-01")
    assert "netuid 8's 6 reads over 2.8 days" in md
    assert "netuid 8&rsquo;s 6 reads over 2.8 days" in page


def test_the_moving_summary_uses_the_rows_in_the_moving_table():
    """The qualifier after a table is about that table. It read the widest
    series on the page — 2.8 days — under a table of 2.0-day rows."""
    trends = [
        make(2, "Narrow", earning_then=9, earning_now=4,
             top1_then=0.20, top1_now=0.55, span=2.0),   # moved, 2.0 days
        make(8, points=6, span=2.8),                     # unchanged, the longest
    ]
    md = render_markdown(trends, as_of="2026-12-01", color=False)
    page = render_report.render(trends, as_of="2026-12-01")
    assert "Over 2.0 days this is not a finding about the network" in md
    assert "Over 2.0 days this is not a finding about the network" in page
    assert "Over 2.8 days this is not a finding" not in md
