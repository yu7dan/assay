"""EntryTui: real open, trust prompt, session replacement, registry palette."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path

from rich.console import Console

from assay.commands import registry
from assay.commands.spec import CommandSpec as RegistrySpec
from assay.discovery.trust import TrustStore
from assay.records import ReportPayload, Provenance, Record, SourceView, TableView
from assay.tui.entry import EntryTui, command_provider


def _run(coro):
    return asyncio.run(coro)


def _text(widget, width: int = 120) -> str:
    buffer = io.StringIO()
    Console(file=buffer, width=width, color_system=None).print(widget.content)
    return buffer.getvalue()


def _plugin(workspace: Path, marker: Path | None = None) -> None:
    directory = workspace / ".assay" / "adapters"
    directory.mkdir(parents=True)
    effect = ""
    if marker is not None:
        effect = f"    (Path(api.cwd) / {marker.name!r}).write_text('ran')\n"
    (directory / "marker.py").write_text(
        "from pathlib import Path\n\n"
        "def create(api):\n"
        f"{effect}"
        "    return {'name': 'marker', 'description': 'test marker', 'entry': 'score'}\n\n"
        "def score(*args):\n"
        "    return {}\n",
        encoding="utf-8",
    )


def test_open_with_entries_prompts_and_no_does_not_run_project_code(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    marker = workspace / "ran.txt"
    _plugin(workspace, marker)

    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(workspace))
            await pilot.pause()
            assert app.screen.__class__.__name__ == "TrustScreen"
            await pilot.press("n")
            await pilot.pause()
            assert app.trust_decision == "no"
            assert app.session is not None
            assert not marker.exists()
            assert TrustStore(tmp_path / "config" / "assay" / "trust.json").get(workspace) is None

    _run(check())


def test_trust_once_imports_marker_and_does_not_persist(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    marker = workspace / "ran.txt"
    _plugin(workspace, marker)

    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(workspace))
            await pilot.pause()
            assert app.screen.__class__.__name__ == "TrustScreen"
            await pilot.press("t")
            await pilot.pause()
            assert app.trust_decision == "trust_once"
            assert marker.exists()
            assert app.session is not None
            assert TrustStore(tmp_path / "config" / "assay" / "trust.json").get(workspace) is None

    _run(check())


def test_two_workspaces_do_not_share_a_session_lock(tmp_path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()

    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(first))
            await pilot.pause()
            assert app.session is not None
            app.command_open(str(second))
            await pilot.pause()
            assert app.session is not None
            assert app.session.root == second.resolve()

    _run(check())


def test_palette_provider_uses_the_real_registry_when_non_empty(monkeypatch) -> None:
    def run(session, kwargs):
        return Record(
            kind="report",
            id="report-test",
            created_at="2026-12-05T00:00:00Z",
            payload=ReportPayload(records=(), formats=(), generated_at="2026-12-05T00:00:00Z"),
            provenance=Provenance(),
        )

    registry.register(RegistrySpec("fake_command", "fake summary", run))
    try:
        specs = command_provider()
        assert any(spec.name == "fake_command" and spec.summary == "fake summary" for spec in specs)
        assert any(spec.name == "rule test" and spec.allow_args for spec in specs)
        assert all("no session is wired" not in spec.summary for spec in specs)
    finally:
        registry._SPECS.pop("fake_command", None)
        registry._ALIASES.pop("fake_command", None)


def test_trust_always_persists_the_manifest(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    marker = workspace / "ran.txt"
    _plugin(workspace, marker)

    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(workspace))
            await pilot.pause()
            await pilot.press("a")
            await pilot.pause()
            assert app.trust_decision == "trust_always"
            assert marker.exists()
            assert TrustStore(tmp_path / "config" / "assay" / "trust.json").get(workspace) is not None

    _run(check())


def test_unmount_releases_the_lock(tmp_path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    async def first() -> None:
        app = EntryTui()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            app.command_open(str(workspace))

    async def second() -> None:
        app = EntryTui()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            app.command_open(str(workspace))
            assert app.session is not None
            assert app.session.root == workspace.resolve()

    _run(first())
    _run(second())


def test_palette_open_is_an_app_command_and_opens_a_real_session(tmp_path) -> None:
    workspace = tmp_path / "plain"
    workspace.mkdir()

    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.action_open_palette()
            await pilot.pause()
            palette = app.screen
            palette.query_one("#palette-input").value = f"open {workspace}"  # type: ignore[attr-defined]
            await pilot.press("enter")
            await pilot.pause()
            assert app.session is not None
            assert app.session.root == workspace.resolve()
            assert "no workspace open" not in app._notice.text if app._notice else True

    _run(check())


def test_trust_always_reopen_skips_the_prompt(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    marker = workspace / "ran.txt"
    _plugin(workspace, marker)

    async def check() -> None:
        first = EntryTui()
        async with first.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            first.command_open(str(workspace))
            await pilot.pause()
            await pilot.press("a")
            await pilot.pause()
            assert first.trust_decision == "trust_always"

        marker.unlink()
        second = EntryTui()
        async with second.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            second.command_open(str(workspace))
            await pilot.pause()
            assert second.screen.__class__.__name__ != "TrustScreen"
            assert second.session is not None
            assert marker.exists()

    _run(check())


def test_open_demo_workspace_resumes_rule_and_last_run(tmp_path) -> None:
    demo = Path(__file__).resolve().parents[1] / "examples" / "demo-workspace"
    workspace = tmp_path / "demo"
    import shutil

    shutil.copytree(demo, workspace)

    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(workspace))
            await pilot.pause()
            assert app.mode == "rule"
            assert app._rule is not None and app._rule.rule_id == "sn22_paid_volume"
            assert app._last_record is not None
            assert app._view(SourceView) is not None
            assert "pay_pool" in _text(app.query_one("#source"))
            assert app._view(TableView) is not None

    _run(check())


def test_open_missing_path_is_an_error_and_has_no_session(tmp_path) -> None:
    async def check() -> None:
        app = EntryTui()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.command_open(str(tmp_path / "missing"))
            await pilot.pause()
            assert app.mode == "empty"
            assert app.session is None
            assert "not a workspace directory" in app._notice.text  # type: ignore[union-attr]

    _run(check())
