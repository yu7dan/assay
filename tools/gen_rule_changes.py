"""Publish the rule-change log: JSONL, CSV, markdown and the site payload.

The JSONL is append-only: a fetch appends its status events and any change
entries, keeping every earlier row. The markdown, CSV and site payload are
derived from the whole file, so `--check` never touches the network.

The title and the empty state carry the scope in words, because a log that only
watches four rules must not look like a network-wide history.

`make rule-changes` also advances the registry baseline to what it just read, in
the same step, so the next run diffs against the new source instead of reporting
the same change again. Dedupe key: (adapter, source sha, observed_at).
"""

from __future__ import annotations

import argparse
import csv
import io
import hashlib
import json
import os
import pathlib
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import rule_changes as R  # noqa: E402
import rule_changes_baseline as B  # noqa: E402
from assay import __version__  # noqa: E402

REGISTRY = ROOT / "adapters" / "registry.json"
JSONL = ROOT / "docs" / "evidence" / "rule-changes.jsonl"
MARKDOWN = ROOT / "docs" / "CHANGES.md"
CSV = ROOT / "docs" / "evidence" / "rule-changes.csv"

TITLE = "Changes in the four reproduced rules"
EMPTY = (
    "No change in the four watched rules since {date}; "
    "the other {rest} subnets are not watched."
)

