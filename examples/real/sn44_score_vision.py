"""SN44 (Score Vision): ``final_score ** 12``, which turns a good score into a monopoly.

Reproduced from `Score-technologies/score-vision`, `main` as of 2026-12-02:

    validator/evaluation/calculate_score.py   calculate_score()
                                              calculate_speed_score()
    validator/evaluation/set_weights.py       set_weights()
    validator/config.py                       ALPHA_SCORING_MULTIPLICATOR = 4

The rule, in the subnet's own terms:

    quality    = bbox_score * 0.5 + keypoints_score * 0.5
    speed      = 0 if bbox <= 0.2 or processing_time >= MAX else exp(-5 * t_norm)
    final      = quality * 0.65 + speed * 0.35
    weight     = final ** (3 * ALPHA_SCORING_MULTIPLICATOR)      # = final ** 12
    weights    = weight / sum(weight)

Two of those lines are worth running assay against, and they pull in opposite
directions.

**The exponent is the whole story.** A miner at 0.90 takes 0.90 ** 12 = 0.2824 of
the sum; a miner at 0.60 takes 0.60 ** 12 = 0.0022. The ratio between them goes
from 1.5x on raw quality to **129.7x** after the transform. That is a deliberate
choice — the subnet wants the top score to dominate — but it also means a 1%
quality edge is worth about 12% of emission.

What the exponent does *not* do is punish a ring that all score well together.
Twenty members at 0.85 against five honest miners at 0.88 leave each honest
miner with 1.52x a ring member — 0.0550 against 0.0363 — which is nowhere near
the 20x headcount disadvantage a ring needs to overcome. Working that through is
the point: the steep curve looks like a defence and is not one, because it
compresses every high score toward the top instead of separating honest from
coordinated. What the exponent *does* make fatal is copying: a copier scoring
identically to its target gets exactly the target's weight, and nothing in the
rule distinguishes them.

**Speed is 35% of a score that is then raised to the 12th power.** The speed term
is capped at 1.0 and floored at 0.0, and it is the cheap lever: a miner whose
quality is mediocre can still reach a competitive *final* by answering in a few
milliseconds, because exp(-5 * t) rises fast as t falls. A noise flooder with
quality 0.30 and instant response gets final = 0.30*0.65 + 1.0*0.35 = 0.545,
raised to 12 = 0.00073 — small, but 30x what an honest miner with quality 0.30
and normal latency gets. Whether that is exploitable depends on how quality is
measured; in this reproduction it is, because quality below 0.2 only zeroes the
*speed* term, not the quality term.

Adaptation notes, stated because assay's interface forced them:

1. ``evaluate(response)`` returns the subnet's *final* score (quality and speed
   combined), not the raw quality, because the harness measures one number per
   response and the subnet's own weight rule is a function of that number.
   Callers who want to model latency separately can return quality only.
2. ``MAX_PROCESSING_TIME`` is read from the subnet's config; the reproduction
   uses the value shipped there. Any threshold taken from the harness instead of
   from the subnet would manufacture the defect it then reports.
"""

from __future__ import annotations

import math

from assay import Batch, Mechanism, Response

#: `validator/config.py` — the exponent is `3 * ALPHA_SCORING_MULTIPLICATOR`.
ALPHA_SCORING_MULTIPLICATOR = 4
WEIGHT_EXPONENT = 3 * ALPHA_SCORING_MULTIPLICATOR  # 12

#: From the same config module; used by the speed term.
MAX_PROCESSING_TIME = 30.0

#: `calculate_score`: quality 0.65, speed 0.35.
QUALITY_SHARE = 0.65
SPEED_SHARE = 0.35

#: Below this bbox score the subnet zeroes the *speed* term, not the quality one.
SPEED_GATE_BBOX = 0.2


class Sn44ScoreVision(Mechanism):
    """``final_score ** 12``, normalised — the exponent does the concentrating."""

    name = "sn44-score-vision"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        finals: dict[int, float] = {}

        for resp in batch.responses:
            if resp.is_empty:
                continue
            final = float(evaluate(resp))
            # The subnet computes in [0, 1] and the chain clamps; a value above
            # one would make the exponent dominate for the wrong reason.
            final = max(0.0, min(1.0, final))
            if final > 0.0:
                finals[resp.uid] = final ** WEIGHT_EXPONENT

        total = sum(finals.values())
        if total <= 0.0:
            return {}
        return {uid: weight / total for uid, weight in finals.items()}


def final_score_from(bbox: float, keypoints: float, speed: float) -> float:
    """The subnet's `final_score` line, for reproducing a published example."""
    quality = bbox * 0.5 + keypoints * 0.5
    return quality * QUALITY_SHARE + speed * SPEED_SHARE


def speed_score_from(
    processing_time: float,
    *,
    min_time: float,
    max_time: float = MAX_PROCESSING_TIME,
    bbox: float = 1.0,
) -> float:
    """`calculate_speed_score`, including the gate that zeroes it.

    The gate tests `bbox_score <= 0.2 or processing_time >= MAX_PROCESSING_TIME`
    and zeroes *speed*; it does not touch quality. That asymmetry is the reason a
    fast, low-quality miner can still beat a slow one with the same quality.
    """
    if bbox <= SPEED_GATE_BBOX or processing_time >= MAX_PROCESSING_TIME:
        return 0.0
    if max_time == min_time:
        return 1.0
    normalized = (processing_time - min_time) / (MAX_PROCESSING_TIME - min_time)
    return max(0.0, min(1.0, math.exp(-5 * normalized)))
