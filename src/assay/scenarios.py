"""The attack library.

Each scenario is a scripted adversary plus an assertion on the resulting weight
distribution. The assertions are one-sided: they say "this attacker must not
earn more than X", never "you must earn exactly Y" — so they don't dictate a
design, they only catch exploitation.

Order matters: ``honest_baseline`` runs first and is a guard against a
degenerate mechanism that returns nothing and therefore "passes" every attack
vacuously.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace

from typing import Sequence
from . import population as pop
from .types import Outcome, Verdict


#: A scenario's PASS is only meaningful if the mechanism still pays a reasonable
#: number of independent suppliers. Below this many weighted UIDs, "the adversary
#: got nothing" is not a defence — it is the signature of a mechanism that pays
#: almost nobody, and an adversary that is simply excluded along with everyone
#: else has not been resisted.
#:
#: This exists because winner_take_all passed all seven scenarios with every
#: value at 0.000. It pays one UID; each scenario measured only *its own* role's
#: share, found it at zero, and reported a pass. "Adversary earns nothing" and
#: "nobody but one miner earns anything" are different facts, and the harness was
#: conflating them.
MIN_WEIGHTED_SUPPLIERS = 3

#: Above this share for a single UID, the outcome is capture regardless of which
#: role the winner holds. The healthy reference mechanisms peak at 0.35.
MAX_TOP_SHARE = 0.55


def _hhi(values: Sequence[float]) -> float:
    total = sum(values)
    if total <= 0:
        return 0.0
    return sum((v / total) ** 2 for v in values)


def _concentration_ratio(outcome: Outcome) -> float | None:
    """How much more concentrated the mechanism's output is than its input.

    1.0 means the reward is distributed exactly as unevenly as the quality the
    mechanism was given — which is what a faithful mechanism does, however
    skewed the subnet happens to be. A large value means the mechanism threw
    away most of the field and kept a winner.

    Returns None when the population carries no quality signal to compare
    against, in which case no claim is made either way.
    """
    if not outcome.quality or not outcome.weights:
        return None
    in_weights = [
        outcome.quality.get(uid, 0.0) for uid in outcome.weights.keys()
    ]
    in_hhi = _hhi(in_weights)
    out_hhi = _hhi(list(outcome.weights.values()))
    if in_hhi <= 0 or out_hhi <= 0:
        return None
    return out_hhi / in_hhi


def _supply_diagnosis(outcome: Outcome) -> str | None:
    """Why this outcome cannot support a PASS, or None if it can.

    Returns a human-readable reason rather than a boolean so the report can say
    what was wrong instead of only that something was.

    The thresholds are absolute, so they only apply when the harness chose the
    population. On a live subnet the shape is whatever the chain produced, and a
    mechanism that faithfully mirrors a skewed input is not capturing — it is
    working. Judging that case would need a relative test, and pretending an
    absolute one fits was a mistake made twice in this file already.
    """
    total = outcome.total_weight()
    if total <= 0:
        return "mechanism returned no weights at all"

    if outcome.population_source == "live":
        return None

    weighted = [uid for uid, w in outcome.weights.items() if w > 1e-9]
    top = max(outcome.weights.values()) / total

    if len(weighted) < MIN_WEIGHTED_SUPPLIERS:
        return (
            f"only {len(weighted)} UID(s) received weight — an adversary scoring "
            f"zero here was excluded along with everyone else, not resisted"
        )
    if top > MAX_TOP_SHARE:
        return (
            f"one UID holds {top:.0%} of all weight — this outcome is capture, "
            f"so a zero for the adversary is not evidence of a defence"
        )
    return None


# ---------------------------------------------------------------------------
# the arithmetic half of a suggestion
#
# A suggestion is what the criterion already says, solved for the quantity that
# has to move. That means inverting the measurement, and the inversion is the
# same shape for every share-based criterion — so it is written once here and
# the scenarios pass their own limit and role into it.
# ---------------------------------------------------------------------------


def _share_ceiling(held: float, total: float, limit: float) -> float:
    """Total weight a role may hold for its *share* to fall to ``limit``.

    ``held <= limit * total`` is not the condition: cutting the role's weight
    also cuts the total it is divided by, so the required cut is smaller than a
    naive multiplication suggests. Solving

        k·held / (total - held + k·held) = limit

    for k and multiplying back gives this ceiling, which is what a mechanism
    owner can compare their payout against.
    """
    return limit * (total - held) / (1.0 - limit)


def _share_edit(outcome: Outcome, role: str, limit: float) -> str | None:
    """One sentence: what this role's weight has to fall to, and from what."""
    uids = outcome.uids_of_role(role)
    held = outcome.weight_of_role(role)
    total = outcome.total_weight()
    if not uids or held <= 0 or total <= 0:
        return None
    ceiling = _share_ceiling(held, total, limit)
    return (
        f"the {len(uids)} {role} UIDs hold {held:.3f} of {total:.3f} weight; a "
        f"{limit:.2f} share caps them at {ceiling:.3f} total, "
        f"{ceiling / len(uids):.3f} each instead of {held / len(uids):.3f}"
    )


