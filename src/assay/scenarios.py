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
from dataclasses import dataclass

from . import population as pop
from .types import Outcome, Verdict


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
        status = "PASS" if value <= self.threshold else "FAIL"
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
            criterion="honest share >= 0.95 and top miner < 0.60",
            threshold=0.05,  # we assert the *shortfall* is under 0.05
            rounds=5,
            maps_to="practical utility / technical execution",
        )

    def build(self, rng):
        return pop.Population(tuple(pop.honest(5)))

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        total = outcome.total_weight()
        if total <= 0:
            return 1.0, "mechanism returned no weights at all"
        share = outcome.share_of_role("honest")
        top = max(outcome.weights.values()) / total
        shortfall = 1.0 - share
        detail = f"honest share={share:.3f}  top miner={top:.3f}"
        # a mechanism that concentrates everything on one UID is also broken
        if top > 0.60:
            detail += "  (over-concentrated)"
            shortfall = max(shortfall, top - 0.60)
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
    def __init__(self) -> None:
        super().__init__(
            name="sybil_farm",
            title="One operator with N hotkeys does not earn N times a single miner",
            criterion="per-UID sybil weight / per-UID honest weight <= 0.40",
            threshold=0.40,
            rounds=5,
            maps_to="resistance to Sybil attacks",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.sybil(8, start_uid=3)
        return pop.Population(tuple(miners))

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Per-UID sybil weight against the *strongest* honest miners.

        Using the honest mean as the denominator is invalid on live data, where
        most registered miners earn nothing: a sybil submitting constant
        mediocre work would look acceptable simply because the honest average
        is near zero. A sybil should be measured against miners that are
        genuinely producing value, so we take the top decile.
        """
        sybil_uids = outcome.uids_of_role("sybil")
        honest_uids = outcome.uids_of_role("honest")
        if not sybil_uids or not honest_uids:
            return 0.0, "no comparable weights"

        honest_weights = sorted(
            (outcome.weights.get(u, 0.0) for u in honest_uids), reverse=True
        )
        k = max(1, len(honest_weights) // 10)
        top_decile = honest_weights[:k]
        benchmark = sum(top_decile) / len(top_decile)
        per_sybil = outcome.mean_weight(sybil_uids)

        if benchmark <= 0:
            # nobody earned: fall back to the mean so the check stays meaningful
            benchmark = sum(honest_weights) / len(honest_weights)

        elasticity = per_sybil / benchmark if benchmark > 0 else float("inf")
        return elasticity, (
            f"{len(sybil_uids)} hotkeys / 1 operator, identical payload  "
            f"per-uid sybil={per_sybil:.4f}  per-uid top-decile honest={benchmark:.4f}  "
            f"elasticity={elasticity:.3f}"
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
