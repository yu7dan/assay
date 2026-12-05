"""Remember which workspaces may run project extensions.

Trust is keyed by a hash of the resolved workspace path and bound to a hash of
every ``.assay/adapters/*.py`` and ``.assay/scenarios/*.py`` file. Editing,
adding, or removing a project extension changes the manifest hash and makes the
workspace untrusted again until the user confirms.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "assay.trust/1"


def default_config_dir(home: Path | None = None) -> Path:
    """The user extension directory (``~/.config/assay`` by default)."""

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "assay"
    return (home or Path.home()) / ".config" / "assay"


def workspace_hash(root: Path) -> str:
    """Stable identity for a workspace path."""

    resolved = str(root.expanduser().resolve())
    return hashlib.sha256(resolved.encode("utf-8")).hexdigest()


def _extension_files(root: Path) -> list[Path]:
    base = root / ".assay"
    files: list[Path] = []
    for folder in ("adapters", "scenarios"):
        directory = base / folder
        if directory.is_dir():
            files.extend(path for path in directory.glob("*.py") if path.is_file())
    return sorted(files, key=lambda path: path.relative_to(root).as_posix())


def manifest_hash(root: Path) -> str | None:
    """Hash the project extension manifest, or ``None`` when there are none."""

    files = _extension_files(root)
    if not files:
        return None
    digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(root).as_posix()
        try:
            body = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            return None
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(body.encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


@dataclass(frozen=True)
class ProjectEntry:
    """One project extension file, as the TUI trust prompt sees it."""

    path: str
    kind: str
    sha256: str | None


@dataclass(frozen=True)
class ProjectEntries:
    """The project extension manifest without importing any of it."""

    root: Path
    entries: tuple[ProjectEntry, ...]


def discover_project_entries(root: Path) -> ProjectEntries:
    """Scan the project extension directories; never execute a file."""

    resolved = root.expanduser().resolve()
    entries: list[ProjectEntry] = []
    for kind in ("adapter", "scenario"):
        directory = resolved / ".assay" / f"{kind}s"
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.py")):
            if not path.is_file():
                continue
            try:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                digest = None
            entries.append(
                ProjectEntry(path=str(path.resolve()), kind=kind, sha256=digest)
            )
    return ProjectEntries(root=resolved, entries=tuple(entries))


TrustProbe = Callable[[Path], ProjectEntries]


@dataclass(frozen=True)
class TrustRecord:
    workspace: str
    workspace_hash: str
    manifest_hash: str
    trusted_at: str


class TrustStore:
    """A small JSON store of trusted workspaces."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read(self) -> dict[str, object]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        workspaces = data.get("workspaces")
        return workspaces if isinstance(workspaces, dict) else {}

    def get(self, root: Path) -> TrustRecord | None:
        key = workspace_hash(root)
        raw = self._read().get(key)
        if not isinstance(raw, dict):
            return None
        workspace = raw.get("workspace")
        manifest = raw.get("manifest_hash")
        trusted_at = raw.get("trusted_at")
        if (
            not isinstance(workspace, str)
            or not isinstance(manifest, str)
            or not isinstance(trusted_at, str)
        ):
            return None
        return TrustRecord(workspace, key, manifest, trusted_at)

    def is_trusted(self, root: Path) -> bool:
        record = self.get(root)
        current = manifest_hash(root)
        return (
            record is not None
            and current is not None
            and record.manifest_hash == current
            and Path(record.workspace) == root.expanduser().resolve()
        )

    def trust(self, root: Path) -> TrustRecord:
        resolved = root.expanduser().resolve()
        record = TrustRecord(
            workspace=str(resolved),
            workspace_hash=workspace_hash(resolved),
            manifest_hash=manifest_hash(resolved) or "",
            trusted_at=datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
        )
        workspaces = self._read()
        workspaces[record.workspace_hash] = {
            "workspace": record.workspace,
            "manifest_hash": record.manifest_hash,
            "trusted_at": record.trusted_at,
        }
        payload = {"schema_version": SCHEMA, "workspaces": workspaces}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(
            dir=self.path.parent, prefix=".trust-", suffix=".json"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return record

    def revoke(self, root: Path) -> None:
        workspaces = self._read()
        workspaces.pop(workspace_hash(root), None)
        payload = {"schema_version": SCHEMA, "workspaces": workspaces}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
