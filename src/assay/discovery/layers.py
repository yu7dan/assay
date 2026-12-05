"""Find extension files in the builtin, user, and project layers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..capability.types import ExtensionKind, Level


@dataclass(frozen=True)
class Candidate:
    """One ``.py`` file that may define an adapter or scenario."""

    path: Path
    level: Level
    kind: ExtensionKind


def _layer_dir(
    level: Level,
    kind: ExtensionKind,
    cwd: Path,
    home: Path,
    config_dir: Path,
    builtin_dir: Path | None,
) -> Path | None:
    if level == "builtin":
        return None if builtin_dir is None else builtin_dir / f"{kind}s"
    if level == "user":
        return config_dir / f"{kind}s"
    if level == "project":
        return cwd / ".assay" / f"{kind}s"
    return None


def _files(directory: Path | None) -> tuple[Path, ...]:
    if directory is None or not directory.is_dir():
        return ()
    found: list[Path] = []
    for path in directory.glob("*.py"):
        try:
            resolved = path.resolve()
        except (OSError, RuntimeError):
            continue
        if resolved.is_file():
            found.append(resolved)
    return tuple(sorted(found))


def discover_candidates(
    kind: ExtensionKind,
    cwd: Path,
    home: Path,
    config_dir: Path,
    builtin_dir: Path | None = None,
) -> tuple[Candidate, ...]:
    """Return candidates in increasing precedence: builtin, user, project."""

    candidates: list[Candidate] = []
    for level in ("builtin", "user", "project"):
        directory = _layer_dir(level, kind, cwd, home, config_dir, builtin_dir)
        candidates.extend(Candidate(path, level, kind) for path in _files(directory))
    return tuple(candidates)
