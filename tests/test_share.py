"""The share page is generated, so it can be checked instead of trusted.

The page this covers is the site's `/scoring-rule-test/sn22`. It is the first
surface a stranger reads, and the failure mode that matters is not a typo: it is
a page that says `0.422` beside a run that measured something else, or a page
that renders a subnet's name as markup.

The record and the views are `assay.records` types — this test also holds that
share adds no second envelope: what it reads is a `record/1` record with its
digest checked, and a `view/1` set with strict decoding.

The properties:

* the committed page file and HTML are what the generator produces from today's
  adapter — `make share-check` fails instead of a reader finding out;
* every number in the run table is the record's own, and the record's verdicts
  are the run's own, at the console's precision — there is no block that a
  fresh `make share-check` cannot rebuild;
* a `<script>` in any string a record or a view can carry comes out as text;
* a scheme that is not on the whitelist is refused when the page is decoded;
* the record's id cannot choose where `assay share` writes.
"""

from __future__ import annotations

import dataclasses
import io
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from assay import cli, records
from assay.records import (
    BarView,
    DiffRow,
    DiffView,
    FindingPayload,
    FindingRow,
    GatePayload,
    GateRow,
    Link,
    NoticeView,
    Provenance,
    Record,
    RunPayload,
    SourceView,
    TableColumn,
    TableRow,
    TableView,
    ViewSet,
)
from assay.share import (
    Bundle,
    Page,
    ShareError,
    bundle_to_text,
    decode,
    environment,
    load,
    page,
    render,
    render_fragment,
    render_page,
    safe_url,
    view_to_obj,
    views_to_obj,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_share as G  # noqa: E402 — a script, imported for its record/views

RECORD = ROOT / "share" / "records" / "sn22-scoring-rule-test.json"
PAGE = ROOT / "share" / "sn22-scoring-rule-test.html"
TEMPLATES = ROOT / "src" / "assay" / "share" / "templates"


def base() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def run_json() -> dict:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["run", G.ADAPTER, "-f", "json", "--suggest", "--no-color"])
    return json.loads(buffer.getvalue())


# ---------------------------------------------------------------------------
# the generated files
# ---------------------------------------------------------------------------


def test_the_committed_files_are_what_the_tree_produces():
    """The whole snapshot property, in one line: regenerate and compare bytes."""
    assert PAGE.is_file(), "share/sn22-scoring-rule-test.html is missing — run `make share`"
    assert RECORD.is_file(), "share/records/sn22-scoring-rule-test.json is missing"
    for path, text in G.generate().items():
        assert path.read_text(encoding="utf-8") == text, f"{path.relative_to(ROOT)} is stale"


def test_the_page_file_is_a_record_and_its_views():
    """No second envelope: `record/1` plus the view set, both decoded strictly."""
    obj = base()
    assert set(obj) == {"record", "views"}
    assert obj["record"]["schema_version"] == records.SCHEMA_VERSION
    assert obj["record"]["kind"] == "run"
    assert obj["views"]["version"] == records.VIEW_VERSION
    assert [view["type"] for view in obj["views"]["views"]] == [
        "bar",
        "table",
        "notice",
        "notice",
        "source",
        "notice",
        "notice",
        "notice",
    ]
    # Decoding recomputes and checks the digest; a mutated record cannot pass.
    assert load(RECORD).record.digest == obj["record"]["digest"]


def test_the_first_page_has_the_captured_shape():
    """Headline, bar, seven rows, the source, provenance — and nothing unmeasured."""
    text = PAGE.read_text(encoding="utf-8")
    assert "0.422 vs 0.40 → THROUGH" in text
    assert "1 operator, 8 hotkeys" in text
    assert "measured <b>0.422</b>" in text
    assert "line <b>0.40</b>" in text
    assert text.count("<tr>") == 1 + 7  # one table: header + seven rows
    assert "The pinned source" in text
    # The reviewer's blocker: no number on the page needs a file we do not have.
    assert "candidate" not in text.lower()
    assert "0.211" not in text
    assert "42b26b7f" not in text
    assert "adapter sha256 375f4e5f4bad8a4362bba001aac97aaf90f5d537bc2c5b5e82b75746603d4e39" in text
    assert "captured 2026-12-05" in text
    assert "record sn22-scoring-rule-test" in text
    assert (
        text.index('class="share-h1"')
        < text.index('class="share-bar"')
        < text.index('class="share-table"')
        < text.index('class="share-prov"')
    )


