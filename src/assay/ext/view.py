"""Render an extension report as the shared ViewSet vocabulary."""

from __future__ import annotations

import dataclasses
import json

from ..capability.types import ItemStatus
from ..records import (
    NoticeView,
    TableColumn,
    TableRow,
    TableView,
    VerdictStatus,
    ViewSet,
)
from ..records import (
    status_glyph as verdict_glyph,
)
from .loader import ExtEntry, ExtReport

_GLYPH = {
    ItemStatus.ACTIVE: verdict_glyph("HELD"),
    ItemStatus.SHADOWED: verdict_glyph("SKIP"),
    ItemStatus.DISABLED: verdict_glyph("SKIP"),
    ItemStatus.SUPPRESSED: verdict_glyph("SKIP"),
    ItemStatus.UNTRUSTED: verdict_glyph("NOT MODELLED"),
    ItemStatus.INVALID: verdict_glyph("THROUGH"),
}
_VERDICT: dict[ItemStatus, VerdictStatus] = {
    ItemStatus.ACTIVE: "HELD",
    ItemStatus.SHADOWED: "SKIP",
    ItemStatus.DISABLED: "SKIP",
    ItemStatus.SUPPRESSED: "SKIP",
    ItemStatus.UNTRUSTED: "NOT MODELLED",
    ItemStatus.INVALID: "THROUGH",
}


def status_glyph(status: ItemStatus) -> str:
    return _GLYPH[status]


def _row(entry: ExtEntry) -> TableRow:
    return TableRow(
        cells=(
            entry.name,
            entry.kind,
            entry.status.value,
            entry.source.level,
            entry.source.provider_name,
            entry.source.path,
            entry.reason,
        ),
        status=_VERDICT[entry.status],
    )


def report_view(report: ExtReport) -> ViewSet:
    """A table of every extension plus notices explaining inactive code."""

    table = TableView(
        id="extensions",
        title=f"Extensions · {report.workspace}",
        columns=(
            TableColumn(key="name", label="Name"),
            TableColumn(key="kind", label="Kind"),
            TableColumn(key="status", label="Status"),
            TableColumn(key="level", label="Level"),
            TableColumn(key="provider", label="Provider"),
            TableColumn(key="source", label="Source"),
            TableColumn(key="reason", label="Reason"),
        ),
        rows=tuple(_row(entry) for entry in report.entries),
        empty="No extensions found",
    )
    views: list[TableView | NoticeView] = [table]

    if report.trust_error:
        views.append(
            NoticeView(
                id="trust-error",
                title="Trust was not remembered",
                level="error",
                text=report.trust_error,
            )
        )

    if not report.extensions_enabled:
        views.append(
            NoticeView(
                id="extensions-disabled",
                title="Only builtins are loaded",
                level="warn",
                text="--no-extensions is in effect; user and project code was not imported.",
            )
        )
    elif not report.trusted and any(
        entry.level == "project" for entry in report.entries
    ):
        views.append(
            NoticeView(
                id="trust",
                title="Project extensions are untrusted",
                level="warn",
                text=(
                    "Project .assay code was not imported. Trusted extensions run "
                    "as Python with your user permissions. `--trust-project` trusts "
                    "this run; `--trust-always` remembers this workspace."
                ),
            )
        )

    invalid = [entry for entry in report.entries if entry.status is ItemStatus.INVALID]
    if invalid:
        detail = "; ".join(f"{entry.name}: {entry.reason}" for entry in invalid)
        views.append(
            NoticeView(
                id="invalid",
                title=f"{len(invalid)} invalid extension"
                + ("" if len(invalid) == 1 else "s"),
                level="error",
                text=detail,
            )
        )

    return ViewSet(views=tuple(views))


def viewset_json(viewset: ViewSet) -> str:
    """Serialize the typed view set without inventing a second schema."""

    return json.dumps(dataclasses.asdict(viewset), indent=2, sort_keys=True) + "\n"
