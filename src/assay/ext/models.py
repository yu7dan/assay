"""The item type shared by adapter and scenario capabilities."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from ..capability.types import ExtensionKind, SourceMeta

ExtensionState = Literal["candidate", "ok", "untrusted", "disabled", "invalid"]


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
    sha256: str | None = None
    _data: bytes | None = field(default=None, repr=False, compare=False)
    entrypoint: Callable[..., object] | None = field(
        default=None, repr=False, compare=False
    )


def validate_extension(item: Extension) -> str | None:
    if item.state == "candidate":
        return None
    if not item.name:
        return "missing name"
    if not item.description:
        return "missing description"
    if not item.entry:
        return "missing entry"
    if not item.path:
        return "missing path"
    return None