def test_the_record_is_the_run_the_command_produces_now():
    """The record's verdicts are the run's, field for field."""
    payload = load(RECORD).record.payload
    assert isinstance(payload, RunPayload)
    report = run_json()
    assert payload.rule_id == G.RULE_ID
    assert payload.seed == report["run"]["seed"]
    assert payload.sigma == report["run"]["sigma"]
    assert len(payload.verdicts) == len(report["verdicts"]) == 7
    for ours, theirs in zip(payload.verdicts, report["verdicts"]):
        assert ours.scenario == theirs["scenario"]
        assert ours.value == theirs["value"]
        assert ours.threshold == theirs["threshold"]
        assert ours.status == records.product_status(theirs["status"])
        assert ours.detail == theirs["detail"]


def test_every_number_in_the_run_table_is_one_of_the_record_s():
    text = PAGE.read_text(encoding="utf-8")
    payload = load(RECORD).record.payload
    assert isinstance(payload, RunPayload)
    expected = {f"{v.value:.3f}" for v in payload.verdicts} | {
        f"{v.threshold:.2f}" for v in payload.verdicts
    }
    cells = re.findall(r'<td class="share-mono share-right">([^<]+)</td>', text)
    assert len(cells) == 14  # measured and line, seven rows
    assert set(cells) <= expected


def test_the_headline_is_not_typed_it_is_the_bar():
    bundle = load(RECORD)
    text = render(bundle.views, record=bundle.record)
    report = run_json()
    sybil = next(v for v in report["verdicts"] if v["scenario"] == "sybil_farm")
    assert f"{sybil['value']:.3f} vs {sybil['threshold']:.2f} → THROUGH" in text


def test_the_page_loads_nothing_from_the_network():
    text = PAGE.read_text(encoding="utf-8")
    assert "<script" not in text
    assert "<link" not in text
    assert "<img" not in text
    assert "src=" not in text


def test_the_page_file_round_trips_through_the_cli_name():
    bundle = load(RECORD)
    again = decode(bundle_to_text(bundle))
    assert again.record.digest == bundle.record.digest
    assert views_to_obj(again.views) == views_to_obj(bundle.views)
    assert render(again.views, record=again.record) == render(bundle.views, record=bundle.record)


# ---------------------------------------------------------------------------
# escaping
# ---------------------------------------------------------------------------

ATTACK = "<script>alert(1)</script>"

#: Field names whose values are closed vocabularies, hashes, timestamps or ids.
#: Everything else that is a string is free text and must be replaced.
_KEEP = frozenset(
    {
        "id",
        "kind",
        "schema_version",
        "version",
        "status",
        "level",
        "base",
        "head",
        "change",
        "align",
        "language",
        "sha256",
        "glyph",
        "provider",
        "digest",
        "created_at",
        "checked_at",
        "captured_at",
        "generated_at",
        "adapter_sha256",
        "source",
        "chain",
    }
)


