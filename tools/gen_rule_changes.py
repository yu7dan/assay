"""Publish the rule-change log: JSONL, CSV, markdown and the site payload.

The page is not the source of truth. `docs/evidence/rule-changes.jsonl` is one
appended line per read outcome and per change, written by a real fetch. The
markdown, the CSV and `site/lib/rule-changes.json` are derived from it, so
`--check` never touches the network: CI regenerates the derived files from the
committed JSONL and fails if they moved.

The title and the empty state carry the scope in words, because a log that only
watches four rules must not look like a network-wide history:

    Changes in the four reproduced rules
    No change in the four watched rules since <date>; the other 128 subnets are
    not watched.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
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
SITE_JSON = ROOT.parent / "site" / "lib" / "rule-changes.json"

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
    "adapter_state",
    "comparable",
    "message",
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_registry(path: pathlib.Path = REGISTRY) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def previous_from_registry(registry: dict) -> dict[str, R.Fetch]:
    """The last committed read of each source, as the diff's left side."""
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
    """Read one source at its HEAD commit. Network; only `--write` calls it."""
    repo, branch, archived, files = B.SOURCES[adapter["id"]]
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
        line_version="",
        previous=previous_from_registry(registry),
        now=_now(),
    )


def rows(report: dict) -> list[dict]:
    """The JSONL rows: one meta line, then each status event and entry."""
    lines = [{
        "kind": "meta",
        "schema_version": report["schema_version"],
        "coverage": report["coverage"],
        "disclaimer": report["disclaimer"],
        "line_owner": report["line_owner"],
        "generated_at": report["now"],
        "coverage_incomplete": report["coverage_incomplete"],
        "global_clear": report["global_clear"],
    }]
    lines += report["status"]
    lines += report["entries"]
    return lines


def load_jsonl(path: pathlib.Path = JSONL) -> dict:
    rows_ = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    meta = rows_[0]
    if meta.get("kind") != "meta":
        raise ValueError("rule-changes.jsonl must start with a meta line")
    return {
        "schema_version": meta["schema_version"],
        "coverage": meta["coverage"],
        "disclaimer": meta["disclaimer"],
        "line_owner": meta["line_owner"],
        "now": meta.get("generated_at"),
        "coverage_incomplete": meta.get("coverage_incomplete", True),
        "global_clear": meta.get("global_clear", False),
        "status": [row for row in rows_[1:] if row.get("kind") == "status"],
        "entries": [row for row in rows_[1:] if row.get("kind") == "change"],
    }


def render_markdown(report: dict) -> str:
    coverage = report["coverage"]
    date = coverage.get("as_of", "the latest read")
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
    if not report["entries"]:
        if report.get("coverage_incomplete"):
            lines += [
                "_No all-clear is possible while a watched source is unread; "
                "the state table below says which one._",
                "",
            ]
        else:
            lines += [
                EMPTY.format(date=date, rest=coverage["panel"] - coverage["watched"]),
                "",
            ]
    else:
        lines += [
            "| date | adapter | change | source before | source after | adapter | comparable |",
            "|---|---|---|---|---|---|---|",
        ]
        for entry in report["entries"]:
            lines.append(
                f"| {_cell(entry.get('observed_at') or '')} "
                f"| `{entry['adapter']['id']}` "
                f"| {_cell(_change_words(entry['change']))} "
                f"| `{_short(entry['change'].get('source_before'))}` "
                f"| `{_short(entry['change'].get('source_after'))}` "
                f"| {entry['adapter'].get('state')} "
                f"| {'yes' if entry['rerun'].get('comparable') else 'no'} |"
            )
        lines.append("")
        lines.append(
            "A moved row is a measurement under this suite and the line this project "
            "chose, not a production exploit."
        )
        lines.append("")
    lines += ["## Source state", "", "| adapter | state | last successful read |", "|---|---|---|"]
    for event in report["status"]:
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


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|")


def _short(value: object) -> str:
    if not value:
        return "—"
    text = str(value)
    return text[:12] + "…" if len(text) > 12 else text


def _change_words(change: dict) -> str:
    if change.get("source_changed") and change.get("params_changed"):
        return "source and params changed"
    if change.get("params_changed"):
        return "watched params changed"
    return "source changed; watched params unchanged"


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
    for entry in report["entries"]:
        writer.writerow({
            "kind": "change",
            "adapter_id": entry["adapter"]["id"],
            "observed_at": entry.get("observed_at") or "",
            "source_state": entry["source"]["state"],
            "source_before": entry["change"].get("source_before") or "",
            "source_after": entry["change"].get("source_after") or "",
            "params_changed": "yes" if entry["change"].get("params_changed") else "no",
            "adapter_state": entry["adapter"].get("state") or "",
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
        "coverage_incomplete": report.get("coverage_incomplete", True),
        "global_clear": report.get("global_clear", False),
        "status": report["status"],
        "entries": report["entries"],
        "empty_state": (
            None
            if report.get("coverage_incomplete")
            else EMPTY.format(
                date=report["coverage"].get("as_of", "the latest read"),
                rest=report["coverage"]["panel"] - report["coverage"]["watched"],
            )
        ),
    }


def write_all(report: dict, *, jsonl: pathlib.Path = JSONL) -> None:
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    jsonl.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows(report)),
                     encoding="utf-8")
    MARKDOWN.write_text(render_markdown(report), encoding="utf-8")
    CSV.write_text(render_csv(report), encoding="utf-8")
    SITE_JSON.parent.mkdir(parents=True, exist_ok=True)
    SITE_JSON.write_text(json.dumps(site_payload(report), indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")


def check() -> int:
    """Derive from the committed JSONL; compare. No network."""
    report = load_jsonl()
    problems = []
    if MARKDOWN.read_text(encoding="utf-8") != render_markdown(report):
        problems.append(f"{MARKDOWN} is stale — run `make rule-changes`")
    if CSV.read_text(encoding="utf-8") != render_csv(report):
        problems.append(f"{CSV} is stale — run `make rule-changes`")
    if SITE_JSON.read_text(encoding="utf-8") != json.dumps(site_payload(report), indent=2, ensure_ascii=False) + "\n":
        problems.append(f"{SITE_JSON} is stale — run `make rule-changes`")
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
    print(f"wrote {JSONL}, {MARKDOWN}, {CSV}, {SITE_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
