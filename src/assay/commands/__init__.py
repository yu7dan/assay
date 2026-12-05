"""Command specs and the one table the CLI/TUI/SDK share."""

from .legacy import install as _install_legacy
from .registry import UnknownCommand, default_rule_id, dispatch, ensure_rule, get, names, register, require
from .spec import CommandSpec

_install_legacy()

__all__ = [
    "CommandSpec",
    "UnknownCommand",
    "default_rule_id",
    "ensure_rule",
    "dispatch",
    "get",
    "names",
    "register",
    "require",
]
