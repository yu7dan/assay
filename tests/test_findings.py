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
import json
import re
import sys

import pytest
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
        "Not that a subnet owner agrees",
        "Not that the harness is right",
        "Not a ranking",
    ):
        assert claim in text, claim


def test_an_invalid_verdict_is_not_counted_as_a_pass():
    """SN22 is the case: the harness refuses one scenario, and the page must show
    the refusal rather than letting the summary read "six of seven held"."""
    text = PAGE.read_text(encoding="utf-8")
    section = text.split("## 3.")[1].split("## 4.")[0]
    assert "⚠ NOT MODELLED | `weight_copying`" in section
    assert "is not scored here" in section


def test_the_human_table_uses_words_and_the_json_keeps_codes():
    """The page a person reads says HELD / THROUGH / NOT MODELLED; the data a
    renderer reads keeps PASS / FAIL / INVALID and carries the mapping beside it,
    so the third word can exist without a consumer parsing prose."""
    text = PAGE.read_text(encoding="utf-8")
    assert "| ✅ HELD |" in text
    assert "| ❌ THROUGH |" in text
    assert "| ⚠ NOT MODELLED |" in text
    assert "| ✅ PASS |" not in text and "| ❌ FAIL |" not in text

    payload = G.payload()
    assert payload["verdict_language"] == {
        "PASS": "HELD",
        "FAIL": "THROUGH",
        "INVALID": "NOT MODELLED",
    }
    codes = {v["status"] for f in payload["findings"] for v in f["verdicts"]}
    assert codes <= set(payload["verdict_language"]), codes


def test_every_finding_payload_carries_its_setup_and_unmodelled_gaps():
    """The site renders what a run did and did not model beside each finding. The
    prose lives in `CONTEXT`, so the payload has to carry it rather than the
    renderer keeping a second copy that can drift."""
    for finding in G.payload()["findings"]:
        adapter = finding["adapter"]
        context = G.CONTEXT[adapter]
        assert finding["setup"] == context["setup"], adapter
        assert finding["unmodelled"] == context["unmodelled"], adapter
        assert finding["setup"], adapter


# --- the same facts, as the site reads them -----------------------------------
#
# `site/lib/findings.json` is the second surface: the studio page draws a bar per
# scenario and decides PASS/FAIL from `value` and `threshold`. It used to draw
# those bars from numbers typed into the component, which is how a public page
# came to print 1.208 for a run whose own verdict was 6.040. So the payload is
# held to the run, not to the renderer.


def test_the_site_payload_is_the_payload_the_runs_produce():
    if not G.SITE_JSON.is_file():
        # CI clones the tool on its own; the site is a second repository beside it
        # on a developer's machine. The property still holds where both exist, and
        # a checkout without the site is not a failing build.
        pytest.skip("site/ is not beside this checkout — this pairs the two repos")
    assert G.SITE_JSON.is_file(), "site/lib/findings.json is missing — run `make findings`"
    fresh = json.dumps(G.payload(), indent=2, ensure_ascii=False) + "\n"
    assert G.SITE_JSON.read_text(encoding="utf-8") == fresh


def test_every_bar_is_drawn_from_the_number_beside_it():
    """`measured` is a formatting of `value`, and `threshold` is the limit the
    criterion itself names. A bar drawn from anything else is the same defect in
    a quieter place, where nothing spells out what the bar means."""
    for finding in G.payload()["findings"]:
        for verdict in finding["verdicts"]:
            where = f"{finding['label']}/{verdict['scenario']}"
            assert f"{verdict['value']:.3f}" == verdict["measured"], (
                f"{where}: value {verdict['value']} does not format to {verdict['measured']}"
            )
            stated = re.search(r"<=\s*([0-9.]+)", verdict["criterion"])
            assert stated, f"{where}: no limit in {verdict['criterion']!r}"
            assert float(stated.group(1)) == verdict["threshold"], (
                f"{where}: threshold {verdict['threshold']} is not the limit the "
                f"criterion names: {verdict['criterion']!r}"
            )


def test_a_failure_offers_an_edit_and_a_pass_offers_none():
    """The edit is the run's, from the scenario's own criterion. A PASS has
    nothing to fix and an INVALID has a reason, not a repair."""
    for finding in G.payload()["findings"]:
        for verdict in finding["verdicts"]:
            if verdict["status"] == "FAIL":
                assert verdict["suggestion"], f"{verdict['scenario']}: FAIL without an edit"
            else:
                assert verdict["suggestion"] == "", (
                    f"{verdict['scenario']}: {verdict['status']} with a suggested edit"
                )


