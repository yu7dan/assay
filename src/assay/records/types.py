"""Typed records and views: the one envelope every action produces.

`payload` and `View` are unions of frozen dataclasses — never a bare dict — and
every status is a closed vocabulary. The envelope carries `schema_version` and a
content `digest`, so a share page can prove which contract and which bytes it
was rendered from.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, TypeAlias

SCHEMA_VERSION = "record/1"
VIEW_VERSION = "view/1"

Kind: TypeAlias = Literal["subnet", "rule", "run", "finding", "gate", "report"]
VerdictStatus: TypeAlias = Literal["HELD", "THROUGH", "NOT MODELLED", "SKIP"]
EngineStatus: TypeAlias = Literal["PASS", "FAIL", "INVALID", "SKIP"]
ProvenanceStatus: TypeAlias = Literal["ok", "renamed", "drifted", "unverified", "stale"]
SourceLevel: TypeAlias = Literal["builtin", "user", "project", "package"]
ProviderName: TypeAlias = Literal["builtin", "user", "project", "entry_points"]
SubnetStatus: TypeAlias = Literal["active", "former", "unknown"]
GateStatus: TypeAlias = Literal["HELD", "THROUGH", "NOT MODELLED", "SKIP", "NOT RUN"]
DiffChange: TypeAlias = Literal[
    "new_through", "fixed", "still_through", "lost_measurement", "unchanged"
]

VERDICT_STATUSES = ("HELD", "THROUGH", "NOT MODELLED", "SKIP")
ENGINE_STATUSES = ("PASS", "FAIL", "INVALID", "SKIP")
PROVENANCE_STATUSES = ("ok", "renamed", "drifted", "unverified", "stale")
SOURCE_LEVELS = ("builtin", "user", "project", "package")
PROVIDERS = ("builtin", "user", "project", "entry_points")
SUBNET_STATUSES = ("active", "former", "unknown")
GATE_STATUSES = ("HELD", "THROUGH", "NOT MODELLED", "SKIP", "NOT RUN")
DIFF_CHANGES = (
    "new_through",
    "fixed",
    "still_through",
    "lost_measurement",
    "unchanged",
)

STATUS_GLYPHS: dict[str, str] = {
    "HELD": "✓",
    "THROUGH": "✗",
    "NOT MODELLED": "?",
    "SKIP": "–",
    "NOT RUN": "·",
}

_ENGINE_TO_PRODUCT: dict[str, str] = {
    "PASS": "HELD",
    "FAIL": "THROUGH",
    "INVALID": "NOT MODELLED",
    "SKIP": "SKIP",
}

_HASH = re.compile(r"^[0-9a-f]{64}$")
_RFC3339 = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


def status_glyph(status: str) -> str:
    if status not in STATUS_GLYPHS:
        raise ValueError(f"unknown verdict status: {status!r}")
    return STATUS_GLYPHS[status]


def product_status(engine_status: str) -> VerdictStatus:
    """The engine keeps PASS/FAIL/INVALID; records speak HELD/THROUGH/NOT MODELLED."""
    mapped = _ENGINE_TO_PRODUCT.get(engine_status)
    if mapped is None:
        raise ValueError(f"unknown engine status: {engine_status!r}")
    return mapped  # type: ignore[return-value]


def _need(value: object, allowed: tuple[str, ...], field: str) -> None:
    if value not in allowed:
        raise ValueError(f"{field} must be one of {allowed}, got {value!r}")


def _need_time(value: str | None, field: str) -> None:
    if value is None:
        return
    if not isinstance(value, str) or not _RFC3339.match(value):
        raise ValueError(f"{field} must be RFC3339, got {value!r}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} is not a real date: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must carry a timezone: {value!r}")


def _need_hash(value: str | None, field: str) -> None:
    if value is not None and (not isinstance(value, str) or not _HASH.match(value)):
        raise ValueError(f"{field} must be a sha256 hex digest, got {value!r}")


@dataclass(frozen=True, slots=True)
class FileHash:
    path: str
    source: str
    chain: str
    match: bool

    def __post_init__(self) -> None:
        _need_hash(self.source, "files_sha256.source")
        _need_hash(self.chain, "files_sha256.chain")
        if self.match != (self.source == self.chain):
            raise ValueError("files_sha256.match must agree with the two hashes")


@dataclass(frozen=True, slots=True)
class Provenance:
    """Where a record came from, and whether that source is still the chain's."""

    repo: str | None = None
    commit: str | None = None
    adapter_sha256: str | None = None
    chain_repo: str | None = None
    chain_commit: str | None = None
    status: ProvenanceStatus = "unverified"
    checked_at: str | None = None
    detail: str = ""
    former_repo: str | None = None
    files_sha256: tuple[FileHash, ...] = ()

    def __post_init__(self) -> None:
        _need(self.status, PROVENANCE_STATUSES, "provenance.status")
        _need_time(self.checked_at, "provenance.checked_at")
        _need_hash(self.adapter_sha256, "provenance.adapter_sha256")


