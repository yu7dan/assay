"""Workspace writer lock held on the `.assay` directory.

`flock` is attached to the directory inode, so deleting `.assay/.lock` does not
let a third writer in while the first still holds the directory. The `.lock`
file is a visible marker (pid), not the lock itself.
"""

from __future__ import annotations

import os
from pathlib import Path

from .errors import SessionError, SessionLocked

try:  # pragma: no cover - platform split
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]

try:  # pragma: no cover
    import msvcrt
except ImportError:  # pragma: no cover
    msvcrt = None  # type: ignore[assignment]


class WorkspaceLock:
    def __init__(self, root: Path) -> None:
        self.directory = Path(root) / ".assay"
        self.marker = self.directory / ".lock"
        self._fd: int | None = None

    def acquire(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        if fcntl is None and msvcrt is None:
            raise SessionError("file locks are not supported on this platform")
        if fcntl is not None:
            fd = os.open(self.directory, os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                os.close(fd)
                raise SessionLocked(
                    f"another assay writer holds {self.directory}"
                ) from exc
            self._fd = fd
        else:  # pragma: no cover - Windows
            fd = os.open(self.marker, os.O_CREAT | os.O_RDWR, 0o644)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                os.close(fd)
                raise SessionLocked(
                    f"another assay writer holds {self.marker}"
                ) from exc
            self._fd = fd
        try:
            with self.marker.open("w", encoding="ascii") as handle:
                handle.write(str(os.getpid()))
        except OSError:
            pass

    def release(self) -> None:
        if self._fd is None:
            return
        if fcntl is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            finally:
                os.close(self._fd)
        else:  # pragma: no cover - Windows
            try:
                msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
            finally:
                os.close(self._fd)
        self._fd = None


__all__ = ["WorkspaceLock"]
