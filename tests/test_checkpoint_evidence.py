"""The submission record's evidence is a run, not a recollection.

`docs/checkpoint-1.md` is the document a judge reads before running anything, and
its evidence was typed by hand. It drifted in three directions at once: the
three-tier table said `sybil_farm 0.551 … 0.067` where the mechanisms produce
0.556 … 0.113, the pasted terminal snippet counted "4 of 7 scenarios broke" where
five do, and it printed `PASS  noise_flood … noise share <= 0.05 … 0.121` — a
pass beside a value that fails the criterion printed next to it.

The last one is the shape worth testing for, not just the numbers: a block that
contradicts itself internally is wrong no matter which version wrote it. So these
tests check agreement between the parts of the block — the rows and their own
summary, the rows and their own detail lines, the two tables that make the same
claim on two pages — and only then the specific numbers.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / "docs" / "checkpoint-1.md"
STATUS = ROOT / "docs" / "STATUS.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package


def block(text: str, open_marker: str, close_marker: str) -> str:
    match = re.search(
        re.escape(open_marker) + r"(.*?)" + re.escape(close_marker), text, re.DOTALL
    )
    assert match, f"markers {open_marker} … {close_marker} are gone"
    return match.group(1)


def run_block() -> str:
    return block(CHECKPOINT.read_text(), gen_status.CP_RUN_OPEN, gen_status.CP_RUN_CLOSE)


def tiers_block() -> str:
    return block(
        CHECKPOINT.read_text(), gen_status.CP_TIERS_OPEN, gen_status.CP_TIERS_CLOSE
    )


def test_the_generator_still_finds_its_markers():
    assert gen_status.render_checkpoint()


def test_the_summary_counts_the_rows_above_it():
    """The old block said "4 of 7" over five FAIL rows."""
    text = run_block()
    rows = [
        line
        for line in text.splitlines()
        if re.match(r"\s+(HELD|THROUGH|NOT MODELLED)\s{2,}\w", line)
    ]
    fails = sum(1 for line in rows if line.strip().startswith("THROUGH"))
    total = len(rows)
    assert fails == 5, f"expected 5 failures in the suite, read {fails}"
    assert total == 7, f"expected 7 scenarios, read {total}"
    assert f"{fails} of {total} scenarios measured past the line" in text


def test_every_failure_named_in_the_summary_has_a_detail_line():
    """`5 of 7 …:` promises five explanations; the block must print five."""
    text = run_block()
    failures = re.findall(r"^\s+THROUGH\s{2,}(\w+)", text, re.MULTILINE)
    explained = re.findall(r"^\s+✗\s+(\w+)", text, re.MULTILINE)
    assert explained == failures


def test_no_row_passes_a_value_that_fails_its_own_criterion():
    """The defect that started this: `PASS … <= 0.05 … 0.121`.

    Reads the printed criterion rather than re-deriving it from the code — the
    point is that the block is internally consistent, whatever generates it.
    """
    for line in run_block().splitlines():
        if "HELD" not in line or "<=" not in line:
            continue
        criterion = re.search(r"<=\s*([0-9.]+)", line)
        value = re.search(r"([0-9.]+)\s*$", line)
        assert criterion and value, line
        assert float(value.group(1)) <= float(criterion.group(1)), line


def test_the_two_tables_are_one_table():
    """The same claim on two pages has to be the same numbers."""
    assert tiers_block().strip() == block(
        STATUS.read_text(), gen_status.TIERS_OPEN, gen_status.TIERS_CLOSE
    ).strip()


def test_the_withdrawn_numbers_have_not_come_back():
    """0.551 and 0.067 were never measured by the shipped mechanisms.

    Scoped to the two evidence blocks: the prose above them quotes the old values
    on purpose, because a record that quietly replaces a number is harder to
    trust than one that says which number it replaced.
    """
    for text in (run_block(), tiers_block()):
        assert "0.551" not in text
        assert "0.067" not in text
