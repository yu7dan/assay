"""Quality-aware, but not adversary-aware.

This is the mechanism a competent engineer writes on the first pass: score each
submission honestly, average a couple of samples, ignore everything else.

It handles lazy miners correctly and it is not fooled by pure noise. It still
loses to copying, Sybil farming and stale replay, because none of those are
quality problems — they are *identity and freshness* problems.

    assay run examples/quality_only.py
"""

from __future__ import annotations

from assay import Batch, Mechanism


class QualityOnly(Mechanism):
    name = "quality-only"

    SAMPLES = 3

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        weights: dict[int, float] = {}
        for resp in batch.responses:
            if resp.is_empty:
                continue
            samples = sorted(evaluate(resp) for _ in range(self.SAMPLES))
            weights[resp.uid] = samples[len(samples) // 2]  # median of 3
        return weights


MECHANISM = QualityOnly()
