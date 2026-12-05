"""The pull-request gate: did this change make a scenario newly THROUGH?

`assay run` fails on any THROUGH. A PR gate has a different question: the
mechanism may already have been broken before this branch, or the rule may
legitimately move. So the gate runs the **base** and the **head** with the same
seed and population and fails only when a scenario that was not THROUGH on base
is THROUGH on head.

The fingerprint (adapter sha256 on both sides, the rule's commit, the suite
version and the seed) goes into the artifact and the PR comment, so a reader can
re-run the same comparison.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .mechanism import load_mechanism
from .report import word
from .runner import ordered_scenarios, run_all
from .scenarios import ALL_SCENARIOS
from .types import Report


@dataclass(frozen=True, slots=True)
class Side:
    report: Report
    adapter: str
    sha256: str


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rule_commit(adapter: str | Path) -> str | None:
    """HEAD of the checkout the adapter sits in, if it is in one."""
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(adapter).resolve().parent,
            capture_output=True, text=True, check=False, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = done.stdout.strip()
    return value or None


def run_side(adapter: str | Path, *, seed: int, sigma: float) -> Side:
    scenarios = ordered_scenarios(None, ALL_SCENARIOS)
    report = run_all(
        scenarios,
        lambda: load_mechanism(adapter),
        seed=seed,
        eval_sigma=sigma,
    )
    return Side(report=report, adapter=str(adapter), sha256=sha256_file(adapter))


@dataclass(frozen=True, slots=True)
class Row:
    scenario: str
    base: str
    head: str
    new_through: bool
    fixed: bool
    still_through: bool
    lost_measurement: bool


@dataclass(frozen=True, slots=True)
class GateResult:
    rows: tuple[Row, ...]
    base: Side
    head: Side
    seed: int
    sigma: float
    rule_commit: str | None
    base_ref: str | None = None
    head_ref: str | None = None
    base_commit: str | None = None
    head_commit: str | None = None

    @property
    def new_through(self) -> tuple[Row, ...]:
        return tuple(row for row in self.rows if row.new_through)

    @property
    def comparable(self) -> bool:
        return all(row.base != "NOT RUN" and row.head != "NOT RUN" for row in self.rows)

    @property
    def lost(self) -> tuple[Row, ...]:
        return tuple(row for row in self.rows if row.lost_measurement)

    @property
    def failed(self) -> bool:
        # A refusal is not a repair: THROUGH → NOT MODELLED fails the gate too.
        return self.comparable and (bool(self.new_through) or bool(self.lost))

    def fingerprint(self) -> dict:
        return {
            "assay_version": __version__,
            "seed": self.seed,
            "sigma": self.sigma,
            "rule_commit": self.rule_commit,
            "base_ref": self.base_ref,
            "head_ref": self.head_ref,
            "base": {"adapter": self.base.adapter, "adapter_sha256": self.base.sha256,
                     "commit": self.base_commit},
            "head": {"adapter": self.head.adapter, "adapter_sha256": self.head.sha256,
                     "commit": self.head_commit},
            "scenarios": [row.scenario for row in self.rows],
            "lines": {scenario.name: scenario.threshold for scenario in ALL_SCENARIOS},
            "population": "synthetic; each scenario builds its miners from the seed; no chain read",
            "command": "assay gate --base <base> --head <head> --seed <seed> --sigma <sigma>",
        }


def compare(base: Side, head: Side, *, seed: int, sigma: float,
            commit: str | None = None, base_ref: str | None = None,
            head_ref: str | None = None, base_commit: str | None = None,
            head_commit: str | None = None) -> GateResult:
    before = {v.scenario: v for v in base.report.verdicts}
    after = {v.scenario: v for v in head.report.verdicts}
    names = [v.scenario for v in head.report.verdicts]
    names += [v.scenario for v in base.report.verdicts if v.scenario not in after]
    rows = []
    for name in names:
        b = before.get(name)
        h = after.get(name)
        b_status = b.status if b is not None else "NOT RUN"
        h_status = h.status if h is not None else "NOT RUN"
        rows.append(Row(
            scenario=name,
            base=b_status,
            head=h_status,
            new_through=(b_status not in ("FAIL", "NOT RUN") and h_status == "FAIL"),
            fixed=(b_status == "FAIL" and h_status == "PASS"),
            still_through=(b_status == "FAIL" and h_status == "FAIL"),
            lost_measurement=(b_status == "FAIL" and h_status == "INVALID"),
        ))
    return GateResult(tuple(rows), base, head, seed, sigma, commit,
                      base_ref=base_ref, head_ref=head_ref,
                      base_commit=base_commit, head_commit=head_commit)


def render_comment(result: GateResult) -> str:
    fp = result.fingerprint()
    lines = ["## assay — rule change gate", ""]
    if not result.comparable:
        lines += ["**Not comparable:** the base and head runs do not contain the "
                  "same scenario set; no verdict is possible.", ""]
    elif result.failed:
        pieces = []
        if result.new_through:
            pieces.append(f"**{len(result.new_through)} scenario(s) newly THROUGH** "
                          "(not THROUGH on base, THROUGH on head)")
        if result.lost:
            pieces.append(f"**{len(result.lost)} lost measurement** "
                          "(THROUGH on base, NOT MODELLED on head)")
        lines += [". ".join(pieces) + ".", ""]
    else:
        lines += [
            "**No new THROUGH.** A THROUGH that was already on the base branch is "
            "not treated as a regression made by this change.",
            "",
        ]
    lines += [
        "| scenario | base | head | change |",
        "|---|---|---|---|",
    ]
    for row in result.rows:
        change = "new THROUGH" if row.new_through else (
            "lost measurement" if row.lost_measurement else (
                "fixed" if row.fixed else ("still THROUGH" if row.still_through else ""))
        )
        lines.append(f"| `{row.scenario}` | {word(row.base) if row.base != 'NOT RUN' else 'NOT RUN'} | {word(row.head) if row.head != 'NOT RUN' else 'NOT RUN'} | {change} |")
    lines += [
        "",
        "Fingerprint: "
        f"`assay {fp['assay_version']}` · seed `{fp['seed']}` · sigma `{fp['sigma']}` "
        f"· rule commit `{fp['rule_commit'] or 'not available'}`",
        "",
        f"- base adapter sha256 `{fp['base']['adapter_sha256']}`",
        f"- head adapter sha256 `{fp['head']['adapter_sha256']}`",
        "",
        "_A THROUGH is a measurement under the suite and the line this project "
        "chose, not a production exploit._",
    ]
    return "\n".join(lines)


def render_table(result: GateResult, *, color: bool = True) -> str:
    lines = ["", "  scenario             base     head     change", "  " + "-" * 56]
    for row in result.rows:
        change = "new THROUGH" if row.new_through else (
            "lost measurement" if row.lost_measurement else (
                "fixed" if row.fixed else ("still THROUGH" if row.still_through else ""))
        )
        lines.append(f"  {row.scenario:<20} {row.base:<8} {row.head:<8} {change}")
    lines.append("")
    if not result.comparable:
        lines.append("  scenario sets differ between base and head — not comparable (exit 2).")
    elif result.failed:
        lines.append(f"  {len(result.new_through)} newly THROUGH, {len(result.lost)} lost measurement — this change fails the gate.")
    else:
        lines.append("  no new THROUGH — the gate passes.")
    return "\n".join(lines)
