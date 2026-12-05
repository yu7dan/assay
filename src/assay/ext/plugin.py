"""Load and validate one plugin file.

The loader is intentionally strict at the boundary: a plugin that cannot be
parsed, imports ``assay.core``, or returns an incomplete declaration becomes an
``invalid`` row with the file's path and a reason. Other files keep loading.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType

from ..capability.types import ExtensionKind, SourceMeta
from .api import AssayAPI
from .models import Extension

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_REQUIRED = ("name", "description", "entry")


class PluginLoadError(RuntimeError):
    """A plugin file could not produce a valid extension declaration."""


def _forbidden_import(node: ast.AST) -> str | None:
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name == "assay.core" or alias.name.startswith("assay.core."):
                return f"plugin must not import {alias.name} (line {node.lineno})"
    elif isinstance(node, ast.ImportFrom):
        module = node.module or ""
        if module == "assay.core" or module.startswith("assay.core."):
            return f"plugin must not import {module} (line {node.lineno})"
        if module == "assay" and any(alias.name == "core" for alias in node.names):
            return f"plugin must not import assay.core (line {node.lineno})"
    return None


def _check_source(path: Path, source: str) -> None:
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        raise PluginLoadError(f"syntax error: {exc.msg} (line {exc.lineno})") from exc
    for node in ast.walk(tree):
        violation = _forbidden_import(node)
        if violation:
            raise PluginLoadError(violation)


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


def _resolve_entry(module: ModuleType, entry: str) -> None:
    target: object = module
    for part in entry.split("."):
        if not hasattr(target, part):
            raise PluginLoadError(f"entry {entry!r} is not defined by the plugin")
        target = getattr(target, part)
    if not callable(target):
        raise PluginLoadError(f"entry {entry!r} is not callable")


def load_plugin(
    path: Path, kind: ExtensionKind, source: SourceMeta, api: AssayAPI
) -> Extension:
    """Import one trusted plugin and turn ``create(api)`` into an Extension."""

    resolved = path.expanduser().resolve()
    text = resolved.read_text(encoding="utf-8")
    _check_source(resolved, text)

    module_name = (
        f"assay_ext_{kind}_{hashlib.sha256(str(resolved).encode()).hexdigest()[:16]}"
    )
    spec = importlib.util.spec_from_file_location(module_name, resolved)
    if spec is None or spec.loader is None:
        raise PluginLoadError("could not create an import spec")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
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
    _resolve_entry(module, entry)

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
    )
