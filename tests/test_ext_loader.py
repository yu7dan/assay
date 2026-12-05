from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path

import pytest

from assay.capability import ItemStatus
from assay.cli import main as cli_main
from assay.ext.api import AssayAPI, build_api
from assay.ext.loader import build_report
from assay.ext.view import report_view
from assay.records import TableView


def write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def valid_plugin(name: str = "good") -> str:
    return f"""def create(api):
    return {{"name": {name!r}, "description": "a good plugin", "entry": "score"}}

def score(batch, evaluate):
    return {{}}
"""


def marked_plugin(marker: Path, name: str) -> str:
    return (
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n\n"
        + valid_plugin(name)
    )


def test_loader_reports_each_broken_file_separately(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    adapters = workspace / ".assay" / "adapters"
    write(adapters / "good.py", valid_plugin())
    write(
        adapters / "runtime_error.py",
        """raise RuntimeError("broken at import")
def create(api):
    return {"name": "runtime_error", "description": "x", "entry": "score"}
def score(batch, evaluate):
    return {}
""",
    )
    write(adapters / "no_create.py", "def score(batch, evaluate):\n    return {}\n")
    write(
        adapters / "missing_description.py",
        """def create(api):
    return {"name": "missing_description", "entry": "score"}
def score(batch, evaluate):
    return {}
""",
    )
    config = tmp_path / "config"

    report = build_report(workspace, config_dir=config, trust_project=True)

    statuses = {entry.name: entry.status for entry in report.entries}
    assert statuses == {
        "good": ItemStatus.ACTIVE,
        "runtime_error": ItemStatus.INVALID,
        "no_create": ItemStatus.INVALID,
        "missing_description": ItemStatus.INVALID,
    }
    reasons = {entry.name: entry.reason for entry in report.entries}
    assert "failed to import" in reasons["runtime_error"]
    assert "create(api)" in reasons["no_create"]
    assert "description" in reasons["missing_description"]
    assert len(report.warnings) == 3


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (
            """def create(api):
    return {"description": "x", "entry": "score"}
def score(batch, evaluate):
    return {}
""",
            "name",
        ),
        (
            """def create(api):
    return {"name": "missing_entry", "description": "x"}
def score(batch, evaluate):
    return {}
""",
            "entry",
        ),
        (
            """def create(api):
    return {"name": "broken", "description": "x", "entry": "not_here"}
def score(batch, evaluate):
    return {}
""",
            "not defined",
        ),
    ],
)
def test_loader_validates_name_description_and_entry(
    tmp_path: Path, body: str, expected: str
) -> None:
    workspace = tmp_path / "workspace"
    write(workspace / ".assay" / "adapters" / "broken.py", body)

    report = build_report(workspace, config_dir=tmp_path / "config", trust_project=True)

    assert report.entries[0].status is ItemStatus.INVALID
    assert expected in report.entries[0].reason


def test_plugin_api_has_exactly_the_six_injected_entries(tmp_path: Path) -> None:
    api = build_api(tmp_path, "1.2.3")

    assert [field.name for field in fields(AssayAPI)] == [
        "cwd",
        "schema",
        "version",
        "read_text",
        "read_json",
        "run",
    ]
    assert api.schema == "assay.ext/1"
    assert api.version == "1.2.3"


def test_plugin_api_reads_files_and_runs_argv(tmp_path: Path) -> None:
    (tmp_path / "data.json").write_text('{"ok": true}', encoding="utf-8")
    api = build_api(tmp_path, "1")

    assert api.read_text("data.json") == '{"ok": true}'
    assert api.read_json("data.json") == {"ok": True}
    result = api.run(["python3", "-c", "print('hello')"])
    assert result.returncode == 0
    assert result.stdout == "hello\n"


