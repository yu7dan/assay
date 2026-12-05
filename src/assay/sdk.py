"""Embeddable Session API.

This is a thin alias over `assay.session`; the CLI, TUI and SDK must not grow
separate state machines.
"""

from __future__ import annotations

from .session import Runner, Session, SessionState, Workspace

open = Session.open
reopen = Session.reopen
read_only = Session.read_only
ephemeral = Session.ephemeral

__all__ = [
    "Runner",
    "Session",
    "SessionState",
    "Workspace",
    "ephemeral",
    "open",
    "read_only",
    "reopen",
]
