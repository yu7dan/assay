"""A dated report is not a document. The citation has to survive the rewrite.

The page has told a reader for several releases that "a citation of a number here
should name the block it was read at", and the markdown went further: the date
names the day, not a frozen file, because re-running the report later the same
day rewrites it. That was true, printed in one renderer, and impossible to act
on: a reader who cites `structure-2026-12-02` on Tuesday is citing a file that
will hold different numbers on Tuesday afternoon, and nothing on the page lets
them say *which* one they meant.

So the page now prints the sha256 of the export it is computed from, beside the
row count and the last block in that export. The reader recomputes it from the
file itself with `shasum`, no tool of ours installed — the same kind of check
this project accepts everywhere else.

These tests hold the property rather than the wording: the printed hash is the
hash of the bytes on disk (not of the trends, not of a pre-rewrite copy), the
row count is the file's, and the two renderers print one identical sentence.
"""

from __future__ import annotations

import datetime
import hashlib
import re
from pathlib import Path

import pytest

from assay import cli
from assay import history as H

ROOT = Path(__file__).resolve().parents[1]


def today() -> str:
    """The export is named for the day it was written, so the test asks the
    same question the CLI does rather than pinning a date that expires.
    This test failed on 2026-12-03 for exactly that reason: it named
    `series-2026-12-02.csv` and the exporter had moved on overnight."""
    return datetime.date.today().isoformat()


def obs(netuid: int, ts: float, *, block: int, name: str = "TestSubnet") -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=ts,
        block=block,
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


BASE = 1_795_881_000.0
#: Block heights per pass, so "last block" has one right answer per pass count
#: and a page printing some other pair of heights is visible rather than subtle.
BLOCKS = ((100, 101), (200, 201), (300, 301), (400, 401))


def record_pass(store: Path, index: int) -> None:
    """One pass: two subnets read a minute apart, twelve hours after the last."""
    t = BASE + index * 43_200
    lo, hi = BLOCKS[index]
    H.record(
        [obs(1, t, block=lo), obs(2, t + 60, block=hi)], store=store, min_interval=0
    )


def build_store(store: Path, *, passes: int = 3) -> None:
    """`passes` recordings of two subnets — six rows at the default."""
    for i in range(passes):
        record_pass(store, i)


