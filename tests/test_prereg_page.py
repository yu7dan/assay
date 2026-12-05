"""The Pre-registered tests page payload lists every claim, including open ones.

The page must not become a highlight reel: a claim with no result is `open` and
still shown, with its decision rule and attestation.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_prereg as G  # noqa: E402


def test_every_claim_is_listed_and_open_before_its_window():
    payload = G.build()
    assert payload["counts"] == {"total": 2, "met": 0, "not_met": 0,
                                 "not_evaluable": 0, "open": 2}
    assert [claim["status"] for claim in payload["claims"]] == ["open", "open"]
    for claim in payload["claims"]:
        assert claim["attestation"]["registration_sha256"]
        assert claim["attestation"]["registration_commit"]
        assert claim["decision_rule"]["not_evaluable"]
        assert claim["result"] is None


def test_the_payload_keeps_the_decision_rule_and_the_window():
    payload = G.build()
    for claim in payload["claims"]:
        assert claim["window"]["from"] and claim["window"]["to"]
        assert claim["metric"] and claim["threshold"] is not None
        assert claim["population"]


def test_check_accepts_the_generated_payload(tmp_path):
    site = tmp_path / "prereg.json"
    site.write_text(G.render(), encoding="utf-8")
    assert G.check(site=site) == 0


def test_check_refuses_a_missing_payload(tmp_path):
    assert G.check(site=tmp_path / "missing.json") == 1
