"""The Audit Studio's transcripts are command output, so they can be checked.

Five panels on /tools/check, /tools/cli and /tools/ci used to be typed into the
component, and a sixth (`run --diff`) had no committed run to draw from. Two had
drifted by the time anyone looked: `assay report` was drawn with four rows and a
`…` where the command prints seven, and `assay fidelity` was drawn as a
three-line summary the command has never printed. A typed transcript fails
silently — the page keeps its shape while the numbers stop being the command's.

`tools/gen_studio_samples.py` runs each command and stores its stdout, and
`make status-check` regenerates to compare. These tests are the same property
from the other side: the committed record is a fresh run, every panel is a
command with its own exit code, and a `| head -N` in a shown command is the
number of lines under it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "docs" / "evidence" / "studio-samples.json"
SITE = ROOT.parent / "site" / "lib" / "studio-samples.json"

sys.path.insert(0, str(ROOT / "tools"))
import gen_studio_samples as G  # noqa: E402 — imported for render() and SNAPSHOT

#: What each command exits with on the run recorded here. These are the
#: commands' own gates, not a choice: `assay report` exits with the report's own
#: exit code, so a panel showing three ❌ rows must say 1, and `run --diff` exits
#: with the run's, so four still-short scenarios are also 1.
EXPECTED_EXIT = {
    "conformance": 0,
    "health": 0,
    "init": 0,
    "report": 1,
    "fidelity": 0,
    "diff": 1,
}


def record() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def test_the_record_is_the_run_the_commands_produce_now():
    """The whole property, in one line: regenerate and compare bytes."""
    assert RECORD.is_file(), "docs/evidence/studio-samples.json is missing — run `make studio-samples`"
    assert RECORD.read_text(encoding="utf-8") == G.render()


def test_the_site_copy_is_the_record():
    """Two files, one generator — and the record says so in its own bytes."""
    if not SITE.is_file():
        return  # CI clones this repository, not the site's
    assert SITE.read_text(encoding="utf-8") == RECORD.read_text(encoding="utf-8")


def test_every_panel_is_a_command_and_its_answer():
    samples = record()["samples"]
    assert set(samples) == set(EXPECTED_EXIT)
    for key, sample in samples.items():
        lines = sample["out"].splitlines()
        assert lines[0].startswith("$ assay "), f"{key}: no command line"
        assert len(lines) > 2, f"{key}: a command and no output"
        assert "\x1b" not in sample["out"], f"{key}: carries a colour code"
        assert sample["exit"] == EXPECTED_EXIT[key], f"{key}: exit {sample['exit']}"


def test_a_stub_in_this_process_does_not_reach_the_transcript():
    """A placeholder for a real package is a property of the test run, not the page.

    `pytest` shares one process between modules, so a test that stubbed
    `bittensor` leaves a placeholder in `sys.modules` for everything after it.
    `conformance` notices a stubbed backend and prints SKIP rows instead of the
    golden vectors — which would make the panel show an environment no reader
    has. The generator measures each command against a fresh import state.
    """
    import sys

    from assay import stubs

    before = G.render()
    stubs.install("bittensor")
    try:
        assert "bittensor" in sys.modules
        assert G.render() == before
    finally:
        sys.modules.pop("bittensor", None)
        stubs.STUBBED.remove("bittensor")
        stubs._FINDER.roots.discard("bittensor")


def test_a_shown_slice_is_the_number_of_lines_below_it():
    """`| head -N` and `| tail -N` on the page are claims about the transcript."""
    for key, sample in record()["samples"].items():
        shown = sample["out"].splitlines()[0]
        limit = re.search(r"\|\s*(?:head|tail)\s+-([a-z]*)(\d+)\s*$", shown)
        if not limit:
            continue
        printed = len(sample["out"].splitlines()) - 1
        assert printed == int(limit.group(2)), f"{key}: {limit.group(0)}, {printed} lines"


def test_the_health_panel_renders_a_committed_board():
    """The last typed panel now reads a payload, and the payload is here.

    The caption is the guard that matters: the board is joined from two reads,
    so both dates travel from the file into the transcript. A hand-written
    caption, or a panel pinned to a different payload, fails here.
    """
    board = record()["board"]
    path = ROOT / board["path"]
    assert path.is_file(), board["path"]
    assert board["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert board["as_of_scan"] == payload["as_of_scan"]
    assert board["as_of_registry"] == payload["as_of_registry"]
    assert board["subnets"] == len(payload["subnets"])

    out = record()["samples"]["health"]["out"]
    assert board["path"] in out
    caption = out.splitlines()[1]
    assert f"payout through {payload['as_of_scan']}" in caption
    assert f"capacity {payload['as_of_registry']}" in caption


def test_the_report_panel_is_a_whole_table():
    """No `…` and no "4 more rows": the row count is the run's scenario count."""
    out = record()["samples"]["report"]["out"]
    table = [line for line in out.splitlines() if line.startswith("|")]
    verdicts = [line for line in table if line.startswith(("| ✅", "| ❌", "| ⚠"))]
    assert len(verdicts) == 7, f"{len(verdicts)} verdict rows"
    assert "…" not in out, "the transcript cuts a row with an ellipsis"
    assert all(line.rstrip().endswith("|") for line in table), "a row is truncated"


