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
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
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


@dataclass(frozen=True)
class ProjectEntry:
    """One project extension file, as the TUI trust prompt sees it."""

    path: str
    kind: str
    sha256: str | None
    outside_root: bool = False
    #: The exact bytes hashed for trust. The loader executes these bytes, not
    #: a second read of the path.
    _data: bytes | None = field(default=None, repr=False, compare=False)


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
            try:
                resolved_path = path.resolve()
            except (OSError, RuntimeError):
                entries.append(
                    ProjectEntry(path=str(path.absolute()), kind=kind, sha256=None)
                )
                continue
            try:
                resolved_path.relative_to(resolved)
            except ValueError:
                entries.append(
                    ProjectEntry(
                        path=str(resolved_path),
                        kind=kind,
                        sha256=None,
                        outside_root=True,
                    )
                )
                continue
            if not resolved_path.is_file():
                continue
            try:
                data = resolved_path.read_bytes()
            except OSError:
                data = None
                digest = None
            else:
                assert data is not None
                digest = hashlib.sha256(data).hexdigest()
            entries.append(
                ProjectEntry(
                    path=str(resolved_path), kind=kind, sha256=digest, _data=data
                )
            )
    return ProjectEntries(root=resolved, entries=tuple(entries))


def manifest_hash_from_entries(
    root: Path, entries: Sequence[ProjectEntry]
) -> str | None:
    """Hash a manifest that was already read once; never re-read the files."""

    if not entries:
        return None
    resolved = root.expanduser().resolve()
    digest = hashlib.sha256()
    for entry in entries:
        if entry.outside_root or entry.sha256 is None:
            return None
        try:
            relative = Path(entry.path).relative_to(resolved).as_posix()
        except ValueError:
            return None
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(entry.sha256.encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def manifest_hash(root: Path) -> str | None:
    """Hash the project extension manifest, or ``None`` when there are none."""

    resolved = root.expanduser().resolve()
    manifest = discover_project_entries(resolved)
    return manifest_hash_from_entries(resolved, manifest.entries)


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
        return self.is_trusted_manifest(root, manifest_hash(root))

    def is_trusted_manifest(self, root: Path, manifest: str | None) -> bool:
        record = self.get(root)
        return (
            record is not None
            and manifest is not None
            and record.manifest_hash == manifest
            and Path(record.workspace) == root.expanduser().resolve()
        )

    def trust(self, root: Path) -> TrustRecord:
        manifest = manifest_hash(root)
        if manifest is None:
            raise ValueError("cannot remember trust without a project manifest")
        return self.trust_manifest(root, manifest)

    def trust_manifest(self, root: Path, manifest: str) -> TrustRecord:
        resolved = root.expanduser().resolve()
        record = TrustRecord(
            workspace=str(resolved),
            workspace_hash=workspace_hash(resolved),
            manifest_hash=manifest,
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
