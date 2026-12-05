"""The command table. CLI/TUI/SDK look up the same entry."""

from __future__ import annotations

from typing import Mapping

from ..records import Record
from .spec import CommandSpec

_SPECS: dict[str, CommandSpec] = {}
_ALIASES: dict[str, str] = {}


class UnknownCommand(LookupError):
    pass


def register(spec: CommandSpec) -> None:
    _SPECS[spec.name] = spec
    for alias in spec.aliases:
        _ALIASES[alias] = spec.name


def get(name: str) -> CommandSpec | None:
    key = _ALIASES.get(name, name)
    return _SPECS.get(key)


def require(name: str) -> CommandSpec:
    spec = get(name)
    if spec is None:
        raise UnknownCommand(name)
    return spec


def names() -> tuple[str, ...]:
    return tuple(_SPECS)


def dispatch(
    session: "Session", name: str, **kwargs: object
) -> Record:  # noqa: F821
    return require(name).run(session, kwargs)


__all__ = [
    "CommandSpec",
    "UnknownCommand",
    "dispatch",
    "get",
    "names",
    "register",
    "require",
]
