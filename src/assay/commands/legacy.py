"""The existing 15 commands, plus the entry/rule names, as one table.

The parser is the same argparse parser `assay <cmd> --help` uses; the handler is
the existing `cmd_*`. Nothing here duplicates flag definitions or business
logic.
"""

from __future__ import annotations

import argparse
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .. import cli, runner
from ..mechanism import load_mechanism
from ..records import Provenance, Record, RunPayload, RunVerdict, product_status
from ..session import SessionError
from ..scenarios import ALL_SCENARIOS
from .registry import register
from .spec import CommandSpec

_HANDLERS = {
    "run": cli.cmd_run,
    "consensus": cli.cmd_consensus,
    "list": cli.cmd_list,
    "scan": cli.cmd_scan,
    "health": cli.cmd_health,
    "fidelity": cli.cmd_fidelity,
    "check": cli.cmd_check,
    "rate": cli.cmd_rate,
    "history": cli.cmd_history,
    "live": cli.cmd_live,
    "conformance": cli.cmd_conformance,
    "gate": cli.cmd_gate,
    "report": cli.cmd_report,
    "export": cli.cmd_export,
    "share": cli.cmd_share,
    "init": cli.cmd_init,
    "open": cli.cmd_open,
    "resume": cli.cmd_resume,
    "rule": cli.cmd_rule,
}


def _subparsers(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    for action in parser._actions:  # noqa: SLF001 - argparse has no public accessor
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            return dict(action.choices)
    raise RuntimeError("the CLI parser has no subcommands")


def install() -> None:
    sub = _subparsers(cli.build_parser())
    for name, handler in _HANDLERS.items():
        if name not in sub:
            continue
        register(
            CommandSpec(
                name=name,
                summary=(sub[name].description or name),
                parser=sub[name],
                handler=handler,
            )
        )
    rule_sub = _subparsers(sub["rule"])

    def rule_test(args: argparse.Namespace) -> int:
        args.rule_command = "test"
        return cli.cmd_rule(args)

    register(
        CommandSpec(
            name="rule test",
            summary="run the suite against a mechanism",
            parser=rule_sub["test"],
            handler=rule_test,
            record_run=_rule_test_record,
        )
    )
    register(
        CommandSpec(
            name="provenance",
            summary="registry vs chain github_repo (not wired in this module)",
            parser=None,
            handler=lambda _args: _not_wired("provenance"),
        )
    )

    def ext_handler(argv: list[str]) -> int:
        from ..ext.cli import main as ext_main

        return ext_main(argv)

    register(
        CommandSpec(
            name="ext",
            summary="active/shadowed/disabled extensions",
            parser=None,
            handler=None,
            raw_handler=ext_handler,
        )
    )


DEFAULT_LINE = 0.40  # the suite's reference line; each verdict keeps its own threshold


def _adapter_path(rule_id: str) -> str | None:
    import json
    from importlib import resources

    try:
        text = resources.files("assay.data").joinpath("registry.json").read_text(
            encoding="utf-8"
        )
        data = json.loads(text)
    except (OSError, ValueError, ModuleNotFoundError):
        return None
    for adapter in data.get("adapters", []):
        if adapter.get("id") == rule_id:
            name = adapter.get("adapter")
            if not name:
                return None
            resource = resources.files("assay.data.adapters").joinpath(str(name))
            return str(resource)
    return None


def _rule_test_record(session: object, args: dict[str, object]) -> Record:
    mechanism = args.get("mechanism")
    rule = getattr(session, "rule", None)
    rule_id = rule.rule_id if rule is not None else ""
    if not mechanism:
        if not rule_id:
            raise SessionError("no rule selected; pass a mechanism or select a rule")
        mechanism = _adapter_path(rule_id)
        if mechanism is None:
            raise SessionError(f"no adapter registered for {rule_id}")
    mechanism = str(mechanism)
    if not Path(mechanism).exists():
        raise SessionError(f"adapter not found: {mechanism}")
    if not rule_id:
        rule_id = Path(mechanism).stem
    seed = int(args.get("seed", 0))  # type: ignore[arg-type]
    sigma = float(args.get("sigma", 0.12))  # type: ignore[arg-type]
    report = runner.run_all(
        list(ALL_SCENARIOS),
        lambda: load_mechanism(mechanism),
        seed=seed,
        eval_sigma=sigma,
    )
    verdicts = tuple(
        RunVerdict(
            v.scenario,
            product_status(v.status),
            v.value,
            v.threshold,
            v.detail,
            v.suggestion,
        )
        for v in report.verdicts
    )
    digest = hashlib.sha256(Path(mechanism).read_bytes()).hexdigest()
    return Record(
        kind="run",
        id=uuid.uuid4().hex,
        created_at=datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        payload=RunPayload(
            rule_id=rule_id,
            verdicts=verdicts,
            seed=seed,
            sigma=sigma,
            default_line=DEFAULT_LINE,
            captured_at=datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
        ),
        provenance=Provenance(
            adapter_sha256=digest,
            status="unverified",
        ),
    )


def _not_wired(name: str) -> int:
    import sys

    print(f"assay: {name} is not wired in this module", file=sys.stderr)
    return 2


__all__ = ["install"]
