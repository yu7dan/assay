"""Tests for the batch scanner.

The important property here is *discrimination*. The first implementation ranked
subnets by concentration across all registered miners, and on real data every
subnet came out between 0.87 and 0.98 — a wall of identical verdicts that
measured a structural constant rather than a signal. These tests pin the
replacement metric so it cannot silently regress to that state.
"""

from __future__ import annotations

import json

import pytest

from assay import scan
from assay.live import MetagraphSnapshot, Neuron


def _snapshot(
    netuid: int,
    *,
    n_miners: int,
    paid: dict[int, float],
    n_validators: int = 3,
    name: str = "",
) -> MetagraphSnapshot:
    """Build a metagraph where only ``paid`` miners earn."""
    neurons: list[Neuron] = []
    for uid in range(n_miners):
        neurons.append(
            Neuron(
                uid=uid,
                hotkey=f"h{uid}",
                coldkey=f"c{uid}",
                incentive=paid.get(uid, 0.0),
                emission=paid.get(uid, 0.0) * 100,
                rank=0.0,
                trust=0.0,
                consensus=0.0,
                stake=1.0,
                validator_permit=False,
                active=uid in paid,
            )
        )
    for i in range(n_validators):
        uid = n_miners + i
        neurons.append(
            Neuron(
                uid=uid,
                hotkey=f"v{uid}",
                coldkey=f"vc{uid}",
                incentive=0.0,
                emission=0.0,
                rank=0.0,
                trust=0.0,
                consensus=0.0,
                stake=100.0,
                validator_permit=True,
                active=True,
            )
        )
    return MetagraphSnapshot(
        netuid=netuid,
        network="fixture",
        block=1,
        fetched_at=0.0,
        neurons=tuple(neurons),
        name=name,
    )


# ---------------------------------------------------------------------------
# the metric must discriminate
# ---------------------------------------------------------------------------


def test_thin_supply_and_healthy_spread_are_distinguishable():
    """Two subnets whose *overall* concentration looks equally alarming.

    Both register 100 miners and pay only ~10 of them, which is what a real
    subnet looks like: hundreds of UID slots, most holders never running a
    miner. So gini across all registered UIDs is high for both — 0.98 and 0.90
    on real data, i.e. useless as a discriminator.

    The reality is completely different: one is produced by two hotkeys, the
    other by ten miners splitting evenly.
    """
    thin = scan.profile_from_snapshot(
        _snapshot(4, n_miners=100, paid={0: 0.70, 1: 0.30})
    )
    spread = scan.profile_from_snapshot(
        _snapshot(8, n_miners=100, paid={i: 1 / 10 for i in range(10)})
    )

    # both look equally concentrated when measured across all registered UIDs
    assert thin.incentive_gini > 0.9 and spread.incentive_gini > 0.85
    assert abs(thin.incentive_gini - spread.incentive_gini) < 0.15, (
        "premise: gini_all cannot tell these apart"
    )

    # but the paid-set shape is completely different
    assert thin.earning_miners == 2
    assert spread.earning_miners == 10
    assert thin.thin_supply is True
    assert spread.thin_supply is False
    assert thin.earning_gini > spread.earning_gini
    assert thin.reading != spread.reading


def test_earning_gini_is_near_zero_for_even_split():
    profile = scan.profile_from_snapshot(
        _snapshot(1, n_miners=50, paid={i: 1 / 10 for i in range(10)})
    )
    assert profile.earning_gini == pytest.approx(0.0, abs=1e-9)


def test_earning_gini_is_high_for_a_two_way_monopoly():
    profile = scan.profile_from_snapshot(
        _snapshot(1, n_miners=50, paid={0: 0.72, 1: 0.28})
    )
    assert profile.earning_gini > 0.2
    assert profile.top1_of_earning == pytest.approx(0.72)


def test_single_supplier_is_labelled():
    profile = scan.profile_from_snapshot(_snapshot(2, n_miners=40, paid={0: 1.0}))
    assert profile.earning_miners == 1
    assert profile.reading == "single supplier"
    assert profile.thin_supply is True


def test_nobody_paid_is_labelled_not_crashing():
    profile = scan.profile_from_snapshot(_snapshot(3, n_miners=40, paid={}))
    assert profile.earning_miners == 0
    assert profile.reading == "no emission this epoch"
    assert profile.thin_supply is False  # zero is not "thin", it is empty
    assert profile.earning_gini == 0.0


