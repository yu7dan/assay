"""One writer per workspace, with stale-pid recovery."""

from __future__ import annotations

import os
from pathlib import Path

from .errors import SessionLocked


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class WorkspaceLock:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._owned = False

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for attempt in (0, 1):
            try:
                handle = os.open(
                    self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644
                )
            except FileExistsError as exc:
                if attempt == 1:
                    raise SessionLocked(
                        f"another assay writer holds {self.path}"
                    ) from exc
                try:
                    pid = int(self.path.read_text().strip())
                except (OSError, ValueError):
                    pid = -1
                if pid > 0 and _alive(pid):
                    raise SessionLocked(
                        f"another assay writer (pid {pid}) holds {self.path}"
                    ) from exc
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
                continue
            try:
                os.write(handle, str(os.getpid()).encode("ascii"))
                os.fsync(handle)
            finally:
                os.close(handle)
            self._owned = True
            return

    def release(self) -> None:
        if not self._owned:
            return
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        self._owned = False

    def __enter__(self) -> "WorkspaceLock":
        self.acquire()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.release()


__all__ = ["WorkspaceLock"]