def test_the_rail_names_the_subnet_it_shows():
    """The site's rail labels a finding `SN44 · …` and hangs that netuid's avatar
    beside it, so the label and the source have to agree."""
    for finding in G.payload()["findings"]:
        netuid = finding["netuid"]
        if netuid is None:
            assert not finding["label"].startswith("SN"), finding["label"]
            continue
        assert finding["label"].startswith(f"SN{netuid}"), finding["label"]
        assert f"SN{netuid}" in finding["source"] or f"-{netuid}" in finding["source"].lower(), (
            f"{finding['label']}: source {finding['source']!r} does not name netuid {netuid}"
        )


def test_the_flip_point_of_a_fail_is_its_measured_value():
    """A one-sided assertion has exactly one flip point; the table must say so.

    If the printed flip point were anything other than the measured value, a reader
    could move the limit to just under it, re-run, and get the opposite verdict —
    the table would be wrong about its own claim.
    """
    for subject in G.SUBJECTS:
        report = G.run_adapter(subject.adapter)
        for row in G.fragility(report):
            assert row["flips_at"] == row["measured"], row
            assert row["margin"] == row["measured"] - row["limit"]
            assert row["margin_ratio"] > 1.0, "a FAIL cannot be inside its own limit"


def test_the_fragility_table_lists_every_fail_closest_first():
    text = PAGE.read_text(encoding="utf-8")
    section = text.split("## How far each finding is from flipping")[1].split("## What these")[0]
    ratios = [float(m) for m in re.findall(r"\(([0-9.]+)×\)", section)]
    assert len(ratios) >= 7, ratios
    assert ratios == sorted(ratios), "the closest row has to come first"

    fails = sum(
        len([v for v in G.run_adapter(subject.adapter)["verdicts"] if v["status"] == "FAIL"])
        for subject in G.SUBJECTS
    )
    assert len(ratios) == fails


def test_the_page_says_the_limits_are_chosen_not_sourced():
    """The project's threshold rule applies to `check`; a scenario has no source."""
    text = PAGE.read_text(encoding="utf-8")
    assert "The limits are design choices, not measurements." in text
    assert "applies to `check`" in text


def test_every_reported_finding_carries_its_upstream_record():
    """A finding sent to an owner is a different claim from one that was not.

    The record has to survive regenerate, so it is data (`CONTACTS`) rather than a
    sentence somebody added to the markdown: a hand-written record is the kind that
    silently disappears when the page is rebuilt.
    """
    text = PAGE.read_text(encoding="utf-8")
    for adapter, contact in G.CONTACTS.items():
        assert contact["url"].startswith("https://github.com/"), adapter
        assert contact["checked"], adapter
        # `opened` is absent only where there is nowhere to open anything
        assert contact.get("opened") or contact["state"] == "cannot be reported", adapter
        assert contact["state"], adapter
        assert contact["url"] in text, f"{adapter}: issue link missing from the page"
        if contact.get("opened"):
            assert f"**{contact['state']}**" in text, f"{adapter}: state missing"
        else:
            # a dead mailbox is recorded as one: no date, a reason, and no hint that
            # the owner has seen it
            assert "**Cannot be reported:**" in text, adapter
            assert contact.get("detail"), adapter


def test_a_rebuttal_is_allowed_and_acknowledgement_is_not_a_state():
    """The page must be able to say "rebutted" — that is the point of recording."""
    allowed = {
        "no response yet",
        "answered",
        "rebutted",
        "cannot be reported",
        "closed without comment after 32 s",
    }
    for adapter, contact in G.CONTACTS.items():
        assert contact["state"] in allowed, adapter
        assert "acknowledged" not in contact["state"].lower(), adapter
    assert "A rebuttal will be printed" in PAGE.read_text(encoding="utf-8")


def test_a_closed_issue_is_not_recorded_as_a_verdict():
    """Closed-without-comment is neither a rebuttal nor an acknowledgement."""
    text = PAGE.read_text(encoding="utf-8")
    assert "closed without comment after 32 s" in text
    assert "rebutted" in text.lower() or "rebuttal" in text.lower()
    for banned in ("acknowledged the finding", "has been rejected", "已被否决"):
        assert banned not in text


def test_the_discovered_path_never_invents_a_site_directory(tmp_path):
    """The regression this guard exists for: "not cloned" must not become "created".

    Runs the real command with an override that points into a directory that does
    not exist, then asserts the exit code *and* that no directory appeared.
    """
    import os
    import subprocess
    import sys as _sys

    ghost = tmp_path / "not-a-repo" / "lib" / "findings.json"
    env = {**os.environ, "ASSAY_SITE_JSON": str(ghost)}
    result = subprocess.run(
        [_sys.executable, str(ROOT / "tools" / "gen_findings.py"), "--json"],
        cwd=ROOT, capture_output=True, text=True, env=env,
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert not ghost.parent.exists(), "the guard created the directory it was meant to refuse"
    assert "site not cloned" in result.stderr or "does not exist" in result.stderr
