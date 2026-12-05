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
    spec = require(name)
    runner = spec.run or spec.record_run
    if runner is None:
        raise UnknownCommand(f"{name} is a CLI-only command")
    record = runner(session, kwargs)
    if record is None:
        raise UnknownCommand(f"{name} did not return a Record")
    return record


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


def default_rule_id(netuid: int) -> str | None:
    """The adapter id the package's registry lists for this subnet, if any."""
    import json
    from importlib import resources

    try:
        text = resources.files("assay.data").joinpath("registry.json").read_text(
            encoding="utf-8"
        )
        registry = json.loads(text)
    except (OSError, ValueError, ModuleNotFoundError):
        return None
    for adapter in registry.get("adapters", []):
        if adapter.get("netuid") == netuid and adapter.get("id"):
            return str(adapter["id"])
    return None


def ensure_rule(session: "Session") -> object | None:  # noqa: F821
    """After `select_subnet`, make sure a rule is selected before `run`."""
    if session.rule is not None:
        return session.rule
    subnet = session.subnet
    if subnet is None:
        return None
    rule_id = default_rule_id(subnet.netuid)
    if rule_id is None:
        return None
    try:
        return session.select_rule(rule_id)
    except Exception:
        return None
