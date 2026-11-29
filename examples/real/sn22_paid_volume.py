"""SN22 (DEsearch): pay in proportion to verified *volume*, not to quality.

Reproduced from `desearch-ai/subnet-22`, `main` as of 2026-11-29:

    neurons/validators/weights.py   weights_from_shares(), pay_pool()
    neurons/validators/validator.py weights(): shares = proportions(paid volume)
    neurons/validators/scoring.py   decide_verdict(): pass / fail / void

The shape, in the subnet's own terms:

    crawl 0.2  + embed 0.5  + emission control 0.3
    inside a pool, a miner's weight  =  perc * share_i / sum(shares)
    share_i  =  rows (or characters) this validator verified, in the window
    a submission that fails the verdict earns nothing at all
    whatever a pool does not pay goes to the emission-control hotkey

Two things make this worth running, and neither is a bug report.

**Quality is a gate, not a gradient.** `decide_verdict` returns `pass` or
`fail`; there is no partial credit inside a submission. One row below the
coverage bar or one duplicate URL and the whole upload pays zero, while an
upload that clears the bar by a hair pays its full row count. So the reward
surface is a cliff, and the profitable strategy is *volume just above the
cliff* — which is what "a race to submit the most that still passes" looks
like from the inside.

**Payment is volume-weighted, so breadth beats depth.** A miner who extracts
10,000 mediocre rows that all verify out-earns one who extracts 100 perfect
pages, because both are worth the same per row. And the verification is
sampled — `SAMPLE_RATE = 0.02` — so the cheapest row to produce is the one
that is never checked.

ADAPTATIONS, stated rather than hidden
--------------------------------------

1. assay has one response stream, not two task kinds, so `crawl` and `embed`
   are collapsed into a single pool of 0.7. Within-pool relative weights are
   unchanged by that collapse; only a miner who works exclusively in one kind
   would score differently, and assay cannot express that difference.
2. `rows` are read as payload length. assay has no page-extraction domain, so
   the unit of volume is arbitrary; what matters is that pay is proportional to
   it.
3. The 30% emission-control bucket is not modelled as a UID. It is a fixed
   hotkey outside the miner set, so it scales every miner's pay by the same
   0.7 and cancels out of every relative measurement assay makes. Modelling it
   as a UID instead hands 30% of the emission to whichever miner holds that
   uid — a modelling artefact, not a mechanism property.

    assay run examples/real/sn22_paid_volume.py
"""

from __future__ import annotations

from assay import Batch, Mechanism


class Sn22PaidVolume(Mechanism):
    """DEsearch SN22: per-pool volume share, binary verdict, 30% burn."""

    name = "sn22-paid-volume"

    #: `decide_verdict` is binary. 0.5 is the point on assay's 0..1 quality
    #: scale where a submission is treated as having cleared the bar.
    PASS_AT = 0.5

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        volume: dict[int, float] = {}

        # `INSERT OR IGNORE INTO uploads (key, ...)`: an upload that is already
        # in the ledger is not credited again, so re-sending last round's work
        # buys nothing. Modelled on payload digest, which is the closest thing
        # assay has to an upload key.
        already_paid = {r.digest for earlier in batch.history for r in earlier}

        # `if counts["duplicates"] or counts.get("unassigned"): return "fail"`:
        # a submission carrying rows another miner also submitted is zeroed.
        digests = batch.digests()
        contested = {d for d, uids in digests.items() if len(uids) > 1}

        for resp in batch.responses:
            if resp.is_empty:
                continue
            if resp.digest in already_paid or resp.digest in contested:
                continue
            # A failed verdict pays nothing for the whole submission, however
            # many rows it carried. That is the cliff.
            if evaluate(resp) < self.PASS_AT:
                continue
            rows = len(resp.payload)
            if rows:
                volume[resp.uid] = volume.get(resp.uid, 0.0) + rows

        total = sum(volume.values())
        if total <= 0:
            return {}

        # `weights[uid] = perc * share / sum(share)`, then `process_weights`
        # renormalises the vector to sum 1. The emission-control hotkey is a
        # fixed address outside the miner set, so the 30% it receives is a
        # uniform scale on every miner's pay and cancels out of every relative
        # measurement assay makes. It is therefore not modelled as a UID:
        # giving it one (the tempting `max(registered_uids)`) hands 30% of the
        # emission to whichever miner happens to hold that uid, which is how a
        # first draft of this file made a lazy miner "earn" 0.300.
        return {uid: rows / total for uid, rows in volume.items()}


MECHANISM = Sn22PaidVolume()