def _attack(value: object, field: str = "") -> object:
    """Replace every free string in a value tree, recursively.

    Dataclasses are rebuilt with `dataclasses.replace`, so nested fields — a
    column label, a row cell, a notice action, a verdict's scenario — are
    reached by the same walk. Closed vocabularies, hashes and timestamps are
    left alone: replacing them would fail validation before anything rendered,
    which would make this test pass for the wrong reason.
    """
    if isinstance(value, str):
        return value if not value or field in _KEEP else ATTACK
    if isinstance(value, tuple):
        return tuple(_attack(item, field) for item in value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.replace(
            value,
            **{
                entry.name: _attack(getattr(value, entry.name), entry.name)
                for entry in dataclasses.fields(value)
            },
        )
    return value


def _hostile_record(record: Record) -> Record:
    """Attack the record; `digest` is recomputed, so it is left out of the walk."""
    return Record(
        kind=record.kind,
        id=record.id,
        created_at=record.created_at,
        payload=_attack(record.payload),  # type: ignore[arg-type]
        provenance=_attack(record.provenance),  # type: ignore[arg-type]
        source=_attack(record.source) if record.source is not None else None,  # type: ignore[arg-type]
        digest="",
    )


def _hostile_bundle(bundle: Bundle | None = None) -> Bundle:
    bundle = bundle if bundle is not None else load(RECORD)
    return Bundle(
        record=_hostile_record(bundle.record),
        views=ViewSet(views=tuple(_attack(view) for view in bundle.views.views)),  # type: ignore[arg-type]
    )


def test_the_hostile_walker_reaches_every_nested_field():
    """The fixture the escaping test trusts: every free string is really replaced."""
    hostile = _hostile_bundle()
    record = hostile.record
    payload = record.payload
    assert isinstance(payload, RunPayload)
    assert payload.rule_id == ATTACK
    assert payload.verdicts[0].scenario == ATTACK
    assert payload.verdicts[0].detail == ATTACK
    assert any(verdict.suggestion == ATTACK for verdict in payload.verdicts)
    assert record.provenance.repo == ATTACK
    assert record.provenance.chain_repo == ATTACK
    assert record.provenance.former_repo == ATTACK
    assert record.provenance.detail == ATTACK
    assert record.source is not None
    assert record.source.provider_name == ATTACK
    assert record.source.path == ATTACK

    table = next(view for view in hostile.views.views if isinstance(view, TableView))
    assert table.title == ATTACK
    assert table.columns[0].label == ATTACK
    assert table.columns[0].key == ATTACK
    assert table.columns[1].key == ATTACK
    assert _attack(TableColumn("k", "l", format="mono")).format == ATTACK  # type: ignore[union-attr]
    assert table.rows[0].cells[0] == ATTACK
    assert table.rows[0].cells[2] == ATTACK

    linked = TableRow(cells=("a",), links=(Link("label", "https://example.test/"),))
    assert _attack(linked).links[0].label == ATTACK  # type: ignore[union-attr]

    notice = next(view for view in hostile.views.views if isinstance(view, NoticeView) and view.actions)
    assert notice.title == ATTACK
    assert notice.text == ATTACK
    assert notice.actions[0].label == ATTACK

    source = next(view for view in hostile.views.views if isinstance(view, SourceView))
    assert source.path == ATTACK
    assert source.title == ATTACK
    assert source.lines[0] == ATTACK
    assert source.lines[-1] == ATTACK

    bar = next(view for view in hostile.views.views if isinstance(view, BarView))
    assert bar.title == ATTACK
    assert bar.label == ATTACK

    # The real page has no diff; the vocabulary still has to be covered.
    diff = DiffView(
        id="diff",
        title="What moved",
        rows=(DiffRow("sybil_farm", "HELD", "THROUGH", "new_through"),),
    )
    assert _attack(diff).rows[0].scenario == ATTACK  # type: ignore[union-attr]


def test_a_script_in_any_field_is_text_not_markup():
    hostile = _hostile_bundle()
    text = render(hostile.views, record=hostile.record)
    assert "<script" not in text
    assert "</script>" not in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text
    # Every replaced field that reaches the page did so escaped. The count is
    # the page's own: a field silently dropped would lower it.
    assert text.count("&lt;script&gt;alert(1)") >= 60


def test_a_hostile_page_with_every_view_type_still_escapes():
    """One page, five view types, every free string attacked."""
    hostile = _hostile_bundle()
    views = ViewSet(
        views=(
            _attack(
                BarView(
                    id="bar",
                    title="Reference line",
                    label="sybil_farm",
                    value=0.421875,
                    threshold=0.4,
                    domain=(0.0, 0.6),
                    status="THROUGH",
                )
            ),
            _attack(
                TableView(
                    id="table",
                    title="Rows",
                    columns=(TableColumn("a", "A"), TableColumn("b", "B", align="right")),
                    rows=(TableRow(("one", "two"), status="HELD"),),
                )
            ),
            _attack(
                SourceView(
                    id="source",
                    title="Pinned",
                    path="x.py",
                    language="python",
                    commit="abc",
                    start=1,
                    end=1,
                    lines=("one",),
                    highlight=1,
                )
            ),
            _attack(
                DiffView(
                    id="diff",
                    title="What moved",
                    rows=(DiffRow("sybil_farm", "HELD", "THROUGH", "new_through"),),
                )
            ),
            _attack(
                NoticeView(
                    id="notice",
                    title="A notice",
                    level="warn",
                    text="a body",
                    actions=(Link("a link", "https://example.test/"),),
                )
            ),
        )
    )
    text = render(views, record=hostile.record)
    assert "<script" not in text
    assert text.count("&lt;script&gt;alert(1)") >= 14


def test_a_quote_in_a_field_cannot_break_out_of_an_attribute():
    bundle = load(RECORD)
    views = tuple(
        dataclasses.replace(view, title='x" onmouseover="alert(1)')
        for view in bundle.views.views
    )
    text = render(ViewSet(views=views), record=bundle.record)
    assert 'onmouseover="alert(1)' not in text
    assert "&#34; onmouseover=&#34;alert(1)" in text


def test_no_template_asks_for_safe_markup():
    # `|safe_url` is a narrowing filter, not an exemption; `|safe` would be.
    for path in TEMPLATES.glob("*.html"):
        assert not re.search(r"\|\s*safe(?!_)", path.read_text(encoding="utf-8")), path.name


def test_the_environment_autoescapes_every_template():
    assert environment().autoescape is True


# ---------------------------------------------------------------------------
# URLs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(1)",
        "mailto:someone@example.test",
        "JavaScript:alert(1)",
        " javascript:alert(document.domain)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "file:///etc/passwd",
        "//evil.test/x",
        "\\\\evil.test/x",
        "https://ok.test/?a=1&#106;",
        "https://ok.test/\x00/x",
        "",
    ],
)
def test_a_url_off_the_whitelist_is_refused(href: str):
    with pytest.raises(ShareError):
        safe_url(href)


