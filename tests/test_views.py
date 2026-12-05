"""The pure Record -> ViewSet mapping is the TUI/share seam."""

from __future__ import annotations

from assay.records import (
    Fingerprint,
    GatePayload,
    GateRow,
    LineThreshold,
    NoticeView,
    Provenance,
    ReportPayload,
    RunPayload,
    SourceMeta,
)
from assay.views import views_for
from tests.tui_support import MockSession

PROV = Provenance(repo="desearch-ai/subnet-22", status="renamed")
SOURCE = SourceMeta(provider="builtin", provider_name="assay")


def test_run_record_becomes_table_bar_and_not_modelled_notice() -> None:
    record = MockSession().run("rule test")
    views = views_for(record)
    table = next(view for view in views.views if view.__class__.__name__ == "TableView")
    bar = next(view for view in views.views if view.__class__.__name__ == "BarView")
    notice = next(view for view in views.views if isinstance(view, NoticeView))
    assert len(table.rows) == 7  # type: ignore[union-attr]
    assert table.rows[4].status == "THROUGH"  # type: ignore[union-attr]
    assert table.rows[4].glyph == "✗"  # type: ignore[union-attr]
    assert table.rows[2].status == "NOT MODELLED"  # type: ignore[union-attr]
    assert bar.value == 0.422  # type: ignore[union-attr]
    assert "weight_copying" in notice.text


def test_gate_record_becomes_diff() -> None:
    fingerprint = Fingerprint(
        assay_version="0.9.52",
        seed=0,
        sigma=0.12,
        rule_commit=None,
        base_ref=None,
        head_ref=None,
        base_adapter_sha256="a" * 64,
        head_adapter_sha256="b" * 64,
        base_commit=None,
        head_commit=None,
        scenarios=("sybil_farm",),
        lines=(LineThreshold("sybil_farm", 0.40),),
        population="synthetic",
        command="assay gate",
    )
    record = __import__("assay.records", fromlist=["Record"]).Record(
        kind="gate",
        id="gate-1",
        created_at="2026-12-05T00:00:00Z",
        payload=GatePayload(
            base_run="base",
            head_run="head",
            rows=(GateRow("sybil_farm", "HELD", "THROUGH", True, False, False, False),),
            failed=True,
            comparable=True,
            fingerprint=fingerprint,
        ),
        provenance=PROV,
        source=SOURCE,
    )
    views = views_for(record)
    diff = next(view for view in views.views if view.__class__.__name__ == "DiffView")
    assert diff.rows[0].change == "new_through"  # type: ignore[union-attr]
    assert any(isinstance(view, NoticeView) and "new THROUGH" in view.text for view in views.views)


def test_report_record_becomes_notice() -> None:
    record = __import__("assay.records", fromlist=["Record"]).Record(
        kind="report",
        id="report-1",
        created_at="2026-12-05T00:00:00Z",
        payload=ReportPayload(records=("a", "b"), formats=("html", "json"), generated_at="2026-12-05T00:00:00Z"),
        provenance=PROV,
        source=SOURCE,
    )
    views = views_for(record)
    assert isinstance(views.views[0], NoticeView)
    assert "2 records" in views.views[0].text


def test_views_module_does_not_import_textual() -> None:
    import ast
    from pathlib import Path

    tree = ast.parse(Path("src/assay/views.py").read_text(encoding="utf-8"))
    modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            modules.append(node.module or "")
    assert not any(name.startswith(("textual", "jinja")) for name in modules), modules


