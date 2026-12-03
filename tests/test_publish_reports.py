"""A published page and the CSV beside it have to agree, and the copy checks it.

`site/` is deployed alone, so `site/reports/` is the whole public evidence set.
Until 0.9.43 the copy had one rule — the page's three named files must be beside
it — and that rule cannot see the thing the page actually claims. Each page
carries `series-<date>.csv … has sha256 <64 hex>`; that sentence is the only
join between a number and the bytes under it. Two files from two different runs
both arrive intact and both pass a presence check while contradicting each other,
which is exactly the failure this project keeps finding elsewhere.

The tests here build both directories in `tmp_path` and call the tool as a
function: a copy is a directory operation, so it does not need a chain, a store,
or the repo's own `reports/`. The last test runs the daily wrapper end to end on
a three-read store, because the wrapper's value is the order it does things in:
both pages written before either is published.
"""
from __future__ import annotations

import datetime
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import daily_export  # noqa: E402  — scripts, not a package
import publish_reports  # noqa: E402

from assay import history as H  # noqa: E402


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


CSV_HEADER = "observed_at_utc,netuid,block\n"
CSV_ROWS = CSV_HEADER + "2026-12-03T18:16:00Z,28,9720000\n"


def page(date: str, csv_name: str, digest: str) -> str:
    """A page shaped like `history.citation()` writes it, plus an export link."""
    return (
        "<html><body>"
        f'<p><a href="{csv_name}">the series</a></p>'
        f'<p class="note">A citation of this page should carry the hash of its '
        f"export, not only its date: {csv_name} — 1 row, last block 9,720,000 — "
        f"has sha256 {digest}. The file name carries a day, not a frozen document."
        "</p></body></html>"
    )


def build_reports(root: Path, date: str = "2026-12-03", *, cite: str | None = None) -> Path:
    """A complete, self-consistent set of four files in `root`."""
    root.mkdir(parents=True, exist_ok=True)
    digest = cite if cite is not None else sha(CSV_ROWS)
    (root / f"series-{date}.csv").write_text(CSV_ROWS, encoding="utf-8")
    (root / f"series-{date}.columns.md").write_text("# columns\n", encoding="utf-8")
    (root / f"structure-{date}.md").write_text(page(date, f"series-{date}.csv", digest), encoding="utf-8")
    (root / f"structure-{date}.html").write_text(page(date, f"series-{date}.csv", digest), encoding="utf-8")
    return root


# ---------------------------------------------------------------------------
# the citation as a thing that can be read back
# ---------------------------------------------------------------------------


def test_it_reads_the_export_and_hash_a_page_cites():
    digest = sha(CSV_ROWS)
    assert publish_reports.cited_export(page("2026-12-03", "series-2026-12-03.csv", digest)) == (
        "series-2026-12-03.csv",
        digest,
    )


def test_a_legacy_page_cites_nothing_and_says_so_rather_than_failing():
    """`structure-2026-12-01.html` predates the citation and is committed as it
    was written. A rule invented for the new layout must not invalidate the
    record that came before it."""
    legacy = "<html><body><p>the series is beside this page</p></body></html>"
    assert publish_reports.cited_export(legacy) is None


def test_the_citation_does_not_pair_across_paragraphs():
    """A malformed page must not borrow a neighbouring page's export."""
    text = (
        "<p>The export is not named here.</p>"
        "<p>" + "x" * 400 + " has sha256 " + sha("other") + "</p>"
    )
    assert publish_reports.cited_export(text) is None


# ---------------------------------------------------------------------------
# the copy
# ---------------------------------------------------------------------------


def test_a_complete_set_is_copied_and_verifies(tmp_path):
    source = build_reports(tmp_path / "reports")
    dest = tmp_path / "site" / "reports"

    code = publish_reports.main(["--source", str(source), "--dest", str(dest)])
    assert code == 0
    for name in ("structure-2026-12-03.html", "structure-2026-12-03.md",
                 "series-2026-12-03.csv", "series-2026-12-03.columns.md"):
        assert (dest / name).exists(), name
    assert publish_reports.verify(dest) == ([], [])


def test_the_copy_refuses_a_csv_from_a_different_run(tmp_path, capsys):
    """The failure the presence check cannot see: the page names a hash its own
    CSV does not produce, and both files are where the page says they are."""
    source = build_reports(tmp_path / "reports", cite=sha("the rows an earlier run wrote"))
    dest = tmp_path / "site" / "reports"

    code = publish_reports.main(["--source", str(source), "--dest", str(dest)])
    assert code == 1
    problems, _ = publish_reports.verify(dest)
    assert any("but the copy beside it hashes to" in p for p in problems)
    err = capsys.readouterr().err
    assert "did not travel together" in err


