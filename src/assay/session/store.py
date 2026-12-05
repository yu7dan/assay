"""`.assay/records/<id>.json`: immutable, atomic via link, digest-checked."""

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
        if not record_id or any(ch in record_id for ch in "/\\\x00"):
            raise RecordError(f"unsafe record id: {record_id!r}")
        return self.directory / f"{record_id}.json"

    def write(self, record: Record) -> Path:
        path = self._path(record.id)
        if path.exists():
            return self._existing(path, record)
        path.parent.mkdir(parents=True, exist_ok=True)
        text = dumps(record) + "\n"
        handle, temporary = tempfile.mkstemp(
            dir=path.parent, prefix=f".{record.id}.", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                return self._existing(path, record)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        except OSError as exc:
            raise RecordError(f"could not write record {record.id}: {exc}") from exc
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
        return path

    def _existing(self, path: Path, record: Record) -> Path:
        current = self.read(path.stem)
        if current.digest == record.digest:
            return path
        raise RecordError(f"record {record.id} is immutable")

    def read(self, record_id: str) -> Record:
        path = self._path(record_id)
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise RecordError(f"record {record_id} is missing") from exc
        except (OSError, UnicodeDecodeError) as exc:
            raise RecordError(f"record {record_id} is unreadable: {exc}") from exc
        try:
            data = json.loads(text)
            return from_dict(data)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise RecordError(f"record {record_id} is corrupt: {exc}") from exc

    def all(self) -> tuple[Record, ...]:
        if not self.directory.exists():
            return ()
        return tuple(
            sorted(
                (self.read(path.stem) for path in sorted(self.directory.glob("*.json"))),
                key=lambda record: (record.created_at, record.id),
            )
        )


__all__ = ["RecordStore"]
