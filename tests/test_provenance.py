"""The registry's source repo is reconciled with the chain's github_repo.

A finding may describe a repository the subnet no longer points at (SN34 was
BitMind, the chain now says Yugos). Drift is allowed only when the registry
records it with `provenance.status` and a matching `chain_repo`; an undocumented
drift exits non-zero.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import provenance_check as P  # noqa: E402


def registry(*adapters: dict) -> dict:
    return {"adapters": list(adapters)}


def adapter(netuid, repo, provenance=None):
    entry = {"id": f"sn{netuid}", "netuid": netuid, "source": {"repo": repo}}
    if provenance:
        entry["provenance"] = provenance
    return entry


def health(**repos) -> dict:
    return {int(n[2:]): {"netuid": int(n[2:]), "github_repo": url} for n, url in repos.items()}


def test_repo_of_normalises_urls_and_owner_name():
    assert P.repo_of("https://github.com/Desearch-ai/subnet-22") == "desearch-ai/subnet-22"
    assert P.repo_of("git@github.com:BitMind-AI/yugos.git") == "bitmind-ai/yugos"
    assert P.repo_of("datura-ai/desearch") == "datura-ai/desearch"


def test_a_matching_repo_is_not_drift():
    documented, undocumented = P.reconcile(
        registry(adapter(22, "desearch-ai/subnet-22")),
        health(sn22="https://github.com/desearch-ai/subnet-22"),
    )
    assert documented == [] and undocumented == []


def test_a_documented_rename_passes():
    documented, undocumented = P.reconcile(
        registry(adapter(22, "desearch-ai/subnet-22", {"status": "renamed", "former_repo": "desearch-ai/subnet-22", "chain_repo": "https://github.com/datura-ai/desearch"})),
        health(sn22="https://github.com/datura-ai/desearch"),
    )
    assert documented and documented[0]["status"] == "renamed"
    assert undocumented == []


def test_undocumented_drift_is_an_error():
    documented, undocumented = P.reconcile(
        registry(adapter(22, "desearch-ai/subnet-22")),
        health(sn22="https://github.com/datura-ai/desearch"),
    )
    assert documented == []
    assert undocumented and undocumented[0]["reason"] == "undocumented drift"


def test_a_missing_health_row_is_an_error():
    _documented, undocumented = P.reconcile(registry(adapter(44, "score-technologies/score-vision")), {})
    assert undocumented and undocumented[0]["reason"] == "no health row"


def test_a_reader_without_github_repo_is_an_error():
    _documented, undocumented = P.reconcile(
        registry(adapter(44, "score-technologies/score-vision")),
        {44: {"netuid": 44}},
    )
    assert undocumented and "github_repo" in undocumented[0]["reason"]