def test_validator_only_subnet_gets_its_own_label():
    """A subnet emitting to validators while no miner earns is not 'inactive'.

    On mainnet this is a real and common shape: every neuron with a non-zero
    emission carries a validator permit, and every miner UID sits at zero
    incentive. Labelling that "nobody paid" hides the actual finding, which is
    that the subnet has no miner supply at all while still emitting.
    """
    snap = _snapshot(2, n_miners=40, paid={}, n_validators=6)
    # give the validators emission without giving miners any incentive
    snap = MetagraphSnapshot(
        netuid=snap.netuid,
        network=snap.network,
        block=snap.block,
        fetched_at=snap.fetched_at,
        neurons=tuple(
            Neuron(
                uid=n.uid,
                hotkey=n.hotkey,
                coldkey=n.coldkey,
                incentive=n.incentive,
                emission=12.5 if n.validator_permit else 0.0,
                rank=n.rank,
                trust=n.trust,
                consensus=n.consensus,
                stake=n.stake,
                validator_permit=n.validator_permit,
                active=n.active,
            )
            for n in snap.neurons
        ),
        name="ValidatorOnly",
    )
    profile = scan.profile_from_snapshot(snap)
    assert profile.earning_miners == 0
    assert profile.emission_total > 0
    assert profile.validator_only is True
    assert "validators only" in profile.reading
    assert profile.validator_emission_share == pytest.approx(1.0)


def test_truly_inactive_subnet_is_distinguished_from_validator_only():
    """No emission at all is a different state from emission-to-validators."""
    profile = scan.profile_from_snapshot(_snapshot(3, n_miners=40, paid={}, n_validators=0))
    assert profile.emission_total == 0
    assert profile.validator_only is False
    assert profile.reading == "no emission this epoch"


def test_no_miners_at_all():
    profile = scan.profile_from_snapshot(_snapshot(9, n_miners=0, paid={}))
    assert profile.registered_miners == 0
    assert profile.reading == "no registered miners"


def test_small_sample_is_flagged_unreliable():
    tiny = scan.profile_from_snapshot(_snapshot(1, n_miners=10, paid={0: 0.9, 1: 0.1}))
    assert tiny.sample_reliable is False

    solid = scan.profile_from_snapshot(
        _snapshot(1, n_miners=10, paid={i: 0.25 for i in range(4)})
    )
    assert solid.sample_reliable is True


def test_validators_are_excluded_from_miner_count():
    profile = scan.profile_from_snapshot(
        _snapshot(1, n_miners=10, paid={0: 1.0}, n_validators=7)
    )
    assert profile.validators == 7
    assert profile.registered_miners == 10


# ---------------------------------------------------------------------------
# ranking order
# ---------------------------------------------------------------------------


def test_ranking_puts_thin_supply_before_merely_uneven():
    thin = scan.profile_from_snapshot(_snapshot(4, n_miners=60, paid={0: 0.9, 1: 0.1}))
    # 10 paid miners, but steeply uneven
    uneven = scan.profile_from_snapshot(
        _snapshot(5, n_miners=60, paid={i: 0.9**i for i in range(10)})
    )
    ordered = sorted([uneven, thin], key=lambda p: p.sort_key)
    assert ordered[0].netuid == 4, "a 2-supplier subnet outranks a merely uneven one"


def test_ranking_is_stable_for_equal_input():
    a = scan.profile_from_snapshot(_snapshot(1, n_miners=20, paid={i: 0.5 for i in range(2)}))
    b = scan.profile_from_snapshot(_snapshot(2, n_miners=20, paid={i: 0.5 for i in range(2)}))
    assert a.sort_key == b.sort_key


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def test_table_renders_and_states_the_caveat():
    profiles = [
        scan.profile_from_snapshot(_snapshot(4, n_miners=100, paid={0: 0.7, 1: 0.3}, name="Thin")),
        scan.profile_from_snapshot(
            _snapshot(8, n_miners=100, paid={i: 1 / 20 for i in range(20)}, name="Spread")
        ),
    ]
    profiles.sort(key=lambda p: p.sort_key)
    text = scan.render_scan(profiles, color=False)

    assert "gini*" in text
    assert "thin supply" in text.lower()
    # the caveat must always travel with the numbers
    assert "per-epoch" in text
    assert "not proof" in text.lower() or "not a verdict" in text.lower()
    assert "Thin" in text and "Spread" in text


def test_markdown_escapes_into_a_valid_table():
    profiles = [
        scan.profile_from_snapshot(_snapshot(4, n_miners=50, paid={0: 1.0}, name="Solo"))
    ]
    md = scan.render_scan_markdown(profiles)
    assert md.startswith("# assay scan")
    assert "| netuid |" in md
    assert "| 4 | Solo |" in md
    assert "per-epoch" in md


def test_json_is_parseable_and_carries_the_caveat():
    profiles = [
        scan.profile_from_snapshot(_snapshot(4, n_miners=50, paid={0: 0.6, 1: 0.4}))
    ]
    payload = json.loads(scan.render_scan_json(profiles))
    assert payload["count"] == 1
    assert "caveat" in payload
    assert payload["subnets"][0]["thin_supply"] is True
    assert "earning_gini" in payload["subnets"][0]


def test_colour_can_be_disabled():
    profiles = [scan.profile_from_snapshot(_snapshot(1, n_miners=10, paid={0: 1.0}))]
    assert "\033[" not in scan.render_scan(profiles, color=False)
    assert "\033[" in scan.render_scan(profiles, color=True)


