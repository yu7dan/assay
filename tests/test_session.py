"""Session: journal recovery, immutable records, single writer, ephemeral."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from assay.commands import CommandSpec, register
from assay.records import (
    FindingPayload,
    Provenance,
    Record,
    RulePayload,
    RunPayload,
    RunVerdict,
    SubnetPayload,
)
from assay.session import (
    JournalError,
    RecordError,
    RecordStore,
    Session,
    SessionLocked,
)
from assay.session.journal import Journal


def _subnet() -> SubnetPayload:
    return SubnetPayload(netuid=22, name="DEsearch", chain_repo="datura-ai/desearch")


def _rule() -> RulePayload:
    return RulePayload(
        rule_id="sn22_paid_volume",
        netuid=22,
        source_path="neurons/validators/weights.py",
        source_commit="dfc0af5a",
        adapter_sha256="a" * 64,
    )


def _run_payload(seed: int = 0) -> RunPayload:
    return RunPayload(
        rule_id="sn22_paid_volume",
        verdicts=(RunVerdict("weight_copying", "THROUGH", 0.512, 0.40),),
        seed=seed,
        sigma=0.12,
        default_line=0.40,
        captured_at="2026-01-01T00:00:00Z",
    )


def _fake_run(_session: Session, name: str, kwargs: dict[str, object]) -> Record:
    assert name == "rule test"
    return Record(
        kind="run",
        id=f"run-{kwargs.get('seed', 0)}",
        created_at="2026-01-01T00:00:01Z",
        payload=_run_payload(int(kwargs.get("seed", 0))),
        provenance=Provenance(status="ok"),
    )


def test_open_journals_workspace_and_resume_replays_it(tmp_path: Path) -> None:
    session = Session.open(tmp_path, journal=True)
    first = session.session_id
    session.close()

    resumed = Session.reopen(tmp_path)
    assert resumed.session_id == first
    assert resumed.events[0].type == "workspace_opened"
    resumed.close()


def test_selections_become_state_through_records(tmp_path: Path) -> None:
    session = Session.open(
        tmp_path,
        journal=True,
        subnet_resolver=lambda _netuid: _subnet(),
        rule_resolver=lambda _rule_id: _rule(),
    )
    assert session.select_subnet(22) == _subnet()
    assert session.select_rule(_rule().rule_id) == _rule()
    assert session.subnet == _subnet()
    assert session.rule == _rule()
    session.close()

    resumed = Session.reopen(
        tmp_path,
        subnet_resolver=lambda _netuid: _subnet(),
        rule_resolver=lambda _rule_id: _rule(),
    )
    assert resumed.subnet == _subnet()
    assert resumed.rule == _rule()
    resumed.close()


def test_a_run_is_journaled_and_becomes_last_run(tmp_path: Path) -> None:
    session = Session.open(
        tmp_path,
        journal=True,
        runner=_fake_run,
        rule_resolver=lambda _rule_id: _rule(),
    )
    session.select_rule(_rule().rule_id)
    record = session.run("rule test", seed=0)
    assert record.id == "run-0"
    assert session.state.last_run == _run_payload()
    assert session.events[-1].type == "run_finished"
    session.close()

    resumed = Session.reopen(tmp_path)
    assert resumed.last_run == _run_payload()
    resumed.close()


def test_a_second_writer_is_refused_until_the_first_closes(tmp_path: Path) -> None:
    first = Session.open(tmp_path, journal=True)
    with pytest.raises(SessionLocked, match="another assay writer"):
        Session.open(tmp_path, journal=True)
    first.close()
    second = Session.open(tmp_path, journal=True)
    second.close()


def test_a_stale_lock_is_recovered(tmp_path: Path) -> None:
    lock = tmp_path / ".assay" / "lock"
    lock.parent.mkdir(parents=True)
    lock.write_text("999999999")
    session = Session.open(tmp_path, journal=True)
    assert session.events
    session.close()


def test_a_torn_journal_tail_is_truncated_and_recovered(tmp_path: Path) -> None:
    session = Session.open(tmp_path, journal=True)
    path = session.journal_path
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{"type":"run_finished"')
    events = session.events
    assert [event.type for event in events] == ["workspace_opened"]
    assert path.read_bytes().endswith(b"\n")
    session.close()


def test_a_complete_but_invalid_journal_line_is_refused(tmp_path: Path) -> None:
    session = Session.open(tmp_path, journal=True)
    with session.journal_path.open("a", encoding="utf-8") as handle:
        handle.write("not json\n")
    with pytest.raises(JournalError, match="not JSON"):
        session.events
    session.close()


def test_a_record_is_immutable(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    record = Record(
        kind="subnet",
        id="subnet-22",
        created_at="2026-01-01T00:00:00Z",
        payload=_subnet(),
        provenance=Provenance(),
    )
    path = store.write(record)
    assert store.read("subnet-22") == record
    assert store.write(record) == path
    changed = Record(
        kind="subnet",
        id="subnet-22",
        created_at="2026-01-01T00:00:00Z",
        payload=SubnetPayload(netuid=22, name="Other"),
        provenance=Provenance(),
    )
    with pytest.raises(RecordError, match="immutable"):
        store.write(changed)


def test_a_failed_rename_leaves_no_record_or_temp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = RecordStore(tmp_path)
    record = Record(
        kind="subnet",
        id="subnet-22",
        created_at="2026-01-01T00:00:00Z",
        payload=_subnet(),
        provenance=Provenance(),
    )

    def boom(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(RecordError, match="could not write"):
        store.write(record)
    assert not (tmp_path / ".assay" / "records" / "subnet-22.json").exists()
    assert list((tmp_path / ".assay" / "records").glob("*.tmp")) == []


def test_a_digest_mismatch_is_refused_on_load(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    record = Record(
        kind="subnet",
        id="subnet-22",
        created_at="2026-01-01T00:00:00Z",
        payload=_subnet(),
        provenance=Provenance(),
    )
    path = store.write(record)
    data = json.loads(path.read_text())
    data["payload"]["name"] = "tampered"
    path.write_text(json.dumps(data))
    with pytest.raises(RecordError, match="corrupt"):
        store.read("subnet-22")


def test_a_missing_record_is_exit_2(tmp_path: Path) -> None:
    with pytest.raises(RecordError) as caught:
        RecordStore(tmp_path).read("missing")
    assert caught.value.exit_code == 2


def test_ephemeral_removes_its_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    session = Session.ephemeral(subnet_resolver=lambda _netuid: _subnet())
    root = session.root
    session.select_subnet(22)
    assert root.exists()
    session.close()
    assert not root.exists()
    assert not (tmp_path / ".assay").exists()


def test_read_only_creates_nothing(tmp_path: Path) -> None:
    session = Session.read_only(tmp_path)
    assert not (tmp_path / ".assay").exists()
    assert session.state.records == ()
    session.close()
    assert not (tmp_path / ".assay").exists()


def test_ci_defaults_to_no_journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CI", "1")
    session = Session.open(tmp_path)
    assert session.events == ()
    assert not (tmp_path / ".assay").exists()
    session.close()


def test_run_goes_through_the_command_table(tmp_path: Path) -> None:
    def handler(_session: Session, _kwargs: dict[str, object]) -> Record:
        return Record(
            kind="finding",
            id="finding-1",
            created_at="2026-01-01T00:00:00Z",
            payload=FindingPayload(rule_id="sn22_paid_volume", headline="x", rows=()),
            provenance=Provenance(),
        )

    register(CommandSpec(name="demo finding", summary="demo", run=handler))
    session = Session.open(tmp_path, journal=True)
    record = session.run("demo finding")
    assert record.id == "finding-1"
    assert session.store.read("finding-1") == record
    session.close()


def test_the_facade_is_the_documented_session_surface(tmp_path: Path) -> None:
    session = Session.open(
        tmp_path,
        journal=True,
        subnet_resolver=lambda _netuid: _subnet(),
        rule_resolver=lambda _rule_id: _rule(),
    )
    first = session.session_id
    session.select_subnet(22)
    session.select_rule(_rule().rule_id)
    assert session.workspace.root == tmp_path
    assert session.workspace.session_id == first
    assert session.subnet == _subnet()
    assert session.rule == _rule()
    assert session.last_run is None
    assert isinstance(session.records, list)
    assert {record.kind for record in session.records} == {"subnet", "rule"}
    session.close()

    second = Session.open(tmp_path, journal=True)
    assert second.session_id != first
    second.resume(first)
    assert second.session_id == first
    assert second.subnet == _subnet()
    second.close()
