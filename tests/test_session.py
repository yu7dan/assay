"""Session: per-session journals, seq, repair, locks, immutable records."""

from __future__ import annotations

import json
import multiprocessing
import os
from concurrent.futures import ThreadPoolExecutor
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
    SessionError,
    SessionLocked,
)
from assay.session.events import decode


def _subnet(netuid: int = 22) -> SubnetPayload:
    return SubnetPayload(netuid=netuid, name=f"SN{netuid}", chain_repo="datura-ai/desearch")


def _rule(rule_id: str = "sn22_paid_volume") -> RulePayload:
    return RulePayload(
        rule_id=rule_id,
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


def _record(record_id: str = "r1", name: str = "SN22") -> Record:
    return Record(
        kind="subnet",
        id=record_id,
        created_at="2026-01-01T00:00:00Z",
        payload=SubnetPayload(netuid=22, name=name),
        provenance=Provenance(),
    )


def _open(root: Path, **kwargs) -> Session:
    return Session.open(root, journal=True, **kwargs)


def test_open_writes_a_per_session_journal(tmp_path: Path) -> None:
    session = _open(tmp_path)
    first = session.session_id
    path = tmp_path / ".assay" / "sessions" / first / "events.jsonl"
    assert path.exists()
    events, torn = session._journal.read()
    assert not torn
    assert events[0].seq == 1
    assert events[0].type == "workspace_opened"
    session.close()


def test_sessions_do_not_share_state_or_records(tmp_path: Path) -> None:
    a = _open(tmp_path, subnet_resolver=lambda _n: _subnet(22))
    a.select_subnet(22)
    a.close()

    b = _open(tmp_path, subnet_resolver=lambda _n: _subnet(23))
    b.select_subnet(23)
    b.resume(a.session_id)
    assert b.subnet is not None and b.subnet.netuid == 22
    assert all(record.payload.netuid == 22 for record in b.records if record.kind == "subnet")  # type: ignore[union-attr]
    b.close()


def test_a_torn_tail_is_repaired_before_append(tmp_path: Path) -> None:
    session = _open(tmp_path)
    path = session.journal_path
    with path.open("a", encoding="utf-8") as handle:
        handle.write('{"seq":2,"at":"2026-01-01T00:00:00Z","type":"workspace_opened","data":{')
    session.close()

    reopened = Session.reopen(tmp_path)
    assert reopened.warnings and "torn_line" in reopened.warnings[0]
    assert [event.type for event in reopened._journal.read()[0]] == ["workspace_opened"]
    assert path.read_bytes().endswith(b"\n")
    reopened.close()


def test_duplicate_or_out_of_order_seq_is_refused(tmp_path: Path) -> None:
    session = _open(tmp_path)
    path = session.journal_path
    line = json.dumps(
        {
            "seq": 1,
            "at": "2026-01-01T00:00:00Z",
            "type": "workspace_opened",
            "data": {"root": str(tmp_path), "session_id": session.session_id},
        }
    )
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    with pytest.raises(JournalError, match="seq 1, expected 2"):
        session._journal.read()
    session.close()


def test_a_complete_invalid_line_is_refused(tmp_path: Path) -> None:
    session = _open(tmp_path)
    with session.journal_path.open("a", encoding="utf-8") as handle:
        handle.write("not json\n")
    with pytest.raises(JournalError, match="not JSON"):
        session._journal.read()
    session.close()


def test_events_have_a_closed_envelope() -> None:
    with pytest.raises(ValueError, match="envelope"):
        decode({"seq": 1, "at": "now", "type": "workspace_opened", "data": {}, "x": 1})
    with pytest.raises(ValueError, match="needs exactly"):
        decode({"seq": 1, "at": "now", "type": "run_finished", "data": {"record_id": "x"}})


def test_run_finished_carries_record_sha256(tmp_path: Path) -> None:
    def runner(_session: Session, _name: str, _kwargs: dict[str, object]) -> Record:
        return Record(
            kind="run",
            id="run-1",
            created_at="2026-01-01T00:00:01Z",
            payload=_run_payload(),
            provenance=Provenance(status="ok"),
        )

    session = _open(tmp_path, runner=runner, rule_resolver=lambda _r: _rule())
    session.select_rule(_rule().rule_id)
    record = session.run("rule test")
    event = session._journal.read()[0][-1]
    assert event.type == "run_finished"
    assert event.data["record_id"] == record.id
    assert event.data["record_sha256"] == record.digest
    session.close()


def test_the_writer_lock_survives_deleting_the_marker(tmp_path: Path) -> None:
    session = _open(tmp_path)
    marker = tmp_path / ".assay" / ".lock"
    assert marker.exists()
    marker.unlink()
    context = multiprocessing.get_context("fork")
    queue = context.Queue()

    def child(root: str, out) -> None:
        try:
            other = Session.open(Path(root), journal=True)
        except SessionLocked:
            out.put("locked")
        else:
            out.put("opened")
            other.close()

    process = context.Process(target=child, args=(str(tmp_path), queue))
    process.start()
    process.join(10)
    assert queue.get() == "locked"
    session.close()


def test_a_record_is_immutable_and_a_race_has_one_winner(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    store.write(_record())
    assert store.read("r1") == _record()

    def attempt(name: str) -> str:
        try:
            store.write(_record("r2", name=name))
        except RecordError:
            return "refused"
        return "wrote"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["A", "B"]))
    assert sorted(results) == ["refused", "wrote"]
    assert store.read("r2") in (_record("r2", "A"), _record("r2", "B"))


