"""The findings page is generated, so it can be checked instead of trusted.

A page of measured defects is the most citable thing this project publishes, and
also the easiest to let rot: the adapters move, the thresholds move, and the prose
stays exactly where it was. Three documents already carried these findings in
three formats before this page existed.

`make status-check` regenerates the page from four real runs and fails when the
committed copy differs, so the numbers a reader reads are the numbers the code
produces on the commit they are reading.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "FINDINGS.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_findings as G  # noqa: E402  — a script, imported for its SUBJECTS and render()


def test_the_committed_page_is_the_page_the_runs_produce():
    """The whole property, in one line: regenerate and compare bytes."""
    assert PAGE.is_file(), "docs/FINDINGS.md is missing — run `make findings`"
    assert PAGE.read_text(encoding="utf-8") == G.render()


def test_every_finding_names_an_adapter_that_exists_and_matches_its_hash():
    text = PAGE.read_text(encoding="utf-8")
    for subject in G.SUBJECTS:
        path = ROOT / subject.adapter
        assert path.is_file(), subject.adapter
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert f"`{digest[:16]}…`" in text, f"{subject.adapter}: hash not on the page"
        assert f"assay run {subject.adapter}" in text, f"{subject.adapter}: no repro command"


def test_every_finding_has_a_verdict_row_per_scenario():
    """A finding without a verdict row is prose pretending to be a measurement."""
    text = PAGE.read_text(encoding="utf-8")
    sections = [s for s in re.split(r"\n## ", text)[1:] if re.match(r"\d\. ", s)]
    assert len(sections) == len(G.SUBJECTS)
    for section in sections:
        rows = [ln for ln in section.splitlines() if ln.startswith("|") and "`" in ln]
        marks = sum(1 for row in rows if "✅" in row or "❌" in row or "⚠" in row)
        assert marks == 7, f"{section.splitlines()[0]}: {marks} verdict rows"
        assert "sha256" in section


def test_the_page_says_what_it_does_not_prove():
    """The claims that make the page worth believing are the limits on it."""
    text = PAGE.read_text(encoding="utf-8")
    for claim in (
        "Not that the subnet is exploitable in production",
        "Not that anything was reported to a subnet owner",
        "Not that the harness is right",
        "Not a ranking",
    ):
        assert claim in text, claim


def test_an_invalid_verdict_is_not_counted_as_a_pass():
    """SN22 is the case: the harness refuses one scenario, and the page must show
    the refusal rather than letting the summary read "six of seven held"."""
    text = PAGE.read_text(encoding="utf-8")
    section = text.split("## 3.")[1].split("## 4.")[0]
    assert "⚠ INVALID | `weight_copying`" in section
    assert "is not scored here" in section
