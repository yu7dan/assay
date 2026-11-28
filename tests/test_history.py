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
