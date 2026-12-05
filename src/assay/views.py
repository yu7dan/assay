"""Pure Record -> ViewSet rendering shared by the TUI and the share page.

This module imports only :mod:`assay.records`: no Textual, no Jinja, no I/O.
It is the one place that turns a typed Record into the stable view vocabulary.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

from assay.records import (
    BarView,
    DiffRow,
    DiffView,
    FindingPayload,
    GatePayload,
    NoticeView,
    Record,
    ReportPayload,
    RulePayload,
    RunPayload,
    SourceView,
    SubnetPayload,
    TableColumn,
    TableRow,
    TableView,
    ViewSet,
)


def run_views(
    payload: RunPayload,
    *,
    line: float | None = None,
    selected: str | None = None,
) -> ViewSet:
    """Render one run; an optional line recomputes only the selected row.

    The measured value and every NOT MODELLED row are untouched.  Other rows
    keep their own threshold, as in the product contract.
    """
    rows = []
    for verdict in payload.verdicts:
        status = verdict.status
        threshold = verdict.threshold
        if selected == verdict.scenario and line is not None and status not in ("NOT MODELLED", "SKIP"):
            threshold = line
            status = "THROUGH" if verdict.value > line else "HELD"
        rows.append(
            TableRow(
                (
                    verdict.scenario,
                    f"{verdict.value:.3f}",
                    f"{threshold:.2f}",
                    status,
                ),
                status=status,
            )
        )
    table = TableView(
        id="rows",
        title="seven scenarios",
        columns=(
            TableColumn("scenario", "scenario"),
            TableColumn("measured", "measured", align="right"),
            TableColumn("line", "line", align="right"),
            TableColumn("status", "status"),
        ),
        rows=tuple(rows),
    )
    views: list[object] = [table]
    chosen = None
    if selected is not None:
        chosen = next((verdict for verdict in payload.verdicts if verdict.scenario == selected), None)
    if chosen is None:
        chosen = next(
            (verdict for verdict in payload.verdicts if verdict.status == "THROUGH"),
            payload.verdicts[0] if payload.verdicts else None,
        )
    if chosen is not None:
        threshold = chosen.threshold
        status = chosen.status
        if selected == chosen.scenario and line is not None and status not in ("NOT MODELLED", "SKIP"):
            threshold = line
            status = "THROUGH" if chosen.value > line else "HELD"
        views.append(
            BarView(
                id="line",
                title=chosen.scenario,
                label="this project's choice",
                value=chosen.value,
                threshold=threshold,
                status=status,
            )
        )
    not_modelled = [verdict.scenario for verdict in payload.verdicts if verdict.status == "NOT MODELLED"]
    if not_modelled:
        views.append(
            NoticeView(
                id="notice",
                title="Not modelled here",
                level="warn",
                text=", ".join(not_modelled) + ": no payload assignment; no HELD result.",
            )
        )
    return ViewSet(views=tuple(views))  # type: ignore[arg-type]


def source_view(
    rule: RulePayload,
    root: Path,
    loader: Callable[[Path], str] | None = None,
) -> SourceView:
    """Read the rule's source from the workspace, or raise rather than pretend."""
    path = Path(rule.source_path)
    if not path.is_absolute():
        path = Path(root) / path
    try:
        text = loader(path) if loader is not None else path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read source at {path}: {exc}") from exc
    lines = text.splitlines()
    if not lines:
        raise ValueError(f"source at {path} is empty")
    highlight = next(
        (number for number, line in enumerate(lines, start=1) if line.lstrip().startswith(("def ", "class "))),
        1,
    )
    return SourceView(
        id="source",
        title=rule.rule_id,
        path=str(rule.source_path),
        language="python",
        commit=rule.source_commit,
        start=1,
        end=len(lines),
        lines=tuple(lines),
        highlight=highlight,
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )




def _gate_views(payload: GatePayload) -> ViewSet:
    rows = []
    not_run = []
    for row in payload.rows:
        if row.base == "NOT RUN" or row.head == "NOT RUN":
            not_run.append(row.scenario)
            continue
        rows.append(
            DiffRow(
                row.scenario,
                row.base,  # type: ignore[arg-type]
                row.head,  # type: ignore[arg-type]
                "new_through"
                if row.new_through
                else "fixed"
                if row.fixed
                else "lost_measurement"
                if row.lost_measurement
                else "still_through"
                if row.still_through
                else "unchanged",
            )
        )
    diff = DiffView(id="diff", title="base → head", rows=tuple(rows))
    text = "comparable" if payload.comparable else "not comparable"
    text += "; " + ("new THROUGH or lost measurement" if payload.failed else "no new THROUGH")
    if not_run:
        text += "; not run: " + ", ".join(not_run)
    return ViewSet(views=(diff, NoticeView(id="notice", title="Gate", level="info", text=text)))


def _finding_views(payload: FindingPayload) -> ViewSet:
    table = TableView(
        id="findings",
        title=payload.headline,
        columns=(
            TableColumn("label", "label"),
            TableColumn("value", "value", align="right"),
            TableColumn("status", "status"),
        ),
        rows=tuple(
            TableRow((row.label, row.value, row.status), status=row.status)
            for row in payload.rows
        ),
    )
    return ViewSet(views=(table,))


def _report_views(payload: ReportPayload) -> ViewSet:
    return ViewSet(
        views=(
            NoticeView(
                id="notice",
                title="Report",
                level="info",
                text=f"{len(payload.records)} records · {', '.join(payload.formats)}",
            ),
        )
    )


def views_for(record: Record) -> ViewSet:
    """The single Record -> views mapping used by TUI and share."""
    payload = record.payload
    if isinstance(payload, RunPayload):
        return run_views(payload)
    if isinstance(payload, GatePayload):
        return _gate_views(payload)
    if isinstance(payload, FindingPayload):
        return _finding_views(payload)
    if isinstance(payload, ReportPayload):
        return _report_views(payload)
    if isinstance(payload, RulePayload):
        return ViewSet(
            views=(
                NoticeView(
                    id="notice",
                    title="Rule source",
                    level="info",
                    text=f"{payload.source_path} @ {payload.source_commit or 'uncommitted'}",
                ),
            )
        )
    if isinstance(payload, SubnetPayload):
        return ViewSet(
            views=(
                NoticeView(
                    id="notice",
                    title="Subnet",
                    level="info",
                    text=f"SN{payload.netuid} {payload.name} · {payload.status}",
                ),
            )
        )
    # The union is closed, but keep a defensive branch for a future payload.
    return ViewSet(views=(NoticeView(id="notice", title="No view", level="info", text="no view for this record"),))


__all__ = ["run_views", "source_view", "views_for"]
