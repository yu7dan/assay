#!/usr/bin/env python
"""Seed a real SN22 demo workspace from the adapter and scenario registry.

The run is the same deterministic run as `assay run examples/real/sn22_paid_volume.py`
(seed 0, sigma 0.12). No verdict number is typed here: the records are built
from `assay.runner.run_all`, and the rule metadata comes from
`adapters/registry.json`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from assay.mechanism import load_mechanism
from assay.records import (
    Provenance,
    Record,
    RulePayload,
    RunPayload,
    RunVerdict,
    SourceMeta,
    SubnetPayload,
    product_status,
)
from assay.runner import run_all
from assay.scenarios import ALL_SCENARIOS
from assay.session import Session

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "adapters" / "registry.json"
ADAPTER = "examples/real/sn22_paid_volume.py"
RULE_ID = "sn22_paid_volume"
NETUID = 22


@dataclass(frozen=True)
class DemoWorkspace:
    root: Path
    session_id: str
    run_record_id: str


def _now() -> str:
    return (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def _registry_entry() -> dict[str, object]:
    payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for entry in payload["adapters"]:
        if entry["id"] == RULE_ID:
            return entry
    raise SystemExit(f"{REGISTRY}: no adapter entry for {RULE_ID}")


def _provenance(entry: dict[str, object]) -> Provenance:
    source = entry["source"]
    provenance = entry["provenance"]
    assert isinstance(source, dict) and isinstance(provenance, dict)
    return Provenance(
        repo=str(source["repo"]),
        commit=str(source["commit"]),
        adapter_sha256=str(entry["adapter_sha256"]),
        chain_repo=str(provenance["chain_repo"]),
        chain_commit=None,
        status="drifted",
        checked_at=str(source["last_success_at"]),
        detail=str(provenance["detail"]),
        former_repo=str(provenance["former_repo"]),
    )


def _source(path: str, provider_name: str) -> SourceMeta:
    return SourceMeta(
        provider="builtin",
        provider_name=provider_name,
        path=path,
        level="builtin",
        plugin_name=RULE_ID,
    )


def _subnet(entry: dict[str, object]) -> SubnetPayload:
    provenance = entry["provenance"]
    assert isinstance(provenance, dict)
    return SubnetPayload(
        netuid=NETUID,
        name=str(entry["label"]),
        chain_repo=str(provenance["chain_repo"]),
        chain_commit=None,
        status="former",
    )


def _rule(entry: dict[str, object]) -> RulePayload:
    source = entry["source"]
    assert isinstance(source, dict)
    files = source["files"]
    assert isinstance(files, list) and files
    return RulePayload(
        rule_id=RULE_ID,
        netuid=NETUID,
        source_path=str(files[0]),
        source_commit=str(source["commit"]),
        adapter_sha256=str(entry["adapter_sha256"]),
    )


def _run_payload() -> RunPayload:
    report = run_all(
        ALL_SCENARIOS,
        lambda: load_mechanism(ROOT / ADAPTER),
        seed=0,
        eval_sigma=0.12,
        suggest=True,
    )
    verdicts = tuple(
        RunVerdict(
            scenario=verdict.scenario,
            status=product_status(verdict.status),
            value=verdict.value,
            threshold=verdict.threshold,
            detail=verdict.detail,
            suggestion=verdict.suggestion,
        )
        for verdict in report.verdicts
    )
    sybil = next(verdict for verdict in verdicts if verdict.scenario == "sybil_farm")
    assert report.seed is not None and report.sigma is not None
    return RunPayload(
        rule_id=RULE_ID,
        verdicts=verdicts,
        seed=report.seed,
        sigma=report.sigma,
        default_line=sybil.threshold,
        captured_at=_now(),
    )


def seed_demo_workspace(out: Path, *, force: bool = False) -> DemoWorkspace:
    """Write `.assay/records` and a session journal under ``out``."""

    out = Path(out).expanduser()
    assay_dir = out / ".assay"
    if assay_dir.exists():
        if not force:
            raise FileExistsError(
                f"{assay_dir} already exists; pass --force to replace it"
            )
        shutil.rmtree(assay_dir)

    entry = _registry_entry()
    provenance = _provenance(entry)
    subnet = _subnet(entry)
    rule = _rule(entry)
    payload = _run_payload()

    def runner(_session: Session, name: str, _kwargs: object) -> Record:
        if name != "rule test":
            raise ValueError(f"demo runner does not implement {name!r}")
        return Record(
            kind="run",
            id=uuid.uuid4().hex,
            created_at=_now(),
            payload=payload,
            provenance=provenance,
            source=_source(ADAPTER, "SN22 adapter"),
        )

    with Session.open(
        out,
        journal=True,
        runner=runner,
        subnet_resolver=lambda _netuid: subnet,
        rule_resolver=lambda _rule_id: rule,
    ) as session:
        session.select_subnet(
            NETUID,
            provenance=provenance,
            source=_source("adapters/registry.json", "assay registry"),
        )
        session.select_rule(
            RULE_ID,
            provenance=provenance,
            source=_source("adapters/registry.json", "assay registry"),
        )
        record = session.run("rule test")
        session_id = session.session_id

    lock = out / ".assay" / ".lock"
    if lock.exists():
        lock.unlink()
    return DemoWorkspace(out, session_id, record.id)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", default="examples/demo-workspace", help="workspace root"
    )
    parser.add_argument(
        "--force", action="store_true", help="replace an existing .assay directory"
    )
    args = parser.parse_args(argv)
    try:
        demo = seed_demo_workspace(Path(args.out), force=args.force)
    except FileExistsError as exc:
        print(f"seed_demo_workspace: {exc}", file=sys.stderr)
        return 2
    print(f"workspace  {demo.root}")
    print(f"session    {demo.session_id}")
    print(f"run record {demo.run_record_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
