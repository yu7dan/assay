"""Command specs and the one table the CLI/TUI/SDK share."""

from .registry import UnknownCommand, dispatch, get, names, register, require
from .spec import CommandSpec

__all__ = [
    "CommandSpec",
    "UnknownCommand",
    "dispatch",
    "get",
    "names",
    "register",
    "require",
]
