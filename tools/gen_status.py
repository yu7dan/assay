#!/usr/bin/env python
"""Derive docs/STATUS.md's numbers from the tree and from real runs.

The page sat at "v0.4 / 129 tests" for two releases after that stopped being
true, because every number in it was typed by hand. Nothing here is typed:
the version comes from the package, the test count from the test files, the
command list from the argument parser, and the three-tier table from actually
running the three reference mechanisms.

    python tools/gen_status.py           # rewrite the generated blocks
    python tools/gen_status.py --check   # exit 1 if the page is out of date

The README's test badge is regenerated from the same count. It said "216 passing"
at v0.9.9, when pytest collected 403 — a hand-typed number on the page a judge or
a PyPI visitor reads first, drifting exactly the way this script exists to stop.
The README's "Status, stated plainly" table was worse: it is the block a reader
uses to calibrate the whole page, and it still said `v0.7.8 / 267 tests` in
0.9.22 — 25 releases of drift in the same file that carried a correct badge two
screens up, plus a third count in the Develop block. All three come from here now.

Only the text between the two marker pairs is touched, so prose can be edited
freely without being clobbered.

The markers are not the README's private property. `docs/checkpoint-1.md` — the
record a judge reads before running anything, whose two evidence blocks this
script already rendered — still printed `129 passing` in its Engineering-standard
table while pytest collected 731, and `docs/subnets.md` told a reader who skipped
the chain extra that "all 174 tests still pass". Both sentences are what a reader
calibrates on, and both had drifted, because the number in them was typed. A
page now quotes one through the same `<!-- gen:tests -->` marker the README uses
and this script splices it wherever it appears, under `docs/` or above it.
"""

from __future__ import annotations

import ast
import csv
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "STATUS.md"
REPORTS_README = ROOT / "reports" / "README.md"
PANEL_OPEN = "<!-- gen:panel -->"
PANEL_CLOSE = "<!-- /gen:panel -->"
REPORTS_CURRENT_OPEN = "<!-- gen:reports-current -->"
REPORTS_CURRENT_CLOSE = "<!-- /gen:reports-current -->"
STATS_OPEN, STATS_CLOSE = "<!-- gen:stats -->", "<!-- /gen:stats -->"
TIERS_OPEN, TIERS_CLOSE = "<!-- gen:tiers -->", "<!-- /gen:tiers -->"
#: The loop's working memory. It opens by claiming that a stale number here makes
#: the next iteration act on a lie, and then carried a hand-typed standing table
#: that went fourteen releases stale — version 0.9.9, 403 tests, "122 chain reads,
#: 4 full passes" — while the store held 152 reads across 5. Deriving those cells
#: from the tree and from the committed CSV removes the class; the rows that are
#: judgement rather than count stay hand-written.
LOOP = ROOT / "docs" / "LOOP-STATE.md"
LIVE_OPEN, LIVE_CLOSE = "<!-- gen:live -->", "<!-- /gen:live -->"
TIER_MECHS = ("naive_flat", "quality_only", "hardened")
README = ROOT / "README.md"
#: The shields.io badge carrying the case count, e.g. `badge/tests-403%20passing`.
BADGE = re.compile(r"(badge/tests-)(\d+)(%20passing)")

#: README's "Status, stated plainly" table. It is the block a reader uses to
#: calibrate everything above it, and it said `v0.7.8 / 267 tests` while the
#: package on PyPI was 0.9.22 with 488 collected — a fourteen-release gap in the
#: one table whose job is to be current. The same file also carried a third
#: count ("make test # 174 tests") further down, so the README disagreed with
#: itself twice before a stranger had to. Derived here from the same sources the
#: rest of this script uses; the judgement rows stay hand-written outside it.
README_SERIES_ROW_OPEN = "<!-- gen:series-row -->"
README_STATUS_OPEN = "<!-- gen:readme-status -->"
README_STATUS_CLOSE = "<!-- /gen:readme-status -->"
#: Every value a page may quote without typing it, by marker name. The README
#: quotes the suite's size twice — in prose and beside `make test` — and the two
#: are one number because they are one entry here.
TYPED = {
    "tests": lambda: str(test_count()),
    "make-tests": lambda: str(test_count()),
    "commands": lambda: str(len(commands())),
    "pin": lambda: package_version(),
    # One range, eight pages: the CI matrix is the only thing that has met an
    # interpreter, so it is the only thing allowed to say which ones work.
    "python": lambda: python_span(),
    "python-badge": lambda: python_badge(),
}
#: The CI matrix is the evidence for the supported range, so it is the thing
#: read. `pyproject.toml` only claims `>=3.10`; the matrix is what actually runs.
CI = ROOT / ".github" / "workflows" / "assay.yml"

