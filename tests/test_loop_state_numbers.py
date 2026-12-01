"""The loop's own standing table must not be typed by hand again.

`docs/LOOP-STATE.md` opens by saying that a stale claim in it makes the next
iteration act on a lie. Under that paragraph sat a hand-written table reading
version 0.9.9, 403 tests and "122 chain reads, 4 full passes" while the tree was
at 0.9.19 and the committed CSV held 152 reads across 31 subnets. Fourteen
releases of drift, in the file that warns about drift.

The numbers are now spliced in by `tools/gen_status.py` between `gen:live`
markers and `make status-check` fails when they disagree with the tree. These
tests hold the two halves of that: the markers still exist where the generator
looks, and the version inside the block is the package's own.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOOP = ROOT / "docs" / "LOOP-STATE.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package


def live_block() -> str:
    text = LOOP.read_text()
    assert gen_status.LIVE_OPEN in text and gen_status.LIVE_CLOSE in text
    return re.search(
        re.escape(gen_status.LIVE_OPEN) + r"(.*?)" + re.escape(gen_status.LIVE_CLOSE),
        text,
        re.DOTALL,
    ).group(1)


def test_the_generator_still_finds_its_markers():
    assert gen_status.render_loop()


def test_the_block_reports_the_package_version_not_a_remembered_one():
    from assay import __version__

    assert f"| Version | v{__version__} |" in live_block()


def test_the_evidence_row_counts_the_committed_csv_not_the_recorder():
    """A check that reads ~/.cache passes here and fails on a stranger's machine."""
    block = live_block()
    series = sorted((ROOT / "reports").glob("series-*.csv"))
    assert series, "no committed series to count"
    rows = [r for r in series[-1].read_text().splitlines()[1:] if r.strip()]
    assert f"{len(rows)} chain reads" in block


def test_the_old_hand_typed_counts_are_gone():
    text = LOOP.read_text()
    for stale in ("| tests | 403", "**122 chain reads**", "**0.9.9, tag `v0.9.9`**"):
        assert stale not in text, f"hand-typed number came back: {stale}"
