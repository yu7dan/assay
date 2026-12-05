"""What a first run says, and what it must never leave a reader guessing.

`assay run` on a failing mechanism exits 1. In a terminal that reads as "the
install is broken"; in CI it reads as "red build". Both readings are wrong, and the
external reviewer who walked a clean install put it first on his list of blockers:
the output ended on the last failure detail and nothing else.

These tests pin the two sentences that fix it, and the install hint that `scan` and
`check` were missing while `conformance` already had it.
"""

from __future__ import annotations

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from assay import cli, report as report_mod
from assay.env import chain_hint
from assay.scenarios import titles

ROOT = Path(__file__).resolve().parents[1]


def _run(adapter: Path, *extra: str) -> tuple[str, int]:
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = cli.main(["run", str(adapter), "--no-color", *extra])
    return out.getvalue(), code


def test_a_failing_run_says_the_tool_worked_and_offers_the_next_command():
    text, code = _run(ROOT / "examples" / "real" / "subnet_template.py")
    assert code == 1
    assert "exit 1 — the tool ran; at least one measured past the line this project draws." in text
    assert "--suggest" in text.split("exit 1")[-1]


def test_a_passing_run_says_what_the_zero_means():
    text, code = _run(ROOT / "examples" / "hardened.py")
    assert code == 0
    assert "exit 0 — the tool ran; all seven scenarios HELD." in text


def test_every_failure_carries_the_plain_english_sentence_assay_list_prints():
    """A FAIL row with only a criterion leaves a first-time reader guessing."""
    text, _ = _run(ROOT / "examples" / "real" / "subnet_template.py")
    known = titles()
    failing = [name for name in known if f"✗ {name}" in text]
    assert failing, "expected failures in the template run"
    for name in failing:
        assert f"what it asks: {known[name]}" in text, name


def test_the_chain_hint_names_the_install_line():
    """`scan` and `check` said "No module named 'bittensor'" and stopped there."""
    assert "assay-bittensor[chain]" in chain_hint()