CSV_COLUMNS = (
    "kind",
    "adapter_id",
    "observed_at",
    "source_state",
    "source_before",
    "source_after",
    "params_changed",
    "params_before",
    "params_after",
    "adapter_state",
    "rerun_status",
    "comparable",
    "message",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def site_json_path() -> pathlib.Path | None:
    """Where the site's copy lives, if it is cloned beside us (#22's rule)."""
    override = os.environ.get("ASSAY_SITE_JSON")
    if override:
        path = pathlib.Path(override)
        if not path.parent.is_dir():
            raise FileNotFoundError(
                f"ASSAY_SITE_JSON points into a directory that does not exist: {path.parent}"
            )
        return path
    for name in ("site", "assay-site"):
        candidate = ROOT.parent / name / "lib" / "rule-changes.json"
        if candidate.parent.is_dir():
            return candidate
    return None


def load_registry(path: pathlib.Path = REGISTRY) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def previous_from_registry(registry: dict) -> dict[str, R.Fetch]:
    previous: dict[str, R.Fetch] = {}
    for adapter in registry["adapters"]:
        source = adapter["source"]
        previous[adapter["id"]] = R.Fetch(
            state=source["state"] if source["state"] in ("ok", "archived") else "fetch_failed",
            sha256=source.get("sha256"),
            params=dict(adapter.get("params") or {}),
            commit=source.get("commit"),
            checked_at=source.get("checked_at"),
            last_success_at=source.get("last_success_at"),
        )
    return previous


def fetch_one(adapter: dict) -> R.Fetch:
    repo, _branch, archived, files = B.SOURCES[adapter["id"]]
    commit = B._head(repo)
    if commit is None:
        return R.Fetch(state="fetch_failed", error_class="head_unresolved", checked_at=_now())
    fetched: list[tuple[str, bytes]] = []
    for upstream, label in files:
        status, blob = B._get(repo, commit, upstream)
        if status != 200:
            return R.Fetch(state=R.classify_http(status), http_status=status, checked_at=_now())
        fetched.append((label, blob))
    stamp = _now()
    return R.Fetch(
        state="archived" if archived else "ok",
        sha256=B.combined(fetched),
        params=dict(adapter.get("params") or {}),
        commit=commit,
        checked_at=stamp,
        last_success_at=stamp,
    )


def collect_once(registry: dict) -> dict:
    return R.collect(
        registry,
        fetch_one,
        suite_version=__version__,
        line_version=None,
        previous=previous_from_registry(registry),
        now=_now(),
    )


def _key(row: dict) -> tuple:
    if row.get("kind") == "status":
        return ("status", row["adapter_id"], row.get("observed_at"),
                (row.get("source") or {}).get("sha256"), (row.get("source") or {}).get("state"))
    change = row.get("change") or {}
    params = hashlib.sha256(
        json.dumps([change.get("params_before"), change.get("params_after")],
                   sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()
    return ("change", row["adapter"]["id"], row.get("observed_at"),
            change.get("source_after"), change.get("kind"), change.get("params_changed"), params)


def _data_rows(report: dict) -> list[dict]:
    return list(report["status"]) + list(report["entries"])


def append_rows(report: dict, jsonl: pathlib.Path = JSONL) -> list[dict]:
    """Keep the history, append what is new, and never duplicate a fetch."""
    existing: list[dict] = []
    if jsonl.exists():
        for line in jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                existing.append(json.loads(line))
    data = [row for row in existing if row.get("kind") in ("status", "change")]
    seen = {_key(row) for row in data}
    for row in _data_rows(report):
        key = _key(row)
        if key not in seen:
            data.append(row)
            seen.add(key)
    meta = {
        "kind": "meta",
        "schema_version": report["schema_version"],
        "coverage": report["coverage"],
        "disclaimer": report["disclaimer"],
        "line_owner": report["line_owner"],
        "generated_at": report["now"],
        "coverage_incomplete": report["coverage_incomplete"],
        "global_clear": report["global_clear"],
    }
    return [meta] + data


def write_jsonl(report: dict, jsonl: pathlib.Path = JSONL) -> list[dict]:
    rows = append_rows(report, jsonl)
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    jsonl.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                     encoding="utf-8")
    return rows


def load_jsonl(path: pathlib.Path = JSONL) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    meta = next(row for row in rows if row.get("kind") == "meta")
    data = [row for row in rows if row.get("kind") in ("status", "change")]
    for row in data:
        R.validate_entry(row)
    return {
        "schema_version": meta["schema_version"],
        "coverage": meta["coverage"],
        "disclaimer": meta["disclaimer"],
        "line_owner": meta["line_owner"],
        "now": meta.get("generated_at"),
        "coverage_incomplete": meta.get("coverage_incomplete", True),
        "global_clear": meta.get("global_clear", False),
        "status": [row for row in data if row.get("kind") == "status"],
        "entries": [row for row in data if row.get("kind") == "change"],
    }


def _latest_status(report: dict) -> list[dict]:
    latest: dict[str, dict] = {}
    for event in report["status"]:
        previous = latest.get(event["adapter_id"])
        if previous is None or (event.get("observed_at") or "") >= (previous.get("observed_at") or ""):
            latest[event["adapter_id"]] = event
    return [latest[key] for key in sorted(latest)]


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|")


def _short(value: object) -> str:
    if not value:
        return "—"
    text = str(value)
    return text[:12] + "…" if len(text) > 12 else text


def _params_words(entry: dict) -> str:
    change = entry["change"]
    if not change.get("params_changed"):
        return "unchanged"
    return f"`{_short(json.dumps(change.get('params_before'), ensure_ascii=False))}` → `{_short(json.dumps(change.get('params_after'), ensure_ascii=False))}`"


def _change_words(change: dict) -> str:
    if change.get("source_changed") and change.get("params_changed"):
        return "source and params changed"
    if change.get("params_changed"):
        return "watched params changed"
    return "source changed; watched params unchanged"


def _latest_success_date(report: dict) -> str:
    stamps = [event.get("last_success_at") or "" for event in report.get("status", [])]
    latest = max(stamps, default="")
    return (latest[:10] if latest else report["coverage"].get("as_of", "the latest read"))


def render_markdown(report: dict) -> str:
    coverage = report["coverage"]
    date = _latest_success_date(report)
    lines = [f"# {TITLE}", ""]
    lines.append(
        f"**Coverage:** {coverage['watched']} watched of {coverage['panel']} subnets. "
        "Selection rule: " + coverage["selection_rule"] + "."
    )
    lines += ["", f"_Generated {report.get('now') or 'not recorded'}._", ""]
    if report.get("coverage_incomplete"):
        lines += [
            "> **Coverage incomplete.** At least one watched source could not be read. "
            "A failed read is not a statement that the rule is unchanged.",
            "",
        ]
    entries = sorted(report["entries"], key=lambda e: e.get("observed_at") or "")
    if not entries:
        if report.get("coverage_incomplete"):
            lines += [
                "_No all-clear is possible while a watched source is unread; "
                "the state table below says which one._",
                "",
            ]
        else:
            lines += [EMPTY.format(date=date, rest=coverage["panel"] - coverage["watched"]), ""]
    else:
        lines += [
            "| date | adapter | change | params | source before | source after | adapter | rerun |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for entry in entries:
            lines.append(
                f"| {_cell(entry.get('observed_at') or '')} "
                f"| `{entry['adapter']['id']}` "
                f"| {_cell(_change_words(entry['change']))} "
                f"| {_params_words(entry)} "
                f"| `{_short(entry['change'].get('source_before'))}` "
                f"| `{_short(entry['change'].get('source_after'))}` "
                f"| {entry['adapter'].get('state')} "
                f"| {entry['rerun'].get('status')} / {'comparable' if entry['rerun'].get('comparable') else 'not comparable'} |"
            )
        lines += [
            "",
            "A moved row is a measurement under this suite and the line this project "
            "chose, not a production exploit.",
            "",
        ]
    lines += ["## Source state", "", "| adapter | state | last successful read |", "|---|---|---|"]
    for event in _latest_status(report):
        lines.append(
            f"| `{event['adapter_id']}` | {event['source']['state']} "
            f"| {_cell(event.get('last_success_at') or 'never')} |"
        )
        if event["source"]["state"] not in R.KNOWN_STATES:
            lines.append(f"| | {_cell(event.get('message', ''))} | |")
    lines += [
        "",
        "`archived` is read-only; only an unarchive changes it, and an archived → ok "
        "transition is reported as monitoring resuming. Any other non-ok state makes "
        "coverage incomplete.",
        "",
        "**No entry does not mean the rule did not change.** The other "
        f"{coverage['panel'] - coverage['watched']} subnets are not watched, and a read "
        "that failed is a status event, never an all-clear.",
        "",
        f"_{report['disclaimer']}_",
        "",
    ]
    return "\n".join(lines)


def render_csv(report: dict) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for event in report["status"]:
        writer.writerow({
            "kind": "status",
            "adapter_id": event["adapter_id"],
            "observed_at": event.get("observed_at") or "",
            "source_state": event["source"]["state"],
            "message": event.get("message", ""),
        })
    for entry in sorted(report["entries"], key=lambda e: e.get("observed_at") or ""):
        change = entry["change"]
        writer.writerow({
            "kind": "change",
            "adapter_id": entry["adapter"]["id"],
            "observed_at": entry.get("observed_at") or "",
            "source_state": entry["source"]["state"],
            "source_before": change.get("source_before") or "",
            "source_after": change.get("source_after") or "",
            "params_changed": "yes" if change.get("params_changed") else "no",
            "params_before": json.dumps(change.get("params_before"), ensure_ascii=False),
            "params_after": json.dumps(change.get("params_after"), ensure_ascii=False),
            "adapter_state": entry["adapter"].get("state") or "",
            "rerun_status": entry["rerun"].get("status") or "",
            "comparable": "yes" if entry["rerun"].get("comparable") else "no",
            "message": entry.get("message", ""),
        })
    return buffer.getvalue()


def site_payload(report: dict) -> dict:
    return {
        "schema_version": report["schema_version"],
        "title": TITLE,
        "generated_at": report.get("now"),
        "coverage": report["coverage"],
        "disclaimer": report["disclaimer"],
        "line_owner": report["line_owner"],
        "coverage_incomplete": report.get("coverage_incomplete", True),
        "global_clear": report.get("global_clear", False),
        "status": _latest_status(report),
        "entries": sorted(report["entries"], key=lambda e: e.get("observed_at") or ""),
        "empty_state": (
            None
            if report.get("coverage_incomplete") or report["entries"]
            else EMPTY.format(
                date=_latest_success_date(report),
                rest=report["coverage"]["panel"] - report["coverage"]["watched"],
            )
        ),
    }


def advance_registry(registry: dict, report: dict) -> dict:
    """Move the baseline to what this fetch read, so the change is not re-reported."""
    by_id = {adapter["id"]: adapter for adapter in registry["adapters"]}
    for event in _latest_status(report):
        adapter = by_id.get(event["adapter_id"])
        if adapter is None:
            continue
        source = adapter["source"]
        state = event["source"]["state"]
        if state in R.KNOWN_STATES and event["source"].get("sha256"):
            source["sha256"] = event["source"]["sha256"]
            source["commit"] = event["source"].get("commit")
            source["state"] = state
            source["checked_at"] = event.get("checked_at")
            source["last_success_at"] = event.get("last_success_at")
    return registry


def write_all(report: dict, *, jsonl: pathlib.Path = JSONL, markdown: pathlib.Path = MARKDOWN,
              csv_path: pathlib.Path = CSV, site_json: pathlib.Path | None = None,
              registry_path: pathlib.Path = REGISTRY, advance: bool = True) -> None:
    full = load_jsonl_after_write(report, jsonl)
    markdown.write_text(render_markdown(full), encoding="utf-8")
    csv_path.write_text(render_csv(full), encoding="utf-8")
    target = site_json if site_json is not None else site_json_path()
    if target is not None and target.parent.is_dir():
        target.write_text(json.dumps(site_payload(full), indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")
    if advance:
        registry = load_registry(registry_path)
        registry = advance_registry(registry, report)
        registry_path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8")


def load_jsonl_after_write(report: dict, jsonl: pathlib.Path) -> dict:
    write_jsonl(report, jsonl)
    return load_jsonl(jsonl)


_UNSET = object()


def check(*, jsonl: pathlib.Path = JSONL, markdown: pathlib.Path = MARKDOWN,
          csv_path: pathlib.Path = CSV, site_json=_UNSET) -> int:
    """Derive from the committed JSONL; compare. No network."""
    report = load_jsonl(jsonl)
    problems = []
    if markdown.read_text(encoding="utf-8") != render_markdown(report):
        problems.append(f"{markdown} is stale — run `make rule-changes`")
    if csv_path.read_text(encoding="utf-8") != render_csv(report):
        problems.append(f"{csv_path} is stale — run `make rule-changes`")
    target = site_json
    if target is _UNSET:
        try:
            target = site_json_path()
        except FileNotFoundError as exc:
            print(f"assay: {exc}", file=sys.stderr)
            return 1
    if target is None:
        print("skipped: site not cloned at ../site or ../assay-site")
    elif not pathlib.Path(target).exists():
        # A clone whose payload was deleted is not "no clone"; that is a stale
        # checkout, and failing closed is the whole point of the log.
        problems.append(f"{target} is missing — run `make rule-changes`")
    elif pathlib.Path(target).read_text(encoding="utf-8") != json.dumps(site_payload(report), indent=2, ensure_ascii=False) + "\n":
        problems.append(f"{target} is stale — run `make rule-changes`")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("rule-change log: markdown, CSV and site payload match the committed JSONL")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    registry = load_registry()
    report = collect_once(registry)
    write_all(report)
    print(f"wrote {JSONL}, {MARKDOWN}, {CSV}, registry and the site payload")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
