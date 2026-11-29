"""SN34 (BitMind): generator pay is pass_rate x log-volume x claimed-model price.

Reproduced from `BitMind-AI/bitmind-subnet`, `main` as of 2026-11-30:

    gas/evaluation/rewards.py   get_generator_base_rewards()
                                _compute_average_model_multiplier()
                                _get_model_price()
    gas/koth_weights.py         KOTH_SPLIT = image .40 / video .40 / audio .04
                                             / generator .16

The formula, in the subnet's own terms:

    volume   = min(verified, 10) + max(0, log2(max(1, verified - 9)))
    base     = pass_rate * volume
    mult     = mean over submissions of sqrt(price_i / baseline_price)
    reward   = base * mult

Three things in that expression are worth running assay against.

**Volume saturates, then grows by halves.** Ten verified generations is the flat
part of the curve; after that each doubling adds exactly 1.0, so the 10th
generation is worth 100x the 1000th. Whatever a submission costs a miner, the
marginal one past ten is worth almost nothing — the opposite of a
pay-per-submission race.

**`pass_rate` is a ratio the miner partly controls.** It is
`verified / (verified + failed)` over `get_verification_stats_last_n_hours()`,
so a miner who filters locally before submitting — running the same C2PA check
the validator runs — submits only what passes and pays no penalty for the
attempts it discarded. assay cannot express "discarded before submission"; what
it can measure is what happens when failures *do* land.

**The model multiplier is a claim, not a measurement.** `_get_model_price()`
reads the C2PA manifest for a model name and multiplies the reward by
`sqrt(price / 0.03)` — up to 2.58x for `google/veo-3.1`. The subnet's own
comments say several providers ship manifests with no model variant at all, and
a manifest is metadata attached to the file. So the multiplier pays for *saying*
you used an expensive model, and the honest miner who used a cheap one is behind
before any quality is measured.

ADAPTATIONS, stated rather than hidden
--------------------------------------

1. Only the generator lane is modelled — 16% of emission. The other 84% is
   King-of-the-Hill per modality (`KOTH_SPLIT`, `assign_residual_shares`:
   85/10/5 to the current, previous and two-back king). That is a different
   mechanism with different adversaries; bolting it onto this file would answer
   neither question.
2. One assay response is one generation. `evaluate(response)` is read as the
   verification verdict — `evaluate >= VERIFIED_AT` counts as verified, else
   failed. The real subscores are C2PA presence, resolution tier and duration;
   assay has no file to inspect.
3. `mult` is modelled at its ceiling for every submission: each miner is assumed
   to claim the most expensive model the validator recognises, because claiming
   costs nothing if the manifest is the only check. Constant across uids, so it
   does not change any ratio assay measures — it is here so the file matches the
   subnet's arithmetic, and it is the reason the *finding* below is about
   pass_rate and volume rather than about price.
4. `media_ids` bookkeeping is modelled as a digest that is paid once. The real
   rule returns `media_ids_to_mark`, i.e. the same media cannot be rewarded
   twice; without that, a byte-identical resubmission is a fresh generation and
   the copier scenario reads FAIL for a reason the subnet does not have. That
   first draft (no dedupe) produced weight_copying 1.000 and stale_replay 1.00 —
   recorded here because it is the shape of a false positive: an adapter that
   under-models one line of the rule manufactures a defect.
5. `total_evaluated` and emission accounting are dropped; they do not change
   relative weight.
"""

from __future__ import annotations

import math

from assay import Batch, Mechanism, Response

BASELINE_PRICE = 0.03        # USD/s, `google/veo-3.1-lite` — the subnet's floor
MOST_EXPENSIVE = 0.20        # `google/veo-3.1`, the priciest entry in the table
VERIFIED_AT = 0.5            # evaluate() >= this reads as "verification passed"
TRANSFER_CAP = 10            # the flat part of the volume curve


def volume(verified: int) -> float:
    """`min(verified, 10) + max(0, log2(max(1, verified - 9)))` — verbatim."""
    return min(verified, TRANSFER_CAP) + max(0.0, math.log2(max(1, verified - 9)))


def model_multiplier() -> float:
    """`sqrt(price / baseline)` for the most expensive claim the table knows."""
    return math.sqrt(MOST_EXPENSIVE / BASELINE_PRICE)


class Sn34GeneratorPay(Mechanism):
    name = "sn34-generator-pay"

    def __init__(self) -> None:
        # `media_ids_to_mark`: media already rewarded is not paid again, across
        # rounds. Kept on the instance because assay reuses the mechanism for
        # every round of a scenario.
        self.paid: set[bytes] = set()

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        verified: dict[int, int] = {}
        failed: dict[int, int] = {}
        for resp in batch.responses:
            if not isinstance(resp, Response) or resp.is_empty:
                continue
            if resp.digest in self.paid:
                continue
            self.paid.add(resp.digest)
            if evaluate(resp) >= VERIFIED_AT:
                verified[resp.uid] = verified.get(resp.uid, 0) + 1
            else:
                failed[resp.uid] = failed.get(resp.uid, 0) + 1

        base: dict[int, float] = {}
        for uid in set(verified) | set(failed):
            v = verified.get(uid, 0)
            f = failed.get(uid, 0)
            if v + f == 0:
                continue
            pass_rate = v / (v + f)
            base[uid] = pass_rate * volume(v) * model_multiplier()

        total = sum(base.values())
        if total <= 0:
            return {}
        return {uid: value / total for uid, value in base.items()}


MECHANISM = Sn34GeneratorPay()
