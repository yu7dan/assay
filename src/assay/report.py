"""Terminal and machine output."""

from __future__ import annotations

import json
from typing import Iterable

from .types import Report, Verdict

GREEN = "\033[32m"
RED = "\033[31m"
AMBER = "\033[33m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

STATUS_WIDTH = 7
NAME_WIDTH = 20


class Palette:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def paint(self, text: str, code: str) -> str:
        return f"{code}{text}{RESET}" if self.enabled else text


def render_table(report: Report, *, color: bool = True) -> str:
    p = Palette(color)
    lines: list[str] = []
    lines.append("")
    lines.append(f"  {p.paint('assay', BOLD)}  ·  mechanism: {report.mechanism}")
    if getattr(report, "source", ""):
        lines.append(f"  {p.paint(report.source, DIM)}")
    lines.append("  " + "─" * 92)
    header = f"  {'':<{STATUS_WIDTH}}  {'scenario':<{NAME_WIDTH}} {'criterion':<46} {'value':>8}"
    lines.append(p.paint(header, DIM))
    lines.append("  " + "─" * 92)

    for v in report.verdicts:
        status = v.status
        if status == "PASS":
            badge = p.paint("PASS", GREEN)
        elif status == "FAIL":
            badge = p.paint("FAIL", RED)
        elif status == "INVALID":
            # Not a skip: something was measured and it cannot be trusted. Shown
            # in amber so it is neither mistaken for a pass nor for a failure.
            badge = p.paint("INVALID", AMBER)
        else:
            badge = p.paint("SKIP", DIM)
        name = v.scenario[:NAME_WIDTH]
        crit = v.criterion
        if len(crit) > 46:
            crit = crit[:43] + "..."
        # SKIP rows still show their number: informational scenarios exist to be
        # read, and a blank cell throws away the measurement
        if v.value == float("inf"):
            value = "inf"
        else:
            value = f"{v.value:.3f}"
        lines.append(f"  {badge}  {name:<{NAME_WIDTH}} {crit:<46} {value:>8}")

    lines.append("  " + "─" * 92)

    invalid = [v for v in report.verdicts if v.status == "INVALID"]
    if invalid:
        lines.append("")
        lines.append(
            p.paint(
                f"  {len(invalid)} scenario(s) could not be trusted, so were not passes:",
                AMBER,
            )
        )
        for v in invalid:
            lines.append(p.paint(f"    · {v.scenario}  {v.detail}", AMBER))

    informational = [v for v in report.verdicts if v.status == "SKIP"]
    if informational:
        lines.append("")
        lines.append(
            p.paint(f"  {len(informational)} informational (measured, not gated):", DIM)
        )
        for v in informational:
            lines.append(f"    · {v.scenario}  {p.paint(v.detail, DIM)}")

    fails = report.failures
    if fails:
        lines.append("")
        lines.append(p.paint(f"  {len(fails)} of {len(report.verdicts)} scenarios broke your mechanism:", RED))
        for v in fails:
            lines.append("")
            lines.append(f"    {p.paint('✗', RED)} {v.scenario}  {p.paint('— ' + v.detail, DIM)}")
            lines.append(f"      required: {v.criterion}   measured: {v.value:.3f}")
    else:
        lines.append("")
        lines.append(p.paint("  all scenarios held.", GREEN))
    lines.append("")
    return "\n".join(lines)


def render_json(report: Report, warnings: Iterable[str] = ()) -> str:
    payload = report.to_dict(warnings)
    for verdict in payload["verdicts"]:
        verdict["value"] = round(float(verdict["value"]), 6)
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_markdown(report: Report, warnings: Iterable[str] = ()) -> str:
    lines = [f"# assay report — `{report.mechanism}`", ""]
    if getattr(report, "source", ""):
        lines += [f"_{report.source}_", ""]
    for w in warnings:
        lines.append(f"> ⚠️ {w}")
        if w:
            lines.append("")
    lines.append("| | scenario | criterion | measured |")
    lines.append("|---|---|---|---|")
    for v in report.verdicts:
        mark = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭️", "INVALID": "⚠️"}.get(v.status, "?")
        lines.append(f"| {mark} | `{v.scenario}` | {v.criterion} | `{v.value:.3f}` |")
    lines.append("")
    if report.failures:
        lines.append("## What broke")
        lines.append("")
        for v in report.failures:
            lines.append(f"- **{v.scenario}** — {v.detail}")
            lines.append(f"  - required: {v.criterion}")
        lines.append("")
    else:
        lines.append("All scenarios held.")
        lines.append("")
    return "\n".join(lines)


def render_list(scenarios: Iterable) -> str:
    lines = ["", "  scenarios", "  " + "─" * 92]
    for s in scenarios:
        maps = f"  {DIM}→ {s.maps_to}{RESET}" if s.maps_to else ""
        lines.append(f"  {s.name:<{NAME_WIDTH}} {s.title}")
        lines.append(f"  {'':<{NAME_WIDTH}} {DIM}{s.criterion}{RESET}{maps}")
        lines.append("")
    return "\n".join(lines)
