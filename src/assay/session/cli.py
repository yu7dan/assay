"""Thin `assay resume` command: inspect a persisted session without the TUI."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from ..records import RunPayload
from .session import Session, SessionError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="assay resume", description="Resume a persisted assay session."
    )
    parser.add_argument("--session", help="session id (default: newest journal)")
    parser.add_argument(
        "--cwd", default=".", help="workspace root (default: current directory)"
    )
    return parser


def _open(root: Path, session_id: str | None) -> Session:
    if session_id is None:
        return Session.reopen(root)
    journal = root / ".assay" / "sessions" / session_id / "events.jsonl"
    if not journal.exists():
        raise SessionError(f"no such session: {session_id}")
    return Session(root, session_id=session_id, journal=True)


def _render(session: Session) -> str:
    state = session.state
    lines = [
        f"session   {session.session_id}",
        f"workspace {session.root}",
    ]
    if state.subnet is None:
        lines.append("subnet    (none)")
    else:
        lines.append(f"subnet    {state.subnet.netuid}  {state.subnet.name}")
    if state.rule is None:
        lines.append("rule      (none)")
    else:
        lines.append(f"rule      {state.rule.rule_id}")
    if state.last_run is None:
        lines.append("last run  (none)")
        return "\n".join(lines) + "\n"
    run: RunPayload = state.last_run
    lines.append(f"last run  {len(run.verdicts)} verdicts  {run.captured_at}")
    for verdict in run.verdicts:
        lines.append(
            f"  {verdict.scenario:<20} {verdict.status:<12} "
            f"{verdict.value}  line {verdict.threshold:.2f}"
        )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = Path(args.cwd).expanduser().resolve()
    try:
        session = _open(root, args.session)
    except SessionError as exc:
        print(f"assay resume: {exc}", file=sys.stderr)
        return 2
    try:
        sys.stdout.write(_render(session))
    finally:
        session.close()
    return 0