def test_run_views_with_line_updates_only_selected_row() -> None:
    record = MockSession().run("rule test")
    payload = record.payload
    before = views_for(record)
    after = __import__("assay.views", fromlist=["run_views"]).run_views(
        payload, line=0.43, selected="sybil_farm"  # type: ignore[arg-type]
    )
    table_before = next(view for view in before.views if view.__class__.__name__ == "TableView")
    table_after = next(view for view in after.views if view.__class__.__name__ == "TableView")
    assert table_before.rows[4].status == "THROUGH"  # type: ignore[union-attr]
    assert table_after.rows[4].status == "HELD"  # type: ignore[union-attr]
    assert table_after.rows[4].cells[1] == table_before.rows[4].cells[1]  # type: ignore[union-attr]
    assert [row.status for row in table_after.rows[:4]] == [row.status for row in table_before.rows[:4]]  # type: ignore[union-attr]
    assert table_after.rows[2].status == "NOT MODELLED"  # type: ignore[union-attr]
    bar = next(view for view in after.views if view.__class__.__name__ == "BarView")
    assert bar.threshold == 0.43  # type: ignore[union-attr]
    assert bar.status == "HELD"  # type: ignore[union-attr]


def test_source_view_reads_the_rule_file_or_raises(tmp_path) -> None:
    from assay.records import RulePayload
    from assay.views import source_view

    path = tmp_path / "rule.py"
    path.write_text("line one\nline two\ndef score(x):\n    return x\nline five\nline six\nline seven\n", encoding="utf-8")
    rule = RulePayload(
        rule_id="sn-tmp",
        netuid=22,
        source_path="rule.py",
        source_commit="abc123",
        adapter_sha256="a" * 64,
    )
    view = source_view(rule, tmp_path)
    assert view.start == 1
    assert view.end == 7
    assert view.highlight == 3
    assert view.lines[2] == "def score(x):"
    assert len(view.sha256 or "") == 64
    with __import__("pytest").raises(ValueError, match="cannot read source"):
        source_view(rule, tmp_path / "missing")


def test_gate_with_not_run_is_rendered_without_inventing_a_status() -> None:
    from assay.records import GatePayload, GateRow, Record
    from assay.views import views_for as make_views

    record = Record(
        kind="gate",
        id="gate-not-run",
        created_at="2026-12-05T00:00:00Z",
        payload=GatePayload(
            base_run="base",
            head_run="head",
            rows=(
                GateRow("lazy_miner", "NOT RUN", "THROUGH", False, False, False, False),
                GateRow("sybil_farm", "HELD", "THROUGH", True, False, False, False),
            ),
            failed=False,
            comparable=False,
            fingerprint=Fingerprint(
                assay_version="0.9.52",
                seed=0,
                sigma=0.12,
                rule_commit=None,
                base_ref=None,
                head_ref=None,
                base_adapter_sha256="a" * 64,
                head_adapter_sha256="b" * 64,
                base_commit=None,
                head_commit=None,
                scenarios=("lazy_miner", "sybil_farm"),
                lines=(LineThreshold("lazy_miner", 0.05), LineThreshold("sybil_farm", 0.40)),
                population="synthetic",
                command="assay gate",
            ),
        ),
        provenance=PROV,
        source=SOURCE,
    )
    views = make_views(record)
    diff = next(view for view in views.views if view.__class__.__name__ == "DiffView")
    assert [row.scenario for row in diff.rows] == ["lazy_miner", "sybil_farm"]  # type: ignore[union-attr]
    assert diff.rows[0].base == "NOT RUN"  # type: ignore[union-attr]
    notice = next(view for view in views.views if isinstance(view, NoticeView))
    assert "not run: lazy_miner" in notice.text


def test_selected_not_modelled_does_not_move_the_bar() -> None:
    from assay.views import run_views

    payload = MockSession().run("rule test").payload
    views = run_views(payload, line=0.43, selected="weight_copying")  # type: ignore[arg-type]
    table = next(view for view in views.views if view.__class__.__name__ == "TableView")
    bar = next(view for view in views.views if view.__class__.__name__ == "BarView")
    assert table.rows[2].status == "NOT MODELLED"  # type: ignore[union-attr]
    assert table.rows[4].status == "THROUGH"  # type: ignore[union-attr]
    assert bar.threshold == 0.25  # type: ignore[union-attr]
    assert bar.status == "NOT MODELLED"  # type: ignore[union-attr]
