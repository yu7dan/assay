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
    for name in ("provenance", "ext"):
        register(
            CommandSpec(
                name=name,
                summary=f"{name} (not wired in this module)",
                parser=None,
                handler=lambda _args, _name=name: _not_wired(_name),
            )
        )


def _rule_test_record(_session: object, args: dict[str, object]) -> Record:
    mechanism = str(args["mechanism"])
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
            rule_id="rule test",
            verdicts=verdicts,
            seed=seed,
            sigma=sigma,
            default_line=max((v.threshold for v in verdicts), default=0.0),
            captured_at=datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
        ),
        provenance=Provenance(
            repo=mechanism,
            adapter_sha256=digest,
            status="unverified",
        ),
    )


def _not_wired(name: str) -> int:
    import sys

    print(f"assay: {name} is not wired in this module", file=sys.stderr)
    return 2


__all__ = ["install"]
