"""Tests for the fleet snapshot page.

The page exists to make one read of the network checkable by a stranger, so the
load-bearing properties are: it states its own coverage before its conclusions,
every figure is computed rather than typed, and it refuses to call a structural
observation a verdict.
"""
from __future__ import annotations

from assay import render_network


def row(netuid, name="S", *, paid=20, reg=240, top1=0.25, gini=0.4,
        frac=0.08, reliable=True) -> dict:
    return {
        "netuid": netuid, "name": name, "paid_miners": paid,
        "registered_miners": reg, "earning_miners": paid,
        "earning_fraction": frac, "earning_gini": gini,
        "top1_of_earning": top1, "incentive_gini_all": 0.96,
        "emission_total": 1.0, "validator_emission_share": 0.5,
        "validator_only": False, "thin_supply": paid < 5,
        "sample_reliable": reliable,
    }


def payload(rows, unread=None) -> dict:
    return {"count": len(rows), "subnets": rows, "unread": unread,
            "ranked_by": "thin_supply first, then earning_gini", "caveat": "x"}


def page(rows, unread=None, as_of="2026-12-01") -> str:
    return render_network.render(payload(rows, unread), as_of=as_of)


# --------------------------------------------------------------------------


def test_coverage_is_stated_before_any_conclusion():
    """A page that opens with a finding and buries its coverage is a page that
    makes its reader trust the wrong thing first."""
    html = page([row(1)], unread={"rate-limited": 7})
    assert html.index("Coverage") < html.index("What it adds up to")
    assert "could not be read" in html


def test_unread_reasons_are_named():
    html = page([row(1)], unread={"rate-limited": 7, "timeout": 3})
    assert "rate-limited" in html
    assert "timeout" in html


def test_unreliable_rows_are_counted_not_listed():
    """A subnet where nobody earned is a fact about the epoch, not a shape. It
    is counted in coverage and left out of the statistics."""
    rows = [row(1, paid=30), row(2, paid=0, top1=0.0, reliable=False)]
    html = page(rows)
    assert "<b>2</b><span>subnets read</span>" in html
    assert "<b>1</b><span>with a usable sample</span>" in html


def test_the_extreme_share_is_reported():
    html = page([row(114, "Bitts", paid=217, top1=0.992)])
    assert "Bitts" in html
    assert "99.2%" in html


def test_the_headline_counts_match_the_rows():
    rows = [row(i, paid=i, top1=t) for i, t in [(1, 0.2), (2, 0.6), (3, 0.95)]]
    html = page(rows)
    # 0.2 / 0.6 / 0.95 → two over half, one over 90%. The first version of this
    # test asserted 1 for both, which is what the renderer does only if it counts
    # the wrong thing; the renderer was right and the expectation was wrong.
    assert ">2</b><span>one miner takes over half</span>" in html
    assert ">1</b><span>one miner takes over 90%</span>" in html


def test_it_refuses_to_call_a_share_misbehaviour():
    html = page([row(1, top1=0.95)])
    assert "not proof of misbehaviour" in html


def test_it_says_the_reward_is_not_judged():
    html = page([row(1)])
    assert "not investment advice" in html
    assert "says nothing about price" in html
    assert "not whether the reward is deserved" in html


def test_it_explains_why_gini_all_is_absent():
    """gini across all registered UIDs sits at 0.94-0.99 everywhere because most
    slots never run a miner. A page that ranks on it would be ranking noise."""
    html = page([row(1)])
    assert "quietly a constant" in html or "omitted from the ranking" in html


def test_it_says_one_number_cannot_describe_the_network():
    html = page([row(1, paid=3), row(2, paid=800)])
    assert "describes none of them" in html


def test_the_page_is_self_contained():
    html = page([row(1)])
    assert "<link" not in html
    assert 'src="http' not in html
    assert "@import" not in html


def test_it_escapes_a_hostile_name():
    html = page([row(1, '<script>alert("x")</script>', top1=0.95)])
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_an_empty_read_still_renders():
    html = page([])
    assert "<!doctype html>" in html
    assert "Nothing to report" in html


def test_no_unread_block_when_nothing_was_lost():
    html = page([row(1)])
    assert "Unread, by reason" not in html
