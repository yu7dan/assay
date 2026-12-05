"""Typed records: the one envelope every action produces.

A `Record` is data, not a rendering. `payload` is a typed union keyed by
`kind` — never a bare dict — so a new consumer cannot invent fields the
producer did not publish.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeAlias

Kind: TypeAlias = Literal["subnet", "rule", "run", "finding", "gate", "report"]


@dataclass(frozen=True, slots=True)
class Provenance:
    """Where a record came from, and whether that source is still the chain's."""

    repo: str | None = None
    commit: str | None = None
    adapter_sha256: str | None = None
    chain_repo: str | None = None
    chain_commit: str | None = None
    #: ok | renamed | drifted | unverified | stale
    status: str = "unverified"
    checked_at: str | None = None


@dataclass(frozen=True, slots=True)
class SourceMeta:
    """Which provider loaded the thing, and at what level."""

    provider: str
    provider_name: str
    path: str | None = None
    #: user | project | native
    level: str = "native"
    plugin_name: str | None = None


@dataclass(frozen=True, slots=True)
class SubnetPayload:
    netuid: int
    name: str
    chain_repo: str | None = None
    chain_commit: str | None = None
    status: str = "unknown"


@dataclass(frozen=True, slots=True)
class RulePayload:
    rule_id: str
    netuid: int
    source_path: str
    source_commit: str | None
    adapter_sha256: str


@dataclass(frozen=True, slots=True)
class RunVerdict:
    scenario: str
    status: str
    value: float
    threshold: float
    detail: str = ""


@dataclass(frozen=True, slots=True)
class RunPayload:
    rule_id: str
    verdicts: tuple[RunVerdict, ...]
    seed: int
    sigma: float
    line: float
    captured_at: str


@dataclass(frozen=True, slots=True)
class FindingRow:
    label: str
    value: str
    status: str


@dataclass(frozen=True, slots=True)
class FindingPayload:
    rule_id: str
    headline: str
    rows: tuple[FindingRow, ...]


@dataclass(frozen=True, slots=True)
class GateRow:
    scenario: str
    base: str
    head: str
    new_through: bool
    fixed: bool
    still_through: bool
    lost_measurement: bool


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
    scenarios: tuple[str, ...]
    population: str
    command: str


@dataclass(frozen=True, slots=True)
class GatePayload:
    base_run: str
    head_run: str
    rows: tuple[GateRow, ...]
    failed: bool
    fingerprint: Fingerprint


@dataclass(frozen=True, slots=True)
class ReportPayload:
    records: tuple[str, ...]
    formats: tuple[str, ...]
    generated_at: str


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


@dataclass(frozen=True, slots=True)
class Record:
    kind: Kind
    id: str
    created_at: str
    payload: Payload
    provenance: Provenance
    source: SourceMeta | None = None

    def __post_init__(self) -> None:
        expected = _PAYLOAD_BY_KIND.get(self.kind)
        if expected is None:
            raise ValueError(f"unknown record kind: {self.kind!r}")
        if not isinstance(self.payload, expected):
            raise ValueError(
                f"record kind {self.kind!r} needs {expected.__name__}, "
                f"got {type(self.payload).__name__}"
            )


@dataclass(frozen=True, slots=True)
class TableColumn:
    key: str
    label: str
    align: Literal["left", "right"] = "left"


@dataclass(frozen=True, slots=True)
class TableView:
    columns: tuple[TableColumn, ...]
    rows: tuple[tuple[str, ...], ...]
    caption: str = ""


@dataclass(frozen=True, slots=True)
class SourceView:
    path: str
    start: int
    end: int
    highlight: int | None = None


@dataclass(frozen=True, slots=True)
class BarView:
    label: str
    value: float
    threshold: float
    status: str


@dataclass(frozen=True, slots=True)
class DiffRow:
    scenario: str
    base: str
    head: str
    status: str


@dataclass(frozen=True, slots=True)
class DiffView:
    rows: tuple[DiffRow, ...]


@dataclass(frozen=True, slots=True)
class NoticeView:
    level: Literal["info", "warn", "error"]
    text: str


View: TypeAlias = TableView | SourceView | BarView | DiffView | NoticeView


__all__ = [
    "BarView",
    "DiffRow",
    "DiffView",
    "FindingPayload",
    "FindingRow",
    "Fingerprint",
    "GatePayload",
    "GateRow",
    "Kind",
    "NoticeView",
    "Payload",
    "Provenance",
    "Record",
    "ReportPayload",
    "RulePayload",
    "RunPayload",
    "RunVerdict",
    "SourceMeta",
    "SourceView",
    "SubnetPayload",
    "TableView",
    "TableColumn",
    "View",
]