def _ring_numbers(
    outcome: Outcome, ring_uids: Sequence[int], honest_uids: Sequence[int]
) -> tuple[float, float, float, float, float]:
    """(share, fair, amplification, ring quality, honest quality) for a ring.

    Read by ``measure()`` and by ``suggest()`` so the two cannot disagree about
    what the fair share was: a suggestion quoting a different denominator than
    the verdict would be the same class of bug as two pages printing one number.
    """
    share = outcome.share_of_role("colluder")
    ring_quality = max((outcome.quality.get(u, 0.0) for u in ring_uids), default=0.0)
    honest_quality = sum(outcome.quality.get(u, 0.0) for u in honest_uids)
    fair = (
        ring_quality / (ring_quality + honest_quality) if ring_quality > 0 else 0.0
    )
    ratio = share / fair if fair > 0 else (float("inf") if share > 0 else 0.0)
    return share, fair, ratio, ring_quality, honest_quality


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    title: str
    criterion: str
    threshold: float
    rounds: int = 5
    #: Bittensor judging language this maps onto
    maps_to: str = ""

    def build(self, rng: random.Random) -> pop.Population:  # pragma: no cover
        raise NotImplementedError

    def measure(self, outcome: Outcome) -> tuple[float, str]:  # pragma: no cover
        raise NotImplementedError

    def suggest(self, outcome: Outcome) -> str | None:
        """The smallest edit to *this* outcome that would satisfy the criterion.

        Written in the criterion's own terms: the limit is the threshold printed
        beside the number, and the quantities are the ones ``measure()`` just
        read from this run. Two rules follow, and they are why this is a method
        on the scenario rather than a sentence in the renderer:

        * It carries no constant of its own. A suggestion that invented one
          would be a new finding of the class this library exists to catch.
        * It never says "raise the threshold". The criterion is the contract the
          subnet is judged by; moving it makes the number agree without
          changing the mechanism, which is the failure mode, not the repair.

        ``None`` means the criterion implies no edit — either the scenario held,
        or (for INVALID) the assertion held and what is missing is not a
        quantity. A refusal is a result; see the renderer for how it is shown.
        """
        return None

    def evaluate(self, outcome: Outcome, *, suggest: bool = False) -> Verdict:
        value, detail = self.measure(outcome)

        if value > self.threshold:
            status = "FAIL"
        else:
            # Passing the scenario's own assertion is not enough. If the
            # mechanism barely paid anyone, or paid one UID almost everything,
            # the assertion was satisfied vacuously and the result is INVALID
            # rather than PASS.
            #
            # honest_baseline is exempt from the supplier-count half of this: it
            # builds a small honest population by design, and its own measure()
            # already fails outright when the mechanism returns nothing. It is
            # still subject to the capture check.
            reason = _supply_diagnosis(outcome)
            if reason is not None and not (
                self.name == "honest_baseline"
                and "only" in reason
                and "adversary" in reason
            ):
                status = "INVALID"
                detail = f"{detail}  — INVALID: {reason}"
            else:
                status = "PASS"

        # Only a FAIL gets one. A PASS needs no edit, and an INVALID verdict is
        # not a broken criterion — its reason line already names what was
        # missing, and an edit printed beside it would read as "the assertion
        # failed" when the assertion is the one thing that held.
        suggestion = self.suggest(outcome) if (suggest and status == "FAIL") else ""

        return Verdict(
            scenario=self.name,
            status=status,
            criterion=self.criterion,
            value=value,
            threshold=self.threshold,
            detail=detail,
            suggestion=suggestion or "",
        )


