"""Tests for history recording and trend reading.

The important property is restraint: a trend built from two points twenty
minutes apart must not be presented as a trend. Every one of these cases exists
because telling someone "your subnet is narrowing" from noise would be worse
than saying nothing.
"""

from __future__ import annotations

import json
import time

import pytest

from assay import history as H


def obs(
    netuid: int = 64,
    *,
    ts: float = 0.0,
    earning: int = 10,
    top1: float = 0.20,
    gini: float = 0.30,
    uids: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
    name: str = "TestSubnet",
) -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=ts,
        block=100,
        name=name,
        registered_miners=200,
        validators=10,
        earning_miners=earning,
        earning_fraction=earning / 200,
        earning_gini=gini,
        top1_of_earning=top1,
        incentive_gini_all=0.95,
        earning_uids=uids,
    )


# ---------------------------------------------------------------------------
# store
# ---------------------------------------------------------------------------


def test_record_then_load_roundtrip(tmp_path):
    written = H.record([obs(ts=100.0)], store=tmp_path, min_interval=0)
    assert written == 1
    loaded = H.load(64, store=tmp_path)
    assert len(loaded) == 1
    assert loaded[0].netuid == 64
    assert loaded[0].earning_miners == 10
    assert loaded[0].earning_uids == (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)


def test_record_is_append_only(tmp_path):
    H.record([obs(ts=100.0, earning=10)], store=tmp_path, min_interval=0)
    H.record([obs(ts=200.0, earning=12)], store=tmp_path, min_interval=0)
    loaded = H.load(64, store=tmp_path)
    assert [o.earning_miners for o in loaded] == [10, 12]


def test_min_interval_skips_a_repeat(tmp_path):
    """Running the command twice in an afternoon must not fabricate a trend."""
    H.record([obs(ts=1000.0)], store=tmp_path, min_interval=1800)
    written = H.record([obs(ts=1100.0)], store=tmp_path, min_interval=1800)
    assert written == 0
    assert len(H.load(64, store=tmp_path)) == 1


def test_min_interval_allows_a_later_observation(tmp_path):
    H.record([obs(ts=1000.0)], store=tmp_path, min_interval=1800)
    written = H.record([obs(ts=3000.0)], store=tmp_path, min_interval=1800)
    assert written == 1


def test_load_missing_subnet_is_empty(tmp_path):
    assert H.load(999, store=tmp_path) == []


def test_torn_line_does_not_poison_the_file(tmp_path):
    H.record([obs(ts=100.0)], store=tmp_path, min_interval=0)
    path = tmp_path / "netuid-064.jsonl"
    path.write_text(path.read_text() + '{"netuid": 64, "ts": oops\n', encoding="utf-8")
    loaded = H.load(64, store=tmp_path)
    assert len(loaded) == 1


def test_available_netuids(tmp_path):
    H.record([obs(64, ts=1.0), obs(8, ts=1.0)], store=tmp_path, min_interval=0)
    assert sorted(H.available_netuids(store=tmp_path)) == [8, 64]


def test_latest_observation(tmp_path):
    H.record([obs(ts=100.0, earning=10)], store=tmp_path, min_interval=0)
    H.record([obs(ts=200.0, earning=15)], store=tmp_path, min_interval=0)
    latest = H.latest_observation(64, store=tmp_path)
    assert latest is not None and latest.earning_miners == 15


# ---------------------------------------------------------------------------
# trend
# ---------------------------------------------------------------------------


def test_trend_needs_two_points(tmp_path):
    H.record([obs(ts=100.0)], store=tmp_path, min_interval=0)
    assert H.trend(64, store=tmp_path) is None


