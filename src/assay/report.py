"""Terminal and machine output."""

from __future__ import annotations

import json
import textwrap
from typing import TYPE_CHECKING, Iterable

from .types import Report, Verdict

if TYPE_CHECKING:  # `diff` renders through this module's palette, so at runtime
    # the import runs the other way and is type-only here.
    from .diff import Comparison

GREEN = "\033[32m"
RED = "\033[31m"
AMBER = "\033[33m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

STATUS_WIDTH = 12
NAME_WIDTH = 20

#: The words a person reads. The machine-readable JSON keeps `PASS` / `FAIL` /
#: `INVALID` in every verdict's `status`; this is the spelling for the table, the
#: markdown report and the live marker. `NOT MODELLED` is the point of the third
#: word: the harness refused to score a scenario, which is not the same defect as
#: a broken run.
VERDICT_LANGUAGE = {
    "PASS": "HELD",
    "FAIL": "THROUGH",
    "INVALID": "NOT MODELLED",
    "SKIP": "SKIP",
}


def word(status: str) -> str:
    return VERDICT_LANGUAGE.get(status, status)
#: Continuation lines under "      the edit: " — kept as a number next to the
#: label so the two cannot drift apart.
EDIT_INDENT = len("      the edit: ")
#: The criterion is the contract: it names the threshold the number is judged
#: against. Truncating it makes the table unreadable exactly where it matters —
#: honest_baseline's criterion alone is 66 characters, and its tail is the
#: clause ("effective suppliers >= 3.5") that the 0.6.0 fix introduced. So the
#: column is sized to the content instead of to a guess, with a ceiling so a
#: pathological criterion cannot push the number off the screen.
#:
#: The ceiling does *not* license truncation — the sybil criterion grew to 92
#: characters with "...for identical *and* distinct payloads", and the old
#: ellipsis cut off precisely the half that says a PASS needs both, which is the
#: whole point of that scenario. Anything longer than the ceiling now wraps onto
#: continuation lines aligned under the criterion column.
CRITERION_MIN = 46
CRITERION_MAX = 88


class Palette:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def paint(self, text: str, code: str) -> str:
        return f"{code}{text}{RESET}" if self.enabled else text


def _criterion_width(report: Report) -> int:
    """Wide enough for the longest criterion in this report, within bounds.

    Derived per report rather than fixed, because the library grows: a new
    adversary with a longer contract must not silently lose the half of its
    sentence that says what "pass" means. The floor keeps short reports from
    looking ragged; the ceiling keeps the value column on screen.
    """
    longest = max((len(v.criterion) for v in report.verdicts), default=0)
    return max(CRITERION_MIN, min(CRITERION_MAX, longest))


def _wrap_criterion(crit: str, width: int) -> list[str]:
    """Split a criterion over as few lines as fit, balanced.

    Greedy wrapping at the ceiling wasted a line on one trailing word: the 92
    character sybil contract broke as "...for identical *and* distinct" /
    "payloads". Since the criterion is prose, the fewest lines that fit with the
    characters spread evenly reads better and still never exceeds the column.
    """
    if len(crit) <= width:
        return [crit]
    import math

    lines = math.ceil(len(crit) / width)
    while True:
        segments = textwrap.wrap(crit, math.ceil(len(crit) / lines))
        if len(segments) <= lines:
            return segments
        lines += 1


