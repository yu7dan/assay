"""The site's cross-section is generated once, so its pages cannot disagree.

On 2026-12-04 the front page's pill said `2026-12-04 · 132 subnets read` while
every page under it imported `lib/data/health-2026-12-02.json`: the x-ray counted
`75 of 130` where the 12-04 rows say 74, and a judge clicking from the home table
to `/subnets` met two snapshots under one date. The pill was generated; the rows
were not.

`tools/gen_site_facts.py` now writes both, from one day's health, scan and
registry passes. These tests hold the parts that a page cannot check itself:

* the committed cross-section is the merge the generator produces today;
* the facts and the cross-section name the same read, not two;
* no page imports a dated health file again — a single snapshot has one import
  path, and that path is generated;
* a health row the same day's scan did not read is a refusal, because the
  alternative is a blank under a measured column.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT.parent / "site"
FACTS = SITE / "lib" / "site-facts.json"
CROSS = SITE / "lib" / "data" / "health-current.json"
PACKAGE = SITE / "lib" / "facts.json"

sys.path.insert(0, str(ROOT / "tools"))
import gen_site_facts as G  # noqa: E402 — a script, imported for its merge
import gen_status  # noqa: E402 — the functions the STATUS page is rendered from

#: The six modules that carried a dated import. Derived from the tree, not typed:
#: a page that starts reading the snapshot tomorrow has to use the same path.
CONSUMERS = (
    "app/page.tsx",
    "app/roadmap/page.tsx",
    "app/subnets/page.tsx",
    "app/subnets/supply/page.tsx",
    "components/command-palette.tsx",
    "lib/subnet-series.ts",
)

pytestmark = pytest.mark.skipif(not SITE.is_dir(), reason="site/ is a sibling checkout")


def merged() -> tuple[dict, dict]:
    """Regenerate with no age limit: this test is not a clock."""
    return G.build(10**9)


def test_the_committed_snapshot_is_the_merge_the_generator_writes():
    facts, cross = merged()
    assert FACTS.read_text(encoding="utf-8") == G.render(facts), "run `make site-facts`"
    assert CROSS.read_text(encoding="utf-8") == G.render(cross), "run `make site-facts`"


def test_the_package_numbers_the_site_prints_are_the_trees():
    """`site/lib/facts.json` — version, test count, command count, and the
    supported Python range — is written by the generator now, not by a script a
    person ran.

    It said 721 tests on 2026-12-05 while `docs/STATUS.md` said 736: the copy step
    (`scripts/sync-facts.mjs`) had been skipped across a day of releases, and
    nothing on either side could see it. The file also carries no `synced` date:
    one that moves every midnight makes a check into a chore for saying nothing.
    """
    committed = json.loads(PACKAGE.read_text(encoding="utf-8"))
    assert committed == G.package_facts(), "run `make site-facts`"
    assert "synced" not in committed
    assert committed["python"] == gen_status.python_span()


def test_no_page_types_the_python_range():
    """The installation table said `3.10 – 3.14` while the home page, the docs
    index and the CI matrix all stopped at 3.13 — one fact, two homes, and the
    one nobody was checking was wrong.

    Five pages read `FACT_PYTHON` now. A page that types a range again will
    disagree with the matrix on the day it changes, so it fails here first.
    """
    typed = re.compile(r"3\.\d+\s*(?:–|—|-|to)\s*3\.\d+")
    offenders = [
        str(path.relative_to(SITE))
        for folder in ("app", "components", "lib")
        for path in (SITE / folder).rglob("*")
        if path.suffix in {".ts", ".tsx"}
        and typed.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == [], f"typed Python range: {offenders} — read FACT_PYTHON"


def test_the_pill_and_the_cross_section_name_one_read():
    facts, cross = merged()
    published = json.loads(FACTS.read_text(encoding="utf-8"))
    assert published["as_of"] == cross["as_of_scan"]
    assert published["subnets_profiled"] == len(cross["subnets"])
    assert published["sources"] == {
        "health": f"health-{cross['as_of_scan']}.json",
        "scan": f"scan-{cross['as_of_scan']}.json",
    }


def test_every_page_reads_the_generated_file_and_not_a_date():
    for relative in CONSUMERS:
        text = (SITE / relative).read_text(encoding="utf-8")
        assert "@/lib/data/health-current.json" in text, f"{relative}: not the generated file"
        assert "lib/data/health-20" not in text, f"{relative}: imports a dated snapshot"

    # A dated health file left in `lib/data` is a second home for the same fact,
    # and the next page that needs a row will find it. The archive lives in git.
    dated = sorted((SITE / "lib" / "data").glob("health-20*.json"))
    assert dated == [], f"dated health snapshots beside the generated one: {dated}"


def test_a_health_row_the_same_days_scan_did_not_read_is_a_refusal():
    health = {
        "as_of_scan": "2026-12-04",
        "as_of_registry": "2026-12-02",
        "network_total_tao": 200.65,
        "subnets": [{"netuid": 4, "paid_miners": 2}, {"netuid": 86, "paid_miners": 0}],
    }
    scan = {"subnets": [{"netuid": 4, "earning_gini": 0.2, "validators": 3}]}
    with pytest.raises(G.Refusal, match="SN86"):
        G.cross_section(health, scan, {})


def test_a_health_pass_without_its_own_scan_is_refused(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    (data / "health-2026-01-01.json").write_text(
        json.dumps(
            {
                "as_of_scan": "2026-01-01",
                "as_of_registry": "2026-01-01",
                "network_total_tao": 1.0,
                "subnets": [],
            }
        )
    )
    (data / "scan-2026-01-02.json").write_text('{"count": 1, "subnets": []}')
    monkeypatch.setattr(G, "ROOT", tmp_path)
    with pytest.raises(G.Refusal, match="one cross-section cannot be two reads"):
        G.build(10**9)


def test_the_merged_row_keeps_every_scan_column_the_board_sorts_by():
    _, cross = merged()
    scan = json.loads((ROOT / "data" / f"scan-{cross['as_of_scan']}.json").read_text())
    payout = {row["netuid"]: row for row in scan["subnets"]}
    for row in cross["subnets"]:
        other = payout[row["netuid"]]
        for field in G.SCAN_FIELDS:
            assert row[field] == other.get(field), f"SN{row['netuid']}: {field}"
        assert isinstance(row["discord"], str)