@pytest.mark.parametrize(
    "href",
    [
        "https://github.com/desearch-ai/subnet-22/blob/x/weights.py#L50",
        "http://example.test/",
        "/owner",
        "#pinned-source",
        "./docs/check.md",
        "docs/check.md",
    ],
)
def test_a_url_on_the_whitelist_passes(href: str):
    assert safe_url(href) == href


def test_a_bad_url_in_a_page_is_refused_when_it_is_decoded():
    obj = base()
    notice = next(view for view in obj["views"]["views"] if view["type"] == "notice")
    notice["actions"] = [{"label": "x", "href": "javascript:alert(1)"}]
    with pytest.raises(ShareError, match="not allowed"):
        decode(json.dumps(obj))


# ---------------------------------------------------------------------------
# the command
# ---------------------------------------------------------------------------


def test_share_writes_share_slash_record_id_dot_html(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["share", str(RECORD)]) == 0
    written = tmp_path / "share" / "sn22-scoring-rule-test.html"
    assert written.read_text(encoding="utf-8") == PAGE.read_text(encoding="utf-8")


def test_share_out_and_fragment(tmp_path):
    out = tmp_path / "nested" / "page.html"
    assert cli.main(["share", str(RECORD), "--out", str(out), "--fragment"]) == 0
    text = out.read_text(encoding="utf-8")
    assert "<!doctype" not in text.lower()
    assert "<html" not in text
    assert "<style>" in text
    assert "0.422 vs 0.40 → THROUGH" in text


def test_a_bare_record_is_projected_by_the_shared_views_for(tmp_path):
    """Share does not project records itself: it asks `assay.views.views_for`."""
    bundle = load(RECORD)
    path = tmp_path / "bare.json"
    path.write_text(records.dumps(bundle.record), encoding="utf-8")
    assert cli.main(["share", str(path), "--out", str(tmp_path / "bare.html")]) == 0
    text = (tmp_path / "bare.html").read_text(encoding="utf-8")
    assert "0.422" in text and "0.40" in text
    # The projection produces the table and the bar; the editorial blocks are
    # the page file's, so a bare record does not grow them.
    assert "The pinned source" not in text
    assert "What the rule pays" not in text


