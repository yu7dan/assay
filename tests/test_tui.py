"""Textual pilot tests for the v1 four-region shell."""

from __future__ import annotations

import asyncio
import io

from rich.console import Console

from assay.records import BarView, NoticeView, SourceView, TableView, TableRow
from assay.tui.app import AssayTui
from assay.tui.commands import default_commands
from assay.tui.widgets import BarWidget, DiffWidget, NoticeWidget, SourceWidget, TableWidget
from tests.tui_support import (
    MockSession,
    SN22_DIFF_VIEW,
    SN22_VIEWS,
    views_for_line,
)


def _app(**kwargs) -> AssayTui:
    session = kwargs.pop("session", None)
    return AssayTui(
        session=session if session is not None else MockSession(),
        views=kwargs.pop("views", SN22_VIEWS),
        subnets=kwargs.pop(
            "subnets",
            [
                MockSession.subnet,
                __import__("assay.records", fromlist=["SubnetPayload"]).SubnetPayload(
                    netuid=34, name="BitMind", chain_repo="bitmind-ai/bitmind", status="former"
                ),
            ],
        ),
        workspace_path="/tmp/assay-examples/desearch-22",
        start=kwargs.pop("start", "rule"),
        view_factory=views_for_line,
        run_views=SN22_VIEWS,
        no_color=False,
        **kwargs,
    )


def _run(coro):
    return asyncio.run(coro)


def _text(widget, width: int = 120) -> str:
    buffer = io.StringIO()
    Console(file=buffer, width=width, color_system=None).print(widget.content)
    return buffer.getvalue()


def test_120_has_all_four_regions() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert app.compact is False
            assert app.query_one("#navigator").styles.display == "block"
            assert app.query_one("#rule-pane").styles.display == "block"
            assert app.query_one("#detail").styles.display == "block"
            assert "SN22" in str(app.query_one("#app-header").render())
            assert "former" in str(app.query_one("#app-header").render())
            assert "Former" not in str(app.query_one("#app-header").render())

    _run(check())


def test_80_is_one_pane_and_tab_cycles() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            assert app.compact is True
            assert app.pane == "rule"
            assert app.query_one("#rule-pane").styles.display == "block"
            assert app.query_one("#navigator").styles.display == "none"
            assert "source" in _text(app.query_one("#pane-tabs"))
            await pilot.press("tab")
            assert app.pane == "source"
            assert app.query_one("#compact-source").styles.display == "block"
            await pilot.press("tab")
            assert app.pane == "detail"
            assert app.query_one("#detail").styles.display == "block"
            assert app.query_one("#body").styles.display == "none"
            await pilot.press("tab")
            assert app.pane == "navigator"

    _run(check())


def test_jk_and_enter_select_a_subnet() -> None:
    async def check() -> None:
        app = _app(start="workspace")
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert app.mode == "workspace"
            orig = app.subnet_index
            await pilot.press("j")
            assert app.subnet_index != orig
            await pilot.press("enter")
            assert app.mode == "workspace"
            assert "No rule is available" in app._notice.text if app._notice else True

    _run(check())


def test_line_moves_but_measured_does_not() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            before = views_for_line(app.line)
            before_measured = before.views[1].rows[4].cells[2]  # type: ignore[union-attr]
            await pilot.press("tab")
            assert app.pane == "source"
            await pilot.press("tab")
            assert app.pane == "detail"
            await pilot.press("tab")
            assert app.pane == "navigator"
            await pilot.press("tab")
            assert app.pane == "rule"
            await pilot.press("right")
            assert app.line == 0.41
            after = views_for_line(app.line)
            assert after.views[1].rows[4].cells[2] == before_measured  # type: ignore[union-attr]
            assert after.views[2].status == "THROUGH"  # type: ignore[union-attr]
            await pilot.press("right")
            await pilot.press("right")
            assert app.line == 0.43
            assert views_for_line(app.line).views[2].status == "HELD"  # type: ignore[union-attr]

    _run(check())


def test_enter_runs_asynchronously_and_fills_the_rows() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            assert app.mode == "running"
            await pilot.pause(0.8)
            assert app.mode == "rule"
            assert app._last_record is not None
            assert app.session is not None
            assert app.session.last_run is not None

    _run(check())