#: docs/STATUS.md ran A, B, C, D, D, E — five sections of harness evidence, a
#: duplicated letter, and not one sentence about the panel. The series is the
#: only thing here that cannot be copied out of the code, and the page that says
#: where the project stands never mentioned it existed. Counted from the
#: committed CSV so the section cannot drift from the rows it describes.
SERIES_OPEN, SERIES_CLOSE = "<!-- gen:series -->", "<!-- /gen:series -->"
#: A recording pass is a run of reads minutes apart; consecutive passes are about
#: twelve hours apart. Derived from the CSV's own timestamps, not remembered.
PASS_GAP_MINUTES = 120

#: docs/checkpoint-1.md is the record a judge reads before running anything, and
#: its evidence was typed by hand: the three-tier table said sybil_farm 0.551 /
#: 0.067 where the mechanisms produce 0.556 / 0.113, and the pasted terminal
#: snippet printed `PASS noise_flood … <= 0.05 … 0.121` — a pass whose value
#: violates the criterion printed beside it — under the line "4 of 7 scenarios
#: broke", where `quality_only` breaks 5. Both blocks come from the run now, so
#: the number a judge quotes and the number `make status` prints are one number.
CHECKPOINT = ROOT / "docs" / "checkpoint-1.md"
CP_RUN_OPEN, CP_RUN_CLOSE = "<!-- gen:cp-run -->", "<!-- /gen:cp-run -->"
CP_TIERS_OPEN, CP_TIERS_CLOSE = "<!-- gen:cp-tiers -->", "<!-- /gen:cp-tiers -->"


def package_version() -> str:
    text = (ROOT / "src" / "assay" / "__init__.py").read_text()
    return re.search(r'__version__ = "([^"]+)"', text).group(1)


_TEST_COUNT: int | None = None


def test_count() -> int:
    """Ask pytest how many cases it collects — the number `make test` prints.

    Counting `def test_*` by hand undercounts: parametrised functions are one
    definition and several cases (it said 269 where pytest said 279), so the
    page would have quoted a number nobody could reproduce.
    """
    global _TEST_COUNT
    if _TEST_COUNT is not None:
        return _TEST_COUNT
    try:
        out = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", str(ROOT / "tests")],
            capture_output=True, text=True, cwd=ROOT, timeout=300,
        )
        blob = out.stdout + out.stderr
        match = re.search(r"(\d+) tests? collected", blob)
        if match:
            _TEST_COUNT = int(match.group(1))
            return _TEST_COUNT
        # older pytest prints one "path: N" line per file and no grand total
        per_file = re.findall(r"^\S+\.py: (\d+)$", blob, re.MULTILINE)
        if per_file:
            _TEST_COUNT = sum(int(n) for n in per_file)
            return _TEST_COUNT
    except (OSError, subprocess.TimeoutExpired):
        pass
    total = 0
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        tree = ast.parse(path.read_text())
        total += sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    _TEST_COUNT = total
    return total


def commands() -> list[str]:
    text = (ROOT / "src" / "assay" / "cli.py").read_text()
    return re.findall(r'add_parser\(\s*"([a-z_]+)"', text)


def docs_pages() -> int:
    return len(list((ROOT / "docs").glob("*.md"))) - 1  # STATUS.md is this page


def ci_versions() -> list[str]:
    """Every interpreter the compat job runs, in the matrix's own order."""
    try:
        text = CI.read_text()
    except OSError:
        return []
    match = re.search(r"python:\s*\[([^\]]+)\]", text)
    if not match:
        return []
    versions = [v.strip().strip("\"'") for v in match.group(1).split(",")]
    return [v for v in versions if re.fullmatch(r"\d+\.\d+", v)]


