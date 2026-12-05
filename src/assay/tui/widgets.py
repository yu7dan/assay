"""Render ViewSet values with Rich/Textual widgets.

Every widget consumes the typed view — no payload parsing and no second glyph
table.  ``TableRow.glyph`` and ``BarView.glyph`` were filled by the record
contract; the renderer only prints them.
"""

from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.text import Text


def _shorten(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[: max(0, limit - 1)] + "…"
from textual.widgets import Static

from assay.records import BarView, DiffView, NoticeView, SourceView, TableView, status_glyph


def _status_style(status: str | None, no_color: bool) -> str:
    if no_color or status is None:
        return ""
    return {
        "HELD": "green",
        "THROUGH": "red",
        "NOT MODELLED": "yellow",
        "SKIP": "dim",
    }.get(status, "")


def _status_text(status: str | None, no_color: bool) -> Text:
    if status is None:
        return Text("")
    glyph = status_glyph(status)
    return Text(f"{status} {glyph}", style=_status_style(status, no_color))


class SourceWidget(Static):
    """A source window with exact lines, line numbers and one highlight."""

    def update_view(self, view: SourceView, *, no_color: bool = False) -> None:
        body = Text()
        body.append(f"{view.path}", style="" if no_color else "dim")
        if view.commit:
            body.append(f" @ {view.commit}", style="" if no_color else "dim")
        body.append("\n")
        for offset, line in enumerate(view.lines):
            number = view.start + offset
            selected = number == view.highlight
            body.append(f"{number:>4} ", style="" if no_color else "dim")
            body.append(
                line,
                style=("reverse" if selected and no_color else "bold" if selected else ""),
            )
            body.append("\n")
        self.update(body)


class TableWidget(Static):
    """The seven measured rows.  Status is always text + glyph."""

    def update_view(
        self,
        view: TableView,
        *,
        selected: int = 0,
        compact: bool = False,
        no_color: bool = False,
        running: bool = False,
    ) -> None:
        table = Table(
            expand=True,
            show_header=True,
            header_style="" if no_color else "bold",
            box=None,
            pad_edge=False,
        )
        status_index = len(view.columns) - 1
        if compact:
            indexes = tuple(
                index
                for index, column in enumerate(view.columns)
                if column.key in {"scenario", "measured", "line", "status"}
            )
            if not indexes:
                indexes = (0, status_index)
        else:
            indexes = tuple(range(len(view.columns)))
        widths = {"scenario": 18, "asks": 36, "measured": 9, "line": 7, "status": 16}
        for index in indexes:
            column = view.columns[index]
            table.add_column(
                column.label,
                justify="right" if column.align == "right" else "left",
                no_wrap=True,
                width=widths.get(column.key, 12),
            )
        if not view.rows:
            self.update(Text(view.empty))
            return
        for row_index, row in enumerate(view.rows):
            cells: list[str | Text] = []
            for index in indexes:
                value = row.cells[index] if index < len(row.cells) else ""
                if running and index in (2, status_index):
                    cells.append("…")
                elif index == status_index and row.status is not None:
                    cells.append(_status_text(row.status, no_color))
                elif index == status_index:
                    cells.append(value)
                elif view.columns[index].key == "asks" and not compact:
                    cells.append(_shorten(value, 36))
                else:
                    cells.append(_shorten(value, 20))
            style = "" if no_color else ("reverse" if row_index == selected else "")
            table.add_row(*cells, style=style)
        self.update(table)


class BarWidget(Static):
    """A measured value and a reference line, never a second status rule."""

    def update_view(self, view: BarView, *, no_color: bool = False) -> None:
        low, high = view.domain
        width = 24
        span = high - low
        value_pos = int(round((view.value - low) / span * (width - 1)))
        line_pos = int(round((view.threshold - low) / span * (width - 1)))
        bar = ["─"] * width
        bar[max(0, min(width - 1, value_pos))] = "█"
        bar[max(0, min(width - 1, line_pos))] = "┃"
        body = Text()
        body.append(f"{view.title}  ")
        body.append("".join(bar), style="" if no_color else "cyan")
        body.append(f"  {view.value:.3f}")
        body.append(f"  line {view.threshold:.2f}", style="" if no_color else "dim")
        if view.status is not None:
            body.append("  ")
            body.append_text(_status_text(view.status, no_color))
        body.append("\n")
        body.append(view.label, style="" if no_color else "dim")
        self.update(body)


class DiffWidget(Static):
    def update_view(self, view: DiffView, *, no_color: bool = False) -> None:
        table = Table(expand=True, show_header=True, box=None, pad_edge=False)
        table.add_column("scenario")
        table.add_column("before")
        table.add_column("after")
        table.add_column("change")
        for row in view.rows:
            table.add_row(
                row.scenario,
                f"{row.base} {status_glyph(row.base)}",
                f"{row.head} {status_glyph(row.head)}",
                row.change.replace("_", " "),
                style="" if no_color else "dim",
            )
        self.update(table)


class NoticeWidget(Static):
    def update_view(self, view: NoticeView, *, no_color: bool = False) -> None:
        style = "" if no_color else {"info": "cyan", "warn": "yellow", "error": "red"}[view.level]
        body = Text()
        body.append(f"{view.title}\n", style=style)
        body.append(view.text)
        if view.actions:
            body.append("\n" + " · ".join(link.label for link in view.actions), style="" if no_color else "dim")
        self.update(body)


class NavigatorWidget(Static):
    """A small static list; the app owns the index and the keys."""

    def update_items(
        self,
        items: list[tuple[int, str, str]],
        selected: int,
        *,
        no_color: bool = False,
        title: str = "subnets",
    ) -> None:
        body = Text()
        body.append(f"{title.upper()}\n", style="" if no_color else "bold")
        if not items:
            body.append("No workspace open.\n", style="" if no_color else "dim")
            body.append("Use :open or :init.\n", style="" if no_color else "dim")
            self.update(body)
            return
        for index, (netuid, name, tag) in enumerate(items):
            marker = "▸ " if index == selected else "  "
            line = f"{marker}SN{netuid} {name}"
            if tag:
                line += f"  {tag}"
            body.append(line + "\n", style="" if no_color else ("reverse" if index == selected else ""))
        self.update(body)


class HeaderWidget(Static):
    pass


class StatusBar(Static):
    pass
