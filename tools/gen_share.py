"""Generate the share page from a run, not from notes.

The first share page is the site's `/scoring-rule-test/sn22`: a headline that
compares a measurement with a line, seven rows, the pinned source, and the
provenance band. Every number on it is derived here:

* the record is a `run` record built from `assay run examples/real/sn22_paid_volume.py
  -f json --suggest` in this process — verdict values, thresholds, statuses,
  details and suggestions all come from that run;
* each row's "what it asks" is the scenario's own title from `assay.scenarios`;
* the headline (`0.422 vs 0.40 → THROUGH`) is computed by the renderer from the
  `BarView`, which the record's own row produced;
* the adapter hash is the sha256 of the adapter's bytes.

There is no block whose numbers cannot be regenerated: the page is the frozen
adapter's own results, and `make share-check` rebuilds every one of them.

The page file is the record plus the views it is drawn with (`assay.records`'
two types). `assay share` on it reproduces the committed HTML byte for byte.

Run:  make share         (rewrite share/records/*.json and share/*.html)
      make share-check   (exit 1 if any of it is stale)
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

from assay.records import (
    BarView,
    Link,
    NoticeView,
    Provenance,
    Record,
    RunPayload,
    RunVerdict,
    SourceMeta,
    SourceView,
    TableColumn,
    TableRow,
    TableView,
    ViewSet,
    product_status,
)
from assay.share import Bundle, bundle_to_text, load, render

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "share" / "records"
OUT = ROOT / "share"

ADAPTER = "examples/real/sn22_paid_volume.py"
RULE_ID = "sn22-paid-volume"
ID = "sn22-scoring-rule-test"

#: The day this page was first captured. The run is deterministic (seed 0,
#: sigma 0.12), so re-running it tomorrow gives the same rows; the date records
#: when a person looked, and a human moves it when the numbers move.
CAPTURED = "2026-12-05T00:00:00Z"

#: The unit the source is pinned at, and the line this project drew.
COMMIT = "dfc0af5a58c5743ab08e305dda5c3c77bf6b6eff"
LINE = 0.40
BAR_SCENARIO = "sybil_farm"


def measured(value: float) -> str:
    return f"{value:.3f}"


def line(value: float) -> str:
    return f"{value:.2f}"


def _titles() -> dict[str, str]:
    from assay.scenarios import titles

    return titles()


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_adapter(adapter: str) -> dict:
    """One real run, in this process.

    In process, not a subprocess of `.venv/bin/assay`: that path exists on a
    developer's machine and not in CI, and the CLI is a function.
    """
    from assay import cli as cli_mod

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        # exit 1 is the expected result for this rule (one row is THROUGH).
        cli_mod.main(["run", adapter, "-f", "json", "--suggest", "--no-color"])
    text = buffer.getvalue()
    if not text.strip():
        raise SystemExit(f"{adapter}: the run produced no report")
    return json.loads(text)


def build_record() -> Record:
    """The SN22 run as a `record/1` run record."""
    report = run_adapter(ADAPTER)
    verdicts = tuple(
        RunVerdict(
            scenario=verdict["scenario"],
            status=product_status(verdict["status"]),
            value=float(verdict["value"]),
            threshold=float(verdict["threshold"]),
            detail=verdict["detail"],
            suggestion=verdict.get("suggestion", ""),
        )
        for verdict in report["verdicts"]
    )
    return Record(
        kind="run",
        id=ID,
        created_at=CAPTURED,
        payload=RunPayload(
            rule_id=RULE_ID,
            verdicts=verdicts,
            seed=int(report["run"]["seed"]),
            sigma=float(report["run"]["sigma"]),
            default_line=LINE,
            captured_at=CAPTURED,
        ),
        provenance=Provenance(
            repo="desearch-ai/subnet-22",
            commit=COMMIT,
            adapter_sha256=sha256_of(ROOT / ADAPTER),
            chain_repo="datura-ai/desearch",
            chain_commit=None,
            status="drifted",
            checked_at=CAPTURED,
            former_repo="desearch-ai/subnet-22",
            detail=(
                "SN22 on chain now points at datura-ai/desearch; weights.py matches "
                "the source file, the full paid-volume rule was not re-verified there."
            ),
        ),
        source=SourceMeta(
            provider="builtin",
            provider_name="assay",
            path=ADAPTER,
            level="builtin",
        ),
    )


def _source() -> SourceView:
    # `neurons/validators/weights.py:37-51` of desearch-ai/subnet-22 at the
    # commit the finding pins. The excerpt travels in the page: a reader
    # offline still sees the line that pays per UID, and line 50 is marked.
    lines = (
        "def pay_pool(",
        "    weights: np.ndarray, uid_of: dict[str, int], shares: dict[str, float], perc: float",
        ") -> float:",
        '    """Adds one pool\'s share of the emission to its miners\' weights and returns what it paid."""',
        "    earned = {",
        "        uid_of[hotkey]: share",
        "        for hotkey, share in shares.items()",
        "        if hotkey in uid_of and hotkey != EMISSION_CONTROL_HOTKEY and share > 0",
        "    }",
        "    total = sum(earned.values())",
        "    if not total or not perc:",
        "        return 0.0",
        "    for uid, share in earned.items():",
        "        weights[uid] += perc * share / total",
        "    return perc",
    )
    return SourceView(
        id="source",
        title="The pinned source",
        path="neurons/validators/weights.py",
        language="python",
        commit=COMMIT,
        start=37,
        end=37 + len(lines) - 1,
        lines=lines,
        highlight=50,
    )


