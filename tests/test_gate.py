"""The PR gate fails on a *new* THROUGH, not on one that was already there.

The gate's question is different from `assay run`'s: a rule may already be
THROUGH on the base branch, or a branch may legitimately move one. Only a
scenario that was not THROUGH on base and is THROUGH on head is a regression
made by this change.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from assay import gate as G  # noqa: E402
from assay.types import Report, Verdict  # noqa: E402


def side(*statuses: str) -> G.Side:
    verdicts = [
        Verdict(f"scen_{i}", status, "criterion", 0.0, 0.1)
        for i, status in enumerate(statuses)
    ]
    return G.Side(Report(mechanism="m", verdicts=verdicts), f"adapter_{len(statuses)}.py", "a" * 64)


def test_a_held_scenario_that_moves_to_through_fails_the_gate():
    result = G.compare(side("PASS", "PASS"), side("FAIL", "PASS"), seed=0, sigma=0.12)
    assert result.failed is True
    assert [row.scenario for row in result.new_through] == ["scen_0"]


def test_a_scenario_already_through_is_not_a_regression():
    result = G.compare(side("FAIL", "PASS"), side("FAIL", "PASS"), seed=0, sigma=0.12)
    assert result.failed is False
    assert result.rows[0].still_through is True


def test_an_unscored_scenario_that_moves_to_through_is_new():
    result = G.compare(side("INVALID", "PASS"), side("FAIL", "PASS"), seed=0, sigma=0.12)
    assert result.failed is True


def test_a_fixed_scenario_does_not_fail_the_gate():
    result = G.compare(side("FAIL", "PASS"), side("PASS", "PASS"), seed=0, sigma=0.12)
    assert result.failed is False
    assert result.rows[0].fixed is True


def test_the_comment_names_the_new_through_rows_and_the_fingerprint():
    result = G.compare(side("PASS"), side("FAIL"), seed=7, sigma=0.12, commit="c0ffee")
    text = G.render_comment(result)
    assert "1 scenario(s) newly THROUGH" in text
    assert "| `scen_0` | HELD | THROUGH | new THROUGH |" in text
    assert "seed `7`" in text
    assert "rule commit `c0ffee`" in text
    assert result.fingerprint()["head"]["adapter_sha256"] == "a" * 64


def test_through_to_invalid_is_a_lost_measurement_and_fails_the_gate():
    result = G.compare(side("FAIL"), side("INVALID"), seed=0, sigma=0.12)
    assert result.rows[0].lost_measurement is True
    assert result.rows[0].fixed is False
    assert result.failed is True
    comment = G.render_comment(result)
    assert "lost measurement" in comment
    assert "No new THROUGH" not in comment


def test_a_base_missing_row_is_unknown_not_new_through():
    result = G.compare(side("PASS"), side("PASS", "PASS"), seed=0, sigma=0.12)
    assert result.rows[1].base == "NOT RUN"
    assert result.rows[1].new_through is False
    assert result.comparable is False


def test_different_scenario_sets_are_not_comparable():
    result = G.compare(side("PASS", "PASS"), side("PASS"), seed=0, sigma=0.12)
    assert result.comparable is False
    assert result.failed is False
    assert "Not comparable" in G.render_comment(result)
    assert "not comparable" in G.render_table(result)


def test_the_fingerprint_identifies_both_sides_and_their_refs():
    result = G.compare(side("PASS"), side("FAIL"), seed=3, sigma=0.12,
                       base_ref="main", head_ref="feat/x", base_commit="b" * 40,
                       head_commit="c" * 40)
    fp = result.fingerprint()
    assert fp["base_ref"] == "main" and fp["head_ref"] == "feat/x"
    assert fp["base"]["commit"] == "b" * 40
    assert fp["head"]["adapter_sha256"] == "a" * 64
    assert fp["scenarios"] == ["scen_0"]
