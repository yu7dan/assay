"""Tests for the standalone HTML report.

The page is for a reader who has never heard of the project, so the things that
matter are the ones a stranger would notice: does it say what it measured, do the
numbers agree with each other, and does it say what it does not claim.

Every fixture is built from real deltas rather than a forced label, because the
label is derived — pinning it would test the test instead of the reporter.
"""
from __future__ import annotations

from assay.history import Trend
from assay import render_report


def make(netuid=1, name="Test", *, earning_then=10, earning_now=10,
         top1_then=0.20, top1_now=0.20, points=4, span=1.5,
         top1_min=None, top1_max=None, earning_min=None, earning_max=None) -> Trend:
    """A trend whose window is smooth unless the caller says otherwise.

    Defaulting the extremes to the endpoints keeps every existing fixture
    reading the same: a smooth window is the case where the new column adds
    nothing, and it is the common case.
    """
    return Trend(
        netuid=netuid, name=name, points=points, span_days=span,
        first_ts=0.0, last_ts=span * 86400,
        earning_now=earning_now, earning_then=earning_then,
        top1_now=top1_now, top1_then=top1_then,
        gini_now=0.3, gini_then=0.3, retained_uids=8, new_uids=1,
        top1_min=min(top1_then, top1_now) if top1_min is None else top1_min,
        top1_max=max(top1_then, top1_now) if top1_max is None else top1_max,
        earning_min=min(earning_then, earning_now) if earning_min is None else earning_min,
        earning_max=max(earning_then, earning_now) if earning_max is None else earning_max,
    )


def narrow(netuid=2, name="DaniLabs") -> Trend:
    """Paid set shrinks and top-1 rises past the threshold."""
    return make(netuid, name, earning_then=3, earning_now=2,
                top1_then=0.336, top1_now=0.503)


def thin(netuid=9, name="Thin") -> Trend:
    return make(netuid, name, points=2, span=0.5)


def page(trends, as_of="2026-12-01") -> str:
    return render_report.render(trends, as_of=as_of)


def moving_section(html: str) -> str:
    start = html.find("<h2>What changed")
    end = html.find("<h2>How to read")
    return html[start:end] if start >= 0 and end > start else ""


# --------------------------------------------------------------------------


def test_a_stable_subnet_is_not_in_the_moving_table():
    """A table headed "What changed" once contained unchanged rows, because the
    head count and the rows were computed by two different predicates."""
    assert "<tr class=" not in moving_section(page([make()]))


def test_a_moving_subnet_is_in_the_table():
    body = moving_section(page([narrow()]))
    assert "DaniLabs" in body
    assert "narrowing, both measures" in body


def test_the_head_count_matches_the_rows():
    trends = [narrow(2, "A"), make(3, "B"), make(4, "C")]
    html = page(trends)
    assert "<b>1</b><span>moved measurably</span>" in html
    assert moving_section(html).count("<tr class=") == 1


def test_it_states_the_window_and_the_coverage():
    html = page([make()])
    assert "1.5 days" in html or "1.5–1.5" in html
    assert "subnets with enough history to read" in html


def test_a_subnet_paid_nobody_is_not_counted_as_a_direction():
    """The tile counts every subnet with three observations. Six of the 30 in
    the 2026-12-01 store paid no miner on any read, and the Unchanged section
    below the tile says so — the tile cannot call all 30 directional."""
    silent = make(10, "Pareton", earning_then=0, earning_now=0,
                  top1_then=0.0, top1_now=0.0)
    html = page([make(), silent])
    assert "subnets with a readable direction" not in html


def test_it_counts_subnets_it_cannot_report_on():
    html = page([make(), thin()])
    assert "<b>1</b><span>still below three observations</span>" in html


def test_a_thin_subnet_is_not_in_the_table():
    assert "Thin" not in moving_section(page([thin()]))


def test_it_says_it_is_not_advice():
    html = page([narrow()])
    assert "not investment advice" in html
    assert "says nothing about price" in html


def test_it_does_not_claim_a_finding_from_a_short_window():
    html = page([narrow()])
    assert "not a finding about the network" in html or "not informative yet" in html


def test_the_spread_of_a_move_is_counted_not_explained_away():
    """A paid set that shrinks by 27 is not one operator leaving.

    The page used to say that moving subnets are usually small enough for a
    single operator joining or leaving to account for it. On the 2026-12-01 store
    that was false — one subnet lost 27 paid miners — so the claim is replaced by
    the spread, counted from the same rows the table is built from.
    """
    big = make(24, "ms.computer", earning_then=978, earning_now=951,
               top1_then=0.007, top1_now=0.021)
    html = page([narrow(), big])
    assert "from 1 to 27" in html
    assert "single operator joining or leaving" not in html


def test_the_page_is_self_contained():
    """No network loads: the file has to work offline, and in ten years."""
    html = page([make()])
    assert "<link" not in html
    assert 'src="http' not in html
    assert "@import" not in html


def test_it_escapes_a_hostile_subnet_name():
    html = page([narrow(7, '<script>alert("x")</script>')])
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_an_empty_report_still_produces_a_page():
    html = page([])
    assert "<!doctype html>" in html
    assert "Nothing to report yet" in html


