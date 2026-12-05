"""Two runs of one mechanism, compared — did the edit fix it?

`--suggest` prints the smallest edit a failure implies. This module answers the
question that follows it, and the only one that matters afterwards: did the
repair work, and what did it cost?

A comparison is only worth the arithmetic if both sides were measured under the
same conditions, so the baseline records them (`seed`, `sigma`, and where the
population came from) and a run that differs in any of them is *refused* rather
than subtracted: two seeds are two populations, and a number derived from them
would look like a repair without being one. `Incomparable` is the refusal, and
its message names the command that fixes it.

One direction of reading holds for the whole library, by construction: every
scenario is a ceiling (`value > threshold` is the failure), so a negative delta
always means the mechanism did better on that measure, whatever the measure is.
That is what lets one column of signed numbers be read without a per-row legend.

    assay run my_mechanism.py -f json -o before.json   # the mechanism as it is
    $EDITOR my_mechanism.py                            # apply the suggestion
    assay run my_mechanism.py --diff before.json       # what moved, and why
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from .report import AMBER, BOLD, DIM, GREEN, RED, Palette, word
from .types import Report, Verdict

#: Every comparison row lands in exactly one of these, and they sum to the rows
#: compared — a summary a reader can check against the table above it.
KINDS = ("fixed", "broke", "short", "held")

#: Plural-safe label per kind, used in the one summary line.
KIND_LABEL = {
    "fixed": "fixed",
    "broke": "got through",
    "short": "still short",
    "held": "held",
}

NAME_WIDTH = 20


class Incomparable(Exception):
    """The two runs cannot be compared, and the reason is the answer.

    Raised instead of returning a number: a delta between two populations is
    the fabricated verdict this project exists to refuse.
    """


@dataclass(frozen=True, slots=True)
class Conditions:
    """What a run was measured under. Two runs must share all three."""

    seed: int | None
    sigma: float | None
    #: Where the population came from — the live replay header, or empty for
    #: the synthetic library. It carries the block height, so two snapshots of
    #: the same subnet are two different populations.
    source: str = ""


@dataclass(frozen=True, slots=True)
class Change:
    """One scenario, before and after. Both sides were measured."""

    before: Verdict
    after: Verdict

    @property
    def delta(self) -> float | None:
        """after − before, or None when a side is unbounded.

        A scenario that measured `inf` (a copier paid while the original was
        not) has no finite difference; subtracting infinity from infinity would
        print `nan` and read as a number.
        """
        if math.isfinite(self.before.value) and math.isfinite(self.after.value):
            return self.after.value - self.before.value
        return None

    @property
    def kind(self) -> str:
        was, now = self.before.status, self.after.status
        if was == "PASS" and now == "PASS":
            return "held"
        if was != "PASS" and now == "PASS":
            return "fixed"
        if was == "PASS":
            return "broke"
        # Neither is a pass. The status may still have moved (FAIL to INVALID
        # and back), which is why the row prints both rather than the bucket.
        return "short"


@dataclass(frozen=True, slots=True)
class Comparison:
    baseline: str
    before_mechanism: str
    after_mechanism: str
    changes: tuple[Change, ...]
    #: Scenarios present in one run and not the other. Named, not dropped: a
    #: diff that hides rows is a diff the reader cannot check.
    unchecked: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def of_kind(self, kind: str) -> tuple[Change, ...]:
        return tuple(c for c in self.changes if c.kind == kind)

    @property
    def counts(self) -> dict[str, int]:
        return {kind: len(self.of_kind(kind)) for kind in KINDS}

    @property
    def summary_line(self) -> str:
        counts = self.counts
        return " · ".join(f"{counts[k]} {KIND_LABEL[k]}" for k in KINDS)

    def to_dict(self) -> dict:
        return {
            "baseline": self.baseline,
            "before_mechanism": self.before_mechanism,
            "after_mechanism": self.after_mechanism,
            "summary": self.counts,
            "unchecked": list(self.unchecked),
            "warnings": list(self.notes),
            "verdicts": [
                {
                    "scenario": change.after.scenario,
                    "kind": change.kind,
                    "before": {
                        "status": change.before.status,
                        "value": change.before.value,
                        "threshold": change.before.threshold,
                    },
                    "after": {
                        "status": change.after.status,
                        "value": change.after.value,
                        "threshold": change.after.threshold,
                    },
                    "delta": change.delta,
                }
                for change in self.changes
            ],
        }

    def render_table(self, *, color: bool = True) -> str:
        p = Palette(color)
        width = 2 + NAME_WIDTH + 2 + 21 + 2 + 21 + 3 + 7
        rule = "  " + "─" * width
        lines = [
            "",
            f"  {p.paint('the repair', BOLD)}, against {self.baseline}",
            rule,
            p.paint(
                f"  {'scenario':<{NAME_WIDTH}}  {'before':<21}  {'after':<21}  {'change':>7}",
                DIM,
            ),
            rule,
        ]
        for change in self.changes:
            lines.append(
                f"  {change.after.scenario[:NAME_WIDTH]:<{NAME_WIDTH}}  "
                f"{_status(change.before.status, p)} {_value(change.before.value):>8}  "
                f"{_status(change.after.status, p)} {_value(change.after.value):>8}   "
                f"{_delta(change, p)}"
            )
        lines.append(rule)
        lines.append(f"  {self.summary_line}")
        if self.unchecked:
            lines.append(
                p.paint(
                    f"  not compared (in one run only): {', '.join(self.unchecked)}", DIM
                )
            )
        for note in self.notes:
            lines.append(p.paint(f"  ⚠️  {note}", AMBER))
        lines.append("")
        return "\n".join(lines)

    def render_markdown(self) -> list[str]:
        """The same rows for `-f markdown`, in the report's own table style."""
        lines = ["## The repair", "", f"Against `{self.baseline}`.", ""]
        lines.append("| | scenario | before | after | change |")
        lines.append("|---|---|---|---|---|")
        for change in self.changes:
            lines.append(
                f"| | `{change.after.scenario}` "
                f"| {_mark(change.before)} `{_value(change.before.value)}` "
                f"| {_mark(change.after)} `{_value(change.after.value)}` "
                f"| `{_signed(change)}` |"
            )
        lines += ["", f"**{self.summary_line}**."]
        if self.unchecked:
            lines.append("")
            lines.append(f"Not compared (in one run only): {', '.join(self.unchecked)}.")
        for note in self.notes:
            lines.append("")
            lines.append(f"> ⚠️ {note}")
        lines.append("")
        return lines


