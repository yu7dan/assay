"""Types for the capability registry.

These are dataclasses and protocols, not a transliteration of omp's TypeScript.
The invariant that matters for v1 is: every loaded item has a ``_source``, and
the source says who provided it and where it came from.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Generic, Literal, Protocol, TypeVar

Level = Literal["builtin", "user", "project", "package"]
ExtensionKind = Literal["adapter", "scenario"]


@dataclass(frozen=True)
class SourceMeta:
    """Where an item came from."""

    provider: str
    provider_name: str
    path: str
    level: Level
    plugin_name: str | None = None


class Sourced(Protocol):
    """An item that can be attributed to a provider and a path."""

    @property
    def _source(self) -> SourceMeta: ...


T = TypeVar("T", bound=Sourced)


@dataclass(frozen=True)
class LoadContext:
    """Everything a provider may read while loading.

    ``trusted`` and ``extensions_enabled`` are security inputs, not hints.
    A project provider must not import project code unless both are true.
    """

    cwd: Path
    home: Path
    config_dir: Path
    trusted: bool = False
    extensions_enabled: bool = True
    manifest_hash: str | None = None
    builtin_dir: Path | None = None


@dataclass(frozen=True)
class LoadResult(Generic[T]):
    """What one provider returned, including per-provider diagnostics."""

    items: tuple[T, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class Provider(Generic[T]):
    """A source of items for one capability."""

    id: str
    display_name: str
    priority: int
    level: Level
    load: Callable[[LoadContext], LoadResult[T]]
    description: str = ""


class ItemStatus(str, Enum):
    """Why an item is, or is not, active."""

    ACTIVE = "active"
    SHADOWED = "shadowed"
    DISABLED = "disabled"
    SUPPRESSED = "suppressed"
    UNTRUSTED = "untrusted"
    INVALID = "invalid"


@dataclass(frozen=True)
class Classification:
    """A provider's item-level status before deduplication.

    ``claims_key`` decides precedence. A disabled project adapter claims its
    key, so it keeps a lower-priority adapter with the same name shadowed. An
    untrusted project file does not claim its key: it was never loaded, and a
    trusted user adapter with the same name should still run.
    """

    status: ItemStatus
    reason: str = ""
    claims_key: bool = True


@dataclass(frozen=True)
class Capability(Generic[T]):
    """A kind of thing that providers can supply.

    ``providers`` is live: ``register_provider`` appends to this list in
    priority order. Callers should treat it as read-only.
    """

    id: str
    display_name: str
    key: Callable[[T], str]
    validate: Callable[[T], str | None] | None = None
    classify: Callable[[T], Classification | None] | None = None
    to_extension_id: Callable[[T], str] | None = None
    description: str = ""
    providers: list[Provider[T]] = field(default_factory=list)


@dataclass(frozen=True)
class LoadOptions(Generic[T]):
    """Per-load switches.

    ``disabled`` holds extension ids such as ``adapter:sn22``. A disabled item
    keeps its dedupe key: a disabled project adapter does not silently expose a
    same-named user or builtin adapter.

    ``filter`` drops an item before it can claim anything. ``suppress`` hides an
    item but lets it claim its key.
    """

    disabled: frozenset[str] = frozenset()
    include_disabled_providers: bool = False
    providers: tuple[str, ...] | None = None
    filter: Callable[[T], bool] | None = None
    suppress: Callable[[T], bool] | None = None


@dataclass(frozen=True)
class EvaluatedItem(Generic[T]):
    """An item plus the registry's verdict on it."""

    item: T
    status: ItemStatus
    reason: str = ""

    @property
    def source(self) -> SourceMeta:
        return self.item._source


@dataclass(frozen=True)
class CapabilityResult(Generic[T]):
    """The active items and the full explanation of every candidate."""

    items: tuple[T, ...]
    entries: tuple[EvaluatedItem[T], ...]
    warnings: tuple[str, ...]
    providers: tuple[str, ...]