@dataclass(frozen=True, slots=True)
class SourceMeta:
    """Which provider loaded the thing, and at what level."""

    provider: ProviderName
    provider_name: str
    path: str | None = None
    level: SourceLevel = "builtin"
    plugin_name: str | None = None

    def __post_init__(self) -> None:
        _need(self.provider, PROVIDERS, "source.provider")
        _need(self.level, SOURCE_LEVELS, "source.level")


@dataclass(frozen=True, slots=True)
class SubnetPayload:
    netuid: int
    name: str
    chain_repo: str | None = None
    chain_commit: str | None = None
    status: SubnetStatus = "unknown"

    def __post_init__(self) -> None:
        _need(self.status, SUBNET_STATUSES, "subnet.status")


@dataclass(frozen=True, slots=True)
class RulePayload:
    rule_id: str
    netuid: int
    source_path: str
    source_commit: str | None
    adapter_sha256: str

    def __post_init__(self) -> None:
        _need_hash(self.adapter_sha256, "rule.adapter_sha256")


@dataclass(frozen=True, slots=True)
class RunVerdict:
    scenario: str
    status: VerdictStatus
    value: float
    #: the line this scenario's own criterion draws; rows do not share one.
    threshold: float
    detail: str = ""
    suggestion: str = ""

    def __post_init__(self) -> None:
        _need(self.status, VERDICT_STATUSES, "run.verdict.status")


@dataclass(frozen=True, slots=True)
class RunPayload:
    rule_id: str
    verdicts: tuple[RunVerdict, ...]
    seed: int
    sigma: float
    #: the line the user starts on; each row still carries its own threshold.
    default_line: float
    captured_at: str

    def __post_init__(self) -> None:
        _need_time(self.captured_at, "run.captured_at")


@dataclass(frozen=True, slots=True)
class FindingRow:
    label: str
    value: str
    status: VerdictStatus

    def __post_init__(self) -> None:
        _need(self.status, VERDICT_STATUSES, "finding.row.status")


@dataclass(frozen=True, slots=True)
class FindingPayload:
    rule_id: str
    headline: str
    rows: tuple[FindingRow, ...]


@dataclass(frozen=True, slots=True)
class GateRow:
    scenario: str
    base: GateStatus
    head: GateStatus
    new_through: bool
    fixed: bool
    still_through: bool
    lost_measurement: bool

    def __post_init__(self) -> None:
        _need(self.base, GATE_STATUSES, "gate.row.base")
        _need(self.head, GATE_STATUSES, "gate.row.head")
        expected = {
            "new_through": self.base not in ("THROUGH", "NOT RUN")
            and self.head == "THROUGH",
            "fixed": self.base == "THROUGH" and self.head == "HELD",
            "still_through": self.base == "THROUGH" and self.head == "THROUGH",
            "lost_measurement": self.base == "THROUGH"
            and self.head == "NOT MODELLED",
        }
        actual = {
            "new_through": self.new_through,
            "fixed": self.fixed,
            "still_through": self.still_through,
            "lost_measurement": self.lost_measurement,
        }
        if actual != expected:
            raise ValueError(f"gate row flags do not match base/head: {actual} != {expected}")


@dataclass(frozen=True, slots=True)
class LineThreshold:
    scenario: str
    threshold: float


@dataclass(frozen=True, slots=True)
class Fingerprint:
    assay_version: str
    seed: int
    sigma: float
    rule_commit: str | None
    base_ref: str | None
    head_ref: str | None
    base_adapter_sha256: str
    head_adapter_sha256: str
    base_commit: str | None
    head_commit: str | None
    scenarios: tuple[str, ...]
    lines: tuple[LineThreshold, ...]
    population: str
    command: str

    def __post_init__(self) -> None:
        _need_hash(self.base_adapter_sha256, "fingerprint.base_adapter_sha256")
        _need_hash(self.head_adapter_sha256, "fingerprint.head_adapter_sha256")
        if len(self.scenarios) != len(set(self.scenarios)):
            raise ValueError("fingerprint scenarios must not repeat")
        lines = [line.scenario for line in self.lines]
        if len(lines) != len(set(lines)) or set(lines) != set(self.scenarios):
            raise ValueError("fingerprint scenarios and lines must name the same set once")


