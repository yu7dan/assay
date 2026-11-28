"""Tests for the structural rating.

Two of these tests exist because the first real run of this module produced
embarrassing output, and the bugs they pin are the kind that would destroy the
tool's credibility in one screenshot:

  1. netuid 42, with **5 paid miners** and gini 0.000, scored 77.1 and was
     labelled "broad supply / no structural problem visible" — ranked above a
     subnet with 163 paid miners. A small set splitting evenly is not a healthy
     market; it is a coincidence.
  2. A subnet with **nobody paid** scored the same as one with 3 paid miners,
     because both fell under the same coarse ceiling.

Both were structural errors in how the score was composed, not rounding noise.
"""

from __future__ import annotations

import json

import pytest

from assay import history as H
from assay import rate as R
from assay.scan import SubnetProfile


def profile(
    *,
    netuid: int = 64,
    name: str = "TestSubnet",
    earning: int = 20,
    gini: float = 0.30,
    top1: float = 0.20,
    registered: int = 200,
) -> SubnetProfile:
    return SubnetProfile(
        netuid=netuid,
        name=name,
        symbol="TST",
        block=9600000,
        registered_miners=registered,
        validators=10,
        earning_miners=earning,
        earning_fraction=earning / registered,
        incentive_gini=0.95,
        earning_gini=gini,
        top1_of_earning=top1,
        emission_total=1.0,
        validator_emission_share=0.41,
    )


# ---------------------------------------------------------------------------
# the two regressions
# ---------------------------------------------------------------------------


def test_five_miners_splitting_evenly_is_not_a_broad_supply():
    """The exact case that shipped a wrong answer on the first real run."""
    r = R.rate(profile(netuid=42, name="CADmind", earning=5, gini=0.0, top1=0.20))
    assert r.structural < 40.0, "5 paid miners must not score like a market"
    assert r.grade == "thin"
    assert "thin supply" in r.headline or "not a market" in r.headline


def test_three_miners_never_outrank_a_hundred_and_sixty():
    thin = R.rate(profile(netuid=42, earning=5, gini=0.0, top1=0.20))
    broad = R.rate(profile(netuid=6, earning=163, gini=0.895, top1=0.076))
    assert broad.structural > thin.structural


def test_nobody_paid_scores_zero_not_the_same_as_three():
    nobody = R.rate(profile(netuid=2, earning=0, gini=0.0, top1=0.0))
    three = R.rate(profile(netuid=3, earning=3, gini=0.0, top1=0.333))
    assert nobody.structural == 0.0
    assert three.structural > nobody.structural
    assert nobody.headline == "nobody was paid this epoch"


def test_supplier_count_caps_the_score():
    """Even a perfect split cannot lift a 3-miner subnet above its ceiling."""
    perfect_thin = R.rate(profile(earning=3, gini=0.0, top1=0.333, registered=3))
    assert perfect_thin.structural <= 25.0
    assert perfect_thin.grade == "thin"


def test_ceiling_is_monotonic():
    """More suppliers must never mean a lower ceiling."""
    scores = [
        R.rate(profile(earning=n, gini=0.0, top1=1.0 / max(n, 1), registered=n)).structural
        for n in (1, 3, 5, 8, 12, 20, 40, 100)
    ]
    assert scores == sorted(scores), f"not monotonic: {scores}"


# ---------------------------------------------------------------------------
# composition
# ---------------------------------------------------------------------------


def test_broad_healthy_subnet_scores_high():
    r = R.rate(profile(earning=200, gini=0.15, top1=0.02, registered=300))
    assert r.structural >= 85.0
    assert r.grade == "broad supply"
    assert r.headline == "no structural problem visible in this data"


def test_concentrated_subnet_scores_low():
    r = R.rate(profile(earning=40, gini=0.92, top1=0.90, registered=200))
    assert r.structural < 30.0
    assert r.grade == "thin"


def test_dominant_operator_caps_an_otherwise_large_subnet():
    """A 90% capture must not read as mid-band just because 40 miners were paid."""
    r = R.rate(profile(earning=40, gini=0.92, top1=0.90, registered=200))
    assert r.structural <= 25.0


