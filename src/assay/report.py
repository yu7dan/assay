"""Terminal and machine output."""

from __future__ import annotations

import json
from typing import Iterable

from .types import Report, Verdict

GREEN = "\033[32m"
RED = "\033[31m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

STATUS_WIDTH = 4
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
        else:
            badge = p.paint("SKIP", DIM)
        name = v.scenario[:NAME_WIDTH]
        crit = v.criterion
        if len(crit) > 46:
            crit = crit[:43] + "..."
        value = "" if v.status == "SKIP" else f"{v.value:.3f}"
        lines.append(f"  {badge}  {name:<{NAME_WIDTH}} {crit:<46} {value:>8}")

    lines.append("  " + "─" * 92)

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
    payload = {
        "mechanism": report.mechanism,
        "source": getattr(report, "source", ""),
        "summary": {
            "total": len(report.verdicts),
            "passed": len(report.passed),
            "failed": len(report.failures),
            "exit_code": report.exit_code(),
        },
        "warnings": list(warnings),
        "verdicts": [
            {
                "scenario": v.scenario,
                "status": v.status,
                "criterion": v.criterion,
                "value": round(v.value, 6),
                "threshold": v.threshold,
                "detail": v.detail,
            }
            for v in report.verdicts
        ],
    }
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
        mark = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭️"}.get(v.status, "?")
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
