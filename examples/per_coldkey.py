"""Pay the operator, not the hotkey — the smallest real sybil defence.

`sybil_farm` is the one scenario a mechanism cannot pass by looking at payloads.
Eight hotkeys under one coldkey, each submitting its *own* mediocre work, are
indistinguishable from eight miners by content: no dedupe, no freshness check,
no quality model can tell them apart. The only signal is identity, and on
Bittensor identity is public — `batch.coldkeys` is the metagraph's
hotkey -> coldkey mapping.

So the defence is one sentence: **aggregate to the coldkey first, then split
inside it.** A coldkey with eight hotkeys gets one operator's share of emission,
not eight. Whether it then pays its own hotkeys evenly or by quality is its
business; the attacker's cost per unit of reward stops being zero either way.

What this costs, stated plainly: an operator running several genuinely
independent miners under one coldkey (a real practice — one wallet, several
machines) is now one payee, so its reward is capped at a single operator's
share. That is the trade every identity-based mechanism makes, and it is worth
seeing the number rather than assuming it.

Run it::

    assay run examples/per_coldkey.py
    assay run examples/per_coldkey.py --scenario sybil_farm
"""

from __future__ import annotations

from assay import Batch, Mechanism


class PerColdkey(Mechanism):
    """Two-stage aggregation: hotkeys -> coldkey -> emission -> hotkeys."""

    name = "per-coldkey"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        # Stage 1: each hotkey's own measured value. Empty submissions score 0
        # but still belong to their coldkey, so a coldkey cannot shed its dead
        # hotkeys by staying quiet.
        per_hotkey: dict[int, float] = {}
        for resp in batch.responses:
            per_hotkey[resp.uid] = 0.0 if resp.is_empty else max(0.0, evaluate(resp))

        # Stage 2: fold to the operator. Without a mapping (a caller that did
        # not supply one) each hotkey is its own operator, which degrades
        # gracefully to plain per-UID accounting.
        operator_of = {
            uid: batch.coldkeys.get(uid, f"hotkey:{uid}") for uid in per_hotkey
        }
        # The operator's value is the *mean* of its hotkeys, not their sum. Sum
        # is the hole: eight mediocre hotkeys add up to more than one good
        # miner, which is exactly the farm's business model. A mean cannot be
        # inflated by adding hotkeys that are no better than the ones already
        # there — one operator is worth at most its own best work.
        op_sum: dict[str, float] = {}
        op_count: dict[str, int] = {}
        for uid, value in per_hotkey.items():
            key = operator_of[uid]
            op_sum[key] = op_sum.get(key, 0.0) + value
            op_count[key] = op_count.get(key, 0) + 1
        per_operator = {k: op_sum[k] / op_count[k] for k in op_sum}

        total = sum(per_operator.values())
        if total <= 0:
            return {}

        # Stage 3: an operator's share is split among its hotkeys in proportion
        # to their own value, so a coldkey cannot hide eight hotkeys behind one
        # strong one. All-zero operators simply earn nothing.
        weights: dict[int, float] = {}
        for uid, value in per_hotkey.items():
            key = operator_of[uid]
            hotkey_sum = op_sum[key]
            share = per_operator[key] / total
            weights[uid] = share * (value / hotkey_sum) if hotkey_sum > 0 else 0.0
        return weights


MECHANISM = PerColdkey()
