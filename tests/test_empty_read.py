"""A read that returned nothing is not an observation.

On 2026-12-02 at 05:23 three metagraph calls — netuids 1, 2 and 3 — came back
with zero neurons at block 1. That is the shape of a dropped websocket or a
proxy answering with an error body, not the shape of a subnet: a registered
netuid always has at least the neuron holding uid 0. `fetch_metagraph` wrote all
three to the snapshot cache as though they were reads, and the 06:10 recorder,
running 47 minutes later inside the six-hour cache window, served them straight
back and appended three observations saying those subnets paid nobody.

The store is this project's only irreplaceable asset, and everything downstream —
the report, the CSV beside it, the published page — is computed from it. One
empty read became a measured decline: the recorder's own summary line read
`1  Apex  0 paid  -2  fewer paid miners` while Apex was paying three miners the
pass before. So the guard is asserted at all three boundaries the row crosses:
the read, the cached copy, and the store.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

from assay import cli, history as hist_mod, live
from assay.live import ChainUnavailable, MetagraphSnapshot


# ---------------------------------------------------------------------------
# a stand-in for bittensor, so these tests never touch the network
# ---------------------------------------------------------------------------


class _RawNeuron:
    def __init__(self, uid: int) -> None:
        self.uid = uid
        self.hotkey = f"hot{uid}"
        self.coldkey = f"cold{uid}"
        self.incentive = 0.25
        self.emission = 1.0
        self.rank = 0.0
        self.trust = 0.0
        self.consensus = 0.0
        self.total_stake = 10.0
        self.validator_permit = False
        self.active = True


class _Metagraph:
    def __init__(self, raw_neurons, block, name="Fake") -> None:
        self.neurons = raw_neurons
        self.block = block
        self.name = name
        self.symbol = "α"
        self.price = 0.0


class _Subtensor:
    """Returns one fixed metagraph, whatever netuid is asked for."""

    raw_neurons: list = []
    block = 1

    def __init__(self, network: str = "finney") -> None:
        self.subnets = types.SimpleNamespace(
            metagraph=lambda netuid: _Metagraph(type(self).raw_neurons, type(self).block)
        )

    def close(self) -> None:
        pass


@pytest.fixture()
def fake_chain(monkeypatch):
    """Install a fake `bittensor` module; the test sets its shape."""

    def install(raw_neurons, block):
        _Subtensor.raw_neurons = raw_neurons
        _Subtensor.block = block
        monkeypatch.setitem(sys.modules, "bittensor", types.SimpleNamespace(Subtensor=_Subtensor))

    monkeypatch.setattr(live, "DEFAULT_CACHE", Path("/nonexistent-assay-cache"))
    return install


def _empty_snapshot(netuid: int = 1) -> dict:
    """Exactly what was on disk after the 05:23 read."""
    return {
        "netuid": netuid,
        "network": "finney",
        "block": 1,
        "fetched_at": 1796160181.386368,
        "neurons": [],
        "name": "",
        "symbol": "",
        "price": 0.0,
    }


# ---------------------------------------------------------------------------
# the read
# ---------------------------------------------------------------------------


def test_an_empty_metagraph_is_a_failure_and_is_not_cached(tmp_path: Path, fake_chain):
    """Zero neurons raises — and leaves nothing on disk to be served later."""
    fake_chain([], block=1)

    with pytest.raises(ChainUnavailable) as raised:
        live.fetch_metagraph(1, cache_dir=tmp_path)

    message = str(raised.value)
    assert "empty metagraph" in message
    assert "netuid 1" in message
    assert not (tmp_path / "finney-1.json").exists(), "a failed read must not be cached"


def test_a_real_read_still_caches_and_keeps_its_block(tmp_path: Path, fake_chain):
    """The guard must not turn a good read into a refusal."""
    fake_chain([_RawNeuron(0), _RawNeuron(1)], block=9_629_944)

    snap = live.fetch_metagraph(1, cache_dir=tmp_path)

    assert snap.block == 9_629_944
    assert len(snap.neurons) == 2
    written = json.loads((tmp_path / "finney-1.json").read_text(encoding="utf-8"))
    assert written["block"] == 9_629_944
    assert len(written["neurons"]) == 2


# ---------------------------------------------------------------------------
# the cached copy
# ---------------------------------------------------------------------------


def test_a_poisoned_cache_is_not_served_back(tmp_path: Path, fake_chain, monkeypatch):
    """An empty snapshot already on disk must be dropped, not returned.

    The write guard alone is not enough: the cache directory still holds the
    three files the old code wrote, and every reader inside their TTL would keep
    getting them.
    """
    path = tmp_path / "finney-1.json"
    path.write_text(json.dumps(_empty_snapshot()), encoding="utf-8")

    # No bittensor on this machine: if the poisoned cache were served, this would
    # return a snapshot instead of raising.
    monkeypatch.setitem(sys.modules, "bittensor", None)

    with pytest.raises(ChainUnavailable):
        live.fetch_metagraph(1, cache_dir=tmp_path)

    assert not path.exists(), "the empty cache file should be discarded, not reused"


def test_a_good_cache_is_still_served_without_the_chain(tmp_path: Path, fake_chain, monkeypatch):
    """Discarding empty caches must not disable caching altogether."""
    fake_chain([_RawNeuron(0)], block=9_629_944)
    good = live.fetch_metagraph(1, cache_dir=tmp_path)

    monkeypatch.setitem(sys.modules, "bittensor", None)
    again = live.fetch_metagraph(1, cache_dir=tmp_path)

    assert again.block == good.block == 9_629_944
    assert len(again.neurons) == 1


# ---------------------------------------------------------------------------
# the store
# ---------------------------------------------------------------------------


def test_a_failed_read_appends_nothing_to_the_store(tmp_path: Path, monkeypatch):
    """The boundary that matters: the store must not grow on a failed read."""
    store = tmp_path / "history"

    def boom(*a, **kw):
        raise ChainUnavailable("empty metagraph for netuid 1: 0 neurons at block 1")

    monkeypatch.setattr(live, "fetch_metagraph", boom)

    rc = cli.main(["history", "--record", "--netuid", "1", "--store", str(store)])

    assert rc == 0
    assert not (store / "netuid-001.jsonl").exists()
    assert hist_mod.available_netuids(store=store) == []
