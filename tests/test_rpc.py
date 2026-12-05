"""NDJSON RPC: one line in, one line out, errors are sentences."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from assay import rpc
from assay.commands import CommandSpec, register
from assay.records import Provenance, Record, SubnetPayload
from assay.session import Session


def _record() -> Record:
    return Record(
        kind="subnet",
        id="subnet-22",
        created_at="2026-01-01T00:00:00Z",
        payload=SubnetPayload(netuid=22, name="DEsearch"),
        provenance=Provenance(),
    )


@pytest.fixture()
def session(tmp_path: Path):
    active = Session.read_only(tmp_path)
    yield active
    active.close()


def _spec(name: str, result):
    def run(_session: Session, _args: dict[str, object]):
        if isinstance(result, Exception):
            raise result
        return result

    register(CommandSpec(name=name, summary="test", run=run))


def test_a_record_request_returns_the_record(session: Session) -> None:
    _spec("demo subnet", _record())
    response = rpc.handle(
        json.dumps({"id": 1, "command": "demo subnet", "args": {}}), session
    )
    assert response["ok"] is True
    assert response["record"]["payload"]["netuid"] == 22
    assert response["record"]["digest"] == _record().digest


def test_an_unknown_command_is_one_sentence(session: Session) -> None:
    response = rpc.handle(
        json.dumps({"id": 2, "command": "no such", "args": {}}), session
    )
    assert response == {
        "id": 2,
        "ok": False,
        "error": {"code": 2, "sentence": "unknown command: no such"},
    }


def test_invalid_json_and_bad_shapes_are_sentences(session: Session) -> None:
    assert rpc.handle("{", session)["error"]["sentence"] == "request is not JSON"
    assert rpc.handle("[]", session)["error"]["sentence"] == "request must be an object"
    assert (
        rpc.handle(json.dumps({"command": 4}), session)["error"]["sentence"]
        == "request.command must be a string"
    )
    assert (
        rpc.handle(json.dumps({"command": "list", "args": {}}), session)["error"][
            "sentence"
        ]
        == "list takes an array of CLI arguments"
    )


def test_a_handler_error_keeps_its_code_and_sentence(session: Session) -> None:
    from assay.errors import AssayError

    _spec("demo bad", AssayError(3, "chain is not reachable"))
    response = rpc.handle(
        json.dumps({"id": 3, "command": "demo bad", "args": {}}), session
    )
    assert response["error"] == {"code": 3, "sentence": "chain is not reachable"}


def test_serve_reads_writes_one_line_each(session: Session) -> None:
    _spec("demo subnet", _record())
    source = io.StringIO(
        json.dumps({"id": 1, "command": "demo subnet", "args": {}}) + "\n"
        + json.dumps({"id": 2, "command": "no such"}) + "\n"
    )
    sink = io.StringIO()
    assert rpc.serve(stdin=source, stdout=sink, session=session) == 0
    lines = [json.loads(line) for line in sink.getvalue().splitlines()]
    assert [line["ok"] for line in lines] == [True, False]


def test_mode_rpc_is_the_entrypoint(monkeypatch: pytest.MonkeyPatch) -> None:
    called = {}

    def fake_serve() -> int:
        called["yes"] = True
        return 0

    monkeypatch.setattr(rpc, "serve", fake_serve)
    from assay.cli import main

    assert main(["--mode", "rpc"]) == 0
    assert called["yes"]


def test_a_legacy_cli_command_runs_and_returns_its_exit(session: Session) -> None:
    response = rpc.handle(
        json.dumps({"id": 4, "command": "list", "args": []}), session
    )
    assert response["ok"] is True
    assert response["exit_code"] == 0
    assert "scenarios" in response["stdout"]


def test_a_handler_returning_none_is_an_error(session: Session) -> None:
    _spec("demo none", None)
    response = rpc.handle(
        json.dumps({"id": 5, "command": "demo none", "args": {}}), session
    )
    assert response["ok"] is False
    assert "did not return a Record" in response["error"]["sentence"]


def test_systemexit_does_not_end_the_serve_loop(session: Session) -> None:
    source = io.StringIO(
        json.dumps({"id": 1, "command": "list", "args": []}) + "\n"
        + json.dumps({"id": 2, "command": "list", "args": ["--bogus"]}) + "\n"
        + json.dumps({"id": 3, "command": "list", "args": []}) + "\n"
    )
    sink = io.StringIO()
    assert rpc.serve(stdin=source, stdout=sink, session=session) == 0
    lines = [json.loads(line) for line in sink.getvalue().splitlines()]
    assert [line["id"] for line in lines] == [1, 2, 3]
    assert lines[0]["ok"] is True
    assert lines[1]["ok"] is False and lines[1]["exit_code"] == 2
    assert lines[2]["ok"] is True


def test_rpc_ext_uses_the_raw_handler(session: Session) -> None:
    response = rpc.handle(
        json.dumps({"id": 6, "command": "ext", "args": ["list"]}), session
    )
    assert response["ok"] is True
    assert response["exit_code"] == 0
