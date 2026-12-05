"""Contracts the TUI consumes.

The TUI deliberately does not import the CLI, the session implementation, or a
renderer.  It renders a ``ViewSet`` and talks to a ``Session`` with the frozen
signature below; tests supply a mock with exactly these members.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol, Sequence, TYPE_CHECKING

from assay.records import Record, RulePayload, RunPayload, SubnetPayload

if TYPE_CHECKING:  # pragma: no cover - typing only
    from .app import AssayTui


class Workspace(Protocol):
    root: str


# Payloads are the domain objects; these aliases only name the frozen facade's
# vocabulary without wrapping a payload in a second class.
Subnet = SubnetPayload
Rule = RulePayload
Run = RunPayload


@dataclass(frozen=True, slots=True)
class ProjectEntry:
    path: str
    kind: str
    sha256: str | None = None


@dataclass(frozen=True, slots=True)
class ProjectEntries:
    root: Path
    entries: tuple[ProjectEntry, ...]


TrustProbe = Callable[[Path], ProjectEntries]


class Session(Protocol):
    """The frozen facade from architecture §3.

    A TUI never reads ``.assay/`` and never constructs a ``Record``.  It asks
    this object for state and for the result of a command.
    """

    workspace: Workspace
    subnet: Subnet | None
    rule: Rule | None
    last_run: Run | None
    records: list[Record]

    def select_subnet(self, netuid: int) -> Subnet: ...

    def select_rule(self, rule_id: str) -> Rule: ...

    def run(self, command: str, **kwargs: object) -> Record: ...

    def resume(self, session_id: str) -> None: ...


CommandHandler = Callable[["AssayTui", str], None]


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """The small TUI-facing slice of the command registry.

    ``handler`` is the TUI action for the fixture; the real registry can pass a
    handler that calls ``Session.run``.  ``allow_args`` is checked before a
    handler runs, so the palette cannot silently turn an argument into a prompt.
    """

    name: str
    summary: str
    handler: CommandHandler
    aliases: tuple[str, ...] = ()
    allow_args: bool = False


CommandProvider = Callable[[], Sequence[CommandSpec]]