def test_share_refuses_a_record_it_cannot_believe(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text('{"kind": "run"}', encoding="utf-8")
    assert cli.main(["share", str(bad)]) == 2
    assert "page" in capsys.readouterr().err


def test_share_refuses_a_file_that_is_not_there(tmp_path, capsys):
    assert cli.main(["share", str(tmp_path / "nope.json")]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_load_accepts_a_string_path():
    """The docstring's example passes a str; `read_text` needs a Path."""
    assert load(str(RECORD)).record.id == "sn22-scoring-rule-test"


def test_share_refuses_a_file_that_is_not_utf8(tmp_path, capsys):
    path = tmp_path / "bin.json"
    path.write_bytes(b'{"views": "\xff\xfe"}')
    assert cli.main(["share", str(path)]) == 2
    assert "not UTF-8" in capsys.readouterr().err


def test_a_record_id_cannot_choose_a_directory_outside_share(tmp_path, monkeypatch):
    bundle = load(RECORD)
    record = dataclasses.replace(bundle.record, id="../../../escaped", digest="")
    victim = tmp_path / "records" / "record.json"
    victim.parent.mkdir()
    victim.write_text(bundle_to_text(Bundle(record=record, views=bundle.views)), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert cli.main(["share", str(victim)]) == 0
    written = list((work / "share").glob("*.html"))
    assert [path.name for path in written] == ["escaped.html"]
    assert not (tmp_path / "escaped.html").exists()


# ---------------------------------------------------------------------------
# the shared projection — the same source the TUI will read
# ---------------------------------------------------------------------------


def test_a_run_projects_to_seven_rows_with_their_own_lines():
    viewset = load(RECORD).views
    table = next(view for view in viewset.views if isinstance(view, TableView))
    assert isinstance(table, TableView)
    assert len(table.rows) == 7
    assert [row.status for row in table.rows] == [
        "HELD",
        "HELD",
        "NOT MODELLED",
        "HELD",
        "THROUGH",
        "HELD",
        "HELD",
    ]
    assert table.rows[4].cells[1:3] == ("0.422", "0.40")
    assert table.rows[4].glyph == "✗"


def test_the_page_carries_the_shared_projection_unchanged():
    """One Record, one ViewSet: the page may add blocks, never edit the shared ones."""
    from assay.views import views_for

    record = load(RECORD).record
    shared = views_for(record)
    page = G.build_views(record)
    shared_ids = {view.id for view in shared.views}
    core = tuple(view for view in page.views if view.id in shared_ids)
    assert {view.id for view in core} == shared_ids
    assert sorted(core, key=lambda view: view.id) == sorted(
        shared.views, key=lambda view: view.id
    )
    # Spelled out for the two views that carry the numbers, so a future change
    # to `views_for` has to move this test with it.
    table = next(view for view in core if isinstance(view, TableView))
    bar = next(view for view in core if isinstance(view, BarView))
    payload = record.payload
    assert isinstance(payload, RunPayload)
    sybil = next(verdict for verdict in payload.verdicts if verdict.scenario == bar.title)
    assert (bar.value, bar.threshold, bar.status) == (
        sybil.value,
        sybil.threshold,
        sybil.status,
    )
    assert table.rows[4].cells[1:3] == (f"{sybil.value:.3f}", f"{sybil.threshold:.2f}")
    # And the page renders those values, not a second copy of them.
    text = render(page, record=record)
    assert f"measured <b>{sybil.value:.3f}</b>" in text


def test_the_page_header_is_derived_from_the_views():
    bundle = load(RECORD)
    composed = page(bundle.views, record=bundle.record)
    bar = next(view for view in bundle.views.views if isinstance(view, BarView))
    assert composed.headline == f"{bar.value:.3f} vs {bar.threshold:.2f} → {bar.status}"
    assert composed.eyebrow == "Scoring-rule test · sn22-paid-volume"
    # A caller may override any of the three; nothing else changes.
    assert page(bundle.views, eyebrow="x", headline="y", lede="z").eyebrow == "x"


def test_other_view_sets_render_without_a_record_to_explain_them():
    finding = Record(
        kind="finding",
        id="f",
        created_at="2026-12-06T00:00:00Z",
        payload=FindingPayload(
            rule_id="sn22-paid-volume",
            headline="one of seven assertions does not hold",
            rows=(FindingRow("weight_copying", "0.000", "NOT MODELLED"),),
        ),
        provenance=Provenance(),
    )
    finding_views = ViewSet(
        views=(
            TableView(
                id="rows",
                title="one of seven assertions does not hold",
                columns=(TableColumn("label", "what was asked"),),
                rows=(TableRow(("weight_copying",), status="NOT MODELLED"),),
            ),
        )
    )
    text = render(finding_views, record=finding)
    assert "Finding · sn22-paid-volume" in text
    assert "one of seven assertions does not hold" in text

    gate = Record(
        kind="gate",
        id="g",
        created_at="2026-12-06T00:00:00Z",
        payload=GatePayload(
            base_run="abc123",
            head_run="def456",
            rows=(
                GateRow("sybil_farm", "HELD", "THROUGH", True, False, False, False),
                GateRow("lazy_miner", "HELD", "HELD", False, False, False, False),
            ),
            failed=True,
            comparable=True,
            fingerprint=records.Fingerprint(
                assay_version="0.9.52",
                seed=0,
                sigma=0.12,
                rule_commit=None,
                base_ref="abc123",
                head_ref="def456",
                base_adapter_sha256="a" * 64,
                head_adapter_sha256="b" * 64,
                base_commit=None,
                head_commit=None,
                scenarios=("sybil_farm", "lazy_miner"),
                lines=(
                    records.LineThreshold("sybil_farm", 0.40),
                    records.LineThreshold("lazy_miner", 0.05),
                ),
                population="scripted",
                command="assay gate",
            ),
        ),
        provenance=Provenance(status="ok"),
    )
    gate_views = ViewSet(
        views=(
            DiffView(
                id="diff",
                title="What moved",
                rows=(DiffRow("sybil_farm", "HELD", "THROUGH", "new_through"),),
            ),
            NoticeView(id="gate", title="a new THROUGH", level="error", text="gate failed"),
        )
    )
    text = render(gate_views, record=gate)
    assert "a new THROUGH" in text
    assert "Gate · abc123 → def456" in text


def test_each_view_type_renders_its_own_fields():
    """The vocabulary is the contract; a Page built from it must draw every word."""
    composed = Page(
        record=load(RECORD).record,
        views=ViewSet(
            views=(
                BarView(
                    id="bar",
                    title="Reference line",
                    label="sybil_farm",
                    value=0.421875,
                    threshold=0.4,
                    domain=(0.0, 0.6),
                    status="THROUGH",
                ),
                TableView(
                    id="table",
                    title="Rows",
                    columns=(TableColumn("a", "A"), TableColumn("b", "B", align="right")),
                    rows=(TableRow(("one", "two"), status="HELD"),),
                ),
                SourceView(
                    id="source",
                    title="Pinned",
                    path="x.py",
                    language="python",
                    commit="abc",
                    start=1,
                    end=2,
                    lines=("one", "two"),
                    highlight=2,
                ),
                DiffView(
                    id="diff",
                    title="What moved",
                    rows=(DiffRow("sybil_farm", "HELD", "THROUGH", "new_through"),),
                ),
                NoticeView(
                    id="notice",
                    title="A notice",
                    level="warn",
                    text="a body",
                    actions=(Link("a link", "https://example.test/"),),
                ),
            )
        ),
        eyebrow="eyebrow",
        headline="headline",
        lede="lede",
    )
    text = render_page(composed)
    assert "measured <b>0.422</b>" in text
    assert "line <b>0.40</b>" in text
    assert '<th scope="col" class="share-right">B</th>' in text
    assert "✓ HELD" in text
    assert 'class="share-code-line is-hl">two' in text
    assert "sybil_farm: HELD &rarr; THROUGH (new through)" in text
    assert 'href="https://example.test/"' in text


# ---------------------------------------------------------------------------
# the page file refuses what would make a page quietly wrong
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda o: o["views"]["views"][0].update(widht=1), "unknown field"),
        (lambda o: o["views"]["views"][0].update(type="histogram"), "not one of"),
        (lambda o: o["views"]["views"][1].update(rows=[{"cells": ["a"]}]), "one cell per column"),
        (lambda o: o["views"].update(version="view/9"), "this build reads"),
        (lambda o: o.update(extra=1), "unknown field"),
        (lambda o: o["record"].update(digest="0" * 64), "digest"),
    ],
)
def test_a_page_that_would_render_wrong_is_refused(mutate, message):
    obj = base()
    mutate(obj)
    with pytest.raises(ShareError, match=message):
        decode(json.dumps(obj))


