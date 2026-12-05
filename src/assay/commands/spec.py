"""One command entry: name, summary, and the callable that produces a Record."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Mapping, Sequence

from ..records import Record

if TYPE_CHECKING:
    from ..session import Session

Run = Callable[["Session", Mapping[str, object]], Record]


@dataclass(frozen=True, slots=True)
class CommandSpec:
    name: str
    summary: str
    run: Run | None = None
    aliases: tuple[str, ...] = ()
    #: Journal-owning commands pass a Session; read-only ones do not need one.
    needs_session: bool = False
    hidden: bool = False
    #: Legacy CLI command: the same argparse subparser, the existing cmd_*.
    parser: argparse.ArgumentParser | None = None
    handler: Callable[[argparse.Namespace], int] | None = None
    #: A record-producing adapter for the same command (Session/SDK/RPC).
    record_run: Run | None = None
    allow_args: bool = True

    def execute(self, argv: Sequence[str]) -> int:
        if self.parser is None or self.handler is None:
            raise RuntimeError(f"{self.name} has no CLI parser/handler")
        return self.handler(self.parser.parse_args(list(argv)))


__all__ = ["CommandSpec", "Run"]