def run_report(store: Path, out_dir: Path, *, html: bool, date: str = "2026-12-02") -> Path:
    suffix = "html" if html else "md"
    out = out_dir / f"structure-{date}.{suffix}"
    rc = cli.main(
        [
            "history",
            "--all",
            "--store",
            str(store),
            "--html" if html else "--report",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    return out


def citation_of(text: str, *, html: bool) -> str:
    """The one paragraph, without the markup around it."""
    start = text.index("A citation of this page should carry")
    tail = text[start:]
    end = tail.index("</p>") if html else tail.index("\n")
    return tail[:end].strip()


# --------------------------------------------------------------------------
# the hash is about the file


def test_the_hash_in_the_page_is_the_hash_of_the_file_beside_it(tmp_path):
    """The claim a reader can check, so the only claim worth making.

    Hashing the trends, the store, or a string built before the export was
    rewritten would print a perfectly plausible 64 hex characters that name
    nothing the reader holds.
    """
    store = tmp_path / "store"
    build_store(store)
    out = run_report(store, tmp_path, html=True)
    export = tmp_path / f"series-{today()}.csv"

    digest = hashlib.sha256(export.read_bytes()).hexdigest()
    page = out.read_text(encoding="utf-8")
    assert digest in page
    # And it is the hash of this file, not of some file: the row count beside it
    # is the export's own, header excluded.
    assert f"sha256 {digest}" in page
    assert "6 rows" in page


def test_the_row_count_and_last_block_are_the_export_s_not_the_trends(tmp_path):
    store = tmp_path / "store"
    build_store(store)
    out = run_report(store, tmp_path, html=True)
    page = out.read_text(encoding="utf-8")
    assert "6 rows, last block 301" in page


def test_more_reads_change_the_citation(tmp_path):
    """The warning is load-bearing, so it has to be true.

    Same file name, same day, one more pass: the page a reader cited in the
    morning and the page in the evening must not carry the same hash, or the
    hash is decoration.
    """
    store = tmp_path / "store"
    build_store(store)
    morning = run_report(store, tmp_path, html=True).read_text(encoding="utf-8")
    first = citation_of(morning, html=True)

    record_pass(store, 3)
    evening = run_report(store, tmp_path, html=True).read_text(encoding="utf-8")
    second = citation_of(evening, html=True)

    assert first != second
    assert "6 rows" in first and "8 rows" in second
    assert re.search(r"last block 301\b", first)
    assert re.search(r"last block 401\b", second)


# --------------------------------------------------------------------------
# one sentence, two renderers


def test_both_pages_print_the_same_citation(tmp_path):
    """0.9.20 and 0.9.22 were both 'the two pages drifted'. Not a third time.

    The sentence is produced once, by `history.citation`, and printed as-is by
    both renderers — so this asserts byte equality, not similarity.
    """
    store = tmp_path / "store"
    build_store(store)
    html_text = run_report(store, tmp_path / "html", html=True).read_text(encoding="utf-8")
    md_text = run_report(store, tmp_path / "md", html=False).read_text(encoding="utf-8")
    assert citation_of(html_text, html=True) == citation_of(md_text, html=False)


def test_the_citation_names_the_file_the_reader_has_and_how_to_check_it(tmp_path):
    store = tmp_path / "store"
    build_store(store)
    page = run_report(store, tmp_path, html=True).read_text(encoding="utf-8")
    name = f"series-{today()}.csv"
    assert name in citation_of(page, html=True)
    # A command that works without the tool that wrote the page.
    assert f"shasum -a 256 {name}" in page
    # And the warning that makes the hash necessary rather than decorative.
    assert "not a frozen document" in page


def test_the_stamp_names_the_local_offset_and_the_same_instant_in_utc(tmp_path):
    """`%Z` renders empty on this machine, so the footer said 08:21 to nobody.

    Every other timestamp on the page is UTC; a bare wall clock in the footer
    cannot be placed, which makes it useless to cite.
    """
    store = tmp_path / "store"
    build_store(store)
    page = run_report(store, tmp_path, html=True).read_text(encoding="utf-8")
    footer = page[page.index("Generated by assay-bittensor") :]
    assert re.search(r"on \d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{4}", footer)
    assert re.search(r"\(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z\)", footer)


def test_a_report_rendered_without_an_export_still_renders(tmp_path):
    """Direct API callers — tests, notebooks — have no CSV to hash."""
    from assay import render_report

    trend = H.Trend(
        netuid=1, name="Test", points=3, span_days=1.0, first_ts=0.0, last_ts=86400.0,
        earning_now=4, earning_then=10, top1_now=0.55, top1_then=0.2,
        gini_now=0.3, gini_then=0.3, retained_uids=4, new_uids=0,
        top1_min=0.2, top1_max=0.55, earning_min=4, earning_max=10,
        block_then=100, block_now=300,
    )
    page = render_report.render([trend], as_of="2026-12-02")
    assert "A citation of this page should carry" not in page
    assert "assay-bittensor" in page
    markdown = H.render_report([trend], as_of="2026-12-02", color=False)
    assert "A citation of this page should carry" not in markdown


# --------------------------------------------------------------------------
# the published page and the file it cites


def newest_report_pair() -> tuple[Path, Path]:
    pages = sorted((ROOT / "reports").glob("structure-*.html"))
    assert pages, "no published structure report"
    newest = pages[-1]
    return newest, newest.with_suffix(".md")


def test_the_published_pages_document_every_column_their_export_has():
    """Found on 2026-12-02 by regenerating 12-02: the markdown on the site was
    written by 0.9.37, the CSV beside it gained `pass` in 0.9.38, and the page's
    own column table still listed thirteen columns for a fourteen-column file.

    The pages are generated, so this is a staleness test, not a code test: it
    goes red when a column is added and the published pair is not rewritten.
    """
    html_path, md_path = newest_report_pair()
    html_text = html_path.read_text(encoding="utf-8")
    md_text = md_path.read_text(encoding="utf-8")
    for name, _doc in H.CSV_COLUMN_DOCS:
        assert f"<code>{name}</code></td>" in html_text, f"{name} missing from {html_path.name}"
        assert f"| `{name}` |" in md_text, f"{name} missing from {md_path.name}"