def test_a_table_row_cannot_carry_a_status_without_its_glyph():
    with pytest.raises(ValueError, match="glyph"):
        TableRow(("a",), status="HELD", glyph="?")


def test_view_encoding_is_exactly_the_dataclass():
    view = NoticeView(id="n", title="t", level="info", text="x")
    assert view_to_obj(view) == {"type": "notice", "id": "n", "title": "t", "level": "info", "text": "x", "actions": []}


def test_render_without_a_record_needs_no_record_fields():
    """The provenance band is optional; StrictUndefined must not reach into it."""
    bundle = load(RECORD)
    text = render(bundle.views)
    assert "0.422 vs 0.40 → THROUGH" in text
    assert "adapter sha256" not in text
    assert "record sn22-scoring-rule-test" not in text
    assert "<footer" in text


def test_a_fragment_without_a_record_does_not_need_one():
    """`fragment.html` must not dereference `page.record` when there is none."""
    bundle = load(RECORD)
    fragment = render_fragment(bundle.views)
    assert "<!doctype" not in fragment.lower()
    assert "<html" not in fragment
    assert "0.422 vs 0.40 → THROUGH" in fragment
    assert "data-record" not in fragment
    assert "<footer" in fragment


def test_the_pay_notice_numbers_follow_the_record():
    """A hard-coded "8 hotkeys / 0.422" would keep the old sentence if the run moved."""
    record = load(RECORD).record
    payload = record.payload
    assert isinstance(payload, RunPayload)
    changed = tuple(
        dataclasses.replace(verdict, value=0.435, detail=verdict.detail.replace("0.422", "0.435"))
        if verdict.scenario == "sybil_farm"
        else verdict
        for verdict in payload.verdicts
    )
    moved = Record(
        kind="run",
        id=record.id,
        created_at=record.created_at,
        payload=dataclasses.replace(payload, verdicts=changed),
        provenance=record.provenance,
        source=record.source,
        digest="",
    )
    views = G.build_views(moved)
    notice = next(
        view
        for view in views.views
        if isinstance(view, NoticeView) and view.title == "What the rule pays"
    )
    sybil = next(verdict for verdict in changed if verdict.scenario == "sybil_farm")
    hotkeys = re.search(r"(\d+) hotkeys", sybil.detail)
    assert hotkeys is not None
    assert f"{hotkeys.group(1)} hotkeys reaches 0.435×" in notice.text
    assert "0.422" not in notice.text


def test_a_fragment_is_a_piece_of_the_document():
    bundle = load(RECORD)
    fragment = render_fragment(bundle.views, record=bundle.record)
    document = render(bundle.views, record=bundle.record)
    inner = document.split("<main", 1)[1].split(">", 1)[1].rsplit("</main>", 1)[0]
    body = fragment.split(
        '<div class="share share-main" data-record="sn22-scoring-rule-test">', 1
    )[1].rsplit("</div>", 1)[0]
    assert body.strip() == inner.strip()


def test_the_readme_says_what_the_package_requires():
    """The share renderer made this package depend on Jinja2; the claim moved too."""
    # Read with a regex, not `tomllib`: the compat job runs this file on 3.10.
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    block = re.search(r"^dependencies = \[(.*?)\]", pyproject, re.MULTILINE | re.DOTALL)
    assert block is not None, "pyproject.toml has no dependencies list"
    requirements = re.findall(r'"([^"]+)"', block.group(1))
    assert requirements, "the list this test guards would be empty"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "zero —" not in readme
    for requirement in requirements:
        name = re.split(r"[<>=!\[ ;]", requirement, maxsplit=1)[0]
        assert name in readme.lower(), f"{name} is a runtime dependency and the README omits it"
