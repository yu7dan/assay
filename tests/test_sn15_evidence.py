"""The evidence behind docs/subnets.md §2.2.1.

Netuid 15 is the most concentrated subnet in the panel, and the doc makes a
claim about *why*: that 94.9% is a designated slot pinned near the u16 maximum,
that the burn slot is uid 0 at exactly zero, and that the remainder is a
monotone ladder over the paid set. A reader should be able to check that
without a wallet, so the read is committed beside the test.

The snapshot is a real mainnet read, not a fixture shaped to fit:

    assay live --netuid 15 --cached --save tests/data/sn15-9623724.json

If an assertion here fails, the first question is whether the doc has gone
stale — not whether the chain is wrong. The numbers in the doc are quoted from
this block and nowhere else.
"""

from __future__ import annotations

from pathlib import Path

from assay.live import load_snapshot

SNAPSHOT = Path(__file__).parent / "data" / "sn15-9623724.json"
DOC = Path(__file__).parent.parent / "docs" / "subnets.md"


def _read():
    snap = load_snapshot(SNAPSHOT)
    paid = sorted(
        (n for n in snap.neurons if n.incentive > 0), key=lambda n: -n.incentive
    )
    return snap, paid


def test_snapshot_is_the_block_the_doc_cites():
    snap, paid = _read()
    assert snap.netuid == 15
    assert snap.block == 9623724
    assert len(snap.neurons) == 256
    assert len(paid) == 78


def test_one_uid_holds_95_percent_of_the_paid_set():
    _, paid = _read()
    total = sum(n.incentive for n in paid)
    top = paid[0]
    assert top.uid == 77
    assert abs(top.incentive / total * 100 - 94.85) < 0.01


def test_the_burn_slot_is_uid_zero_and_receives_nothing():
    """ORO's weight module adds the burn share at uid 0. The read says it got
    nothing, which is the low-burn branch: the tail consumed the budget."""
    snap, _ = _read()
    uid0 = next(n for n in snap.neurons if n.uid == 0)
    assert uid0.incentive == 0.0
    assert uid0.emission == 0.0


def test_the_tail_is_a_monotone_ladder_with_the_ratio_the_doc_quotes():
    _, paid = _read()
    total = sum(n.incentive for n in paid)
    tail = paid[1:]
    assert len(tail) == 77
    assert abs(sum(n.incentive for n in tail) / total * 100 - 5.15) < 0.01
    shares = [n.incentive for n in tail]
    assert shares == sorted(shares, reverse=True)
    assert abs(shares[0] / shares[-1] - 89.0) < 0.5


def test_the_doc_quotes_these_numbers():
    """The point of the test file: the doc cannot drift away from the read.

    Only distinctive figures are checked — a percentage that appears in the
    prose because it is true, not by coincidence.
    """
    text = DOC.read_text()
    for figure in ("94.85%", "5.15%", "89:1", "9623724", "139.914"):
        assert figure in text, f"{figure} is no longer in docs/subnets.md"