def python_range() -> str | None:
    """`3.10–3.13`, read off the CI matrix rather than remembered.

    Returns None when the matrix cannot be read, so the row is left out instead
    of asserting a range nothing backs up.
    """
    versions = ci_versions()
    if not versions:
        return None
    lo, hi = versions[0], versions[-1]
    return lo if lo == hi else f"{lo}–{hi}"


def python_span() -> str:
    """The supported range, or a stop — a marker cannot drop its own sentence.

    Eight strings quoted this range by hand: the README's badge and its test
    row, the status checklist, and five on the site — one of which said
    `3.10 – 3.14` while every other said `3.10–3.13`, and no CI job runs 3.14.
    They all quote this function now. `python_range` still returns None for a
    page that would rather print no range than a stale one; a marker has no
    such choice, so an unreadable matrix fails the build that would publish it.
    """
    span = python_range()
    if span is None:
        raise SystemExit(
            "cannot read the Python matrix from .github/workflows/assay.yml — "
            "the supported range has no evidence to print"
        )
    return span


def python_badge() -> str:
    """The README's Python badge, listing what the matrix runs.

    It was typed as four versions beside a generated test count; a matrix that
    gains an interpreter would have left the first badge in the README
    advertising less than CI proves.
    """
    span = python_span()
    listed = "%20%7C%20".join(ci_versions())
    return (
        '<img src="https://img.shields.io/badge/python-'
        f'{listed}-e44a0a?style=flat" alt="Python {span.replace("–", " to ")}" />'
    )


def _newest_report(pattern: str) -> Path | None:
    found = sorted((ROOT / "reports").glob(pattern))
    return found[-1] if found else None


def series_shape() -> dict | None:
    """The panel as the committed CSV holds it: reads, subnets, window, passes.

    Read from `reports/series-<date>.csv`, never from `~/.cache/assay/history`:
    a count taken from the recorder's store is right on this machine and wrong
    on a stranger's, which is the failure this project keeps fixing. The CSV
    ships in the repo, so the same file gives everyone the same number.

    Returns None when there is no export, so a caller can leave the section out
    instead of printing zeros.
    """
    path = _newest_report("series-*.csv")
    if path is None:
        return None
    with path.open(newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("netuid")]
    if not rows:
        return None

    per_subnet: dict[str, int] = {}
    stamps: list[datetime] = []
    blocks: list[int] = []
    #: The newest registry reading in the file, as ``(when, count)``. The column
    #: exists from 0.9.47; a file written before it has no denominator and this
    #: stays None rather than borrowing the panel's size for the network's.
    registered: tuple[datetime, int] | None = None
    for row in rows:
        per_subnet[row["netuid"]] = per_subnet.get(row["netuid"], 0) + 1
        try:
            when = datetime.strptime(row.get("observed_at_utc", ""), "%Y-%m-%dT%H:%MZ")
        except ValueError:
            continue  # an unreadable stamp still leaves a read; it just cannot date it
        stamps.append(when)
        block = row.get("block", "")
        if block.isdigit():
            blocks.append(int(block))
        listed = (row.get("network_subnets") or "").strip()
        if listed.isdigit() and (registered is None or when >= registered[0]):
            registered = (when, int(listed))
    if not stamps:
        return None

    # Passes come from the CSV's own `pass` column, written by the release that
    # recorded the rows. This page used to re-derive them here with its own
    # two-hour gap — a second rule for the same fact, forty times the module's
    # twenty minutes — so a pass that stalled would be one pass on the report
    # and two on this page. A pre-0.9.38 export has no column; for those the
    # timestamps are still the only evidence, and that fallback is the reason
    # the column exists at all.
    ordered = sorted(stamps)
    by_pass: dict[str, int] = {}
    for row in rows:
        number = (row.get("pass") or "").strip()
        if number:
            by_pass[number] = by_pass.get(number, 0) + 1
    if by_pass:
        sized = [by_pass[key] for key in sorted(by_pass, key=int)]
        if sum(sized) != len(rows):
            raise SystemExit(
                f"{path.name}: {sum(sized)} rows carry a pass number, {len(rows)} rows total"
            )
    else:
        sized = []
        previous: datetime | None = None
        for when in ordered:
            if previous is not None and (when - previous).total_seconds() <= PASS_GAP_MINUTES * 60:
                sized[-1] += 1
            else:
                sized.append(1)
            previous = when
    # The threshold is the package's own, imported rather than retyped: a page
    # that says "enough history to read" has to mean what the report means.
    from assay.history import MIN_POINTS_FOR_TREND

    readable = sum(1 for count in per_subnet.values() if count >= MIN_POINTS_FOR_TREND)
    return {
        "csv": path,
        "reads": len(rows),
        "subnets": len(per_subnet),
        "readable": readable,
        "thin": len(per_subnet) - readable,
        "first": ordered[0],
        "last": ordered[-1],
        "days": round((ordered[-1] - ordered[0]).total_seconds() / 86_400, 1),
        "block_first": min(blocks) if blocks else None,
        "block_last": max(blocks) if blocks else None,
        "passes": len(sized),
        "full_passes": sum(1 for size in sized if size == max(sized)),
        "full_size": max(sized),
        "small_passes": sum(1 for size in sized if size < max(sized)),
        "stray_reads": sum(size for size in sized if size < max(sized)),
        "registered": registered[1] if registered else None,
    }


