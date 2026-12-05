"""Discovery providers for the builtin, user, and project layers.

Providers only enumerate and classify. They never import extension code: a
disabled, shadowed, or untrusted file must not run, and the import happens
after the capability evaluator has picked the winning candidate.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ..capability.types import (
    ExtensionKind,
    Level,
    LoadContext,
    LoadResult,
    Provider,
    SourceMeta,
)
from ..discovery.layers import Candidate, discover_candidates
from ..discovery.trust import ProjectEntry
from .models import Extension, ExtensionState

_PRIORITY: dict[Level, int] = {
    "builtin": 100,
    "user": 200,
    "project": 300,
    "package": 50,
}
_LEVEL_ORDER: dict[Level, int] = {
    "project": 0,
    "user": 1,
    "builtin": 2,
    "package": 3,
}


def _source(provider: str, provider_name: str, level: Level, path: Path) -> SourceMeta:
    return SourceMeta(
        provider=provider,
        provider_name=provider_name,
        path=str(path),
        level=level,
    )


def _candidate_item(
    candidate: Candidate,
    source: SourceMeta,
    ctx: LoadContext,
    project: Mapping[str, ProjectEntry],
) -> Extension:
    project_entry = project.get(str(candidate.path))
    if candidate.level != "builtin" and not ctx.extensions_enabled:
        state: ExtensionState = "disabled"
        reason = "--no-extensions: only builtins are loaded"
    elif candidate.level == "project":
        if project_entry is not None and project_entry.outside_root:
            state = "untrusted"
            reason = "project symlink resolves outside the workspace; not loaded"
        elif project_entry is not None and project_entry.sha256 is None:
            state = "untrusted"
            reason = "project file was unreadable; not loaded"
        elif not ctx.trusted:
            state = "untrusted"
            reason = "project is not trusted; run `assay ext list --trust-project`"
        else:
            state = "candidate"
            reason = ""
    else:
        state = "candidate"
        reason = ""
    return Extension(
        name=candidate.path.stem,
        description="",
        kind=candidate.kind,
        entry="",
        path=str(candidate.path),
        _source=source,
        state=state,
        reason=reason,
        sha256=None if project_entry is None else project_entry.sha256,
        _data=None if project_entry is None else project_entry._data,
    )


def candidate_items(
    kind: ExtensionKind,
    ctx: LoadContext,
    project: Mapping[str, ProjectEntry] | None = None,
) -> tuple[Extension, ...]:
    """Enumerate every candidate without importing any of them."""

    project_entries = {} if project is None else project
    items: list[Extension] = []
    candidates = sorted(
        discover_candidates(kind, ctx.cwd, ctx.home, ctx.config_dir, ctx.builtin_dir),
        key=lambda candidate: (_LEVEL_ORDER[candidate.level], str(candidate.path)),
    )
    for candidate in candidates:
        provider = f"{candidate.level}-{kind}"
        provider_name = f"{candidate.level.title()} {kind}s"
        items.append(
            _candidate_item(
                candidate,
                _source(provider, provider_name, candidate.level, candidate.path),
                ctx,
                project_entries,
            )
        )
    return tuple(items)


def _load_layer(
    level: Level, kind: ExtensionKind, ctx: LoadContext
) -> LoadResult[Extension]:
    items = [item for item in candidate_items(kind, ctx) if item._source.level == level]
    return LoadResult(tuple(items))


def provider_for(level: Level, kind: ExtensionKind) -> Provider[Extension]:
    """Build the provider for one layer and one extension kind."""

    def load(ctx: LoadContext) -> LoadResult[Extension]:
        return _load_layer(level, kind, ctx)

    return Provider(
        id=f"{level}-{kind}",
        display_name=f"{level.title()} {kind}s",
        priority=_PRIORITY[level],
        level=level,
        load=load,
        description=f"Discover {kind}s from the {level} layer",
    )
