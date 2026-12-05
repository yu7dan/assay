"""Pre-registration means the claim was fixed before its outcome window closed.

These fixtures mutate a copy of the committed files; no network, no live dates.
They hold the three ways this page could become a retrospective forecast:
registration after the window opened, a claim edited after its hash was
attested, and a result that is not `met` / `not_met` / `not_evaluable`.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pre_registration as P  # noqa: E402


@pytest.fixture()
def claims() -> dict:
    return json.loads((ROOT / "prereg" / "claims.json").read_text(encoding="utf-8"))


@pytest.fixture()
def attestations() -> dict:
    return json.loads((ROOT / "prereg" / "attestations.json").read_text(encoding="utf-8"))


@pytest.fixture()
def registry() -> dict:
    return json.loads((ROOT / "adapters" / "registry.json").read_text(encoding="utf-8"))


def test_the_committed_files_validate(claims, attestations, registry):
    P.validate_claims(claims)
    P.validate_attestations(claims, attestations)
    P.validate_results(json.loads((ROOT / "prereg" / "results.json").read_text()), claims, registry=registry)


def test_editing_a_claim_after_registration_breaks_the_attestation(claims, attestations):
    claims["claims"][0]["threshold"] += 1
    with pytest.raises(P.PreRegistrationError, match="registration_sha256"):
        P.validate_attestations(claims, attestations)


def test_a_claim_registered_after_the_window_opened_is_not_pre_registered(claims):
    claims["claims"][0]["registered_at"] = "2026-12-06T00:00:01Z"
    with pytest.raises(P.PreRegistrationError, match="not a pre-registration"):
        P.validate_claims(claims)


def test_a_banned_word_in_a_claim_is_refused(claims):
    claims["claims"][0]["claim"] += " This is a forecast of returns."
    with pytest.raises(P.PreRegistrationError, match="banned word"):
        P.validate_claims(claims)


def test_a_revision_needs_a_date_reason_and_the_old_value(claims):
    claims["claims"][0]["revised"].append({"at": "2026-12-06T00:00:00Z", "old": "57"})
    with pytest.raises(P.PreRegistrationError, match="reason"):
        P.validate_claims(claims)


def test_a_dataset_hash_that_does_not_match_the_file_is_refused(claims):
    claims["claims"][0]["source"]["files"][0]["sha256"] = "0" * 64
    with pytest.raises(P.PreRegistrationError, match="sha256"):
        P.validate_claims(claims)


def test_a_rule_changes_claim_must_bind_the_current_adapter_and_commit(claims):
    claims["claims"][1]["source"]["adapters"][0]["source_commit"] = "0" * 40
    with pytest.raises(P.PreRegistrationError, match="source_commit"):
        P.validate_claims(claims)


def test_a_result_before_the_window_closed_is_refused(claims, registry):
    result = {"id": "paid-set-churn-2027-01-05", "evaluated_at": "2026-12-20T00:00:00Z",
              "verdict": "met", "reason": "read early", "data": "x"}
    with pytest.raises(P.PreRegistrationError, match="before the window"):
        P.validate_results({"schema_version": "prereg/1", "results": [result]}, claims, registry=registry)


def test_an_unknown_verdict_is_refused(claims, registry):
    result = {"id": "paid-set-churn-2027-01-05", "evaluated_at": "2027-02-01T00:00:00Z",
              "verdict": "predicted", "reason": "x", "data": "x"}
    with pytest.raises(P.PreRegistrationError, match="verdict"):
        P.validate_results({"schema_version": "prereg/1", "results": [result]}, claims, registry=registry)


def test_a_second_result_for_one_claim_is_refused(claims, registry):
    result = {"id": "paid-set-churn-2027-01-05", "evaluated_at": "2027-02-01T00:00:00Z",
              "verdict": "met", "reason": "x", "data": "x"}
    with pytest.raises(P.PreRegistrationError, match="second result"):
        P.validate_results({"schema_version": "prereg/1", "results": [result, result]}, claims, registry=registry)


def test_an_adapter_that_changed_forces_not_evaluable(claims, registry):
    claims = copy.deepcopy(claims)
    registry = copy.deepcopy(registry)
    target = claims["claims"][1]["source"]["adapters"][0]["id"]
    for adapter in registry["adapters"]:
        if adapter["id"] == target:
            adapter["adapter_sha256"] = "0" * 64
    result = {"id": claims["claims"][1]["id"], "evaluated_at": "2027-02-01T00:00:00Z",
              "verdict": "met", "reason": "x", "data": "x"}
    with pytest.raises(P.PreRegistrationError, match="not_evaluable"):
        P.validate_results({"schema_version": "prereg/1", "results": [result]}, claims, registry=registry)


def test_canonical_excludes_the_hash_and_the_revision_history(claims):
    claim = claims["claims"][0]
    a = P.canonical(claim)
    claim2 = copy.deepcopy(claim)
    claim2["revised"].append({"at": "2026-12-06T00:00:00Z", "reason": "x", "old": "57"})
    claim2["registration_sha256"] = "0" * 64
    assert P.canonical(claim2) == a
    claim2["threshold"] += 1
    assert P.canonical(claim2) != a


def test_attestation_commit_must_contain_the_claims_file(claims, attestations):
    for entry in attestations["attestations"].values():
        entry["registration_commit"] = "c88afb5b3d253f6b66f2da7cca8b18b6e8ae2cf5"
    with pytest.raises(P.PreRegistrationError, match="does not contain"):
        P.validate_attestations(claims, attestations)


def test_a_moved_source_commit_forces_not_evaluable(claims, registry):
    claims = copy.deepcopy(claims)
    registry = copy.deepcopy(registry)
    target = claims["claims"][1]["source"]["adapters"][0]["id"]
    for adapter in registry["adapters"]:
        if adapter["id"] == target:
            adapter["source"]["commit"] = "0" * 40
    result = {"id": claims["claims"][1]["id"], "evaluated_at": "2027-02-01T00:00:00Z",
              "verdict": "met", "reason": "x", "data": "x"}
    with pytest.raises(P.PreRegistrationError, match="moved"):
        P.validate_results({"schema_version": "prereg/1", "results": [result]}, claims, registry=registry)