def render_table(report: Report, *, color: bool = True) -> str:
    p = Palette(color)
    lines: list[str] = []
    lines.append("")
    lines.append(f"  {p.paint('assay', BOLD)}  ·  mechanism: {report.mechanism}")
    if getattr(report, "source", ""):
        lines.append(f"  {p.paint(report.source, DIM)}")
    crit_width = _criterion_width(report)
    rule = "  " + "─" * (STATUS_WIDTH + NAME_WIDTH + crit_width + 16)
    lines.append(rule)
    header = (
        f"  {'':<{STATUS_WIDTH}}  {'scenario':<{NAME_WIDTH}} "
        f"{'criterion':<{crit_width}} {'value':>8}"
    )
    lines.append(p.paint(header, DIM))
    lines.append(rule)

    for v in report.verdicts:
        status = v.status
        colour = {"PASS": GREEN, "FAIL": RED, "INVALID": AMBER}.get(status, DIM)
        label = word(status)
        # Pad to the column *before* painting: colour codes count as characters
        # in a format spec, and "NOT MODELLED" is eight wider than "HELD". Without
        # this the value column drifts on every INVALID row — the one status a
        # reader most needs to line up against its threshold.
        badge = p.paint(f"{label:<{STATUS_WIDTH}}", colour)
        name = v.scenario[:NAME_WIDTH]
        # SKIP rows still show their number: informational scenarios exist to be
        # read, and a blank cell throws away the measurement
        if v.value == float("inf"):
            value = "inf"
        else:
            value = f"{v.value:.3f}"
        # Wrap, never truncate: a criterion is the contract, so its tail is
        # load-bearing ("for identical *and* distinct payloads"). Continuation
        # lines sit under the criterion column and carry no value of their own.
        segments = _wrap_criterion(v.criterion, crit_width) or [""]
        lines.append(f"  {badge}  {name:<{NAME_WIDTH}} {segments[0]:<{crit_width}} {value:>8}")
        for seg in segments[1:]:
            lines.append(f"  {'':<{STATUS_WIDTH}}  {'':<{NAME_WIDTH}} {seg}")

    lines.append(rule)

    invalid = [v for v in report.verdicts if v.status == "INVALID"]
    if invalid:
        lines.append("")
        lines.append(
            p.paint(
                f"  {len(invalid)} scenario(s) were not modelled:",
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
        lines.append(p.paint(f"  {len(fails)} of {len(report.verdicts)} scenarios measured past the line this project draws:", RED))
        from .scenarios import titles as _titles

        plain = _titles()
        for v in fails:
            lines.append("")
            lines.append(f"    {p.paint('✗', RED)} {v.scenario}  {p.paint('— ' + v.detail, DIM)}")
            # The sentence `assay list` prints, repeated here: a FAIL row that
            # shows only a criterion leaves a first-time reader to guess what the
            # scenario was testing.
            if v.scenario in plain:
                lines.append(f"      {p.paint('what it asks:', DIM)} {plain[v.scenario]}")
            lines.append(f"      required: {v.criterion}   measured: {v.value:.3f}")
            if v.suggestion:
                # Only present when the report was asked for suggestions. The
                # label is the point: a FAIL row answers "did it break", and
                # this line is the one that answers "what do I change".
                segments = textwrap.wrap(v.suggestion, 96 - EDIT_INDENT) or [""]
                lines.append(f"      {p.paint('the edit:', BOLD)} {segments[0]}")
                for seg in segments[1:]:
                    lines.append(f"{' ' * EDIT_INDENT}{seg}")
    elif invalid:
        # "all scenarios held" and "1 scenario could not be trusted" were both
        # printed for the same report, because the INVALID branch above and the
        # no-failure branch below were written independently. They are not the
        # same claim: nothing broke, but not everything passed either, and the
        # exit code is 1.
        lines.append("")
        lines.append(
            p.paint(
                f"  no scenario got through, but {len(invalid)} of {len(report.verdicts)} "
                "scenario(s) were not modelled.",
                AMBER,
            )
        )
    else:
        lines.append("")
        lines.append(p.paint("  all scenarios HELD.", GREEN))

    # A non-zero exit with no explanation reads as "the install is broken" in a
    # terminal and as "red build" in CI. Both readings are wrong, and the fix is
    # one sentence plus the command that comes next.
    code = report.exit_code()
    lines.append("")
    if code == 0:
        lines.append(p.paint("  exit 0 — the tool ran; all seven scenarios HELD.", GREEN))
        lines.append(p.paint("  next:  assay run <mechanism.py> --diff before.json   # prove it stayed that way", DIM))
    elif code == 1 and report.failures:
        lines.append(p.paint("  exit 1 — the tool ran; at least one measured past the line this project draws.", AMBER))
        lines.append(p.paint("  next:  assay run <mechanism.py> --suggest   # the smallest edit each THROUGH row implies", DIM))
    elif code == 1:
        # No THROUGH, but at least one scenario was NOT MODELLED. Saying
        # "at least one measured past the line" here would turn a refusal into
        # a penetration; the exit code stays 1 because the suite is not complete.
        count = len(report.invalid)
        lines.append(p.paint(
            f"  exit 1 — not all seven scenarios were scored; {count} "
            f"{'was' if count == 1 else 'were'} not modelled; "
            "none measured past the line this project draws.",
            AMBER,
        ))
        lines.append(p.paint("  next:  assay run <mechanism.py> --help   # what a NOT MODELLED row means", DIM))
    else:
        lines.append(p.paint(f"  exit {code} — nothing was measured; this is the probe's limit, not a verdict.", AMBER))
        lines.append(p.paint("  next:  assay run <mechanism.py> --help   # what the exit codes mean", DIM))
    lines.append("")
    return "\n".join(lines)


def render_json(
    report: Report,
    warnings: Iterable[str] = (),
    comparison: "Comparison | None" = None,
) -> str:
    payload = report.to_dict(warnings)
    for verdict in payload["verdicts"]:
        verdict["value"] = round(float(verdict["value"]), 6)
    if comparison is not None:
        payload["diff"] = comparison.to_dict()
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_markdown(
    report: Report,
    warnings: Iterable[str] = (),
    comparison: "Comparison | None" = None,
) -> str:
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
        lines.append(f"| {mark} {word(v.status)} | `{v.scenario}` | {v.criterion} | `{v.value:.3f}` |")
    lines.append("")
    if report.failures:
        lines.append("## What got through")
        lines.append("")
        for v in report.failures:
            lines.append(f"- **{v.scenario}** — {v.detail}")
            lines.append(f"  - required: {v.criterion}")
            if v.suggestion:
                lines.append(f"  - the edit: {v.suggestion}")
        lines.append("")
    else:
        lines.append("All scenarios HELD.")
        lines.append("")
    if comparison is not None:
        lines += comparison.render_markdown()
    return "\n".join(lines)


def render_list(scenarios: Iterable) -> str:
    lines = ["", "  scenarios", "  " + "─" * 92]
    for s in scenarios:
        maps = f"  {DIM}→ {s.maps_to}{RESET}" if s.maps_to else ""
        lines.append(f"  {s.name:<{NAME_WIDTH}} {s.title}")
        lines.append(f"  {'':<{NAME_WIDTH}} {DIM}{s.criterion}{RESET}{maps}")
        lines.append("")
    return "\n".join(lines)
