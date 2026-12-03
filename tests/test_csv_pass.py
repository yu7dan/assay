"""The CSV has to state which recording pass each row came from.

The report prints a split — "182 chain reads … 180 in the 6 full passes, 2 in
the earlier record" — and the export beside it is described as the rows that
number was computed from. It was not: a pass is a run of reads within twenty
minutes, that constant lives in `history.py`, and `observed_at_utc` is rounded
to the minute, so a reader holding only the file had to invent a threshold and
guess the rounding before the split came back out. Inventing a threshold is the
one thing this project does not let a reader do.

So the grouping is a column now. These tests hold both halves of that claim:
the column matches the rule the report actually uses, and the committed export
reproduces the numbers on the page beside it with no store and no code.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from assay import history as H

ROOT = Path(__file__).resolve().parents[1]


def obs(netuid: int, ts: float, name: str = "TestSubnet") -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=ts,
        block=int(ts),
        network="finney",
        name=name,
        registered_miners=200,
        validators=10,
        earning_miners=10,
        earning_fraction=0.05,
        earning_gini=0.3,
        top1_of_earning=0.2,
        incentive_gini_all=0.9,
        earning_uids=tuple(range(1, 11)),
    )


def rows_of(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def test_every_row_carries_the_pass_the_store_grouped_it_into(tmp_path):
    """One pass is reads minutes apart; the column has to say so, per row."""
    base = 1_795_881_000.0
    # pass 1: two reads a minute apart; pass 2: three reads; pass 3: one read.
    H.record([obs(64, base), obs(8, base + 60)], store=tmp_path, min_interval=0)
    H.record(
        [obs(64, base + 43_200), obs(8, base + 43_260), obs(28, base + 43_320)],
        store=tmp_path,
        min_interval=0,
    )
    H.record([obs(64, base + 86_400)], store=tmp_path, min_interval=0)

    rows = rows_of(H.render_csv(store=tmp_path))
    sizes: dict[str, int] = {}
    for row in rows:
        assert row["pass"], "every row is in a pass"
        sizes[row["pass"]] = sizes.get(row["pass"], 0) + 1

    assert sizes == {"1": 2, "2": 3, "3": 1}
    # And it is the module's own grouping, not a second rule that happens to agree.
    assert [p.size for p in H.passes(store=tmp_path)] == [2, 3, 1]


def test_the_column_numbers_passes_from_one_in_time_order(tmp_path):
    """A pass number is an index into the store's time line."""
    H.record([obs(64, 0.0)], store=tmp_path, min_interval=0)
    H.record([obs(64, 86_400.0), obs(8, 86_401.0)], store=tmp_path, min_interval=0)
    rows = rows_of(H.render_csv(store=tmp_path))
    assert [(r["netuid"], r["pass"]) for r in rows] == [("8", "2"), ("64", "1"), ("64", "2")]


def test_a_narrowed_export_keeps_the_store_numbers(tmp_path):
    """`--netuid 28 --csv` still says "pass 2", so it reads beside the full series."""
    H.record([obs(64, 0.0)], store=tmp_path, min_interval=0)
    H.record([obs(64, 86_400.0), obs(28, 86_460.0)], store=tmp_path, min_interval=0)

    whole = {
        r["netuid"] + r["observed_at_utc"]: r["pass"]
        for r in rows_of(H.render_csv(store=tmp_path))
    }
    narrow = rows_of(H.render_csv(store=tmp_path, netuids=[28]))
    assert len(narrow) == 1
    key = narrow[0]["netuid"] + narrow[0]["observed_at_utc"]
    assert whole[key] == narrow[0]["pass"] == "2"


def test_the_committed_export_reproduces_the_split_its_report_prints():
    """No store, no package internals: group by `pass` and the page's numbers return.

    This is the whole point of the column. If it ever disagrees with the report
    that cites it, this fails before a reader has to work out which is wrong.
    """
    series = sorted((ROOT / "reports").glob("series-*.csv"))[-1]
    report = series.parent / series.name.replace("series-", "structure-").replace(
        ".csv", ".md"
    )
    rows = [r for r in rows_of(series.read_text()) if r.get("netuid")]

    by_pass: dict[int, int] = {}
    for row in rows:
        number = int(row["pass"])
        by_pass[number] = by_pass.get(number, 0) + 1
    widest = max(by_pass.values())
    full = [size for size in by_pass.values() if size == widest]
    earlier = sum(size for size in by_pass.values() if size < widest)

    text = report.read_text()
    assert f"**{len(rows)}** chain reads" in text
    _each = " each" if len(full) > 1 else ""
    _label = f"{len(full)} pass" if len(full) == 1 else f"{len(full)} passes"
    assert f"**{_label}** of {widest} subnets{_each}" in text
    _full = f"{len(full)} full pass" if len(full) == 1 else f"{len(full)} full passes"
    assert f"{len(full) * widest} in the {_full}" in text
    assert earlier == len(rows) - len(full) * widest


def test_the_legend_says_what_the_pass_column_is():
    """The dictionary is the file's own legend; a column it omits is a column
    only the author can read."""
    assert "pass" in H.CSV_COLUMNS
    text = H.render_csv_dictionary("2026-12-02")
    assert "| `pass` |" in text
    assert "group the rows by it" in text


def test_the_page_generator_counts_the_column_not_a_second_threshold():
    """`tools/gen_status.py` carried PASS_GAP_MINUTES = 120 beside the module's
    twenty minutes — two rules for one fact, forty times apart. The page reads
    the column now; the fallback stays for exports written before it existed."""
    source = (ROOT / "tools" / "gen_status.py").read_text()
    assert 'row.get("pass")' in source
    assert re.search(r"if by_pass:\n\s+sized = ", source), "the column is not what the page counts"