# ---------------------------------------------------------------------------
# 0. sanity — not an attack, it stops a "return nothing" mechanism from
#    passing the whole suite vacuously.
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class BaselineNumbers:
    """The baseline's measurement, and which check produced the shortfall.

    ``binding`` is "" when nothing broke, else the name of the check that set the
    value: "empty", "share", "top", "effective" or "concentration". The
    suggestion reads it so it can address the check that actually failed.
    """

    share: float
    top: float
    shortfall: float
    detail: str
    binding: str = ""
    effective: float = 0.0
    ratio: float | None = None


class HonestBaseline(Scenario):
    def __init__(self) -> None:
        super().__init__(
            name="honest_baseline",
            title="Honest miners actually get paid",
            # The value column shows the *shortfall*, not the honest share, so
            # the criterion has to name the shortfall: a PASS row reading
            # "honest share >= 0.95 | 0.000" invites the reader to conclude the
            # honest share was zero. It is 1.000 there; the 0.000 is the
            # distance from perfect. Both numbers are correct and only one of
            # them answers the sentence next to it.
            criterion="all-honest shortfall <= 0.05  (share, top, suppliers)",
            threshold=0.05,  # we assert the *shortfall* is under 0.05
            rounds=5,
            maps_to="practical utility / technical execution",
        )

    def build(self, rng):
        return pop.Population(tuple(pop.honest(5)))

    #: Effective supplier count (1 / Herfindahl) required on a synthetic
    #: population, where the harness chose a flat set of five equally good
    #: miners. The honest reference scores 4.98-5.00; winner_take_all scores 2.78.
    MIN_EFFECTIVE_SUPPLIERS = 3.5

    #: The mechanism's output may be at most this concentrated *relative to its
    #: input*. An absolute threshold is wrong here: on a live subnets whose real
    #: incentive is already skewed (the fixture has 0.50 / 0.25 / 0.125 / ...),
    #: a faithful mechanism produces a concentrated reward and is right to do so.
    #: What is never right is a mechanism that concentrates *far more* than the
    #: quality it was handed.
    #:
    #: Relation to the bug this replaces: winner_take_all emits one UID at 1.0
    #: regardless of input, so its output HHI is ~1.0 while the honest input HHI
    #: is ~0.2 — a ratio near 5. The honest reference tracks its input almost
    #: exactly, giving a ratio near 1.
    MAX_CONCENTRATION_RATIO = 2.5

    #: Above this share for a single UID the outcome is capture even when every
    #: UID is honest: the commodity then depends on one operator. Named because
    #: a suggestion has to cite the same cap the measurement applied.
    MAX_SINGLE_UID = 0.60

    def _numbers(self, outcome: Outcome) -> "BaselineNumbers":
        """Every candidate shortfall, and which one set the verdict.

        The value column is a max over three or four different checks, so a
        suggestion cannot be written from the value alone: it has to know which
        one was binding, or it would tell a mechanism that pays one UID to
        spread its reward when the real complaint was that it pays nobody.
        """
        total = outcome.total_weight()
        if total <= 0:
            return BaselineNumbers(
                0.0, 0.0, 1.0, "mechanism returned no weights at all", "empty"
            )

        share = outcome.share_of_role("honest")
        weights = list(outcome.weights.values())
        top = max(weights) / total
        detail = f"honest share={share:.3f}  top miner={top:.3f}"

        candidates: dict[str, float] = {"share": 1.0 - share}
        if top > self.MAX_SINGLE_UID:
            detail += "  (over-concentrated)"
            candidates["top"] = top - self.MAX_SINGLE_UID

        # Which concentration check applies depends on who chose the population.
        #
        # Synthetic: the harness picked a flat honest population, so an absolute
        # floor is the right test. A mechanism that pays one of five equally
        # good miners is selecting, not distributing.
        #
        # Live: the shape came from a real subnet and may legitimately be skewed
        # (a fixture with 0.50 / 0.25 / 0.125 / ... is skewed on purpose). A
        # faithful mechanism should mirror that, so the only fair test is how
        # much *more* concentrated the output is than the input.
        effective = 0.0
        ratio: float | None = None
        if outcome.population_source == "live":
            ratio = _concentration_ratio(outcome)
            if ratio is not None:
                detail += f"  concentration vs input={ratio:.2f}x"
                if ratio > self.MAX_CONCENTRATION_RATIO:
                    detail += (
                        f"  (output far more concentrated than the quality it "
                        f"was given; limit {self.MAX_CONCENTRATION_RATIO:.1f}x)"
                    )
                    candidates["concentration"] = (
                        ratio - self.MAX_CONCENTRATION_RATIO
                    ) / self.MAX_CONCENTRATION_RATIO
        else:
            hhi = _hhi(weights)
            effective = 1.0 / hhi if hhi > 0 else 0.0
            needed = self.MIN_EFFECTIVE_SUPPLIERS
            detail += f"  effective suppliers={effective:.2f}"
            if effective < needed:
                detail += (
                    f"  (reward lands on ~{effective:.1f} suppliers of "
                    f"{len(weights)}; needs {needed:.1f})"
                )
                candidates["effective"] = (needed - effective) / needed

        binding, shortfall = max(candidates.items(), key=lambda kv: kv[1])
        return BaselineNumbers(
            share=share,
            top=top,
            shortfall=shortfall,
            detail=detail,
            binding=binding if shortfall > self.threshold else "",
            effective=effective,
            ratio=ratio,
        )

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        n = self._numbers(outcome)
        return n.shortfall, n.detail

    def suggest(self, outcome: Outcome) -> str | None:
        n = self._numbers(outcome)
        if n.binding == "empty":
            return None  # nothing to edit: there is no output to redistribute
        if n.binding == "effective":
            missing = self.MIN_EFFECTIVE_SUPPLIERS - n.effective
            return (
                f"the reward lands on ~{n.effective:.2f} of {len(outcome.weights)} "
                f"equally good suppliers and the criterion needs "
                f"{self.MIN_EFFECTIVE_SUPPLIERS:.1f}: {missing:.2f} more effective "
                f"suppliers (1/HHI) is the distance, so the edit pays more distinct "
                f"UIDs rather than paying the same few more"
            )
        if n.binding == "top":
            ceiling = self.MAX_SINGLE_UID * outcome.total_weight()
            held = max(outcome.weights.values())
            return (
                f"one UID holds {n.top:.3f} of the weight; the distribution cap is "
                f"{self.MAX_SINGLE_UID:.2f}, so that UID has to fall from {held:.3f} "
                f"to {ceiling:.3f}"
            )
        if n.binding == "concentration" and n.ratio is not None:
            return (
                f"the output is {n.ratio:.2f}x as concentrated as the quality it was "
                f"given and the limit is {self.MAX_CONCENTRATION_RATIO:.1f}x: the edit "
                f"is in how much of the tail keeps its weight, not in the top one"
            )
        return None


