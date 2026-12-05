"""Build the extension report used by ``assay ext list``."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ..capability.registry import load_capability
from ..capability.types import (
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
    manifest_hash,
    workspace_hash,
)
from .models import Extension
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
    extensions_enabled: bool
    entries: tuple[ExtEntry, ...]
    warnings: tuple[str, ...] = ()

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


def build_report(
    cwd: Path | str | None = None,
    *,
    home: Path | str | None = None,
    config_dir: Path | str | None = None,
    trust_project: bool = False,
    no_extensions: bool = False,
    disabled: frozenset[str] | None = None,
    environ: Mapping[str, str] | None = None,
    builtin_dir: Path | str | None = None,
) -> ExtReport:
    """Discover and evaluate every extension without running untrusted code."""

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

    trust_store = TrustStore(user_config / "trust.json")
    if trust_project and extensions_enabled:
        trust_store.trust(root)
    trusted = trust_store.is_trusted(root)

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
        manifest_hash=manifest_hash(root),
        builtin_dir=Path(builtin_dir or Path(__file__).parent / "builtin"),
    )
    ensure_extensions_registered()

    entries: list[ExtEntry] = []
    warnings: list[str] = list(config.warnings)
    for kind in ("adapter", "scenario"):
        result = load_capability(
            kind,
            ctx,
            LoadOptions[Extension](disabled=frozenset(disabled_ids)),
        )
        warnings.extend(result.warnings)
        for evaluated in result.entries:
            item = evaluated.item
            entries.append(
                ExtEntry(
                    name=item.name,
                    kind=item.kind,
                    status=evaluated.status,
                    source=evaluated.source,
                    reason=evaluated.reason,
                    description=item.description,
                    entry=item.entry,
                )
            )

    return ExtReport(
        workspace=str(root),
        workspace_hash=workspace_hash(root),
        manifest_hash=ctx.manifest_hash,
        trusted=trusted,
        extensions_enabled=extensions_enabled,
        entries=tuple(entries),
        warnings=tuple(warnings),
    )
