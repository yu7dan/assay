"""Strict `record/1` encoding and its published JSON Schema.

Strict means three things, and each has a test:
- `kind` is bound to the payload shape, in Python and in the JSON Schema;
- unknown fields are refused, not dropped;
- a decoded record must reproduce its `digest`, and `dumps` validates before it
  writes.
"""

from __future__ import annotations

import dataclasses
import json
import re
import types
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints

from .types import (
    SCHEMA_VERSION,
    Provenance,
    Record,
    SourceMeta,
    _PAYLOAD_BY_KIND,
    payload_type,
    record_body,
)

_TOP_KEYS = {
    "schema_version",
    "kind",
    "id",
    "created_at",
    "payload",
    "provenance",
    "source",
    "digest",
}
_REQUIRED = {"schema_version", "kind", "id", "created_at", "payload", "provenance", "digest"}

_RFC3339 = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
_HASH = r"^[0-9a-f]{64}$"


def _provenance_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "required": ["status"],
        "additionalProperties": False,
        "properties": {
            "repo": {"type": ["string", "null"]},
            "commit": {"type": ["string", "null"]},
            "adapter_sha256": {"type": ["string", "null"], "pattern": _HASH},
            "chain_repo": {"type": ["string", "null"]},
            "chain_commit": {"type": ["string", "null"]},
            "status": {
                "enum": ["ok", "renamed", "drifted", "unverified", "stale"]
            },
            "checked_at": {"type": ["string", "null"], "format": "date-time", "pattern": _RFC3339},
            "detail": {"type": "string"},
            "former_repo": {"type": ["string", "null"]},
            "files_sha256": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["path", "source", "chain", "match"],
                    "additionalProperties": False,
                    "properties": {
                        "path": {"type": "string"},
                        "source": {"type": "string", "pattern": _HASH},
                        "chain": {"type": "string", "pattern": _HASH},
                        "match": {"type": "boolean"},
                    },
                },
            },
        },
    }


def _source_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "required": ["provider", "provider_name", "level"],
        "additionalProperties": False,
        "properties": {
            "provider": {"enum": ["builtin", "user", "project", "entry_points"]},
            "provider_name": {"type": "string"},
            "path": {"type": ["string", "null"]},
            "level": {"enum": ["builtin", "user", "project", "package"]},
            "plugin_name": {"type": ["string", "null"]},
        },
    }