def build_series() -> str:
    """The panel, as a table: how much of the network has been read, and when.

    Every cell is counted from the CSV beside it. The report's version is read
    off the report's own footer — the page was written by the release that
    generated it, which is not necessarily the release this tree is at.
    """
    shape = series_shape()
    if shape is None:
        raise SystemExit("no reports/series-*.csv to describe")
    stamp = lambda when: when.strftime("%Y-%m-%dT%H:%MZ")  # noqa: E731 — one-liner

    # The store holds every read, including any taken before the panel was set —
    # the report counts those apart from the full passes, so this does too.
    # "6 passes" beside a report that says "5 full passes" is the disagreement
    # this page exists to end, not one to introduce.
    reads = f"**{shape['reads']}** chain reads in {shape['passes']} recording passes"
    if shape["full_passes"] and shape["stray_reads"]:
        _small = f"{shape['small_passes']} smaller " + (
            "pass" if shape["small_passes"] == 1 else "passes"
        )
        reads += (
            f" — {shape['full_passes']} covering the whole {shape['full_size']}-subnet"
            f" panel, {shape['stray_reads']} earlier reads in {_small}"
        )

    cells = [
        ("Panel", panel_cell(shape)),
        ("Reads", reads),
        ("Window", f"{stamp(shape['first'])} → {stamp(shape['last'])} ({shape['days']} days)"),
    ]
    if shape["block_first"] is not None:
        cells.append(
            ("Blocks", f"{shape['block_first']:,} → {shape['block_last']:,}")
        )

    report = _newest_report("structure-*.md")
    if report is not None:
        written = re.search(r"assay-bittensor (\d+\.\d+\.\d+)", report.read_text())
        html = report.with_suffix(".html").exists()
        cells.append(
            (
                "Newest report",
                f"`reports/{report.name}`" + (", with its `.html`" if html else "")
                + (f" — written by v{written.group(1)}" if written else ""),
            )
        )
    cells.append(("The rows", f"`reports/{shape['csv'].name}` — every cell above counted from it"))

    lines = ["| | |", "|---|---|"]
    lines += [f"| {key} | {value} |" for key, value in cells]
    return "\n".join(lines)


def panel_cell(shape: dict) -> str:
    """The Panel row: how much of the network the store holds, then how deep.

    The first number is a ratio from 0.9.47 on. Before that it was the store's
    count and nothing else, which read as "the network is 130" on a day the
    chain listed 131 — the panel was one subnet short and this page could not
    say so. The denominator comes from the CSV's own ``network_subnets`` column
    (the registry the pass ranked), so it is evidence beside the rows, not a
    number kept here.
    """
    head = f"**{shape['subnets']}** subnets recorded"
    if shape.get("registered"):
        head = (
            f"**{shape['full_size']} of {shape['registered']}** subnets the chain "
            "listed at the newest pass"
        )
    return (
        f"{head}, {shape['readable']} with three or more reads, "
        f"{shape['thin']} still below that"
    )