def _notes() -> tuple[NoticeView, ...]:
    return (
        NoticeView(
            id="former-sn22",
            title="Former SN22.",
            level="info",
            text=(
                "The chain's github_repo for netuid 22 now points at "
                "datura-ai/desearch; weights.py matches the source file, but the "
                "full paid-volume rule was not re-verified there. This measures "
                "the former DEsearch rule, not current SN22."
            ),
            actions=(Link(label="datura-ai/desearch", href="https://github.com/datura-ai/desearch"),),
        ),
        NoticeView(
            id="not-a-finding",
            title="Not a production finding.",
            level="info",
            text=(
                "Every value is a measurement from the scripted populations in "
                "this harness; no live miner was involved and no chain was read "
                "for these rows."
            ),
        ),
        NoticeView(
            id="no-adoption",
            title="No adoption is claimed.",
            level="info",
            text="No owner has run this rule through the tool and changed it.",
        ),
    )


def build_views(record: Record) -> ViewSet:
    """The page, as views.

    Once `assay.views.views_for` lands (the projection the TUI reads), the first
    two views here come from it and only the editorial blocks stay local. Until
    then this is the fixture the page is drawn from — and it is built from the
    record's own verdicts, not from a second copy of the numbers.
    """
    payload = record.payload
    assert isinstance(payload, RunPayload)
    sybil = next(verdict for verdict in payload.verdicts if verdict.scenario == BAR_SCENARIO)
    titles = _titles()
    rows = tuple(
        TableRow(
            cells=(
                verdict.scenario,
                titles.get(verdict.scenario, verdict.detail),
                measured(verdict.value),
                line(verdict.threshold),
            ),
            status=verdict.status,
        )
        for verdict in payload.verdicts
    )
    table = TableView(
        id="rows",
        title="Every adversary, measured against its own line",
        columns=(
            TableColumn("scenario", "scenario", format="mono"),
            TableColumn("asks", "what it asks"),
            TableColumn("measured", "measured", align="right"),
            TableColumn("line", "line", align="right"),
        ),
        rows=rows,
    )
    not_modelled = tuple(
        NoticeView(
            id=f"not-modelled-{verdict.scenario}",
            title=f"{verdict.scenario} was not modelled",
            level="warn",
            text=verdict.detail,
        )
        for verdict in payload.verdicts
        if verdict.status == "NOT MODELLED"
    )
    bar = BarView(
        id=f"line-{BAR_SCENARIO}",
        title="Reference line",
        label=BAR_SCENARIO,
        value=sybil.value,
        threshold=LINE,
        # The site's bar runs 0.20–0.60; keep the same scale so the drawing is
        # comparable with the page it replaces.
        domain=(0.0, 0.60),
        status=sybil.status,
    )
    # Both numbers are the run's: the measurement from the bar's row, the
    # hotkey count from that row's own detail. A page that hard-coded either
    # would keep its old sentence when the run moved.
    hotkeys = re.search(r"(\d+) hotkeys", sybil.detail)
    operator = (
        f"One operator with {hotkeys.group(1)} hotkeys"
        if hotkeys is not None
        else "One operator with several hotkeys"
    )
    pay_notice = NoticeView(
        id="what-the-rule-pays",
        title="What the rule pays",
        level="info",
        text=(
            f"{operator} reaches {measured(sybil.value)}× an honest miner. The rule "
            "pays each UID its own volume; nothing groups the hotkeys of one "
            "operator."
        ),
    )
    return ViewSet(
        views=(
            bar,
            table,
            *not_modelled,
            pay_notice,
            _source(),
            *_notes(),
        )
    )


def build_bundle() -> Bundle:
    record = build_record()
    return Bundle(record=record, views=build_views(record))


def generate() -> dict[Path, str]:
    """Every file `make share` owns, as path → the text it should hold."""
    files: dict[Path, str] = {}
    bundle = build_bundle()
    files[RECORDS / f"{ID}.json"] = bundle_to_text(bundle)
    files[OUT / f"{ID}.html"] = render(bundle.views, record=bundle.record)

    # Any other committed page is rendered as it is. `share` owns the HTML, so
    # a page added by hand still gets a page and a staleness check.
    for path in sorted(RECORDS.glob("*.json")):
        if path.name == f"{ID}.json":
            continue
        other = load(path)
        files[OUT / f"{path.stem}.html"] = render(other.views, record=other.record)
    return files


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    check = "--check" in args
    stale: list[Path] = []
    files = generate()
    for path, text in files.items():
        current = path.read_text(encoding="utf-8") if path.is_file() else None
        if check:
            if current != text:
                stale.append(path)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    if check:
        if stale:
            for path in stale:
                print(f"stale: {path.relative_to(ROOT)}", file=sys.stderr)
            print("run `make share` and commit the result", file=sys.stderr)
            return 1
        print(f"share: {len(files)} file(s) match the tree")
        return 0
    print(f"share: wrote {len(files)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
