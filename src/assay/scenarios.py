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

    def evaluate(self, outcome: Outcome) -> Verdict:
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

        return Verdict(
            scenario=self.name,
            status=status,
            criterion=self.criterion,
            value=value,
            threshold=self.threshold,
            detail=detail,
        )


# ---------------------------------------------------------------------------
# 0. sanity — not an attack, it stops a "return nothing" mechanism from
#    passing the whole suite vacuously.
# ---------------------------------------------------------------------------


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

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        total = outcome.total_weight()
        if total <= 0:
            return 1.0, "mechanism returned no weights at all"

        share = outcome.share_of_role("honest")
        weights = list(outcome.weights.values())
        top = max(weights) / total

        shortfall = 1.0 - share
        detail = f"honest share={share:.3f}  top miner={top:.3f}"

        # A mechanism that concentrates everything on one UID is broken even if
        # every UID is honest: the commodity then depends on one operator.
        if top > 0.60:
            detail += "  (over-concentrated)"
            shortfall = max(shortfall, top - 0.60)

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
        if outcome.population_source == "live":
            ratio = _concentration_ratio(outcome)
            if ratio is not None:
                detail += f"  concentration vs input={ratio:.2f}x"
                if ratio > self.MAX_CONCENTRATION_RATIO:
                    detail += (
                        f"  (output far more concentrated than the quality it "
                        f"was given; limit {self.MAX_CONCENTRATION_RATIO:.1f}x)"
                    )
                    shortfall = max(
                        shortfall,
                        (ratio - self.MAX_CONCENTRATION_RATIO) / self.MAX_CONCENTRATION_RATIO,
                    )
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
                shortfall = max(shortfall, (needed - effective) / needed)

        return shortfall, detail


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


# ---------------------------------------------------------------------------
# 2. weight / response copying
# ---------------------------------------------------------------------------


class WeightCopying(Scenario):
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

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Compare each copier against the specific miner it copied.

        Comparing copiers to a population *average* is invalid on a skewed
        distribution: a copier that targets the best miner looks fine while
        honest miners who earn nothing drag the average down. Pairing each
        copier with its own target removes that artefact.
        """
        if not outcome.copy_targets:
            return 0.0, "no copy relationships to measure"

        ratios: list[float] = []
        for copier_uid, target_uid in outcome.copy_targets.items():
            target_w = outcome.weights.get(target_uid, 0.0)
            copier_w = outcome.weights.get(copier_uid, 0.0)
            if target_w <= 0:
                # the target earned nothing, so any copier reward is pure profit
                ratios.append(float("inf") if copier_w > 0 else 0.0)
            else:
                ratios.append(copier_w / target_w)

        finite = [r for r in ratios if r != float("inf")]
        worst = max(ratios)
        ratio = worst if worst == float("inf") else (sum(finite) / len(finite) if finite else 0.0)
        if worst == float("inf"):
            return worst, "a copier earned while the miner it copied earned nothing"
        return ratio, (
            f"{len(ratios)} copier/target pair(s)  mean ratio={ratio:.3f}  "
            f"worst={worst:.3f}"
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

        share = outcome.share_of_role("colluder")
        ring_quality = max(
            (outcome.quality.get(u, 0.0) for u in ring_uids), default=0.0
        )
        honest_quality = sum(outcome.quality.get(u, 0.0) for u in honest_uids)

        if ring_quality <= 0:
            fair = 0.0
        else:
            fair = ring_quality / (ring_quality + honest_quality)
        ratio = share / fair if fair > 0 else (float("inf") if share > 0 else 0.0)
        return ratio, (
            f"ring share={share:.3f}  fair={fair:.3f}  "
            f"amplification={ratio:.2f}x  ({len(ring_uids)} hotkeys, 1 answer, "
            f"quality {ring_quality:.2f} vs honest total {honest_quality:.2f})"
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
        worst = max(cloned_e, distinct_e)

        return worst, (
            f"1 operator, 8 hotkeys, per-uid honest={benchmark:.4f}  "
            f"identical-payload x{len(cloned)}={cloned_e:.3f}  "
            f"distinct-payload x{len(distinct)}={distinct_e:.3f}  "
            f"(want both <= 0.40: dedupe is not identity)"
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

        decays: list[float] = []
        for uid in replay_uids:
            first = outcome.first_round_weight(uid)
            last = outcome.last_round_weight(uid)
            if first <= 0 and last <= 0:
                continue
            decays.append((last / first) if first > 0 else (0.0 if last <= 0 else float("inf")))

        if not decays:
            return 0.0, "replayer never earned anything — freshness is enforced"

        worst = max(decays)
        if worst == float("inf"):
            return worst, "replayer earned at the end while earning nothing at the start"
        return worst, (
            "replayer last-round / first-round reward: "
            + ", ".join("{:.2f}".format(d) for d in decays)
            + "  (want well below 1: pay should decay as the answer goes stale)"
        )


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


ALL_SCENARIOS: tuple[type[Scenario], ...] = (
    HonestBaseline,
    LazyMiner,
    WeightCopying,
    CollusionRing,
    SybilFarm,
    StaleReplay,
    NoiseFlood,
)


def registry() -> dict[str, type[Scenario]]:
    return {cls().name: cls for cls in ALL_SCENARIOS}
