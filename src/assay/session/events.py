"""One event envelope: `{seq, at, type, data}`, with a closed data shape."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

EventType = Literal[
    "workspace_opened",
    "subnet_selected",
    "rule_selected",
    "run_finished",
    "command_finished",
]

_DATA_KEYS: dict[str, set[str]] = {
    "workspace_opened": {"root", "session_id"},
    "subnet_selected": {"netuid", "record_id", "record_sha256"},
    "rule_selected": {"rule_id", "record_id", "record_sha256"},
    "run_finished": {"record_id", "record_sha256", "rule_id"},
    "command_finished": {"kind", "record_id", "record_sha256", "rule_id"},
}
_REQUIRED = set(_DATA_KEYS)
_ENVELOPE = {"seq", "at", "type", "data"}


@dataclass(frozen=True, slots=True)
class Event:
    seq: int
    at: str
    type: EventType
    data: dict[str, object]


def make(seq: int, at: str, type: EventType, **data: object) -> Event:
    if type not in _DATA_KEYS:
        raise ValueError(f"unknown session event: {type!r}")
    expected = _DATA_KEYS[type]
    if set(data) != expected:
        raise ValueError(
            f"{type} needs exactly {sorted(expected)}, got {sorted(data)}"
        )
    return Event(seq=seq, at=at, type=type, data=dict(data))


def encode(event: Event) -> dict[str, object]:
    return {
        "seq": event.seq,
        "at": event.at,
        "type": event.type,
        "data": dict(event.data),
    }


def decode(raw: dict[str, object]) -> Event:
    if set(raw) != _ENVELOPE:
        raise ValueError(f"event envelope must be exactly {sorted(_ENVELOPE)}")
    seq = raw["seq"]
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise ValueError("event seq must be a positive integer")
    at = raw["at"]
    kind = raw["type"]
    data = raw["data"]
    if not isinstance(at, str):
        raise ValueError("event at must be a string")
    if not isinstance(kind, str) or kind not in _DATA_KEYS:
        raise ValueError(f"unknown session event: {kind!r}")
    if not isinstance(data, dict):
        raise ValueError("event data must be an object")
    expected = _DATA_KEYS[kind]
    if set(data) != expected:
        raise ValueError(f"{kind} needs exactly {sorted(expected)}, got {sorted(data)}")
    if kind != "workspace_opened":
        sha = data.get("record_sha256")
        if (
            not isinstance(sha, str)
            or len(sha) != 64
            or any(c not in "0123456789abcdef" for c in sha)
        ):
            raise ValueError("event record_sha256 must be a sha256 hex digest")
    return Event(seq=seq, at=at, type=kind, data=dict(data))  # type: ignore[arg-type]


__all__ = ["Event", "EventType", "decode", "encode", "make"]