def _mark(verdict: Verdict) -> str:
    mark = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭️", "INVALID": "⚠️"}.get(verdict.status, "?")
    return f"{mark} {word(verdict.status)}"


def _value(value: float) -> str:
    return "inf" if not math.isfinite(value) else f"{value:.3f}"


def _signed(change: Change) -> str:
    return "n/a" if change.delta is None else f"{change.delta:+.3f}"


def _status(status: str, p: Palette) -> str:
    colour = {"PASS": GREEN, "FAIL": RED, "INVALID": AMBER}.get(status, DIM)
    return p.paint(f"{word(status):<12}", colour)


def _delta(change: Change, p: Palette) -> str:
    if change.delta is None:
        return p.paint(f"{'n/a':>7}", DIM)
    # Lower is better on every measure in the library, so one colour rule holds
    # for all seven rows. Padded before painting: a colour code counts as a
    # character in a format spec, so the column would drift otherwise.
    colour = GREEN if change.delta < 0 else (RED if change.delta > 0 else DIM)
    return p.paint(f"{change.delta:+7.3f}", colour)


def load(path: str | Path) -> Report:
    """Read a baseline written by `assay run -f json`.

    Every failure here is a refusal with the command that would fix it, because
    the alternative — guessing what the file meant — is what produced the false
    positive on SN22.
    """
    p = Path(path).expanduser()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Incomparable(
            f"no baseline at {path} — record one with `assay run <mechanism> "
            f"-f json -o {path}` before editing the mechanism"
        ) from None
    except (OSError, ValueError) as exc:
        raise Incomparable(f"{path} is not readable JSON ({exc})") from None
    if not isinstance(raw, dict) or "verdicts" not in raw:
        raise Incomparable(
            f"{path} is JSON but not a run report; `assay run <mechanism> -f json` "
            "is what writes one"
        )
    try:
        return Report.from_dict(raw)
    except (TypeError, ValueError, KeyError) as exc:
        raise Incomparable(
            f"{path} has a verdict row this version cannot read ({exc})"
        ) from None


