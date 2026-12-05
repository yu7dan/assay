"""The rule-change log, before there is a page for it.

`rulechanges/1` answers one question: did a scoring rule assay has reproduced
change in its published source, and what did the harness measure afterwards?

The hard part is not fetching GitHub. It is failing honestly:

* a fetch that failed is *not checked*, never "no change";
* a rule whose adapter was not verified against the source is *not comparable*,
  and its new score is not "the current rule";
* an archived, private or deleted repository is a state, not a silent pass;
* a source change with no parameter change is still an entry.

`evaluate()` returns an entry only when two successive fetches both succeeded.
Every other outcome is a status event. Both validators fail closed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Callable, Mapping

SCHEMA_VERSION = "rulechanges/1"

#: Every value a source read can be in. `ok` is the only one that can produce a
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
#: The registry's pre-fetch state: a baseline row that has not been read yet.
BASELINE_STATE = "not_checked"
STATE_VALUES = STATES + (BASELINE_STATE,)
#: States that are expected and stable: read-only, and only an unarchive can
#: change them. They are reported separately and do not make coverage incomplete.
KNOWN_STATES = (OK, "archived")
#: Every other non-ok state is a read that failed; any of them makes coverage
#: incomplete.
INCOMPLETE_STATES = tuple(state for state in STATES if state not in KNOWN_STATES)
#: The adapter's own state, separate from the source's.
ADAPTER_STATES = ("ok", "stale", "unverified")

#: The words this log may use about a moved row. A measurement is not an exploit.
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
        if self.state == "ok" and not self.sha256:
            raise ValueError("an ok read must carry a sha256; ok without bytes is not a read")


def classify_http(
    status: int | None,
    *,
    archived: bool = False,
    moved: bool = False,
    default_branch_changed: bool = False,
    rate_limited: bool = False,
) -> str:
    """Map an HTTP outcome to a state. 2xx is `ok`; ambiguity refuses."""
    if archived:
        return "archived"
    if moved:
        return "moved"
    if default_branch_changed:
        return "default_branch_changed"
    if rate_limited or status == 429:
        return "rate_limited"
    if status is not None and 200 <= status < 300:
        return "ok"
    if status == 404:
        return "deleted"
    if status in (401, 403):
        return "private"
    if status is not None and status >= 500:
        return "fetch_failed"
    return "fetch_failed"


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def adapter_state(adapter: Mapping, source_sha: str | None) -> str:
    """`ok` only when the adapter was verified against this exact source.

    A registry row with no `transcribed_from_source_sha256` is *unverified*: we
    have not checked that the adapter still expresses the rule we fetched, so it
    cannot be comparable. A mismatched hash is *stale*.
    """
    transcribed = adapter.get("transcribed_from_source_sha256")
    if transcribed is None or source_sha is None:
        return "unverified"
    return "ok" if transcribed == source_sha else "stale"


def coverage_block(registry: Mapping) -> dict:
    coverage = registry["coverage"]
    return {
        "watched": coverage["watched"],
        "panel": coverage["panel"],
        "selection_rule": coverage["selection_rule"],
        "as_of": coverage["as_of"],
        "list": list(coverage["list"]),
    }


def status_event(adapter: Mapping, fetch: Fetch, registry: Mapping) -> dict:
    """A failed read. Never a change entry, never a global clear."""
    coverage = coverage_block(registry)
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
        "coverage": coverage,
        "disclaimer": registry["disclaimer"],
        "line_owner": registry["line_owner"],
        "message": (
            f"archived: read-only; last successful read {fetch.last_success_at}; no change entry"
            if fetch.state == "archived"
            else f"not checked: {fetch.state}; this is not a statement that the rule is unchanged"
        ),
    }


def evaluate(
    adapter: Mapping,
    previous: Fetch | None,
    current: Fetch,
    *,
    registry: Mapping,
    suite_version: str,
    line_version: str,
    rerun: Mapping | None = None,
) -> list[dict]:
    """The entry, if any, between two successful fetches of one source.

    Returns `[]` when the current read failed, there is no previous successful
    read (the first read is a baseline), or nothing moved.
    """
    if current.state != OK:
        return []
    if previous is None or previous.state != OK or previous.sha256 is None:
        return []
    source_changed = previous.sha256 != current.sha256
    params_changed = dict(previous.params or {}) != dict(current.params or {})
    if not source_changed and not params_changed:
        return []

    adapter_health = adapter_state(adapter, current.sha256)
    comparable = adapter_health == "ok"

    rerun_block = {
        "status": "not run",
        "reason": "this entry records the source state; the harness has not re-run the rule",
        "suite_version": suite_version,
        "line_version": line_version,
        "line_owner": "this project",
        "comparable": comparable,
    }
    if rerun:
        rerun_block.update(rerun)

    entry = {
        "schema_version": SCHEMA_VERSION,
        "kind": "change",
        "observed_at": current.checked_at,
        "adapter": {
            "id": adapter["id"],
            "sha256": adapter["adapter_sha256"],
            "transcribed_from_sha256": adapter.get("transcribed_from_source_sha256"),
            "extractor": adapter.get("extractor"),
            "version": adapter.get("extractor_version"),
            "state": adapter_health,
        },
        "source": {
            "url": adapter["source"]["url"],
            "repo": adapter["source"]["repo"],
            "ref": adapter["source"].get("ref"),
            "commit": current.commit,
            "sha256": current.sha256,
            "state": OK,
        },
        "change": {
            "kind": "param" if params_changed else "source",
            "source_changed": source_changed,
            "params_changed": params_changed,
            "source_before": previous.sha256,
            "source_after": current.sha256,
            "params_before": dict(previous.params or {}),
            "params_after": dict(current.params or {}),
            "source_location": adapter["source"].get("files"),
        },
        "rerun": rerun_block,
        "coverage": coverage_block(registry),
        "not_modelled": adapter.get("not_modelled", []),
        "disclaimer": (
            "A moved row is a measurement under this suite and the line this "
            "project chose, not a production exploit. An adapter that no longer "
            "matches the source is not comparable and is shown as such."
        ),
    }
    if not comparable:
        entry["message"] = (
            f"adapter is {adapter_health}; its score is not a measurement of the "
            "current rule"
        )
    _validate_verdict_words(entry)
    return [entry]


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
    ids = [adapter["id"] for adapter in registry["adapters"]]
    if coverage["list"] != ids:
        raise ValueError("coverage.list does not name the adapters in order")
    if coverage["watched"] != len(coverage["list"]):
        raise ValueError("coverage.watched does not match coverage.list")
    if coverage["watched"] != len(registry["adapters"]):
        raise ValueError("coverage.watched does not match the adapters")
    if coverage["watched"] >= coverage["panel"]:
        raise ValueError("the watched set is being presented as the panel")
    for adapter in registry["adapters"]:
        for key in ("id", "adapter", "adapter_sha256", "transcribed_from_source_sha256", "source", "params"):
            if key not in adapter:
                raise ValueError(f"adapter {adapter.get('id')!r} is missing {key}")
        state = adapter["source"].get("state")
        if state not in STATE_VALUES:
            raise ValueError(f"adapter {adapter['id']!r} has state {state!r}")
        for key in ("repo", "url", "ref", "files", "state"):
            if key not in adapter["source"]:
                raise ValueError(f"adapter {adapter['id']!r} source is missing {key}")
        if state in KNOWN_STATES:
            if not adapter["source"].get("sha256"):
                raise ValueError(f"adapter {adapter['id']!r} is {state} without a source sha256")
            if state == OK and not adapter["source"].get("commit"):
                raise ValueError(f"adapter {adapter['id']!r} is ok without a source commit")


def validate_entry(entry: Mapping) -> None:
    """The minimum shape, so a later field is not lost by omission."""
    if entry.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("wrong schema_version")
    if entry.get("kind") == "status":
        for key in ("adapter_id", "source", "checked_at", "coverage", "disclaimer", "line_owner", "message"):
            if key not in entry:
                raise ValueError(f"status event is missing {key}")
        if entry["source"].get("state") not in STATES:
            raise ValueError(f"status event has state {entry['source'].get('state')!r}")
        _check_coverage(entry["coverage"])
        return
    for key in ("adapter", "source", "change", "rerun", "coverage", "not_modelled", "disclaimer"):
        if key not in entry:
            raise ValueError(f"entry is missing {key}")
    if entry["adapter"].get("state") not in ADAPTER_STATES:
        raise ValueError(f"unknown adapter state {entry['adapter'].get('state')!r}")
    if entry["source"].get("state") != OK:
        raise ValueError("a change entry's source state must be ok")
    change = entry["change"]
    for key in ("source_changed", "params_changed", "source_before", "source_after"):
        if key not in change:
            raise ValueError(f"change is missing {key}")
    if change["kind"] not in CHANGE_KINDS:
        raise ValueError(f"unknown change kind {change['kind']!r}")
    rerun = entry["rerun"]
    if rerun.get("status") not in ("not run", "measured"):
        raise ValueError("rerun.status must be 'not run' or 'measured'")
    if "line_owner" not in rerun:
        raise ValueError("rerun is missing line_owner")
    if rerun["status"] == "not run":
        for key in ("measured_before", "measured_after", "threshold", "delta", "seed"):
            if key in rerun:
                raise ValueError(f"rerun is 'not run', but carries {key}")
    elif rerun["status"] == "measured":
        # A row that looks measured must carry the fields a reader checks.
        for key in ("measured_before", "measured_after", "threshold", "seed", "adapter_sha256"):
            if key not in rerun:
                raise ValueError(f"rerun is 'measured', but is missing {key}")
    if rerun.get("comparable") is False:
        for key in ("delta", "measured_before", "measured_after"):
            if key in rerun:
                raise ValueError(f"not comparable, but rerun carries {key}")
    _check_coverage(entry["coverage"])
    _validate_verdict_words(entry)


def _check_coverage(coverage: Mapping) -> None:
    for key in ("watched", "panel", "selection_rule", "as_of", "list"):
        if not coverage.get(key):
            raise ValueError(f"coverage is missing {key}")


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


Collector = Callable[[Mapping], Fetch]


def collect(
    registry: Mapping,
    fetch_one: Collector,
    *,
    suite_version: str = "",
    line_version: str | None = None,
    previous: Mapping[str, Fetch] | None = None,
    now: str | None = None,
) -> dict:
    """Read every watched source once. No network here; `fetch_one` is injected."""
    validate_registry(registry)
    previous = previous or {}
    entries: list[dict] = []
    events: list[dict] = []
    for adapter in registry["adapters"]:
        try:
            current = fetch_one(adapter)
        except Exception as exc:  # noqa: BLE001 — a network stack raising is a fetch_failed
            current = Fetch(
                state="fetch_failed",
                error_class=type(exc).__name__,
                checked_at=now,
            )
        if current.state != OK:
            events.append(status_event(adapter, current, registry))
            continue
        entries.extend(
            evaluate(
                adapter, previous.get(adapter["id"]), current,
                registry=registry,
                suite_version=suite_version,
                line_version=line_version,
            )
        )
        was = previous.get(adapter["id"])
        resumed = was is not None and was.state == "archived"
        events.append({
            "schema_version": SCHEMA_VERSION,
            "kind": "status",
            "adapter_id": adapter["id"],
            "observed_at": current.checked_at,
            "source": {
                "url": adapter["source"]["url"],
                "repo": adapter["source"]["repo"],
                "ref": adapter["source"].get("ref"),
                "commit": current.commit,
                "sha256": current.sha256,
                "state": OK,
            },
            "http_status": current.http_status,
            "error_class": current.error_class,
            "checked_at": current.checked_at,
            "last_success_at": current.last_success_at,
            "coverage": coverage_block(registry),
            "disclaimer": registry["disclaimer"],
            "line_owner": registry["line_owner"],
            "message": (
                "resumed: source is ok after archived; monitoring resumes"
                if resumed
                else "read: source is ok"
            ),
        })
    for event in events:
        validate_entry(event)
    for entry in entries:
        validate_entry(entry)
    incomplete = any(event["source"]["state"] in INCOMPLETE_STATES for event in events)
    clear = bool(events) and not incomplete
    return {
        "schema_version": SCHEMA_VERSION,
        "coverage": coverage_block(registry),
        "disclaimer": registry["disclaimer"],
        "line_owner": registry["line_owner"],
        "entries": entries,
        "status": events,
        "coverage_incomplete": incomplete,
        "global_clear": clear,
        "now": now,
    }
