"""The record envelope: typed payloads, strict schema, digest, views."""

from __future__ import annotations

import dataclasses
import json
import typing

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from assay.records import (
    SCHEMA,
    SCHEMA_VERSION,
    BarView,
    DiffRow,
    DiffView,
    FileHash,
    Fingerprint,
    FindingPayload,
    FindingRow,
    GatePayload,
    GateRow,
    LineThreshold,
    Link,
    NoticeView,
    Provenance,
    Record,
    ReportPayload,
    RulePayload,
    RunPayload,
    RunVerdict,
    SourceMeta,
    SourceView,
    SubnetPayload,
    TableColumn,
    TableRow,
    TableView,
    ViewSet,
    dumps,
    loads,
    product_status,
    status_glyph,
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
    detail="scoring.py differs; the full rule was not re-verified",
    former_repo="desearch-ai/subnet-22",
    files_sha256=(
        FileHash(
            path="neurons/validators/weights.py",
            source="a" * 64,
            chain="a" * 64,
            match=True,
        ),
    ),
)
SOURCE = SourceMeta(
    provider="builtin", provider_name="assay", path="adapters/sn22.py", level="builtin"
)


def _record(kind: str) -> Record:
    payloads = {
        "subnet": SubnetPayload(
            netuid=22, name="DEsearch", chain_repo="datura-ai/desearch", status="former"
        ),
        "rule": RulePayload(
            rule_id="sn22_paid_volume",
            netuid=22,
            source_path="neurons/validators/weights.py",
            source_commit="dfc0af5a",
            adapter_sha256="a" * 64,
        ),
        "run": RunPayload(
            rule_id="sn22_paid_volume",
            verdicts=(
                RunVerdict("weight_copying", "THROUGH", 0.512, 0.40, "one hotkey"),
                RunVerdict("stale_replay", "HELD", 0.05, 0.05),
            ),
            seed=0,
            sigma=0.12,
            default_line=0.40,
            captured_at="2026-01-01T00:00:00Z",
        ),
        "finding": FindingPayload(
            rule_id="sn22_paid_volume",
            headline="one of seven assertions does not hold",
            rows=(FindingRow("weight_copying", "0.512", "THROUGH"),),
        ),
        "gate": GatePayload(
            base_run="base",
            head_run="head",
            rows=(GateRow("weight_copying", "HELD", "THROUGH", True, False, False, False),),
            failed=True,
            comparable=True,
            fingerprint=Fingerprint(
                assay_version="0.9.52",
                seed=0,
                sigma=0.12,
                rule_commit="c" * 40,
                base_ref="main",
                head_ref="feat",
                base_adapter_sha256="a" * 64,
                head_adapter_sha256="b" * 64,
                base_commit="d" * 40,
                head_commit="e" * 40,
                scenarios=("weight_copying", "stale_replay"),
                lines=(
                    LineThreshold("weight_copying", 0.40),
                    LineThreshold("stale_replay", 0.05),
                ),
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
    assert record.schema_version == SCHEMA_VERSION
    assert loads(dumps(record)) == record


@pytest.mark.parametrize("kind", ["subnet", "rule", "run", "finding", "gate", "report"])
def test_every_kind_passes_the_published_schema(kind: str) -> None:
    Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(
        to_dict(_record(kind))
    )


def test_schema_binds_kind_to_payload() -> None:
    data = to_dict(_record("run"))
    data["payload"] = to_dict(_record("subnet"))["payload"]
    errors = list(Draft202012Validator(SCHEMA).iter_errors(data))
    assert errors, "kind:run with a subnet payload must not validate"


def test_schema_refuses_unknown_fields() -> None:
    data = to_dict(_record("run"))
    data["payload"]["extra"] = 1
    assert list(Draft202012Validator(SCHEMA).iter_errors(data))


def test_schema_refuses_engine_vocabulary() -> None:
    data = to_dict(_record("run"))
    data["payload"]["verdicts"][0]["status"] = "PASS"
    assert list(Draft202012Validator(SCHEMA).iter_errors(data))


def test_schema_refuses_a_non_rfc3339_time() -> None:
    data = to_dict(_record("run"))
    data["created_at"] = "yesterday"
    assert list(Draft202012Validator(SCHEMA).iter_errors(data))


def test_loader_refuses_unknown_fields() -> None:
    data = to_dict(_record("run"))
    data["extra"] = 1
    with pytest.raises(ValueError, match="unknown record fields"):
        loads(json.dumps(data))

    data = to_dict(_record("run"))
    data["payload"]["extra"] = 1
    with pytest.raises(ValueError, match="unknown fields for RunPayload"):
        loads(json.dumps(data))


def test_loader_refuses_a_tampered_digest() -> None:
    data = to_dict(_record("run"))
    data["payload"]["seed"] = 1
    with pytest.raises(ValueError, match="digest does not match"):
        loads(json.dumps(data))


def test_digest_changes_with_content_and_is_canonical() -> None:
    first = _record("run")
    second = _record("run")
    assert first.digest == second.digest
    changed = dataclasses.replace(
        first,
        payload=dataclasses.replace(first.payload, seed=1),  # type: ignore[arg-type]
        digest="",
    )
    assert changed.digest != first.digest
    assert loads(dumps(changed)).digest == changed.digest


def test_payload_is_a_typed_union_not_a_dict() -> None:
    hints = typing.get_type_hints(Record)
    assert hints["payload"] is not dict
    assert dict not in typing.get_args(hints["payload"])


def test_kind_and_payload_must_agree_in_python() -> None:
    with pytest.raises(ValueError, match="needs SubnetPayload"):
        Record(
            kind="subnet",
            id="x",
            created_at="2026-01-01T00:00:00Z",
            payload=ReportPayload(records=(), formats=(), generated_at="2026-01-01T00:00:00Z"),
            provenance=PROV,
        )


def test_an_unknown_kind_is_refused_on_decode() -> None:
    data = to_dict(_record("run"))
    data["kind"] = "mystery"
    with pytest.raises(ValueError, match="unknown record kind"):
        loads(json.dumps(data))


def test_bad_enums_are_refused_at_construction() -> None:
    with pytest.raises(ValueError, match="run.verdict.status"):
        RunVerdict("weight_copying", "PASS", 0.5, 0.4)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="provenance.status"):
        Provenance(status="unknown")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="source.level"):
        SourceMeta(provider="builtin", provider_name="assay", level="native")  # type: ignore[arg-type]


def test_product_vocabulary_is_mapped_once() -> None:
    assert product_status("PASS") == "HELD"
    assert product_status("FAIL") == "THROUGH"
    assert product_status("INVALID") == "NOT MODELLED"
    assert status_glyph("THROUGH") == "✗"


def test_run_keeps_a_line_per_row_and_a_starting_line() -> None:
    payload = _record("run").payload
    assert isinstance(payload, RunPayload)
    assert payload.default_line == 0.40
    assert [verdict.threshold for verdict in payload.verdicts] == [0.40, 0.05]


def test_a_view_set_holds_the_four_zones_at_once() -> None:
    views = (
        TableView(
            id="rows",
            title="Scenarios",
            columns=(TableColumn("scenario", "Scenario"), TableColumn("value", "Measured", "right")),
            rows=(TableRow(("weight_copying", "0.512"), status="THROUGH"),),
        ),
        SourceView(
            id="source",
            title="weights.py",
            path="neurons/validators/weights.py",
            language="python",
            commit="dfc0af5a",
            start=50,
            end=51,
            lines=("share = volume / total", "weight = perc * share"),
            highlight=51,
            sha256="a" * 64,
        ),
        BarView(
            id="line",
            title="Reference line",
            label="weight_copying",
            value=0.512,
            threshold=0.40,
            status="THROUGH",
        ),
        DiffView(
            id="diff",
            title="Base vs head",
            rows=(DiffRow("weight_copying", "HELD", "THROUGH", "new_through"),),
        ),
        NoticeView(
            id="notice",
            title="Former SN22",
            level="warn",
            text="chain renamed to datura-ai/desearch",
            actions=(Link("Open chain repo", "https://github.com/datura-ai/desearch"),),
        ),
    )
    viewset = ViewSet(views=views)
    assert [view.id for view in viewset.views] == ["rows", "source", "line", "diff", "notice"]
    assert viewset.views[0].rows[0].glyph == "✗"  # type: ignore[union-attr]
    assert viewset.views[1].lines[1] == "weight = perc * share"  # type: ignore[union-attr]


def test_view_set_refuses_duplicate_ids_and_a_bad_window() -> None:
    notice = NoticeView(id="notice", title="Notice", level="info", text="hi")
    with pytest.raises(ValueError, match="unique"):
        ViewSet(views=(notice, notice))
    with pytest.raises(ValueError, match="source lines"):
        SourceView(
            id="source",
            title="x",
            path="x.py",
            language="python",
            commit=None,
            start=1,
            end=2,
            lines=("one",),
        )


def test_records_are_frozen() -> None:
    record = _record("run")
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.id = "other"  # type: ignore[misc]


def test_json_is_canonical() -> None:
    text = dumps(_record("run"))
    assert text == dumps(loads(text))
    assert '": ' not in text and '", "' not in text


def test_an_empty_hash_is_not_a_hash() -> None:
    with pytest.raises(ValueError, match="sha256 hex digest"):
        Provenance(adapter_sha256="")
    with pytest.raises(ValueError, match="sha256 hex digest"):
        FileHash(path="x.py", source="", chain="a" * 64, match=False)
    with pytest.raises(ValueError, match="sha256 hex digest"):
        Fingerprint(
            assay_version="0.9.52",
            seed=0,
            sigma=0.12,
            rule_commit=None,
            base_ref=None,
            head_ref=None,
            base_adapter_sha256="",
            head_adapter_sha256="b" * 64,
            base_commit=None,
            head_commit=None,
            scenarios=(),
            lines=(),
            population="synthetic",
            command="assay gate",
        )


def test_from_dict_does_not_coerce_types() -> None:
    data = to_dict(_record("run"))
    data["id"] = 123
    with pytest.raises(ValueError, match="id must be a string"):
        loads(json.dumps(data))


def test_a_calendar_impossible_time_is_refused() -> None:
    with pytest.raises(ValueError, match="not a real date"):
        Provenance(checked_at="2026-99-99T00:00:00Z")
    with pytest.raises(ValueError, match="not a real date"):
        Record(
            kind="run",
            id="r",
            created_at="2026-99-99T00:00:00Z",
            payload=_record("run").payload,
            provenance=PROV,
        )


def test_notice_level_and_column_align_are_checked_at_runtime() -> None:
    with pytest.raises(ValueError, match="notice level"):
        NoticeView(id="n", title="x", level="fatal", text="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="column align"):
        TableColumn("a", "A", align="center")  # type: ignore[arg-type]


def test_a_view_cannot_invent_its_own_glyph() -> None:
    with pytest.raises(ValueError, match="glyph must be"):
        TableRow(("x",), status="THROUGH", glyph="✓")
    with pytest.raises(ValueError, match="glyph must be"):
        BarView(
            id="b",
            title="Bar",
            label="x",
            value=0.5,
            threshold=0.4,
            status="THROUGH",
            glyph="✓",
        )
    with pytest.raises(ValueError, match="without a status"):
        TableRow(("x",), glyph="✓")


def test_file_hash_match_must_agree_with_the_hashes() -> None:
    with pytest.raises(ValueError, match="match must agree"):
        FileHash(path="x.py", source="a" * 64, chain="b" * 64, match=True)


def test_gate_rows_must_match_their_base_and_head() -> None:
    with pytest.raises(ValueError, match="flags do not match"):
        GateRow("weight_copying", "HELD", "THROUGH", False, False, False, False)
    with pytest.raises(ValueError, match="flags do not match"):
        GateRow("weight_copying", "THROUGH", "NOT MODELLED", False, False, False, False)


def test_gate_comparable_and_failed_are_not_free_flags() -> None:
    row = GateRow("weight_copying", "HELD", "THROUGH", True, False, False, False)
    payload = _record("gate").payload
    assert isinstance(payload, GatePayload)
    with pytest.raises(ValueError, match="comparable"):
        GatePayload("base", "head", (row,), failed=False, comparable=False, fingerprint=payload.fingerprint)
    with pytest.raises(ValueError, match="failed must be"):
        GatePayload("base", "head", (row,), failed=False, comparable=True, fingerprint=payload.fingerprint)


def test_fingerprint_scenarios_and_lines_must_agree() -> None:
    payload = _record("gate").payload
    assert isinstance(payload, GatePayload)
    fp = payload.fingerprint
    with pytest.raises(ValueError, match="same set"):
        Fingerprint(
            assay_version=fp.assay_version,
            seed=fp.seed,
            sigma=fp.sigma,
            rule_commit=fp.rule_commit,
            base_ref=fp.base_ref,
            head_ref=fp.head_ref,
            base_adapter_sha256=fp.base_adapter_sha256,
            head_adapter_sha256=fp.head_adapter_sha256,
            base_commit=fp.base_commit,
            head_commit=fp.head_commit,
            scenarios=fp.scenarios,
            lines=fp.lines[:1],
            population=fp.population,
            command=fp.command,
        )


def test_a_loaded_record_must_already_carry_a_real_digest() -> None:
    data = to_dict(_record("run"))
    data["digest"] = ""
    with pytest.raises(ValueError, match="digest must be a sha256 hex digest"):
        loads(json.dumps(data))


def test_fingerprint_scenarios_must_not_repeat() -> None:
    payload = _record("gate").payload
    assert isinstance(payload, GatePayload)
    fp = payload.fingerprint
    with pytest.raises(ValueError, match="must not repeat"):
        Fingerprint(
            assay_version=fp.assay_version,
            seed=fp.seed,
            sigma=fp.sigma,
            rule_commit=fp.rule_commit,
            base_ref=fp.base_ref,
            head_ref=fp.head_ref,
            base_adapter_sha256=fp.base_adapter_sha256,
            head_adapter_sha256=fp.head_adapter_sha256,
            base_commit=fp.base_commit,
            head_commit=fp.head_commit,
            scenarios=("weight_copying", "weight_copying"),
            lines=(LineThreshold("weight_copying", 0.40),),
            population=fp.population,
            command=fp.command,
        )


def test_a_diff_row_can_show_not_run() -> None:
    row = DiffRow("weight_copying", "NOT RUN", "THROUGH", "new_through")
    assert row.base == "NOT RUN"
    assert status_glyph(row.base) == "·"
    assert status_glyph("SKIP") == "–"
