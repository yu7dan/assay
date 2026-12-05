"""Session: a workspace container, a journal, and immutable records.

`state` is replayed from `.assay/events.jsonl`; nothing writes a second copy of
"current subnet/rule/run". A session is either journalled (one writer, a lock)
or read-only (`journal=False`, no `.assay/` created).
"""

from __future__ import annotations

import os
import secrets
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, TypeAlias

from ..records import (
    Provenance,
    Record,
    RulePayload,
    RunPayload,
    SourceMeta,
    SubnetPayload,
)
from .errors import SessionError
from .events import RunFinished, RuleSelected, SubnetSelected, WorkspaceOpened
from .journal import Journal
from .lock import WorkspaceLock
from .store import RecordStore

Runner: TypeAlias = Callable[["Session", str, Mapping[str, object]], Record]


def _now() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _mint_session_id() -> str:
    stamp = _now().replace("-", "").replace(":", "")
    return f"{stamp}-{secrets.token_hex(3)}"


def _journal_default() -> bool:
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
        _append_open: bool = False,
    ) -> None:
        self.root = Path(root)
        self.session_id = session_id or _mint_session_id()
        self.ephemeral = ephemeral
        self._runner = runner
        self._journal: Journal | None = None
        self._lock: WorkspaceLock | None = None
        self._closed = False
        if journal:
            self._lock = WorkspaceLock(self.root / ".assay" / "lock")
            self._lock.acquire()
            self._journal = Journal(self.root / ".assay" / "events.jsonl")
        if _append_open:
            if self._journal is None:
                raise SessionError("cannot open a read-only session")
            self._journal.append(
                WorkspaceOpened(
                    at=_now(), root=str(self.root), session_id=self.session_id
                )
            )

    @classmethod
    def open(
        cls,
        root: Path,
        *,
        journal: bool | None = None,
        runner: Runner | None = None,
    ) -> "Session":
        enabled = _journal_default() if journal is None else journal
        return cls(root, journal=enabled, runner=runner, _append_open=enabled)

    @classmethod
    def resume(
        cls,
        root: Path,
        session_id: str | None = None,
        *,
        runner: Runner | None = None,
    ) -> "Session":
        journal = Journal(Path(root) / ".assay" / "events.jsonl")
        events = journal.read()
        opened = [event for event in events if isinstance(event, WorkspaceOpened)]
        if not opened:
            raise SessionError(f"no session journal under {root}")
        chosen = opened[-1]
        if session_id is not None and chosen.session_id != session_id:
            raise SessionError(f"no such session: {session_id}")
        return cls(
            root,
            session_id=chosen.session_id,
            journal=True,
            runner=runner,
        )

    @classmethod
    def read_only(
        cls, root: Path, *, runner: Runner | None = None
    ) -> "Session":
        return cls(root, journal=False, runner=runner)

    @classmethod
    def ephemeral(cls, *, runner: Runner | None = None) -> "Session":
        root = Path(tempfile.mkdtemp(prefix="assay-session-"))
        return cls(root, journal=True, runner=runner, ephemeral=True, _append_open=True)

    @property
    def journal_path(self) -> Path:
        return self.root / ".assay" / "events.jsonl"

    @property
    def store(self) -> RecordStore:
        return RecordStore(self.root)

    @property
    def events(self):
        return () if self._journal is None else self._journal.read()

    @property
    def state(self) -> SessionState:
        subnet: SubnetPayload | None = None
        rule: RulePayload | None = None
        last_run: RunPayload | None = None
        if self._journal is not None:
            for event in self._journal.read():
                if isinstance(event, SubnetSelected):
                    payload = self.store.read(event.record_id).payload
                    if isinstance(payload, SubnetPayload):
                        subnet = payload
                elif isinstance(event, RuleSelected):
                    payload = self.store.read(event.record_id).payload
                    if isinstance(payload, RulePayload):
                        rule = payload
                elif isinstance(event, RunFinished):
                    payload = self.store.read(event.record_id).payload
                    if isinstance(payload, RunPayload):
                        last_run = payload
        return SessionState(
            workspace=Workspace(root=self.root, session_id=self.session_id),
            subnet=subnet,
            rule=rule,
            last_run=last_run,
            records=self.store.all(),
        )

    def _require_journal(self) -> Journal:
        if self._journal is None:
            raise SessionError("this session is read-only; no journal to write")
        return self._journal

    def select_subnet(
        self,
        subnet: SubnetPayload,
        *,
        provenance: Provenance | None = None,
        source: SourceMeta | None = None,
    ) -> Record:
        journal = self._require_journal()
        record = Record(
            kind="subnet",
            id=f"subnet-{subnet.netuid}",
            created_at=_now(),
            payload=subnet,
            provenance=provenance or Provenance(),
            source=source,
        )
        self.store.write(record)
        journal.append(
            SubnetSelected(at=record.created_at, netuid=subnet.netuid, record_id=record.id)
        )
        return record

    def select_rule(
        self,
        rule: RulePayload,
        *,
        provenance: Provenance | None = None,
        source: SourceMeta | None = None,
    ) -> Record:
        journal = self._require_journal()
        record = Record(
            kind="rule",
            id=f"rule-{rule.rule_id}",
            created_at=_now(),
            payload=rule,
            provenance=provenance or Provenance(),
            source=source,
        )
        self.store.write(record)
        journal.append(
            RuleSelected(at=record.created_at, rule_id=rule.rule_id, record_id=record.id)
        )
        return record

    def run(self, name: str, **kwargs: object) -> Record:
        if self._closed:
            raise SessionError("session is closed")
        if self._runner is None:
            from ..commands.registry import dispatch

            record = dispatch(self, name, **kwargs)
        else:
            record = self._runner(self, name, kwargs)
        self.store.write(record)
        if self._journal is not None and isinstance(record.payload, RunPayload):
            state = self.state
            self._journal.append(
                RunFinished(
                    at=record.created_at,
                    record_id=record.id,
                    rule_id=state.rule.rule_id if state.rule else "",
                )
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
