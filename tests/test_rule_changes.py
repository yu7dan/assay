"""The rule-change log fails closed: a failed read is never "no change".

These are the red-light fixtures for `rulechanges/1`, written before the page.
They use an injected fetcher — no CI job touches GitHub — and they hold the three
claims the log is allowed to make:

* it watches four reproduced rules, not the network;
* a source that could not be read is *not checked*, never unchanged;
* an adapter transcribed from a different source is not comparable.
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


def watched(registry: dict, index: int = 0) -> dict:
    """The adapter as `collect()` sees it, with the coverage block attached."""
    adapter = copy.deepcopy(registry["adapters"][index])
    coverage = registry["coverage"]
    adapter["_coverage_watched"] = coverage["watched"]
    adapter["_coverage_panel"] = coverage["panel"]
    adapter["_coverage_selection_rule"] = coverage["selection_rule"]
    return adapter


def test_the_registry_is_the_four_watched_rules_and_says_so(registry):
    R.validate_registry(registry)
    assert registry["coverage"]["watched"] == 4
    assert registry["coverage"]["panel"] == 132
    assert len(registry["adapters"]) == 4
    assert "not watched" in registry["disclaimer"]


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


@pytest.mark.parametrize("state", R.STATES)
def test_every_state_is_representable(state):
    assert R.Fetch(state=state).state == state


def test_an_unknown_state_is_a_programming_error():
    with pytest.raises(ValueError, match="unknown source state"):
        R.Fetch(state="looks_fine")


@pytest.mark.parametrize(
    "status,kwargs,expected",
    [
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


def test_a_failed_read_is_a_status_event_and_never_a_change(registry):
    adapter = watched(registry)
    events = [
        R.status_event(adapter, R.Fetch(state=state, checked_at="2026-12-05T00:00:00Z"))
        for state in R.STATES if state != "ok"
    ]
    assert len(events) == 9
    for event in events:
        assert event["kind"] == "status"
        assert "not a statement that the rule is unchanged" in event["message"]
        assert R.global_clear([event]) is False


def test_collect_on_a_failed_fetch_produces_no_entry_and_is_not_clear(registry):
    report = R.collect(registry, lambda adapter: R.Fetch(state="fetch_failed"))
    assert report["entries"] == []
    assert report["coverage_incomplete"] is True
    assert all(event["source"]["state"] == "fetch_failed" for event in report["status"])


def test_two_successful_identical_reads_are_not_a_change(registry):
    adapter = watched(registry)
    fetch = ok()
    assert R.evaluate(adapter, fetch, fetch, suite_version="0.9.51", line_version="1") == []


def test_the_first_successful_read_is_a_baseline_not_a_change(registry):
    adapter = watched(registry)
    assert R.evaluate(adapter, None, ok(), suite_version="0.9.51", line_version="1") == []


def test_a_source_change_with_unchanged_params_is_an_entry(registry):
    adapter = watched(registry)
    before, after = ok(sha="a" * 64), ok(sha="b" * 64)
    entries = R.evaluate(adapter, before, after, suite_version="0.9.51", line_version="1")
    assert len(entries) == 1
    entry = entries[0]
    assert entry["change"]["kind"] == "source"
    assert entry["change"]["before"] == "a" * 64
    assert entry["change"]["after"] == "b" * 64
    R.validate_entry(entry)


def test_a_param_change_is_an_entry(registry):
    adapter = watched(registry)
    before = ok(params={"p": 1})
    after = ok(params={"p": 2})
    entries = R.evaluate(adapter, before, after, suite_version="0.9.51", line_version="1")
    assert entries[0]["change"]["kind"] == "param"
    assert entries[0]["change"]["before"] == {"p": 1}
    assert entries[0]["change"]["after"] == {"p": 2}


def test_an_adapter_from_an_older_source_is_not_comparable(registry):
    adapter = watched(registry)
    adapter["transcribed_from_source_sha256"] = "c" * 64
    entries = R.evaluate(adapter, ok(sha="a" * 64), ok(sha="b" * 64),
                         suite_version="0.9.51", line_version="1")
    entry = entries[0]
    assert entry["source"]["state"] == "adapter_stale"
    assert entry["rerun"]["comparable"] is False
    assert "not a measurement of the current rule" in entry["message"]
    R.validate_entry(entry)


def test_not_comparable_may_not_carry_a_delta(registry):
    adapter = watched(registry)
    adapter["transcribed_from_source_sha256"] = "c" * 64
    entry = R.evaluate(adapter, ok(sha="a" * 64), ok(sha="b" * 64),
                       suite_version="0.9.51", line_version="1")[0]
    entry["rerun"]["delta"] = -0.1
    with pytest.raises(ValueError, match="delta"):
        R.validate_entry(entry)


@pytest.mark.parametrize("word", R.BANNED_WORDS)
def test_the_log_may_not_call_a_moved_row_an_exploit(registry, word):
    adapter = watched(registry)
    entry = R.evaluate(adapter, ok(sha="a" * 64), ok(sha="b" * 64),
                       suite_version="0.9.51", line_version="1")[0]
    entry["message"] = f"this is {word}"
    with pytest.raises(ValueError, match="banned word"):
        R.validate_entry(entry)


def test_an_entry_without_coverage_fails_closed(registry):
    adapter = watched(registry)
    entry = R.evaluate(adapter, ok(sha="a" * 64), ok(sha="b" * 64),
                       suite_version="0.9.51", line_version="1")[0]
    del entry["coverage"]
    with pytest.raises(ValueError, match="coverage"):
        R.validate_entry(entry)


def test_collect_with_a_mixed_fetcher_is_incomplete_and_keeps_its_baseline(registry):
    adapter_ids = [adapter["id"] for adapter in registry["adapters"]]

    def fetch_one(adapter):
        if adapter["id"] == adapter_ids[0]:
            return R.Fetch(state="archived", checked_at="2026-12-05T00:00:00Z")
        return ok(sha=R.fingerprint(adapter["id"]))

    report = R.collect(registry, fetch_one)
    assert report["coverage_incomplete"] is True
    assert report["entries"] == []
    stale = [e for e in report["status"] if e["adapter_id"] == adapter_ids[0]][0]
    assert stale["source"]["state"] == "archived"
    assert stale["message"].startswith("not checked: archived")