# ---------------------------------------------------------------------------
# scanning a set
# ---------------------------------------------------------------------------


def test_scan_skips_netuids_that_fail(monkeypatch):
    good = _snapshot(1, n_miners=20, paid={0: 1.0}, name="Good")

    def fake_fetch(netuid, **kwargs):
        if netuid == 2:
            raise RuntimeError("chain said no")
        return good if netuid == 1 else _snapshot(netuid, n_miners=5, paid={0: 1.0})

    monkeypatch.setattr(scan, "fetch_metagraph", fake_fetch)
    profiles = scan.scan([1, 2, 3], workers=2)
    assert {p.netuid for p in profiles} == {1, 3}


def test_scan_reports_progress_for_every_netuid(monkeypatch):
    def fake_fetch(netuid, **kwargs):
        return _snapshot(netuid, n_miners=10, paid={0: 1.0})

    monkeypatch.setattr(scan, "fetch_metagraph", fake_fetch)
    seen = []
    scan.scan(
        [1, 2, 3],
        workers=2,
        on_progress=lambda done, total, netuid, profile: seen.append((done, total)),
    )
    assert seen == [(1, 3), (2, 3), (3, 3)]


def test_a_failed_read_is_retried_serially(monkeypatch):
    """Every failure is retried, not only the ones labelled rate-limited.

    Measured on the live network: eight subnets fetched one at a time succeeded
    8 of 8, while the pooled pass had been losing a quarter of them to
    `ChainUnavailable` — the same rate limiting arriving as a timeout instead of
    a 429. The first version only retried the `rate-limited` label, so the rest
    were dropped for the second time without a second attempt.
    """
    calls: list[int] = []

    def fake_fetch(netuid, **kwargs):
        calls.append(netuid)
        # First attempt for netuid 2 raises a plain timeout; the serial retry
        # succeeds. Everything else works immediately.
        if netuid == 2 and calls.count(2) == 1:
            raise TimeoutError("chain timed out")
        return _snapshot(netuid, n_miners=10, paid={0: 1.0})

    monkeypatch.setattr(scan, "fetch_metagraph", fake_fetch)
    monkeypatch.setattr(scan.time, "sleep", lambda _s: None)

    profiles = scan.scan([1, 2, 3], workers=2)

    assert {p.netuid for p in profiles} == {1, 2, 3}
    assert calls.count(2) == 2, "the timeout should have been attempted twice"
    assert scan.failure_summary() == "", "a recovered read is not a failure"


def test_a_read_that_fails_twice_is_counted(monkeypatch):
    """Retrying does not mean hiding: what still fails is named, with a reason."""

    def fake_fetch(netuid, **kwargs):
        if netuid == 2:
            raise TimeoutError("gone")
        return _snapshot(netuid, n_miners=10, paid={0: 1.0})

    monkeypatch.setattr(scan, "fetch_metagraph", fake_fetch)
    monkeypatch.setattr(scan.time, "sleep", lambda _s: None)

    profiles = scan.scan([1, 2, 3], workers=2)

    assert {p.netuid for p in profiles} == {1, 3}
    assert "1 subnet(s) could not be read" in scan.failure_summary()


def test_the_retry_does_not_rescan_what_succeeded(monkeypatch):
    """A second attempt for a subnet that already has a profile would double the
    run's cost for no information."""
    calls: list[int] = []

    def fake_fetch(netuid, **kwargs):
        calls.append(netuid)
        return _snapshot(netuid, n_miners=10, paid={0: 1.0})

    monkeypatch.setattr(scan, "fetch_metagraph", fake_fetch)
    monkeypatch.setattr(scan.time, "sleep", lambda _s: None)

    scan.scan([1, 2, 3], workers=2)
    assert sorted(calls) == [1, 2, 3]


def test_every_fetch_closes_its_client(monkeypatch):
    """A full-network scan builds one client per subnet.

    Measured: 131 reads left 131 websockets open and the process died with
    `OSError: [Errno 24] Too many open files` on the line that writes the result
    — after the scan finished, which is the worst moment to lose the output.
    """
    import sys
    import types

    closed: list[int] = []
    opened: list[int] = []

    class FakeSub:
        def __init__(self, netwoork=None, **kwargs):
            opened.append(1)

        @property
        def subnets(self):
            outer = self

            class S:
                def metagraph(self, netuid=None, **kw):
                    return types.SimpleNamespace(
                        neurons=[],
                        block=1,
                        netuid=netuid,
                    )

            return S()

        def close(self):
            closed.append(1)

    fake_bt = types.SimpleNamespace(Subtensor=FakeSub)
    monkeypatch.setitem(sys.modules, "bittensor", fake_bt)

    from assay import live

    for n in (1, 2, 3):
        try:
            live.fetch_metagraph(n, use_cache=False)
        except Exception:
            # The snapshot builder may reject an empty metagraph; the close is
            # what this test is about, and it happens in `finally` either way.
            pass

    assert len(opened) == 3
    assert len(closed) == 3, "every opened client must be closed"
