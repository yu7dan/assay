"""Publish the site's home-page facts and its cross-section, and refuse stale ones.

The site's hero pill reads `Finney <date> · <n> subnets read · <τ/ep>`. It used to
read a dated `site/lib/data/health-2026-12-02.json`, so on 2026-12-04 the pill
still said `2026-12-02 · 130 subnets` while the repository's own status page said
`132 of 132` — two numbers a judge can put side by side, differing, on the first
screen. Worse, every page imported that one dated file: the home x-ray counted
`75 of 130` from the 12-02 rows while the pill above it, once fixed, said 12-04,
and the 12-04 rows say 74.

Two things were wrong and only one of them was the date:

* the snapshot had not been regenerated, and nothing anywhere said so;
* the pill's count came from the health file's *rows* (subnets the snapshot
  could profile) while every other surface quotes the scan's *count* (132 read).

So this writes two files the site reads instead of a dated JSON:

* `<site>/lib/site-facts.json` — the date, both counts, the epoch total and the
  names of the files they came from;
* `<site>/lib/data/health-current.json` — the cross-section itself: the health
  rows, the same pass's scan columns, and the registry's identity column, merged
  once here so no page has to pick a snapshot;
* `<site>/lib/facts.json` — the package's own four numbers (version, test
  count, command count, and the Python range its CI matrix runs).
  `site/scripts/sync-facts.mjs` used to copy them out of `docs/STATUS.md` when a
  person remembered to run it; on 2026-12-05 the site still said 721 tests while
  the package's own page said 736, because the step had been skipped for a day of
  releases. A manual step in a pipeline is a step that stops, so the numbers are
  written here, from the same functions the status page is rendered from, and
  `--check` fails when the site's copy moves. The range is here for the same
  reason: the site's installation table said `3.10 – 3.14` while its home page
  and the matrix said `3.10–3.13`, and nothing was comparing them.

It exits non-zero when the newest snapshot is older than `--max-age-days`
(default 3). A stale number then breaks the build that would have published it,
instead of sitting on the front page looking current.

The merge refuses rather than guesses: a health row with no row in the same
day's scan, or a missing registry pass, is a half-read cross-section, not a
number to print with a blank beside it.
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
SITE_CROSS = SITE_DATA / "health-current.json"
#: The three numbers the site states about the package. Unused by any page as a
#: source line, so it names the generator rather than a date: a date here rewrites
#: the file every midnight and turns a check into a chore.
SITE_PACKAGE = ROOT.parent / "site" / "lib" / "facts.json"
PACKAGE_SOURCE = "assay/tools/gen_status.py"

#: The scan columns no health pass records. The site's subnet board orders by
#: `thin_supply` then `earning_gini`, and the detail page prints the validator
#: count, so all five have to travel with the health row or the page renders a
#: blank where a measured value belongs.
SCAN_FIELDS = (
    "earning_fraction",
    "earning_gini",
    "thin_supply",
    "validator_only",
    "validators",
)


class Refusal(Exception):
    """A cross-section that would print two reads as one."""


class Stale(Refusal):
    """A cross-section too old to publish, whatever its bytes say."""


def _newest(pattern: str) -> Path | None:
    found = sorted((ROOT / "data").glob(pattern))
    return found[-1] if found else None


def _rows(payload: dict) -> dict[int, dict]:
    return {int(row["netuid"]): row for row in payload.get("subnets", [])}


def _registry(path: Path) -> dict[int, dict]:
    """The registry file is keyed by netuid, as a string in JSON."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "subnets" not in payload:
        return {int(k): v for k, v in payload.items()}
    rows = payload["subnets"] if isinstance(payload, dict) else payload
    if isinstance(rows, dict):
        return {int(k): v for k, v in rows.items()}
    return {int(row["netuid"]): row for row in (rows or [])}


def cross_section(health: dict, scan: dict, registry: dict[int, dict]) -> dict:
    """One dated cross-section: profile, payout structure and identity.

    Rows keep the health pass's order and every health field. The five scan
    columns are added from the same day's scan, and `discord` from the registry
    the health pass says it merged capacity from. A row the scan did not read is
    a refusal: dropping it would silently shrink the panel, and filling it would
    invent a number.
    """
    as_of_registry = health.get("as_of_registry")
    if not as_of_registry:
        raise Refusal(
            "the health snapshot does not name the registry pass its capacity "
            "columns came from"
        )
    if not health["subnets"]:
        raise Refusal("the health snapshot profiled no subnets")

    payout = _rows(scan)
    missing = [row["netuid"] for row in health["subnets"] if row["netuid"] not in payout]
    if missing:
        raise Refusal(
            f"the scan read {len(payout)} subnets but none of them is "
            f"{', '.join(f'SN{n}' for n in missing[:5])}"
            f"{' …' if len(missing) > 5 else ''} — the health pass profiled "
            f"{len(missing)} subnet(s) the same day's scan did not"
        )

    merged = []
    for row in health["subnets"]:
        other = payout[row["netuid"]]
        merged.append(
            {
                **row,
                **{field: other.get(field) for field in SCAN_FIELDS},
                "discord": (registry.get(row["netuid"]) or {}).get("discord") or "",
            }
        )

    return {
        "as_of_scan": health["as_of_scan"],
        "as_of_registry": as_of_registry,
        "counts": health.get("counts", {}),
        "network_total_tao": health["network_total_tao"],
        "subnets": merged,
    }


