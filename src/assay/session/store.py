"""`.assay/records/<id>.json`: immutable, atomic, digest-checked on load."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from ..records import Record, dumps, from_dict
from .errors import RecordError


class RecordStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    @property
    def directory(self) -> Path:
        return self.root / ".assay" / "records"

    def _path(self, record_id: str) -> Path:
        if not record_id or any(ch in record_id for ch in "/\\.."):
            raise RecordError(f"unsafe record id: {record_id!r}")
        return self.directory / f"{record_id}.json"

    def write(self, record: Record) -> Path:
        path = self._path(record.id)
        if path.exists():
            current = self.read(record.id)
            if current.digest == record.digest:
                return path
            raise RecordError(f"record {record.id} is immutable")
        path.parent.mkdir(parents=True, exist_ok=True)
        text = dumps(record)
        handle, temporary = tempfile.mkstemp(
            dir=path.parent, prefix=f".{record.id}.", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        except BaseException as exc:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            if isinstance(exc, OSError):
                raise RecordError(f"could not write record {record.id}: {exc}") from exc
            raise
        return path

    def read(self, record_id: str) -> Record:
        path = self._path(record_id)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise RecordError(f"record {record_id} is missing") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise RecordError(f"record {record_id} is unreadable: {exc}") from exc
        try:
            return from_dict(data)
        except (ValueError, KeyError, TypeError) as exc:
            raise RecordError(f"record {record_id} is corrupt: {exc}") from exc

    def all(self) -> tuple[Record, ...]:
        if not self.directory.exists():
            return ()
        records: list[Record] = []
        for path in sorted(self.directory.glob("*.json")):
            records.append(self.read(path.stem))
        return tuple(sorted(records, key=lambda record: (record.created_at, record.id)))


__all__ = ["RecordStore"]
