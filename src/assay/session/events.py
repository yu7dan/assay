"""Append-only session events; the journal references record ids, never payloads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, TypeAlias


@dataclass(frozen=True, slots=True)
class WorkspaceOpened:
    type: ClassVar[str] = "workspace_opened"
    at: str
    root: str
    session_id: str


@dataclass(frozen=True, slots=True)
class SubnetSelected:
    type: ClassVar[str] = "subnet_selected"
    at: str
    netuid: int
    record_id: str


@dataclass(frozen=True, slots=True)
class RuleSelected:
    type: ClassVar[str] = "rule_selected"
    at: str
    rule_id: str
    record_id: str


@dataclass(frozen=True, slots=True)
class RunFinished:
    type: ClassVar[str] = "run_finished"
    at: str
    record_id: str
    rule_id: str


Event: TypeAlias = WorkspaceOpened | SubnetSelected | RuleSelected | RunFinished

_EVENTS: dict[str, type] = {
    WorkspaceOpened.type: WorkspaceOpened,
    SubnetSelected.type: SubnetSelected,
    RuleSelected.type: RuleSelected,
    RunFinished.type: RunFinished,
}


def encode(event: Event) -> dict[str, object]:
    out: dict[str, object] = {"type": event.type}
    for field in ("at", "root", "session_id", "netuid", "record_id", "rule_id"):
        if hasattr(event, field):
            out[field] = getattr(event, field)
    return out


def decode(data: dict[str, object]) -> Event:
    kind = data.get("type")
    cls = _EVENTS.get(str(kind))
    if cls is None:
        raise ValueError(f"unknown session event: {kind!r}")
    fields = {name for name in cls.__dataclass_fields__ if name != "type"}
    kwargs = {key: value for key, value in data.items() if key in fields}
    try:
        return cls(**kwargs)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError(f"bad {kind} event: {exc}") from exc
