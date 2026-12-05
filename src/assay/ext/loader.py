"""Build the extension report used by ``assay ext list``.

Classification happens before import: untrusted, disabled, and shadowed files
are never executed. Project files are read once for the trust manifest and the
same bytes are compiled for the winning candidate.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from .. import __version__
from ..capability.registry import CapabilityError, evaluate_items, get_capability
from ..capability.types import (
    Capability,
    ExtensionKind,
    ItemStatus,
    Level,
    LoadContext,
    LoadOptions,
    SourceMeta,
)
from ..discovery.trust import (
    TrustStore,
    default_config_dir,
    discover_project_entries,
    manifest_hash_from_entries,
    workspace_hash,
)
from .api import build_api
from .models import Extension
from .plugin import PluginLoadError, _load_plugin_data
from .providers import candidate_items
from .registry import ensure_extensions_registered


@dataclass(frozen=True)
class ExtensionConfig:
    disabled: frozenset[str]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ExtEntry:
    """One row in ``assay ext list``."""

    name: str
    kind: ExtensionKind
    status: ItemStatus
    source: SourceMeta
    reason: str = ""
    description: str = ""
    entry: str = ""

    @property
    def level(self) -> Level:
        return self.source.level

    @property
    def path(self) -> str:
        return self.source.path

    @property
    def provider(self) -> str:
        return self.source.provider


@dataclass(frozen=True)
class ExtReport:
    workspace: str
    workspace_hash: str
    manifest_hash: str | None
    trusted: bool
    trust_persisted: bool
    extensions_enabled: bool
    entries: tuple[ExtEntry, ...]
    warnings: tuple[str, ...] = ()
    trust_error: str | None = None

    def count(self, status: ItemStatus) -> int:
        return sum(1 for entry in self.entries if entry.status is status)


def _read_disabled(path: Path, warnings: list[str]) -> frozenset[str]:
    if not path.is_file():
        return frozenset()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        warnings.append(f"[{path}] ignored extension config: {exc}")
        return frozenset()
    if not isinstance(payload, dict):
        warnings.append(f"[{path}] ignored extension config: expected an object")
        return frozenset()
    raw = payload.get("disabled", [])
    if not isinstance(raw, list):
        warnings.append(f"[{path}] ignored extension config: 'disabled' must be a list")
        return frozenset()
    return frozenset(item for item in raw if isinstance(item, str) and item)


def read_extension_config(cwd: Path, config_dir: Path) -> ExtensionConfig:
    """Merge user and project ``extensions.json`` disable lists."""

    warnings: list[str] = []
    disabled = set(_read_disabled(config_dir / "extensions.json", warnings))
    disabled.update(_read_disabled(cwd / ".assay" / "extensions.json", warnings))
    return ExtensionConfig(frozenset(disabled), tuple(warnings))


def _truthy(value: str | None) -> bool:
    return value is not None and value.lower() in {"1", "true", "yes", "on"}


def _entry(
    item: Extension,
    status: ItemStatus,
    reason: str = "",
    loaded: Extension | None = None,
) -> ExtEntry:
    value = item if loaded is None else loaded
    return ExtEntry(
        name=value.name,
        kind=value.kind,
        status=status,
        source=value._source,
        reason=reason,
        description=value.description,
        entry=value.entry,
    )


def _load_candidate(item: Extension, root: Path, warnings: list[str]) -> ExtEntry:
    if item._source.level == "project":
        data = item._data
        if data is None:
            return _entry(
                item, ItemStatus.INVALID, "project file was not readable at trust check"
            )
    else:
        try:
            data = Path(item.path).read_bytes()
        except OSError as exc:
            warnings.append(f"[{item.path}] unreadable plugin: {exc}")
            return _entry(item, ItemStatus.INVALID, f"unreadable plugin: {exc}")

    if item._source.level == "project":
        actual = hashlib.sha256(data).hexdigest()
        if item.sha256 is None or actual != item.sha256:
            return _entry(
                item,
                ItemStatus.INVALID,
                "project file changed after the trust check",
            )

    try:
        loaded = _load_plugin_data(
            Path(item.path),
            item.kind,
            item._source,
            build_api(root, __version__),
            data,
            expected_name=item.name,
        )
    except PluginLoadError as exc:
        warnings.append(f"[{item.path}] {exc}")
        return _entry(item, ItemStatus.INVALID, str(exc))
    return _entry(item, ItemStatus.ACTIVE, loaded=loaded)


def build_report(
    cwd: Path | str | None = None,
    *,
    home: Path | str | None = None,
    config_dir: Path | str | None = None,
    trust_project: bool = False,
    trust_always: bool = False,
    no_extensions: bool = False,
    disabled: frozenset[str] | None = None,
    environ: Mapping[str, str] | None = None,
    builtin_dir: Path | str | None = None,
) -> ExtReport:
    """Discover and evaluate every extension without running inactive code."""

    environment = os.environ if environ is None else environ
    root = Path.cwd() if cwd is None else Path(cwd)
    root = root.expanduser().resolve()
    home_dir = Path(home or Path.home()).expanduser().resolve()
    user_config = (
        Path(config_dir or default_config_dir(home_dir)).expanduser().resolve()
    )
    extensions_enabled = not (
        no_extensions or _truthy(environment.get("ASSAY_NO_EXTENSIONS"))
    )

    project_manifest = discover_project_entries(root)
    manifest = manifest_hash_from_entries(root, project_manifest.entries)
    trust_store = TrustStore(user_config / "trust.json")
    persisted = trust_store.is_trusted_manifest(root, manifest)
    trust_error: str | None = None
    trust_warnings: list[str] = []
    if trust_always and extensions_enabled:
        if manifest is None:
            trust_error = (
                "cannot remember trust: no readable project extension manifest"
            )
        else:
            trust_store.trust_manifest(root, manifest)
            persisted = True
    if trust_project and extensions_enabled and manifest is None:
        trust_warnings.append(
            "--trust-project ignored: no readable project extension manifest"
        )
    trusted = persisted or (
        trust_project and extensions_enabled and manifest is not None
    )

    config = read_extension_config(root, user_config)
    disabled_ids = set(config.disabled)
    if disabled:
        disabled_ids.update(disabled)

    ctx = LoadContext(
        cwd=root,
        home=home_dir,
        config_dir=user_config,
        trusted=trusted,
        extensions_enabled=extensions_enabled,
        manifest_hash=manifest,
        builtin_dir=Path(builtin_dir or Path(__file__).parent / "builtin"),
    )
    ensure_extensions_registered()
    project = {entry.path: entry for entry in project_manifest.entries}

    entries: list[ExtEntry] = []
    warnings: list[str] = list(config.warnings) + trust_warnings
    for kind in ("adapter", "scenario"):
        capability = get_capability(kind)
        if capability is None:
            raise CapabilityError(f'capability "{kind}" was not registered')
        result = evaluate_items(
            cast("Capability[Extension]", capability),
            candidate_items(kind, ctx, project),
            LoadOptions[Extension](disabled=frozenset(disabled_ids)),
        )
        warnings.extend(result.warnings)
        for evaluated in result.entries:
            item = evaluated.item
            if evaluated.status is ItemStatus.ACTIVE:
                entries.append(_load_candidate(item, root, warnings))
            else:
                entries.append(_entry(item, evaluated.status, evaluated.reason))

    return ExtReport(
        workspace=str(root),
        workspace_hash=workspace_hash(root),
        manifest_hash=manifest,
        trusted=trusted,
        trust_persisted=persisted,
        extensions_enabled=extensions_enabled,
        entries=tuple(entries),
        warnings=tuple(warnings),
        trust_error=trust_error,
    )
