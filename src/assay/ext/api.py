"""The only object a plugin receives from assay."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class AssayAPI:
    """Exactly six callable/read-only entries, nothing from assay's internals."""

    cwd: str
    schema: str
    version: str
    read_text: Callable[[str], str]
    read_json: Callable[[str], object]
    run: Callable[[Sequence[str]], RunResult]


def _resolve(root: Path, path: str | Path) -> Path:
    candidate = Path(path).expanduser()
    return candidate if candidate.is_absolute() else root / candidate


def build_api(cwd: Path, version: str) -> AssayAPI:
    root = cwd.expanduser().resolve()

    def read_text(path: str) -> str:
        return _resolve(root, path).read_text(encoding="utf-8")

    def read_json(path: str) -> object:
        return json.loads(_resolve(root, path).read_text(encoding="utf-8"))

    def run(command: Sequence[str]) -> RunResult:
        if isinstance(command, (str, bytes)):
            raise TypeError("run() takes an argv sequence, not a shell string")
        try:
            completed = subprocess.run(
                list(command),
                cwd=root,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except FileNotFoundError as exc:
            return RunResult(127, "", str(exc))
        except subprocess.TimeoutExpired as exc:
            return RunResult(124, "", str(exc))
        except OSError as exc:
            return RunResult(126, "", str(exc))
        return RunResult(completed.returncode, completed.stdout, completed.stderr)

    return AssayAPI(
        cwd=str(root),
        schema="assay.ext/1",
        version=version,
        read_text=read_text,
        read_json=read_json,
        run=run,
    )