def test_project_shadows_user_and_disabling_it_does_not_expose_user(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    config = tmp_path / "config"
    write(
        config / "adapters" / "shared.py",
        valid_plugin("shared").replace("a good plugin", "user"),
    )
    write(
        workspace / ".assay" / "adapters" / "shared.py",
        valid_plugin("shared").replace("a good plugin", "project"),
    )

    report = build_report(workspace, config_dir=config, trust_always=True)
    assert [(entry.level, entry.status.value) for entry in report.entries] == [
        ("project", "active"),
        ("user", "shadowed"),
    ]
    assert report.entries[0].description == "project"

    write(
        workspace / ".assay" / "extensions.json",
        json.dumps({"disabled": ["adapter:shared"]}),
    )
    report = build_report(workspace, config_dir=config)

    assert [(entry.status.value, entry.level) for entry in report.entries] == [
        ("disabled", "project"),
        ("shadowed", "user"),
    ]
    table = next(view for view in report_view(report).views if view.id == "extensions")
    assert isinstance(table, TableView)
    assert [row.cells[2] for row in table.rows] == ["disabled", "shadowed"]


def test_disabled_project_file_is_never_imported(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    marker = tmp_path / "ran.txt"
    write(
        workspace / ".assay" / "adapters" / "example.py",
        marked_plugin(marker, "example"),
    )
    write(
        workspace / ".assay" / "extensions.json",
        json.dumps({"disabled": ["adapter:example"]}),
    )

    report = build_report(workspace, config_dir=tmp_path / "config", trust_project=True)

    assert not marker.exists()
    assert report.entries[0].status is ItemStatus.DISABLED


def test_shadowed_lower_priority_file_is_never_imported(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    config = tmp_path / "config"
    user_marker = tmp_path / "user.txt"
    project_marker = tmp_path / "project.txt"
    write(config / "adapters" / "shared.py", marked_plugin(user_marker, "shared"))
    write(
        workspace / ".assay" / "adapters" / "shared.py",
        marked_plugin(project_marker, "shared"),
    )

    report = build_report(workspace, config_dir=config, trust_project=True)

    assert project_marker.exists()
    assert not user_marker.exists()
    assert [(entry.level, entry.status) for entry in report.entries] == [
        ("project", ItemStatus.ACTIVE),
        ("user", ItemStatus.SHADOWED),
    ]


def test_plugin_may_import_assay_but_it_is_unsupported(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    write(
        workspace / ".assay" / "adapters" / "uses_assay.py",
        "import assay\n\n" + valid_plugin("uses_assay"),
    )

    report = build_report(workspace, config_dir=tmp_path / "config", trust_project=True)

    assert report.entries[0].status is ItemStatus.ACTIVE


def test_no_extensions_reports_untrusted_project_as_disabled(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    marker = tmp_path / "ran.txt"
    write(
        workspace / ".assay" / "adapters" / "example.py",
        marked_plugin(marker, "example"),
    )

    report = build_report(
        workspace,
        config_dir=tmp_path / "config",
        no_extensions=True,
    )

    assert not marker.exists()
    assert report.entries[0].status is ItemStatus.DISABLED
    assert "--no-extensions" in report.entries[0].reason


def test_builtin_layer_is_the_fallback_when_others_are_inactive(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    config = tmp_path / "config"
    builtin = tmp_path / "builtin"
    write(
        builtin / "adapters" / "shared.py",
        valid_plugin("shared").replace("a good plugin", "builtin"),
    )
    write(
        config / "adapters" / "shared.py",
        valid_plugin("shared").replace("a good plugin", "user"),
    )

    report = build_report(workspace, config_dir=config, builtin_dir=builtin)
    assert [(entry.level, entry.status.value) for entry in report.entries] == [
        ("user", "active"),
        ("builtin", "shadowed"),
    ]

    report = build_report(
        workspace, config_dir=config, builtin_dir=builtin, no_extensions=True
    )
    assert [(entry.level, entry.status.value) for entry in report.entries] == [
        ("user", "disabled"),
        ("builtin", "active"),
    ]

    write(workspace / ".assay" / "adapters" / "shared.py", valid_plugin("shared"))
    report = build_report(workspace, config_dir=config, builtin_dir=builtin)
    assert [(entry.level, entry.status.value) for entry in report.entries] == [
        ("project", "untrusted"),
        ("user", "active"),
        ("builtin", "shadowed"),
    ]

    report = build_report(
        workspace, config_dir=config, builtin_dir=builtin, trust_project=True
    )
    assert [(entry.level, entry.status.value) for entry in report.entries] == [
        ("project", "active"),
        ("user", "shadowed"),
        ("builtin", "shadowed"),
    ]


def test_repository_example_adapter_is_discovered(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]

    report = build_report(root, config_dir=tmp_path / "config")
    assert any(
        entry.name == "minimal" and entry.status is ItemStatus.UNTRUSTED
        for entry in report.entries
    )

    report = build_report(root, config_dir=tmp_path / "config", trust_project=True)
    minimal = next(entry for entry in report.entries if entry.name == "minimal")
    assert minimal.status is ItemStatus.ACTIVE
    assert minimal.source.path.endswith(".assay/adapters/minimal.py")


def test_assay_ext_list_trust_project_is_one_run(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    workspace = tmp_path / "workspace"
    marker = tmp_path / "ran.txt"
    body = marked_plugin(marker, "example")
    write(workspace / ".assay" / "adapters" / "example.py", body)

    assert cli_main(["ext", "list", "--cwd", str(workspace)]) == 0
    assert "untrusted" in capsys.readouterr().out
    assert not marker.exists()

    assert cli_main(["ext", "list", "--cwd", str(workspace), "--trust-project"]) == 0
    assert "active" in capsys.readouterr().out
    assert marker.exists()

    marker.unlink()
    assert cli_main(["ext", "list", "--cwd", str(workspace)]) == 0
    assert "untrusted" in capsys.readouterr().out
    assert not marker.exists()


def test_assay_ext_list_trust_always_is_remembered(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    workspace = tmp_path / "workspace"
    write(workspace / ".assay" / "adapters" / "example.py", valid_plugin("example"))

    assert cli_main(["ext", "list", "--cwd", str(workspace), "--trust-always"]) == 0
    assert "active" in capsys.readouterr().out

    assert cli_main(["ext", "list", "--cwd", str(workspace)]) == 0
    assert "active" in capsys.readouterr().out


def test_assay_ext_list_trust_always_refuses_an_empty_manifest(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    assert cli_main(["ext", "list", "--cwd", str(workspace), "--trust-always"]) == 2
    captured = capsys.readouterr()
    assert "no readable project extension manifest" in captured.err
    assert "no readable project extension manifest" in captured.out


def test_assay_ext_list_json_and_no_extensions(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    workspace = tmp_path / "workspace"
    write(workspace / ".assay" / "adapters" / "example.py", valid_plugin("example"))

    assert cli_main(["ext", "list", "--cwd", str(workspace), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"] == "view/1"
    table = payload["views"][0]
    assert table["id"] == "extensions"
    assert [column["label"] for column in table["columns"]] == [
        "Name",
        "Kind",
        "Status",
        "Level",
        "Provider",
        "Source",
        "Reason",
    ]
    cells = table["rows"][0]["cells"]
    assert cells[0] == "example"
    assert cells[2] == "untrusted"
    assert cells[5].endswith(".assay/adapters/example.py")
    assert table["rows"][0]["status"] == "NOT MODELLED"
    assert table["rows"][0]["glyph"] == "?"
    assert any(view["id"] == "trust" for view in payload["views"])

    assert cli_main(["ext", "list", "--cwd", str(workspace), "--no-extensions"]) == 0
    text = capsys.readouterr().out
    assert "disabled" in text
    assert "--no-extensions" in text
