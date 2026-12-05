"""Entry seam: no-arg behaviour, workspace open/resume, SDK alias."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from assay import sdk
from assay.cli import main


def test_version_exits_zero_without_tui(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.setitem(sys.modules, "assay.tui", None)
    with pytest.raises(SystemExit) as caught:
        main(["--version"])
    assert caught.value.code == 0
    assert capsys.readouterr().out.startswith("assay ")


def test_help_exits_zero_without_tui(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "assay.tui", None)
    with pytest.raises(SystemExit) as caught:
        main(["--help"])
    assert caught.value.code == 0


def test_no_args_without_a_tty_prints_one_line_and_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert main([]) == 2
    err = capsys.readouterr().err
    assert "assay --help" in err
    assert err.count("\n") == 1


def test_no_args_with_a_tty_but_no_tui_says_so(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setitem(sys.modules, "assay.tui", None)
    assert main([]) == 2
    assert "tui extra" in capsys.readouterr().err


def test_no_args_with_a_tty_starts_the_tui(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    started = {}

    class FakeTui:
        def run(self) -> None:
            started["yes"] = True

    import types

    module = types.ModuleType("assay.tui")
    module.AssayTui = FakeTui  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "assay.tui", module)
    assert main([]) == 0
    assert started["yes"]
    assert "not installed" not in capsys.readouterr().err


def test_open_creates_the_journal_and_prints_the_session(
    tmp_path: Path, capsys
) -> None:
    assert main(["open", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "opened" in out and "session" in out
    assert list((tmp_path / ".assay" / "sessions").glob("*/events.jsonl"))


def test_open_refuses_a_missing_directory(tmp_path: Path, capsys) -> None:
    assert main(["open", str(tmp_path / "missing")]) == 2
    assert "not a workspace directory" in capsys.readouterr().err


def test_resume_replays_the_last_session(tmp_path: Path, capsys) -> None:
    assert main(["open", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["resume", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert str(tmp_path) in out
    assert "record(s)" in out


def test_resume_without_a_journal_exits_2(tmp_path: Path, capsys) -> None:
    assert main(["resume", str(tmp_path)]) == 2
    assert "no session journal" in capsys.readouterr().err


def test_sdk_is_the_same_session(tmp_path: Path) -> None:
    session = sdk.Session.open(tmp_path)
    assert session.workspace.root == tmp_path
    session.close()
    read_only = sdk.read_only(tmp_path)
    assert read_only.records == []
    read_only.close()


def test_a_failed_resume_leaves_the_lock_free(tmp_path: Path, capsys) -> None:
    assert main(["open", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["resume", str(tmp_path), "--session", "missing"]) == 2
    capsys.readouterr()
    assert main(["open", str(tmp_path)]) == 0


def test_entry_tui_closes_the_previous_session(tmp_path: Path) -> None:
    from assay.cli import _entry_tui_class
    from assay.session import Session

    class FakeBase:
        session = None
        workspace_path = ""
        subnets: list = []

        def notice(self, *_args: object) -> None:
            pass

        def _load_workspace(self, path: str) -> None:
            self.workspace_path = path

        def on_unmount(self) -> None:
            pass

    Shell = _entry_tui_class(FakeBase)
    shell = Shell()
    first = tmp_path / "a"
    second = tmp_path / "b"
    first.mkdir()
    second.mkdir()
    shell._load_workspace(str(first))
    old = shell.session
    shell._load_workspace(str(second))
    assert old is not None and old._closed
    # The old directory's lock is free again.
    again = Session.open(first, journal=True)
    again.close()
    shell.on_unmount()
    assert shell.session is None or shell.session._closed
