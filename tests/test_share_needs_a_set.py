"""A top-1 share is only a reading when at least two miners were paid.

``top1_of_earning`` is the largest paid miner's share of the paid set. At the two
sizes below two it is fixed before the chain is read: nobody paid gives 0/0,
recorded as 0.0, and exactly one paid miner holds 1/1 by definition. Both are
correct arithmetic and neither is an observation about concentration.

On 2026-12-01 the report used them as observations anyway. Netuid 14 read
``0 · 2 · 1 · 3 · 2`` paid miners with top-1 ``0.0 · 0.599 · 1.0 · 0.597 ·
0.890``, and the Moving table printed ``0.0%–100.0%`` as its "lowest and highest
share seen" — a range whose low end was a read with no paid set and whose high
end was a read with one. Beside it, ``0.0% → 89.0%`` was labelled "more
concentrated", which describes the size of the set, not who captured what.
Netuid 11 had the same shape from two reads at zero.

Netuid 9, 17 and 120 paid exactly one miner on every read, so their top-1 was
1.0 on every read, and the Unchanged section counted them under "held their
structure" alongside subnets that were actually measured.

So these tests hold: a share at a set of zero or one is ``None`` rather than a
number, the range drops those reads and says how many it used, a Δ that needs
one of them is not reported, and the summary and the section below it still
describe the same subnets.
"""

from __future__ import annotations

from assay import render_report
from assay.history import (
    MIN_PAID_FOR_SHARE,
    STABLE_READING,
    Trend,
    reading_breakdown_sentence,
    render_trend_json,
    render_report as render_markdown,
    share,
    share_delta,
    stable_breakdown,
    unchanged_sentences,
)


def make(netuid=1, name="Test", *, series, top1s, points=None) -> Trend:
    assert len(series) == len(top1s)
    return Trend(
        netuid=netuid,
        name=name,
        points=points if points is not None else len(series),
        span_days=2.0,
        first_ts=0.0,
        last_ts=172800.0,
        earning_now=series[-1],
        earning_then=series[0],
        top1_now=top1s[-1],
        top1_then=top1s[0],
        gini_now=0.3,
        gini_then=0.3,
        retained_uids=4,
        new_uids=0,
        top1_min=min(top1s),
        top1_max=max(top1s),
        earning_min=min(series),
        earning_max=max(series),
        block_then=9_611_770,
        block_now=9_626_311,
        paid_series=tuple(series),
        top1_series=tuple(top1s),
    )


#: netuid 14 as recorded: nobody paid, then two, then one, then three, then two.
CACHEON = dict(series=(0, 2, 1, 3, 2), top1s=(0.0, 0.599, 1.0, 0.597, 0.890))
#: netuid 11: two reads at zero before any miner was paid at all.
TRAJECTORY = dict(series=(0, 0, 2, 2, 2), top1s=(0.0, 0.0, 0.751, 0.667, 0.576))


def test_min_paid_for_share_is_two_and_says_why():
    """The constant is arithmetic, not a tolerance — pinned so a later "let's
    allow one" cannot arrive without the docstring beside it changing."""
    assert MIN_PAID_FOR_SHARE == 2


def test_a_read_that_paid_nobody_has_no_share():
    t = make(**CACHEON)
    assert t.top1_then_share is None
    assert t.top1_now_share == 0.890
    assert t.delta_top1_share is None


def test_a_read_that_paid_one_miner_has_no_share():
    """1.0 from a set of one is the definition of the set, not a measurement."""
    one = make(netuid=9, series=(1, 1, 1, 1, 1), top1s=(1.0, 1.0, 1.0, 1.0, 1.0))
    assert one.top1_now_share is None
    assert one.top1_then_share is None
    assert one.delta_top1_share is None
    assert one.shares_comparable is False


def test_the_window_range_drops_the_forced_reads_and_counts_the_rest():
    t = make(**CACHEON)
    # 0.0 (no set) and 1.0 (set of one) are out; 0.599, 0.597, 0.890 are in.
    assert t.top1_range == "59.7%–89.0% (3 of 5 reads)"


def test_the_window_range_says_nothing_when_no_read_could_hold_a_share():
    t = make(netuid=17, series=(1, 1, 1, 1, 1), top1s=(1.0, 1.0, 1.0, 1.0, 1.0))
    assert t.top1_range == "—"


def test_a_range_over_every_read_carries_no_parenthetical():
    t = make(
        netuid=28,
        series=(120, 120, 114, 113, 120),
        top1s=(0.227, 0.104, 0.454, 0.208, 0.075),
    )
    assert t.top1_range == "7.5%–45.4%"


def test_a_set_that_grew_from_nobody_is_not_called_more_concentrated():
    """"More concentrated" would compare 0.0% — a set of zero — with 89.0%."""
    assert make(**CACHEON).reading == "more paid miners, no share to compare against"
    assert make(**TRAJECTORY).reading == "more paid miners, no share to compare against"


def test_a_share_that_moved_inside_sets_of_two_or_more_still_reads():
    """The fix must not swallow the real case: netuid 25 went 25.4% → 70.1%."""
    t = make(
        netuid=25,
        series=(9, 9, 9, 10, 11),
        top1s=(0.254, 0.295, 0.284, 0.254, 0.701),
    )
    assert t.delta_top1_share is not None
    assert t.reading == "mixed — more miners, but more concentrated"


