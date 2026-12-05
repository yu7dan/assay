"""The provenance page is generated, and its hashes are of the files it names.

Two failures matter here: a reader downloads a page whose adapter hash is stale,
and a registry row no longer matches the adapter bytes. The first is caught by
the page-equality check; the second by the generator refusing before it writes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_adapters as G  # noqa: E402 — a tool, not a package


def test_the_committed_page_is_what_the_registry_and_bytes_produce():
    payload = G.load_registry()
    assert G.PAGE.read_text(encoding="utf-8") == G.render(payload)


def test_the_page_names_every_registry_field_a_reader_needs():
    payload = G.load_registry()
    page = G.PAGE.read_text(encoding="utf-8")
    for adapter in payload["adapters"]:
        assert adapter["id"] in page
        assert adapter["adapter"] in page
        assert adapter["adapter_sha256"] in page
        assert adapter["source"]["commit"] in page
        assert adapter["reviewed_at"] in page
        if adapter["netuid"] is not None:
            assert f"| {adapter['netuid']} |" in page
    assert "| netuid | adapter | sha256 | source commit | reviewed_at |" in page


def _payload(adapter_path: str, digest: str) -> dict:
    return {
        "schema_version": "rulechanges/1",
        "coverage": {"watched": 1, "panel": 132, "as_of": "2026-12-05"},
        "adapters": [
            {
                "id": "fixture",
                "netuid": 1,
                "adapter": adapter_path,
                "adapter_sha256": digest,
                "reviewed_at": "2026-12-05T00:00:00Z",
                "source": {"commit": "a" * 40},
            }
        ],
    }


def test_a_changed_adapter_is_refused_before_a_page_is_written(tmp_path):
    (tmp_path / "fixture.py").write_text("score = 1\n", encoding="utf-8")
    with pytest.raises(G.AdapterDrift) as refused:
        G.render(_payload("fixture.py", "0" * 64), root=tmp_path)
    assert "registry says" in str(refused.value)


def test_a_missing_adapter_is_refused(tmp_path):
    with pytest.raises(G.AdapterDrift) as refused:
        G.render(_payload("missing.py", "0" * 64), root=tmp_path)
    assert "missing adapter" in str(refused.value)


def test_check_fails_when_the_page_no_longer_matches(tmp_path, monkeypatch, capsys):
    stale = tmp_path / "ADAPTERS.md"
    stale.write_text("stale\n", encoding="utf-8")
    monkeypatch.setattr(G, "PAGE", stale)

    assert G.main(["--check"]) == 1
    assert "out of date" in capsys.readouterr().err


def test_check_passes_for_the_committed_page(capsys):
    assert G.main(["--check"]) == 0
    assert "matches adapters/registry.json" in capsys.readouterr().out