def require_same_conditions(
    baseline: Report, current: Conditions, *, path: str = "the baseline"
) -> None:
    """Refuse a comparison the two runs cannot support.

    Pre-run on purpose: nothing is measured, so nothing is printed that could be
    mistaken for a repair.
    """
    recorded = Conditions(baseline.seed, baseline.sigma, baseline.source or "")
    if recorded.seed is None or recorded.sigma is None:
        raise Incomparable(
            f"{path} does not record the seed and sigma it was measured at, so this "
            "run cannot be shown to reproduce its population — re-record it with "
            f"`assay run <mechanism> -f json -o {path}`"
        )
    if recorded.seed != current.seed or recorded.sigma != current.sigma:
        rerun = f"--seed {recorded.seed}"
        if recorded.sigma != current.sigma:
            rerun += f" --sigma {recorded.sigma:g}"
        raise Incomparable(
            f"{path} was measured at seed {recorded.seed}, sigma {recorded.sigma:g}; "
            f"this run is seed {current.seed}, sigma {current.sigma:g}. Two seeds are "
            f"two populations — re-run with {rerun} to compare one mechanism."
        )
    if recorded.source != current.source:
        raise Incomparable(
            f"{path} replayed {recorded.source or 'the synthetic population'}; this "
            f"run replayed {current.source or 'the synthetic population'}. A diff "
            "across two snapshots compares the chain, not the mechanism."
        )


def compare(before: Report, after: Report, *, baseline: str = "the baseline") -> Comparison:
    """Pair the two runs scenario by scenario, in the report's own order.

    ``after`` supplies the order because it is the run the reader is looking at;
    `honest_baseline` first is a property of the report, not of the file it came
    from.
    """
    before_by_name = {v.scenario: v for v in before.verdicts}
    after_by_name = {v.scenario: v for v in after.verdicts}
    shared = [v.scenario for v in after.verdicts if v.scenario in before_by_name]
    if not shared:
        raise Incomparable(
            f"{baseline} shares no scenario with this run, so there is nothing to "
            "compare — run both with the same --scenario"
        )

    changes = tuple(Change(before_by_name[name], after_by_name[name]) for name in shared)
    unchecked = tuple(
        [name for name in before_by_name if name not in after_by_name]
        + [name for name in after_by_name if name not in before_by_name]
    )

    notes: list[str] = []
    if before.mechanism != after.mechanism:
        notes.append(
            f"the baseline measured {before.mechanism}, this run measured "
            f"{after.mechanism} — read this as two mechanisms side by side, not a repair"
        )
    for change in changes:
        if change.before.threshold == change.after.threshold:
            continue
        # The criterion is what the number is judged against. If it moved, part
        # of the change is the contract, not the mechanism — the SN22 rule.
        notes.append(
            f"{change.after.scenario}'s limit moved from {change.before.threshold:g} "
            f"to {change.after.threshold:g} between these runs, so part of this row "
            "is a change of criterion, not of the mechanism"
        )

    return Comparison(
        baseline=baseline,
        before_mechanism=before.mechanism,
        after_mechanism=after.mechanism,
        changes=changes,
        unchecked=unchecked,
        notes=tuple(notes),
    )
