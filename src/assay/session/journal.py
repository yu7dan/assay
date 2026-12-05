"""Per-session `.assay/sessions/<id>/events.jsonl`: ordered, fsynced, repaired."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .errors import JournalError
from .events import Event, decode, encode


def _write_all(handle: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(handle, view)
        if written <= 0:
            raise JournalError("journal write returned no bytes")
        view = view[written:]


class Journal:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def read(self) -> tuple[tuple[Event, ...], bool]:
        """Return events and whether a torn tail was discarded."""
        if not self.path.exists():
            return (), False
        data = self.path.read_bytes()
        if not data:
            return (), False
        last = data.rfind(b"\n")
        torn = last != len(data) - 1
        if torn:
            keep = last + 1
            os.truncate(self.path, keep)
            handle = os.open(self.path, os.O_RDONLY)
            try:
                os.fsync(handle)
            finally:
                os.close(handle)
            data = data[:keep]
        events: list[Event] = []
        for number, raw in enumerate(data.splitlines(), start=1):
            if not raw.strip():
                continue
            try:
                payload = json.loads(raw)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise JournalError(
                    f"{self.path}: line {number} is not JSON"
                ) from exc
            if not isinstance(payload, dict):
                raise JournalError(f"{self.path}: line {number} is not an event")
            try:
                event = decode(payload)
            except ValueError as exc:
                raise JournalError(f"{self.path}: line {number}: {exc}") from exc
            if event.seq != len(events) + 1:
                raise JournalError(
                    f"{self.path}: line {number} has seq {event.seq}, "
                    f"expected {len(events) + 1}"
                )
            events.append(event)
        return tuple(events), torn

    def append(self, event: Event) -> None:
        events, _ = self.read()
        if event.seq != len(events) + 1:
            raise JournalError(
                f"event seq {event.seq} is not next ({len(events) + 1})"
            )
        existed = self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(encode(event), sort_keys=True) + "\n"
        handle = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            _write_all(handle, line.encode("utf-8"))
            os.fsync(handle)
        except OSError as exc:
            raise JournalError(f"could not append to {self.path}: {exc}") from exc
        finally:
            os.close(handle)
        if not existed:
            directory = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)


__all__ = ["Journal"]
