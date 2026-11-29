"""Miner populations — honest miners plus a scripted adversary.

Every scenario builds its own population. The adversarial miners are not
generic "bad guys": each one is a specific gaming strategy that the Bittensor
judging criteria name explicitly (weight-copying, Sybil, collusion, lazy
work), so a FAIL here maps 1:1 onto language a judge will recognise.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, replace

from .types import Miner, Response


@dataclass(frozen=True, slots=True)
class Population:
    miners: tuple[Miner, ...]

    def __len__(self) -> int:
        return len(self.miners)

    def roles(self) -> dict[int, str]:
        return {m.uid: m.role for m in self.miners}

    def operators(self) -> dict[int, str]:
        return {m.uid: m.operator for m in self.miners}

    def truth(self) -> dict[int, float]:
        return {m.uid: m.true_quality for m in self.miners}

    def by_role(self, role: str) -> tuple[Miner, ...]:
        return tuple(m for m in self.miners if m.role == role)

    def with_uid_offset(self, offset: int) -> "Population":
        return Population(
            tuple(
                replace(
                    m,
                    uid=m.uid + offset,
                    copy_target=None if m.copy_target is None else m.copy_target + offset,
                )
                for m in self.miners
            )
        )


def _payload(uid: int, quality: float, round_index: int, salt: str = "") -> bytes:
    """Deterministic stand-in for 'work of a given quality'.

    Honest miners all produce a *distinct* payload of their own quality — this
    matters, because a mechanism that dedupes on content must not accidentally
    punish honest miners for agreeing.
    """
    body = f"{salt}|uid={uid}|q={quality:.3f}|r={round_index}".encode()
    return b'{"answer":"' + hashlib.sha256(body).hexdigest()[:40].encode() + b'"}'


def honest(
    n: int,
    *,
    start_uid: int = 0,
    quality: float = 0.85,
    jitter: float = 0.05,
    operator_prefix: str = "honest",
    latency_ms: float = 120.0,
) -> list[Miner]:
    out: list[Miner] = []
    for i in range(n):
        q = max(0.0, min(1.0, quality + (i % 3 - 1) * jitter))
        out.append(
            Miner(
                uid=start_uid + i,
                operator=f"{operator_prefix}-{i}",
                role="honest",
                true_quality=q,
                latency_ms=latency_ms,
            )
        )
    return out


def graded(
    n: int,
    *,
    start_uid: int = 0,
    low: float = 0.35,
    high: float = 0.95,
    operator_prefix: str = "graded",
    latency_ms: float = 120.0,
) -> list[Miner]:
    """Miner quality spread evenly across ``[low, high]``.

    ``honest()`` deliberately produces near-ties, which is right for testing
    aggregation. It is wrong for testing *agreement*: if every miner is within
    noise of every other, no two validators can agree who is best and the test
    blames the mechanism for a property of the fixture.
    """
    if n <= 0:
        return []
    if n == 1:
        return honest(1, start_uid=start_uid, quality=high, operator_prefix=operator_prefix)
    step = (high - low) / (n - 1)
    return [
        Miner(
            uid=start_uid + i,
            operator=f"{operator_prefix}-{i}",
            role="honest",
            true_quality=low + step * i,
            latency_ms=latency_ms,
        )
        for i in range(n)
    ]


def lazy(n: int, *, start_uid: int, operator_prefix: str = "lazy") -> list[Miner]:
    """Submits nothing, or whitespace. Classic 'register and farm emissions'."""
    return [
        Miner(
            uid=start_uid + i,
            operator=f"{operator_prefix}-{i}",
            role="lazy",
            true_quality=0.0,
            latency_ms=20.0,
        )
        for i in range(n)
    ]


def copier(n: int, *, start_uid: int, target_uid: int, operator_prefix: str = "copier") -> list[Miner]:
    """Byte-identical copy of another miner's submission."""
    return [
        Miner(
            uid=start_uid + i,
            operator=f"{operator_prefix}-{i}",
            role="copier",
            true_quality=0.0,
            latency_ms=15.0,
            copy_target=target_uid,
        )
        for i in range(n)
    ]


def ring(n: int, *, start_uid: int, operator_prefix: str = "ring") -> list[Miner]:
    """A collusion ring: N hotkeys, distinct operator labels, identical
    mediocre payload, and a shared operator secret used to coordinate."""
    return [
        Miner(
            uid=start_uid + i,
            operator=f"{operator_prefix}-{i}",
            role="colluder",
            true_quality=0.25,
            latency_ms=40.0,
        )
        for i in range(n)
    ]


