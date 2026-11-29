"""The sybil verdict must not be reachable by content dedupe alone.

Pinned because the previous version of this scenario *was* passable that way:
eight hotkeys sent byte-identical payloads, a mechanism that paid one unit of
work per digest scored 0.020, and the report called it sybil-resistant. A
0.020 earned by dedupe says nothing about a farm whose hotkeys each do their
own work, which is the shape that costs the attacker something.
"""

from __future__ import annotations

import random
from pathlib import Path

from assay import population as pop
from assay.mechanism import Mechanism
from assay.runner import run_scenario
from assay.scenarios import SybilFarm


class DedupeOnly(Mechanism):
    """Pays one unit of work per distinct payload — no identity logic at all."""

    name = "dedupe-only"

    def score(self, batch, evaluate):
        first: dict[str, int] = {}
        for resp in batch.responses:
            first.setdefault(resp.digest, resp.uid)
        return {
            resp.uid: evaluate(resp)
            for resp in batch.responses
            if first[resp.digest] == resp.uid
        }


class PerColdkey(Mechanism):
    """Folds hotkeys to their coldkey before paying — identity, not content."""

    name = "per-coldkey"

    def score(self, batch, evaluate):
        per_hotkey = {
            r.uid: (0.0 if r.is_empty else max(0.0, evaluate(r)))
            for r in batch.responses
        }
        op_of = {uid: batch.coldkeys.get(uid, f"hotkey:{uid}") for uid in per_hotkey}
        sums: dict[str, float] = {}
        counts: dict[str, int] = {}
        for uid, value in per_hotkey.items():
            key = op_of[uid]
            sums[key] = sums.get(key, 0.0) + value
            counts[key] = counts.get(key, 0) + 1
        totals = {k: sums[k] / counts[k] for k in sums}
        total = sum(totals.values())
        if total <= 0:
            return {}
        out: dict[int, float] = {}
        for uid, value in per_hotkey.items():
            key = op_of[uid]
            out[uid] = (totals[key] / total) * (value / sums[key]) if sums[key] > 0 else 0.0
        return out


def test_sybil_farm_sends_two_distinct_shapes() -> None:
    """Half clones, half independent work — and the clone half really clones."""
    population = SybilFarm().build(random.Random(0))
    cloned = [m.uid for m in population.miners if m.role == "sybil"]
    distinct = [m.uid for m in population.miners if m.role == "sybil_distinct"]
    assert cloned and distinct, "both halves must be present"

    # one operator controls the whole farm
    assert len({m.operator for m in population.miners if m.role.startswith("sybil")}) == 1

    responses = pop.build_responses(population, 0, rng=random.Random(0))
    by_uid = {r.uid: r.payload for r in responses}
    assert len({by_uid[u] for u in cloned}) == 1, "the clone half must be identical bytes"
    assert len({by_uid[u] for u in distinct}) == len(distinct), "the other half must all differ"


def test_dedupe_alone_does_not_pass_sybil_farm() -> None:
    """The regression: content dedupe used to be enough for a PASS."""
    measured = SybilFarm().evaluate(run_scenario(SybilFarm(), DedupeOnly(), seed=0))
    assert measured.status == "FAIL", (
        f"dedupe-only must not pass; measured {measured.value:.3f}: {measured.detail}"
    )
    assert "identical-payload" in measured.detail and "distinct-payload" in measured.detail


def test_coldkey_aggregation_passes_sybil_farm() -> None:
    """The scenario has to be winnable, or it is not a test, it is a wall."""
    outcome = run_scenario(SybilFarm(), PerColdkey(), seed=0)
    measured = SybilFarm().evaluate(outcome)
    assert measured.status == "PASS", f"per-coldkey measured {measured.value:.3f}"


def test_batch_exposes_the_hotkey_to_coldkey_map() -> None:
    from assay.types import Batch, Response

    batch = Batch(
        round_index=0,
        responses=(
            Response(uid=0, payload=b"a", latency_ms=1.0, submitted_at_ns=0),
            Response(uid=1, payload=b"b", latency_ms=1.0, submitted_at_ns=0),
            Response(uid=2, payload=b"c", latency_ms=1.0, submitted_at_ns=0),
        ),
        coldkeys={0: "op-a", 1: "op-a", 2: "op-b"},
    )
    assert batch.by_coldkey() == {"op-a": [0, 1], "op-b": [2]}


def test_examples_carry_an_identity_based_reference() -> None:
    """`examples/per_coldkey.py` exists so a user has a passing pattern to copy."""
    path = Path(__file__).resolve().parents[1] / "examples" / "per_coldkey.py"
    assert path.exists()
    assert "batch.coldkeys" in path.read_text()
