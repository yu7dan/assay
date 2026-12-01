#!/usr/bin/env python
"""Copy `reports/` into the site that serves it, and refuse a partial copy.

`site/` is deployed alone, so a report that is not in `site/reports/` is not
public. The copy was done by hand, one file at a time, and the failure mode is
silent: the page arrives, the CSV it links does not, and the link 404s on a
site whose whole argument is that its numbers are checkable. A page published
without its export is worse than a page published late.

So this copies every report artefact and then asserts, in the destination, that
each structure page has the three files it names beside it. Exit 1 on a
mismatch, listing what is missing.

    make publish-reports
"""
from __future__ import annotations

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


def main() -> int:
    if not SOURCE.is_dir():
        print(f"assay: no reports directory at {SOURCE}", file=sys.stderr)
        return 2
    DEST.mkdir(parents=True, exist_ok=True)

    # A `.md` with no `.html` beside it is an early record kept for the
    # repository, not a page the site serves: `structure-2026-11-30.md` predates
    # the panel. Publish the pairs, not the leftovers.
    published_dates = {
        p.stem.split("-", 1)[1] for p in SOURCE.glob("structure-*.html")
    }

    copied = []
    for path in sorted(SOURCE.iterdir()):
        if not path.is_file() or not any(p.match(path.name) for p in PATTERNS):
            continue
        if path.suffix == ".md" and path.name.startswith("structure-"):
            if path.stem.split("-", 1)[1] not in published_dates:
                continue
        shutil.copy2(path, DEST / path.name)
        copied.append(path.name)

    # What the pages promise. A structure page names its CSV and its column
    # dictionary in the text, so all three have to land together.
    missing: list[str] = []
    for page in sorted(DEST.glob("structure-*.html")):
        date = page.stem.split("-", 1)[1]
        for name in (
            f"structure-{date}.md",
            f"series-{date}.csv",
            f"series-{date}.columns.md",
        ):
            if not (DEST / name).exists():
                missing.append(f"{page.name} names {name}")

    for name in copied:
        print(f"  {name}")
    print(f"{len(copied)} file(s) copied to {DEST.relative_to(HERE.parent)}")

    if missing:
        print("\nthe page and its export did not travel together:", file=sys.stderr)
        for line in missing:
            print(f"  {line}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
