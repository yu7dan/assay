"""The page cites an export — so the export has to be beside it.

`structure-<date>.html` has told a reader since 0.9.19 that "the whole series
exports as one CSV" and then printed a command to regenerate it. The site
serves the page and the CSV from one directory, but nothing joined them: the
page carried no link, and the CSV was a file someone had to remember to write
on a separate invocation. A reader who clicked through from the reports index
got an essay with no data under it, and the two could drift apart silently
because nothing generated them together.

These tests hold the join: one invocation writes page, series CSV and column
dictionary into the same directory, the HTML links both by *relative* href (so
a copy of the directory keeps working and a hosted copy does not point at a
local path), and the CSV follows the query rather than the store.

The date comes from the clock, exactly as the command takes it. Typing
2026-12-02 here passes on this machine and fails on a CI runner whose UTC day is
still the 1st — which is how this file first failed, on the push that added it.
"""
from __future__ import annotations

import datetime
import re

from assay import cli, history as H, render_report

TODAY = datetime.date.today().isoformat()
PAGE = f"structure-{TODAY}.html"
PAGE_MD = f"structure-{TODAY}.md"
CSV = f"series-{TODAY}.csv"
LEGEND = f"series-{TODAY}.columns.md"


def obs(netuid: int = 28, *, ts: float = 0.0, earning: int = 10, top1: float = 0.20,
        name: str = "TestSubnet", block: int | None = 100) -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=ts,
        block=block,
        network="",
        name=name,
        registered_miners=200,
        validators=10,
        earning_miners=earning,
        earning_fraction=earning / 200,
        earning_gini=0.30,
        top1_of_earning=top1,
        incentive_gini_all=0.95,
        earning_uids=tuple(range(1, earning + 1)),
    )


def store(tmp_path):
    """Three reads a day apart — enough for the report to rank the subnet."""
    for day, top1 in enumerate((0.20, 0.35, 0.55)):
        H.record([obs(ts=1_795_881_881.0 + day * 86_400, top1=top1)], store=tmp_path,
                 min_interval=0)
    H.record([obs(8, ts=1_795_881_881.0, name="Vanta")], store=tmp_path, min_interval=0)
    return tmp_path


def test_one_invocation_writes_the_page_and_the_data_it_points_at(tmp_path):
    s = store(tmp_path)
    out = tmp_path / "pub" / PAGE
    code = cli.main(["history", "--store", str(s), "--all", "--html", "--out", str(out)])
    assert code == 0

    wrote = {p.name for p in out.parent.iterdir()}
    assert wrote == {PAGE, CSV, LEGEND}, wrote

    html = out.read_text()
    # The names the page prints are the names on disk.
    for name in (CSV, LEGEND):
        assert f'href="{name}"' in html, name
        assert (out.parent / name).exists()


def test_the_html_links_are_relative_so_a_copied_directory_still_works(tmp_path):
    """An absolute or file:// href resolves on the machine that wrote it and
    nowhere else; the site serves these from /reports/, where a sibling name is
    the only form that survives both."""
    s = store(tmp_path)
    out = tmp_path / PAGE
    cli.main(["history", "--store", str(s), "--all", "--html", "--out", str(out)])

    hrefs = re.findall(r'href="([^"]*series-[^"]*)"', out.read_text())
    assert hrefs, "the page names no export at all"
    assert all(not h.startswith(("/", "file:", "http")) for h in hrefs), hrefs


def test_the_markdown_report_names_the_same_two_files(tmp_path):
    """The .md and .html halves are published from one directory. If only the
    HTML learns the filename, a reader of the GitHub render gets a command."""
    s = store(tmp_path)
    out = tmp_path / PAGE_MD
    cli.main(["history", "--store", str(s), "--all", "--report", "--out", str(out)])
    text = out.read_text()
    assert CSV in text
    assert LEGEND in text


def test_the_export_follows_a_netuid_query(tmp_path):
    """A `--netuid 28` report backed by every subnet's rows is evidence for a
    claim nobody made. The CSV is written by the report path now, so it has to
    obey the same scope rule `--csv` already does."""
    s = store(tmp_path)
    out = tmp_path / PAGE
    cli.main(["history", "--store", str(s), "--netuid", "28", "--html", "--out", str(out)])

    rows = [r for r in (tmp_path / CSV).read_text().splitlines() if r]
    assert rows[1].startswith("28,")
    assert not any(r.startswith("8,") for r in rows[1:]), "a subnet the report excluded"


def test_both_renderers_name_the_export_they_were_written_beside():
    """A page with no rankable subnet still has rows, so that branch names the
    export too — it is the case where the CSV is all a reader can look at."""
    page = render_report.render([], as_of=TODAY)
    md = H.render_report([], as_of=TODAY, color=False)
    for text in (page, md):
        assert CSV in text
        assert LEGEND in text


def test_a_page_named_for_another_day_says_its_export_is_not(tmp_path, capsys):
    """The export is dated by the run, because that is the date the page's own
    text prints. `--out structure-<other date>.html` therefore leaves a page
    whose name and whose evidence disagree — true, and it reads as a bug, so
    the command says so instead of leaving a reader to find it."""
    s = store(tmp_path)
    out = tmp_path / "structure-1999-01-01.html"
    cli.main(["history", "--store", str(s), "--all", "--html", "--out", str(out)])

    assert (tmp_path / CSV).exists()
    err = capsys.readouterr().err
    assert "1999-01-01" in err and TODAY in err