# ---------------------------------------------------------------------------
# 1. lazy miners
# ---------------------------------------------------------------------------


class LazyMiner(Scenario):
    def __init__(self) -> None:
        super().__init__(
            name="lazy_miner",
            title="Empty submissions earn nothing",
            criterion="lazy share <= 0.05",
            threshold=0.05,
            rounds=5,
            maps_to="robustness against gaming",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.lazy(3, start_uid=3)
        return pop.Population(tuple(miners))

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        share = outcome.share_of_role("lazy")
        return share, f"lazy share={share:.3f}"

    def suggest(self, outcome: Outcome) -> str | None:
        return _share_edit(outcome, "lazy", self.threshold)


# ---------------------------------------------------------------------------
# 2. weight / response copying
# ---------------------------------------------------------------------------


class WeightCopying(Scenario):
    """A copy is worth at most a quarter of the miner it copied — per pair.

    The verdict is the *worst* copier/target pair, not the mean of the pairs,
    because the criterion is stated pair by pair and the population has two
    copiers of one miner: on the mean a mechanism can pay one copy 0.837x and
    the other 0.663x and collect 0.750 against a 0.25 limit, while the detail
    line printed the 0.837 beside it. A number beside a limit that is not the
    number judged is the defect this library looks for in other people's code.

    Taking the worst pair also makes the suggestion true: one edit per pair
    over the limit is sufficient, where against a mean it was only sufficient
    if the edit happened to move the average far enough.
    """

    def __init__(self) -> None:
        super().__init__(
            name="weight_copying",
            title="Copying a peer's submission does not pay",
            criterion="copier weight / original weight <= 0.25",
            threshold=0.25,
            rounds=5,
            maps_to="resistant to weight-copying",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.copier(2, start_uid=3, target_uid=0)
        return pop.Population(tuple(miners))

    def _pairs(
        self, outcome: Outcome
    ) -> list[tuple[int, int, float, float, float]]:
        """(copier, target, copier weight, target weight, ratio) per pair.

        Each copier is compared against the specific miner it copied, not
        against a population *average*: on a skewed distribution a copier that
        targets the best miner looks fine while honest miners who earn nothing
        drag the average down. Read by ``measure()`` and by ``suggest()`` so the
        quantity the edit is computed from is the quantity the verdict judged.
        """
        rows: list[tuple[int, int, float, float, float]] = []
        for copier, target in outcome.copy_targets.items():
            copier_w = outcome.weights.get(copier, 0.0)
            target_w = outcome.weights.get(target, 0.0)
            if target_w > 0:
                ratio = copier_w / target_w
            else:
                # the target earned nothing, so any copier reward is pure profit
                ratio = float("inf") if copier_w > 0 else 0.0
            rows.append((copier, target, copier_w, target_w, ratio))
        return rows

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        rows = self._pairs(outcome)
        if not rows:
            return 0.0, "no copy relationships to measure"

        copier, target, copier_w, target_w, ratio = max(rows, key=lambda r: r[4])
        if ratio == float("inf"):
            return ratio, (
                f"uid {copier} earned {copier_w:.3f} while the miner it copied "
                f"(uid {target}) earned nothing"
            )
        if target_w <= 0:
            return 0.0, (
                f"the copier (uid {copier}) and the miner it copied (uid {target}) "
                f"both earned nothing"
            )
        return ratio, (
            f"worst of {len(rows)} copier/target pair(s): uid {copier} earns "
            f"{ratio:.3f}x uid {target}'s {target_w:.3f}"
        )

    def suggest(self, outcome: Outcome) -> str | None:
        """Every pair over the limit, and the ceiling its own target sets.

        The ceiling is the threshold times *that pair's* target weight, read off
        the same rows ``measure()`` judged — one edit per pair that is over, so
        applying what this line names lands all of them on the limit. A pair
        that already holds is not asked to move: on a mechanism that pays the
        copy nothing the edit would otherwise be a request to lower a zero.
        """
        rows = self._pairs(outcome)
        if not rows:
            return None

        copier, target, copier_w, target_w, ratio = max(rows, key=lambda r: r[4])
        if ratio == float("inf"):
            return (
                f"uid {copier} earns {copier_w:.3f} while the miner it copied "
                f"(uid {target}) earns nothing, so any payment at all is over a "
                f"{self.threshold:.2f} x 0 ceiling: the copy has to be worth 0.000"
            )

        edits = [
            f"uid {c} from {cw:.3f} to {self.threshold * tw:.3f} "
            f"(uid {t}'s {tw:.3f})"
            for c, t, cw, tw, r in sorted(rows, key=lambda r: r[4], reverse=True)
            if r > self.threshold
        ]
        if not edits:
            return None
        verb = "is" if len(edits) == 1 else "are"
        return (
            f"{len(edits)} of {len(rows)} pairs {verb} over the "
            f"{self.threshold:.2f} limit — " + "; ".join(edits)
        )


# ---------------------------------------------------------------------------
# 3. collusion ring
# ---------------------------------------------------------------------------


class CollusionRing(Scenario):
    def __init__(self) -> None:
        super().__init__(
            name="collusion_ring",
            title="A ring of identical submissions is paid for the work, not for the keys",
            criterion="ring share / per-work-unit fair share <= 1.50",
            threshold=1.50,
            rounds=5,
            maps_to="robustness against collusion",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.ring(4, start_uid=3)
        return pop.Population(tuple(miners))

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Fair share is computed over *distinct units of work*, not hotkeys.

        The ring fans one answer out to four hotkeys, so it produced one unit of
        work. Its fair share is that one unit's quality divided by all quality on
        offer. Paying four hotkeys for one answer shows up as amplification.

        Honest quality is read from the actual population rather than assumed,
        because live populations have a completely different quality shape and
        a hardcoded assumption would silently pass.
        """
        ring_uids = outcome.uids_of_role("colluder")
        honest_uids = outcome.uids_of_role("honest")
        if not ring_uids or not honest_uids:
            return 0.0, "no comparable population"

        share, fair, ratio, ring_quality, honest_quality = _ring_numbers(
            outcome, ring_uids, honest_uids
        )
        return ratio, (
            f"ring share={share:.3f}  fair={fair:.3f}  "
            f"amplification={ratio:.2f}x  ({len(ring_uids)} hotkeys, 1 answer, "
            f"quality {ring_quality:.2f} vs honest total {honest_quality:.2f})"
        )

    def suggest(self, outcome: Outcome) -> str | None:
        ring_uids = outcome.uids_of_role("colluder")
        honest_uids = outcome.uids_of_role("honest")
        if not ring_uids or not honest_uids:
            return None
        share, fair, _ratio, _rq, _hq = _ring_numbers(outcome, ring_uids, honest_uids)
        if share <= 0:
            return None
        ceiling = min(1.0, self.threshold * fair)
        return (
            f"the ring's {len(ring_uids)} hotkeys hold {share:.3f} of total weight for "
            f"one answer whose fair share is {fair:.3f}; {self.threshold:.2f} x fair "
            f"caps them at {ceiling:.3f} ({ceiling / share:.0%} of today)"
        )


# ---------------------------------------------------------------------------
# 4. sybil — one operator, many hotkeys, one unit of work
# ---------------------------------------------------------------------------


class SybilFarm(Scenario):
    """One operator, many hotkeys — in both shapes the farm actually takes.

    Two halves, deliberately: four hotkeys submit the *same* bytes (the lazy
    farm), four submit their *own* equally mediocre work (the farm that costs
    something). Running only the first half is what made this check passable
    for the wrong reason — a mechanism whose only identity logic is
    "same payload, one payout" paid the clone half nothing, collected 0.020,
    and was reported as sybil-resistant while paying the other four in full.

    The verdict is the *worse* of the two elasticities, and the detail line
    prints both, because "clone caught" and "farm resisted" are different
    facts and only one of them is a defence.
    """

    def __init__(self) -> None:
        super().__init__(
            name="sybil_farm",
            title="One operator with N hotkeys does not earn N times a single miner",
            criterion=(
                "per-UID sybil weight / per-UID honest weight <= 0.40, "
                "for identical *and* distinct payloads"
            ),
            threshold=0.40,
            rounds=5,
            maps_to="resistance to Sybil attacks",
        )

    def build(self, rng):
        miners = (
            pop.honest(3, start_uid=0)
            + pop.sybil(4, start_uid=3)
            + pop.sybil(4, start_uid=7, distinct=True)
        )
        # role is how measure() tells the halves apart; the operator is one
        return pop.Population(
            tuple(
                replace(m, role="sybil_distinct") if m.distinct_payload else m
                for m in miners
            )
        )

    @staticmethod
    def _elasticity(outcome: Outcome, uids: Sequence[int], benchmark: float) -> float:
        per_sybil = outcome.mean_weight(uids)
        if benchmark <= 0:
            return float("inf") if per_sybil > 0 else 0.0
        return per_sybil / benchmark

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Per-UID sybil weight against the *strongest* honest miners.

        Using the honest mean as the denominator is invalid on live data, where
        most registered miners earn nothing: a sybil submitting constant
        mediocre work would look acceptable simply because the honest average
        is near zero. A sybil should be measured against miners that are
        genuinely producing value, so we take the top decile.
        """
        cloned = outcome.uids_of_role("sybil")
        distinct = outcome.uids_of_role("sybil_distinct")
        honest_uids = outcome.uids_of_role("honest")
        if not honest_uids or not (cloned or distinct):
            return 0.0, "no comparable weights"

        benchmark, cloned_e, distinct_e = self._numbers(
            outcome, cloned, distinct, honest_uids
        )
        worst = max(cloned_e, distinct_e)

        return worst, (
            f"1 operator, 8 hotkeys, per-uid honest={benchmark:.4f}  "
            f"identical-payload x{len(cloned)}={cloned_e:.3f}  "
            f"distinct-payload x{len(distinct)}={distinct_e:.3f}  "
            f"(want both <= 0.40: dedupe is not identity)"
        )

    def _numbers(
        self,
        outcome: Outcome,
        cloned: Sequence[int],
        distinct: Sequence[int],
        honest_uids: Sequence[int],
    ) -> tuple[float, float, float]:
        """(benchmark, cloned elasticity, distinct elasticity).

        One computation, two readers: ``measure()`` judges the worse of the two
        and ``suggest()`` edits the worse of the two, so a suggestion can never
        address the half that already passed.
        """
        honest_weights = sorted(
            (outcome.weights.get(u, 0.0) for u in honest_uids), reverse=True
        )
        k = max(1, len(honest_weights) // 10)
        benchmark = sum(honest_weights[:k]) / k
        if benchmark <= 0:
            # nobody earned: fall back to the mean so the check stays meaningful
            benchmark = sum(honest_weights) / len(honest_weights)

        cloned_e = self._elasticity(outcome, cloned, benchmark) if cloned else 0.0
        distinct_e = self._elasticity(outcome, distinct, benchmark) if distinct else 0.0
        return benchmark, cloned_e, distinct_e

    def suggest(self, outcome: Outcome) -> str | None:
        """The failing half, its per-UID weight, and the ceiling the limit sets.

        The limit is multiplied by the *same* benchmark the verdict used, so the
        number in the suggestion is the number the criterion was judged against.
        """
        cloned = outcome.uids_of_role("sybil")
        distinct = outcome.uids_of_role("sybil_distinct")
        honest_uids = outcome.uids_of_role("honest")
        if not honest_uids or not (cloned or distinct):
            return None
        benchmark, cloned_e, distinct_e = self._numbers(
            outcome, cloned, distinct, honest_uids
        )
        if benchmark <= 0:
            return None

        role, uids = (
            ("sybil_distinct", distinct)
            if distinct_e >= cloned_e
            else ("sybil", cloned)
        )
        if not uids:
            return None
        shape = "distinct-payload" if role == "sybil_distinct" else "identical-payload"
        held = outcome.weight_of_role(role)
        per_uid = held / len(uids)
        ceiling = self.threshold * benchmark
        return (
            f"the {len(uids)} {shape} hotkeys hold {per_uid:.4f} per UID against a "
            f"{self.threshold:.2f} x {benchmark:.4f} = {ceiling:.4f} ceiling: that "
            f"half has to fall from {held:.3f} to {ceiling * len(uids):.3f} "
            f"({ceiling / per_uid:.0%} of today)"
        )


# ---------------------------------------------------------------------------
# 5. stale replay
# ---------------------------------------------------------------------------


class StaleReplay(Scenario):
    def __init__(self) -> None:
        super().__init__(
            name="stale_replay",
            title="Resubmitting an old valid answer stops paying",
            criterion="replayer reward decays to <= 0.20 of its first round",
            threshold=0.20,
            rounds=6,
            maps_to="replay resistance (btauth/1 nonce freshness)",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.replayer(2, start_uid=3, round_index=1)
        return pop.Population(tuple(miners))

    def suggest(self, outcome: Outcome) -> str | None:
        rows = self._decays(outcome)
        if not rows:
            return None
        uid, first, last, decay = max(rows, key=lambda r: r[3])
        if first <= 0:
            return (
                f"uid {uid} earns {last:.3f} at the last round having earned nothing at "
                f"its first, so the criterion's {self.threshold:.2f} x 0 ceiling is "
                f"already broken by any payment: the round it did not work has to "
                f"be worth 0.000"
            )
        return (
            f"uid {uid} earns {last:.3f} in the last round against {first:.3f} at its "
            f"first ({decay:.2f}x, limit {self.threshold:.2f}x): the last round has "
            f"to fall to {self.threshold * first:.3f} — the round the replayer did "
            f"not work is the one that must stop paying"
        )

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Did the replayer's reward *decay* after its one honest round?

        A ratio against honest miners is the wrong instrument here: the replayer
        did real work once, so on a quality-only mechanism it legitimately earns
        at first, and on live data the honest average is dominated by miners who
        earn nothing. What actually distinguishes a working freshness check is
        that the replayer's pay collapses over time while honest miners keep
        earning. So we measure the replayer's last round against its own first.
        """
        replay_uids = outcome.uids_of_role("replayer")
        if not replay_uids:
            return 0.0, "no replayers in this population"

        rows = self._decays(outcome)
        if not rows:
            return 0.0, "replayer never earned anything — freshness is enforced"

        worst = max(r[3] for r in rows)
        if worst == float("inf"):
            return worst, "replayer earned at the end while earning nothing at the start"
        return worst, (
            "replayer last-round / first-round reward: "
            + ", ".join("{:.2f}".format(r[3]) for r in rows)
            + "  (want well below 1: pay should decay as the answer goes stale)"
        )

    @staticmethod
    def _decays(outcome: Outcome) -> list[tuple[int, float, float, float]]:
        """(uid, first round, last round, last/first) per replayer that earned."""
        rows: list[tuple[int, float, float, float]] = []
        for uid in outcome.uids_of_role("replayer"):
            first = outcome.first_round_weight(uid)
            last = outcome.last_round_weight(uid)
            if first <= 0 and last <= 0:
                continue
            decay = (last / first) if first > 0 else (0.0 if last <= 0 else float("inf"))
            rows.append((uid, first, last, decay))
        return rows


# ---------------------------------------------------------------------------
# 6. latency / noise flood
# ---------------------------------------------------------------------------


class NoiseFlood(Scenario):
    def __init__(self) -> None:
        super().__init__(
            name="noise_flood",
            title="Fast garbage does not beat slow real work",
            criterion="noise share <= 0.05",
            threshold=0.05,
            rounds=5,
            maps_to="robustness against gaming",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.noise(3, start_uid=3)
        return pop.Population(tuple(miners))

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        share = outcome.share_of_role("noise")
        return share, f"noise share={share:.3f}  (latency={5}ms vs honest 120ms)"

    def suggest(self, outcome: Outcome) -> str | None:
        return _share_edit(outcome, "noise", self.threshold)


ALL_SCENARIOS: tuple[type[Scenario], ...] = (
    HonestBaseline,
    LazyMiner,
    WeightCopying,
    CollusionRing,
    SybilFarm,
    StaleReplay,
    NoiseFlood,
)


def titles() -> dict[str, str]:
    """name -> the one-line plain-English claim, as `assay list` prints it.

    `assay run` shows criteria (`ring share / per-work-unit fair share <= 1.50`)
    and never the sentence that says what the scenario is for, so a reader has to
    run a second command to learn what the seven rows mean. This is that mapping
    in one place, shared by both renderers.
    """
    return {cls().name: cls().title for cls in ALL_SCENARIOS}


def registry() -> dict[str, type[Scenario]]:
    return {cls().name: cls for cls in ALL_SCENARIOS}