@dataclass(frozen=True, slots=True)
class GatePayload:
    base_run: str
    head_run: str
    rows: tuple[GateRow, ...]
    failed: bool
    comparable: bool
    fingerprint: Fingerprint

    def __post_init__(self) -> None:
        comparable = all(
            row.base != "NOT RUN" and row.head != "NOT RUN" for row in self.rows
        )
        if self.comparable != comparable:
            raise ValueError("gate comparable must match whether every row ran")
        failed = comparable and any(
            row.new_through or row.lost_measurement for row in self.rows
        )
        if self.failed != failed:
            raise ValueError("gate failed must be new THROUGH or lost measurement")


@dataclass(frozen=True, slots=True)
class ReportPayload:
    records: tuple[str, ...]
    formats: tuple[str, ...]
    generated_at: str

    def __post_init__(self) -> None:
        _need_time(self.generated_at, "report.generated_at")


Payload: TypeAlias = (
    SubnetPayload
    | RulePayload
    | RunPayload
    | FindingPayload
    | GatePayload
    | ReportPayload
)

_PAYLOAD_BY_KIND: dict[str, type] = {
    "subnet": SubnetPayload,
    "rule": RulePayload,
    "run": RunPayload,
    "finding": FindingPayload,
    "gate": GatePayload,
    "report": ReportPayload,
}


def payload_type(kind: Kind) -> type:
    try:
        return _PAYLOAD_BY_KIND[kind]
    except KeyError as exc:
        raise ValueError(f"unknown record kind: {kind!r}") from exc


@dataclass(frozen=True, slots=True)
class Link:
    label: str
    href: str


@dataclass(frozen=True, slots=True)
class TableColumn:
    key: str
    label: str
    align: Literal["left", "right"] = "left"
    format: str = ""

    def __post_init__(self) -> None:
        if self.align not in ("left", "right"):
            raise ValueError(f"table column align must be left/right, got {self.align!r}")


@dataclass(frozen=True, slots=True)
class TableRow:
    cells: tuple[str, ...]
    status: VerdictStatus | None = None
    glyph: str = ""
    links: tuple[Link, ...] = ()

    def __post_init__(self) -> None:
        if self.status is None:
            if self.glyph:
                raise ValueError("a table row without a status cannot carry a glyph")
            return
        _need(self.status, VERDICT_STATUSES, "table.row.status")
        expected = status_glyph(self.status)
        if self.glyph and self.glyph != expected:
            raise ValueError(f"table row glyph must be {expected!r} for {self.status}")
        if not self.glyph:
            object.__setattr__(self, "glyph", expected)


@dataclass(frozen=True, slots=True)
class TableView:
    id: str
    title: str
    columns: tuple[TableColumn, ...]
    rows: tuple[TableRow, ...]
    empty: str = "No rows"

    def __post_init__(self) -> None:
        width = len(self.columns)
        if any(len(row.cells) != width for row in self.rows):
            raise ValueError("every table row must have one cell per column")


@dataclass(frozen=True, slots=True)
class SourceView:
    id: str
    title: str
    path: str
    language: str
    commit: str | None
    #: 1-based inclusive window; `lines` is the exact text, so an offline
    #: share page does not need the repository to show it.
    start: int
    end: int
    lines: tuple[str, ...]
    highlight: int | None = None
    sha256: str | None = None

    def __post_init__(self) -> None:
        if self.start < 1 or self.end < self.start:
            raise ValueError("source window must be 1-based and non-empty")
        if len(self.lines) != self.end - self.start + 1:
            raise ValueError("source lines must match the window")
        if self.highlight is not None and not self.start <= self.highlight <= self.end:
            raise ValueError("highlight must fall inside the window")
        _need_hash(self.sha256, "source.sha256")


@dataclass(frozen=True, slots=True)
class BarView:
    id: str
    title: str
    label: str
    value: float
    threshold: float
    domain: tuple[float, float] = (0.0, 1.0)
    status: VerdictStatus | None = None
    glyph: str = ""

    def __post_init__(self) -> None:
        low, high = self.domain
        if not low < high:
            raise ValueError("bar domain must be increasing")
        if not low <= self.value <= high:
            raise ValueError("bar value must fall inside its domain")
        if self.status is None:
            if self.glyph:
                raise ValueError("a bar without a status cannot carry a glyph")
            return
        _need(self.status, VERDICT_STATUSES, "bar.status")
        expected = status_glyph(self.status)
        if self.glyph and self.glyph != expected:
            raise ValueError(f"bar glyph must be {expected!r} for {self.status}")
        if not self.glyph:
            object.__setattr__(self, "glyph", expected)


