"""Publish the site's home-page numbers, and refuse to publish stale ones.

The site's hero pill reads `Finney <date> · <n> subnets read · <τ/ep>` from
`site/lib/data/health-<date>.json`. That file is written when someone runs a
snapshot, so on 2026-12-04 the pill was still saying `2026-12-02 · 130 subnets`
while the repository's own status page said `132 of 132` — two numbers a judge can
put side by side, differing, on the first screen.

Two things were wrong and only one of them was the date:

* the snapshot had not been regenerated, and nothing anywhere said so;
* the pill's count came from the health file's *rows* (130, subnets the snapshot
  could profile) while every other surface quotes the scan's *count* (132 read).

So this writes one small file the site reads instead of a dated JSON, and exits
non-zero when the newest snapshot is older than `--max-age-days` (default 3). A
stale number then breaks the build that would have published it, instead of sitting
on the front page looking current.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_FACTS = ROOT.parent / "site" / "lib" / "site-facts.json"
SITE_DATA = ROOT.parent / "site" / "lib" / "data"


def _newest(pattern: str) -> Path | None:
    found = sorted((ROOT / "data").glob(pattern))
    return found[-1] if found else None


def _date_of(path: Path) -> dt.date:
    return dt.date.fromisoformat(path.stem.split("-", 1)[1])


def build(max_age_days: int) -> tuple[dict, list[str]]:
    health_path = _newest("health-*.json")
    scan_path = _newest("scan-*.json")
    problems: list[str] = []
    if health_path is None or scan_path is None:
        raise SystemExit("no health/scan snapshot in data/ — run `assay health` and a scan first")

    health = json.loads(health_path.read_text())
    scan = json.loads(scan_path.read_text())
    as_of = dt.date.fromisoformat(health["as_of_scan"])
    age = (dt.date.today() - as_of).days
    if age > max_age_days:
        problems.append(
            f"the newest snapshot is {as_of} — {age} days old, past the {max_age_days}-day line"
        )

    facts = {
        "as_of": health["as_of_scan"],
        "subnets_read": scan.get("count", len(scan["subnets"])),
        "subnets_profiled": len(health["subnets"]),
        "tao_per_epoch": health["network_total_tao"],
        # `age_days` is deliberately NOT stored: it changes every midnight, which
        # would make this file dirty once a day and turn a check into a chore. The
        # date is the fact; the age is arithmetic, done by whoever reads it.

        "sources": {
            "health": health_path.name,
            "scan": scan_path.name,
        },
    }
    return facts, problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-age-days", type=int, default=3)
    parser.add_argument("--check", action="store_true", help="verify the published file, write nothing")
    args = parser.parse_args(argv)

    facts, problems = build(args.max_age_days)
    text = json.dumps(facts, indent=2, ensure_ascii=False) + "\n"

    if args.check:
        if not SITE_FACTS.parent.is_dir():
            print("site/ is not beside this checkout — nothing to check")
            return 0
        if problems:
            for problem in problems:
                print(f"stale: {problem}", file=sys.stderr)
            return 1
        if not SITE_FACTS.is_file() or SITE_FACTS.read_text(encoding="utf-8") != text:
            print(f"{SITE_FACTS} is stale — run `make site-facts`", file=sys.stderr)
            return 1
        print("site facts match the newest snapshot")
        return 0

    if problems:
        for problem in problems:
            print(f"refusing to publish: {problem}", file=sys.stderr)
        return 1

    SITE_FACTS.parent.mkdir(parents=True, exist_ok=True)
    SITE_FACTS.write_text(text, encoding="utf-8")
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    for path in (health_of(facts),):
        target = SITE_DATA / path.name
        if not target.is_file() or target.read_bytes() != path.read_bytes():
            target.write_bytes(path.read_bytes())
            print(f"copied {path.name} into site/lib/data/")
    age = (dt.date.today() - dt.date.fromisoformat(facts["as_of"])).days
    print(f"wrote {SITE_FACTS.relative_to(ROOT.parent)} — {facts['as_of']}, "
          f"{facts['subnets_read']} subnets read, {facts['tao_per_epoch']} τ/ep, {age}d old")
    return 0


def health_of(facts: dict) -> Path:
    return ROOT / "data" / facts["sources"]["health"]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
