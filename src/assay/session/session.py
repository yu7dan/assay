"""Session: one per-session journal, immutable records, writer lock.

`.assay/sessions/<id>/events.jsonl` is the only truth; `state` replays the
current session and resolves only the records it references. Records get opaque
ids, so the same subnet/rule can be measured again without rewriting history.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, TypeAlias

from ..records import (
    Payload,
    Provenance,
    Record,
    RulePayload,
    RunPayload,
    SourceMeta,
    SubnetPayload,
    payload_digest,
)
from .errors import RecordError, SessionError
from .events import Event, make
from .journal import Journal
from .lock import WorkspaceLock
from .store import RecordStore

Runner: TypeAlias = Callable[["Session", str, Mapping[str, object]], Record]
SubnetResolver: TypeAlias = Callable[[int], SubnetPayload]
RuleResolver: TypeAlias = Callable[[str], RulePayload]


def _now() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _mint_session_id() -> str:
    stamp = _now().replace("-", "").replace(":", "")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


def _record_id() -> str:
    return uuid.uuid4().hex


_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def _check_session_id(session_id: str) -> None:
    if not _SESSION_ID.fullmatch(session_id):
        raise SessionError(f"unsafe session id: {session_id!r}")


def _journal_default() -> bool:
    import os

    if os.environ.get("ASSAY_NO_JOURNAL") == "1":
        return False
    return not os.environ.get("CI")


@dataclass(frozen=True, slots=True)
class Workspace:
    root: Path
    session_id: str


@dataclass(frozen=True, slots=True)
class SessionState:
    workspace: Workspace
    subnet: SubnetPayload | None
    rule: RulePayload | None
    last_run: RunPayload | None
    records: tuple[Record, ...]


class Session:
    def __init__(
        self,
        root: Path,
        *,
        session_id: str | None = None,
        journal: bool = True,
        runner: Runner | None = None,
        ephemeral: bool = False,
        subnet_resolver: SubnetResolver | None = None,
        rule_resolver: RuleResolver | None = None,
        _append_open: bool = False,
    ) -> None:
        self.root = Path(root)
        self.session_id = session_id or _mint_session_id()
        _check_session_id(self.session_id)
        self.ephemeral = ephemeral
        self._runner = runner
        self._subnet_resolver = subnet_resolver
        self._rule_resolver = rule_resolver
        self._journal: Journal | None = None
        self._lock: WorkspaceLock | None = None
        self._closed = False
        self.warnings: list[str] = []
        if journal:
            self._lock = WorkspaceLock(self.root)
            self._lock.acquire()
            try:
                self._journal = Journal(self.journal_path)
                self._repair()
                if _append_open:
                    self._append(
                        "workspace_opened",
                        root=str(self.root),
                        session_id=self.session_id,
                    )
            except BaseException:
                self._lock.release()
                self._lock = None
                self._journal = None
                raise

    @property
    def journal_path(self) -> Path:
        return self.root / ".assay" / "sessions" / self.session_id / "events.jsonl"

    @property
    def store(self) -> RecordStore:
        return RecordStore(self.root)

    def _repair(self) -> tuple[Event, ...]:
        assert self._journal is not None
        events, torn = self._journal.read()
        if torn:
            self.warnings.append(f"journal.torn_line: {self._journal.path}")
        self._validate(events)
        return events

    def _validate(self, events: tuple[Event, ...]) -> None:
        for event in events:
            record_id = event.data.get("record_id")
            if record_id is None:
                continue
            expected = event.data.get("record_sha256")
            if not isinstance(expected, str):
                raise RecordError(f"record {record_id} has no journal digest")
            record = self.store.read(str(record_id))
            if record.digest != expected:
                raise RecordError(
                    f"record {record_id} does not match its journal digest"
                )

    def _append(self, event_type: str, **data: object) -> None:
        assert self._journal is not None
        events, _ = self._journal.read()
        event = make(len(events) + 1, _now(), event_type, **data)  # type: ignore[arg-type]
        self._journal.append(event)

    @classmethod
    def open(
        cls,
        root: Path,
        *,
        journal: bool | None = None,
        runner: Runner | None = None,
        subnet_resolver: SubnetResolver | None = None,
        rule_resolver: RuleResolver | None = None,
    ) -> "Session":
        enabled = _journal_default() if journal is None else journal
        return cls(
            root,
            journal=enabled,
            runner=runner,
            subnet_resolver=subnet_resolver,
            rule_resolver=rule_resolver,
            _append_open=enabled,
        )

    @classmethod
    def reopen(
        cls,
        root: Path,
        *,
        runner: Runner | None = None,
        subnet_resolver: SubnetResolver | None = None,
        rule_resolver: RuleResolver | None = None,
    ) -> "Session":
        sessions = Path(root) / ".assay" / "sessions"
        journals = sorted(
            sessions.glob("*/events.jsonl"),
            key=lambda path: path.stat().st_mtime,
        )
        if not journals:
            raise SessionError(f"no session journal under {root}")
        session_id = journals[-1].parent.name
        return cls(
            root,
            session_id=session_id,
            journal=True,
            runner=runner,
            subnet_resolver=subnet_resolver,
            rule_resolver=rule_resolver,
        )

    @classmethod
    def read_only(
        cls, root: Path, *, runner: Runner | None = None
    ) -> "Session":
        return cls(root, journal=False, runner=runner)

    @classmethod
    def ephemeral(
        cls,
        *,
        runner: Runner | None = None,
        subnet_resolver: SubnetResolver | None = None,
        rule_resolver: RuleResolver | None = None,
    ) -> "Session":
        root = Path(tempfile.mkdtemp(prefix="assay-session-"))
        return cls(
            root,
            journal=True,
            runner=runner,
            ephemeral=True,
            subnet_resolver=subnet_resolver,
            rule_resolver=rule_resolver,
            _append_open=True,
        )

    def resume(self, session_id: str) -> None:
        self._require_open()
        if self._journal is None:
            raise SessionError("read-only session cannot resume; open a journal first")
        _check_session_id(session_id)
        path = self.root / ".assay" / "sessions" / session_id / "events.jsonl"
        if not path.exists():
            raise SessionError(f"no such session: {session_id}")
        journal = Journal(path)
        events, torn = journal.read()
        self._validate(events)
        self.session_id = session_id
        self._journal = journal
        if torn:
            self.warnings.append(f"journal.torn_line: {path}")

    @property
    def workspace(self) -> Workspace:
        return Workspace(root=self.root, session_id=self.session_id)

    @property
    def _events(self) -> tuple[Event, ...]:
        if self._journal is None:
            return ()
        events, torn = self._journal.read()
        if torn:
            self.warnings.append(f"journal.torn_line: {self._journal.path}")
        return events

    @property
    def state(self) -> SessionState:
        subnet: SubnetPayload | None = None
        rule: RulePayload | None = None
        last_run: RunPayload | None = None
        referenced: dict[str, Record] = {}
        if self._journal is not None:
            for event in self._events:
                record_id = event.data.get("record_id")
                if isinstance(record_id, str):
                    record = self.store.read(record_id)
                    referenced[record_id] = record
                    if isinstance(record.payload, SubnetPayload):
                        subnet = record.payload
                    elif isinstance(record.payload, RulePayload):
                        rule = record.payload
                    elif isinstance(record.payload, RunPayload) and event.type == "run_finished":
                        last_run = record.payload
        return SessionState(
            workspace=self.workspace,
            subnet=subnet,
            rule=rule,
            last_run=last_run,
            records=tuple(referenced.values()),
        )

    @property
    def subnet(self) -> SubnetPayload | None:
        return self.state.subnet

    @property
    def rule(self) -> RulePayload | None:
        return self.state.rule

    @property
    def last_run(self) -> RunPayload | None:
        return self.state.last_run

    @property
    def records(self) -> list[Record]:
        return list(self.state.records)

    def _require_open(self) -> None:
        if self._closed:
            raise SessionError("session is closed")

    def _require_journal(self) -> Journal:
        if self._closed:
            raise SessionError("session is closed")
        if self._journal is None:
            raise SessionError("this session is read-only; no journal to write")
        return self._journal

    def _reuse(self, kind: str, payload: Payload) -> Record | None:
        wanted = payload_digest(payload)
        for record in self.state.records:
            if record.kind == kind and payload_digest(record.payload) == wanted:
                return record
        return None

    def select_subnet(
        self,
        netuid: int,
        *,
        provenance: Provenance | None = None,
        source: SourceMeta | None = None,
    ) -> SubnetPayload:
        self._require_open()
        self._require_journal()
        if self._subnet_resolver is None:
            current = self.state.subnet
            if current is None or current.netuid != netuid:
                raise SessionError(f"no subnet record for netuid {netuid}")
            subnet = current
        else:
            subnet = self._subnet_resolver(netuid)
        existing = self._reuse("subnet", subnet)
        if existing is not None:
            self._append("subnet_selected", netuid=netuid, record_id=existing.id, record_sha256=existing.digest)
            return subnet
        record = Record(
            kind="subnet",
            id=_record_id(),
            created_at=_now(),
            payload=subnet,
            provenance=provenance or Provenance(),
            source=source,
        )
        self.store.write(record)
        self._append("subnet_selected", netuid=netuid, record_id=record.id, record_sha256=record.digest)
        return subnet

    def select_rule(
        self,
        rule_id: str,
        *,
        provenance: Provenance | None = None,
        source: SourceMeta | None = None,
    ) -> RulePayload:
        self._require_open()
        self._require_journal()
        if self._rule_resolver is None:
            current = self.state.rule
            if current is None or current.rule_id != rule_id:
                raise SessionError(f"no rule record for {rule_id}")
            rule = current
        else:
            rule = self._rule_resolver(rule_id)
        existing = self._reuse("rule", rule)
        if existing is not None:
            self._append("rule_selected", rule_id=rule_id, record_id=existing.id, record_sha256=existing.digest)
            return rule
        record = Record(
            kind="rule",
            id=_record_id(),
            created_at=_now(),
            payload=rule,
            provenance=provenance or Provenance(),
            source=source,
        )
        self.store.write(record)
        self._append("rule_selected", rule_id=rule_id, record_id=record.id, record_sha256=record.digest)
        return rule

    def run(self, name: str, **kwargs: object) -> Record:
        if self._closed:
            raise SessionError("session is closed")
        self._require_journal()
        if self._runner is None:
            from ..commands.registry import dispatch

            record = dispatch(self, name, **kwargs)
        else:
            record = self._runner(self, name, kwargs)
        self.store.write(record)
        state = self.state
        rule_id = state.rule.rule_id if state.rule else ""
        if isinstance(record.payload, RunPayload):
            self._append(
                "run_finished",
                record_id=record.id,
                record_sha256=record.digest,
                rule_id=rule_id,
            )
        else:
            self._append(
                "command_finished",
                kind=record.kind,
                record_id=record.id,
                record_sha256=record.digest,
                rule_id=rule_id,
            )
        return record

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._lock is not None:
            self._lock.release()
        if self.ephemeral:
            shutil.rmtree(self.root, ignore_errors=True)

    def __enter__(self) -> "Session":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


__all__ = ["Runner", "Session", "SessionState", "Workspace"]