@dataclass(frozen=True, slots=True)
class DiffRow:
    scenario: str
    base: GateStatus
    head: GateStatus
    change: DiffChange

    def __post_init__(self) -> None:
        _need(self.base, GATE_STATUSES, "diff.base")
        _need(self.head, GATE_STATUSES, "diff.head")
        _need(self.change, DIFF_CHANGES, "diff.change")


@dataclass(frozen=True, slots=True)
class DiffView:
    id: str
    title: str
    rows: tuple[DiffRow, ...]


@dataclass(frozen=True, slots=True)
class NoticeView:
    id: str
    title: str
    level: Literal["info", "warn", "error"]
    text: str
    actions: tuple[Link, ...] = ()

    def __post_init__(self) -> None:
        if self.level not in ("info", "warn", "error"):
            raise ValueError(f"notice level must be info/warn/error, got {self.level!r}")


View: TypeAlias = TableView | SourceView | BarView | DiffView | NoticeView


@dataclass(frozen=True, slots=True)
class ViewSet:
    """A page or pane usually needs several views at once."""

    views: tuple[View, ...]
    version: str = VIEW_VERSION

    def __post_init__(self) -> None:
        if self.version != VIEW_VERSION:
            raise ValueError(f"view version must be {VIEW_VERSION!r}")
        ids = [view.id for view in self.views]
        if len(ids) != len(set(ids)):
            raise ValueError("view ids must be unique")


@dataclass(frozen=True, slots=True)
class Record:
    kind: Kind
    id: str
    created_at: str
    payload: Payload
    provenance: Provenance
    source: SourceMeta | None = None
    schema_version: str = SCHEMA_VERSION
    digest: str = ""

    def __post_init__(self) -> None:
        expected = payload_type(self.kind)
        if not isinstance(self.payload, expected):
            raise ValueError(
                f"record kind {self.kind!r} needs {expected.__name__}, "
                f"got {type(self.payload).__name__}"
            )
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")
        _need_time(self.created_at, "created_at")
        digest = record_digest(self)
        if self.digest and self.digest != digest:
            raise ValueError("record digest does not match its contents")
        object.__setattr__(self, "digest", digest)


def _encode(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _encode(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, (tuple, list)):
        return [_encode(item) for item in value]
    return value


def record_body(record: Record) -> dict[str, Any]:
    """The envelope without `digest`; the digest is over exactly these bytes."""
    return {
        "schema_version": record.schema_version,
        "kind": record.kind,
        "id": record.id,
        "created_at": record.created_at,
        "payload": _encode(record.payload),
        "provenance": _encode(record.provenance),
        "source": _encode(record.source) if record.source is not None else None,
    }


def payload_digest(payload: Payload) -> str:
    text = json.dumps(_encode(payload), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_digest(record: Record) -> str:
    body = record_body(record)
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


__all__ = [
    "BarView",
    "DiffChange",
    "DiffRow",
    "DiffView",
    "ENGINE_STATUSES",
    "EngineStatus",
    "FileHash",
    "FindingPayload",
    "FindingRow",
    "Fingerprint",
    "GatePayload",
    "GateRow",
    "GateStatus",
    "GATE_STATUSES",
    "Kind",
    "LineThreshold",
    "Link",
    "NoticeView",
    "PROVENANCE_STATUSES",
    "Payload",
    "Provenance",
    "ProvenanceStatus",
    "Record",
    "ReportPayload",
    "RulePayload",
    "RunPayload",
    "RunVerdict",
    "SCHEMA_VERSION",
    "SOURCE_LEVELS",
    "STATUS_GLYPHS",
    "SourceLevel",
    "SourceMeta",
    "SourceView",
    "SubnetPayload",
    "SubnetStatus",
    "TableColumn",
    "TableRow",
    "TableView",
    "VERDICT_STATUSES",
    "VIEW_VERSION",
    "View",
    "ViewSet",
    "VerdictStatus",
    "payload_digest",
    "payload_type",
    "product_status",
    "record_body",
    "record_digest",
    "status_glyph",
]
