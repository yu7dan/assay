"""Providers that discover plugins in the builtin, user, and project layers."""

from __future__ import annotations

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
from .api import build_api
from .models import Extension, ExtensionState
from .plugin import PluginLoadError, load_plugin

_PRIORITY: dict[Level, int] = {
    "builtin": 100,
    "user": 200,
    "project": 300,
    "package": 50,
}


def _source(provider: str, provider_name: str, level: Level, path: Path) -> SourceMeta:
    return SourceMeta(
        provider=provider,
        provider_name=provider_name,
        path=str(path),
        level=level,
    )


def _placeholder(
    candidate: Candidate, source: SourceMeta, state: ExtensionState, reason: str
) -> Extension:
    return Extension(
        name=candidate.path.stem,
        description="",
        kind=candidate.kind,
        entry="",
        path=str(candidate.path),
        _source=source,
        state=state,
        reason=reason,
    )


def _load_candidate(
    candidate: Candidate, provider: str, provider_name: str, ctx: LoadContext
) -> tuple[Extension, str | None]:
    source = _source(provider, provider_name, candidate.level, candidate.path)
    if candidate.level == "project" and not ctx.trusted:
        return (
            _placeholder(
                candidate,
                source,
                "untrusted",
                "project is not trusted; run `assay ext list --trust-project`",
            ),
            None,
        )
    if candidate.level != "builtin" and not ctx.extensions_enabled:
        return (
            _placeholder(
                candidate,
                source,
                "disabled",
                "--no-extensions: only builtins are loaded",
            ),
            None,
        )
    try:
        extension = load_plugin(
            candidate.path, candidate.kind, source, build_api(ctx.cwd, _version())
        )
    except PluginLoadError as exc:
        return (
            _placeholder(candidate, source, "invalid", str(exc)),
            f"[{candidate.path}] {exc}",
        )
    except (OSError, UnicodeError) as exc:
        return (
            _placeholder(candidate, source, "invalid", f"unreadable plugin: {exc}"),
            f"[{candidate.path}] unreadable plugin: {exc}",
        )
    return extension, None


def _version() -> str:
    from .. import __version__

    return __version__


def _load_layer(
    level: Level, kind: ExtensionKind, ctx: LoadContext
) -> LoadResult[Extension]:
    provider = f"{level}-{kind}"
    provider_name = f"{level.title()} {kind}s"
    candidates = [
        candidate
        for candidate in discover_candidates(
            kind, ctx.cwd, ctx.home, ctx.config_dir, ctx.builtin_dir
        )
        if candidate.level == level
    ]
    items: list[Extension] = []
    warnings: list[str] = []
    for candidate in candidates:
        extension, warning = _load_candidate(candidate, provider, provider_name, ctx)
        items.append(extension)
        if warning:
            warnings.append(warning)
    return LoadResult(tuple(items), tuple(warnings))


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
        description=f"Load {kind}s from the {level} layer",
    )