def test_the_fidelity_panel_names_the_snapshot_it_was_computed_from():
    """The panel's input is a committed read, and the payload carries its hash."""
    evidence = record()["evidence"]
    snapshot = ROOT / evidence["path"]
    assert snapshot.is_file(), evidence["path"]
    assert evidence["sha256"] == hashlib.sha256(snapshot.read_bytes()).hexdigest()
    assert evidence["netuid"] == json.loads(snapshot.read_text(encoding="utf-8"))["netuid"]
    assert evidence["path"] in record()["samples"]["fidelity"]["out"]


def test_the_snapshot_is_a_recorded_read_not_a_synthetic_one():
    """It says which netuid, which network, when — and which state of the chain."""
    snapshot = json.loads((ROOT / G.SNAPSHOT).read_text(encoding="utf-8"))
    assert snapshot["network"] == "finney"
    assert snapshot["fetched_at"] > 0
    assert snapshot["rows"] and snapshot["stake"]
    # A date is not a state: the panel cites numbers that belong to one block.
    assert isinstance(snapshot["block"], int) and snapshot["block"] > 0, (
        "the committed read does not name its block — re-take it with `assay fidelity "
        "--netuid 64 --refresh --save " + G.SNAPSHOT + "`"
    )


def pair() -> tuple:
    """The two committed runs, read as the reports `--diff` reads them."""
    from assay import diff as diff_mod

    return tuple(diff_mod.load(ROOT / rel) for rel, _ in G.DIFF_RUNS)


def test_the_diff_panel_compares_two_committed_runs():
    """The input to the panel is a file, and the payload carries both hashes."""
    runs = record()["runs"]
    assert set(runs) == {G.DIFF_BASELINE, G.DIFF_CURRENT}
    for rel, meta in runs.items():
        path = ROOT / rel
        assert path.is_file(), rel
        assert meta["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert meta["mechanism"] == json.loads(path.read_text(encoding="utf-8"))["mechanism"]
    assert runs[G.DIFF_BASELINE]["mechanism"] != runs[G.DIFF_CURRENT]["mechanism"]
    assert G.DIFF_BASELINE in record()["samples"]["diff"]["out"]


def test_the_diff_pair_was_measured_under_one_set_of_conditions():
    """Two seeds are two populations, and the command would refuse the comparison."""
    before, after = pair()
    assert (before.seed, before.sigma) == (after.seed, after.sigma)
    assert before.seed is not None and before.sigma is not None


def test_the_diff_panel_counts_the_pair_it_shows():
    """`1 fixed · 0 got through · 4 still short · 2 held` is the two files' own count."""
    from assay import diff as diff_mod
    from assay.report import word as status_word

    before, after = pair()
    comparison = diff_mod.compare(before, after, baseline=G.DIFF_BASELINE)
    out = record()["samples"]["diff"]["out"]
    assert f"  {comparison.summary_line}" in out.splitlines()

    # Every row is one scenario, and both sides' statuses are the files' own.
    rows = {line.split()[0]: line.split() for line in out.splitlines()
            if line.startswith("  ") and line.split()
            and line.split()[0] in {c.after.scenario for c in comparison.changes}}
    assert len(rows) == len(comparison.changes) == len(before.verdicts)
    for change in comparison.changes:
        row = rows[change.after.scenario]
        assert row[1] == status_word(change.before.status), change.after.scenario
        assert row[3] == status_word(change.after.status), change.after.scenario