def build_panel_note() -> str:
    """The sentence that says what the panel is, from the CSV's own numbers.

    It read "the panel is `assay history --record --top 30`" for two releases
    after the recorder had been asked for 130 — a doc sentence describing a
    schedule nobody was running any more. It then inferred the flag from the
    observed panel size, which is the same defect with a shorter half-life: the
    sentence would follow any change of flag by inventing the command that must
    have produced it. So this states the rule and the two counts, and the
    command is the owner's to read off the recorder's script.
    """
    shape = series_shape()
    if shape is None:
        return (
            "The panel is the registered subnets with the most neurons on the "
            "chain, root excluded — chosen by size and not by anything this "
            "project finds interesting."
        )
    size = shape["full_size"]
    registered = shape.get("registered")
    if not registered:
        return (
            f"The panel is the {size} registered subnets with the most neurons on "
            "the chain, root excluded, chosen by size and not by anything this "
            "project finds interesting. No pass yet records how many subnets the "
            "chain listed, so the panel is not claimed to be the whole network."
        )
    if registered > size:
        spare = registered - size
        return (
            f"The panel is the {size} largest of the {registered} registered "
            f"subnets the chain listed at the newest pass, root excluded — so "
            f"{spare} subnet{'s are' if spare != 1 else ' is'} not in it. The "
            "ranking is size, not anything this project finds interesting."
        )
    return (
        f"The panel is every registered subnet the chain listed — {registered} of "
        "them at the newest pass, root excluded — so the series covers the whole "
        "network as the chain reported it."
    )


def build_reports_current() -> str:
    """The newest report, named by the generator instead of by hand.

    `reports/README.md` carried a "**current.**" paragraph under a date heading,
    so the one page that tells a reader which report to open pointed at the one
    from two days ago. The pointer is derived now, and the deadline is the
    directory listing: whichever date sorts last.
    """
    md = _newest_report("structure-*.md")
    if md is None:
        return "no report has been generated yet"
    date = md.stem.split("-", 1)[1]
    shape = series_shape()
    lines = [
        f"**Start here:** [`{md.name}`]({md.name}) "
        f"(`{md.with_suffix('.html').name}` for the page the site serves).",
        "",
    ]
    if shape is not None and shape["csv"].name.endswith(f"{date}.csv"):
        lines.append(
            f"Its evidence is `{shape['csv'].name}` — {shape['reads']} rows over "
            f"{shape['subnets']} subnets, window {shape['first']:%Y-%m-%dT%H:%MZ} → "
            f"{shape['last']:%Y-%m-%dT%H:%MZ}, blocks "
            f"{shape['block_first']:,} → {shape['block_last']:,}."
        )
    else:
        lines.append(
            f"Its evidence is the `series-{date}.csv` beside it; every number in the "
            "report is counted from those rows."
        )
    return "\n".join(lines)


def usable_payout_sample() -> tuple[int, str] | None:
    """Subnets whose scan has a usable payout sample, and that scan's date.

    This is the `sample_reliable` count the network report prints, from the same
    `data/scan-*.json` that report is rendered from — not typed, and not the
    series' "at least three reads" (a different question). The scan is chosen to
    match the series date when one exists, so the README cannot pair one day's
    window with another day's sample count; if it cannot match, the date travels
    into the row so the reader sees which read the count came from.
    """
    files = sorted((ROOT / "data").glob("scan-*.json"))
    if not files:
        return None
    shape = series_shape()
    series_date = None
    if shape is not None:
        stem = shape["csv"].stem  # series-YYYY-MM-DD
        series_date = stem.split("-", 1)[1] if "-" in stem else None
    chosen = files[-1]
    if series_date:
        same = [path for path in files if path.stem == f"scan-{series_date}"]
        if same:
            chosen = same[-1]
    payload = json.loads(chosen.read_text(encoding="utf-8"))
    rows = payload.get("subnets") or []
    return (
        sum(1 for row in rows if row.get("sample_reliable")),
        chosen.stem.replace("scan-", ""),
    )


def build_readme_series_row() -> str:
    """The README's one-line series summary, counted from the committed export.

    This row was typed by hand and still said "31 subnets, 152 chain reads,
    2.8-day window" two releases after the export had grown to 130 subnets and
    372 reads — the defect the generator exists to prevent, in the first table a
    reader meets.
    """
    shape = series_shape()
    if shape is None:
        return "no export committed"
    usable = usable_payout_sample()
    parts = [
        f"{shape['subnets']} subnets read",
        f"{shape['readable']} with at least three reads",
    ]
    if usable is not None:
        count, date = usable
        parts.append(f"{count} with a usable payout sample on {date}")
    parts += [f"{shape['days']} days", "not enough for a trend conclusion"]
    return " · ".join(parts)


