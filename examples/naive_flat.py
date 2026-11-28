"""The most common bad mechanism in the ecosystem: equal split for everyone.

    weights = [1 / n for every registered uid]

It is simple, it is fair-looking, and it pays a miner who submitted whitespace
exactly as much as a miner who did real work. Every attack in the library beats
it.

    assay run examples/naive_flat.py
"""

from __future__ import annotations

from assay import Batch, Mechanism


class NaiveFlat(Mechanism):
    name = "naive-flat"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        uids = [r.uid for r in batch.responses]
        if not uids:
            return {}
        return {uid: 1.0 / len(uids) for uid in uids}


MECHANISM = NaiveFlat()
