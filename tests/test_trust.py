from __future__ import annotations

import hashlib
import json
from pathlib import Path

from assay.capability import ItemStatus
from assay.discovery.trust import (
    TrustStore,
    discover_project_entries,
    manifest_hash,
    workspace_hash,
)
from assay.ext import loader as ext_loader
from assay.ext.loader import build_report


def write_plugin(path: Path, marker: Path, name: str = "example") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"""from pathlib import Path
Path({str(marker)!r}).write_text("executed")

def create(api):
    return {{"name": {name!r}, "description": "test adapter", "entry": "score"}}

def score(batch, evaluate):
    return {{}}
""",
        encoding="utf-8",
    )


def test_trust_store_binds_to_the_manifest(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    plugin = workspace / ".assay" / "adapters" / "example.py"
    plugin.parent.mkdir(parents=True)
    plugin.write_text("VALUE = 1\n", encoding="utf-8")
    store = TrustStore(tmp_path / "config" / "trust.json")

    assert not store.is_trusted(workspace)
    record = store.trust(workspace)

    assert store.is_trusted(workspace)
    assert record.workspace_hash == workspace_hash(workspace)
    payload = json.loads(store.path.read_text(encoding="utf-8"))
    assert record.workspace_hash in payload["workspaces"]

    plugin.write_text("VALUE = 2\n", encoding="utf-8")
    assert manifest_hash(workspace) != record.manifest_hash
    assert not store.is_trusted(workspace)


def test_untrusted_project_code_is_not_imported(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    marker = tmp_path / "executed.txt"
    write_plugin(workspace / ".assay" / "adapters" / "example.py", marker)
    config = tmp_path / "config"

    report = build_report(workspace, config_dir=config)

    assert not marker.exists()
    assert [(entry.name, entry.status.value) for entry in report.entries] == [
        ("example", "untrusted")
    ]

    report = build_report(workspace, config_dir=config, trust_project=True)

    assert marker.exists()
    assert [(entry.name, entry.status.value) for entry in report.entries] == [
        ("example", "active")
    ]


def test_discover_project_entries_lists_hashes_without_executing(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    marker = tmp_path / "executed.txt"
    adapter = workspace / ".assay" / "adapters" / "example.py"
    scenario = workspace / ".assay" / "scenarios" / "probe.py"
    write_plugin(adapter, marker)
    write_plugin(scenario, marker, name="probe")

    manifest = discover_project_entries(workspace)

    assert not marker.exists()
    assert manifest.root == workspace.resolve()
    assert [(Path(entry.path).name, entry.kind) for entry in manifest.entries] == [
        ("example.py", "adapter"),
        ("probe.py", "scenario"),
    ]
    assert [entry.sha256 for entry in manifest.entries] == [
        hashlib.sha256(adapter.read_bytes()).hexdigest(),
        hashlib.sha256(scenario.read_bytes()).hexdigest(),
    ]
    assert all(Path(entry.path).is_absolute() for entry in manifest.entries)


def test_editing_a_trusted_extension_invalidates_trust(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    marker = tmp_path / "executed.txt"
    plugin = workspace / ".assay" / "adapters" / "example.py"
    write_plugin(plugin, marker)
    config = tmp_path / "config"
    build_report(workspace, config_dir=config, trust_always=True)
    marker.unlink()

    plugin.write_text(
        plugin.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8"
    )
    report = build_report(workspace, config_dir=config)

    assert not marker.exists()
    assert report.trusted is False
    assert [(entry.name, entry.status.value) for entry in report.entries] == [
        ("example", "untrusted")
    ]


def test_import_uses_the_bytes_hashed_for_trust(tmp_path: Path, monkeypatch) -> None:
    workspace = tmp_path / "workspace"
    old_marker = tmp_path / "old.txt"
    new_marker = tmp_path / "new.txt"
    plugin = workspace / ".assay" / "adapters" / "example.py"
    write_plugin(plugin, old_marker)
    config = tmp_path / "config"
    real_discover = ext_loader.discover_project_entries

    def discover_then_swap(root: Path):
        manifest = real_discover(root)
        write_plugin(plugin, new_marker)
        return manifest

    monkeypatch.setattr("assay.ext.loader.discover_project_entries", discover_then_swap)

    report = build_report(workspace, config_dir=config, trust_project=True)

    assert report.entries[0].status.value == "active"
    assert old_marker.exists()
    assert not new_marker.exists()


def test_external_symlink_is_never_trusted_or_executed(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside.py"
    marker = tmp_path / "outside-ran.txt"
    write_plugin(outside, marker, name="outside")
    link = workspace / ".assay" / "adapters" / "link.py"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)
    config = tmp_path / "config"
    original_read = Path.read_bytes
    outside_resolved = outside.resolve()

    def guarded_read(path: Path) -> bytes:
        assert path.resolve() != outside_resolved, "read an external symlink target"
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", guarded_read)

    modes = (
        {},
        {"trust_project": True},
        {"trust_always": True},
        {"no_extensions": True},
    )
    for mode in modes:
        report = build_report(workspace, config_dir=config, **mode)

        assert not marker.exists()
        assert report.trusted is False
        assert report.manifest_hash is None
        assert report.entries[0].status in {ItemStatus.UNTRUSTED, ItemStatus.DISABLED}
        if mode.get("trust_always"):
            assert report.trust_error is not None
        if mode.get("no_extensions"):
            assert report.entries[0].status is ItemStatus.DISABLED
        else:
            assert "outside the workspace" in report.entries[0].reason

    assert TrustStore(config / "trust.json").get(workspace) is None


def test_trust_always_refuses_an_empty_manifest(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    config = tmp_path / "config"

    report = build_report(workspace, config_dir=config, trust_always=True)

    assert report.manifest_hash is None
    assert report.trusted is False
    assert report.trust_persisted is False
    assert report.trust_error is not None
    assert TrustStore(config / "trust.json").get(workspace) is None


def test_trust_flags_do_not_apply_with_no_extensions(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    marker = tmp_path / "ran.txt"
    write_plugin(workspace / ".assay" / "adapters" / "example.py", marker)
    config = tmp_path / "config"

    for flag in ("trust_project", "trust_always"):
        report = build_report(
            workspace,
            config_dir=config,
            no_extensions=True,
            **{flag: True},
        )

        assert not marker.exists()
        assert report.trusted is False
        assert report.entries[0].status is ItemStatus.DISABLED
        assert TrustStore(config / "trust.json").get(workspace) is None


def test_no_extensions_lists_but_does_not_import_user_code(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    marker = tmp_path / "executed.txt"
    write_plugin(tmp_path / "config" / "adapters" / "example.py", marker)

    report = build_report(workspace, config_dir=tmp_path / "config", no_extensions=True)

    assert not marker.exists()
    assert report.extensions_enabled is False
    assert [(entry.level, entry.status.value) for entry in report.entries] == [
        ("user", "disabled")
    ]
    assert "--no-extensions" in report.entries[0].reason
