"""The health board's export: what it states, and what a saved one re-states.

`assay health` joins two chain reads — a scan for the payout, a registry pass for
the slots, burn and age — and writes one board. Two properties are easy to get
wrong and invisible in a screenshot:

  * The denominator is the board, not the rows a filter left. A `--netuid 82 -f
    json` export once reported `share_of_network: 1.0`: one subnet holding all of
    the network's miner emission, because the total was summed over the one row.
  * A row's date is the read its columns came from. There are two reads, so there
    are two dates, and a payload that recorded only one cannot claim the other.

`--snapshot` reads an export back. It is a rendering of a record, not a second
computation: the verdicts are the ones the export stated, because re-classifying
them would restate another day's judgement under this day's name. The last tests
here hold that line, including the cases where the honest answer is a refusal.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from assay import cli


def _export(tmp_path: Path, *args: str) -> dict:
    """One `assay health -f json -o` run, parsed. The command writes the file."""
    out = tmp_path / "health.json"
    rc = cli.main(["health", "-f", "json", "-o", str(out), *args])
    assert rc == 0, f"health exited {rc}"
    return json.loads(out.read_text(encoding="utf-8"))


def _payload(*, counts: dict[str, int], rows: list[dict], **top: object) -> dict:
    """A hand-built export, for the cases committed data cannot produce."""
    return {
        "as_of_scan": "2026-12-02",
        "counts": counts,
        "network_total_tao": 10.0,
        "subnets": rows,
        **top,
    }


def _row(netuid: int = 82, **over: object) -> dict:
    row = {
        "netuid": netuid,
        "name": "Noah",
        "stage": "nearly-full",
        "state": "open",
        "free_slots": 1,
        "max_slots": 82,
        "registered": 81,
        "paid_miners": 78,
        "top1_share": 0.0383,
        "emission": 0,
        "burn_tao": 0.99,
        "age_days": 65.9,
        "sampled": "2026-12-02",
    }
    row.update(over)
    return row


def _write(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


# ── the denominator ──────────────────────────────────────────────────────────


def test_a_single_subnet_export_does_not_claim_the_whole_network(tmp_path):
    """The share is of the board, whatever the filter left.

    Measured against the same run's own numbers rather than a constant: the
    export states the total and the row's payout, so the ratio has to be theirs.
    """
    whole = _export(tmp_path)
    one = _export(tmp_path, "--netuid", "82")

    [row] = one["subnets"]
    assert one["counts"] == whole["counts"], "the histogram is the board's"
    assert one["network_total_tao"] == whole["network_total_tao"]
    assert one["network_total_tao"] > 0

    expected = round(row["miner_tao"] / one["network_total_tao"], 4)
    assert row["share_of_network"] == pytest.approx(expected, abs=1e-4)
    assert row["share_of_network"] < 1.0, "one subnet is not the network"


def test_the_caption_counts_the_board_and_not_the_rows(tmp_path, capsys):
    """`1 of 130`, because the row count alone reads as a network of one."""
    capsys.readouterr()
    assert cli.main(["health", "--netuid", "82", "-f", "markdown"]) == 0
    caption = capsys.readouterr().out.splitlines()[0]

    whole = _export(tmp_path)
    assert f"1 of {len(whole['subnets'])} subnets read" in caption


def test_both_reads_are_named_or_neither_is_claimed(tmp_path, capsys):
    """Two passes, two dates. A payload written before the second was recorded
    says nothing about it rather than repeating the first date over it."""
    capsys.readouterr()
    out = tmp_path / "health.json"
    assert cli.main(["health", "-f", "json", "-o", str(out)]) == 0
    exported = json.loads(out.read_text(encoding="utf-8"))
    capsys.readouterr()

    assert exported["as_of_registry"], "a fresh export records the capacity read"
    assert cli.main(["health", "--snapshot", str(out), "-f", "markdown"]) == 0
    caption = capsys.readouterr().out.splitlines()[0]
    assert f"capacity {exported['as_of_registry']}" in caption
    assert f"payout through {exported['as_of_scan']}" in caption

    old = dict(exported)
    old.pop("as_of_registry")
    assert cli.main(["health", "--snapshot", str(_write(tmp_path, old)), "-f", "markdown"]) == 0
    caption = capsys.readouterr().out.splitlines()[0]
    assert f"payout through {exported['as_of_scan']}" in caption
    assert "capacity" not in caption


# ── the snapshot is a record, not a recomputation ────────────────────────────


def test_a_saved_board_renders_as_the_export_wrote_it(tmp_path, capsys):
    """Same row, same columns, from the file instead of from `data/`."""
    out = tmp_path / "health.json"
    assert cli.main(["health", "--netuid", "82", "-f", "markdown", "-o", str(tmp_path / "live.md")]) == 0
    live = (tmp_path / "live.md").read_text(encoding="utf-8").strip().splitlines()

    capsys.readouterr()
    assert cli.main(["health", "-f", "json", "-o", str(out), "--netuid", "82"]) == 0
    capsys.readouterr()
    assert cli.main(["health", "--snapshot", str(out), "--netuid", "82", "-f", "markdown"]) == 0
    replayed = capsys.readouterr().out.strip().splitlines()

    assert replayed == live


def test_the_recorded_verdict_is_what_is_printed(tmp_path, capsys):
    """A row whose facts no longer agree with its label prints the label.

    `state: open` beside `paid_miners: 0` is a contradiction today's classifier
    would settle the other way. Re-deciding it would silently restate a board
    somebody else measured, so the record wins — and the file is the reason the
    two can be compared at all.
    """
    payload = _payload(
        counts={"new": 1},
        rows=[_row(paid_miners=0, stage="new")],
        as_of_registry="2026-12-02",
    )
    assert cli.main(["health", "--snapshot", str(_write(tmp_path, payload)), "-f", "markdown"]) == 0
    out = capsys.readouterr().out
    assert "| SN82 Noah | new |" in out


def test_an_export_holds_the_states_this_version_can_name(tmp_path):
    """The export is read back by the same code, so a state it cannot name is a
    refusal rather than a KeyError halfway down a table."""
    payload = _payload(counts={"healthy": 1}, rows=[_row(state="healthy")])
    assert cli.main(["health", "--snapshot", str(_write(tmp_path, payload))]) == 2


def test_the_histogram_survives_a_one_row_payload(tmp_path, capsys):
    """A `--netuid` export holds one row and the whole board's counts. The
    caption reads the board from the histogram, not from the row."""
    payload = _payload(counts={"open": 7}, rows=[_row()])
    assert cli.main(["health", "--snapshot", str(_write(tmp_path, payload))]) == 0
    assert "1 of 7 subnets read" in capsys.readouterr().out.splitlines()[0]


def test_a_json_snapshot_is_refused_because_it_is_already_the_export(tmp_path, capsys):
    """Re-emitting it would copy the file or restate it under a denominator
    nobody measured, so the command says which format it can render."""
    path = _write(tmp_path, _payload(counts={"open": 1}, rows=[_row()]))
    assert cli.main(["health", "--snapshot", str(path), "-f", "json"]) == 2
    assert "already an `assay health -f json` export" in capsys.readouterr().err


def test_a_file_that_is_not_a_board_is_named_as_such(tmp_path, capsys):
    """`--snapshot` on somebody's README should say what it wanted, not traceback."""
    path = tmp_path / "notes.json"
    path.write_text('{"hello": "world"}', encoding="utf-8")
    assert cli.main(["health", "--snapshot", str(path)]) == 2
    err = capsys.readouterr().err
    assert str(path) in err and "board" in err

    assert cli.main(["health", "--snapshot", str(tmp_path / "absent.json")]) == 2
    assert "no such snapshot" in capsys.readouterr().err
