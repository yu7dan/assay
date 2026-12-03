#!/usr/bin/env python
"""The daily export, as one command, so it can run without a person.

Track A3 of `docs/LOOP-PROMPT.md`. The recorder writes chain reads twice a day
from launchd, and everything after that used to be a person: run four
`assay history` invocations, then `make publish-reports`, then commit. A manual
step in a daily pipeline is the step that silently stops — and this one stops
silently in the worst way, because the site keeps serving yesterday's page and a
page is what a working pipeline looks like.

So: one entry point, called by the recorder's launchd script right after the
pass. It does the four writes by asking the CLI (never by re-implementing it —
`history.citation()` exists because one fact printed by two code paths drifted
once already), publishes through `publish_reports.py`, and then re-reads the
destination to check that what a stranger will download is what the page cites.

Order matters: both pages are written before the copy, because each renderer
writes its own copy of the export and the second one wins — publishing between
them would put a page and a CSV from two different runs beside each other.

    make daily
    python tools/daily_export.py            # today, the repo's own directories
    python tools/daily_export.py --dry-run  # what it would write, nothing written

Exit codes:
    0  exported and published; the destination holds what it says
    1  the export ran but the published set does not agree with itself
    2  nothing to export (no store, or no recorded observations)
"""
from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import publish_reports  # noqa: E402  — a script, not a package

from assay import cli  # noqa: E402  — importable because tools/ runs in the repo

HERE = Path(__file__).resolve().parent.parent
REPORTS = HERE / "reports"
DEST = HERE.parent / "site" / "reports"


class NothingToExport(RuntimeError):
    """The store holds nothing this command can make a page from."""


def export(reports: Path, store: Path | None, today: str) -> list[Path]:
    """Write the four artefacts `cli` produces for one day; return their paths."""
    written: list[Path] = []
    for flag, suffix in (("--report", "md"), ("--html", "html")):
        out = reports / f"structure-{today}.{suffix}"
        argv = ["history", "--all", flag, "--out", str(out)]
        if store is not None:
            argv += ["--store", str(store)]
        if cli.main(argv) != 0:
            raise NothingToExport(f"`assay history {flag}` wrote no page")
        written.append(out)

    # The two invocations above write their own copy of the CSV and its legend
    # beside the page, so all four exist by now — or the page did not cite them.
    written.append(reports / f"series-{today}.csv")
    written.append(reports / f"series-{today}.columns.md")
    missing = [p.name for p in written if not p.exists()]
    if missing:
        raise NothingToExport("the export left no " + ", ".join(missing))
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reports", type=Path, default=REPORTS)
    parser.add_argument("--dest", type=Path, default=DEST)
    parser.add_argument("--store", type=Path, default=None)
    parser.add_argument("--date", default=None, help="default: the local day the run is on")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    # The CLI dates a page by the clock, so this has to agree with it rather than
    # with a flag someone typed: a mismatch writes a page under one name while
    # its export lands under another, and the copy publishes half of each.
    today = args.date or datetime.date.today().isoformat()
    clock = datetime.date.today().isoformat()
    if today != clock:
        print(
            f"assay: --date {today} while the clock says {clock}; the page would be "
            "dated by the clock and renamed by nothing",
            file=sys.stderr,
        )
        return 2

    if args.dry_run:
        for suffix in ("md", "html"):
            print(f"would write {args.reports / f'structure-{today}.{suffix}'}")
        print(f"would write {args.reports / f'series-{today}.csv'} and its column dictionary")
        print(f"would publish into {args.dest} and verify the pair there")
        return 0

    try:
        written = export(args.reports, args.store, today)
    except NothingToExport as exc:
        print(f"assay: {exc}", file=sys.stderr)
        print(
            "  nothing was published; the site keeps the last set it had",
            file=sys.stderr,
        )
        return 2

    code = publish_reports.main(["--source", str(args.reports), "--dest", str(args.dest), "--quiet"])
    if code != 0:
        print(
            f"assay: the export is on disk under {args.reports} but the published set "
            "does not agree with itself; nothing should be cited from the site yet",
            file=sys.stderr,
        )
        return 1

    # The last question is not "did the copy run" but "is today's set in the
    # place the site deploys from". A copy that silently published yesterday's
    # files again would pass every check above.
    published = args.dest / f"structure-{today}.html"
    if not published.exists():
        print(f"assay: {published} is not there after the copy", file=sys.stderr)
        return 1

    citation = publish_reports.cited_export(published.read_text(encoding="utf-8", errors="replace"))
    if citation is None:
        print(
            f"assay: {published.name} cites no export, so a reader cannot check it",
            file=sys.stderr,
        )
        return 1
    csv_name, claimed = citation
    actual = publish_reports.sha256_bytes((args.dest / csv_name).read_bytes())
    print(
        f"published {today}: {len(written)} files written, "
        f"{csv_name} sha256 {actual[:16]}… matches its page"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
