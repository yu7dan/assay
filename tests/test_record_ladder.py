"""The recording pass: retries, deadlines, and a partial pass that survives.

Why these exist. On 2026-12-03 a `--record --top 130` pass read 106 subnets and
then stopped at netuid 123 — a websocket the proxy had reset, an exception raised
inside an asyncio callback, and a synchronous read that never returned. The old
code wrote the pass only after the loop finished, so 106 good observations were
lost with the one bad read, and the log's last line was a traceback rather than a
count. Three properties are now pinned here:

* a read that fails is tried again, on the ladder `scan` uses;
* a read that never answers is abandoned at a deadline instead of stalling the run;
* every success is handed to the writer as it lands, so a stall costs one subnet.
"""

from __future__ import annotations

import time

import pytest

from assay import history
from assay.live import MetagraphSnapshot, Neuron


def _snapshot(netuid: int) -> MetagraphSnapshot:
    neurons = tuple(
        Neuron(
            uid=uid,
            hotkey=f"hk{uid}",
            coldkey=f"ck{uid}",
            incentive=1.0 if uid == 0 else 0.0,
            emission=1.0 if uid == 0 else 0.0,
            rank=0.0,
            trust=0.0,
            consensus=0.0,
            stake=0.0,
            validator_permit=False,
            active=True,
        )
        for uid in range(4)
    )
    return MetagraphSnapshot(
        netuid=netuid,
        network="fixture",
        block=900_000 + netuid,
        fetched_at=0.0,
        neurons=neurons,
        name=f"SN{netuid}",
    )


class _Chain:
    """A fetch that fails on demand and answers otherwise."""

    def __init__(self, fails: dict[int, int] | None = None, hang: set[int] | None = None):
        self.fails = dict(fails or {})
        self.hang = set(hang or ())
        self.calls: list[int] = []

    def __call__(self, netuid: int, *, network: str = "finney", use_cache: bool = True):
        self.calls.append(netuid)
        if netuid in self.hang:
            time.sleep(30)  # the deadline must fire long before this returns
        if self.fails.get(netuid, 0) > 0:
            self.fails[netuid] -= 1
            raise RuntimeError(f"connection reset while reading {netuid}")
        return _snapshot(netuid)


@pytest.fixture()
def no_sleep():
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    sleep.recorded = sleeps  # type: ignore[attr-defined]
    return sleep


def test_a_failed_read_is_retried_until_it_answers(no_sleep):
    chain = _Chain(fails={5: 2})  # fails twice, then answers
    accepted, unread = history.collect_observations(
        [1, 5, 7], fetch=chain, pauses=(2.0, 6.0, 15.0), sleep=no_sleep
    )

    assert (accepted, unread) == (3, {})
    assert chain.calls.count(5) == 3, "the failing subnet was retried, twice"
    assert chain.calls.count(1) == 1, "a subnet that answered is not read again"
    # The pauses are the ladder's, not zero: a retry that fires immediately is a
    # retry against a rate limit that has not drained.
    assert no_sleep.recorded == [2.0, 6.0]


def test_each_success_reaches_the_writer_before_the_next_attempt(no_sleep):
    """A stall must cost the subnet it stalled on, not the ones before it."""
    chain = _Chain(hang={2})
    seen: list[int] = []

    def keep(obs) -> None:
        seen.append(obs.netuid)

    accepted, unread = history.collect_observations(
        [1, 2, 3],
        fetch=chain,
        on_observation=keep,
        pauses=(),
        timeout=0.15,
        sleep=no_sleep,
    )

    assert seen == [1, 3], "1 and 3 were written even though 2 never answered"
    assert accepted == 2
    assert list(unread) == [2]
    assert "no answer after" in unread[2]


def test_a_read_that_never_answers_does_not_hold_the_pass(no_sleep):
    chain = _Chain(hang={1, 2})
    started = time.monotonic()
    accepted, unread = history.collect_observations(
        [1, 2], fetch=chain, pauses=(), timeout=0.1, sleep=no_sleep
    )
    elapsed = time.monotonic() - started

    assert accepted == 0
    assert set(unread) == {1, 2}
    assert elapsed < 3, f"the deadline did not fire: {elapsed:.1f}s"


def test_unread_carries_one_line_per_subnet(no_sleep):
    chain = _Chain(fails={4: 99})
    accepted, unread = history.collect_observations(
        [4, 6], fetch=chain, pauses=(0.0, 0.0, 0.0), sleep=no_sleep
    )

    assert accepted == 1
    assert unread == {4: "connection reset while reading 4"}
    assert "\n" not in unread[4]


def test_a_partial_pass_still_reaches_the_store(tmp_path, no_sleep):
    """The end-to-end shape: a failed subnet loses only itself."""
    chain = _Chain(fails={2: 99})
    written: list[int] = []

    def keep(obs) -> None:
        written.append(obs.netuid)
        history.record([obs], store=tmp_path)

    accepted, unread = history.collect_observations(
        [1, 2, 3], fetch=chain, on_observation=keep, pauses=(0.0,), sleep=no_sleep
    )

    assert accepted == 2 and list(unread) == [2]
    assert history.available_netuids(store=tmp_path) == [1, 3]
    assert all(len(history.load(n, store=tmp_path)) == 1 for n in (1, 3))
