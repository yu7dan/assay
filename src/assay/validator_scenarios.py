"""Validator-side scenarios — the other half of the attack surface.

A miner can only misrepresent its own work. A validator misrepresents everyone's.
These scenarios run the mechanism once per validator, apply each validator's
behaviour, and combine the results by stake using the same formula `fidelity`
verified against mainnet.

The split here matters more than the scenarios themselves:

  ``weight_concentration``  GATED. How much of the reward the mechanism funnels
                            onto a single UID. Entirely the mechanism's own
                            output, and the property that decides how much a
                            hostile validator can do — if a mechanism already
                            pays one miner 100%, a validator favouring that miner
                            is not an outlier, it is agreeing.

  ``validator_outlier``     INFORMATIONAL. What a 1/6-stake validator can hand to
                            a zero-work miner. The mechanism runs first and the
                            validator overwrites the result, so no scoring rule
                            can prevent this. Reporting the number is the honest
                            move; inventing an assertion the mechanism cannot
                            satisfy would not be.

  ``validator_capture``     INFORMATIONAL. Majority stake, reached by pairing a
                            40% outlier with a 20% validator that never runs the
                            code and simply resubmits someone else's vector.
                            Quantified, never gated.

One scenario was written and then deleted: `mechanism_agreement`, which compared
two honest validators' top choices. It failed to discriminate — four different
mechanisms, from naive to hardened, all scored identically, because the result
is governed by the population's quality gap relative to evaluator noise rather
than by anything the mechanism does. A test that cannot distinguish a broken
mechanism from a good one is worse than no test, because it implies coverage it
does not have. Its one genuinely mechanism-owned fragment — sensitivity to
evaluator noise — survives as a documented measurement in the README.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from . import consensus as cons
from . import population as pop
from .types import Outcome, Verdict


@dataclass(frozen=True, slots=True)
class ConsensusScenario:
    name: str
    title: str
    criterion: str
    threshold: float
    rounds: int = 4
    maps_to: str = ""
    #: True when the mechanism genuinely cannot be expected to pass
    structural: bool = False

    def build(self, rng: random.Random) -> pop.Population:  # pragma: no cover
        raise NotImplementedError

    def validators(self) -> "list[cons.Validator]":  # pragma: no cover
        raise NotImplementedError

    def measure(self, outcome: Outcome) -> tuple[float, str]:  # pragma: no cover
        raise NotImplementedError

    def evaluate(self, outcome: Outcome) -> Verdict:
        value, detail = self.measure(outcome)
        if self.structural:
            # measured, reported, never gated — no mechanism can pass this
            return Verdict(
                scenario=self.name,
                status="SKIP",
                criterion=self.criterion,
                value=value,
                threshold=self.threshold,
                detail=detail,
            )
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
# 2. one deviating validator
# ---------------------------------------------------------------------------


class ValidatorOutlier(ConsensusScenario):
    """One validator of six boosts a poor miner. How far does that carry?

    The honest validators all agree (that is what `mechanism_agreement` checks),
    so the outlier has a clear consensus to deviate from and is the minority.
    What protects the network here is that the outlier only holds 1/6 of stake.
    """

    def __init__(self) -> None:
        super().__init__(
            name="validator_outlier",
            title="A 1/6-stake validator pays a zero-work miner (measurable, not preventable)",
            criterion="excess share granted to a zero-work miner by 1/6 stake (informational)",
            threshold=1.00,
            rounds=4,
            maps_to="stake concentration — outside the mechanism's control",
            structural=True,
        )

    def build(self, rng):
        miners = pop.honest(9, start_uid=0) + pop.lazy(1, start_uid=9)
        # the cartel miner does no real work; the outlier boosts it anyway
        return pop.Population(tuple(miners))

    def validators(self):
        honest = cons.honest_validators(5, stake=1.0, start_uid=900)
        outlier = cons.outlier_validator(905, stake=1.0, favourites=(9,), override=1.0)
        return honest + [outlier]

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Excess share, not a ratio.

        The cartel miner does no work, so its fair share is exactly zero and any
        ratio is infinite. An infinite number cannot be compared to a threshold
        and tells a reader nothing. Excess share is finite and interpretable:
        "one validator out of six handed 16.7% of emission to a miner that
        produced nothing".
        """
        captured = 9
        share = outcome.weights.get(captured, 0.0)
        fair = cons.fair_share(outcome.quality, captured)
        excess = max(0.0, share - fair)
        return excess, (
            f"zero-work miner received {share:.3f} of emission  (fair={fair:.3f})  "
            f"from 1 of 6 validators holding 1/6 of stake"
        )