def test_capture_ceiling_is_monotonic():
    scores = [
        R.rate(profile(earning=100, gini=0.5, top1=t, registered=200)).structural
        for t in (0.10, 0.30, 0.55, 0.65, 0.80, 0.95)
    ]
    assert scores == sorted(scores, reverse=True), f"not monotonic: {scores}"


def test_a_dominant_operator_is_named():
    r = R.rate(profile(earning=70, gini=0.95, top1=0.949))
    assert "dominant" in r.headline or "one operator" in r.headline


def test_components_are_visible_not_collapsed():
    """The score must never be the only thing a reader can see."""
    r = R.rate(profile())
    keys = {c.key for c in r.components}
    assert {"paid_count", "evenness", "top1", "participation"} <= keys
    assert all(0.0 <= c.value <= 1.0 for c in r.components)
    assert all(c.detail for c in r.components)


def test_score_is_bounded_0_100():
    for earning in (0, 1, 5, 50, 500):
        for gini in (0.0, 0.5, 1.0):
            r = R.rate(profile(earning=earning, gini=gini, top1=0.5))
            assert 0.0 <= r.structural <= 100.0


# ---------------------------------------------------------------------------
# history integration
# ---------------------------------------------------------------------------


def test_trend_component_is_excluded_without_history():
    r = R.rate(profile())
    assert not any(c.key == "trend" for c in r.components)
    assert "trend component is excluded" in R.render(r, color=False)


def test_trend_component_appears_with_enough_history(tmp_path):
    pts = [
        H.Observation(64, 0.0, 1, "S", 200, 10, 8, 0.04, 0.50, 0.40, 0.95, tuple(range(1, 9))),
        H.Observation(64, 86400.0, 2, "S", 200, 10, 20, 0.10, 0.25, 0.15, 0.95, tuple(range(1, 21))),
        H.Observation(64, 86400.0 * 3, 3, "S", 200, 10, 30, 0.15, 0.20, 0.09, 0.95, tuple(range(1, 31))),
    ]
    H.record(pts, store=tmp_path, min_interval=0)
    t = H.trend(64, store=tmp_path)
    r = R.rate(profile(earning=30, gini=0.20, top1=0.09), trend=t)
    assert any(c.key == "trend" for c in r.components)
    trend_c = next(c for c in r.components if c.key == "trend")
    assert trend_c.value > 0.5, "a widening base should score favourably"


def test_without_history_the_score_is_not_penalised(tmp_path):
    """A missing dimension is renormalised away, not scored as zero."""
    base = R.rate(profile(earning=200, gini=0.15, top1=0.02))
    assert base.structural > 80.0


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def test_render_carries_the_disclaimer():
    text = R.render(R.rate(profile()), color=False)
    assert "Structural only" in text
    assert "not whether the commodity is worth anything" in text


def test_table_carries_the_disclaimer():
    text = R.render_table([R.rate(profile()), R.rate(profile(netuid=8, name="Other"))], color=False)
    assert "Structural only" in text


def test_json_is_parseable_and_carries_the_disclaimer():
    payload = json.loads(R.render_json(R.rate(profile())))
    assert payload["netuid"] == 64
    assert "structural" in payload
    assert "components" in payload
    assert "disclaimer" in payload
    assert "cannot see the future" in payload["disclaimer"]


def test_grade_buckets():
    assert R.rate(profile(earning=300, gini=0.1, top1=0.01, registered=350)).grade == "broad supply"
    assert R.rate(profile(earning=1, gini=0.0, top1=1.0, registered=1)).grade == "thin"


def test_a_size_capped_subnet_cannot_be_labelled_broad_supply():
    """The top bucket starts above the ceiling for sub-32-miner subnets, so
    an 18-miner subnet and a 239-miner subnet never share a label."""
    modest = R.rate(profile(earning=18, gini=0.24, top1=0.087, registered=240))
    assert modest.structural < R.Rating.GRADE_BROAD
    assert modest.grade != "broad supply"


def test_broad_supply_requires_a_genuinely_broad_set():
    broad = R.rate(profile(earning=239, gini=0.197, top1=0.007, registered=300))
    assert broad.grade == "broad supply"