def _payload_schemas() -> dict[str, Any]:
    verdict = {"enum": ["HELD", "THROUGH", "NOT MODELLED", "SKIP"]}
    return {
        "subnet": {
            "type": "object",
            "required": ["netuid", "name", "status"],
            "additionalProperties": False,
            "properties": {
                "netuid": {"type": "integer"},
                "name": {"type": "string"},
                "chain_repo": {"type": ["string", "null"]},
                "chain_commit": {"type": ["string", "null"]},
                "status": {"enum": ["active", "former", "unknown"]},
            },
        },
        "rule": {
            "type": "object",
            "required": ["rule_id", "netuid", "source_path", "source_commit", "adapter_sha256"],
            "additionalProperties": False,
            "properties": {
                "rule_id": {"type": "string"},
                "netuid": {"type": "integer"},
                "source_path": {"type": "string"},
                "source_commit": {"type": ["string", "null"]},
                "adapter_sha256": {"type": "string", "pattern": _HASH},
            },
        },
        "run": {
            "type": "object",
            "required": ["rule_id", "verdicts", "seed", "sigma", "default_line", "captured_at"],
            "additionalProperties": False,
            "properties": {
                "rule_id": {"type": "string"},
                "verdicts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["scenario", "status", "value", "threshold", "detail", "suggestion"],
                        "additionalProperties": False,
                        "properties": {
                            "scenario": {"type": "string"},
                            "status": verdict,
                            "value": {"type": "number"},
                            "threshold": {"type": "number"},
                            "detail": {"type": "string"},
                            "suggestion": {"type": "string"},
                        },
                    },
                },
                "seed": {"type": "integer"},
                "sigma": {"type": "number"},
                "default_line": {"type": "number"},
                "captured_at": {"type": "string", "format": "date-time", "pattern": _RFC3339},
            },
        },
        "finding": {
            "type": "object",
            "required": ["rule_id", "headline", "rows"],
            "additionalProperties": False,
            "properties": {
                "rule_id": {"type": "string"},
                "headline": {"type": "string"},
                "rows": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["label", "value", "status"],
                        "additionalProperties": False,
                        "properties": {
                            "label": {"type": "string"},
                            "value": {"type": "string"},
                            "status": verdict,
                        },
                    },
                },
            },
        },
        "gate": {
            "type": "object",
            "required": ["base_run", "head_run", "rows", "failed", "comparable", "fingerprint"],
            "additionalProperties": False,
            "properties": {
                "base_run": {"type": "string"},
                "head_run": {"type": "string"},
                "rows": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": [
                            "scenario",
                            "base",
                            "head",
                            "new_through",
                            "fixed",
                            "still_through",
                            "lost_measurement",
                        ],
                        "additionalProperties": False,
                        "properties": {
                            "scenario": {"type": "string"},
                            "base": {"enum": ["HELD", "THROUGH", "NOT MODELLED", "SKIP", "NOT RUN"]},
                            "head": {"enum": ["HELD", "THROUGH", "NOT MODELLED", "SKIP", "NOT RUN"]},
                            "new_through": {"type": "boolean"},
                            "fixed": {"type": "boolean"},
                            "still_through": {"type": "boolean"},
                            "lost_measurement": {"type": "boolean"},
                        },
                    },
                },
                "failed": {"type": "boolean"},
                "comparable": {"type": "boolean"},
                "fingerprint": {
                    "type": "object",
                    "required": [
                        "assay_version",
                        "seed",
                        "sigma",
                        "rule_commit",
                        "base_ref",
                        "head_ref",
                        "base_adapter_sha256",
                        "head_adapter_sha256",
                        "base_commit",
                        "head_commit",
                        "scenarios",
                        "lines",
                        "population",
                        "command",
                    ],
                    "additionalProperties": False,
                    "properties": {
                        "assay_version": {"type": "string"},
                        "seed": {"type": "integer"},
                        "sigma": {"type": "number"},
                        "rule_commit": {"type": ["string", "null"]},
                        "base_ref": {"type": ["string", "null"]},
                        "head_ref": {"type": ["string", "null"]},
                        "base_adapter_sha256": {"type": "string", "pattern": _HASH},
                        "head_adapter_sha256": {"type": "string", "pattern": _HASH},
                        "base_commit": {"type": ["string", "null"]},
                        "head_commit": {"type": ["string", "null"]},
                        "scenarios": {"type": "array", "items": {"type": "string"}},
                        "lines": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["scenario", "threshold"],
                                "additionalProperties": False,
                                "properties": {
                                    "scenario": {"type": "string"},
                                    "threshold": {"type": "number"},
                                },
                            },
                        },
                        "population": {"type": "string"},
                        "command": {"type": "string"},
                    },
                },
            },
        },
        "report": {
            "type": "object",
            "required": ["records", "formats", "generated_at"],
            "additionalProperties": False,
            "properties": {
                "records": {"type": "array", "items": {"type": "string"}},
                "formats": {"type": "array", "items": {"type": "string"}},
                "generated_at": {"type": "string", "format": "date-time", "pattern": _RFC3339},
            },
        },
    }


SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://assay.dev/schema/record/1.json",
    "title": "assay record",
    "type": "object",
    "required": sorted(_REQUIRED),
    "additionalProperties": False,
    "properties": {
        "schema_version": {"const": SCHEMA_VERSION},
        "kind": {"enum": list(_PAYLOAD_BY_KIND)},
        "id": {"type": "string", "minLength": 1},
        "created_at": {"type": "string", "format": "date-time", "pattern": _RFC3339},
        "provenance": {"$ref": "#/$defs/provenance"},
        "source": {"anyOf": [{"$ref": "#/$defs/source"}, {"type": "null"}]},
        "digest": {"type": "string", "pattern": _HASH},
        "payload": {"oneOf": [{"$ref": f"#/$defs/{kind}"} for kind in _PAYLOAD_BY_KIND]},
    },
    "allOf": [
        {
            "if": {"properties": {"kind": {"const": kind}}, "required": ["kind"]},
            "then": {"properties": {"payload": {"$ref": f"#/$defs/{kind}"}}},
        }
        for kind in _PAYLOAD_BY_KIND
    ],
    "$defs": {"provenance": _provenance_schema(), "source": _source_schema(), **_payload_schemas()},
}


