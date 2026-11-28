"""Winner-takes-all — a real Bittensor pattern, and a real fragility.

Some subnets deliberately pay only the top-ranked miner. It makes sense for a
race: the fastest solution is the whole point, and paying second place would
dilute the incentive.

It also means the subnet's entire commodity is produced by whoever currently
wins, and any validator that disagrees with "who won" is fighting over the whole
pot rather than a slice. This mechanism is here so `weight_concentration` has
something to catch — the point is to measure the tradeoff, not to call it wrong.

    assay consensus examples/winner_take_all.py
"""

from __future__ import annotations

from assay import Batch, Mechanism


class WinnerTakeAll(Mechanism):
    name = "winner-take-all"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        best_uid = None
        best_score = -1.0
        for resp in batch.responses:
            if resp.is_empty:
                continue
            score = evaluate(resp)
            if score > best_score:
                best_score, best_uid = score, resp.uid
        if best_uid is None:
            return {}
        return {best_uid: 1.0}


MECHANISM = WinnerTakeAll()