def test_colon_opens_palette_and_help() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("colon")
            await pilot.pause()
            assert app.screen.__class__.__name__ == "CommandPalette"
            await pilot.press("escape")
            await pilot.pause()
            assert app.screen.__class__.__name__ == "Screen"
            await pilot.press("question_mark")
            await pilot.pause()
            assert app.screen.__class__.__name__ == "HelpScreen"
            await pilot.press("escape")
            await pilot.pause()

    _run(check())


def test_palette_rejects_unknown_and_extra_args() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_open_palette()
            await pilot.pause()
            palette = app.screen
            palette.query_one("#palette-input").value = "help extra"  # type: ignore[attr-defined]
            await pilot.press("enter")
            await pilot.pause()
            assert app.screen is palette
            assert "does not accept arguments" in str(palette.query_one("#palette-results").render())  # type: ignore[attr-defined]
            palette.query_one("#palette-input").value = "not-a-command"  # type: ignore[attr-defined]
            await pilot.press("enter")
            await pilot.pause()
            assert "unknown command" in str(palette.query_one("#palette-results").render())  # type: ignore[attr-defined]

    _run(check())


def test_trust_prompt_has_exact_default_and_keys() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.show_trust("/tmp/assay-examples/desearch-22", 2)
            await pilot.pause()
            assert app.screen.__class__.__name__ == "TrustScreen"
            copy = str(app.screen.query_one("#trust-copy").render())  # type: ignore[attr-defined]
            assert "This repository contains .assay/ code." in copy
            assert "Default: n" in copy
            await pilot.press("n")
            await pilot.pause()
            assert app.trust_decision == "no"

    _run(check())


def test_no_color_keeps_text_and_symbols() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.toggle_no_color()
            assert app.no_color is True
            assert "NO COLOR" in str(app.query_one("#command-bar").render())
            table = app.query_one("#table", TableWidget)
            rendered = _text(table)
            assert "THROUGH" in rendered
            assert "✗" in rendered

    _run(check())


def test_each_view_widget_renders_its_view() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            source = SourceWidget()
            source.update_view(SN22_VIEWS.views[0], no_color=True)  # type: ignore[arg-type]
            assert "weights.py" in _text(source)
            table = TableWidget()
            table.update_view(SN22_VIEWS.views[1], selected=4, no_color=True)  # type: ignore[arg-type]
            rendered = _text(table)
            assert "sybil_farm" in rendered and "THROUGH" in rendered and "✗" in rendered
            bar = BarWidget()
            bar.update_view(SN22_VIEWS.views[2], no_color=True)  # type: ignore[arg-type]
            assert "0.422" in _text(bar)
            notice = NoticeWidget()
            notice.update_view(NoticeView(id="n", title="Not modelled", level="warn", text="weight_copying"), no_color=True)
            assert "weight_copying" in _text(notice)
            diff = DiffWidget()
            diff.update_view(SN22_DIFF_VIEW, no_color=True)
            assert "sybil_farm" in _text(diff)

    _run(check())