def _decode(value: Any, hint: Any) -> Any:
    if hint is None or hint is Any:
        return value
    origin = get_origin(hint)
    if origin is Literal:
        allowed = get_args(hint)
        if value not in allowed:
            raise ValueError(f"expected one of {allowed}, got {value!r}")
        return value
    if origin is Union or origin is types.UnionType:
        options = [arg for arg in get_args(hint) if arg is not type(None)]
        if value is None and type(None) in get_args(hint):
            return None
        for option in options:
            try:
                return _decode(value, option)
            except (TypeError, ValueError):
                continue
        raise ValueError(f"cannot decode {value!r} as {hint}")
    if origin is tuple:
        args = get_args(hint)
        if not isinstance(value, (list, tuple)):
            raise ValueError(f"expected an array, got {type(value).__name__}")
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_decode(item, args[0]) for item in value)
        if len(value) != len(args):
            raise ValueError(f"expected {len(args)} items, got {len(value)}")
        return tuple(_decode(item, arg) for item, arg in zip(value, args))
    if dataclasses.is_dataclass(hint):
        if not isinstance(value, dict):
            raise ValueError(f"expected an object for {hint.__name__}")
        fields = dataclasses.fields(hint)
        names = {field.name for field in fields}
        unknown = set(value) - names
        if unknown:
            raise ValueError(f"unknown fields for {hint.__name__}: {sorted(unknown)}")
        hints = get_type_hints(hint)
        keywords: dict[str, Any] = {}
        for field in fields:
            if field.name in value:
                keywords[field.name] = _decode(value[field.name], hints[field.name])
            elif (
                field.default is dataclasses.MISSING
                and field.default_factory is dataclasses.MISSING
            ):
                raise ValueError(f"missing field {field.name!r} for {hint.__name__}")
        return hint(**keywords)
    if hint is bool:
        if not isinstance(value, bool):
            raise ValueError("expected a boolean")
        return value
    if hint is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("expected an integer")
        return value
    if hint is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("expected a number")
        return float(value)
    if hint is str:
        if not isinstance(value, str):
            raise ValueError("expected a string")
        return value
    return value


def to_dict(record: Record) -> dict[str, Any]:
    return {**record_body(record), "digest": record.digest}


def from_dict(data: dict[str, Any]) -> Record:
    if not isinstance(data, dict):
        raise ValueError("record must be an object")
    unknown = set(data) - _TOP_KEYS
    if unknown:
        raise ValueError(f"unknown record fields: {sorted(unknown)}")
    missing = _REQUIRED - set(data)
    if missing:
        raise ValueError(f"missing record fields: {sorted(missing)}")
    for key in ("schema_version", "kind", "id", "created_at", "digest"):
        if not isinstance(data[key], str):
            raise ValueError(f"{key} must be a string, got {type(data[key]).__name__}")
    if not re.fullmatch(_HASH, data["digest"]):
        raise ValueError("digest must be a sha256 hex digest")
    if data["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")
    if not data["id"]:
        raise ValueError("record id must not be empty")
    kind = data["kind"]
    if kind not in _PAYLOAD_BY_KIND:
        raise ValueError(f"unknown record kind: {kind!r}")
    return Record(
        kind=kind,
        id=data["id"],
        created_at=data["created_at"],
        payload=_decode(data["payload"], payload_type(kind)),
        provenance=_decode(data["provenance"], Provenance),
        source=_decode(data["source"], SourceMeta | None)
        if data.get("source") is not None
        else None,
        schema_version=data["schema_version"],
        digest=data["digest"],
    )


def dumps(record: Record) -> str:
    # Validate by decoding our own output; enum, unknown-field and digest checks
    # all run before a single byte is written.
    from_dict(to_dict(record))
    return json.dumps(to_dict(record), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def loads(text: str) -> Record:
    return from_dict(json.loads(text))


__all__ = ["SCHEMA", "SCHEMA_VERSION", "dumps", "from_dict", "loads", "to_dict"]
