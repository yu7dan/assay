from __future__ import annotations

from pathlib import Path

from assay.cli import main as cli_main
from assay.session import Journal, Session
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
    finally:
        reopened.close()

    assert cli_main(["resume", "--session", demo.session_id, "--cwd", str(root)]) == 0
    output = capsys.readouterr().out
    assert "subnet    22" in output
    assert "rule      sn22_paid_volume" in output
    assert "sybil_farm" in output
    assert "0.421875" in output
    assert "line 0.40" in output
    assert "THROUGH" in output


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
    finally:
        session.close()