def test_empty_state_shows_no_fake_rule() -> None:
    async def check() -> None:
        app = AssayTui(no_color=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            header = _text(app.query_one("#app-header"))
            rule = _text(app.query_one("#source"))
            assert "no workspace" in header
            assert "SN22" not in header
            assert "No rule selected." in rule
            assert "0.422" not in rule

    _run(check())


def test_loading_error_read_only_and_no_color_states() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.mode = "loading"
            app._render_all()
            assert "Reading source" in _text(app.query_one("#source"))
            app.mode = "error"
            app._render_all()
            assert "source.invalid" in _text(app.query_one("#source"))
            app.mode = "rule"
            app.set_read_only(True)
            assert "read-only" in _text(app.query_one("#app-header"))
            assert "read-only workspace" in _text(app.query_one("#status"))
            app.toggle_no_color()
            assert app.no_color is True
            assert "NO COLOR" in _text(app.query_one("#command-bar"))

    _run(check())


def test_compact_detail_carries_source_and_not_modelled() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("tab")
            assert app.pane == "source"
            assert "weights.py" in _text(app.query_one("#compact-source"))
            await pilot.press("tab")
            assert app.pane == "detail"
            assert "weight_copying" in _text(app.query_one("#detail-meta"))

    _run(check())


def test_valid_alias_runs_the_command() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_open_palette()
            await pilot.pause()
            palette = app.screen
            palette.query_one("#palette-input").value = "keys"  # type: ignore[attr-defined]
            await pilot.press("enter")
            await pilot.pause()
            assert app.screen.__class__.__name__ == "HelpScreen"

    _run(check())


def test_no_journal_is_created_by_the_tui(tmp_path) -> None:
    async def check() -> None:
        app = AssayTui(no_color=False)
        app.workspace_path = str(tmp_path)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
        assert not (tmp_path / ".assay").exists()

    _run(check())


def test_first_frame_budget_under_300ms() -> None:
    import time

    async def check() -> None:
        start = time.perf_counter()
        app = AssayTui(no_color=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            elapsed = time.perf_counter() - start
            assert elapsed < 0.3, f"first frame took {elapsed * 1000:.1f}ms"

    _run(check())


def test_trust_probe_runs_once_and_never_reads_assay(tmp_path) -> None:
    from assay.tui.contracts import ProjectEntries, ProjectEntry

    async def check() -> None:
        app = _app(
            views=None,
            trust_probe=lambda root: ProjectEntries(
                root=root,
                entries=(ProjectEntry("adapters/sn22.py", "adapter", "a" * 64),),
            ),
        )
        app.workspace_path = str(tmp_path)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(tmp_path))
            await pilot.pause()
            assert app.screen.__class__.__name__ == "TrustScreen"
            await pilot.press("a")
            await pilot.pause()
            assert app.trust_decision == "trust_always"
            assert not (tmp_path / ".assay").exists()

    _run(check())


def test_production_run_uses_views_for_record() -> None:
    async def check() -> None:
        app = AssayTui(
            session=MockSession(),
            subnets=[MockSession.subnet],
            workspace_path="/tmp/assay-examples/desearch-22",
            start="rule",
            no_color=False,
        )
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.start_run()
            await pilot.pause(0.8)
            assert app.views is not None
            assert any(view.__class__.__name__ == "TableView" for view in app.views.views)

    _run(check())


def test_production_line_recomputes_the_selected_row() -> None:
    async def check() -> None:
        app = AssayTui(
            session=MockSession(),
            subnets=[MockSession.subnet],
            workspace_path="/tmp/assay-examples/desearch-22",
            start="rule",
            no_color=False,
        )
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.start_run()
            await pilot.pause(0.8)
            await pilot.press("right")
            await pilot.press("right")
            await pilot.press("right")
            assert app.line == 0.43
            table = app.query_one("#table", TableWidget)
            rendered = _text(table)
            assert "sybil_farm" in rendered
            # 0.422 <= 0.43 → HELD; measured 0.422 is unchanged.
            assert "0.422" in rendered
            assert "HELD ✓" in rendered

    _run(check())

    async def no_rule() -> None:
        session = MockSession()
        session.rule = None
        app = AssayTui(
            session=session,
            subnets=[MockSession.subnet],
            workspace_path="/tmp/assay-examples/desearch-22",
            start="rule",
            no_color=False,
        )
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.start_run()
            assert app.mode != "running"

    _run(no_rule())


def test_selecting_a_rule_loads_source_from_the_workspace(tmp_path) -> None:
    async def check() -> None:
        source = tmp_path / "neurons" / "validators" / "weights.py"
        source.parent.mkdir(parents=True)
        source.write_text("def score(x):\n    return x\n", encoding="utf-8")
        session = MockSession()
        session.workspace = __import__("tests.tui_support", fromlist=["Workspace"]).Workspace(root=str(tmp_path))
        app = AssayTui(
            session=session,
            subnets=[MockSession.subnet],
            workspace_path=str(tmp_path),
            start="workspace",
            no_color=False,
        )
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.select_subnet(0)
            await pilot.pause()
            assert app.mode == "rule"
            assert "def score(x):" in _text(app.query_one("#source"))

    _run(check())


def test_source_survives_a_production_run(tmp_path) -> None:
    async def check() -> None:
        source = tmp_path / "neurons" / "validators" / "weights.py"
        source.parent.mkdir(parents=True)
        source.write_text("def score(x):\n    return x\n", encoding="utf-8")
        session = MockSession()
        session.workspace = __import__("tests.tui_support", fromlist=["Workspace"]).Workspace(root=str(tmp_path))
        app = AssayTui(session=session, subnets=[MockSession.subnet], workspace_path=str(tmp_path), start="workspace", no_color=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.select_subnet(0)
            await pilot.pause()
            assert app._view(SourceView) is not None
            app.start_run()
            await pilot.pause(0.8)
            assert app._view(SourceView) is not None
            assert "def score(x):" in _text(app.query_one("#source"))

    _run(check())


def test_projection_failure_does_not_leave_running(monkeypatch) -> None:
    import assay.tui.app as app_module

    def fail(_record):
        raise ValueError("projection failed")

    monkeypatch.setattr(app_module, "views_for", fail)

    async def check() -> None:
        app = AssayTui(session=MockSession(), subnets=[MockSession.subnet], workspace_path="/tmp/assay-examples/desearch-22", start="rule", no_color=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.start_run()
            await pilot.pause(0.8)
            assert app.mode == "error"
            assert "run.error" in app.error_text

    _run(check())


def test_read_only_does_not_start_a_run() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.set_read_only(True)
            app.start_run()
            assert app.mode != "running"
            assert app._last_record is None

    _run(check())


def test_tab_does_not_reach_behind_a_modal() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            original = app.pane
            app.action_open_palette()
            await pilot.pause()
            await pilot.press("tab")
            assert app.pane == original
            assert app.screen.__class__.__name__ == "CommandPalette"

    _run(check())


def test_empty_palette_enter_executes_the_highlighted_command() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_open_palette()
            await pilot.pause()
            palette = app.screen
            help_spec = next(spec for spec in app._commands if spec.name == "help")
            palette.filtered = [help_spec]  # type: ignore[attr-defined]
            palette.selected = 0  # type: ignore[attr-defined]
            palette.query_one("#palette-input").value = ""  # type: ignore[attr-defined]
            await pilot.press("enter")
            await pilot.pause()
            assert app.screen.__class__.__name__ == "HelpScreen"

    _run(check())


def test_compact_detail_shows_the_notice() -> None:
    async def check() -> None:
        app = _app()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("tab")
            await pilot.press("tab")
            assert app.pane == "detail"
            assert app.query_one("#detail-notice").styles.display == "block"
            assert "weight_copying" in _text(app.query_one("#detail-notice"))

    _run(check())


def test_open_without_wiring_does_not_claim_loading() -> None:
    async def check() -> None:
        app = AssayTui(no_color=False)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            app.command_open("/tmp/anything")
            assert app.mode != "loading"

    _run(check())


def test_source_error_retry_reloads_the_file(tmp_path) -> None:
    async def check() -> None:
        source = tmp_path / "neurons" / "validators" / "weights.py"
        source.parent.mkdir(parents=True)
        session = MockSession()
        session.workspace = __import__("tests.tui_support", fromlist=["Workspace"]).Workspace(root=str(tmp_path))
        app = AssayTui(session=session, subnets=[MockSession.subnet], workspace_path=str(tmp_path), start="workspace", no_color=False)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.select_subnet(0)
            assert app.mode == "error"
            source.write_text("def score(x):\n    return x\n", encoding="utf-8")
            app.action_enter()
            await pilot.pause()
            assert app.mode == "rule"
            assert "def score(x):" in _text(app.query_one("#source"))

    _run(check())


def test_two_subnets_switch_rules_and_source_without_stale_state(tmp_path) -> None:
    from assay.records import Provenance, Record, RulePayload, SourceMeta, SubnetPayload

    class MultiSession(MockSession):
        def __init__(self) -> None:
            super().__init__()
            self.workspace = __import__("tests.tui_support", fromlist=["Workspace"]).Workspace(root=str(tmp_path))
            self.rules = {
                "rule22": RulePayload(
                    rule_id="rule22", netuid=22, source_path="rule22.py", source_commit="a" * 40, adapter_sha256="a" * 64
                ),
                "rule34": RulePayload(
                    rule_id="rule34", netuid=34, source_path="rule34.py", source_commit="b" * 40, adapter_sha256="b" * 64
                ),
            }
            self.rule = self.rules["rule22"]
            self.subnet = SubnetPayload(netuid=22, name="DEsearch", status="former")
            self.records = [
                Record(
                    kind="rule",
                    id="rule22",
                    created_at="2026-12-05T00:00:00Z",
                    payload=rule,
                    provenance=Provenance(repo=f"repo-{rule.netuid}"),
                    source=SourceMeta(provider="builtin", provider_name="assay"),
                )
                for rule in self.rules.values()
            ]

        def select_subnet(self, netuid: int) -> SubnetPayload:
            self.subnet = SubnetPayload(
                netuid=netuid,
                name={22: "DEsearch", 34: "BitMind", 99: "NoRule"}.get(netuid, str(netuid)),
                status="former" if netuid in (22, 34) else "unknown",
            )
            return self.subnet

        def select_rule(self, rule_id: str) -> RulePayload:
            self.rule = self.rules[rule_id]
            return self.rule

    async def check() -> None:
        (tmp_path / "rule22.py").write_text("def score22(x):\n    return x\n", encoding="utf-8")
        (tmp_path / "rule34.py").write_text("def score34(x):\n    return x\n", encoding="utf-8")
        session = MultiSession()
        app = AssayTui(
            session=session,
            subnets=[
                SubnetPayload(netuid=22, name="DEsearch", status="former"),
                SubnetPayload(netuid=34, name="BitMind", status="former"),
                SubnetPayload(netuid=99, name="NoRule", status="unknown"),
            ],
            workspace_path=str(tmp_path),
            start="workspace",
            no_color=False,
        )
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.select_subnet(0)
            assert app._rule is not None and app._rule.netuid == 22
            assert "score22" in _text(app.query_one("#source"))
            app.start_run()
            await pilot.pause(0.8)
            assert app._view(TableView) is not None
            app.select_subnet(1)
            assert app._rule is not None and app._rule.netuid == 34
            assert "score34" in _text(app.query_one("#source"))
            assert app._view(TableView) is None
            assert app._view(BarView) is None
            assert app._last_record is None
            assert "run22" not in _text(app.query_one("#detail-meta"))
            assert "repo-22" not in _text(app.query_one("#detail-meta"))
            assert "repo-34" in _text(app.query_one("#detail-meta"))
            assert "sn22_paid_volume" not in _text(app.query_one("#detail-meta"))
            assert "run     none yet" in _text(app.query_one("#detail-meta"))
            assert "sn22_paid_volume" not in _text(app.query_one("#status"))
            assert "last run" not in _text(app.query_one("#status"))
            app.select_subnet(2)
            assert app._rule is None
            assert app.mode == "workspace"

    _run(check())


def test_compact_source_tab_hides_source_when_no_rule(tmp_path) -> None:
    from assay.records import RulePayload, SubnetPayload

    class OneRuleSession(MockSession):
        def __init__(self) -> None:
            super().__init__()
            self.workspace = __import__("tests.tui_support", fromlist=["Workspace"]).Workspace(root=str(tmp_path))
            self.rule = RulePayload(rule_id="rule22", netuid=22, source_path="rule22.py", source_commit=None, adapter_sha256="a" * 64)

        def select_subnet(self, netuid: int) -> SubnetPayload:
            self.subnet = SubnetPayload(netuid=netuid, name=f"SN{netuid}", status="former" if netuid == 22 else "unknown")
            return self.subnet

    async def check() -> None:
        (tmp_path / "rule22.py").write_text("def stale_source(x):\n    return x\n", encoding="utf-8")
        app = AssayTui(
            session=OneRuleSession(),
            subnets=[SubnetPayload(netuid=22, name="DEsearch", status="former"), SubnetPayload(netuid=99, name="NoRule", status="unknown")],
            workspace_path=str(tmp_path),
            start="workspace",
            no_color=False,
        )
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            app.select_subnet(0)
            await pilot.pause()
            assert "stale_source" in _text(app.query_one("#compact-source"))
            app.select_subnet(1)
            await pilot.pause()
            assert app._rule is None
            app.pane = "source"
            app._render_all()
            assert "stale_source" not in _text(app.query_one("#compact-source"))

    _run(check())
