"""A four-region Textual shell over the frozen Session facade and ViewSet.

The TUI never reads ``.assay/`` and never builds a Record.  It receives a
``Session`` (for state and command results) and a ``ViewSet`` (for rendering).
The default process starts with no workspace and no fake measurement; tests and
the screenshot harness inject the SN22 fixture.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Callable, Sequence

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Static

from assay.records import (
    BarView,
    DiffView,
    NoticeView,
    RulePayload,
    RunPayload,
    SourceView,
    SubnetPayload,
    TableView,
    ViewSet,
)
from assay.views import run_views, source_view, views_for

from .commands import default_commands
from .contracts import CommandSpec, Session, TrustProbe
from .screens import CommandPalette, ConfirmQuit, HelpScreen, TrustScreen
from .widgets import (
    BarWidget,
    DiffWidget,
    HeaderWidget,
    NavigatorWidget,
    NoticeWidget,
    SourceWidget,
    StatusBar,
    TableWidget,
)


class AssayTui(App[None]):
    """One screen, four regions; 80×24 collapses to one visible pane."""

    CSS = """
    Screen {
        background: $surface;
        color: $text;
    }
    #app-header {
        height: 1;
        padding: 0 1;
        background: $boost;
        color: $text-muted;
    }
    #pane-tabs {
        height: 1;
        padding: 0 1;
        display: none;
        background: $boost;
        color: $text-muted;
    }
    #body {
        height: 1fr;
    }
    #compact-source {
        display: none;
        height: 1fr;
        padding: 1 2;
    }
    #navigator {
        width: 30;
        padding: 1;
        border-right: solid $border;
    }
    #rule-pane {
        width: 1fr;
        padding: 1 2;
    }
    #source {
        height: auto;
        max-height: 9;
        margin-bottom: 1;
    }
    #table {
        height: auto;
    }
    #bar {
        height: auto;
        margin-top: 1;
    }
    #detail {
        height: auto;
        max-height: 8;
        padding: 0 2;
        border-top: solid $border;
    }
    #detail-source {
        height: auto;
        max-height: 6;
        display: none;
    }
    #detail-notice {
        height: auto;
    }
    #detail-diff {
        height: auto;
        display: none;
    }
    #status {
        height: 1;
        padding: 0 1;
        background: $boost;
        color: $text-muted;
    }
    #command-bar {
        height: 1;
        padding: 0 1;
        background: $surface-darken-2;
        color: $text-muted;
    }
    #trust-sheet, #help-sheet, #palette-sheet, #quit-sheet {
        width: 68;
        padding: 1 2;
        background: $surface;
        border: solid $border;
    }
    #palette-input {
        margin-bottom: 1;
    }
    #palette-results {
        height: auto;
        max-height: 16;
    }
    """

    BINDINGS = [
        Binding("j", "move_down", "down"),
        Binding("down", "move_down", "down", show=False),
        Binding("k", "move_up", "up"),
        Binding("up", "move_up", "up", show=False),
        Binding("enter", "enter", "open / run"),
        Binding("left", "line_left", "line -"),
        Binding("right", "line_right", "line +"),
        Binding("colon", "open_palette", "commands"),
        Binding("question_mark", "help", "help"),
        Binding("escape", "cancel_or_close", "cancel"),
        Binding("q", "quit_app", "quit"),
    ]

    def __init__(
        self,
        *,
        session: Session | None = None,
        views: ViewSet | None = None,
        subnets: Sequence[SubnetPayload] = (),
        workspace_path: str = "",
        trust_probe: TrustProbe | None = None,
        start: str = "empty",
        view_factory: Callable[[float], ViewSet] | None = None,
        run_views: ViewSet | None = None,
        commands: Sequence[CommandSpec] | None = None,
        no_color: bool | None = None,
    ) -> None:
        super().__init__()
        self.session = session
        self._rule = session.rule if session is not None else None
        self._source_rule_id: str | None = None
        self.views = views
        self.subnets = list(subnets)
        self.workspace_path = workspace_path
        self.trust_probe = trust_probe
        self._pending_trust_path: str | None = None
        if session is not None:
            self.workspace_path = str(getattr(session.workspace, "root", self.workspace_path))
            if not self.subnets:
                seen: set[int] = set()
                for record in getattr(session, "records", ()):
                    payload = record.payload
                    if record.kind == "subnet" and hasattr(payload, "netuid"):
                        seen.add(int(payload.netuid))
                        self.subnets.append(payload)  # type: ignore[arg-type]
            if session.subnet is not None:
                self.selected_subnet = session.subnet
                self.subnet_index = next(
                    (i for i, item in enumerate(self.subnets) if item.netuid == session.subnet.netuid),
                    0,
                )
        self.selected_subnet: SubnetPayload | None = getattr(self, "selected_subnet", None)
        self.subnet_index = getattr(self, "subnet_index", 0)
        self.pane = "rule" if start in {"rule", "running"} else "navigator"
        self.mode = start if start in {"empty", "workspace", "loading", "rule", "error", "running"} else "empty"
        if self.workspace_path:
            self.mode = "workspace" if self.mode == "empty" else self.mode
        self.line = 0.40
        self.selected_row = 4
        self.no_color = bool(no_color if no_color is not None else os.environ.get("NO_COLOR"))
        self.read_only = False
        self.error_text = "source.invalid"
        self._view_factory = view_factory
        self._run_views = run_views
        self._commands = tuple(commands) if commands is not None else tuple(default_commands())
        self._last_record = None
        self._run_payload: RunPayload | None = None
        self._run_task: asyncio.Task[None] | None = None
        self._notice: NoticeView | None = None
        self.trust_decision: str | None = None
        if self.views is not None:
            self._apply_views(self.views)
            if self._view(SourceView) is not None and self._rule is not None:
                self._source_rule_id = self._rule.rule_id

    # ---------------------------------------------------------------- layout
    def compose(self) -> ComposeResult:
        yield HeaderWidget(id="app-header")
        yield Static("", id="pane-tabs")
        with Horizontal(id="body"):
            yield NavigatorWidget(id="navigator")
            with Vertical(id="rule-pane"):
                yield SourceWidget(id="source")
                yield TableWidget(id="table")
                yield BarWidget(id="bar")
        yield SourceWidget(id="compact-source")
        with VerticalScroll(id="detail"):
            yield SourceWidget(id="detail-source")
            yield NoticeWidget(id="detail-notice")
            yield DiffWidget(id="detail-diff")
            yield Static("", id="detail-meta")
        yield StatusBar(id="status")
        yield Static("", id="command-bar")

    def on_mount(self) -> None:
        self.selected_subnet = self.selected_subnet or None
        self._render_all()
        self._layout()

    def on_resize(self) -> None:
        self._layout()

    async def on_key(self, event) -> None:
        if event.key == "tab" and len(self.screen_stack) == 1:
            event.stop()
            event.prevent_default()
            self.action_cycle_pane()

    @property
    def compact(self) -> bool:
        return self.size.width < 100 or self.size.height < 32

    def _layout(self) -> None:
        if not self.is_mounted:
            return
        try:
            body = self.query_one("#body", Horizontal)
            navigator = self.query_one("#navigator", NavigatorWidget)
            rule = self.query_one("#rule-pane", Vertical)
            detail = self.query_one("#detail", VerticalScroll)
            source = self.query_one("#source", SourceWidget)
            detail_source = self.query_one("#detail-source", SourceWidget)
            compact_source = self.query_one("#compact-source", SourceWidget)
            tabs = self.query_one("#pane-tabs", Static)
        except Exception:
            return
        notice = self.query_one("#detail-notice", NoticeWidget)
        if self.compact:
            tabs.styles.display = "block"
            body.styles.display = "block" if self.pane in {"navigator", "rule"} else "none"
            detail.styles.display = "block" if self.pane == "detail" else "none"
            compact_source.styles.display = "block" if self.pane == "source" else "none"
            navigator.styles.display = "block" if self.pane == "navigator" else "none"
            rule.styles.display = "block" if self.pane == "rule" else "none"
            source.styles.display = "none"
            detail_source.styles.display = "none"
            notice.styles.display = "block" if self.pane == "detail" else "none"
        else:
            tabs.styles.display = "none"
            body.styles.display = "block"
            detail.styles.display = "block"
            navigator.styles.display = "block"
            rule.styles.display = "block"
            compact_source.styles.display = "none"
            source.styles.display = "block"
            detail_source.styles.display = "none"
            notice.styles.display = "block"

    # ---------------------------------------------------------------- views
    def _view(self, kind: type[BarView] | type[DiffView] | type[NoticeView] | type[SourceView] | type[TableView]):
        if self.views is None:
            return None
        for view in self.views.views:
            if isinstance(view, kind):
                return view
        return None

    def _apply_views(self, views: ViewSet) -> None:
        old_source = self._view(SourceView) if self.views is not None else None
        if old_source is not None and not any(isinstance(view, SourceView) for view in views.views):
            views = ViewSet(views=tuple(views.views) + (old_source,))
        self.views = views
        bar = self._view(BarView)
        table = self._view(TableView)
        if bar is not None:
            self.line = round(bar.threshold, 2)
        if table is not None:
            for index, row in enumerate(table.rows):
                if row.cells and row.cells[0] == "sybil_farm":
                    self.selected_row = index
                    break

    def _selected_scenario(self) -> str | None:
        table = self._view(TableView)
        if table is None or not table.rows:
            return None
        index = max(0, min(self.selected_row, len(table.rows) - 1))
        row = table.rows[index]
        return row.cells[0] if row.cells else None

    def _refresh_views_for_line(self) -> None:
        if self._view_factory is not None:
            self._apply_views(self._view_factory(self.line))
            self.selected_row = min(self.selected_row, max(0, len(self._view(TableView).rows) - 1))  # type: ignore[union-attr]
        self._render_all()

    # ---------------------------------------------------------------- rendering
    def _render_all(self) -> None:
        if not self.is_mounted:
            return
        self._render_header()
        self._render_tabs()
        self._render_navigator()
        self._render_rule()
        self._render_detail()
        self._render_status()
        self._layout()

    def _subnet_label(self) -> str:
        if self.selected_subnet is None:
            return "no subnet selected"
        netuid = self.selected_subnet.netuid
        name = str(self.selected_subnet.name)
        prefix = f"SN{netuid}"
        if name.startswith(prefix):
            name = name[len(prefix):].lstrip(" ·-")
        status = str(getattr(self.selected_subnet, "status", ""))
        if status and f"({status})" in name:
            name = name.replace(f"({status})", "").strip()
        return f"{prefix} {name}"

    def _render_header(self) -> None:
        workspace = self.workspace_path or "no workspace"
        if self.selected_subnet is None:
            subnet = "no subnet selected"
        else:
            subnet = self._subnet_label()
            if getattr(self.selected_subnet, "status", "") == "former":
                subnet += " · former source"
        rule = ""
        if self.mode in {"rule", "running", "error"} and self._rule is not None:
            rule = f" · {self._rule.rule_id}"
        mode = self._mode_text()
        if self.compact:
            text = f"assay · {subnet}{rule} · {mode}"
        else:
            text = f"assay · {workspace} · {subnet}{rule} · {mode}"
        if self.read_only:
            text += " · read-only"
        self.query_one("#app-header", HeaderWidget).update(text)

    def _render_tabs(self) -> None:
        if not self.compact:
            return
        labels = [("rule", "rule"), ("source", "source"), ("detail", "detail")]
        if self.pane == "navigator":
            labels.insert(0, ("navigator", "nav"))
        body = Text()
        for index, (key, label) in enumerate(labels):
            if index:
                body.append(" · ")
            body.append(label, style="reverse" if self.pane == key else "")
        self.query_one("#pane-tabs", Static).update(body)

    def _render_navigator(self) -> None:
        # The tag is display-only; the navigator keeps every subnet.
        items = [
            (int(subnet.netuid), str(subnet.name), str(getattr(subnet, "status", "")))
            for subnet in self.subnets
        ]
        self.query_one("#navigator", NavigatorWidget).update_items(
            items, self.subnet_index, no_color=self.no_color
        )

    def _render_rule(self) -> None:
        source = self.query_one("#source", SourceWidget)
        table = self.query_one("#table", TableWidget)
        bar = self.query_one("#bar", BarWidget)
        table_view = self._view(TableView)
        source_view = self._view(SourceView)
        bar_view = self._view(BarView)

        if self.mode == "empty":
            source.update(Text("No rule selected.\nOpen a repository first; then choose a subnet.\n\nNo measurements are invented for an empty workspace."))
            table.update(Text(""))
            bar.update(Text(""))
            return
        if self.mode == "workspace":
            source.update(Text("Select a subnet.\nj/k or ↑/↓ in the navigator; enter opens it."))
            table.update(Text(""))
            bar.update(Text(""))
            return
        if self.mode == "loading":
            source.update(Text("Reading source…\nresolving source / adapter / chain status\n\nesc cancel"))
            table.update(Text(""))
            bar.update(Text(""))
            return
        if self.mode == "error":
            source.update(Text(f"{self.error_text}\n\nThe pinned source could not be read.\n\nenter retry · esc back · no stack trace"))
            table.update(Text(""))
            bar.update(Text(""))
            return

        if source_view is not None:
            source.update_view(source_view, no_color=self.no_color)
        else:
            source.update(Text("No source view."))
        if table_view is not None:
            table.update_view(
                table_view,
                selected=self.selected_row,
                compact=self.compact,
                no_color=self.no_color,
                running=self.mode == "running",
            )
        else:
            table.update(Text("No measured rows."))
        if bar_view is not None:
            bar.update_view(bar_view, no_color=self.no_color)
        else:
            bar.update(Text(""))

    def _render_detail(self) -> None:
        detail_source = self.query_one("#detail-source", SourceWidget)
        compact_source = self.query_one("#compact-source", SourceWidget)
        notice = self.query_one("#detail-notice", NoticeWidget)
        diff = self.query_one("#detail-diff", DiffWidget)
        meta = self.query_one("#detail-meta", Static)

        source_view = self._view(SourceView)
        if (
            source_view is not None
            and self.compact
            and self.mode in {"rule", "running", "error"}
        ):
            compact_source.update_view(source_view, no_color=self.no_color)
        else:
            compact_source.update("")
        detail_source.update("")

        notice_view = self._view(NoticeView)
        diff_view = self._view(DiffView)
        if notice_view is not None:
            notice.update_view(notice_view, no_color=self.no_color)
        else:
            notice.update("")
        if diff_view is not None:
            diff.update_view(diff_view, no_color=self.no_color)
            diff.styles.display = "block"
        else:
            diff.update("")
            diff.styles.display = "none"

        if self.mode == "empty" or self.mode == "workspace" or self.mode == "loading":
            meta.update(Text("detail · select a rule to see provenance."))
            return
        if self.mode == "error":
            meta.update(Text("detail · source.invalid · no record · no chain write"))
            return
        record = None
        target_netuid = self.selected_subnet.netuid if self.selected_subnet is not None else None
        if self.session is not None and target_netuid is not None:
            matching = []
            for candidate in self.session.records:
                payload = candidate.payload
                if isinstance(payload, (RulePayload, SubnetPayload)) and payload.netuid == target_netuid:
                    matching.append(candidate)
            if (
                self._last_record is not None
                and self._rule is not None
                and self._rule.netuid == target_netuid
                and getattr(self._last_record.payload, "rule_id", None) == self._rule.rule_id
            ):
                matching.append(self._last_record)
            if matching:
                record = matching[-1]
        provenance = record.provenance if record is not None else None
        lines = Text()
        if self.selected_subnet is not None:
            status = getattr(self.selected_subnet, "status", "unknown")
            repo = provenance.repo if provenance is not None and provenance.repo else "not recorded"
            lines.append(f"source  {self._subnet_label()} ({status}) · {repo}\n")
        if provenance is not None:
            chain = provenance.chain_repo or "not recorded"
            lines.append(f"chain   {chain} · {provenance.status}")
            if provenance.detail:
                lines.append(f" · {provenance.detail}")
            lines.append("\n")
            adapter = provenance.adapter_sha256[:8] + "…" if provenance.adapter_sha256 else "not recorded"
        else:
            lines.append("chain   not recorded\n")
            adapter = "not recorded"
        lines.append(f"adapter {adapter}\n")
        if self._last_record is not None:
            lines.append(f"run     {self._last_record.id} · record saved\n")
        elif (
            self._rule is not None
            and self.session is not None
            and self.session.last_run is not None
            and self.session.last_run.rule_id == self._rule.rule_id
        ):
            lines.append(f"run     {self.session.last_run.rule_id} · last run · {len(self.session.last_run.verdicts)} rows\n")
        else:
            lines.append("run     none yet\n")
        not_modelled = self._view(NoticeView)
        lines.append(f"not modelled  {not_modelled.text if not_modelled is not None else 'none recorded'}\n")
        lines.append("boundary  scripted measurement · no subnet changed")
        meta.update(lines)

    def _mode_text(self) -> str:
        if self.mode == "running":
            return "running"
        if self.mode == "loading":
            return "reading source"
        if self.mode == "error":
            return "error"
        if self.read_only:
            return "read-only"
        if self.mode == "empty":
            return "idle · no workspace"
        return "idle"

    def _render_status(self) -> None:
        pane = self.pane if self.compact else "4 regions"
        mode = self._mode_text()
        trust = "extensions: prompt" if self.session is None else "extensions: fixture"
        if self.read_only:
            trust = "read-only workspace; no journal"
        text = f"{mode} · {pane} · {trust}"
        fallback_run = (
            self.session.last_run
            if self._rule is not None
            and self.session is not None
            and self.session.last_run is not None
            and self.session.last_run.rule_id == self._rule.rule_id
            else None
        )
        if self._last_record is not None or fallback_run is not None:
            rows = (
                len(self._last_record.payload.verdicts)  # type: ignore[union-attr]
                if self._last_record is not None
                else len(fallback_run.verdicts)
            )
            text += f" · last run {rows} rows"
        else:
            text += " · no run"
        if not self.compact:
            text += "   tab focus · ? help · : commands · q quit"
        self.query_one("#status", StatusBar).update(text)
        command = ">  "
        if self.read_only:
            command += "read-only · "
        if self.no_color:
            command += "NO COLOR · "
        command += "tab focus · ? help · : commands · q quit"
        self.query_one("#command-bar", Static).update(command)

    # ---------------------------------------------------------------- actions
    def action_move_down(self) -> None:
        if self.mode == "empty":
            return
        if self.pane == "navigator" or self.compact and self.pane == "navigator":
            self.subnet_index = min(len(self.subnets) - 1, self.subnet_index + 1)
        else:
            table = self._view(TableView)
            if table is not None and table.rows:
                self.selected_row = min(len(table.rows) - 1, self.selected_row + 1)
        self._render_all()

    def action_move_up(self) -> None:
        if self.mode == "empty":
            return
        if self.pane == "navigator" or self.compact and self.pane == "navigator":
            self.subnet_index = max(0, self.subnet_index - 1)
        else:
            self.selected_row = max(0, self.selected_row - 1)
        self._render_all()

    def action_enter(self) -> None:
        if self.mode == "empty":
            self.notice("open", "Use :open or :init to open a workspace.")
            return
        if self.mode == "workspace":
            self.select_subnet(self.subnet_index)
            return
        if self.mode == "error":
            if self.error_text.startswith("source.invalid") and self._rule is not None:
                try:
                    source = source_view(self._rule, Path(self.workspace_path))
                except ValueError as exc:
                    self.error_text = f"source.invalid · {exc}"
                    self._render_all()
                    return
                existing = tuple(view for view in (self.views.views if self.views else ()) if not isinstance(view, SourceView))
                self.views = ViewSet(views=existing + (source,))
                self.mode = "rule"
                self._render_all()
                return
            self.mode = "rule"
            self._render_all()
            return
        if self.mode in {"rule", "running"} and not self.read_only:
            if self.mode != "running":
                self.start_run()
            return

    def action_cycle_pane(self) -> None:
        if len(self.screen_stack) > 1:
            return
        order = ["navigator", "rule", "source", "detail"]
        self.pane = order[(order.index(self.pane) + 1) % len(order)]
        self._render_all()

    def action_line_left(self) -> None:
        self._move_line(-0.01)

    def action_line_right(self) -> None:
        self._move_line(0.01)

    def _move_line(self, delta: float) -> None:
        if self.mode not in {"rule", "running"}:
            return
        if self.mode == "running":
            return
        self.line = round(max(0.20, min(0.60, self.line + delta)), 2)
        if self._run_payload is not None and self._selected_scenario() is not None:
            self._apply_views(
                run_views(
                    self._run_payload,
                    line=self.line,
                    selected=self._selected_scenario(),
                )
            )
            self._render_all()
            return
        self._refresh_views_for_line()

    def action_open_palette(self) -> None:
        self.push_screen(CommandPalette(self._commands), self._palette_result)

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_cancel_or_close(self) -> None:
        if self.mode == "running":
            self.cancel_run()
        elif self.mode == "loading":
            self.mode = "workspace"
            self._render_all()
        elif self.mode == "error":
            self.mode = "rule"
            self._render_all()

    def action_quit_app(self) -> None:
        if self.mode == "running":
            self.push_screen(ConfirmQuit(), self._confirm_quit)
        else:
            self.exit()

    def _confirm_quit(self, quit_now: bool | None) -> None:
        if quit_now:
            self.cancel_run()
            self.exit()

    def _palette_result(self, result: tuple[CommandSpec, str] | None) -> None:
        if result is None:
            return
        command, args = result
        command.handler(self, args)

    # ---------------------------------------------------------------- state
    def select_subnet(self, index: int) -> None:
        if not self.subnets:
            return
        self.subnet_index = max(0, min(len(self.subnets) - 1, index))
        if self.session is not None:
            try:
                self.selected_subnet = self.session.select_subnet(self.subnets[self.subnet_index].netuid)
            except Exception as exc:  # the facade may be read-only
                self.error_text = f"source.invalid · {exc}"
                self.mode = "error"
                self._render_all()
                return
        else:
            self.selected_subnet = self.subnets[self.subnet_index]
        target_netuid = self.selected_subnet.netuid if self.selected_subnet is not None else None
        old_rule_id = self._rule.rule_id if self._rule is not None else None
        self._rule = None
        if self.session is not None and target_netuid is not None:
            if self.session.rule is not None and self.session.rule.netuid == target_netuid:
                self._rule = self.session.rule
            else:
                for record in self.session.records:
                    payload = record.payload
                    if isinstance(payload, RulePayload) and payload.netuid == target_netuid:
                        self.session.select_rule(payload.rule_id)
                        self._rule = payload
                        break
        if self.session is not None and self._rule is None:
            self._last_record = None
            self._run_payload = None
            self._source_rule_id = None
            if self.views is not None:
                self.views = ViewSet(
                    views=tuple(view for view in self.views.views if not isinstance(view, SourceView))
                )
            self.mode = "workspace"
            self.pane = "navigator"
            self.notice("rule", "No rule is available for this subnet.")
            self._render_all()
            return
        if self.session is not None and self._rule is not None:
            rule_changed = old_rule_id != self._rule.rule_id
            if rule_changed:
                self._last_record = None
                self._run_payload = None
                self.selected_row = 0
                self._source_rule_id = None
            if self._view(SourceView) is not None and self._source_rule_id == self._rule.rule_id:
                pass
            else:
                try:
                    source = source_view(self._rule, Path(self.workspace_path))
                except ValueError as exc:
                    self._last_record = None
                    self._run_payload = None
                    self.views = ViewSet(views=())
                    self._source_rule_id = None
                    self.error_text = f"source.invalid · {exc}"
                    self.mode = "error"
                    self._render_all()
                    return
                existing = () if rule_changed else tuple(
                    view for view in (self.views.views if self.views else ()) if not isinstance(view, SourceView)
                )
                if not rule_changed:
                    existing = tuple(
                        view for view in (self.views.views if self.views else ()) if not isinstance(view, SourceView)
                    )
                self.views = ViewSet(views=existing + (source,))
                self._source_rule_id = self._rule.rule_id
        self.mode = "rule"
        self.pane = "rule"
        self._render_all()

    def start_run(self) -> None:
        if self.mode == "running":
            return
        if self.read_only:
            self.notice("read-only", "run is unavailable in a read-only workspace; no Record saved")
            return
        if self.session is not None and self._rule is None:
            self.notice("run", "No rule is selected; choose a subnet with a rule first.")
            return
        if self.views is None and self.session is None:
            self.notice("run", "No rule is selected; select a subnet first.")
            return
        self.mode = "running"
        self._render_all()
        if self._run_task is not None:
            self._run_task.cancel()
        self._run_task = asyncio.create_task(self._finish_run())

    async def _finish_run(self) -> None:
        try:
            # Yield once so the running state is painted before the facade call.
            await asyncio.sleep(0.35)
            if self.session is not None:
                record = await asyncio.to_thread(self.session.run, "rule test")
                self._last_record = record
                if isinstance(record.payload, RunPayload):
                    self._run_payload = record.payload
            candidate = self._run_views
            if candidate is None and self._last_record is not None:
                candidate = views_for(self._last_record)
            if candidate is not None:
                self._apply_views(candidate)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.error_text = f"run.error · {exc}"
            self.mode = "error"
            self._render_all()
            return
        self.mode = "rule"
        self._render_all()

    def cancel_run(self) -> None:
        if self._run_task is not None:
            self._run_task.cancel()
            self._run_task = None
        self.mode = "rule"
        self.notice("run", "run cancelled; no Record saved")
        self._render_all()

    def set_read_only(self, value: bool = True) -> None:
        self.read_only = value
        self._render_all()

    def toggle_no_color(self) -> None:
        self.no_color = not self.no_color
        self._render_all()

    def notice(self, title: str, text: str) -> None:
        self._notice = NoticeView(id="notice", title=title, level="info", text=text)
        existing = ()
        if self.views is not None:
            existing = tuple(view for view in self.views.views if view.id != "notice")
        self.views = ViewSet(views=existing + (self._notice,))
        self._render_all()
        self.notify(text, title=title)

    # ---------------------------------------------------------------- fixture/open hooks
    def command_open(self, path: str) -> None:
        text = path.strip()
        if not text:
            self.notice("open", "open needs a path")
            return
        root = Path(text)
        if self.trust_probe is None and self.session is None:
            self.notice("open", "v0: no Session or discovery probe is wired; nothing was opened")
            return
        if self.trust_probe is not None:
            try:
                found = self.trust_probe(root)
            except Exception as exc:
                self.notice("open", f"discovery failed: {exc}")
                return
            if found.entries:
                self._pending_trust_path = str(found.root)
                self.show_trust(str(found.root), len(found.entries))
                return
        self._load_workspace(str(root))

    def _load_workspace(self, path: str) -> None:
        self.workspace_path = path
        self.mode = "loading"
        self.pane = "rule"
        self._render_all()

    def show_trust(self, path: str | None = None, entries: int = 1) -> None:
        self._pending_trust_path = path or self._pending_trust_path or self.workspace_path
        self.push_screen(
            TrustScreen(self._pending_trust_path or "workspace", entries),
            self._trust_result,
        )

    def _trust_result(self, result: str | None) -> None:
        self.trust_decision = result or "no"
        if self._pending_trust_path is not None:
            self.workspace_path = self._pending_trust_path
        self.mode = "workspace"
        if self.trust_decision == "no":
            self.notice("extensions", "extensions disabled: no project code will run")
        self._render_all()

    def set_views(self, views: ViewSet) -> None:
        self._apply_views(views)
        self.mode = "rule"
        self.pane = "rule"
        self._render_all()


__all__ = ["AssayTui"]
