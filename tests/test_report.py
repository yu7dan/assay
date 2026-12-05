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
    assert "1 of 3 scenarios measured past the line" in text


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


# ---------------------------------------------------------------------------
# the criterion is the contract, so the table may wrap it but never cut it
# ---------------------------------------------------------------------------


def _rendered_criteria(text: str) -> str:
    """Whitespace-normalised table body, so a wrapped criterion rejoins."""
    return " ".join(" ".join(line.split()) for line in text.splitlines())


def test_no_shipped_criterion_is_truncated():
    """Regression: the 92-character sybil contract lost "distinct payloads".

    The criterion column is capped so the value stays on screen, and the cap
    used to be enforced with an ellipsis. The cap is fine; losing the tail is
    not — for sybil_farm the tail is the clause that says a PASS needs both
    identical *and* distinct payloads, so a reader of the table alone would
    grade the run against half its contract.
    """
    from assay.scenarios import ALL_SCENARIOS as SCENARIOS

    report = Report(
        mechanism="shipped",
        verdicts=[
            Verdict(
                scenario=s.name,
                status="FAIL",
                criterion=s.criterion,
                value=0.5,
                threshold=0.4,
                detail="",
            )
            for s in (cls() for cls in SCENARIOS)
        ],
    )
    body = _rendered_criteria(report_mod.render_table(report, color=False))
    for cls in SCENARIOS:
        crit = " ".join(cls().criterion.split())
        assert crit in body, cls().name
    assert "distinct payloads" in body


def test_criterion_longer_than_the_ceiling_wraps_and_keeps_its_value():
    long = (
        "per-UID sybil weight / per-UID honest weight <= 0.40, for identical "
        "*and* distinct payloads, measured twice"
    )
    assert len(long) > report_mod.CRITERION_MAX
    report = Report(
        mechanism="long",
        verdicts=[
            Verdict(
                scenario="sybil_farm",
                status="FAIL",
                criterion=long,
                value=0.577,
                threshold=0.40,
                detail="",
            )
        ],
    )
    text = report_mod.render_table(report, color=False)
    assert long in _rendered_criteria(text)
    assert "..." not in text

    rows = text.splitlines()
    header = next(ln for ln in rows if "scenario" in ln and "criterion" in ln)
    measured = next(ln for ln in rows if ln.rstrip().endswith("0.577"))
    # the value stays in its own column, at the width the header announced
    assert len(measured) == len(header)
    # ...and the wrapped tail hangs under the criterion column, not the value
    tail = next(ln for ln in rows if "distinct payloads" in ln)
    assert len(tail) < len(header)
    # hangs under the criterion column (2 + status + 2 + name + 1 = 32), not
    # under the scenario name and not over into the value column
    assert tail.startswith(" " * (2 + report_mod.STATUS_WIDTH + 2 + report_mod.NAME_WIDTH + 1))
    assert tail.strip() and not tail.rstrip().endswith("0.577")


def test_value_column_lines_up_for_every_status():
    """Regression: INVALID is 3 characters wider than PASS, so its row used to
    push the number three columns right — a report whose whole job is comparing
    a number against a threshold could not be read as a column."""
    report = Report(
        mechanism="m",
        verdicts=[
            Verdict(scenario=f"scen_{s}", status=s, criterion="text", value=0.1,
                    threshold=0.2, detail="")
            for s in ("PASS", "FAIL", "INVALID", "SKIP")
        ],
    )
    rows = [ln for ln in report_mod.render_table(report, color=False).splitlines() if ln.strip()]
    header = next(ln for ln in rows if "scenario" in ln and "criterion" in ln)
    data = [ln for ln in rows if ln.startswith(("  HELD", "  THROUGH", "  NOT MODELLED", "  SKIP"))]
    assert len(data) == 4
    for ln in data:
        assert len(ln) == len(header), ln
        assert ln.rstrip().endswith("0.100")


def test_colour_codes_do_not_shift_the_value_column():
    report = Report(
        mechanism="m",
        verdicts=[
            Verdict(scenario=f"scen_{s}", status=s, criterion="text", value=0.1,
                    threshold=0.2, detail="")
            for s in ("PASS", "INVALID")
        ],
    )
    plain = report_mod.render_table(report, color=False)
    coloured = strip_ansi(report_mod.render_table(report, color=True))
    assert [len(ln) for ln in coloured.splitlines()] == [len(ln) for ln in plain.splitlines()]


def strip_ansi(text: str) -> str:
    import re

    return re.sub(r"\033\[[0-9;]*m", "", text)


def test_ansi_actually_strips(monkeypatch):
    assert strip_ansi(report_mod.GREEN + "PASS" + report_mod.RESET) == "PASS"
