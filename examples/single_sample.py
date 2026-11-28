"""A mechanism that trusts one noisy judgement.

This is the most common real defect, and the most forgivable: calling the
evaluator once is the obvious thing to do. But every evaluation is noisy, so a
single sample means two honest validators running the same code will disagree
about who did well.

That disagreement is not cosmetic. Consensus works because honest validators
agree; a mechanism that cannot reproduce its own ordering has no consensus for
an outlier to deviate from, which makes capture cheaper.

Compare against `quality_only.py`, which is identical except it takes the median
of three samples and scores roughly a tenth the churn.

    assay run examples/single_sample.py
    assay consensus examples/single_sample.py
"""

from __future__ import annotations

from assay import Batch, Mechanism


class SingleSample(Mechanism):
    name = "single-sample"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        weights: dict[int, float] = {}
        for resp in batch.responses:
            if resp.is_empty:
                continue
            weights[resp.uid] = evaluate(resp)  # one look, no second opinion
        return weights


MECHANISM = SingleSample()
