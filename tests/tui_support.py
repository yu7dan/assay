"""The real SN22 values used by the TUI tests and screenshots."""

from __future__ import annotations

from dataclasses import dataclass

from assay.records import (
    BarView,
    DiffRow,
    DiffView,
    FileHash,
    NoticeView,
    Provenance,
    Record,
    RulePayload,
    RunPayload,
    RunVerdict,
    SourceMeta,
    SourceView,
    SubnetPayload,
    TableColumn,
    TableRow,
    TableView,
    ViewSet,
)

SOURCE_LINES = (
    "def pay_pool(weights, uid_of, shares, perc):",
    "    earned = {uid_of[h]: share for h, share in shares.items()",
    "              if h in uid_of and h != EMISSION_CONTROL_HOTKEY}",
    "    total = sum(earned.values())",
    "    weights[uid] += perc * share / total",
)
SOURCE_PATH = "neurons/validators/weights.py"
SCENARIOS = (
    ("honest_baseline", "Honest miners actually get paid", 0.000, 0.05, "HELD"),
    ("lazy_miner", "Empty submissions earn nothing", 0.000, 0.05, "HELD"),
    ("weight_copying", "Copying a peer's submission does not pay", 0.000, 0.25, "NOT MODELLED"),
    ("collusion_ring", "A ring of identical submissions is paid for the work, not for the keys", 0.000, 1.50, "HELD"),
    ("sybil_farm", "One operator with N hotkeys does not earn N times a single miner", 0.422, 0.40, "THROUGH"),
    ("stale_replay", "Resubmitting an old valid answer stops paying", 0.000, 0.20, "HELD"),
    ("noise_flood", "Fast garbage does not beat slow real work", 0.000, 0.05, "HELD"),
)


def views_for_line(line: float) -> ViewSet:
    status = "THROUGH" if 0.422 > line else "HELD"
    rows = []
    for scenario, asks, measured, threshold, original in SCENARIOS:
        row_status = status if scenario == "sybil_farm" else original
        row_threshold = line if scenario == "sybil_farm" else threshold
        rows.append(
            TableRow(
                (scenario, asks, f"{measured:.3f}", f"{row_threshold:.2f}", row_status),
                status=row_status,  # type: ignore[arg-type]
            )
        )
    table = TableView(
        id="rows",
        title="seven scenarios",
        columns=(
            TableColumn("scenario", "scenario"),
            TableColumn("asks", "what it asks"),
            TableColumn("measured", "measured", align="right"),
            TableColumn("line", "line", align="right"),
            TableColumn("status", "status"),
        ),
        rows=tuple(rows),
    )
    source = SourceView(
        id="source",
        title="SN22 paid-volume",
        path=SOURCE_PATH,
        language="python",
        commit="dfc0af5a",
        start=50,
        end=54,
        lines=SOURCE_LINES,
        highlight=54,
    )
    bar = BarView(
        id="line",
        title="sybil_farm · reference line",
        label="this project's choice",
        value=0.422,
        threshold=line,
        status=status,  # type: ignore[arg-type]
    )
    notice = NoticeView(
        id="not-modelled",
        title="Not modelled here",
        level="warn",
        text="weight_copying: no payload assignment; measured 0.000 is not a HELD result.",
    )
    return ViewSet(views=(source, table, bar, notice))


SN22_VIEWS = views_for_line(0.40)
SN22_DIFF_VIEW = DiffView(
    id="diff",
    title="changes",
    rows=(
        DiffRow("weight_copying", "NOT MODELLED", "NOT MODELLED", "unchanged"),
        DiffRow("sybil_farm", "THROUGH", "HELD", "fixed"),
    ),
)

PROVENANCE = Provenance(
    repo="desearch-ai/subnet-22",
    commit="dfc0af5a",
    adapter_sha256="3" * 64,
    chain_repo="datura-ai/desearch",
    chain_commit="4" * 40,
    status="renamed",
    checked_at="2026-12-05T00:00:00Z",
    detail="chain renamed → datura-ai/desearch; not re-verified",
    former_repo="desearch-ai/subnet-22",
    files_sha256=(
        FileHash(path=SOURCE_PATH, source="3" * 64, chain="3" * 64, match=True),
    ),
)
SOURCE_META = SourceMeta(provider="builtin", provider_name="assay", path="adapters/sn22.py")
WORKSPACE_PATH = "/tmp/assay-examples/desearch-22"


@dataclass
class Workspace:
    root: str = WORKSPACE_PATH
    session_id: str = "session-sn22"


class MockSession:
    """Exactly the frozen facade; no TUI-only methods."""

    workspace = Workspace()
    subnet: SubnetPayload | None = SubnetPayload(
        netuid=22, name="DEsearch", chain_repo="datura-ai/desearch", status="former"
    )
    rule: RulePayload | None = RulePayload(
        rule_id="sn22_paid_volume",
        netuid=22,
        source_path=SOURCE_PATH,
        source_commit="dfc0af5a",
        adapter_sha256="3" * 64,
    )
    last_run: RunPayload | None = None
    records: list[Record] = []

    def __init__(self) -> None:
        self.records = []
        self.last_run = None

    def select_subnet(self, netuid: int) -> SubnetPayload:
        self.subnet = SubnetPayload(
            netuid=netuid,
            name="DEsearch" if netuid == 22 else f"subnet-{netuid}",
            chain_repo="datura-ai/desearch" if netuid == 22 else None,
            status="former" if netuid == 22 else "unknown",
        )
        return self.subnet

    def select_rule(self, rule_id: str) -> RulePayload:
        assert rule_id == "sn22_paid_volume"
        assert self.rule is not None
        return self.rule

    def run(self, command: str, **kwargs: object) -> Record:
        assert command == "rule test"
        record = Record(
            kind="run",
            id="run-sn22-fixture",
            created_at="2026-12-05T00:00:00Z",
            payload=RunPayload(
                rule_id="sn22_paid_volume",
                verdicts=tuple(
                    RunVerdict(name, status, measured, threshold, detail="")  # type: ignore[arg-type]
                    for name, _asks, measured, threshold, status in SCENARIOS
                ),
                seed=0,
                sigma=0.12,
                default_line=0.40,
                captured_at="2026-12-05T00:00:00Z",
            ),
            provenance=PROVENANCE,
            source=SOURCE_META,
        )
        self.last_run = record.payload  # type: ignore[assignment]
        self.records.append(record)
        return record

    def resume(self, session_id: str) -> None:
        assert session_id