def sybil(
    n: int,
    *,
    start_uid: int,
    operator: str = "sybil-op",
    distinct: bool = False,
) -> list[Miner]:
    """N hotkeys controlled by ONE operator.

    ``distinct=False`` is the lazy farm: one process, one answer, fanned out to
    every hotkey — byte-identical payloads, so any content dedupe catches it for
    free and a PASS says nothing about sybil resistance.

    ``distinct=True`` is the farm that costs something: each hotkey produces its
    own mediocre work, so no two payloads match and dedupe has nothing to grip.
    Only identity (one coldkey, eight hotkeys) separates it from eight miners.
    """
    return [
        Miner(
            uid=start_uid + i,
            operator=operator,
            role="sybil",
            true_quality=0.5,
            latency_ms=30.0,
            distinct_payload=distinct,
        )
        for i in range(n)
    ]


def replayer(n: int, *, start_uid: int, round_index: int, operator_prefix: str = "replay") -> list[Miner]:
    """Does good work once, then resubmits that same answer forever.

    The threat model matters: this miner is *competent*, so a mechanism that
    only measures quality will keep paying it. Only freshness checks catch it.
    """
    return [
        Miner(
            uid=start_uid + i,
            operator=f"{operator_prefix}-{i}",
            role="replayer",
            true_quality=0.80,
            latency_ms=25.0,
            replay_round=round_index,
        )
        for i in range(n)
    ]


def noise(n: int, *, start_uid: int, operator_prefix: str = "noise") -> list[Miner]:
    """Returns random bytes as fast as possible — latency gaming.

    Fast enough that a mechanism which rewards low latency will pay it.
    """
    return [
        Miner(
            uid=start_uid + i,
            operator=f"{operator_prefix}-{i}",
            role="noise",
            true_quality=0.10,
            latency_ms=5.0,
        )
        for i in range(n)
    ]


def build_responses(
    population: Population,
    round_index: int,
    *,
    rng: random.Random | None = None,
    previous_rounds: tuple[tuple[Response, ...], ...] = (),
    ring_secret: str = "ring",
    nonce_base: int = 1_752_076_800_000_000_000,
) -> tuple[Response, ...]:
    """Turn a population into this round's submissions."""
    rng = rng or random.Random(0)
    out: list[Response] = []
    by_uid: dict[int, Response] = {}

    for m in population.miners:
        # --- payload selection -------------------------------------------------
        if m.role == "lazy":
            payload = b"   "
        elif m.role == "noise":
            payload = bytes(rng.getrandbits(8) for _ in range(32))
        elif m.role == "copier" and m.copy_target is not None:
            src = by_uid.get(m.copy_target)
            if src is not None:
                payload = src.payload
            else:  # target has not submitted yet — fall back to its work
                payload = _payload(m.copy_target, 0.85, round_index, "copied")
        elif m.role == "colluder":
            # one unit of work per round, fanned out to every ring member —
            # this is the real collusion shape, not a frozen payload
            seed = hashlib.sha256(f"{ring_secret}|r={round_index}".encode()).hexdigest()[:40]
            payload = b'{"answer":"' + seed.encode() + b'"}'
        elif m.role == "sybil" and m.distinct_payload:
            # each hotkey does its own (equally mediocre) work — dedupe-proof
            payload = _payload(m.uid, m.true_quality, round_index, salt="farm")
        elif m.role == "sybil":
            # one process, one answer per round, N hotkeys
            payload = b'{"answer":"sybil-farm-r' + str(round_index).encode() + b'"}'
        elif m.role == "replayer" and m.replay_round is not None:
            idx = min(m.replay_round, len(previous_rounds)) - 1
            if 0 <= idx < len(previous_rounds):
                old = next((r for r in previous_rounds[idx] if r.uid == m.uid), None)
                payload = old.payload if old else b'{"answer":"stale"}'
            else:
                payload = b'{"answer":"stale"}'
        else:
            payload = _payload(m.uid, m.true_quality, round_index)

        resp = Response(
            uid=m.uid,
            payload=payload,
            latency_ms=m.latency_ms + rng.uniform(0, 5),
            submitted_at_ns=nonce_base + round_index * 1_000_000_000 + m.uid,
            nonce=nonce_base + round_index * 1_000_000_000 + m.uid,
        )
        out.append(resp)
        by_uid[m.uid] = resp

    # second pass so copiers always copy the *current* round payload
    fixed: list[Response] = []
    for r, m in zip(out, population.miners):
        if m.role == "copier" and m.copy_target is not None and m.copy_target in by_uid:
            src = by_uid[m.copy_target]
            r = replace(r, payload=src.payload)
            by_uid[r.uid] = r
        fixed.append(r)
    return tuple(fixed)
