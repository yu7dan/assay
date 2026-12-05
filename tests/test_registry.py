"""One registry: the CLI parser, the existing handlers, and rule test."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from assay import cli
from assay.commands import names, require
import pytest
from assay.records import Provenance, RulePayload, SubnetPayload
from assay.session import Session

ROOT = Path(__file__).resolve().parents[1]


def test_all_product_names_are_registered() -> None:
    table = set(names())
    for name in (
        "open",
        "init",
        "scan",
        "rule",
        "rule test",
        "gate",
        "provenance",
        "report",
        "share",
        "ext",
        "run",
        "check",
        "history",
    ):
        assert name in table, name


def test_each_legacy_spec_uses_the_cli_parser_and_handler() -> None:
    for name in ("run", "scan", "gate", "report", "open", "resume"):
        spec = require(name)
        assert spec.parser is not None
        assert spec.handler is not None
        assert spec.parser.prog.endswith(name)


def test_help_is_the_same_bytes_as_the_cli(monkeypatch) -> None:
    env = {**os.environ, "COLUMNS": "80", "NO_COLOR": "1"}
    for name in ("run", "scan", "gate", "open"):
        proc = subprocess.run(
            [sys.executable, "-m", "assay", name, "--help"],
            capture_output=True,
            text=True,
            env=env,
            cwd=ROOT,
        )
        assert proc.returncode == 0
        assert proc.stdout == require(name).parser.format_help()


def test_rule_test_runs_through_the_registry(capsys) -> None:
    code = require("rule test").execute(["examples/hardened.py", "--json"])
    out = capsys.readouterr().out
    assert code == 0
    payload = json.loads(out)
    assert payload["summary"]["total"] == 7


def test_a_dotted_rule_and_default_resolution(tmp_path: Path) -> None:
    def rule_for(rule_id: str) -> RulePayload:
        return RulePayload(
            rule_id=rule_id,
            netuid=22,
            source_path="weights.py",
            source_commit=None,
            adapter_sha256="a" * 64,
        )

    session = Session.open(
        tmp_path,
        journal=True,
        rule_resolver=rule_for,
        subnet_resolver=lambda _n: SubnetPayload(netuid=22, name="SN22"),
    )
    session.select_subnet(22)
    session.select_rule("sn22.v2_rule")
    assert session.rule is not None and session.rule.rule_id == "sn22.v2_rule"
    session.close()


def test_ensure_rule_selects_the_registry_adapter_after_a_subnet(tmp_path: Path) -> None:
    from assay.commands import ensure_rule

    def rule_for(rule_id: str) -> RulePayload:
        return RulePayload(
            rule_id=rule_id,
            netuid=22,
            source_path="weights.py",
            source_commit=None,
            adapter_sha256="a" * 64,
        )

    session = Session.open(
        tmp_path,
        journal=True,
        subnet_resolver=lambda _n: SubnetPayload(netuid=22, name="SN22"),
        rule_resolver=rule_for,
    )
    session.select_subnet(22)
    rule = ensure_rule(session)
    assert rule is not None and rule.rule_id == "sn22_paid_volume"  # type: ignore[union-attr]
    session.close()


def test_session_run_returns_a_run_record_for_rule_test(tmp_path: Path) -> None:
    session = Session.open(tmp_path, journal=True)
    record = session.run("rule test", mechanism="examples/hardened.py")
    assert record.kind == "run"
    assert hasattr(record.payload, "verdicts")
    assert len(record.payload.verdicts) == 7  # type: ignore[union-attr]
    session.close()


def test_share_and_ext_are_in_the_table() -> None:
    assert "share" in names()
    assert "ext" in names()


def test_rule_test_uses_the_selected_rule_and_journals_the_same_id(
    tmp_path: Path,
) -> None:
    from assay.commands import require

    def rule_for(rule_id: str) -> RulePayload:
        return RulePayload(
            rule_id=rule_id,
            netuid=22,
            source_path="weights.py",
            source_commit=None,
            adapter_sha256="a" * 64,
        )

    session = Session.open(
        tmp_path,
        journal=True,
        rule_resolver=rule_for,
        subnet_resolver=lambda _n: SubnetPayload(netuid=22, name="SN22"),
    )
    session.select_rule("sn22_paid_volume")
    record = session.run("rule test")
    assert record.payload.rule_id == "sn22_paid_volume"  # type: ignore[union-attr]
    event = session._journal.read()[0][-1]
    assert event.type == "run_finished"
    assert event.data["rule_id"] == "sn22_paid_volume"
    assert session.last_run is not None
    session.close()


def test_rule_test_without_an_adapter_is_a_sentence(tmp_path: Path) -> None:
    from assay.commands import require
    from assay.session import SessionError

    def rule_for(rule_id: str) -> RulePayload:
        return RulePayload(
            rule_id=rule_id,
            netuid=99,
            source_path="x.py",
            source_commit=None,
            adapter_sha256="a" * 64,
        )

    session = Session.open(
        tmp_path,
        journal=True,
        rule_resolver=rule_for,
    )
    session.select_rule("no_such_adapter")
    with pytest.raises(SessionError, match="no adapter registered"):
        session.run("rule test")
    session.close()


def test_provenance_and_ext_execute_do_not_raise(capsys) -> None:
    from assay.commands import require

    assert require("provenance").execute([]) == 2
    assert "not wired" in capsys.readouterr().err
    assert require("ext").execute(["list"]) == 0
    assert "extensions" in capsys.readouterr().out.lower()


def test_rule_test_resolves_the_packaged_adapter_outside_the_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def rule_for(rule_id: str) -> RulePayload:
        return RulePayload(
            rule_id=rule_id,
            netuid=22,
            source_path="weights.py",
            source_commit=None,
            adapter_sha256="a" * 64,
        )

    session = Session.open(
        tmp_path,
        journal=True,
        rule_resolver=rule_for,
    )
    session.select_rule("sn22_paid_volume")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    record = session.run("rule test")
    assert record.kind == "run"
    session.close()
