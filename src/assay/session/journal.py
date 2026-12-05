"""`.assay/events.jsonl`: one event per line, fsynced, repaired after a crash.

Only a torn *tail* is repaired (truncated back to the last newline). A complete
line that is not a known event is corruption, not a crash in progress, and is
refused.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .errors import JournalError
from .events import Event, decode, encode


class Journal:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def append(self, event: Event) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(encode(event), sort_keys=True) + "\n"
        handle = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            os.write(handle, line.encode("utf-8"))
            os.fsync(handle)
        except OSError as exc:
            raise JournalError(f"could not append to {self.path}: {exc}") from exc
        finally:
            os.close(handle)

    def read(self) -> tuple[Event, ...]:
        if not self.path.exists():
            return ()
        data = self.path.read_bytes()
        if not data:
            return ()
        last_newline = data.rfind(b"\n")
        if last_newline != len(data) - 1:
            # A crash between write and newline: drop the torn line.
            keep = last_newline + 1
            os.truncate(self.path, keep)
            data = data[:keep]
        if not data:
            return ()
        events: list[Event] = []
        for number, raw in enumerate(data.splitlines(), start=1):
            if not raw.strip():
                continue
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise JournalError(
                    f"{self.path}: line {number} is not JSON ({exc.msg})"
                ) from exc
            if not isinstance(payload, dict):
                raise JournalError(f"{self.path}: line {number} is not an event")
            try:
                events.append(decode(payload))
            except ValueError as exc:
                raise JournalError(f"{self.path}: line {number}: {exc}") from exc
        return tuple(events)


__all__ = ["Journal"]
