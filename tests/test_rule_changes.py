"""The rule-change log fails closed: a failed read is never "no change".

These are the red-light fixtures for `rulechanges/1`, written before the page.
They use an injected fetcher — no CI job touches GitHub — and they hold the
claims the log is allowed to make:

* it watches four reproduced rules, not the network;
* a source that could not be read is *not checked*, never unchanged;
* an adapter not verified against the source is not comparable.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rule_changes as R  # noqa: E402

REGISTRY_PATH = ROOT / "adapters" / "registry.json"


@pytest.fixture()
def registry() -> dict:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def ok(sha="a" * 64, params=None, commit="c0ffee") -> R.Fetch:
    return R.Fetch(state="ok", sha256=sha, params=params or {"p": 1}, commit=commit,
                   checked_at="2026-12-05T00:00:00Z", last_success_at="2026-12-05T00:00:00Z")


def adapter(registry: dict, index: int = 0) -> dict:
    return copy.deepcopy(registry["adapters"][index])


# --- registry and coverage ---------------------------------------------------


def test_the_registry_is_the_four_watched_rules_and_says_so(registry):
    R.validate_registry(registry)
    assert registry["coverage"]["watched"] == 4
    assert registry["coverage"]["panel"] == 132
    assert registry["coverage"]["list"] == [a["id"] for a in registry["adapters"]]
    assert "not watched" in registry["disclaimer"]
    for entry in registry["adapters"]:
        assert entry["transcribed_from_source_sha256"], entry["id"]


@pytest.mark.parametrize("missing", ["coverage", "disclaimer", "line_owner"])
def test_a_registry_without_its_limits_does_not_validate(registry, missing):
    broken = copy.deepcopy(registry)
    del broken[missing]
    with pytest.raises(ValueError, match=missing):
        R.validate_registry(broken)


def test_the_watched_set_cannot_be_presented_as_the_panel(registry):
    broken = copy.deepcopy(registry)
    broken["coverage"]["panel"] = broken["coverage"]["watched"]
    with pytest.raises(ValueError, match="panel"):
        R.validate_registry(broken)


def test_watched_must_match_the_list_and_the_adapters(registry):
    broken = copy.deepcopy(registry)
    broken["coverage"]["watched"] = 3
    with pytest.raises(ValueError):
        R.validate_registry(broken)


def test_the_list_must_name_the_adapters_in_order(registry):
    broken = copy.deepcopy(registry)
    broken["coverage"]["list"] = list(reversed(broken["coverage"]["list"]))
    with pytest.raises(ValueError, match="coverage.list"):
        R.validate_registry(broken)


# --- the state machine -------------------------------------------------------


@pytest.mark.parametrize("state", R.STATES)
def test_every_state_is_representable(state):
    sha = "a" * 64 if state == "ok" else None
    assert R.Fetch(state=state, sha256=sha).state == state


@pytest.mark.parametrize("sha", [None, ""])
def test_an_ok_read_without_a_hash_is_not_a_read(sha):
    with pytest.raises(ValueError, match="sha256"):
        R.Fetch(state="ok", sha256=sha)


def test_an_unknown_state_is_a_programming_error():
    with pytest.raises(ValueError, match="unknown source state"):
        R.Fetch(state="looks_fine")


@pytest.mark.parametrize(
    "status,kwargs,expected",
    [
        (200, {}, "ok"),
        (204, {}, "ok"),
        (404, {}, "deleted"),
        (401, {}, "private"),
        (403, {}, "private"),
        (429, {}, "rate_limited"),
        (500, {}, "fetch_failed"),
        (503, {}, "fetch_failed"),
        (None, {"archived": True}, "archived"),
        (None, {"moved": True}, "moved"),
        (None, {"default_branch_changed": True}, "default_branch_changed"),
    ],
)
def test_http_outcomes_map_to_states(status, kwargs, expected):
    assert R.classify_http(status, **kwargs) == expected


# --- failure is never "no change" -------------------------------------------


@pytest.mark.parametrize("state", [s for s in R.STATES if s != "ok"])
def test_a_failed_read_is_a_status_event_and_validates(registry, state):
    event = R.status_event(adapter(registry), R.Fetch(state=state), registry)
    R.validate_entry(event)
    assert event["source"]["state"] == state
    if state == "archived":
        assert event["message"].startswith("archived: read-only")
    else:
        assert "not a statement that the rule is unchanged" in event["message"]
    for key in ("url", "repo", "ref"):
        assert key in event["source"]
    for key in ("coverage", "disclaimer", "line_owner"):
        assert key in event


def test_collect_on_a_failed_fetch_produces_no_entry_and_is_not_clear(registry):
    report = R.collect(registry, lambda a: R.Fetch(state="fetch_failed"), now="t")
    assert report["entries"] == []
    assert report["coverage_incomplete"] is True
    assert report["global_clear"] is False


def test_collect_catches_a_fetcher_that_raises(registry):
    def boom(_adapter):
        raise TimeoutError("connection reset")

    report = R.collect(registry, boom, now="t")
    assert report["entries"] == []
    assert report["global_clear"] is False
    assert all(event["source"]["state"] == "fetch_failed" for event in report["status"])
    assert all(event["error_class"] == "TimeoutError" for event in report["status"])


def test_collect_is_clear_only_when_every_source_is_ok(registry):
    def fetch_one(a):
        return ok(sha=a["transcribed_from_source_sha256"])

    report = R.collect(registry, fetch_one)
    assert report["global_clear"] is True
    assert report["coverage_incomplete"] is False


# --- changes -----------------------------------------------------------------


def test_two_successful_identical_reads_are_not_a_change(registry):
    a = adapter(registry)
    fetch = ok()
    assert R.evaluate(a, fetch, fetch, registry=registry, suite_version="0.9.51", line_version="1") == []


def test_the_first_successful_read_is_a_baseline_not_a_change(registry):
    assert R.evaluate(adapter(registry), None, ok(), registry=registry,
                      suite_version="0.9.51", line_version="1") == []


def test_a_source_change_with_unchanged_params_is_an_entry(registry):
    before, after = ok(sha="a" * 64), ok(sha="b" * 64)
    entry = R.evaluate(adapter(registry), before, after, registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    assert entry["change"]["source_changed"] is True
    assert entry["change"]["params_changed"] is False
    assert entry["change"]["source_before"] == "a" * 64
    assert entry["change"]["source_after"] == "b" * 64
    R.validate_entry(entry)


def test_a_param_change_is_an_entry(registry):
    entry = R.evaluate(adapter(registry), ok(params={"p": 1}), ok(params={"p": 2}),
                       registry=registry, suite_version="0.9.51", line_version="1")[0]
    assert entry["change"]["params_changed"] is True
    assert entry["change"]["params_before"] == {"p": 1}
    assert entry["change"]["params_after"] == {"p": 2}
    R.validate_entry(entry)


def test_source_and_params_can_move_together(registry):
    entry = R.evaluate(adapter(registry), ok(sha="a" * 64, params={"p": 1}),
                       ok(sha="b" * 64, params={"p": 2}),
                       registry=registry, suite_version="0.9.51", line_version="1")[0]
    assert entry["change"]["source_changed"] is True
    assert entry["change"]["params_changed"] is True
    assert entry["change"]["source_before"] == "a" * 64
    assert entry["change"]["params_before"] == {"p": 1}


# --- adapter staleness is not a source state ---------------------------------


def test_a_null_transcription_is_unverified_not_comparable(registry):
    a = adapter(registry)
    a["transcribed_from_source_sha256"] = None
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    assert entry["adapter"]["state"] == "unverified"
    assert entry["rerun"]["comparable"] is False
    assert entry["source"]["state"] == "ok"
    R.validate_entry(entry)


def test_a_mismatched_transcription_is_stale_not_a_source_failure(registry):
    a = adapter(registry)
    a["transcribed_from_source_sha256"] = "c" * 64
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    assert entry["adapter"]["state"] == "stale"
    assert entry["source"]["state"] == "ok"
    assert entry["rerun"]["comparable"] is False
    assert "not a measurement of the current rule" in entry["message"]


def test_not_comparable_may_not_carry_a_delta(registry):
    a = adapter(registry)
    a["transcribed_from_source_sha256"] = "c" * 64
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    entry["rerun"]["delta"] = -0.1
    with pytest.raises(ValueError, match="delta"):
        R.validate_entry(entry)


# --- rerun shape -------------------------------------------------------------


def test_a_not_run_rerun_cannot_look_measured(registry):
    a = adapter(registry)
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    assert entry["rerun"]["status"] == "not run"
    entry["rerun"]["measured_before"] = "HELD"
    with pytest.raises(ValueError, match="not run"):
        R.validate_entry(entry)


def test_a_measured_rerun_must_carry_its_fields(registry):
    a = adapter(registry)
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1",
                       rerun={"status": "measured"})[0]
    with pytest.raises(ValueError, match="missing"):
        R.validate_entry(entry)


# --- words and coverage ------------------------------------------------------


@pytest.mark.parametrize("word", R.BANNED_WORDS)
def test_the_log_may_not_call_a_moved_row_an_exploit(registry, word):
    a = adapter(registry)
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    entry["message"] = f"this is {word}"
    with pytest.raises(ValueError, match="banned word"):
        R.validate_entry(entry)


def test_an_entry_without_full_coverage_fails_closed(registry):
    a = adapter(registry)
    entry = R.evaluate(a, ok(sha="a" * 64), ok(sha="b" * 64), registry=registry,
                       suite_version="0.9.51", line_version="1")[0]
    assert entry["coverage"]["as_of"] and entry["coverage"]["list"]
    del entry["coverage"]["as_of"]
    with pytest.raises(ValueError, match="coverage"):
        R.validate_entry(entry)


def test_archived_is_known_not_incomplete(registry):
    """archived is read-only and stable; only an unarchive changes it."""
    def fetch_one(a):
        if a["id"] == registry["adapters"][0]["id"]:
            return R.Fetch(state="archived", checked_at="2026-12-05T00:00:00Z",
                           last_success_at="2026-12-05T00:00:00Z")
        return ok(sha=a["transcribed_from_source_sha256"])

    report = R.collect(registry, fetch_one)
    assert report["coverage_incomplete"] is False
    assert report["global_clear"] is True
    archived = [e for e in report["status"] if e["source"]["state"] == "archived"][0]
    assert "read-only" in archived["message"]


def test_a_real_failure_is_incomplete(registry):
    def fetch_one(a):
        if a["id"] == registry["adapters"][0]["id"]:
            return R.Fetch(state="rate_limited")
        return ok(sha=a["transcribed_from_source_sha256"])

    report = R.collect(registry, fetch_one)
    assert report["coverage_incomplete"] is True
    assert report["global_clear"] is False


def test_a_known_state_without_a_sha_does_not_validate(registry):
    for state in ("ok", "archived"):
        broken = copy.deepcopy(registry)
        broken["adapters"][0]["source"]["state"] = state
        broken["adapters"][0]["source"]["sha256"] = None
        with pytest.raises(ValueError, match="sha256"):
            R.validate_registry(broken)


def test_ok_without_a_commit_does_not_validate(registry):
    broken = copy.deepcopy(registry)
    broken["adapters"][0]["source"]["state"] = "ok"
    broken["adapters"][0]["source"]["sha256"] = "a" * 64
    broken["adapters"][0]["source"]["commit"] = None
    with pytest.raises(ValueError, match="commit"):
        R.validate_registry(broken)


def test_combined_has_no_boundary_collision():
    import rule_changes_baseline as B
    assert B.combined([("ab", b"c")]) != B.combined([("a", b"bc")])
    assert B.combined([("a", b"bc")]) == B.combined([("a", b"bc")])


def test_the_baseline_refuses_to_write_ok_without_a_commit(registry, monkeypatch):
    import rule_changes_baseline as B
    monkeypatch.setattr(B, "_head", lambda repo: None)
    result = B.refresh(copy.deepcopy(registry), confirm=True, dry_run=True)
    assert all(a["source"]["state"] == "fetch_failed" for a in result["adapters"])


def test_an_unarchive_is_a_resume_event(registry):
    """archived → ok means monitoring resumes; it is not a silent read."""
    first = registry["adapters"][0]["id"]
    previous = {first: R.Fetch(state="archived", checked_at="2026-12-01T00:00:00Z",
                               last_success_at="2026-12-01T00:00:00Z")}

    def fetch_one(a):
        return ok(sha=a["transcribed_from_source_sha256"])

    report = R.collect(registry, fetch_one, previous=previous)
    event = [e for e in report["status"] if e["adapter_id"] == first][0]
    assert event["message"].startswith("resumed:")
    assert "monitoring resumes" in event["message"]
    assert report["coverage_incomplete"] is False
    assert report["global_clear"] is True