def test_the_copy_refuses_a_page_whose_csv_did_not_arrive(tmp_path):
    source = build_reports(tmp_path / "reports")
    (source / "series-2026-12-03.csv").unlink()
    dest = tmp_path / "site" / "reports"

    assert publish_reports.main(["--source", str(source), "--dest", str(dest)]) == 1
    problems, _ = publish_reports.verify(dest)
    assert any("series-2026-12-03.csv" in p for p in problems)


def test_a_legacy_page_is_published_with_a_note_not_a_failure(tmp_path, capsys):
    source = build_reports(tmp_path / "reports")
    (source / "series-2026-12-01.csv").write_text(CSV_HEADER, encoding="utf-8")
    (source / "series-2026-12-01.columns.md").write_text("# columns\n", encoding="utf-8")
    (source / "structure-2026-12-01.html").write_text("<p>old page</p>", encoding="utf-8")
    (source / "structure-2026-12-01.md").write_text("old page", encoding="utf-8")
    dest = tmp_path / "site" / "reports"

    assert publish_reports.main(["--source", str(source), "--dest", str(dest)]) == 0
    assert "cites no export" in capsys.readouterr().out


def test_the_repository_publishes_a_set_that_agrees_with_itself():
    """The committed artefacts: every page in `reports/` that cites a hash must
    hash to the CSV beside it. This is the test that would have caught two
    writers publishing the same date, and it checks the files in git rather than
    the site's copy, so it runs on a clean clone."""
    problems, _ = publish_reports.verify(publish_reports.SOURCE)
    pages = sorted(publish_reports.SOURCE.glob("structure-*.html"))
    pages += sorted(publish_reports.SOURCE.glob("structure-*.md"))
    citing = [
        p.name
        for p in pages
        if publish_reports.cited_export(p.read_text(encoding="utf-8", errors="replace"))
    ]
    assert citing, "no committed page cites an export — the hash check above proved nothing"
    assert problems == []


# ---------------------------------------------------------------------------
# the daily wrapper
# ---------------------------------------------------------------------------


def store(tmp_path):
    """Three reads of one subnet a day apart — enough for a ranked trend."""
    out = tmp_path / "history"
    for day, top1 in enumerate((0.20, 0.35, 0.55)):
        obs = H.Observation(
            netuid=28, ts=1_795_881_881.0 + day * 86_400, block=100 + day,
            network="finney", name="TestSubnet", registered_miners=200, validators=10,
            earning_miners=10, earning_fraction=0.05, earning_gini=0.30,
            top1_of_earning=top1, incentive_gini_all=0.95, earning_uids=(1, 2, 3),
        )
        H.record([obs], store=out, min_interval=0)
    return out


def test_one_command_writes_today_and_publishes_it_verifiably(tmp_path, capsys):
    reports, dest = tmp_path / "reports", tmp_path / "site" / "reports"
    code = daily_export.main(
        ["--reports", str(reports), "--dest", str(dest), "--store", str(store(tmp_path))]
    )
    assert code == 0, capsys.readouterr().err

    today = datetime.date.today().isoformat()
    published = dest / f"structure-{today}.html"
    assert published.exists()
    cite = publish_reports.cited_export(published.read_text(encoding="utf-8"))
    assert cite is not None
    csv_name, claimed = cite
    assert publish_reports.sha256_bytes((dest / csv_name).read_bytes()) == claimed
    assert "matches its page" in capsys.readouterr().out


def test_an_empty_store_publishes_nothing(tmp_path, capsys):
    """Exit 2, and the destination is left alone: a page generated from no reads
    would sit on the site looking like evidence."""
    dest = tmp_path / "site" / "reports"
    code = daily_export.main(
        ["--reports", str(tmp_path / "reports"), "--dest", str(dest),
         "--store", str(tmp_path / "nothing-recorded")]
    )
    assert code == 2
    today = datetime.date.today().isoformat()
    assert not (dest / f"structure-{today}.html").exists()
    assert "nothing was published" in capsys.readouterr().err


def test_a_date_the_clock_does_not_agree_with_is_refused(tmp_path):
    """The page is dated by the CLI's clock and the export by its file name; a
    `--date` that disagrees publishes one of each."""
    code = daily_export.main(
        ["--reports", str(tmp_path / "r"), "--dest", str(tmp_path / "d"),
         "--store", str(store(tmp_path)), "--date", "2026-01-01"]
    )
    assert code == 2


def test_dry_run_writes_nothing(tmp_path, capsys):
    reports = tmp_path / "reports"
    code = daily_export.main(["--reports", str(reports), "--dest", str(tmp_path / "d"), "--dry-run"])
    assert code == 0
    assert not reports.exists()
    assert "would write" in capsys.readouterr().out