def test_a_subnet_with_one_observation_is_counted_not_dropped():
    """The store held a subnet with a single read and the page said "0 still
    below three observations". A page that omits its own omissions reads as a
    complete sample, which is the worst thing a coverage figure can do."""
    from assay.history import Unranked

    once = Unranked(netuid=64, name="Chutes", points=1, first_ts=0.0, last_ts=0.0)
    html = render_report.render([narrow()], as_of="2026-12-01", thin=[once])
    assert "<b>1</b><span>still below three observations</span>" in html
    assert "64 (Chutes, 1 point)" in html


def test_the_page_names_the_window_in_absolute_time():
    """A reader who wants to cite this needs a timestamp, not "1.5 days"."""
    html = render_report.render([narrow()], as_of="2026-12-01")
    assert "First observation 1970-01-01T00:00Z" in html
    assert "chain reads" in html


def test_the_table_says_how_many_points_it_rests_on():
    html = render_report.render([narrow()], as_of="2026-12-01")
    assert "<th>points</th>" in html


def test_the_page_names_the_version_that_wrote_it():
    """A citation has to pin the method, not just the date.

    The reading labels and the definition of "paid miners" are versioned code,
    so a page that says only "2026-12-01" cannot be checked later: nobody knows
    which program computed it. The version is the missing half of the reference.
    """
    from assay import __version__

    html = render_report.render([narrow()], as_of="2026-12-01",
                                generated="2026-12-01 11:40 CST")
    assert f"assay-bittensor {__version__}" in html
    assert "the version that wrote this page" in html


def test_the_markdown_report_names_the_version_too():
    """Same provenance, for the copy that ends up in a repository or a PDF."""
    from assay import __version__
    from assay.history import render_report as render_md

    text = render_md([narrow()], as_of="2026-12-01")
    assert f"generated by assay-bittensor {__version__}" in text


def test_the_page_says_which_subnets_it_records_and_why_those():
    """A panel needs a selection rule on the page, not in a script.

    "30 subnets" is not a coverage statement until a reader can tell whether
    they were chosen by size, by popularity, or because they looked suspicious.
    The rule belongs on the page or the number is not checkable.
    """
    from assay.history import Panel, Pass

    p = Panel(
        passes=(Pass(0.0, 60.0, tuple(range(1, 31))),) * 3,
        members=30, steady=30, gaps=(), strays=(),
    )
    html = render_report.render([narrow()], as_of="2026-12-01", panel_info=p)
    assert "most neurons" in html
    assert "netuid 0" in html
    assert "3 full passes</b> of 30 subnets" in html
    assert "--record --top" not in html


def test_one_full_pass_is_not_plural_anywhere_in_the_page():
    """The 2026-12-04 page said "1 full recording passes of 132 subnets"."""
    from assay.history import Panel, Pass

    p = Panel(passes=(Pass(0.0, 60.0, (1, 2)),), members=2, steady=2, gaps=(), strays=())
    html = render_report.render([narrow()], as_of="2026-12-01", panel_info=p)
    assert "1 full pass</b> of 2 subnets" in html
    assert "passes</b> of 2" not in html
    from assay.history import render_report as render_md

    md = render_md([narrow()], as_of="2026-12-01", panel_info=p)
    assert "1 pass" in md and "1 passes" not in md


def test_the_page_separates_an_ad_hoc_record_from_a_panel_member():
    """One subnet recorded once is not a member that missed every later pass."""
    from assay.history import Panel, PanelGap, Pass

    p = Panel(
        passes=(Pass(0.0, 0.0, (8, 64)), Pass(90000.0, 90060.0, tuple(range(1, 31)))),
        members=31, steady=30, gaps=(),
        strays=(PanelGap(64, "Chutes", 0, 1, 0.0),),
    )
    html = render_report.render([narrow()], as_of="2026-12-01", panel_info=p)
    assert "Chutes" in html
    assert "without a full pass behind it" in html


def test_no_panel_means_no_panel_claim():
    """Absent the data, the page says nothing rather than inventing a panel."""
    html = render_report.render([narrow()], as_of="2026-12-01")
    assert "most neurons" not in html


def test_the_citation_note_can_wrap_a_sha256():
    """A 64-character hash in a note must not make the document scroll.

    The citation paragraph carries the export's sha256 as one unbroken token. On
    a 390px phone viewport the block does not break, so the note's content is
    538px wide inside a 354px column and every structure page published since
    the hash was added scrolled sideways (556px of document; measured with
    `site/scripts/check-mobile.mjs` against the served page). The table has its
    own scroll wrapper — the note was the element that moved the document.
    """
    html = render_report.render([narrow()], as_of="2026-12-01")
    style = html.split("<style>", 1)[1].split("</style>", 1)[0]
    note = [line for line in style.splitlines() if line.strip().startswith(".note {")]
    assert note, "no `.note` rule in the report stylesheet"
    assert "overflow-wrap" in note[0], (
        "the note carries a 64-character hash; without overflow-wrap the page "
        "is wider than the screen it is read on"
    )
