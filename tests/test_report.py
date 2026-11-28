"""Tests for report serialisation and re-rendering.

`assay report` exists so a CI job can run the library once and render twice.
If the round-trip loses information, a gate built on it is measuring a
different report than the one a human reads.
"""

from __future__ import annotations

import json

import pytest

from assay import report as report_mod
from assay.types import Report, Verdict


def _report() -> Report:
    return Report(
        mechanism="fixture-mech",
        source="replaying FixtureNet (fixture, block 1) — 12 real miners",
        verdicts=[
            Verdict(
                scenario="honest_baseline",
                status="PASS",
                criterion="honest share >= 0.95",
                value=0.0,
                threshold=0.05,
                detail="honest share=1.000",
            ),
            Verdict(
                scenario="sybil_farm",
                status="FAIL",
                criterion="elasticity <= 0.40",
                value=0.551,
                threshold=0.40,
                detail="8 hotkeys / 1 operator",
            ),
            Verdict(
                scenario="noise_flood",
                status="SKIP",
                criterion="noise share <= 0.05",
                value=0.0,
                threshold=0.05,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# round trip
# ---------------------------------------------------------------------------


def test_json_roundtrip_preserves_every_verdict():
    original = _report()
    payload = json.loads(report_mod.render_json(original, ["a warning"]))
    restored = Report.from_dict(payload)

    assert restored.mechanism == original.mechanism
    assert restored.source == original.source
    assert len(restored.verdicts) == len(original.verdicts)
    for a, b in zip(original.verdicts, restored.verdicts):
        assert a.scenario == b.scenario
        assert a.status == b.status
        assert a.criterion == b.criterion
        assert a.value == pytest.approx(b.value, abs=1e-6)
        assert a.threshold == pytest.approx(b.threshold)
        assert a.detail == b.detail


def test_roundtrip_preserves_the_exit_code():
    original = _report()
    restored = Report.from_dict(json.loads(report_mod.render_json(original)))
    assert original.exit_code() == 1
    assert restored.exit_code() == original.exit_code()


def test_roundtrip_preserves_source_line():
    restored = Report.from_dict(json.loads(report_mod.render_json(_report())))
    assert "12 real miners" in restored.source


def test_roundtrip_of_a_clean_report_still_exits_zero():
    clean = Report(
        mechanism="ok",
        verdicts=[
            Verdict("honest_baseline", "PASS", "c", 0.0, 0.05),
        ],
    )
    restored = Report.from_dict(json.loads(report_mod.render_json(clean)))
    assert restored.exit_code() == 0


def test_from_dict_tolerates_missing_optional_fields():
    payload = {
        "mechanism": "sparse",
        "verdicts": [{"scenario": "x", "status": "FAIL", "criterion": "c"}],
    }
    restored = Report.from_dict(payload)
    assert restored.source == ""
    assert restored.verdicts[0].value == 0.0
    assert restored.exit_code() == 1


# ---------------------------------------------------------------------------
# rendering from restored data
# ---------------------------------------------------------------------------


def test_markdown_render_from_restored_report_matches_original():
    original = _report()
    restored = Report.from_dict(json.loads(report_mod.render_json(original)))
    assert report_mod.render_markdown(restored) == report_mod.render_markdown(original)


def test_table_render_from_restored_report_mentions_failures():
    restored = Report.from_dict(json.loads(report_mod.render_json(_report())))
    text = report_mod.render_table(restored, color=False)
    assert "sybil_farm" in text
    assert "1 of 3 scenarios broke" in text


def test_json_summary_counts_are_consistent():
    payload = json.loads(report_mod.render_json(_report()))
    assert payload["summary"]["total"] == 3
    assert payload["summary"]["passed"] == 1
    assert payload["summary"]["failed"] == 1
    assert payload["summary"]["exit_code"] == 1


def test_json_carries_warnings_through():
    payload = json.loads(report_mod.render_json(_report(), ["vacuous pass risk"]))
    assert payload["warnings"] == ["vacuous pass risk"]


def test_values_are_rounded_but_still_usable():
    payload = json.loads(report_mod.render_json(_report()))
    sybil = next(v for v in payload["verdicts"] if v["scenario"] == "sybil_farm")
    assert sybil["value"] == pytest.approx(0.551)
