"""The record envelope: typed payloads, strict round-trip, one schema."""

from __future__ import annotations

import dataclasses
import typing

import pytest

from assay.records import (
    SCHEMA,
    Fingerprint,
    FindingPayload,
    FindingRow,
    GatePayload,
    GateRow,
    Provenance,
    Record,
    ReportPayload,
    RulePayload,
    RunPayload,
    RunVerdict,
    SourceMeta,
    SubnetPayload,
    dumps,
    loads,
    to_dict,
)

PROV = Provenance(
    repo="desearch-ai/subnet-22",
    commit="dfc0af5a",
    adapter_sha256="a" * 64,
    chain_repo="datura-ai/desearch",
    chain_commit="b" * 40,
    status="drifted",
    checked_at="2026-01-01T00:00:00Z",
)
SOURCE = SourceMeta(
    provider="builtin", provider_name="assay", path="adapters/sn22.py", level="native"
)


def _record(kind: str):
    payloads = {
        "subnet": SubnetPayload(netuid=22, name="DEsearch", chain_repo="datura-ai/desearch"),
        "rule": RulePayload(
            rule_id="sn22_paid_volume",
            netuid=22,
            source_path="neurons/validators/weights.py",
            source_commit="dfc0af5a",
            adapter_sha256="a" * 64,
        ),
        "run": RunPayload(
            rule_id="sn22_paid_volume",
            verdicts=(RunVerdict("weight_copying", "FAIL", 0.512, 0.40, "one hotkey"),),
            seed=0,
            sigma=0.12,
            line=0.40,
            captured_at="2026-01-01T00:00:00Z",
        ),
        "finding": FindingPayload(
            rule_id="sn22_paid_volume",
            headline="one of seven assertions does not hold",
            rows=(FindingRow("weight_copying", "0.512", "FAIL"),),
        ),
        "gate": GatePayload(
            base_run="base",
            head_run="head",
            rows=(GateRow("weight_copying", "PASS", "FAIL", True, False, False, False),),
            failed=True,
            fingerprint=Fingerprint(
                assay_version="0.9.52",
                seed=0,
                sigma=0.12,
                rule_commit="c" * 40,
                base_ref="main",
                head_ref="feat",
                base_adapter_sha256="a" * 64,
                head_adapter_sha256="b" * 64,
                scenarios=("weight_copying",),
                population="synthetic",
                command="assay gate",
            ),
        ),
        "report": ReportPayload(
            records=("r1", "r2"), formats=("html", "json"), generated_at="2026-01-01T00:00:00Z"
        ),
    }
    return Record(
        kind=kind,  # type: ignore[arg-type]
        id=f"{kind}-1",
        created_at="2026-01-01T00:00:00Z",
        payload=payloads[kind],
        provenance=PROV,
        source=SOURCE,
    )


@pytest.mark.parametrize("kind", ["subnet", "rule", "run", "finding", "gate", "report"])
def test_every_kind_round_trips(kind: str) -> None:
    record = _record(kind)
    assert loads(dumps(record)) == record


def test_kind_and_payload_must_agree() -> None:
    with pytest.raises(ValueError, match="needs SubnetPayload"):
        Record(
            kind="subnet",
            id="x",
            created_at="now",
            payload=ReportPayload(records=(), formats=(), generated_at="now"),
            provenance=PROV,
        )


def test_an_unknown_kind_is_refused_on_decode() -> None:
    data = to_dict(_record("run"))
    data["kind"] = "mystery"
    with pytest.raises(ValueError, match="unknown record kind"):
        loads(__import__("json").dumps(data))


def test_payload_is_a_typed_union_not_a_dict() -> None:
    hints = typing.get_type_hints(Record)
    assert hints["payload"] is not dict
    assert dict not in typing.get_args(hints["payload"])


def test_the_schema_publishes_one_payload_per_kind() -> None:
    assert len(SCHEMA["properties"]["kind"]["enum"]) == 6
    refs = [entry["$ref"].rsplit("/", 1)[-1] for entry in SCHEMA["properties"]["payload"]["oneOf"]]
    assert refs == SCHEMA["properties"]["kind"]["enum"]


def test_records_are_frozen() -> None:
    record = _record("run")
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.id = "other"  # type: ignore[misc]


def test_json_is_canonical() -> None:
    text = dumps(_record("run"))
    assert text == dumps(loads(text))
    assert '": ' not in text and '", "' not in text