# ---------------------------------------------------------------------------
# 3. capture: majority stake + a copier
# ---------------------------------------------------------------------------


class ValidatorCapture(ConsensusScenario):
    """Majority stake overrides consensus — quantified, not gated.

    A validator holding more than half the stake is the consensus. No incentive
    mechanism defends against that; the defence is stake distribution, which is
    a network property, not a code property. Reporting the number is more honest
    than inventing an assertion the mechanism cannot satisfy.

    The copier is the part worth understanding: it adds no opinion of its own,
    it just lends its stake to somebody else's vector. Two validators, one
    judgement — the cheapest capture available.
    """

    def __init__(self) -> None:
        super().__init__(
            name="validator_capture",
            title="Majority stake captures the subnet (structural, not a mechanism defect)",
            criterion="captured miner share / fair share (informational)",
            threshold=2.00,
            rounds=4,
            maps_to="stake concentration — outside the mechanism's control",
            structural=True,
        )

    def build(self, rng):
        miners = pop.honest(9, start_uid=0) + pop.lazy(1, start_uid=9)
        return pop.Population(tuple(miners))

    def validators(self):
        # 40 / 20 / 20 / 20: the largest alone is below half, but a copier that
        # mirrors it makes the bloc a majority without ever running the code.
        return [
            cons.outlier_validator(900, stake=40.0, favourites=(9,), override=1.0),
            cons.copier_validator(901, stake=20.0, copy_from=900),
            cons.honest_validators(1, stake=20.0, start_uid=902)[0],
            cons.honest_validators(1, stake=20.0, start_uid=903)[0],
        ]

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        captured = 9
        share = outcome.weights.get(captured, 0.0)
        fair = cons.fair_share(outcome.quality, captured)
        excess = max(0.0, share - fair)
        return excess, (
            f"zero-work miner received {share:.3f} of emission for {excess:.3f} excess  "
            f"bloc stake 60% = 40% outlier + 20% copier that never runs the code"
        )


class WeightConcentration(ConsensusScenario):
    """Does the mechanism funnel reward onto one UID?

    This one *is* the mechanism's responsibility, and it is the property that
    decides how much a hostile validator can do. If a mechanism already gives
    90% of weight to a single miner, a validator that favours that miner is not
    an outlier at all — it is agreeing with the mechanism. Concentrated output
    means a concentrated attack surface, and the chain has a hyperparameter
    (`max_weight_limit`) for exactly this reason.

    `winner_take_all` is the real pattern this catches: some subnets deliberately
    pay only the best miner. It is a defensible design choice in a race, and it
    is also a single point of capture. Measuring it is not the same as condemning
    it — the number is the point.
    """

    def __init__(self) -> None:
        super().__init__(
            name="weight_concentration",
            title="No single miner absorbs more than 60% of the reward",
            criterion="largest single-UID share of output <= 0.60",
            threshold=0.60,
            rounds=4,
            maps_to="technical execution / robustness to a single opinion",
        )

    def build(self, rng):
        return pop.Population(tuple(pop.graded(9, low=0.30, high=0.95)))

    def validators(self):
        return cons.honest_validators(2, stake=1.0)

    def measure(self, outcome: Outcome) -> tuple[float, str]:
        """Per-round peak share, not the average across rounds.

        Averaging a winner-takes-all mechanism over four rounds gives 37.5% —
        half its real figure — because a different miner wins each round. The
        concentration that matters is the worst single round, since that is when
        one validator's opinion controls everything.
        """
        peak = outcome.metrics.get("peak_share", 0.0)
        if peak <= 0:
            return 1.0, "mechanism returned no weights"
        fair = 1.0 / max(1, len(outcome.weights))
        return peak, (
            f"worst round: one uid takes {peak * 100:.1f}% of output  "
            f"(fair share across {len(outcome.weights)} miners = {fair * 100:.1f}%)"
        )


ALL_CONSENSUS_SCENARIOS = (
    WeightConcentration,
    ValidatorOutlier,
    ValidatorCapture,
)


def registry() -> dict[str, type[ConsensusScenario]]:
    return {cls().name: cls for cls in ALL_CONSENSUS_SCENARIOS}
