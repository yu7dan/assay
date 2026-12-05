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

from ..capability.types import ExtensionKind, SourceMeta
from .api import AssayAPI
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


def load_plugin(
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
