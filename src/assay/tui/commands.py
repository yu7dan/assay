"""The fixture command provider for the TUI.

The real command table lives in ``commands/registry.py``; this module is the
TUI's injected provider so the palette can be built and tested before that table
is wired.  The names, aliases, summaries and ``allow_args`` flag are the same
shape the registry will pass.
"""

from __future__ import annotations

from typing import Sequence

from .contracts import CommandSpec


def default_commands() -> Sequence[CommandSpec]:
    return (
        CommandSpec(
            "open",
            "open a workspace/repository",
            lambda app, args: app.command_open(args),
            allow_args=True,
        ),
        CommandSpec(
            "init",
            "create an adapter scaffold",
            lambda app, args: app.notice("init", "adapter scaffold is not wired in this fixture"),
        ),
        CommandSpec(
            "scan",
            "discover subnets/rules",
            lambda app, args: app.notice("scan", "scan is a session command; no session is wired"),
        ),
        CommandSpec(
            "rule test",
            "run the selected rule",
            lambda app, args: app.start_run(),
        ),
        CommandSpec(
            "gate",
            "base vs head gate; CLI one-shot",
            lambda app, args: app.notice("gate", "gate is a one-shot: assay gate --base … --head …"),
        ),
        CommandSpec(
            "provenance check",
            "registry vs chain github_repo",
            lambda app, args: app.notice("provenance", "SN22 source is former; chain is renamed, not re-verified"),
        ),
        CommandSpec(
            "share",
            "write a static HTML from the same Record",
            lambda app, args: app.notice("share", "share is not wired in this fixture"),
        ),
        CommandSpec(
            "ext list",
            "show active/shadowed/untrusted extensions",
            lambda app, args: app.notice("ext", "builtin only; project .assay is untrusted"),
        ),
        CommandSpec(
            "help",
            "show keys and states",
            lambda app, args: app.action_help(),
            aliases=("keys",),
        ),
        CommandSpec(
            "read-only",
            "show the read-only workspace state",
            lambda app, args: app.set_read_only(True),
        ),
        CommandSpec(
            "no-color",
            "toggle text+symbol rendering",
            lambda app, args: app.toggle_no_color(),
        ),
        CommandSpec(
            "quit",
            "leave the session",
            lambda app, args: app.action_quit_app(),
        ),
    )
