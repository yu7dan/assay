"""JSON encoding and the published JSON Schema for `Record`.

Serialization is explicit about the payload type: decoding a `run` envelope as a
`subnet` one fails instead of silently producing a record whose fields do not
match its kind.
"""

from __future__ import annotations

import dataclasses
import json
import types
from typing import Any, Union, get_args, get_origin, get_type_hints

from .types import (
    Kind,
    Payload,
    Provenance,
    Record,
    SourceMeta,
    _PAYLOAD_BY_KIND,
)

SCHEMA_VERSION = "record/1"

SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://assay.dev/schema/record/1.json",
    "title": "assay record",
    "type": "object",
    "required": ["kind", "id", "created_at", "payload", "provenance"],
    "additionalProperties": False,
    "properties": {
        "kind": {"enum": list(_PAYLOAD_BY_KIND)},
        "id": {"type": "string", "minLength": 1},
        "created_at": {"type": "string", "minLength": 1},
        "provenance": {"$ref": "#/$defs/provenance"},
        "source": {"anyOf": [{"$ref": "#/$defs/source"}, {"type": "null"}]},
        "payload": {
            "oneOf": [
                {"$ref": f"#/$defs/{kind}"} for kind in _PAYLOAD_BY_KIND
            ]
        },
    },
    "$defs": {
        "provenance": {
            "type": "object",
            "required": ["status"],
            "additionalProperties": False,
            "properties": {
                "repo": {"type": ["string", "null"]},
                "commit": {"type": ["string", "null"]},
                "adapter_sha256": {"type": ["string", "null"]},
                "chain_repo": {"type": ["string", "null"]},
                "chain_commit": {"type": ["string", "null"]},
                "status": {"enum": ["ok", "renamed", "drifted", "unverified", "stale"]},
                "checked_at": {"type": ["string", "null"]},
            },
        },
        "source": {
            "type": "object",
            "required": ["provider", "provider_name", "level"],
            "additionalProperties": False,
            "properties": {
                "provider": {"type": "string"},
                "provider_name": {"type": "string"},
                "path": {"type": ["string", "null"]},
                "level": {"enum": ["user", "project", "native"]},
                "plugin_name": {"type": ["string", "null"]},
            },
        },
        "subnet": {
            "type": "object",
            "required": ["netuid", "name", "status"],
            "additionalProperties": False,
            "properties": {
                "netuid": {"type": "integer"},
                "name": {"type": "string"},
                "chain_repo": {"type": ["string", "null"]},
                "chain_commit": {"type": ["string", "null"]},
                "status": {"type": "string"},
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
                "adapter_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
            },
        },
        "run": {
            "type": "object",
            "required": ["rule_id", "verdicts", "seed", "sigma", "line", "captured_at"],
            "additionalProperties": False,
            "properties": {
                "rule_id": {"type": "string"},
                "verdicts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["scenario", "status", "value", "threshold", "detail"],
                        "additionalProperties": False,
                        "properties": {
                            "scenario": {"type": "string"},
                            "status": {"enum": ["PASS", "FAIL", "INVALID", "SKIP"]},
                            "value": {"type": "number"},
                            "threshold": {"type": "number"},
                            "detail": {"type": "string"},
                        },
                    },
                },
                "seed": {"type": "integer"},
                "sigma": {"type": "number"},
                "line": {"type": "number"},
                "captured_at": {"type": "string"},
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
                            "status": {"enum": ["PASS", "FAIL", "INVALID", "SKIP"]},
                        },
                    },
                },
            },
        },
        "gate": {
            "type": "object",
            "required": ["base_run", "head_run", "rows", "failed", "fingerprint"],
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
                            "base": {"type": "string"},
                            "head": {"type": "string"},
                            "new_through": {"type": "boolean"},
                            "fixed": {"type": "boolean"},
                            "still_through": {"type": "boolean"},
                            "lost_measurement": {"type": "boolean"},
                        },
                    },
                },
                "failed": {"type": "boolean"},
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
                        "scenarios",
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
                        "base_adapter_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "head_adapter_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "scenarios": {"type": "array", "items": {"type": "string"}},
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
                "generated_at": {"type": "string"},
            },
        },
    },
}


def _encode(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _encode(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, (tuple, list)):
        return [_encode(item) for item in value]
    return value


def _decode(value: Any, hint: Any) -> Any:
    if hint is None or hint is Any:
        return value
    origin = get_origin(hint)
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
        keywords: dict[str, Any] = {}
        hints = get_type_hints(hint)
        for field in dataclasses.fields(hint):
            if field.name in value:
                keywords[field.name] = _decode(value[field.name], hints[field.name])
            elif field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING:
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
    return {
        "kind": record.kind,
        "id": record.id,
        "created_at": record.created_at,
        "payload": _encode(record.payload),
        "provenance": _encode(record.provenance),
        "source": _encode(record.source) if record.source is not None else None,
    }


def from_dict(data: dict[str, Any]) -> Record:
    kind = data.get("kind")
    if kind not in _PAYLOAD_BY_KIND:
        raise ValueError(f"unknown record kind: {kind!r}")
    payload_type = _PAYLOAD_BY_KIND[kind]
    return Record(
        kind=kind,
        id=str(data["id"]),
        created_at=str(data["created_at"]),
        payload=_decode(data["payload"], payload_type),
        provenance=_decode(data["provenance"], Provenance),
        source=_decode(data["source"], SourceMeta | None) if data.get("source") else None,
    )


def dumps(record: Record) -> str:
    return json.dumps(to_dict(record), sort_keys=True, separators=(",", ":"))


def loads(text: str) -> Record:
    return from_dict(json.loads(text))


__all__ = ["SCHEMA", "SCHEMA_VERSION", "dumps", "from_dict", "loads", "to_dict"]
