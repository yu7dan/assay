"""The Δ in a row is two reads, and the page presented it as the window.

Coverage states the window in days and blocks; the Moving table states each row's
first and last paid count and their difference. Both are true, and a reader puts
them together into a claim neither makes — that the paid set changed *over* those
two days. On this store it usually did not: netuid 24's series is 978, 957, 943,
951, 867 and netuid 5's is 242, 239, 241, 243, 240, and both rows printed a small
negative Δ that reads like a direction.

The fix is not a trend flag — that needs a tolerance, and a tolerance is a number
this project would be choosing. It is the readings themselves: every read of the
count, in order, beside the Δ made from two of them.

So these tests hold: the column exists in both renderers, it carries every read
rather than a summary of them, a hand-built Trend does not invent one, and the
counted sentence in the summary agrees with the rows above it.
"""

from __future__ import annotations

import dataclasses
import re

from assay import render_report
from assay.history import Trend, render_report as render_markdown, unfresh_sentence


def make(netuid=1, name="Test", *, series=(10, 9, 9, 8, 4), points=None,
         top1_then=0.20, top1_now=0.55) -> Trend:
    series = tuple(series)
    return Trend(
        netuid=netuid, name=name, points=points if points is not None else len(series),
        span_days=2.0, first_ts=0.0, last_ts=172800.0,
        earning_now=series[-1], earning_then=series[0],
        top1_now=top1_now, top1_then=top1_then,
        gini_now=0.3, gini_then=0.3, retained_uids=4, new_uids=0,
        top1_min=min(top1_then, top1_now), top1_max=max(top1_then, top1_now),
        earning_min=min(series), earning_max=max(series),
        block_then=9_611_770, block_now=9_626_311,
        paid_series=series,
    )


def md_table(page: str) -> tuple[list[str], list[list[str]]]:
    lines = page.splitlines()
    start = lines.index("## Moving")
    split = lambda row: [c.strip() for c in row.strip().strip("|").split("|")]
    body = []
    for line in lines[start + 4:]:
        if not line.startswith("|"):
            break
        body.append(split(line))
    return split(lines[start + 2]), body


def html_rows(page: str) -> tuple[list[str], list[list[str]]]:
    head = re.search(r"<thead>.*?</thead>", page, re.S)
    assert head
    headers = re.findall(r"<th>(.*?)</th>", head.group(0))
    rows = [re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
            for r in re.findall(r"<tr class=\"moved\">.*?</tr>", page, re.S)]
    return headers, rows


def test_markdown_prints_every_read_of_the_count():
    t = make(series=(978, 957, 943, 951, 867))
    header, rows = md_table(render_markdown([t], as_of="2026-12-01"))
    assert "paid count, read by read" in header
    cell = rows[0][header.index("paid count, read by read")]
    assert cell == "978 · 957 · 943 · 951 · 867"
    # Every read, not a summary of them: 951 appears nowhere else on the row.
    assert "951" in cell


def test_html_prints_every_read_of_the_count():
    t = make(series=(242, 239, 241, 243, 240))
    headers, rows = html_rows(render_report.render([t], as_of="2026-12-01"))
    assert "paid count, read by read" in headers
    assert rows[0][headers.index("paid count, read by read")] == "242 · 239 · 241 · 243 · 240"


def test_both_renderers_agree_on_the_column():
    """Two renderers, one table. The column sits in the same place in both, and
    the two pages print the same value in it — the labels above differ by design
    (markdown says `pts`, the page says `points`), the data does not."""
    t = make(series=(120, 120, 114, 113, 120))
    md_header, md_rows = md_table(render_markdown([t], as_of="2026-12-01"))
    html_header, html_rows_ = html_rows(render_report.render([t], as_of="2026-12-01"))
    assert len(md_header) == len(html_header)
    assert md_header.index("paid count, read by read") == html_header.index(
        "paid count, read by read"
    )
    assert len(md_rows[0]) == len(html_rows_[0])
    i = md_header.index("paid count, read by read")
    assert md_rows[0][i] == html_rows_[0][i]


def test_a_trend_without_a_series_does_not_invent_one():
    # Tests and older callers build Trend by hand. A straight line between the
    # two ends would be a figure the row does not hold.
    t = dataclasses.replace(make(series=(10, 4)), paid_series=())
    assert t.paid_trail == "—"
    assert t.paid_last_is_new is False


def test_last_value_is_new_only_when_no_earlier_read_held_it():
    assert make(series=(10, 9, 9, 8, 4)).paid_last_is_new is True
    assert make(series=(5, 5, 4, 4, 4)).paid_last_is_new is False


def test_summary_counts_the_rows_it_describes():
    a = make(netuid=1, series=(10, 9, 9, 8, 4))       # final value is new
    b = make(netuid=2, series=(5, 5, 4, 4, 4))        # final value was seen before
    c = make(netuid=3, series=(3, 3, 3, 3, 9))        # new
    sentence = unfresh_sentence([a, b, c])
    assert "2 of the 3" in sentence
    # It reports the rows and stops: the same shape can be a fall or a count
    # that never settles, so the sentence does not choose between them.
    assert "churn" not in sentence and "noise" not in sentence


def test_summary_says_nothing_when_it_would_describe_no_row():
    flat = make(series=(5, 5, 5, 5, 5), top1_then=0.2, top1_now=0.2)
    assert unfresh_sentence([flat]) == ""


def test_summary_and_table_agree_on_the_count():
    """The sentence's number is the table's rows, not a nearby quantity."""
    trends = [
        make(netuid=1, series=(10, 9, 9, 8, 4)),
        make(netuid=2, series=(5, 5, 4, 4, 4)),
        make(netuid=3, series=(3, 3, 3, 3, 9)),
    ]
    page = render_markdown(trends, as_of="2026-12-01")
    assert "2 of the 3 rows" in page
    header, rows = md_table(page)
    col = header.index("paid count, read by read")
    new = 0
    for row in rows:
        values = [int(v) for v in row[col].split(" · ")]
        if values[-1] not in values[:-1]:
            new += 1
    assert new == 2
