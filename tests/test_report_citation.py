"""A row of the report should be citable without the page around it.

The report has told a reader for two versions that "a citation of a number here
should name the block it was read at", and Coverage prints a block range for the
page. Neither of those is the block a *given row* was read at: the recorder reads
the panel subnet by subnet, and one pass walks several thousand blocks, so the
global range is wider than any row's. ``Trend`` carried ``block_then`` /
``block_now`` — with a docstring saying only the block is checkable by a stranger
— and no renderer printed them. They were used once, to compute the page-level
range, and then dropped.

So these tests hold three things: the pair is on the row, it is the row's own,
and a missing height stays missing instead of borrowing the neighbour's.
"""
from __future__ import annotations

import re

from assay import render_report
from assay.history import Trend, render_report as render_markdown


def make(netuid=1, name="Test", *, block_then=9_611_770, block_now=9_626_311,
         points=5, span=2.0, earning_then=10, earning_now=4,
         top1_then=0.20, top1_now=0.55) -> Trend:
    return Trend(
        netuid=netuid, name=name, points=points, span_days=span,
        first_ts=0.0, last_ts=span * 86400,
        earning_now=earning_now, earning_then=earning_then,
        top1_now=top1_now, top1_then=top1_then,
        gini_now=0.3, gini_then=0.3, retained_uids=4, new_uids=0,
        top1_min=min(top1_then, top1_now), top1_max=max(top1_then, top1_now),
        earning_min=min(earning_then, earning_now),
        earning_max=max(earning_then, earning_now),
        block_then=block_then, block_now=block_now,
    )


def md_rows(page: str) -> tuple[list[str], list[list[str]]]:
    """The Moving table's header cells and body cells, from the markdown page."""
    lines = page.splitlines()
    start = lines.index("## Moving")
    header = lines[start + 2]
    body = []
    for line in lines[start + 4:]:  # +3 is the |---|---| rule, not a row
        if not line.startswith("|"):
            break
        body.append(line)
    split = lambda row: [c.strip() for c in row.strip().strip("|").split("|")]
    return split(header), [split(r) for r in body]


# --------------------------------------------------------------------------
# the property


def test_block_span_is_this_series_pair_with_separators():
    assert make().block_span == "9,611,770 → 9,626,311"


def test_block_span_leaves_an_unrecorded_side_empty():
    """A missing height is not filled in from the other end of the window.

    The store holds rows written by versions that did not record a block, and a
    plausible-looking number there would be an invention rather than a
    measurement.
    """
    assert make(block_then=None).block_span == "— → 9,626,311"
    assert make(block_now=None).block_span == "9,611,770 → —"
    assert make(block_then=None, block_now=None).block_span == "— → —"


# --------------------------------------------------------------------------
# the markdown page


def test_markdown_table_carries_the_row_blocks_and_the_cells_line_up():
    page = render_markdown([make(24, "ms.computer")], as_of="2026-12-01")
    header, body = md_rows(page)
    assert "blocks" in header
    # A widened header with a body that did not grow renders as a broken table,
    # and it renders as a *silently* broken one — the extra column swallows the
    # last cell. Every row is counted, not just the first.
    assert body
    for cells in body:
        assert len(cells) == len(header)


def test_markdown_row_states_its_own_blocks_beside_its_own_values():
    page = render_markdown([make(24, "ms.computer")], as_of="2026-12-01")
    header, body = md_rows(page)
    row = dict(zip(header, body[0]))
    assert row["blocks"] == "9,611,770 → 9,626,311"
    assert row["paid miners"] == "10 → 4"
    assert row["top-1"] == "20.0% → 55.0%"


def test_markdown_page_says_what_the_blocks_column_is():
    page = render_markdown([make()], as_of="2026-12-01")
    assert "`blocks` is the chain height at those two reads" in page


# --------------------------------------------------------------------------
# the html page


def test_html_table_carries_the_row_blocks():
    page = render_report.render([make(24, "ms.computer")], as_of="2026-12-01")
    assert "<th>blocks</th>" in page
    assert "9,611,770 → 9,626,311" in page
    assert "<b>blocks</b> is the chain height" in page


def test_html_row_has_the_same_cell_count_as_its_header():
    page = render_report.render([make(24, "ms.computer")], as_of="2026-12-01")
    head = re.search(r"<thead><tr>(.*?)</tr></thead>", page, re.S).group(1)
    # 12 since the paid count read by read joined the table; the point of the
    # test is the row/header agreement below, the number only pins the shape.
    assert head.count("<th>") == 12
    body = re.search(r"<tbody>(.*?)</tbody>", page, re.S).group(1)
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
        assert row.count("<td") == head.count("<th>")


# --------------------------------------------------------------------------
# pages written before the store recorded a block


def test_a_page_whose_reads_have_no_blocks_still_renders_a_row():
    page = render_markdown([make(block_then=None, block_now=None)], as_of="2026-12-01")
    header, body = md_rows(page)
    assert dict(zip(header, body[0]))["blocks"] == "— → —"
