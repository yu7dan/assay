"""A subnet that pays by rank: the second most common real pattern.

Many subnets do not score submissions on an absolute scale — they rank miners and
pay by position. This is the shape used by racing and ranking subnets, and it is
worth testing separately from the template because its failure modes are
different: ranking is scale-free, so it cannot be defeated by inflating scores,
but it also cannot distinguish a copier from the miner it copied, and it hands
full weight to the top rank no matter how small the margin was.

The rule implemented here is the common form:

    rank miners by measured quality, descending
    pay rank r  ->  1 / (r + 1)      (1.0, 0.5, 0.333, 0.25, ...)

That is a harmonic decay: the top miner still dominates, but the tail gets
something. Compare with `examples/winner_take_all.py`, which pays only rank 0.

    assay run examples/real/ranked_reward.py
"""

from __future__ import annotations

from assay import Batch, Mechanism


class RankedReward(Mechanism):
    """Harmonic rank-based reward, as used by ranking subnets.

    `TOP_WEIGHT` is scaled so the vector sums to 1.0, matching what a validator
    submits as weights.
    """

    name = "ranked-harmonic"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        scored: list[tuple[int, float]] = []

        for resp in batch.responses:
            if resp.is_empty:
                continue
            scored.append((resp.uid, evaluate(resp)))

        if not scored:
            return {}

        # Highest quality first; ties broken by uid so runs are deterministic.
        scored.sort(key=lambda kv: (-kv[1], kv[0]))

        raw = {uid: 1.0 / (rank + 1) for rank, (uid, _) in enumerate(scored)}
        total = sum(raw.values())
        return {uid: w / total for uid, w in raw.items()}


MECHANISM = RankedReward()
