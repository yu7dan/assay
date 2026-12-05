"""The published rule-change log says the scope in words, and never clears a failed read.

These fixtures build a report with an injected fetcher (no network) and check
the markdown, CSV and site payload. The three claims under test:

* the title and the empty state carry "four watched / the other 128 not watched";
* a failed read blocks the empty-state sentence and marks coverage incomplete;
* `archived` is a known state (read-only), not a failure.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_rule_changes as G  # noqa: E402
import rule_changes as R  # noqa: E402


@pytest.fixture()
def registry() -> dict:
    return json.loads((ROOT / "adapters" / "registry.json").read_text(encoding="utf-8"))


def same_as_baseline(adapter: dict) -> R.Fetch:
    source = adapter["source"]
    return R.Fetch(
        state="archived" if source.get("archived") else "ok",
        sha256=adapter["transcribed_from_source_sha256"],
        params=dict(adapter["params"]),
        commit=source.get("commit"),
        checked_at="2026-12-05T00:00:00Z",
        last_success_at="2026-12-05T00:00:00Z",
    )


def build(registry: dict, fetch_one, now="2026-12-05T00:00:00Z") -> dict:
    return R.collect(
        registry, fetch_one,
        suite_version="0.9.51", line_version="1",
        previous=G.previous_from_registry(registry), now=now,
    )


def test_the_title_and_empty_state_carry_the_scope(registry):
    report = build(registry, same_as_baseline)
    text = G.render_markdown(report)
    assert G.TITLE == "Changes in the four reproduced rules"
    assert G.TITLE in text
    assert (
        "No change in the four watched rules since 2026-12-05; "
        "the other 128 subnets are not watched."
    ) in text
    assert "\nNo changes" not in text


def test_a_failed_read_blocks_the_empty_state(registry):
    report = build(registry, lambda a: R.Fetch(state="fetch_failed"))
    text = G.render_markdown(report)
    assert "Coverage incomplete" in text
    assert "No change in the four watched rules" not in text
    assert report["coverage_incomplete"] is True
    assert report["global_clear"] is False
    assert G.site_payload(report)["empty_state"] is None


def test_archived_is_known_and_read_only(registry):
    report = build(registry, same_as_baseline)
    text = G.render_markdown(report)
    assert report["coverage_incomplete"] is False
    assert "`archived` is read-only" in text
    assert "| `subnet_template` | archived" in text


def test_a_source_change_is_a_row_with_no_delta(registry):
    def fetch_one(adapter):
        if adapter["id"] == "sn34_generator_pay":
            return R.Fetch(state="ok", sha256="b" * 64, params=dict(adapter["params"]),
                           commit="c0ffee", checked_at="2026-12-06T00:00:00Z",
                           last_success_at="2026-12-06T00:00:00Z")
        return same_as_baseline(adapter)

    report = build(registry, fetch_one, now="2026-12-06T00:00:00Z")
    assert len(report["entries"]) == 1
    entry = report["entries"][0]
    assert entry["change"]["source_changed"] is True
    assert entry["change"]["params_changed"] is False
    assert entry["rerun"]["comparable"] is False  # adapter was not re-reviewed
    text = G.render_markdown(report)
    assert "source changed; watched params unchanged" in text
    assert "not comparable" in text
    row = next(line for line in text.splitlines() if "`sn34_generator_pay`" in line and "source changed" in line)
    for banned in R.BANNED_WORDS:
        assert banned not in row.lower(), banned


def test_the_csv_columns_are_the_schema_and_both_kinds_appear(registry):
    def fetch_one(adapter):
        if adapter["id"] == "sn34_generator_pay":
            return R.Fetch(state="ok", sha256="b" * 64, params=dict(adapter["params"]),
                           commit="c0ffee", checked_at="2026-12-06T00:00:00Z",
                           last_success_at="2026-12-06T00:00:00Z")
        return same_as_baseline(adapter)

    text = G.render_csv(build(registry, fetch_one))
    header = text.splitlines()[0]
    assert header == ",".join(G.CSV_COLUMNS)
    assert "kind,adapter_id" in header
    kinds = {line.split(",")[0] for line in text.splitlines()[1:]}
    assert kinds == {"status", "change"}


def test_the_site_payload_carries_the_limits(registry):
    payload = G.site_payload(build(registry, same_as_baseline))
    assert payload["title"] == G.TITLE
    assert payload["coverage"]["watched"] == 4
    assert payload["coverage"]["panel"] == 132
    assert "not watched" in payload["empty_state"]
    assert payload["global_clear"] is True
    assert payload["status"] and payload["entries"] == []


def test_the_jsonl_round_trips(registry, tmp_path):
    report = build(registry, same_as_baseline)
    path = tmp_path / "rule-changes.jsonl"
    G.write_jsonl(report, path)
    loaded = G.load_jsonl(path)
    assert loaded["coverage"] == report["coverage"]
    assert loaded["global_clear"] is True
    assert [e["adapter_id"] for e in loaded["status"]] == [e["adapter_id"] for e in report["status"]]


def test_a_second_identical_fetch_is_not_duplicated(registry, tmp_path):
    path = tmp_path / "rule-changes.jsonl"
    report = build(registry, same_as_baseline, now="2026-12-05T00:00:00Z")
    G.write_jsonl(report, path)
    first = G.load_jsonl(path)
    G.write_jsonl(build(registry, same_as_baseline, now="2026-12-05T00:00:00Z"), path)
    second = G.load_jsonl(path)
    assert len(second["status"]) == len(first["status"])
    assert second["entries"] == []


def test_write_advances_the_registry_so_the_change_is_reported_once(registry, tmp_path):
    def fetch_one(adapter):
        if adapter["id"] == "sn34_generator_pay":
            return R.Fetch(state="ok", sha256="b" * 64, params=dict(adapter["params"]),
                           commit="c0ffee", checked_at="2026-12-06T00:00:00Z",
                           last_success_at="2026-12-06T00:00:00Z")
        return same_as_baseline(adapter)

    registry_path = tmp_path / "registry.json"
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    report = build(registry, fetch_one, now="2026-12-06T00:00:00Z")
    G.write_all(
        report,
        jsonl=tmp_path / "rule-changes.jsonl",
        markdown=tmp_path / "CHANGES.md",
        csv_path=tmp_path / "rule-changes.csv",
        site_json=tmp_path / "rule-changes.json",
        registry_path=registry_path,
    )
    advanced = json.loads(registry_path.read_text(encoding="utf-8"))
    sn34 = next(a for a in advanced["adapters"] if a["id"] == "sn34_generator_pay")
    assert sn34["source"]["sha256"] == "b" * 64

    # Diffing the advanced registry against the same source produces no second entry.
    again = R.collect(advanced, fetch_one, suite_version="0.9.51", line_version=None,
                      previous=G.previous_from_registry(advanced), now="2026-12-07T00:00:00Z")
    assert again["entries"] == []


def test_a_bad_site_override_is_an_error_not_a_skip(monkeypatch, tmp_path):
    """A mistyped override must not look like "no site cloned"."""
    monkeypatch.setenv("ASSAY_SITE_JSON", str(tmp_path / "missing" / "rule-changes.json"))
    with pytest.raises(FileNotFoundError):
        G.site_json_path()


def test_check_refuses_a_deleted_site_payload(registry, tmp_path):
    report = build(registry, same_as_baseline)
    jsonl = tmp_path / "rule-changes.jsonl"
    markdown = tmp_path / "CHANGES.md"
    csv_path = tmp_path / "rule-changes.csv"
    site = tmp_path / "rule-changes.json"
    G.write_all(report, jsonl=jsonl, markdown=markdown, csv_path=csv_path,
                site_json=site, registry_path=tmp_path / "registry.json", advance=False)
    site.unlink()
    assert G.check(jsonl=jsonl, markdown=markdown, csv_path=csv_path, site_json=site) == 1


def test_check_skips_when_no_site_is_cloned(registry, tmp_path):
    report = build(registry, same_as_baseline)
    jsonl = tmp_path / "rule-changes.jsonl"
    markdown = tmp_path / "CHANGES.md"
    csv_path = tmp_path / "rule-changes.csv"
    G.write_all(report, jsonl=jsonl, markdown=markdown, csv_path=csv_path,
                site_json=tmp_path / "rule-changes.json",
                registry_path=tmp_path / "registry.json", advance=False)
    assert G.check(jsonl=jsonl, markdown=markdown, csv_path=csv_path, site_json=None) == 0
