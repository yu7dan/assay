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
    block: int | None = 100,
    network: str = "",
) -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=ts,
        block=block,
        network=network,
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


def test_report_states_the_window_in_blocks_not_only_in_clock_time(tmp_path):
    """A timestamp is when this machine thought the read happened. A block is
    the chain state that was read, and a reader with a node can return to it —
    which is the difference between a citation and a claim."""
    H.record(
        [obs(ts=1795881881.0, block=9_604_793),
         obs(ts=1795971881.0, block=9_611_776),
         obs(ts=1796076978.0, block=9_622_742)],
        store=tmp_path, min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-12-01", color=False)
    assert "block window: 9,604,793 → 9,622,742" in text
    # Both ends of the single series reported one, and the report says so
    # rather than leaving a reader to assume every read had one.
    assert "at both ends of every series" in text


def test_report_says_when_the_node_returned_no_block(tmp_path):
    """A window narrowed by missing heights must look narrowed, not complete."""
    H.record(
        [obs(64, ts=0.0, block=9_000_000),
         obs(64, ts=12 * HOUR, block=None),
         obs(64, ts=24 * HOUR, block=None)],
        store=tmp_path, min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-12-01", color=False)
    assert "block window: 9,000,000 → 9,000,000" in text
    assert "1 of 2 series ends" in text


def test_the_window_in_blocks_covers_an_unranked_subnet(tmp_path):
    """netuid 64 with one point is still the first read in the store. Counting
    only rateable subnets would move the window's start forward and misdate it."""
    H.record([obs(64, ts=0.0, block=9_604_793)], store=tmp_path, min_interval=0)
    H.record(
        [obs(1, ts=48 * HOUR, block=9_622_000),
         obs(1, ts=60 * HOUR, block=9_622_742),
         obs(1, ts=72 * HOUR, block=9_623_000)],
        store=tmp_path, min_interval=0,
    )
    trends = [H.trend(1, store=tmp_path)]
    thin = H.unranked(store=tmp_path)
    lo, hi, with_block, ends = H.window_blocks(trends, thin)
    assert (lo, hi) == (9_604_793, 9_623_000)
    assert with_block == ends == 4
    text = H.render_report(trends, as_of="2026-12-01", color=False, thin=thin)
    assert "9,604,793 → 9,623,000" in text


def test_chain_summary_admits_what_the_store_does_not_record(tmp_path):
    """Every row in the live store predates the field. The report must not paper
    over that with the recorder's default — the file cannot prove it."""
    H.record([obs(64, ts=0.0), obs(64, ts=12 * HOUR)], store=tmp_path, min_interval=0)
    note = H.chain_summary(store=tmp_path)
    assert "not recorded for any of the 2 reads" in note
    assert "finney" in note  # named as the recorder's default, with the caveat
    assert "cannot prove" in note


def test_chain_summary_names_one_chain_when_the_store_recorded_it(tmp_path):
    H.record(
        [obs(64, ts=0.0, network="finney"), obs(64, ts=12 * HOUR, network="finney")],
        store=tmp_path, min_interval=0,
    )
    assert H.chain_summary(store=tmp_path) == "`finney` on all 2 reads"


def test_chain_summary_counts_the_rows_that_predate_the_field(tmp_path):
    H.record(
        [obs(64, ts=0.0), obs(64, ts=12 * HOUR, network="finney")],
        store=tmp_path, min_interval=0,
    )
    note = H.chain_summary(store=tmp_path)
    assert "`finney` on 1 of 2 reads" in note
    assert "predate the field" in note


def test_chain_summary_calls_a_mixed_store_what_it_is(tmp_path):
    """Two chains in one series: the block heights are not comparable, and a
    report that quietly averaged them would be describing a network that does
    not exist."""
    H.record(
        [obs(64, ts=0.0, network="finney"), obs(64, ts=12 * HOUR, network="test")],
        store=tmp_path, min_interval=0,
    )
    note = H.chain_summary(store=tmp_path)
    assert "not one series" in note


def test_network_survives_a_round_trip_through_the_store(tmp_path):
    H.record([obs(64, ts=0.0, network="test")], store=tmp_path, min_interval=0)
    assert H.load(64, store=tmp_path)[0].network == "test"
    # And an old line without the key loads as "not recorded", not as mainnet.
    (tmp_path / "netuid-099.jsonl").write_text(
        json.dumps({"netuid": 99, "ts": 1.0, "block": 5, "name": "X",
                    "registered_miners": 1, "validators": 1, "earning_miners": 0,
                    "earning_fraction": 0.0, "earning_gini": 0.0,
                    "top1_of_earning": 0.0, "incentive_gini_all": 0.0}) + "\n"
    )
    assert H.load(99, store=tmp_path)[0].network == ""


def test_the_csv_export_carries_the_chain(tmp_path):
    H.record([obs(64, ts=0.0, network="finney")], store=tmp_path, min_interval=0)
    import csv

    rows = list(csv.DictReader(H.render_csv(store=tmp_path).splitlines()))
    assert rows[0]["network"] == "finney"
    assert "network" in H.CSV_COLUMNS
    assert "network" in [name for name, _ in H.CSV_COLUMN_DOCS]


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


def test_csv_follows_a_netuid_query_instead_of_dumping_the_store(tmp_path):
    """`--csv --netuid 28` wrote all 122 rows of the store.

    The reader asked for the evidence under one subnet's claim and got a file in
    which that subnet was four rows of 122, with nothing on the file saying so.
    A narrow export that silently is not narrow is worse than a refusal: it
    looks like an answer.
    """
    H.record([obs(28, ts=1795881881.0, name="SayGM"), obs(28, ts=1795971881.0, name="SayGM")],
             store=tmp_path, min_interval=0)
    H.record([obs(8, ts=1795881881.0, name="Vanta")], store=tmp_path, min_interval=0)

    whole = H.render_csv(store=tmp_path).splitlines()
    assert len([r for r in whole if r]) == 4  # header + 3

    narrow = H.render_csv(store=tmp_path, netuids=[28]).splitlines()
    assert narrow[0] == whole[0]  # same columns: a subset, not a different file
    assert len([r for r in narrow if r]) == 3  # header + 2
    assert all(r.startswith("28,") for r in narrow[1:])
    assert "8,Vanta" not in "\n".join(narrow)


def test_csv_summary_counts_the_rows_it_wrote(tmp_path, capsys):
    """The stderr line has to describe the file that was written, not the store."""
    from assay import cli

    H.record([obs(28, ts=1795881881.0, name="SayGM")], store=tmp_path, min_interval=0)
    H.record([obs(8, ts=1795881881.0, name="Vanta")], store=tmp_path, min_interval=0)
    out = tmp_path / "one.csv"
    cli.main(["history", "--store", str(tmp_path), "--netuid", "28", "--csv", "--out", str(out)])
    text = out.read_text()
    assert len([r for r in text.splitlines() if r]) == 2
    assert "1 observations" in capsys.readouterr().err


def test_window_extremes_come_from_every_read_not_the_two_ends(tmp_path):
    """Netuid 28 on the recorded store: 22.7% → 20.8%, passing through 45.4%.

    The delta is true of two reads. On the page it sat beside a reading that
    says the subnet barely changed, and the two intermediate reads that make
    that reading wrong were only in the CSV.
    """
    H.record(
        [
            obs(28, ts=1000.0, top1=0.227),
            obs(28, ts=2000.0, top1=0.104),
            obs(28, ts=3000.0, top1=0.454),
            obs(28, ts=4000.0, top1=0.208),
        ],
        store=tmp_path,
        min_interval=0,
    )
    t = H.trend(28, store=tmp_path)
    assert t.top1_then == pytest.approx(0.227)
    assert t.top1_now == pytest.approx(0.208)
    assert t.top1_min == pytest.approx(0.104)
    assert t.top1_max == pytest.approx(0.454)
    assert t.top1_range == "10.4%–45.4%"


def test_the_report_puts_the_window_beside_the_delta(tmp_path):
    """A reader must not have to rebuild the fourth point from the CSV."""
    H.record(
        [obs(28, ts=1000.0, earning=120, top1=0.227), obs(28, ts=2000.0, earning=120, top1=0.104),
         obs(28, ts=3000.0, earning=114, top1=0.454), obs(28, ts=4000.0, earning=113, top1=0.208)],
        store=tmp_path, min_interval=0,
    )
    t = H.trend(28, store=tmp_path)
    text = H.render_report([t], as_of="2026-12-01", color=False)
    # The claim and the measurement that qualifies it are on the same row.
    assert "22.7% → 20.8%" in text
    assert "10.4%–45.4%" in text
    assert "top-1 over the window" in text


def test_a_subnet_that_never_paid_a_miner_is_not_called_unchanged(tmp_path):
    """"Unchanged" covered two different things.

    Six of the fifteen subnets under that heading on 2026-12-01 had 0 paid
    miners on every read. Their row is identical at both ends, so the delta is
    zero and the label is arithmetically right — but a subnet whose miner payout
    is zero on every read has no payout structure to keep, and the heading made
    an absence read as health.
    """
    H.record([obs(10, ts=t, earning=0, top1=0.0) for t in (1000.0, 2000.0, 3000.0)],
             store=tmp_path, min_interval=0)
    H.record([obs(58, ts=t, earning=56, top1=0.20) for t in (1000.0, 2000.0, 3000.0)],
             store=tmp_path, min_interval=0)

    silent = H.trend(10, store=tmp_path)
    paying = H.trend(58, store=tmp_path)
    assert silent.paid_nobody and not paying.paid_nobody
    assert silent.reading == paying.reading == "stable over this window"

    text = H.render_report([silent, paying], as_of="2026-12-01", color=False)
    # The paying one belongs to the held sentence, the silent one to the second.
    held_line = next(ln for ln in text.splitlines() if "same paid count" in ln)
    silent_line = next(ln for ln in text.splitlines() if "paid no miner at all" in ln)
    assert "58" in held_line and "10 (" not in held_line
    assert "10 (TestSubnet" in silent_line and "58" not in silent_line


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
    # The rule and the observed size, never the flag that produced it: the page
    # used to derive "`assay history --record --top {panel_size}`" from the
    # panel's own size, so changing the recorder's flag left the sentence
    # describing a command nobody ran — and it read as evidence of coverage it
    # had not checked.
    assert "2 of them at the newest pass" in text
    assert "--record --top" not in text
    assert "2 full passes" in text or "both" in text
    assert "netuid 0" in text  # the exclusion is stated, not implied


def test_panel_is_absent_rather_than_wrong_on_an_empty_store(tmp_path):
    assert H.panel(store=tmp_path).n_passes == 0
    assert H.panel_paragraphs(H.panel(store=tmp_path)) == []


# ---------------------------------------------------------------------------
# the store's window and the panel's
# ---------------------------------------------------------------------------
#
# On 2026-12-01 Coverage printed one window and called it the report's: 2.8
# days, starting at 2026-11-28T16:04Z. Every full pass covers 2.0 of those days.
# The difference is one record taken before the panel was set, and it read two
# subnets — one of them a panel member whose series is therefore the longest on
# the page. Beside it, "5 recording passes of 30 subnets each, plus 1 smaller
# ad-hoc record" sat above "152 chain reads", and 5 × 30 + 1 is 151.

BASE = 1_795_881_881.0  # 2026-11-28T16:04Z, the first read in the real store


def _store_with_an_earlier_record(tmp_path):
    """Two subnets at BASE, then three full passes of three a day later.

    Mirrors the real store: the earlier record read a stray (64) and a panel
    member (8), which is why 8's series starts a day before the panel's.
    """
    H.record(
        [obs(8, name="Vanta", ts=BASE, block=9_604_793),
         obs(64, name="Chutes", ts=BASE + 5, block=9_604_800)],
        store=tmp_path, min_interval=0,
    )
    for i in range(3):
        ts = BASE + 12 * HOUR + i * 12 * HOUR
        H.record(
            [obs(1, ts=ts, block=9_611_776 + i * 1000),
             obs(2, ts=ts, block=9_611_790 + i * 1000),
             obs(8, name="Vanta", ts=ts, block=9_611_783 + i * 1000)],
            store=tmp_path, min_interval=0,
        )
    return [t for t in (H.trend(n, store=tmp_path) for n in (1, 2, 8)) if t is not None]


def test_the_panel_window_is_reported_separately_from_the_store_window(tmp_path):
    """A citation of "the window" has to name which one it means."""
    trends = _store_with_an_earlier_record(tmp_path)
    p = H.panel(store=tmp_path)
    text = H.render_report(
        trends, as_of="2026-12-01", color=False,
        thin=H.unranked(store=tmp_path), panel_info=p,
    )
    # The store's window still starts at the earliest read...
    assert f"observation window: {H._iso_utc(BASE)}" in text
    # ...and the panel's is printed beside it, shorter, with its own blocks.
    assert f"- panel window: {H._iso_utc(BASE + 12 * HOUR)}" in text
    assert "blocks 9,611,776 → 9,613,790" in text
    assert "the 9 reads inside the passes that read the panel as it stands now" in text


def test_the_reads_count_reconciles_with_the_passes(tmp_path):
    """3 passes × 3 + 2 earlier reads = 11, and the line says so.

    The old line printed the total and then described the passes in a way that
    summed to one less, because it called a 2-subnet record "1 record".
    """
    trends = _store_with_an_earlier_record(tmp_path)
    p = H.panel(store=tmp_path)
    text = H.render_report(
        trends, as_of="2026-12-01", color=False,
        thin=H.unranked(store=tmp_path), panel_info=p,
    )
    assert "**11** chain reads" in text
    assert "9 in the 3 full passes, 2 in the earlier record" in text


def test_the_earlier_record_names_the_panel_member_it_also_read(tmp_path):
    """"Not a member of it" was true of the stray and false of the record: it
    read netuid 8 too, which is why that series is longer than any pass."""
    _store_with_an_earlier_record(tmp_path)
    text = "\n".join(H.panel_paragraphs(H.panel(store=tmp_path)))
    assert "also read 1 panel member (8)" in text
    assert "before the panel's first pass" in text


def test_the_html_page_does_not_call_the_store_window_the_report_window(tmp_path):
    from assay import render_report

    trends = _store_with_an_earlier_record(tmp_path)
    page = render_report.render(
        trends, as_of="2026-12-01",
        thin=H.unranked(store=tmp_path), panel_info=H.panel(store=tmp_path),
    )
    assert "the store's window" in page
    assert "Panel window: " in page
    # The sentence that used to make the false claim, in either renderer.
    assert "the window any comparison on this page refers to" not in page


# ---------------------------------------------------------------------------
# reversal: an earlier read the window has since overturned
# ---------------------------------------------------------------------------


def test_a_narrowing_that_became_widening_is_reported(tmp_path):
    """netuid 2 read 3 · 3 · 2 · 2 · 10 paid miners. At the third pass it looked
    like a supply base narrowing; two passes later it is widening. Both readings
    were correct about their own reads — only the series says which survived."""
    ts = 86400.0
    series = [
        obs(ts=0 * ts, earning=3, top1=0.336, uids=(1, 2, 3)),
        obs(ts=1 * ts, earning=3, top1=0.338, uids=(1, 2, 3)),
        obs(ts=2 * ts, earning=2, top1=0.505, uids=(1, 2)),
        obs(ts=3 * ts, earning=2, top1=0.503, uids=(1, 2)),
        obs(ts=4 * ts, earning=10, top1=0.124, uids=tuple(range(1, 11))),
    ]
    H.record(series, store=tmp_path, min_interval=0)
    t = H.trend(64, store=tmp_path)

    assert t.reading == "supply base widening"
    rev = t.reversal
    assert rev is not None
    earlier, at, final = rev
    assert earlier == "supply base narrowing on both measures"
    assert at == 3
    assert final == "supply base widening"


def test_a_monotone_series_has_no_reversal(tmp_path):
    ts = 86400.0
    H.record(
        [
            obs(ts=0 * ts, earning=20, top1=0.10, uids=tuple(range(1, 21))),
            obs(ts=1 * ts, earning=16, top1=0.30, uids=tuple(range(1, 17))),
            obs(ts=2 * ts, earning=8, top1=0.60, uids=tuple(range(1, 9))),
        ],
        store=tmp_path,
        min_interval=0,
    )
    assert H.trend(64, store=tmp_path).reversal is None


def test_a_stable_window_has_no_reversal(tmp_path):
    ts = 86400.0
    H.record(
        [
            obs(ts=0 * ts, earning=10, top1=0.20),
            obs(ts=1 * ts, earning=10, top1=0.20),
            obs(ts=2 * ts, earning=10, top1=0.20),
        ],
        store=tmp_path,
        min_interval=0,
    )
    assert H.trend(64, store=tmp_path).reversal is None


def test_reversal_needs_three_reads(tmp_path):
    """Two reads cannot contradict a direction they define."""
    H.record(
        [obs(ts=0.0, earning=3, top1=0.33), obs(ts=86400.0, earning=10, top1=0.12)],
        store=tmp_path,
        min_interval=0,
    )
    assert H.trend(64, store=tmp_path).reversal is None


def test_the_report_names_the_subnet_and_the_count(tmp_path):
    ts = 86400.0
    H.record(
        [
            obs(ts=0 * ts, earning=3, top1=0.336, uids=(1, 2, 3), name="DaniLabs"),
            obs(ts=1 * ts, earning=3, top1=0.338, uids=(1, 2, 3), name="DaniLabs"),
            obs(ts=2 * ts, earning=2, top1=0.505, uids=(1, 2), name="DaniLabs"),
            obs(ts=3 * ts, earning=10, top1=0.124, uids=tuple(range(1, 11)), name="DaniLabs"),
        ],
        store=tmp_path,
        min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-12-02", color=False)
    assert "What a single read would have got wrong" in text
    assert "DaniLabs" in text
    assert "after 3 of 4 reads" in text


def test_the_report_omits_the_section_when_nothing_flipped(tmp_path):
    ts = 86400.0
    H.record(
        [
            obs(ts=0 * ts, earning=20, top1=0.10, uids=tuple(range(1, 21))),
            obs(ts=1 * ts, earning=16, top1=0.30, uids=tuple(range(1, 17))),
            obs(ts=2 * ts, earning=8, top1=0.60, uids=tuple(range(1, 9))),
        ],
        store=tmp_path,
        min_interval=0,
    )
    text = H.render_report([H.trend(64, store=tmp_path)], as_of="2026-12-02", color=False)
    assert "What a single read would have got wrong" not in text
