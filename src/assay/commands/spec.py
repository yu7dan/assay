"""One command entry: name, summary, and the callable that produces a Record."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Mapping

from ..records import Record

if TYPE_CHECKING:
    from ..session import Session

Run = Callable[["Session", Mapping[str, object]], Record]


@dataclass(frozen=True, slots=True)
class CommandSpec:
    name: str
    summary: str
    run: Run
    aliases: tuple[str, ...] = ()
    #: Journal-owning commands pass a Session; read-only ones do not need one.
    needs_session: bool = False
    hidden: bool = False


__all__ = ["CommandSpec", "Run"]
