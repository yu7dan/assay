"""The existing 15 commands, plus the entry/rule names, as one table.

The parser is the same argparse parser `assay <cmd> --help` uses; the handler is
the existing `cmd_*`. Nothing here duplicates flag definitions or business
logic.
"""

from __future__ import annotations

import argparse

from .. import cli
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
        )
    )
    for name in ("provenance", "share", "ext"):
        register(
            CommandSpec(
                name=name,
                summary=f"{name} (not wired in this module)",
                parser=None,
                handler=lambda _args, _name=name: _not_wired(_name),
            )
        )


def _not_wired(name: str) -> int:
    import sys

    print(f"assay: {name} is not wired in this module", file=sys.stderr)
    return 2


__all__ = ["install"]