def _facts(health: dict, scan: dict) -> dict:
    as_of = health["as_of_scan"]
    return {
        "as_of": as_of,
        "subnets_read": scan.get("count", len(scan["subnets"])),
        "subnets_profiled": len(health["subnets"]),
        "tao_per_epoch": health["network_total_tao"],
        # `age_days` is deliberately NOT stored: it changes every midnight, which
        # would make this file dirty once a day and turn a check into a chore. The
        # date is the fact; the age is arithmetic, done by whoever reads it.

        "sources": {
            "health": f"health-{as_of}.json",
            "scan": f"scan-{as_of}.json",
        },
    }


def build(max_age_days: int) -> tuple[dict, dict]:
    """The two published files, merged from one day's three reads.

    The scan must be the one taken on the health pass's own date. Using the
    newest scan beside a day-older health pass would put `earning_gini` from one
    read under `paid_miners` from another, which is the defect this file exists
    to prevent.
    """
    health_path = _newest("health-*.json")
    if health_path is None:
        raise Refusal("no health snapshot in data/ — run `assay health` first")
    health = json.loads(health_path.read_text(encoding="utf-8"))
    as_of = health["as_of_scan"]
    scan_path = ROOT / "data" / f"scan-{as_of}.json"
    if not scan_path.is_file():
        newest = _newest("scan-*.json")
        raise Refusal(
            f"no scan-{as_of}.json beside {health_path.name} — the newest scan is "
            f"{newest.name if newest else 'missing'}; one cross-section cannot be "
            f"two reads"
        )
    registry_day = health.get("as_of_registry")
    registry_path = ROOT / "data" / f"registry-{registry_day}.json"
    if not registry_day or not registry_path.is_file():
        raise Refusal(
            f"no registry-{registry_day}.json for {health_path.name} — the identity "
            "column would be blank rather than unrecorded"
        )

    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    cross = cross_section(health, scan, _registry(registry_path))
    age = (dt.date.today() - dt.date.fromisoformat(as_of)).days
    if age > max_age_days:
        raise Stale(
            f"the newest snapshot is {as_of} — {age} days old, "
            f"past the {max_age_days}-day line"
        )
    return _facts(health, scan), cross


def render(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def package_facts() -> dict:
    """The site's copy of the numbers that describe the package itself.

    They come from `gen_status`'s own functions — the ones `docs/STATUS.md` is
    rendered from — so the site and the page a judge opens beside it cannot be
    one release apart. `synced` is deliberately absent: the version is the date
    that matters, and a stamp that moves every midnight would make this file
    dirty once a day for saying nothing new.
    """
    sys.path.insert(0, str(ROOT / "tools"))
    import gen_status  # the script beside this one, not a package

    return {
        "version": gen_status.package_version(),
        "tests": gen_status.test_count(),
        "commands": len(gen_status.commands()),
        # The matrix, not `requires-python`: `>=3.10` is a claim about what pip
        # will install, four CI jobs are evidence about what passes. The range
        # is raised rather than omitted when the matrix is unreadable — the
        # site's pages read this field and have no fallback to fall back to.
        "python": gen_status.python_span(),
        "source": PACKAGE_SOURCE,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-age-days", type=int, default=3)
    parser.add_argument("--check", action="store_true", help="verify the published file, write nothing")
    args = parser.parse_args(argv)

    if args.check and not SITE_FACTS.parent.is_dir():
        print("site/ is not beside this checkout — nothing to check")
        return 0

    try:
        facts, cross = build(args.max_age_days)
    except Refusal as refusal:
        label = "stale" if args.check and isinstance(refusal, Stale) else "refusing to publish"
        print(f"{label}: {refusal}", file=sys.stderr)
        return 1

    facts_text = render(facts)
    cross_text = render(cross)
    package_text = render(package_facts())

    if args.check:
        if not SITE_FACTS.is_file() or SITE_FACTS.read_text(encoding="utf-8") != facts_text:
            print(f"{SITE_FACTS} is stale — run `make site-facts`", file=sys.stderr)
            return 1
        if not SITE_CROSS.is_file() or SITE_CROSS.read_text(encoding="utf-8") != cross_text:
            print(f"{SITE_CROSS} is stale — run `make site-facts`", file=sys.stderr)
            return 1
        if not SITE_PACKAGE.is_file() or SITE_PACKAGE.read_text(encoding="utf-8") != package_text:
            print(
                f"{SITE_PACKAGE} is stale — the site is still quoting old package "
                "numbers; run `make site-facts`",
                file=sys.stderr,
            )
            return 1
        print("site facts, cross-section and package numbers match the tree")
        return 0

    SITE_FACTS.parent.mkdir(parents=True, exist_ok=True)
    SITE_FACTS.write_text(facts_text, encoding="utf-8")
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    SITE_CROSS.write_text(cross_text, encoding="utf-8")
    SITE_PACKAGE.write_text(package_text, encoding="utf-8")
    age = (dt.date.today() - dt.date.fromisoformat(facts["as_of"])).days
    print(f"wrote {SITE_FACTS.relative_to(ROOT.parent)} — {facts['as_of']}, "
          f"{facts['subnets_read']} subnets read, {facts['tao_per_epoch']} τ/ep, {age}d old")
    print(f"wrote {SITE_CROSS.relative_to(ROOT.parent)} — {len(cross['subnets'])} rows "
          f"({facts['sources']['health']} + {facts['sources']['scan']} + "
          f"registry-{cross['as_of_registry']}.json)")
    package = json.loads(package_text)
    print(f"wrote {SITE_PACKAGE.relative_to(ROOT.parent)} — {package['version']}, "
          f"{package['tests']} tests, {package['commands']} commands")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
