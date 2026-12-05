"""Load and validate one plugin file from an already-read byte snapshot.

The loader compiles the bytes it was given. It never re-opens the path, so a
file swapped between the trust check and the import cannot change what runs.
"""

from __future__ import annotations

import hashlib
import re
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from types import ModuleType
from typing import cast

from .. import __version__
from ..capability.types import ExtensionKind, SourceMeta
from .api import AssayAPI, build_api
from .models import Extension

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_REQUIRED = ("name", "description", "entry")


class PluginLoadError(RuntimeError):
    """A plugin file could not produce a valid extension declaration."""


def _mapping(result: object) -> Mapping[str, object]:
    if isinstance(result, Mapping):
        return result
    values: dict[str, object] = {}
    for key in _REQUIRED:
        if not hasattr(result, key):
            raise PluginLoadError(
                f"create(api) returned {type(result).__name__}, which has no {key!r}"
            )
        values[key] = getattr(result, key)
    if hasattr(result, "version"):
        values["version"] = object.__getattribute__(result, "version")
    return values


def _required_text(values: Mapping[str, object], key: str) -> str:
    raw = values.get(key)
    if not isinstance(raw, str) or not raw.strip():
        raise PluginLoadError(f"create(api) must return a non-empty {key!r} string")
    return raw.strip()


def _resolve_entry(module: ModuleType, entry: str) -> Callable[..., object]:
    target: object = module
    for part in entry.split("."):
        if not hasattr(target, part):
            raise PluginLoadError(f"entry {entry!r} is not defined by the plugin")
        target = getattr(target, part)
    if not callable(target):
        raise PluginLoadError(f"entry {entry!r} is not callable")
    return cast("Callable[..., object]", target)


def _infer_kind(path: Path) -> ExtensionKind:
    if path.parent.name == "adapters":
        return "adapter"
    if path.parent.name == "scenarios":
        return "scenario"
    raise PluginLoadError(
        "cannot infer extension kind; pass kind='adapter' or kind='scenario'"
    )


def _infer_source(path: Path, kind: ExtensionKind) -> SourceMeta:
    if ".assay" in path.parts:
        return SourceMeta(
            provider="project",
            provider_name=f"Project {kind}s",
            path=str(path),
            level="project",
        )
    if ".config" in path.parts:
        return SourceMeta(
            provider="user",
            provider_name=f"User {kind}s",
            path=str(path),
            level="user",
        )
    return SourceMeta(
        provider="builtin",
        provider_name=f"Builtin {kind}s",
        path=str(path),
        level="builtin",
    )


def _load_plugin_data(
    path: Path,
    kind: ExtensionKind,
    source: SourceMeta,
    api: AssayAPI,
    data: bytes,
    expected_name: str | None = None,
) -> Extension:
    """Compile and run one trusted plugin snapshot."""

    resolved = path.expanduser().resolve()
    try:
        code = compile(data, str(resolved), "exec")
    except SyntaxError as exc:
        raise PluginLoadError(f"syntax error: {exc.msg} (line {exc.lineno})") from exc

    digest = hashlib.sha256(data).hexdigest()
    module_name = f"assay_ext_{kind}_{digest[:16]}"
    module = ModuleType(module_name)
    module.__file__ = str(resolved)
    module.__package__ = ""
    sys.modules[module_name] = module
    try:
        exec(code, module.__dict__)
    except Exception as exc:
        sys.modules.pop(module_name, None)
        raise PluginLoadError(f"failed to import: {exc}") from exc

    factory = getattr(module, "create", None)
    if not callable(factory):
        raise PluginLoadError("plugin must define create(api)")
    try:
        result = factory(api)
    except Exception as exc:
        raise PluginLoadError(f"create(api) failed: {exc}") from exc

    values = _mapping(result)
    name = _required_text(values, "name")
    description = _required_text(values, "description")
    entry = _required_text(values, "entry")
    if not _NAME.fullmatch(name):
        raise PluginLoadError(f"invalid name {name!r}; use letters, digits, '_' or '-'")
    if expected_name is not None and name != expected_name:
        raise PluginLoadError(
            f"declared name {name!r} must match file stem {expected_name!r}"
        )
    entrypoint = _resolve_entry(module, entry)

    raw_version = values.get("version")
    version = raw_version if isinstance(raw_version, str) and raw_version else None
    return Extension(
        name=name,
        description=description,
        kind=kind,
        entry=entry,
        path=str(resolved),
        _source=source,
        version=version,
        sha256=digest,
        entrypoint=entrypoint,
    )


def load_plugin(
    path: Path,
    *,
    cwd: Path | str | None = None,
    kind: ExtensionKind | None = None,
    source: SourceMeta | None = None,
    expected_name: str | None = None,
) -> Extension:
    """Load one trusted plugin using only public inputs.

    The caller is responsible for the trust decision. ``cwd`` is the workspace
    the injected API reads from; ``kind`` and ``source`` are inferred from the
    path when omitted.
    """

    resolved = path.expanduser().resolve()
    resolved_kind = _infer_kind(resolved) if kind is None else kind
    source_meta = _infer_source(resolved, resolved_kind) if source is None else source
    try:
        data = resolved.read_bytes()
    except OSError as exc:
        raise PluginLoadError(f"unreadable plugin: {exc}") from exc
    workspace = Path.cwd() if cwd is None else Path(cwd).expanduser().resolve()
    return _load_plugin_data(
        resolved,
        resolved_kind,
        source_meta,
        build_api(workspace, __version__),
        data,
        resolved.stem if expected_name is None else expected_name,
    )