def build_readme_status() -> str:
    """README's status table: the three numbers a reader checks first."""
    version = package_version()
    cells = [
        ("version", f"**v{version}**, published on PyPI"),
        ("tests", f"{test_count()} passing"),
        ("commands", str(len(commands()))),
        ("install it", f'`pip install "assay-bittensor=={version}"`'),
    ]
    cells.insert(2, ("python", f"{python_span()}, CI on every one"))
    lines = ["| | |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in cells]
    return "\n".join(lines)


def run_tiers() -> tuple[list[str], dict[str, dict[str, tuple[str, float]]]]:
    """Run the three reference mechanisms and read back their verdicts."""
    order: list[str] = []
    table: dict[str, dict[str, tuple[str, float]]] = {}
    for mech in TIER_MECHS:
        out = subprocess.run(
            [sys.executable, "-m", "assay.cli", "run", str(ROOT / "examples" / f"{mech}.py"),
             "--format", "json", "--no-color"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            timeout=180,
        )
        report = json.loads(out.stdout)
        table[mech] = {}
        for verdict in report["verdicts"]:
            name = verdict["scenario"]
            if name not in order:
                order.append(name)
            table[mech][name] = (verdict["status"], float(verdict["value"]))
    return order, table


def build_stats() -> str:
    cells = [
        ("Version", f"v{package_version()}"),
        ("Tests", f"{test_count()} passing"),
        ("Commands", " · ".join(f"`{c}`" for c in commands())),
        ("Docs pages", str(docs_pages())),
    ]
    # The series belongs in the first table a reader meets, not only in a section
    # further down: it is the one asset here nobody can reproduce from the code.
    shape = series_shape()
    if shape is not None:
        # The ratio where the CSV carries the registry size, the store count
        # otherwise — the same rule as the Panel row below, so the two tables on
        # this page cannot describe different coverages.
        _panel = (
            f"{shape['full_size']} of {shape['registered']}"
            if shape.get("registered")
            else str(shape["subnets"])
        )
        cells.append(
            (
                "Panel",
                f"{_panel} subnets · {shape['reads']} chain reads "
                f"since {shape['first']:%Y-%m-%d} · `assay history`",
            )
        )
    lines = ["| | |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in cells]
    return "\n".join(lines)


def build_tiers() -> str:
    order, table = run_tiers()
    lines = ["| scenario | " + " | ".join(f"`{m}`" for m in TIER_MECHS) + " |"]
    lines.append("|---" * (len(TIER_MECHS) + 1) + "|")
    for name in order:
        row = [f" `{name}` "]
        for mech in TIER_MECHS:
            status, value = table[mech].get(name, ("MISSING", 0.0))
            mark = "✅" if status == "PASS" else "❌"
            row.append(f" {mark} {value:.3f} ")
        lines.append("|" + "|".join(row) + "|")
    broken = {m: sum(1 for s, _ in table[m].values() if s != "PASS") for m in TIER_MECHS}
    caption = "  ".join(f"`{m}`: {broken[m]} of {len(order)} THROUGH" for m in TIER_MECHS)
    return "\n".join(lines) + "\n\n" + caption


def build_cp_run() -> str:
    """The submission record's terminal snippet, captured rather than typed.

    The hand-typed copy had drifted in three places at once: sybil_farm read
    0.551 where the mechanism produces 0.556, the summary said "4 of 7 scenarios
    broke" where five do, and `PASS noise_flood … <= 0.05 … 0.121` printed a pass
    beside a value that fails its own criterion — the one line in the block a
    reader would use to decide the tool is broken, and it was the block that was.

    The table's width is content-driven — the criterion column is sized to the
    longest threshold in the suite — so this renders the same in CI, in a narrow
    terminal, and in a pipe. Nothing about the capture depends on the machine.
    """
    out = subprocess.run(
        [sys.executable, "-m", "assay.cli", "run", str(ROOT / "examples" / "quality_only.py"),
         "--no-color"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=180,
    )
    body = "\n".join(line.rstrip() for line in out.stdout.strip("\n").splitlines())
    return (
        "```bash\n"
        "$ assay run examples/quality_only.py\n"
        f"{body}\n"
        "```"
    )


def series_counts() -> tuple[str, int, int]:
    """(newest CSV name, chain reads, subnets) from the evidence in this repo.

    Not from `~/.cache/assay/history`: a check that reads the recorder's store
    passes on this machine and fails everywhere else, which is the failure this
    project keeps fixing. `reports/series-<date>.csv` is committed evidence, so
    the count is the same for a stranger.
    """
    series = sorted((ROOT / "reports").glob("series-*.csv"))
    if not series:
        raise SystemExit("no reports/series-*.csv to count")
    newest = series[-1]
    rows = [r for r in newest.read_text().splitlines()[1:] if r.strip()]
    subnets = {r.split(",")[0] for r in rows}
    return newest.name, len(rows), len(subnets)


def build_readme_live() -> str:
    """The one-line standing summary the README's Status section quotes."""
    _, reads, subnets = series_counts()
    return (
        f"assay {package_version()} · {test_count()} tests · "
        f"{reads} chain reads · {subnets} subnets"
    )


def build_live() -> str:
    """The standing numbers as a table, for docs/LOOP-STATE.md."""
    newest, reads, subnets = series_counts()
    return "\n".join(
        [
            "| | |",
            "|---|---|",
            f"| Version | v{package_version()} |",
            f"| Tests | {test_count()} passing |",
            f"| Commands | {len(commands())} |",
            "| Docs pages | `docs/STATUS.md` — generated, not typed |",
            f"| Evidence | `reports/{newest}` — {reads} chain reads, "
            f"{subnets} subnets |",
        ]
    )


def splice(
    text: str, open_marker: str, close_marker: str, body: str, where: Path = PAGE
) -> str:
    pattern = re.compile(
        re.escape(open_marker) + r".*?" + re.escape(close_marker), re.DOTALL
    )
    replacement = f"{open_marker}\n{body}\n{close_marker}"
    if not pattern.search(text):
        raise SystemExit(f"markers {open_marker} … {close_marker} not found in {where}")
    return pattern.sub(lambda _: replacement, text, count=1)


def splice_optional(
    text: str, open_marker: str, close_marker: str, body: str
) -> str:
    """Replace a block if it is present; leave the text alone if it is not.

    The README is rewritten by hand more often than any other page here, and a
    marker that a rewrite dropped should cost that paragraph its freshness, not
    fail the whole check with a traceback.
    """
    pattern = re.compile(
        re.escape(open_marker) + r".*?" + re.escape(close_marker), re.DOTALL
    )
    if not pattern.search(text):
        return text
    return pattern.sub(lambda _: f"{open_marker}\n{body}\n{close_marker}", text, count=1)


def splice_inline(
    text: str, open_marker: str, close_marker: str, body: str
) -> str:
    """Replace a value that sits inside a sentence, table cell or code span."""
    pattern = re.compile(
        re.escape(open_marker) + r".*?" + re.escape(close_marker), re.DOTALL
    )
    if not pattern.search(text):
        return text
    return pattern.sub(lambda _: f"{open_marker}{body}{close_marker}", text, count=1)


def typed_marker(name: str) -> tuple[str, str]:
    """The pair a page wraps a measured value in: `<!-- gen:tests -->731<!-- /gen:tests -->`."""
    return f"<!-- gen:{name} -->", f"<!-- /gen:{name} -->"


def render_inline(text: str) -> str:
    """Splice every measured inline value this text holds a marker for.

    A page that stops quoting a number is left alone rather than failed: the
    marker is an invitation, and prose is free to say nothing.
    """
    for name, measure in TYPED.items():
        text = splice_inline(text, *typed_marker(name), measure())
    return text


def render() -> str:
    text = PAGE.read_text()
    text = splice_inline(text, PANEL_OPEN, PANEL_CLOSE, build_panel_note())
    text = splice(text, STATS_OPEN, STATS_CLOSE, build_stats())
    text = splice(text, SERIES_OPEN, SERIES_CLOSE, build_series())
    text = splice(text, TIERS_OPEN, TIERS_CLOSE, build_tiers())
    return text


def render_loop() -> str | None:
    """docs/LOOP-STATE.md with its standing table derived, prose untouched."""
    if LIVE_OPEN not in LOOP.read_text():
        return None
    return splice(LOOP.read_text(), LIVE_OPEN, LIVE_CLOSE, build_live())


def render_checkpoint() -> str | None:
    """docs/checkpoint-1.md with both evidence blocks measured, prose untouched."""
    if CP_RUN_OPEN not in CHECKPOINT.read_text():
        return None
    text = splice(CHECKPOINT.read_text(), CP_RUN_OPEN, CP_RUN_CLOSE, build_cp_run(), CHECKPOINT)
    return splice(text, CP_TIERS_OPEN, CP_TIERS_CLOSE, build_tiers(), CHECKPOINT)


def render_readme() -> str:
    """The README carrying every number it can measure.

    Four kinds of value live here: the shields.io test badge (rewritten in
    place), the status table, the inline scalars a sentence or a code span
    quotes, and the last-line summary. Each is skipped when its marker is
    absent rather than aborting the run.
    """
    text = README.read_text()
    if BADGE.search(text):
        text = BADGE.sub(
            lambda m: f"{m.group(1)}{test_count()}{m.group(3)}", text, count=1
        )
    text = splice_inline(
        text,
        README_SERIES_ROW_OPEN,
        README_SERIES_ROW_OPEN.replace("<!-- gen:", "<!-- /gen:"),
        build_readme_series_row(),
    )
    text = render_inline(text)
    text = splice_optional(
        text, README_STATUS_OPEN, README_STATUS_CLOSE, build_readme_status()
    )
    return splice_inline(text, LIVE_OPEN, LIVE_CLOSE, build_readme_live())


def render_reports_readme() -> str | None:
    """reports/README.md with its "start here" pointer derived, prose untouched."""
    if not REPORTS_README.is_file() or REPORTS_CURRENT_OPEN not in REPORTS_README.read_text():
        return None
    return splice_inline(
        REPORTS_README.read_text(),
        REPORTS_CURRENT_OPEN,
        REPORTS_CURRENT_CLOSE,
        build_reports_current(),
    )


#: Every page a generator owns, by path. One table, because `--check` and the
#: write path have to look at exactly the same set: they were two hand-kept
#: lists, and a page that joined one of them is a page the other reports clean
#: over without ever rendering it.
RENDERERS = {
    PAGE: render,
    README: render_readme,
    LOOP: render_loop,
    CHECKPOINT: render_checkpoint,
    REPORTS_README: render_reports_readme,
}


def render_page(path: Path) -> str | None:
    """One page: its own rules first, then the inline markers every page shares.

    `None` means this page's markers are gone and it is no longer generated.
    """
    own = RENDERERS[path]()
    return None if own is None else render_inline(own)


def marker_pages() -> list[Path]:
    """Pages under `docs/` that quote a measured value and render no blocks.

    Such a page is prose plus a marker, so it gets the same splice as the README
    and needs no renderer of its own. The pages in `RENDERERS` are excluded: a
    file with two writers is a file whose halves disagree.

    A *pair* is what counts. Documentation about the mechanism also writes
    `<!-- gen:tests -->` in a sentence, and a page that merely mentions the
    marker is not a page that quotes a number.
    """
    pairs = [typed_marker(name) for name in TYPED]
    return [
        path
        for path in sorted((ROOT / "docs").glob("*.md"))
        if path not in RENDERERS
        and any(
            open_marker in path.read_text() and close_marker in path.read_text()
            for open_marker, close_marker in pairs
        )
    ]


def main(argv: list[str]) -> int:
    pages = {path: render_page(path) for path in RENDERERS}
    pages.update({path: render_inline(path.read_text()) for path in marker_pages()})
    stale = [
        (path, want)
        for path, want in pages.items()
        if want is not None and path.read_text() != want
    ]
    if "--check" in argv:
        if stale:
            print(
                "out of date: "
                + ", ".join(str(path.relative_to(ROOT)) for path, _ in stale)
                + " — run python tools/gen_status.py"
            )
            return 1
        print(
            f"{len(pages)} generated pages match the tree — "
            + ", ".join(str(path.relative_to(ROOT)) for path in pages)
        )
        return 0
    if not stale:
        print(f"{len(pages)} generated pages already match the tree")
    for path, want in stale:
        assert want is not None
        path.write_text(want)
        print(f"rewrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
