"""NDJSON RPC: one JSON request per line, one JSON response per line.

The same registry the CLI and SDK use; the record is the response payload, and
a failure is `{code, sentence}` rather than a traceback.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path
from typing import Any, TextIO

from .commands import registry
from .errors import AssayError
from .records import Record, to_dict
from .session import Session, SessionError


def _error(request_id: Any, code: int, sentence: str) -> dict[str, Any]:
    return {"id": request_id, "ok": False, "error": {"code": code, "sentence": sentence}}


def handle(line: str, session: Session) -> dict[str, Any]:
    try:
        request = json.loads(line)
    except json.JSONDecodeError:
        return _error(None, 2, "request is not JSON")
    if not isinstance(request, dict):
        return _error(None, 2, "request must be an object")
    request_id = request.get("id")
    name = request.get("command")
    args = request.get("args", {})
    if not isinstance(name, str) or not name:
        return _error(request_id, 2, "request.command must be a string")
    spec = registry.get(name)
    if spec is None:
        return _error(request_id, 2, f"unknown command: {name}")
    try:
        if spec.run is not None:
            if not isinstance(args, dict):
                return _error(request_id, 2, f"{name} takes an object of arguments")
            record = spec.run(session, args)
            if not isinstance(record, Record):
                return _error(request_id, 2, f"{name} did not return a Record")
            return {"id": request_id, "ok": True, "record": to_dict(record)}
        if spec.handler is not None or spec.raw_handler is not None:
            if not isinstance(args, list):
                return _error(
                    request_id, 2, f"{name} takes an array of CLI arguments"
                )
            out, err = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = spec.execute([str(item) for item in args])
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 2
                return {
                    "id": request_id,
                    "ok": False,
                    "exit_code": code,
                    "stdout": out.getvalue(),
                    "stderr": err.getvalue(),
                }
            return {
                "id": request_id,
                "ok": code in (0, 1),
                "exit_code": code,
                "stdout": out.getvalue(),
                "stderr": err.getvalue(),
            }
        return _error(request_id, 2, f"{name} is not wired to a handler")
    except registry.UnknownCommand:
        return _error(request_id, 2, f"unknown command: {name}")
    except AssayError as exc:
        return _error(request_id, exc.code, exc.sentence)
    except SessionError as exc:
        return _error(request_id, 2, exc.sentence)
    except Exception as exc:  # noqa: BLE001 - the edge turns it into a sentence
        return _error(request_id, 2, f"{type(exc).__name__}: {exc}")


def serve(
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    session: Session | None = None,
) -> int:
    source = stdin or sys.stdin
    sink = stdout or sys.stdout
    active = session or Session.read_only(Path.cwd())
    try:
        for line in source:
            if not line.strip():
                continue
            sink.write(json.dumps(handle(line, active), sort_keys=True) + "\n")
            sink.flush()
    finally:
        active.close()
    return 0


__all__ = ["handle", "serve"]
