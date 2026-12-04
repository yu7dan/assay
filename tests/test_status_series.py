"""docs/STATUS.md has to say the panel exists, and count it from the rows.

The page listed five evidence sections — A, B, C, D, D, E — and two of them
carried the same letter while none of them mentioned the one asset in this
project that cannot be copied out of the code: 30 subnets read twice a day
since 2026-11-28. A reader of the status page learned the harness had been
tested and never learned anything had been observed twice.

The section is spliced by `tools/gen_status.py` between `gen:series` markers,
from the committed CSV and the report beside it — not from `~/.cache/assay/history`,
which would pass here and fail everywhere else. These tests hold both halves:
the markers the generator looks for still exist, and every cell inside them is
the number the CSV actually produces.
"""

from __future__ import annotations

import csv
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "STATUS.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package


def series_block() -> str:
    text = PAGE.read_text()
    assert gen_status.SERIES_OPEN in text and gen_status.SERIES_CLOSE in text
    return re.search(
        re.escape(gen_status.SERIES_OPEN) + r"(.*?)" + re.escape(gen_status.SERIES_CLOSE),
        text,
        re.DOTALL,
    ).group(1)


def csv_rows() -> list[dict]:
    newest = sorted((ROOT / "reports").glob("series-*.csv"))[-1]
    with newest.open(newline="") as handle:
        return [row for row in csv.DictReader(handle) if row.get("netuid")]


def test_the_generator_still_finds_its_markers():
    assert gen_status.render()


def test_the_block_counts_the_committed_csv_not_the_recorder():
    """A count taken from ~/.cache passes here and fails on a stranger's machine."""
    rows = csv_rows()
    block = series_block()
    assert f"**{len(rows)}** chain reads" in block

    # The panel row is a store count until the export carries the registry size,
    # and a ratio from 0.9.47 on. Either way both numbers come from the rows:
    # the numerator is the widest pass, the denominator the `network_subnets`
    # column, which is the registry the pass itself recorded.
    subnets = len({r["netuid"] for r in rows})
    by_pass: dict[str, int] = {}
    for row in rows:
        by_pass[row.get("pass", "")] = by_pass.get(row.get("pass", ""), 0) + 1
    registered = max(
        (int(r["network_subnets"]) for r in rows if (r.get("network_subnets") or "").isdigit()),
        default=None,
    )
    if registered is None:
        assert f"**{subnets}** subnets recorded" in block
    else:
        assert f"**{max(by_pass.values())} of {registered}**" in block


def test_every_read_is_accounted_for_in_the_pass_split():
    """Full passes plus the earlier ones have to add up to the rows, not to a
    plausible-looking number near them."""
    shape = gen_status.series_shape()
    assert shape is not None
    assert shape["full_passes"] * shape["full_size"] + shape["stray_reads"] == shape["reads"]
    # Every pass is either a full one or a smaller one. The assertion used to
    # allow for exactly one smaller pass, which was true of a 30-subnet panel
    # with a single earlier record and false the moment a whole-network pass
    # landed beside nine half-day passes: 10 passes, 1 full, 9 smaller.
    assert shape["passes"] == shape["full_passes"] + shape["small_passes"]


def test_the_window_is_the_csv_window():
    rows = csv_rows()
    stamps = [
        datetime.strptime(r["observed_at_utc"], "%Y-%m-%dT%H:%MZ") for r in rows
    ]
    block = series_block()
    first = min(stamps).strftime("%Y-%m-%dT%H:%MZ")
    last = max(stamps).strftime("%Y-%m-%dT%H:%MZ")
    assert f"{first} → {last}" in block
    days = round((max(stamps) - min(stamps)).total_seconds() / 86_400, 1)
    assert f"({days} days)" in block


def test_the_block_range_is_the_csv_block_range():
    rows = csv_rows()
    blocks = [int(r["block"]) for r in rows if r.get("block", "").isdigit()]
    block = series_block()
    assert f"{min(blocks):,} → {max(blocks):,}" in block


def test_the_report_it_names_exists_and_is_credited_to_its_own_version():
    """The page was written by the release that generated it, which is not
    necessarily the release in the tree — so the version is read off the report,
    not off __init__.py."""
    block = series_block()
    named = re.search(r"`reports/(structure-[\d-]+\.md)`", block)
    assert named, block
    report = ROOT / "reports" / named.group(1)
    assert report.exists()
    assert report.with_suffix(".html").exists()
    written = re.search(r"assay-bittensor (\d+\.\d+\.\d+)", report.read_text()).group(1)
    assert f"written by v{written}" in block


def test_the_evidence_letters_are_each_used_once():
    """It ran A, B, C, D, D, E. Two sections with one letter is how a document
    stops being an ordered list of evidence."""
    letters = re.findall(r"^## Evidence ([A-Z]) — ", PAGE.read_text(), re.MULTILINE)
    assert letters, "no evidence sections found"
    assert len(letters) == len(set(letters)), f"duplicate evidence letter: {letters}"
    assert letters == sorted(letters), f"evidence sections out of order: {letters}"