def test_a_falling_count_with_an_uncomparable_share_keeps_the_count_claim():
    """The count was measured at both ends; only the share was not."""
    t = make(netuid=99, series=(4, 3, 2, 1, 1), top1s=(0.4, 0.5, 0.7, 1.0, 1.0))
    assert t.delta_top1_share is None
    assert t.reading == "fewer paid miners"


def test_markdown_and_html_both_blank_the_share_they_cannot_read():
    t = make(**CACHEON)
    md = render_markdown([t], as_of="2026-12-01")
    html = render_report.render([t], as_of="2026-12-01")
    for page in (md, html):
        assert "0.0% → 89.0%" not in page
        assert "— → 89.0%" in page
        # the old range took its low end from a read with no paid set
        assert "0.0%–100.0%" not in page


def test_the_two_renderers_print_the_same_share_pair():
    t = make(**CACHEON)
    md = render_markdown([t], as_of="2026-12-01")
    html = render_report.render([t], as_of="2026-12-01")
    pair = f"{share(t.top1_then_share)} → {share(t.top1_now_share)}"
    assert md.count(pair) == 1
    assert html.count(pair) == 1


def test_the_formatters_are_the_only_place_the_dash_is_written():
    assert share(None) == "—"
    assert share_delta(None) == "—"
    assert share(0.8902) == "89.0%"
    assert share_delta(-0.211) == "-21.1%"


def test_json_reports_null_rather_than_zero_for_an_unreadable_share():
    import json

    pair = json.loads(render_trend_json(make(**CACHEON)))
    assert pair["top1_share"]["then"] is None
    assert pair["top1_share"]["delta"] is None
    assert pair["top1_share"]["comparable"] is False
    assert pair["top1_share"]["now"] is not None


def test_a_set_of_one_is_not_counted_as_holding_its_structure():
    """9, 17 and 120 paid one miner on every read; 1.0 is what a set of one is."""
    one = [
        make(netuid=n, name=f"one-{n}", series=(1, 1, 1, 1, 1), top1s=(1.0,) * 5)
        for n in (9, 17, 120)
    ]
    held = [
        make(netuid=n, name=f"held-{n}", series=(5, 4, 5, 5, 5),
             top1s=(0.2, 0.21, 0.2, 0.2, 0.21))
        for n in (116, 8)
    ]
    buckets = stable_breakdown(one + held)
    assert {t.netuid for t in buckets["one"]} == {9, 17, 120}
    assert {t.netuid for t in buckets["held"]} == {116, 8}

    text = " ".join(unchanged_sentences(one + held))
    assert "3 paid exactly one miner on every read" in text
    assert "2 subnet(s) finished the window" in text


def test_the_summary_and_the_section_count_the_same_subnets():
    """Every bucket the stable reading covers is named, and the counts add up."""
    trends = (
        [make(netuid=n, series=(1, 1, 1, 1, 1), top1s=(1.0,) * 5) for n in (9, 17, 120)]
        + [make(netuid=n, series=(0, 0, 0, 0, 0), top1s=(0.0,) * 5) for n in (10, 20)]
        + [make(netuid=116, series=(5, 5, 5, 5, 5), top1s=(0.2,) * 5)]
        + [make(netuid=42, series=(5, 5, 5, 5, 6), top1s=(0.2,) * 5)]
    )
    assert all(t.reading == STABLE_READING for t in trends)
    buckets = stable_breakdown(trends)
    assert sum(len(v) for v in buckets.values()) == len(trends)

    sentence = reading_breakdown_sentence(trends)
    assert sentence.startswith(f"Of the {len(trends)} subnets")
    for n, phrase in (
        (3, "paid exactly one miner on every read"),
        (2, "paid no miner on any read"),
        (1, "held their structure"),
        (1, "gained paid miners while the share held"),
    ):
        assert f"{n} {phrase}" in sentence


def test_a_window_end_with_no_share_is_not_called_held():
    """1 → 3 → 1 moved no endpoint, but neither end could hold a share."""
    t = make(netuid=77, series=(1, 3, 2, 1, 1), top1s=(1.0, 0.4, 0.6, 0.9, 1.0))
    assert t.reading == STABLE_READING
    buckets = stable_breakdown([t])
    assert [x.netuid for x in buckets["uncompared"]] == [77]
    assert not buckets["held"]
    assert "no share to compare" in reading_breakdown_sentence([t])


def test_the_two_pages_round_a_delta_the_same_way():
    """The same store printed "+0.0%" in markdown and "0.0%" in HTML.

    A delta under half a tenth of a point is not a direction, and both renderers
    now say so with the same string — the rounding rule lives in `share_delta`,
    not in each writer.
    """
    flat = make(
        netuid=5,
        series=(242, 239, 241, 243, 240),
        top1s=(0.007, 0.0071, 0.0069, 0.007, 0.0070),
    )
    md = render_markdown([flat], as_of="2026-12-01")
    html = render_report.render([flat], as_of="2026-12-01")
    assert share_delta(flat.delta_top1_share) == "0.0%"
    assert "+0.0%" not in md
    assert "+0.0%" not in html
    assert "| 0.0% |" in md
    assert ">0.0%<" in html
