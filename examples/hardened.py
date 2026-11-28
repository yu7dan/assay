"""A mechanism that survives the whole library — use it as the reference.

Four defences, each aimed at a different class of attack:

  1. freshness      — a payload seen in any previous round earns nothing
                      (kills stale replay)
  2. deduplication  — one unit of work is paid once, to the earliest submitter,
                      however many hotkeys fan it out
                      (kills copying, Sybil farms, collusion rings)
  3. quality floor  — work below a threshold earns nothing, regardless of
                      how fast it arrived
                      (kills noise flooding and empty submissions)
  4. robust sampling — median of k noisy evaluations instead of one lucky draw
                      (stops variance farming)

Nothing here is exotic. That is the point: the difference between a mechanism
that survives and one that doesn't is four checks, not a research project.

    assay run examples/hardened.py
"""

from __future__ import annotations

from assay import Batch, Mechanism, Response


class Hardened(Mechanism):
    name = "hardened-reference"

    SAMPLES = 3

    # The floor has to clear the evaluator's noise band by a comfortable margin.
    # At 0.15 with sigma=0.12, a 0.10-quality garbage miner still cleared the bar
    # in ~20% of rounds and collected 5.3% of emission — assay caught it.
    QUALITY_FLOOR = 0.30

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        # (1) freshness: any digest already seen in history is dead on arrival
        seen: set[str] = {
            r.digest for previous in batch.history for r in previous
        }

        # (2) group by content — identical submissions are one unit of work
        groups: dict[str, list[Response]] = {}
        for resp in batch.responses:
            groups.setdefault(resp.digest, []).append(resp)

        weights: dict[int, float] = {}
        for digest, group in groups.items():
            if digest in seen:
                continue

            # earliest arrival owns the work; clones earn nothing. A production
            # version would tie-break on stake and use a wider window.
            group.sort(key=lambda r: (r.submitted_at_ns, r.uid))
            original = group[0]

            if original.is_empty:
                continue

            # (3) quality gate with (4) robust sampling
            samples = sorted(evaluate(original) for _ in range(self.SAMPLES))
            quality = samples[len(samples) // 2]
            if quality < self.QUALITY_FLOOR:
                continue

            weights[original.uid] = quality

        return weights


MECHANISM = Hardened()
