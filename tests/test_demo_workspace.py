from __future__ import annotations

from pathlib import Path

from assay.cli import main as cli_main
from assay.records import record_digest
from assay.session import Journal, RecordStore, Session
from tools.seed_demo_workspace import seed_demo_workspace

ROOT = Path(__file__).resolve().parents[1]


def _assert_sn22_state(session: Session) -> None:
    assert session.subnet is not None
    assert session.subnet.netuid == 22
    assert session.rule is not None
    assert session.rule.rule_id == "sn22_paid_volume"
    assert session.last_run is not None
    run = session.last_run
    assert len(run.verdicts) == 7
    sybil = next(
        verdict for verdict in run.verdicts if verdict.scenario == "sybil_farm"
    )
    assert sybil.value == 0.421875
    assert sybil.threshold == 0.40
    assert sybil.status == "THROUGH"


def _assert_records_match_journal(root: Path, events) -> None:
    store = RecordStore(root)
    referenced = 0
    for event in events:
        record_id = event.data.get("record_id")
        if record_id is None:
            continue
        referenced += 1
        assert isinstance(record_id, str)
        record = store.read(record_id)
        assert record.digest == event.data["record_sha256"]
        assert record.digest == record_digest(record)
    assert referenced == 3


def test_seed_then_reopen_and_resume(tmp_path: Path, capsys) -> None:
    root = tmp_path / "demo-workspace"
    demo = seed_demo_workspace(root)

    records = sorted((root / ".assay" / "records").glob("*.json"))
    assert len(records) == 3
    journal = root / ".assay" / "sessions" / demo.session_id / "events.jsonl"
    assert journal.is_file()

    reopened = Session.reopen(root)
    try:
        assert reopened.session_id == demo.session_id
        _assert_sn22_state(reopened)
        events, torn = Journal(reopened.journal_path).read()
        assert not torn
        assert [event.seq for event in events] == [1, 2, 3, 4]
        assert [event.type for event in events] == [
            "workspace_opened",
            "subnet_selected",
            "rule_selected",
            "run_finished",
        ]
        _assert_records_match_journal(root, events)
    finally:
        reopened.close()

    assert cli_main(["resume", str(root), "--session", demo.session_id]) == 0
    output = capsys.readouterr().out
    assert f"workspace {root}" in output
    assert f"session {demo.session_id}" in output
    assert "SN22 · sn22_paid_volume" in output
    assert "3 record(s)" in output


def test_seed_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    root = tmp_path / "demo-workspace"
    seed_demo_workspace(root)

    try:
        seed_demo_workspace(root)
    except FileExistsError as exc:
        assert "--force" in str(exc)
    else:
        raise AssertionError("second seed should refuse")


def test_committed_demo_workspace_reopens() -> None:
    demo = ROOT / "examples" / "demo-workspace"
    if not (demo / ".assay" / "sessions").exists():
        return
    session = Session.reopen(demo)
    try:
        _assert_sn22_state(session)
        events, torn = Journal(session.journal_path).read()
        assert not torn
        assert [event.seq for event in events] == [1, 2, 3, 4]
        assert [event.type for event in events] == [
            "workspace_opened",
            "subnet_selected",
            "rule_selected",
            "run_finished",
        ]
        _assert_records_match_journal(demo, events)
    finally:
        session.close()
