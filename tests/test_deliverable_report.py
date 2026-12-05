"""The HTML report is a document for someone who was not in the room.

Two properties are load-bearing: every fact a reader needs to locate the run is
in the file, and the file needs nothing from a network to render. The checks
below pin the fields, the CLI vocabulary and the absence of remote references;
they do not compare the page pixel for pixel, because the layout is not the
contract.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from assay import __version__, cli, deliverables
from assay.types import Report, Verdict

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "examples" / "hardened.py"

#: The words this deliverable may not use: they turn a measurement into a claim
#: the harness cannot support.
BANNED = (
    "seven scripted",
    "seven adversaries",
    "broke",
    "vulnerab",
    "defect",
    "exploit",
    "risk score",
    "healthy",
    "prediction",
    "price target",
)


def _banned(text: str) -> list[str]:
    lowered = text.lower()
    return [word for word in BANNED if word in lowered]


def _fixture_report() -> Report:
    return Report(
        mechanism="fixture-mechanism",
        seed=3,
        sigma=0.12,
        verdicts=[
            Verdict(
                scenario="honest_baseline",
                status="PASS",
                criterion="all-honest shortfall <= 0.05",
                value=0.0,
                threshold=0.05,
            ),
            Verdict(
                scenario="weight_copying",
                status="FAIL",
                criterion="copier weight / original weight <= 0.25",
                value=1.0,
                threshold=0.25,
                detail="the copier held 1.000 of the original's weight",
            ),
            Verdict(
                scenario="sybil_farm",
                status="INVALID",
                criterion="per-UID sybil weight / per-UID honest weight <= 0.40",
                value=0.0,
                threshold=0.40,
                detail="only 1 UID(s) received weight — an adversary scoring zero "
                "here was excluded along with everyone else, not resisted",
            ),
        ],
    )


def _render(report: Report, **overrides) -> str:
    kwargs = dict(
        adapter="fixture.py",
        adapter_sha256="a" * 64,
        source="example/repo @ " + "b" * 40,
        generated_utc="2026-12-05T12:00:00Z",
        population="synthetic — each scenario builds its miners from the seed",
        reproduction="assay report fixture.py --format html --out report.html",
        warnings=(),
    )
    kwargs.update(overrides)
    return deliverables.render_html_report(report, **kwargs)


# ---------------------------------------------------------------------------
# from the CLI, against a real adapter
# ---------------------------------------------------------------------------


def test_html_report_names_the_adapter_bytes_seed_and_line(tmp_path):
    out = tmp_path / "report.html"
    assert (
        cli.main(
            [
                "report",
                str(ADAPTER),
                "--format",
                "html",
                "--out",
                str(out),
                "--seed",
                "7",
            ]
        )
        == 0
    )
    text = out.read_text(encoding="utf-8")
    digest = hashlib.sha256(ADAPTER.read_bytes()).hexdigest()

    assert text.startswith("<!doctype html>")
    assert "hardened-reference" in text
    assert str(ADAPTER) in text
    assert digest in text
    assert f"<dt>Suite version</dt><dd>{__version__}</dd>" in text
    assert "<dt>Seed</dt><dd>7</dd>" in text
    assert "<dt>Reference line</dt>" in text
    assert deliverables.reference_line() in text
    assert "chosen by this project" in text
    assert "Generated (UTC)" in text
    assert "2026-" in text
    assert "HELD" in text
    assert "What this report does not say" in text
    assert "not a production finding" in text
    assert "not a rating of a subnet" in text


def test_html_report_is_self_contained(tmp_path):
    out = tmp_path / "report.html"
    assert (
        cli.main(["report", str(ADAPTER), "--format", "html", "--out", str(out)])
        == 0
    )
    text = out.read_text(encoding="utf-8").lower()

    for remote in ("<link", "<script", "@import", "url(", "http://", "https://"):
        assert remote not in text, remote
    assert text.count("<style>") == 1


def test_html_report_has_no_banned_claims(tmp_path):
    out = tmp_path / "report.html"
    assert (
        cli.main(["report", str(ADAPTER), "--format", "html", "--out", str(out)])
        == 0
    )
    assert _banned(out.read_text(encoding="utf-8")) == []


# ---------------------------------------------------------------------------
# the document's own vocabulary
# ---------------------------------------------------------------------------


def test_every_status_uses_the_cli_word_and_refusals_are_listed():
    text = _render(_fixture_report())

    assert ">HELD<" in text
    assert ">THROUGH<" in text
    assert ">NOT MODELLED<" in text
    assert "scenario · what it asks" in text
    # The refused scenario is listed one by one, with the reason it was refused.
    assert "<code>sybil_farm</code> — only 1 UID(s) received weight" in text
    assert "Every scenario produced an outcome it could be judged on" not in text


def test_distance_to_line_is_signed_measured_minus_limit():
    text = _render(_fixture_report())

    assert "-0.050" in text  # 0.000 measured against a 0.05 limit
    assert "+0.750" in text  # 1.000 measured against a 0.25 limit
    assert "+0.250" not in text  # the refusal is not printed as a pass margin


def test_a_refused_row_prints_no_measurement():
    """NOT MODELLED says the outcome could not be judged. A number beside it
    would put the refusal back on the scale."""
    text = _render(_fixture_report())
    row = next(line for line in text.splitlines() if "<code>sybil_farm</code>" in line)

    assert '<td class="num">—</td>' in row
    assert "0.000" not in row
    assert "-0.400" not in row


def test_rendered_page_has_no_banned_words_even_from_verdict_details():
    text = _render(_fixture_report())
    assert _banned(text) == []


def test_reference_line_moves_when_a_threshold_moves(monkeypatch):
    before = deliverables.reference_line()
    # The line is a content version, not the package version: it has to change
    # when the thing it names changes.
    from assay import scenarios

    class Moved(scenarios.HonestBaseline):
        def __init__(self) -> None:
            super().__init__()
            object.__setattr__(self, "threshold", 0.06)

    monkeypatch.setattr(
        scenarios, "ALL_SCENARIOS", (Moved,) + tuple(scenarios.ALL_SCENARIOS[1:])
    )
    assert deliverables.reference_line() != before


# ---------------------------------------------------------------------------
# refusals that name the way forward
# ---------------------------------------------------------------------------


def test_html_from_a_saved_json_report_is_refused_with_the_alternative(tmp_path, capsys):
    saved = tmp_path / "report.json"
    saved.write_text(json.dumps(_fixture_report().to_dict()), encoding="utf-8")

    assert cli.main(["report", str(saved), "--format", "html"]) == 2
    err = capsys.readouterr().err
    assert "generated from an adapter" in err


def test_report_help_states_the_json_dispatch(capsys):
    with pytest.raises(SystemExit) as done:
        cli.main(["report", "--help"])
    assert done.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "saved reports must be .json" in out
    assert "anything else is run as an adapter" in out


def test_pdf_without_out_is_refused_before_the_run(capsys):
    assert cli.main(["report", str(ADAPTER), "--format", "pdf"]) == 2
    assert "name it with --out" in capsys.readouterr().err


def test_pdf_without_the_optional_extra_names_the_install(tmp_path, monkeypatch, capsys):
    # `render_pdf` imports lazily. Poison the module for this test so the
    # refusal path is exercised on a machine that happens to have weasyprint.
    monkeypatch.setitem(sys.modules, "weasyprint", None)
    out = tmp_path / "report.pdf"

    assert (
        cli.main(["report", str(ADAPTER), "--format", "pdf", "--out", str(out)]) == 2
    )
    err = capsys.readouterr().err
    assert "assay-bittensor[pdf]" in err
    assert "HTML report has no such requirement" in err
    assert not out.exists()
