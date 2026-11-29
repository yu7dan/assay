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
  5. operator cap   — a coldkey's emission is the mean of its own hotkeys' work,
                      not their sum, so registering eight hotkeys buys one
                      operator's share and no more
                      (stops the farm that submits N distinct payloads — the one
                      defence 2 cannot see, because nothing is duplicated)

Nothing here is exotic. That is the point: the difference between a mechanism
that survives and one that doesn't is five checks, not a research project.

Defence 5 is the one that took a harness bug to find. Until 0.7.9 `sybil_farm`
sent eight *identical* payloads, so defence 2 answered it for free and this file
scored 0.020 without a line of identity logic. A farm that gives each hotkey its
own cheap work is not caught by dedupe, freshness or quality — only by knowing
that eight hotkeys share one coldkey, which `batch.coldkeys` provides.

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

        # (5) operator cap. Fold to the coldkey and pay it the mean of its own
        # hotkeys, then split that share back out. Summing is what makes a farm
        # profitable: eight mediocre hotkeys add up to more than one good miner.
        # A mean cannot be inflated by adding hotkeys no better than the ones
        # already there. Cost, stated: one wallet running several genuinely
        # independent miners is capped at one operator's share.
        by_operator: dict[str, list[tuple[int, float]]] = {}
        for uid, quality in weights.items():
            key = batch.coldkeys.get(uid, f"hotkey:{uid}")
            by_operator.setdefault(key, []).append((uid, quality))

        final: dict[int, float] = {}
        for rows in by_operator.values():
            operator_value = sum(q for _, q in rows) / len(rows)
            hotkey_total = sum(q for _, q in rows)
            for uid, quality in rows:
                final[uid] = operator_value * (quality / hotkey_total) if hotkey_total > 0 else 0.0
        return final


MECHANISM = Hardened()
