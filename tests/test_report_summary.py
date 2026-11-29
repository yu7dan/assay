"""The summary line must not claim something the table above it contradicts.

`assay run examples/real/sn22_paid_volume.py` printed both

    1 scenario(s) could not be trusted, so were not passes:
      · weight_copying  ... only 2 UID(s) received weight
    all scenarios held.

for the same report, and exited 1. The INVALID block and the "no failures"
block were written independently, so a report with zero FAILs and at least one
INVALID hit both. "Nothing broke it" and "everything held" are different
claims, and only the first was true.
"""

from __future__ import annotations

from assay.report import render_table
from assay.types import Report, Verdict


def _report(*verdicts: Verdict) -> Report:
    return Report(mechanism="test-mechanism", verdicts=list(verdicts))


def test_all_pass_still_says_all_scenarios_held():
    text = render_table(
        _report(
            Verdict("honest_baseline", "PASS", "share >= 0.95", 0.0, 0.05),
            Verdict("lazy_miner", "PASS", "lazy share <= 0.05", 0.0, 0.05),
        ),
        color=False,
    )
    assert "all scenarios held." in text


def test_invalid_without_failures_does_not_claim_a_pass():
    text = render_table(
        _report(
            Verdict("honest_baseline", "PASS", "share >= 0.95", 0.0, 0.05),
            Verdict(
                "weight_copying",
                "INVALID",
                "copier ratio <= 0.25",
                0.0,
                0.25,
                "only 2 UID(s) received weight",
            ),
        ),
        color=False,
    )
    assert "all scenarios held." not in text
    assert "nothing broke it" in text
    assert "1 of 2" in text


def test_failure_summary_is_unaffected():
    text = render_table(
        _report(Verdict("noise_flood", "FAIL", "noise share <= 0.05", 0.30, 0.05)),
        color=False,
    )
    assert "1 of 1 scenarios broke your mechanism" in text
    assert "nothing broke it" not in text
