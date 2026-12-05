from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from assay import Batch, Response
from assay.capability import ItemStatus
from assay.cli import main as cli_main
from assay.discovery.trust import TrustStore, discover_project_entries
from assay.ext import load_plugin
from assay.ext.loader import build_report

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "project-extension"
PLUGIN = Path(".assay") / "adapters" / "hello.py"


def copy_example(tmp_path: Path, marker: Path | None = None) -> Path:
    workspace = tmp_path / "project-extension"
    shutil.copytree(EXAMPLE, workspace)
    if marker is not None:
        plugin = workspace / PLUGIN
        plugin.write_text(
            f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n\n"
            + plugin.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    return workspace


def load_example(workspace: Path):
    plugin = workspace / PLUGIN
    return load_plugin(plugin, cwd=workspace)


def example_batch() -> Batch:
    return Batch(
        round_index=0,
        responses=(
            Response(0, b"alice", 0.0, 0),
            Response(1, b"bob", 0.0, 0),
        ),
    )


def test_example_is_listed_with_source_level_and_status(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    workspace = copy_example(tmp_path)

    entries = discover_project_entries(workspace)
    assert [(Path(entry.path).name, entry.kind) for entry in entries.entries] == [
        ("hello.py", "adapter")
    ]

    report = build_report(workspace, config_dir=tmp_path / "config")
    entry = report.entries[0]
    assert entry.name == "hello"
    assert entry.status is ItemStatus.UNTRUSTED
    assert entry.source.level == "project"
    assert entry.source.path.endswith(".assay/adapters/hello.py")

    assert cli_main(["ext", "list", "--cwd", str(workspace)]) == 0
    output = capsys.readouterr().out
    assert "hello" in output
    assert "untrusted" in output
    assert "project" in output
    assert ".assay/adapters/hello.py" in output


def test_trust_project_is_one_run_and_the_adapter_produces_a_result(
    tmp_path: Path,
) -> None:
    marker = tmp_path / "ran.txt"
    workspace = copy_example(tmp_path, marker)
    config = tmp_path / "config"

    report = build_report(workspace, config_dir=config, trust_project=True)

    assert report.trusted is True
    assert report.entries[0].status is ItemStatus.ACTIVE
    assert marker.exists()
    assert TrustStore(config / "trust.json").get(workspace) is None

    extension = load_example(workspace)
    assert extension.entrypoint is not None
    assert extension.entrypoint(example_batch(), lambda response: 0.0) == {
        0: 0.75,
        1: 0.25,
    }

    marker.unlink()
    untrusted = build_report(workspace, config_dir=config)
    assert untrusted.entries[0].status is ItemStatus.UNTRUSTED
    assert not marker.exists()


def test_example_run_py_uses_only_public_api(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, str(EXAMPLE / "run.py")],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "{0: 0.75, 1: 0.25}"


def test_trust_always_persists_until_the_example_changes(tmp_path: Path) -> None:
    marker = tmp_path / "ran.txt"
    workspace = copy_example(tmp_path, marker)
    config = tmp_path / "config"
    plugin = workspace / PLUGIN

    report = build_report(workspace, config_dir=config, trust_always=True)
    assert report.entries[0].status is ItemStatus.ACTIVE
    assert marker.exists()
    assert TrustStore(config / "trust.json").get(workspace) is not None

    plugin.write_text(
        plugin.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8"
    )
    marker.unlink()
    report = build_report(workspace, config_dir=config)
    assert report.trusted is False
    assert report.entries[0].status is ItemStatus.UNTRUSTED
    assert not marker.exists()


def test_no_extensions_disables_and_does_not_execute_the_example(
    tmp_path: Path,
) -> None:
    marker = tmp_path / "ran.txt"
    workspace = copy_example(tmp_path, marker)

    report = build_report(
        workspace,
        config_dir=tmp_path / "config",
        trust_project=True,
        no_extensions=True,
    )

    assert report.trusted is False
    assert report.entries[0].status is ItemStatus.DISABLED
    assert not marker.exists()


def test_disabled_config_does_not_execute_the_example(tmp_path: Path) -> None:
    marker = tmp_path / "ran.txt"
    workspace = copy_example(tmp_path, marker)
    (workspace / ".assay" / "extensions.json").write_text(
        json.dumps({"disabled": ["adapter:hello"]}),
        encoding="utf-8",
    )

    report = build_report(workspace, config_dir=tmp_path / "config", trust_project=True)

    assert report.entries[0].status is ItemStatus.DISABLED
    assert not marker.exists()


def test_external_symlink_is_untrusted_without_reading_or_executing(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside.py"
    marker = tmp_path / "outside-ran.txt"
    outside.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n\n"
        + (EXAMPLE / PLUGIN).read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    link = workspace / ".assay" / "adapters" / "link.py"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)

    original_read = Path.read_bytes
    outside_resolved = outside.resolve()

    def guarded_read(path: Path) -> bytes:
        assert path.resolve() != outside_resolved, "read an external symlink target"
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", guarded_read)

    report = build_report(workspace, config_dir=tmp_path / "config", trust_project=True)

    assert report.entries[0].status is ItemStatus.UNTRUSTED
    assert "outside the workspace" in report.entries[0].reason
    assert not marker.exists()
