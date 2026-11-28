"""Rate — a structural score for a subnet, and the reason it is not a rating.

WHAT THIS IS
------------

A composite of observed supply structure: how many miners are actually paid, how
evenly they split the reward, how much of the subnet's output depends on one
operator, and whether any of that is moving. Every input is a ratio, because
absolute counts are not comparable across subnets — some have 256 UID slots,
some have 1024.

WHAT THIS IS NOT
----------------

**Not a price signal, not an investment rating, and not a recommendation.**

The temptation with a number like this is to sort a list by it and call the top
of the list "the ones to buy". That would be dishonest for two reasons, and both
are structural rather than a matter of caution:

1. **Structure is not value.** A subnet can have a perfectly healthy supply
   distribution and produce a commodity nobody wants. Concentration measures how
   the reward is split, not whether the thing being rewarded is worth anything.

2. **The data cannot see the future.** ``incentive`` is a per-epoch quantity. A
   subnet that looks narrow this week may be mid-migration. Reading a score as a
   forecast converts an observation into a guess while keeping the appearance of
   measurement.

So the score is named ``structural``, it is reported with its components visible
rather than as a single opaque verdict, and every rendering carries the
limitation in the output itself.

Two ceilings constrain the composite, because plain weighted averaging lets one
catastrophic dimension disappear behind three mediocre ones. Both were added
after real runs produced indefensible numbers — see ``PAID_COUNT_CEILING`` and
``TOP1_CEILING`` for the exact cases. If someone later wants to act on it with
capital, that is their decision made with the inputs in front of them — not a
signal this tool issued.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Sequence

from .history import MIN_POINTS_FOR_TREND, Trend
from .scan import SubnetProfile, THIN_SUPPLY

#: A paid set of this size is what a functioning market looks like. Scored on a
#: log curve, because the difference between 3 and 6 suppliers is structural and
#: the difference between 300 and 303 is not.
MARKET_PAID_MINERS = 40
#: Above this, one operator dominates the paid set.
DOMINANT_TOP1 = 0.50

#: A small paid set cannot be "workable" however evenly it splits. Three miners
#: dividing a reward equally is a cartel-shaped coincidence, not a healthy
#: market, and scoring it as one was the first real bug this module had:
#: netuid 42 with 5 paid miners and gini 0.000 scored 77.1 and was reported with
#: no structural problem, above a subnet with 163 paid miners.
#:
#: So size is not just a weighted component — it is a ceiling on the whole score.
PAID_COUNT_CEILING: tuple[tuple[int, float], ...] = (
    (1, 0.0),      # nobody paid: no market at all
    (3, 15.0),     # one or two operators
    (6, 25.0),     # a handful
    (10, 42.0),    # thin
    (16, 58.0),    # can only be "concentrated" at best
    (32, 78.0),    # can approach "workable"
)

#: A dominant operator caps the score for the same reason supplier count does:
#: averaging four components lets one catastrophic dimension hide behind three
#: mediocre ones. netuid 18 scored 46.4 with a top miner holding 90% of the paid
#: set — that is not a mid-band subnet, and a reader glancing at "46" would read
#: it as one.
TOP1_CEILING: tuple[tuple[float, float], ...] = (
    (0.90, 25.0),   # one operator holds almost the entire paid set
    (0.75, 40.0),   # clearly dominant
    (0.60, 58.0),   # cannot honestly be called broad
)


@dataclass(frozen=True, slots=True)
class Component:
    """One input to the score, with its weight and the reason for it."""

    key: str
    label: str
    weight: float
    value: float          # 0..1, higher is structurally healthier
    detail: str


@dataclass(frozen=True, slots=True)
class Rating:
    netuid: int
    name: str
    structural: float               # 0..100
    components: tuple[Component, ...]
    #: how many days of history back the trend component
    history_days: float = 0.0
    history_points: int = 0
    #: the trend label, if there was enough history to compute one
    trend_reading: str = ""

    #: Grade thresholds are deliberately aligned with the ceilings above: the
    #: top bucket starts at 80, which a subnet under 32 paid miners cannot reach
    #: because its own ceiling is 78. Otherwise an 18-miner subnet got labelled
    #: "broad supply" while a 239-miner one got the same label — true of the
    #: arithmetic, false of the meaning.
    GRADE_BROAD = 80.0
    GRADE_WORKABLE = 55.0
    GRADE_CONCENTRATED = 35.0

    @property
    def grade(self) -> str:
        """A coarse bucket. Deliberately dull words, not letters or stars."""
        s = self.structural
        if s >= self.GRADE_BROAD:
            return "broad supply"
        if s >= self.GRADE_WORKABLE:
            return "workable"
        if s >= self.GRADE_CONCENTRATED:
            return "concentrated"
        return "thin"

    @property
    def paid_miners(self) -> int:
        for c in self.components:
            if c.key == "paid_count":
                token = c.detail.split()[0]
                try:
                    return int(token)
                except ValueError:
                    return 0
        return 0

    @property
    def headline(self) -> str:
        """The single most important structural fact, in one clause."""
        paid_n = self.paid_miners
        gini = next((c for c in self.components if c.key == "evenness"), None)
        top1 = next((c for c in self.components if c.key == "top1"), None)

        if paid_n <= 0:
            return "nobody was paid this epoch"
        if paid_n < 4:
            return f"only {paid_n} miner(s) paid — this is not a market"
        if paid_n < 8:
            return f"thin supply — {paid_n} miners paid, an even split proves nothing"
        if top1 and top1.value < 0.40:
            return "one operator supplies most of the commodity"
        if gini and gini.value < 0.40:
            return "the paid set splits very unevenly"
        if paid_n < 16:
            return f"few suppliers ({paid_n}) — watch for capture"
        return "no structural problem visible in this data"


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _paid_count_score(paid: int) -> tuple[float, str]:
    """How many independent suppliers there are.

    Log-scaled against MARKET_PAID_MINERS: supplier count has diminishing
    returns, but it does not saturate at single digits, which is what a sqrt
    curve against 8 did.
    """
    if paid <= 0:
        return 0.0, "nobody was paid this epoch"
    import math

    ratio = min(1.0, math.log1p(paid) / math.log1p(MARKET_PAID_MINERS))
    return ratio, f"{paid} miner{'s' if paid != 1 else ''} paid"


def _size_ceiling(paid: int) -> float | None:
    """The hard cap on a subnet's score, imposed by supplier count alone.

    Returns None when the paid set is large enough not to impose one.
    """
    for threshold, ceiling in PAID_COUNT_CEILING:
        if paid < threshold:
            return ceiling
    return None


def _capture_ceiling(top1: float) -> float | None:
    """The hard cap imposed when one operator dominates the paid set."""
    for threshold, ceiling in TOP1_CEILING:
        if top1 >= threshold:
            return ceiling
    return None


def _evenness_score(gini: float) -> tuple[float, str]:
    """1.0 when the paid set splits perfectly evenly, 0.0 at total capture."""
    return _clamp01(1.0 - gini), f"paid-set gini {gini:.3f}"


def _top1_score(top1: float) -> tuple[float, str]:
    """Penalise a single operator holding most of the paid set."""
    if top1 <= DOMINANT_TOP1:
        return _clamp01(1.0 - top1 / (DOMINANT_TOP1 * 2)), f"top miner {top1:.1%}"
    return _clamp01((1.0 - top1) / (1.0 - DOMINANT_TOP1) * 0.4), (
        f"top miner {top1:.1%} — dominant"
    )


def _participation_score(earning_fraction: float) -> tuple[float, str]:
    """Share of registered miners that earn. Weak evidence, hence low weight."""
    return _clamp01(earning_fraction / 0.30), f"{earning_fraction:.1%} of registered earn"


def _trend_score(trend: Trend | None) -> tuple[float, str] | None:
    """Direction, when there is enough history to have one."""
    if trend is None or not trend.enough_points:
        return None
    reading = trend.reading.lower()
    if "widening" in reading:
        return 0.85, f"widening over {trend.span_days:.0f}d"
    if "narrowing" in reading:
        return 0.20, f"narrowing over {trend.span_days:.0f}d"
    if "mixed" in reading:
        return 0.50, f"mixed over {trend.span_days:.0f}d"
    if "fewer paid" in reading or "more concentrated" in reading:
        return 0.35, f"{reading} over {trend.span_days:.0f}d"
    if "less concentrated" in reading:
        return 0.70, f"less concentrated over {trend.span_days:.0f}d"
    return 0.55, f"stable over {trend.span_days:.0f}d"


WEIGHTS = {
    "paid_count": 0.32,
    "evenness": 0.26,
    "top1": 0.24,
    "participation": 0.10,
    "trend": 0.08,
}


def rate(
    profile: SubnetProfile,
    *,
    trend: Trend | None = None,
) -> Rating:
    """Compose a structural score from an observed profile and optional history."""
    components: list[Component] = []

    v, d = _paid_count_score(profile.earning_miners)
    components.append(Component("paid_count", "Independent suppliers", WEIGHTS["paid_count"], v, d))

    v, d = _evenness_score(profile.earning_gini)
    components.append(Component("evenness", "Evenness of the paid set", WEIGHTS["evenness"], v, d))

    v, d = _top1_score(profile.top1_of_earning)
    components.append(Component("top1", "Largest single supplier", WEIGHTS["top1"], v, d))

    v, d = _participation_score(profile.earning_fraction)
    components.append(Component("participation", "Share of registered miners earning", WEIGHTS["participation"], v, d))

    trend_result = _trend_score(trend)
    if trend_result is not None:
        v, d = trend_result
        components.append(Component("trend", "Direction of travel", WEIGHTS["trend"], v, d))

    # Renormalise over the components that actually ran, so a subnet without
    # history is not punished for the missing dimension — it is simply scored on
    # what is known, and the report says so.
    total_weight = sum(c.weight for c in components)
    structural = 100.0 * sum(c.weight * c.value for c in components) / total_weight

    # A single catastrophic dimension caps the whole score. Averaging is what
    # let a 5-miner subnet read as "broad supply", and what would let a 90%
    # capture read as mid-band. Neither may average its way out.
    for ceiling in (
        _size_ceiling(profile.earning_miners),
        _capture_ceiling(profile.top1_of_earning),
    ):
        if ceiling is not None:
            structural = min(structural, ceiling)

    return Rating(
        netuid=profile.netuid,
        name=profile.name,
        structural=round(structural, 1),
        components=tuple(components),
        history_days=trend.span_days if trend else 0.0,
        history_points=trend.points if trend else 0,
        trend_reading=trend.reading if trend and trend.enough_points else "",
    )


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------

DISCLAIMER = (
    "Structural only. This scores how a subnet's reward is distributed, not "
    "whether the commodity is worth anything, and it cannot see the future."
)


def render(rating: Rating, *, color: bool = True) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    AMBER = "\033[33m"
    RED = "\033[31m"
    RESET = "\033[0m"

    def paint(s: str, c: str) -> str:
        return f"{c}{s}{RESET}" if color else s

    score_color = (
        GREEN if rating.structural >= Rating.GRADE_BROAD
        else AMBER if rating.structural >= Rating.GRADE_WORKABLE
        else RED
    )

    lines = [
        "",
        f"  {paint(f'assay rate · netuid {rating.netuid}', BOLD)}  {paint(rating.name or '—', DIM)}",
        "  " + "─" * 76,
        f"  structural  {paint(f'{rating.structural:5.1f}', score_color)} / 100   "
        f"{paint(rating.grade, score_color)}",
        f"  {DIM}{rating.headline}{RESET}",
        "",
        f"  {DIM}{'component':<34} {'weight':>7} {'score':>6}  evidence{RESET}",
    ]

    for c in rating.components:
        bar_len = int(round(c.value * 12))
        bar = "█" * bar_len + "░" * (12 - bar_len)
        lines.append(
            f"  {c.label:<34} {c.weight:>6.0%} {c.value:>6.2f}  {DIM}{bar}  {c.detail}{RESET}"
        )

    if rating.history_points < MIN_POINTS_FOR_TREND:
        lines += [
            "",
            f"  {DIM}history: {rating.history_points} observation(s) — the trend component is"
            f" excluded from the score{RESET}",
            f"  {DIM}run `assay history --record` regularly to include direction of travel{RESET}",
        ]

    lines += ["", f"  {paint(DISCLAIMER, DIM)}", ""]
    return "\n".join(lines)


def render_table(ratings: Sequence[Rating], *, color: bool = True) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    AMBER = "\033[33m"
    RED = "\033[31m"
    RESET = "\033[0m"

    def paint(s: str, c: str) -> str:
        return f"{c}{s}{RESET}" if color else s

    lines = [
        "",
        f"  {paint('assay rate', BOLD)}  ·  {len(ratings)} subnet(s), ranked by structural score",
        "  " + "─" * 100,
        f"  {'netuid':>6}  {'subnet':<16} {'score':>6} {'grade':<14} {'paid':>5} "
        f"{'gini*':>6} {'top1':>6}  headline",
        "  " + "─" * 100,
    ]

    for r in ratings:
        paid = next((c for c in r.components if c.key == "paid_count"), None)
        gini = next((c for c in r.components if c.key == "evenness"), None)
        top1 = next((c for c in r.components if c.key == "top1"), None)
        c = (
            GREEN if r.structural >= Rating.GRADE_BROAD
            else AMBER if r.structural >= Rating.GRADE_WORKABLE
            else RED
        )
        name = (r.name or "—")[:16]
        paid_n = str(r.paid_miners) if paid else "?"
        gini_v = float(gini.detail.split()[-1]) if gini else 0.0
        top1_v = top1.detail.split()[-1] if top1 else "?"
        lines.append(
            f"  {r.netuid:>6}  {name:<16} {paint(f'{r.structural:>6.1f}', c)} {r.grade:<14} "
            f"{paid_n:>5} {gini_v:>6.3f} {top1_v:>6}  {DIM}{r.headline}{RESET}"
            if color
            else f"  {r.netuid:>6}  {name:<16} {r.structural:>6.1f} {r.grade:<14} "
            f"{paid_n:>5} {gini_v:>6.3f} {top1_v:>6}  {r.headline}"
        )

    lines += ["  " + "─" * 100, "", f"  {paint(DISCLAIMER, DIM)}", ""]
    return "\n".join(lines)


def render_json(r: Rating) -> str:
    return json.dumps(
        {
            "netuid": r.netuid,
            "name": r.name,
            "structural": r.structural,
            "grade": r.grade,
            "headline": r.headline,
            "components": [
                {
                    "key": c.key,
                    "label": c.label,
                    "weight": c.weight,
                    "score": round(c.value, 4),
                    "detail": c.detail,
                }
                for c in r.components
            ],
            "history": {
                "points": r.history_points,
                "days": round(r.history_days, 1),
                "trend": r.trend_reading or None,
            },
            "disclaimer": DISCLAIMER,
        },
        indent=2,
    )