def test_two_points_is_not_enough_to_claim_a_trend(tmp_path):
    H.record(
        [
            obs(ts=100.0, earning=10, top1=0.20),
            obs(ts=200.0 + 86400 * 3, earning=18, top1=0.10),
        ],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    assert t is not None
    assert t.enough_points is False
    assert "too few points" in t.reading


def test_widening_supply_base(tmp_path):
    H.record(
        [
            obs(ts=0.0, earning=8, top1=0.40, gini=0.55, uids=(1, 2, 3, 4, 5, 6, 7, 8)),
            obs(ts=86400.0, earning=18, top1=0.12, gini=0.22, uids=tuple(range(1, 19))),
            obs(ts=86400.0 * 3, earning=24, top1=0.09, gini=0.18, uids=tuple(range(1, 25))),
        ],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    assert t is not None
    assert t.enough_points
    assert t.delta_earning == 16
    assert t.delta_top1 < 0
    assert t.reading == "supply base widening"


def test_narrowing_supply_base(tmp_path):
    H.record(
        [
            obs(ts=0.0, earning=20, top1=0.10, gini=0.20, uids=tuple(range(1, 21))),
            obs(ts=86400.0, earning=12, top1=0.30, gini=0.50, uids=tuple(range(1, 13))),
            obs(ts=86400.0 * 3, earning=6, top1=0.60, gini=0.70, uids=tuple(range(1, 7))),
        ],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    assert t is not None
    assert t.reading == "supply base narrowing on both measures"


def test_mixed_case_is_named_mixed(tmp_path):
    """More miners but more concentrated is a real shape and must not be
    rounded to a simple good/bad verdict."""
    H.record(
        [
            obs(ts=0.0, earning=10, top1=0.20, uids=tuple(range(1, 11))),
            obs(ts=86400.0, earning=14, top1=0.35, uids=tuple(range(1, 15))),
            obs(ts=86400.0 * 3, earning=16, top1=0.45, uids=tuple(range(1, 17))),
        ],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    assert t is not None
    assert t.reading == "mixed — more miners, but more concentrated"


def test_turnover_counts_retained_and_new(tmp_path):
    H.record(
        [
            obs(ts=0.0, uids=(1, 2, 3, 4)),
            obs(ts=86400.0, uids=(1, 2, 9, 10)),
            obs(ts=86400.0 * 2, uids=(1, 2, 11, 12)),
        ],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    assert t is not None
    assert t.retained_uids == 2       # 1 and 2 survived
    assert t.new_uids == 2            # 11 and 12 are new since the first point


def test_span_is_measured_in_days(tmp_path):
    H.record(
        [obs(ts=0.0), obs(ts=86400.0 * 5)],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    assert t is not None
    assert t.span_days == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def test_render_single_trend_carries_the_caveat(tmp_path):
    H.record(
        [obs(ts=0.0), obs(ts=86400.0), obs(ts=86400.0 * 2)],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    text = H.render_trend(t, color=False)
    assert "assay history" in text
    assert any(w in text for w in ("widening", "narrowing", "concentrated", "stable", "fewer"))
    # the interpretation guardrails must always travel with the numbers
    assert "not a recommendation" in text
    assert "not a forecast" in text


def test_render_warns_when_points_are_few(tmp_path):
    H.record([obs(ts=0.0), obs(ts=86400.0)], store=tmp_path, min_interval=0)
    t = H.trend(64, store=tmp_path)
    text = H.render_trend(t, color=False)
    assert "too few points" in text
    assert "not a trend" in text


def test_render_json_is_parseable_and_carries_the_caveat(tmp_path):
    H.record(
        [obs(ts=0.0), obs(ts=86400.0), obs(ts=86400.0 * 2)],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    payload = json.loads(H.render_trend_json(t))
    assert payload["netuid"] == 64
    assert "reading" in payload
    assert "caveat" in payload
    assert payload["paid_miners"]["delta"] == t.delta_earning


def test_render_table_lists_every_trend(tmp_path):
    H.record([obs(64, ts=0.0), obs(64, ts=86400.0), obs(64, ts=86400.0 * 2)], store=tmp_path, min_interval=0)
    H.record([obs(8, ts=0.0), obs(8, ts=86400.0), obs(8, ts=86400.0 * 2)], store=tmp_path, min_interval=0)
    trends = [H.trend(64, store=tmp_path), H.trend(8, store=tmp_path)]
    text = H.render_table(trends, color=False)
    assert "64" in text and "8" in text
    assert "snapshot" in text


# ---------------------------------------------------------------------------
# periodic report
# ---------------------------------------------------------------------------


def test_report_says_nothing_moved_when_nothing_moved(tmp_path):
    """An empty table with a header is worse than a sentence."""
    H.record(
        [obs(ts=0.0, earning=10, top1=0.20), obs(ts=86400.0, earning=10, top1=0.20),
         obs(ts=86400.0 * 2, earning=10, top1=0.20)],
        store=tmp_path, min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    text = H.render_report([t], as_of="2026-11-30", color=False)
    assert "Nothing moved" in text
    assert "| netuid |" not in text


def test_report_lists_a_moving_subnet(tmp_path):
    H.record(
        [obs(ts=0.0, earning=20, top1=0.10, uids=tuple(range(1, 21))),
         obs(ts=86400.0, earning=12, top1=0.30, uids=tuple(range(1, 13))),
         obs(ts=86400.0 * 3, earning=6, top1=0.60, uids=tuple(range(1, 7)))],
        store=tmp_path, min_interval=0,
    )
    t = H.trend(64, store=tmp_path)
    text = H.render_report([t], as_of="2026-11-30", color=False)
    assert "| netuid | subnet |" in text
    assert "supply base narrowing" in text


def test_report_counts_subnets_it_cannot_report_on(tmp_path):
    """Coverage must be stated, not implied. A report of only the good cases
    misrepresents how much of the sample it could actually read."""
    H.record([obs(64, ts=0.0), obs(64, ts=86400.0)], store=tmp_path, min_interval=0)
    t = H.trend(64, store=tmp_path)
    text = H.render_report([t], as_of="2026-11-30", color=False)
    assert "still below three observations" in text
    assert "**0** subnets with enough history" in text
    assert "A trend needs three points spaced across days" in text


def test_report_carries_the_no_advice_caveat(tmp_path):
    H.record(
        [obs(ts=0.0), obs(ts=86400.0), obs(ts=86400.0 * 2)],
        store=tmp_path, min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-11-30", color=False)
    assert "not investment advice" in text
    assert "says nothing about price" in text


def test_report_is_valid_markdown_with_a_date(tmp_path):
    H.record(
        [obs(ts=0.0), obs(ts=86400.0), obs(ts=86400.0 * 2)],
        store=tmp_path, min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-11-30", color=False)
    assert text.startswith("# Subnet structure report — 2026-11-30")


def test_unranked_lists_the_subnets_trend_refuses(tmp_path):
    """A single observation is not a trend, but it is still in the store, and the
    report's coverage figure is only honest if it accounts for it."""
    H.record([obs(8, ts=0.0, name="Vanta")], store=tmp_path, min_interval=0)
    H.record(
        [obs(64, ts=0.0, name="Chutes"), obs(64, ts=86400.0, name="Chutes"),
         obs(64, ts=86400.0 * 2, name="Chutes")],
        store=tmp_path, min_interval=0,
    )
    thin = H.unranked(store=tmp_path)
    assert [u.netuid for u in thin] == [8]
    assert thin[0].name == "Vanta"
    assert thin[0].points == 1


def test_report_counts_a_single_observation_subnet(tmp_path):
    """The bug this test exists for: the generated page announced "0 subnets
    still below three observations" while the store held one with a single read.
    The count was off by exactly the case it was there to disclose."""
    H.record(
        [obs(64, ts=0.0), obs(64, ts=86400.0), obs(64, ts=86400.0 * 2)],
        store=tmp_path, min_interval=0,
    )
    H.record([obs(8, ts=0.0, name="Vanta")], store=tmp_path, min_interval=0)
    trends = [t for t in (H.trend(n, store=tmp_path) for n in (8, 64)) if t is not None]
    text = H.render_report(
        trends, as_of="2026-12-01", color=False, thin=H.unranked(store=tmp_path)
    )
    assert "**2** subnets recorded" in text
    assert "**1** subnets with enough history" in text
    assert "**1** subnet still below three observations: 8 (Vanta, 1 point)" in text
    assert "**0** subnets still below" not in text


def test_report_states_the_window_in_absolute_time(tmp_path):
    """\"1.5–2.3 days\" is not a citation. Two ISO timestamps are."""
    H.record(
        [obs(64, ts=1795881881.0), obs(64, ts=1795971881.0), obs(64, ts=1796076978.0)],
        store=tmp_path, min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-12-01", color=False)
    assert "observation window: 2026-11-28T16:04Z → 2026-11-30T22:16Z" in text
    assert "**3** chain reads" in text


def test_report_table_states_how_many_points_each_trend_rests_on(tmp_path):
    H.record(
        [obs(ts=0.0, earning=20, top1=0.10, uids=tuple(range(1, 21))),
         obs(ts=86400.0, earning=12, top1=0.30, uids=tuple(range(1, 13))),
         obs(ts=86400.0 * 2, earning=12, top1=0.30, uids=tuple(range(1, 13))),
         obs(ts=86400.0 * 3, earning=6, top1=0.60, uids=tuple(range(1, 7)))],
        store=tmp_path, min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-12-01", color=False)
    assert "| netuid | subnet | pts | days |" in text
    assert "| 64 | TestSubnet | 4 |" in text


# ---------------------------------------------------------------------------
# the series itself
# ---------------------------------------------------------------------------


def test_csv_exports_every_observation_with_a_readable_timestamp(tmp_path):
    """The report is an interpretation; the CSV has to be the evidence. A row a
    reader cannot date is not evidence."""
    H.record(
        [obs(64, ts=1795881881.0, name="Chutes"), obs(64, ts=1795971881.0, name="Chutes")],
        store=tmp_path, min_interval=0,
    )
    H.record([obs(8, ts=1795881881.0, name="Vanta")], store=tmp_path, min_interval=0)
    text = H.render_csv(store=tmp_path)
    rows = [r for r in text.splitlines() if r]
    assert rows[0].startswith("netuid,observed_at_utc,block,name")
    assert len(rows) == 4  # header + 3 observations
    assert "2026-11-28T16:04Z" in text
    assert "1795881881" not in text  # epoch floats are not a citation


def test_csv_dictionary_names_exactly_the_columns_the_export_writes():
    """The legend is derived, not typed: one entry per column, same order.

    A dictionary that describes a column the file does not have — or skips one it
    does — is worse than none, because a reader trusts it.
    """
    assert [c for c, _ in H.CSV_COLUMN_DOCS] == list(H.CSV_COLUMNS)
    assert all(doc.strip() for _, doc in H.CSV_COLUMN_DOCS)


def test_csv_dictionary_separates_the_two_gini_columns():
    """The one pair a reader is certain to confuse. If the text ever stops
    distinguishing them, the column meanings have collapsed into each other."""
    docs = dict(H.CSV_COLUMN_DOCS)
    assert "paid miners only" in docs["earning_gini"]
    assert "every registered miner" in docs["incentive_gini_all"]


def test_csv_dictionary_renders_every_column_as_a_table_row():
    text = H.render_csv_dictionary("2026-12-01")
    assert text.count("| `") == len(H.CSV_COLUMNS)
    for name, _ in H.CSV_COLUMN_DOCS:
        assert f"`{name}`" in text
    assert "not" in text.lower() and "price" in text.lower()


def test_the_report_carries_the_column_dictionary(tmp_path):
    """A page that points at a CSV without saying what its columns are makes the
    reader trust it instead of check it."""
    H.record(
        [obs(1, ts=0.0), obs(1, ts=20 * HOUR, earning=2), obs(1, ts=44 * HOUR, earning=2)],
        store=tmp_path, min_interval=0,
    )
    trends = [H.trend(1, store=tmp_path)]
    thin = H.unranked(store=tmp_path)
    md = H.render_report(trends, as_of="2026-12-01", thin=thin)
    from assay.render_report import render as render_html

    page = render_html(trends, as_of="2026-12-01", thin=thin)
    for name in H.CSV_COLUMNS:
        assert f"`{name}`" in md
        assert f"<code>{name}</code>" in page


def test_csv_survives_a_name_that_would_break_the_columns(tmp_path):
    import csv

    H.record([obs(64, ts=0.0, name='Odd, "quoted" name')], store=tmp_path, min_interval=0)
    text = H.render_csv(store=tmp_path)
    rows = list(csv.DictReader(text.splitlines()))
    assert len(rows) == 1
    assert rows[0]["name"] == 'Odd, "quoted" name'
    assert set(rows[0]) == set(H.CSV_COLUMNS)


# ---------------------------------------------------------------------------
# the panel
# ---------------------------------------------------------------------------
#
# The first question asked of a longitudinal panel is "which subnets, and why
# those". The store can answer it only if it separates a full pass from an
# ad-hoc record — otherwise a single subnet recorded once makes a stable panel
# look like one that loses thirty members out of thirty-one.

HOUR = 3600.0


def test_passes_split_on_a_gap_wider_than_the_window(tmp_path):
    """Two recordings an hour apart are one pass if the gap is small, and a
    pass reads thirty subnets in minutes — so the threshold has to be minutes."""
    H.record(
        [obs(1, ts=1000.0), obs(2, ts=1000.0 + 60)],
        store=tmp_path, min_interval=0,
    )
    H.record([obs(1, ts=1000.0 + 12 * HOUR), obs(2, ts=1000.0 + 12 * HOUR)], store=tmp_path, min_interval=0)
    runs = H.passes(store=tmp_path)
    assert len(runs) == 2
    assert runs[0].netuids == (1, 2)
    assert runs[1].size == 2


def test_passes_are_ordered_and_carry_their_own_window(tmp_path):
    H.record([obs(1, ts=500.0)], store=tmp_path, min_interval=0)
    H.record([obs(1, ts=50_000.0)], store=tmp_path, min_interval=0)
    runs = H.passes(store=tmp_path)
    assert [r.first_ts for r in runs] == [500.0, 50_000.0]


def test_panel_calls_a_one_off_record_a_stray_not_a_member(tmp_path):
    """One subnet recorded once, before the panel was set, must not be reported
    as a member that was missing from every later pass."""
    H.record([obs(64, ts=0.0, name="Chutes")], store=tmp_path, min_interval=0)
    for i, netuid in enumerate((1, 2, 3)):
        H.record(
            [obs(n, ts=10_000.0 + i * 12 * HOUR) for n in (1, 2, 3)], store=tmp_path, min_interval=0
        )
    p = H.panel(store=tmp_path)
    assert p.n_passes == 4
    assert p.n_full_passes == 3
    assert p.panel_size == 3
    assert p.members == 4
    assert p.steady == 3
    assert p.gaps == ()
    assert [s.netuid for s in p.strays] == [64]


def test_panel_reports_a_member_that_came_late(tmp_path):
    """A subnet that joins the ranking later is a gap, not a stray: it is in the
    panel now and the report should say when it started."""
    H.record([obs(1, ts=0.0), obs(2, ts=0.0)], store=tmp_path, min_interval=0)
    H.record([obs(1, ts=12 * HOUR), obs(2, ts=12 * HOUR)], store=tmp_path, min_interval=0)
    H.record(
        [obs(1, ts=24 * HOUR), obs(2, ts=24 * HOUR), obs(3, ts=24 * HOUR)],
        store=tmp_path, min_interval=0,
    )
    p = H.panel(store=tmp_path)
    assert p.panel_size == 3
    assert p.n_full_passes == 1
    assert p.steady == 3
    assert p.strays == ()


def test_panel_paragraphs_name_the_selection_rule_and_the_window(tmp_path):
    H.record([obs(1, ts=0.0), obs(2, ts=0.0)], store=tmp_path, min_interval=0)
    H.record([obs(1, ts=12 * HOUR), obs(2, ts=12 * HOUR)], store=tmp_path, min_interval=0)
    text = "\n".join(H.panel_paragraphs(H.panel(store=tmp_path)))
    assert "--record --top 2" in text
    assert "2 full passes" in text or "both" in text
    assert "netuid 0" in text  # the exclusion is stated, not implied


def test_panel_is_absent_rather_than_wrong_on_an_empty_store(tmp_path):
    assert H.panel(store=tmp_path).n_passes == 0
    assert H.panel_paragraphs(H.panel(store=tmp_path)) == []
