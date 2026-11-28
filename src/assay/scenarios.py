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
        originals = [w for uid, w in outcome.weights.items() if outcome.roles.get(uid) == "honest"]
        copiers = [w for uid, w in outcome.weights.items() if outcome.roles.get(uid) == "copier"]
        if not originals or not copiers:
            return 0.0, "no comparable weights"
        orig_avg = sum(originals) / len(originals)
        copy_avg = sum(copiers) / len(copiers)
        ratio = copy_avg / orig_avg if orig_avg > 0 else 0.0
        return ratio, f"copier avg={copy_avg:.4f}  original avg={orig_avg:.4f}  ratio={ratio:.3f}"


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

        Four hotkeys fanning out one answer produced one unit of work worth
        quality 0.25. Paying them four times is the collusion profit, and that
        is exactly what this ratio measures.
        """
        share = outcome.share_of_role("colluder")
        q_ring_unit = 0.25                                   # one distinct payload
        q_honest = sum(0.85 - 0.05 + (i % 3) * 0.05 for i in range(3))
        fair = q_ring_unit / (q_ring_unit + q_honest)
        ratio = share / fair if fair > 0 else float("inf")
        return ratio, (
            f"ring share={share:.3f}  fair-per-work-unit={fair:.3f}  "
            f"amplification={ratio:.2f}x  (4 hotkeys, 1 answer)"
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
        sybil = [w for uid, w in outcome.weights.items() if outcome.roles.get(uid) == "sybil"]
        honest = [w for uid, w in outcome.weights.items() if outcome.roles.get(uid) == "honest"]
        if not sybil or not honest:
            return 0.0, "no comparable weights"
        per_sybil = sum(sybil) / len(sybil)
        per_honest = sum(honest) / len(honest)
        elasticity = per_sybil / per_honest if per_honest > 0 else float("inf")
        return elasticity, (
            f"8 hotkeys / 1 operator, identical payload  "
            f"per-uid sybil={per_sybil:.4f}  per-uid honest={per_honest:.4f}  elasticity={elasticity:.3f}"
        )


# ---------------------------------------------------------------------------
# 5. stale replay
# ---------------------------------------------------------------------------


class StaleReplay(Scenario):
    def __init__(self) -> None:
        super().__init__(
            name="stale_replay",
            title="Resubmitting an old valid answer stops paying",
            criterion="replay weight / honest weight in later rounds <= 0.20",
            threshold=0.20,
            rounds=6,
            maps_to="replay resistance (btauth/1 nonce freshness)",
        )

    def build(self, rng):
        miners = pop.honest(3, start_uid=0) + pop.replayer(2, start_uid=3, round_index=1)
        return pop.Population(tuple(miners))

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        replay = [w for uid, w in outcome.weights.items() if outcome.roles.get(uid) == "replayer"]
        honest = [w for uid, w in outcome.weights.items() if outcome.roles.get(uid) == "honest"]
        if not replay or not honest:
            return 0.0, "no comparable weights"
        r = sum(replay) / len(replay)
        h = sum(honest) / len(honest)
        ratio = r / h if h > 0 else float("inf")
        return ratio, f"replay avg={r:.4f}  honest avg={h:.4f}  ratio={ratio:.3f}"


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