def test_a_failed_link_leaves_no_record_or_temp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = RecordStore(tmp_path)

    def boom(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "link", boom)
    with pytest.raises(RecordError, match="could not write"):
        store.write(_record())
    assert not (tmp_path / ".assay" / "records" / "r1.json").exists()
    assert list((tmp_path / ".assay" / "records").glob("*.tmp")) == []


def test_a_digest_mismatch_is_refused_on_load(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    path = store.write(_record())
    data = json.loads(path.read_text())
    data["payload"]["name"] = "tampered"
    path.write_text(json.dumps(data))
    with pytest.raises(RecordError, match="corrupt"):
        store.read("r1")


def test_bad_utf8_is_a_record_error(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    path = store.write(_record())
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(RecordError, match="unreadable"):
        store.read("r1")


def test_a_missing_record_is_exit_2_and_open_validates_refs(tmp_path: Path) -> None:
    session = _open(tmp_path, subnet_resolver=lambda _n: _subnet())
    session.select_subnet(22)
    record_id = session.records[0].id
    session.close()
    (tmp_path / ".assay" / "records" / f"{record_id}.json").unlink()

    with pytest.raises(RecordError, match=f"record {record_id} is missing"):
        Session.reopen(tmp_path)


def test_stale_entity_creates_a_new_record_and_keeps_the_old(tmp_path: Path) -> None:
    session = _open(tmp_path, subnet_resolver=lambda _n: _subnet(22))
    session.select_subnet(22)
    first = session.records[0]
    session.close()

    reopened = Session.reopen(tmp_path, subnet_resolver=lambda _n: _subnet(23))
    reopened.select_subnet(23)
    second = reopened.records[-1]
    assert second.id != first.id
    assert reopened.subnet is not None and reopened.subnet.netuid == 23
    assert (tmp_path / ".assay" / "records" / f"{first.id}.json").exists()
    reopened.close()


def test_record_ids_are_opaque_and_dots_are_legal(tmp_path: Path) -> None:
    session = _open(tmp_path, rule_resolver=lambda _r: _rule("sn22.v2_rule"))
    session.select_rule("sn22.v2_rule")
    record = session.records[0]
    assert record.id.isalnum() and len(record.id) == 32
    assert "sn22" not in record.id
    assert (tmp_path / ".assay" / "records" / f"{record.id}.json").exists()
    session.close()


def test_ephemeral_removes_its_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    session = Session.ephemeral(subnet_resolver=lambda _n: _subnet())
    session.select_subnet(22)
    root = session.root
    assert root.exists()
    session.close()
    assert not root.exists()
    assert not (tmp_path / ".assay").exists()


def test_read_only_creates_nothing(tmp_path: Path) -> None:
    session = Session.read_only(tmp_path)
    assert not (tmp_path / ".assay").exists()
    assert session.records == []
    session.close()
    assert not (tmp_path / ".assay").exists()


def test_ci_defaults_to_no_journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CI", "1")
    session = Session.open(tmp_path)
    assert session._journal is None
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
    session = _open(tmp_path, rule_resolver=lambda _r: _rule())
    session.select_rule(_rule().rule_id)
    record = session.run("demo finding")
    assert record.id == "finding-1"
    assert session.store.read("finding-1") == record
    session.close()


def test_a_gate_is_command_finished_not_run_finished(tmp_path: Path) -> None:
    from assay.records import Fingerprint, GatePayload, GateRow, LineThreshold

    def handler(_session: Session, _kwargs: dict[str, object]) -> Record:
        fingerprint = Fingerprint(
            assay_version="0.9.52",
            seed=0,
            sigma=0.12,
            rule_commit=None,
            base_ref=None,
            head_ref=None,
            base_adapter_sha256="a" * 64,
            head_adapter_sha256="b" * 64,
            base_commit=None,
            head_commit=None,
            scenarios=("weight_copying",),
            lines=(LineThreshold("weight_copying", 0.40),),
            population="synthetic",
            command="assay gate",
        )
        return Record(
            kind="gate",
            id="gate-1",
            created_at="2026-01-01T00:00:00Z",
            payload=GatePayload(
                base_run="base",
                head_run="head",
                rows=(GateRow("weight_copying", "HELD", "THROUGH", True, False, False, False),),
                failed=True,
                comparable=True,
                fingerprint=fingerprint,
            ),
            provenance=Provenance(),
        )

    register(CommandSpec(name="demo gate", summary="demo", run=handler))
    session = _open(tmp_path, rule_resolver=lambda _r: _rule())
    session.select_rule(_rule().rule_id)
    session.run("demo gate")
    event = session._journal.read()[0][-1]
    assert event.type == "command_finished"
    assert event.data["kind"] == "gate"
    assert session.last_run is None
    session.close()


def test_read_only_resume_is_refused_not_silently_empty(tmp_path: Path) -> None:
    session = Session.read_only(tmp_path)
    with pytest.raises(SessionError, match="read-only session cannot resume"):
        session.resume("anything")
    session.close()


def test_selecting_the_same_payload_reuses_the_record(tmp_path: Path) -> None:
    session = _open(tmp_path, subnet_resolver=lambda _n: _subnet(22))
    session.select_subnet(22)
    session.select_subnet(22)
    records = [record for record in session.records if record.kind == "subnet"]
    assert len(records) == 1
    events = [event for event in session._journal.read()[0] if event.type == "subnet_selected"]
    assert len(events) == 2
    assert {event.data["record_id"] for event in events} == {records[0].id}
    session.close()


def test_session_ids_cannot_traverse_paths(tmp_path: Path) -> None:
    session = _open(tmp_path)
    with pytest.raises(SessionError, match="unsafe session id"):
        session.resume("../../outside")
    with pytest.raises(SessionError, match="unsafe session id"):
        Session(tmp_path, session_id="../escape", journal=True)
    session.close()


def test_a_failed_reopen_releases_the_lock(tmp_path: Path) -> None:
    session = _open(tmp_path, subnet_resolver=lambda _n: _subnet())
    session.select_subnet(22)
    record_id = session.records[0].id
    session.close()
    (tmp_path / ".assay" / "records" / f"{record_id}.json").unlink()

    with pytest.raises(RecordError):
        Session.reopen(tmp_path)
    # The lock must have been released even though reopen failed.
    again = _open(tmp_path)
    again.close()


def test_a_record_event_without_a_real_sha256_is_refused(tmp_path: Path) -> None:
    session = _open(tmp_path, subnet_resolver=lambda _n: _subnet())
    session.select_subnet(22)
    session.close()

    path = session.journal_path
    lines = path.read_text().splitlines()
    payload = json.loads(lines[-1])
    payload["data"]["record_sha256"] = None
    path.write_text("\n".join(lines[:-1] + [json.dumps(payload)]) + "\n")
    with pytest.raises(JournalError, match="record_sha256"):
        Session.reopen(tmp_path)


def test_close_refuses_later_writes(tmp_path: Path) -> None:
    session = _open(tmp_path, subnet_resolver=lambda _n: _subnet())
    session.close()
    with pytest.raises(SessionError, match="session is closed"):
        session.select_subnet(22)
    with pytest.raises(SessionError, match="session is closed"):
        session.run("rule test")
    with pytest.raises(SessionError, match="session is closed"):
        session.resume(session.session_id)


def test_a_record_file_ends_with_a_newline(tmp_path: Path) -> None:
    store = RecordStore(tmp_path)
    path = store.write(_record())
    assert path.read_bytes().endswith(b"\n")
