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
from .errors import RecordError, SessionError
from .events import RunFinished, RuleSelected, SubnetSelected, WorkspaceOpened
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
        subnet_resolver: SubnetResolver | None = None,
        rule_resolver: RuleResolver | None = None,
        _append_open: bool = False,
    ) -> None:
        self.root = Path(root)
        self.session_id = session_id or _mint_session_id()
        self.ephemeral = ephemeral
        self._runner = runner
        self._subnet_resolver = subnet_resolver
        self._rule_resolver = rule_resolver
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
        """Open an existing workspace without appending a new workspace_opened."""
        journal = Journal(Path(root) / ".assay" / "events.jsonl")
        opened = [
            event for event in journal.read() if isinstance(event, WorkspaceOpened)
        ]
        if not opened:
            raise SessionError(f"no session journal under {root}")
        return cls(
            root,
            session_id=opened[-1].session_id,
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
        """Point this session at an earlier id in the same journal."""
        opened = {
            event.session_id
            for event in self.events
            if isinstance(event, WorkspaceOpened)
        }
        if session_id not in opened:
            raise SessionError(f"no such session: {session_id}")
        self.session_id = session_id

    @property
    def workspace(self) -> Workspace:
        return Workspace(root=self.root, session_id=self.session_id)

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
        netuid: int,
        *,
        provenance: Provenance | None = None,
        source: SourceMeta | None = None,
    ) -> SubnetPayload:
        journal = self._require_journal()
        record_id = f"subnet-{netuid}"
        try:
            existing = self.store.read(record_id)
        except RecordError:
            existing = None
        if existing is not None and isinstance(existing.payload, SubnetPayload):
            journal.append(
                SubnetSelected(at=_now(), netuid=netuid, record_id=record_id)
            )
            return existing.payload
        if self._subnet_resolver is None:
            raise SessionError(f"no subnet record for netuid {netuid}")
        subnet = self._subnet_resolver(netuid)
        record = Record(
            kind="subnet",
            id=record_id,
            created_at=_now(),
            payload=subnet,
            provenance=provenance or Provenance(),
            source=source,
        )
        self.store.write(record)
        journal.append(
            SubnetSelected(at=record.created_at, netuid=netuid, record_id=record.id)
        )
        return subnet

    def select_rule(
        self,
        rule_id: str,
        *,
        provenance: Provenance | None = None,
        source: SourceMeta | None = None,
    ) -> RulePayload:
        journal = self._require_journal()
        record_id = f"rule-{rule_id}"
        try:
            existing = self.store.read(record_id)
        except RecordError:
            existing = None
        if existing is not None and isinstance(existing.payload, RulePayload):
            journal.append(
                RuleSelected(at=_now(), rule_id=rule_id, record_id=record_id)
            )
            return existing.payload
        if self._rule_resolver is None:
            raise SessionError(f"no rule record for {rule_id}")
        rule = self._rule_resolver(rule_id)
        record = Record(
            kind="rule",
            id=record_id,
            created_at=_now(),
            payload=rule,
            provenance=provenance or Provenance(),
            source=source,
        )
        self.store.write(record)
        journal.append(
            RuleSelected(at=record.created_at, rule_id=rule_id, record_id=record.id)
        )
        return rule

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
