#!/usr/bin/env python
"""Copy `reports/` into the site that serves it, and refuse a copy that lies.

`site/` is deployed alone, so a report that is not in `site/reports/` is not
public. The copy was done by hand, one file at a time, and the failure mode is
silent: the page arrives, the CSV it links does not, and the link 404s on a
site whose whole argument is that its numbers are checkable. A page published
without its export is worse than a page published late.

So this copies every report artefact and then asserts, in the destination, two
things about what it landed:

1. Every structure page has the three files it names beside it (its markdown,
   its series CSV, the CSV's column dictionary).
2. Every page that cites a hash — `series-<date>.csv … has sha256 <64 hex>` —
   is published beside a CSV whose bytes hash to exactly that. The citation is
   the only join between a page and its evidence, and until 0.9.43 nothing
   checked it: a page and a CSV from two different runs can both arrive intact
   and still contradict each other, which is the defect this project exists to
   complain about. Pages written before the citation existed (2026-12-01) cite
   nothing and are noted, not failed — a rule invented for the new layout must
   not retroactively invalidate the record.

Exit 1 on any mismatch, listing what is wrong. Exit 0 otherwise.

    make publish-reports
    python tools/publish_reports.py --source reports --dest ../site/reports
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SOURCE = HERE / "reports"
DEST = HERE.parent / "site" / "reports"

# The artefacts the site serves, by name. `reports/` also holds a README and
# superseded copies; a directory copy would publish those too.
PATTERNS = (
    re.compile(r"^structure-\d{4}-\d{2}-\d{2}\.(html|md)$"),
    re.compile(r"^series-\d{4}-\d{2}-\d{2}\.(csv|columns\.md)$"),
    re.compile(r"^network-\d{4}-\d{2}-\d{2}\.html$"),
)

# One sentence, written by `history.citation()` and printed by both renderers:
#     date: series-2026-12-03.csv — 372 rows, last block 9,7xx,xxx — has sha256 c0…
# The gap is short and carries no full stop; the cap stops a malformed page from
# matching across paragraphs and accidentally pairing one page with another's
# export.
CITATION = re.compile(
    r"(series-(\d{4}-\d{2}-\d{2})\.csv)[^.]{0,120}?has sha256 ([0-9a-f]{64})"
)


def cited_export(page_text: str) -> tuple[str, str] | None:
    """The export a page says it was computed from, and the hash it claims.

    `None` means the page cites nothing — true of every page written before the
    citation existed, and of any page whose renderer lost it.
    """
    match = CITATION.search(page_text)
    if not match:
        return None
    return match.group(1), match.group(3)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def copy_reports(source: Path, dest: Path) -> list[str]:
    """Copy the publishable artefacts; return the names that landed."""
    if not source.is_dir():
        raise FileNotFoundError(f"no reports directory at {source}")
    dest.mkdir(parents=True, exist_ok=True)

    # A `.md` with no `.html` beside it is an early record kept for the
    # repository, not a page the site serves: `structure-2026-11-30.md` predates
    # the panel. Publish the pairs, not the leftovers.
    published_dates = {p.stem.split("-", 1)[1] for p in source.glob("structure-*.html")}

    copied = []
    for path in sorted(source.iterdir()):
        if not path.is_file() or not any(p.match(path.name) for p in PATTERNS):
            continue
        if path.name.startswith("structure-") and path.suffix == ".md":
            if path.stem.split("-", 1)[1] not in published_dates:
                continue
        shutil.copy2(path, dest / path.name)
        copied.append(path.name)
    return copied


def verify(dest: Path) -> tuple[list[str], list[str]]:
    """Check the published set in `dest` against itself.

    Returns `(problems, notes)`. A problem is a page whose evidence is absent or
    contradicts it; a note is something true and worth seeing that is not a
    defect (a legacy page that cites nothing, a network page that has no export
    because it is a different measurement).
    """
    problems: list[str] = []
    notes: list[str] = []

    for page in sorted(dest.glob("structure-*.html")):
        date = page.stem.split("-", 1)[1]
        for name in (
            f"structure-{date}.md",
            f"series-{date}.csv",
            f"series-{date}.columns.md",
        ):
            if not (dest / name).exists():
                problems.append(f"{page.name} names {name}, which is not beside it")

    for page in sorted(list(dest.glob("structure-*.html")) + list(dest.glob("structure-*.md"))):
        citation = cited_export(page.read_text(encoding="utf-8", errors="replace"))
        if citation is None:
            notes.append(f"{page.name} cites no export (written before the citation existed)")
            continue
        csv_name, claimed = citation
        csv_path = dest / csv_name
        if not csv_path.exists():
            problems.append(f"{page.name} cites {csv_name}, which is not beside it")
            continue
        actual = sha256_bytes(csv_path.read_bytes())
        if actual != claimed:
            problems.append(
                f"{page.name} cites {csv_name} sha256 {claimed[:16]}… "
                f"but the copy beside it hashes to {actual[:16]}…"
            )

    return problems, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--dest", type=Path, default=DEST)
    parser.add_argument(
        "--quiet", action="store_true", help="print only problems and the summary line"
    )
    args = parser.parse_args(argv)

    try:
        copied = copy_reports(args.source, args.dest)
    except FileNotFoundError as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2

    problems, notes = verify(args.dest)

    if not args.quiet:
        for name in copied:
            print(f"  {name}")
        for note in notes:
            print(f"  note: {note}")
    print(f"{len(copied)} file(s) copied to {args.dest}")

    if problems:
        print("\nthe page and its evidence did not travel together:", file=sys.stderr)
        for line in problems:
            print(f"  {line}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
