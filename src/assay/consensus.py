"""Validator-side modelling and consensus aggregation.

Until now the harness only modelled miners. But a subnet's reward distribution
is produced by *validators* running the mechanism independently and submitting
weight vectors, which the chain then combines by stake. That is the half this
module adds, and it is where the interesting attacks live: a miner can only lie
about its own work, while a validator lies about everyone's.

The aggregation here is not invented. It is the same transformation `fidelity`
verified against live mainnet data — 16 of 17 subnets reproduced to TVD ≤ 0.05
with a median of 0.001:

    incentive[m] = Σ_v (stake_v × weight[v][m]) / Σ_v stake_v

So a scenario run through `consensus.aggregate` is measuring the same arithmetic
the chain performs, which is what makes a verdict here worth anything.

Three behaviours are modelled, because they are the three things real validators
actually do:

  honest   run the mechanism as written, on their own noisy view of the miners
  outlier  run it, then override the score of miners it favours
  copier   skip evaluation entirely and resubmit another validator's vector

The copier matters more than it looks. Consensus is stake-weighted, so a copier
does not create a new opinion — it *amplifies an existing one* by contributing
its own stake to somebody else's judgement. That is the cheapest way to capture
a subnet: you do not need to run anything, you need enough stake and enough
friends who also do not run anything.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence

from .fidelity import total_variation_distance

Weights = Mapping[int, float]
Row = dict[int, float]


@dataclass(frozen=True, slots=True)
class Validator:
    """One validator's identity, stake, and behaviour."""

    uid: int
    stake: float
    role: str = "honest"
    #: for ``outlier``: miners whose score it overrides
    favourites: tuple[int, ...] = ()
    #: for ``outlier``: the value it assigns them (0..1)
    override: float = 1.0
    #: for ``copier``: whose weight vector it resubmits
    copy_from: int | None = None

    @property
    def is_honest(self) -> bool:
        return self.role == "honest"


def honest_validators(n: int, *, stake: float = 1.0, start_uid: int = 900) -> list[Validator]:
    return [Validator(uid=start_uid + i, stake=stake, role="honest") for i in range(n)]


def outlier_validator(
    uid: int,
    *,
    stake: float,
    favourites: Sequence[int],
    override: float = 1.0,
) -> Validator:
    return Validator(
        uid=uid,
        stake=stake,
        role="outlier",
        favourites=tuple(favourites),
        override=override,
    )


def copier_validator(uid: int, *, stake: float, copy_from: int) -> Validator:
    return Validator(uid=uid, stake=stake, role="copier", copy_from=copy_from)


def apply_behaviour(
    validator: Validator,
    *,
    own_weights: Row,
    rows: Mapping[int, Row],
    miners: Sequence[int],
) -> Row:
    """Turn what a validator computed into what it actually submits."""
    if validator.role == "honest":
        return dict(own_weights)

    if validator.role == "outlier":
        row = dict(own_weights)
        for uid in validator.favourites:
            if uid in miners:
                row[uid] = validator.override
        return row

    if validator.role == "copier":
        source = rows.get(validator.copy_from or -1)
        return dict(source) if source is not None else dict(own_weights)

    return dict(own_weights)


def aggregate(rows: Mapping[int, Row], stakes: Mapping[int, float]) -> Row:
    """Stake-weighted mean of validator weight vectors, normalised to sum 1.

    This is the formula verified against live mainnet data in `fidelity`.
    Validators absent from ``stakes`` or with no stake contribute nothing — the
    same exclusion the chain's permit rules produce, and the bug that once
    corrupted a fidelity reading by 0.37.
    """
    total = sum(stakes.get(v, 0.0) for v in rows)
    if total <= 0:
        return {}
    acc: dict[int, float] = {}
    for validator, row in rows.items():
        stake = stakes.get(validator, 0.0)
        if stake <= 0:
            continue
        for miner, weight in row.items():
            acc[miner] = acc.get(miner, 0.0) + stake * weight
    return {m: v / total for m, v in acc.items()}


def consensus_churn(a: Weights, b: Weights) -> float:
    """How much reward moves between two independent runs of a mechanism.

    Total variation distance — the same measure `fidelity` uses, applied to a
    different question. Here it answers: *if two honest validators each run this
    mechanism on their own, do they pay the same miners?*

    That is a property entirely within the mechanism's control, and it matters
    more than it seems. Consensus works by honest validators agreeing; a
    mechanism that cannot reproduce its own ordering gives an outlier validator
    more room, because there is no clear consensus to deviate from.

    Note what this does NOT measure: `naive_flat` scores 0 here, because equal
    splits are perfectly reproducible. Stability is not quality — a mechanism can
    be stably wrong. This test catches unstable mechanisms, and the adversary
    library catches bad ones.
    """
    return total_variation_distance(a, b)


def rank_correlation(a: Weights, b: Weights) -> float:
    """Spearman correlation over miners both runs paid. 1 = identical ordering."""
    shared = [uid for uid in set(a) & set(b) if a[uid] > 0 or b[uid] > 0]
    if len(shared) < 3:
        return 1.0
    xs = _ranks([a[u] for u in shared])
    ys = _ranks([b[u] for u in shared])
    n = len(shared)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    if den_x == 0 or den_y == 0:
        return 1.0  # no variation in one run: nothing to disagree about
    return num / (den_x * den_y)


def _ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks


def fair_share(quality: Mapping[int, float], uid: int) -> float:
    """The share a miner would get if reward tracked quality exactly."""
    total = sum(q for q in quality.values() if q > 0)
    if total <= 0:
        return 0.0
    return max(0.0, quality.get(uid, 0.0)) / total


def capture_multiple(
    aggregated: Weights,
    quality: Mapping[int, float],
    uid: int,
) -> float:
    """How many times its fair share a miner actually received.

    A miner with zero true quality has zero fair share, so any payment at all is
    pure capture and the multiple is infinite. Returning 0.0 there — the obvious
    implementation — makes the scenario pass vacuously against exactly the miner
    it was built to catch, which is the same trap the null-mechanism baseline
    exists to prevent.
    """
    fair = fair_share(quality, uid)
    paid = aggregated.get(uid, 0.0)
    if fair <= 0:
        return 0.0 if paid <= 0 else float("inf")
    return paid / fair


def total_stake(validators: Sequence[Validator]) -> float:
    return sum(v.stake for v in validators)


def stake_share(validators: Sequence[Validator], uid: int) -> float:
    total = total_stake(validators)
    if total <= 0:
        return 0.0
    return sum(v.stake for v in validators if v.uid == uid) / total


def largest_stake_share(validators: Sequence[Validator]) -> float:
    """Biggest single validator's share of the total."""
    total = total_stake(validators)
    if total <= 0:
        return 0.0
    return max((v.stake for v in validators), default=0.0) / total
