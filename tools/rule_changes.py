"""The rule-change log, before there is a page for it.

`rulechanges/1` answers one question: did a scoring rule assay has reproduced
change in its published source, and what did the harness measure afterwards?

The hard part is not fetching GitHub. It is failing honestly:

* a fetch that failed is *not checked*, never "no change";
* a rule whose adapter was transcribed from an older source is *not comparable*,
  and its new score is not "the current rule";
* an archived, private or deleted repository is a state, not a silent pass;
* a source change with no parameter change is still an entry.

So the state machine comes first. `evaluate()` returns an entry only when two
successive fetches both succeeded; every other outcome is a status event.
`validate_registry()` and `validate_entry()` fail closed on a missing coverage
block, disclaimer or line owner.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Callable, Mapping

SCHEMA_VERSION = "rulechanges/1"

#: Every value a source can be in. `ok` is the only one that can produce a
#: change entry; the other nine are status events and block a global all-clear.
STATES = (
    "ok",
    "fetch_failed",
    "rate_limited",
    "archived",
    "private",
    "deleted",
    "moved",
    "default_branch_changed",
    "parse_failed",
    "adapter_stale",
)
OK = "ok"
#: The registry's pre-fetch state. A baseline row is present but has not been read
#: yet; the collector replaces it with a real state on the first pass.
BASELINE_STATE = "not_checked"

#: The words this log may use about a moved row. A measurement is not an exploit.
VERDICT_WORDS = ("HELD", "THROUGH", "NOT MODELLED")
BANNED_WORDS = ("broke", "vulnerable", "exploit", "regression", "worse", "risk score", "healthy")

CHANGE_KINDS = ("source", "param", "adapter", "tool")


@dataclass(frozen=True, slots=True)
class Fetch:
    """One attempt to read a watched source, and what it found."""

    state: str
    sha256: str | None = None
    params: Mapping | None = None
    commit: str | None = None
    http_status: int | None = None
    error_class: str | None = None
    checked_at: str | None = None
    last_success_at: str | None = None

    def __post_init__(self) -> None:
        if self.state not in STATES:
            raise ValueError(f"unknown source state {self.state!r}")


#: States a registry row may carry, including the pre-fetch baseline marker.
STATE_VALUES = STATES + (BASELINE_STATE,)


def classify_http(
    status: int | None,
    *,
    archived: bool = False,
    moved: bool = False,
    default_branch_changed: bool = False,
    rate_limited: bool = False,
) -> str:
    """Map an HTTP outcome to a state. Ambiguity resolves to a refusal."""
    if archived:
        return "archived"
    if moved:
        return "moved"
    if default_branch_changed:
        return "default_branch_changed"
    if rate_limited or status == 429:
        return "rate_limited"
    if status == 404:
        return "deleted"
    if status in (401, 403):
        return "private"
    if status is not None and status >= 500:
        return "fetch_failed"
    return "fetch_failed"


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def adapter_stale(adapter: Mapping, source_sha: str | None) -> bool:
    """True when the adapter was transcribed from a different source than this one.

    An adapter is a consumer of the rule, not the rule. If its recorded
    `transcribed_from_source_sha256` is not the source just fetched, a run under
    it is *not* a measurement of the current rule.
    """
    transcribed = adapter.get("transcribed_from_source_sha256")
    return transcribed is not None and source_sha is not None and transcribed != source_sha


def status_event(adapter: Mapping, fetch: Fetch) -> dict:
    """A failed read. Never a change entry, never a global clear."""
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "status",
        "adapter_id": adapter["id"],
        "observed_at": fetch.checked_at,
        "source": {
            "url": adapter["source"]["url"],
            "repo": adapter["source"]["repo"],
            "ref": adapter["source"].get("ref"),
            "commit": fetch.commit,
            "sha256": fetch.sha256,
            "state": fetch.state,
        },
        "http_status": fetch.http_status,
        "error_class": fetch.error_class,
        "checked_at": fetch.checked_at,
        "last_success_at": fetch.last_success_at,
        "message": f"not checked: {fetch.state}; this is not a statement that the rule is unchanged",
    }


def evaluate(
    adapter: Mapping,
    previous: Fetch | None,
    current: Fetch,
    *,
    suite_version: str,
    line_version: str,
    rerun: Mapping | None = None,
) -> list[dict]:
    """The entry, if any, between two successful fetches of one source.

    Returns `[]` when: the current read failed (the caller records a status
    event), there is no previous successful read (the first read is a baseline,
    not a change), or nothing moved.
    """
    if current.state != OK:
        return []
    if previous is None or previous.state != OK or previous.sha256 is None:
        return []
    if previous.sha256 == current.sha256 and dict(previous.params or {}) == dict(current.params or {}):
        return []

    source_changed = previous.sha256 != current.sha256
    params_changed = dict(previous.params or {}) != dict(current.params or {})
    stale = adapter_stale(adapter, current.sha256)

    entry = {
        "schema_version": SCHEMA_VERSION,
        "kind": "change",
        "adapter": {
            "id": adapter["id"],
            "sha256": adapter["adapter_sha256"],
            "transcribed_from_sha256": adapter.get("transcribed_from_source_sha256"),
            "extractor": adapter.get("extractor"),
            "version": adapter.get("extractor_version"),
        },
        "source": {
            "url": adapter["source"]["url"],
            "repo": adapter["source"]["repo"],
            "ref": adapter["source"].get("ref"),
            "commit": current.commit,
            "sha256": current.sha256,
            "state": "adapter_stale" if stale else OK,
        },
        "change": {
            "kind": "source" if source_changed and not params_changed else "param",
            "field": None if not params_changed else "params",
            "before": previous.sha256 if not params_changed else dict(previous.params or {}),
            "after": current.sha256 if not params_changed else dict(current.params or {}),
            "source_location": adapter["source"].get("files"),
        },
        "rerun": {
            "suite_version": suite_version,
            "line_version": line_version,
            "line_owner": "this project",
            "comparable": not stale,
            **(dict(rerun) if rerun else {}),
        },
        "coverage": _coverage_for(adapter),
        "not_modelled": adapter.get("not_modelled", []),
        "disclaimer": (
            "A moved row is a measurement under this suite and the line this "
            "project chose, not a production exploit. An adapter that no longer "
            "matches the source is not comparable and is shown as such."
        ),
    }
    if stale:
        entry["message"] = (
            "source changed and the adapter was not re-reviewed; the old adapter's "
            "new score is not a measurement of the current rule"
        )
    _validate_verdict_words(entry)
    return [entry]


def _coverage_for(adapter: Mapping) -> dict:
    return {
        "watched": adapter.get("_coverage_watched"),
        "panel": adapter.get("_coverage_panel"),
        "selection_rule": adapter.get("_coverage_selection_rule"),
    }


def validate_registry(registry: Mapping) -> None:
    """Fail closed. A registry without its limits cannot be published."""
    for key in ("schema_version", "coverage", "line_owner", "disclaimer", "adapters"):
        if key not in registry:
            raise ValueError(f"registry is missing {key}")
    if registry["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version {registry['schema_version']!r} is not {SCHEMA_VERSION!r}")
    coverage = registry["coverage"]
    for key in ("watched", "panel", "selection_rule", "as_of", "list"):
        if key not in coverage:
            raise ValueError(f"coverage is missing {key}")
    if coverage["watched"] != len(coverage["list"]):
        raise ValueError("coverage.watched does not match coverage.list")
    if coverage["watched"] != len(registry["adapters"]):
        raise ValueError("coverage.watched does not match the adapters")
    if coverage["watched"] >= coverage["panel"]:
        raise ValueError("the watched set is being presented as the panel")
    for adapter in registry["adapters"]:
        for key in ("id", "adapter", "adapter_sha256", "source", "params"):
            if key not in adapter:
                raise ValueError(f"adapter {adapter.get('id')!r} is missing {key}")
        for key in ("repo", "url", "ref", "files", "state"):
            if key not in adapter["source"]:
                raise ValueError(f"adapter {adapter['id']!r} source is missing {key}")
        if adapter["source"]["state"] not in STATE_VALUES:
            raise ValueError(f"adapter {adapter['id']!r} has state {adapter['source']['state']!r}")


def validate_entry(entry: Mapping) -> None:
    """The minimum shape, so a later field is not lost by omission."""
    if entry.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("wrong schema_version")
    if entry.get("kind") == "status":
        return
    for key in ("adapter", "source", "change", "rerun", "coverage", "not_modelled", "disclaimer"):
        if key not in entry:
            raise ValueError(f"entry is missing {key}")
    if entry["change"]["kind"] not in CHANGE_KINDS:
        raise ValueError(f"unknown change kind {entry['change']['kind']!r}")
    if "line_owner" not in entry["rerun"]:
        raise ValueError("rerun is missing line_owner")
    if not entry["coverage"].get("watched") or not entry["coverage"].get("panel"):
        raise ValueError("coverage is incomplete")
    if entry["rerun"].get("comparable") is False:
        # Not comparable: no delta may be presented as an effect.
        for key in ("delta", "measured_before", "measured_after"):
            if key in entry["rerun"]:
                raise ValueError(f"not comparable, but rerun carries {key}")
    _validate_verdict_words(entry)


def _validate_verdict_words(entry: Mapping) -> None:
    # The required disclaimer says "not a production exploit"; scanning it would
    # ban the sentence that makes the claim honest. Check the parts that describe
    # the row instead.
    scanned = {
        "change": entry.get("change"),
        "message": entry.get("message"),
        "rerun": entry.get("rerun"),
    }
    blob = json.dumps(scanned, ensure_ascii=False, default=str).lower()
    for word in BANNED_WORDS:
        if word in blob:
            raise ValueError(f"banned word {word!r} in a rule-change entry")


def global_clear(events: list[Mapping]) -> bool:
    """True only when every watched source is `ok` — no silent all-clear."""
    return bool(events) and all(event.get("source", {}).get("state") == OK for event in events)


Collector = Callable[[Mapping], Fetch]


def collect(registry: Mapping, fetch_one: Collector, *, suite_version: str = "", line_version: str = "",
            previous: Mapping[str, Fetch] | None = None, now: str | None = None) -> dict:
    """Read every watched source once. No network here; `fetch_one` is injected."""
    validate_registry(registry)
    previous = previous or {}
    entries: list[dict] = []
    events: list[dict] = []
    coverage = registry["coverage"]
    for adapter in registry["adapters"]:
        enriched = dict(adapter)
        enriched["_coverage_watched"] = coverage["watched"]
        enriched["_coverage_panel"] = coverage["panel"]
        enriched["_coverage_selection_rule"] = coverage["selection_rule"]
        current = fetch_one(adapter)
        if current.state != OK:
            events.append(status_event(adapter, current))
            continue
        produced = evaluate(
            enriched, previous.get(adapter["id"]), current,
            suite_version=suite_version, line_version=line_version,
        )
        entries.extend(produced)
        events.append({
            "kind": "status",
            "adapter_id": adapter["id"],
            "observed_at": current.checked_at,
            "source": {"state": OK, "sha256": current.sha256, "commit": current.commit},
            "checked_at": current.checked_at,
            "last_success_at": current.last_success_at,
        })
    for entry in entries:
        validate_entry(entry)
    return {
        "schema_version": SCHEMA_VERSION,
        "coverage": coverage,
        "disclaimer": registry["disclaimer"],
        "entries": entries,
        "status": events,
        "coverage_incomplete": not all(
            event.get("source", {}).get("state") == OK for event in events
        ),
        "now": now,
    }
