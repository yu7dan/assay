"""The item type shared by adapter and scenario capabilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..capability.types import ExtensionKind, SourceMeta

ExtensionState = Literal["ok", "untrusted", "disabled", "invalid"]


@dataclass(frozen=True)
class Extension:
    """One adapter or scenario declaration."""

    name: str
    description: str
    kind: ExtensionKind
    entry: str
    path: str
    _source: SourceMeta
    state: ExtensionState = "ok"
    reason: str = ""
    version: str | None = None


def validate_extension(item: Extension) -> str | None:
    if not item.name:
        return "missing name"
    if not item.description:
        return "missing description"
    if not item.entry:
        return "missing entry"
    if not item.path:
        return "missing path"
    return None
