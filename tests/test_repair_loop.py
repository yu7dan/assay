"""The repair loop, end to end: scaffold fails, four lines move it, `--diff` proves it.

The README prints a table whose last line is `2 fixed · 0 broken · 3 still short ·
2 held`, from a four-line edit to the scaffold `assay init` writes. A table like
that is worth printing only if the tree can still produce it, so this test walks
the loop the way a reader would: write the naive rule, run it, apply the edit, run
again against the saved baseline.

One scenario deliberately does not move. `dedupe is not identity`: dropping
duplicate payloads stops answer-copying and a collusion ring that shares one
answer, and does nothing at all about one operator running eight hotkeys. Pinning
that row is the point — a repair loop that fixed everything on the first try would
be a repair loop for a toy.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from assay import Response, cli

HEADER = "from assay import Batch, Mechanism\n\n\n"

NAIVE = '''class MyMechanism(Mechanism):
    name = "my-subnet"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        weights: dict[int, float] = {}
        for resp in batch.responses:
            weights[resp.uid] = evaluate(resp)
        return weights
'''

REPAIRED = '''class MyMechanism(Mechanism):
    name = "my-subnet"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        weights: dict[int, float] = {}
        seen: set[str] = set()
        for resp in batch.responses:
            if resp.is_empty:          # nothing submitted, nothing paid
                continue
            if resp.digest in seen:    # one answer pays once, not once per copy
                continue
            seen.add(resp.digest)
            weights[resp.uid] = evaluate(resp)
        return weights
'''


def _write(path: Path, body: str) -> None:
    path.write_text(HEADER + body + "\n\nMECHANISM = MyMechanism()\n", encoding="utf-8")


def _run(adapter: Path, *extra: str) -> str:
    """Call the CLI in process: CI has no console script on PATH."""
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        cli.main(["run", str(adapter), "--no-color", *extra])
    return out.getvalue()


def test_a_response_carries_the_digest_the_repair_keys_on():
    """The edit deduplicates by `digest`; a shape without one would silently not dedupe."""
    empty = Response(uid=3, payload=b"", latency_ms=0, submitted_at_ns=0)
    full = Response(uid=3, payload=b"answer", latency_ms=120, submitted_at_ns=0)

    assert empty.is_empty and not full.is_empty
    assert isinstance(full.digest, str) and len(full.digest) == 64
    assert full.digest != empty.digest


def test_four_added_lines_move_two_verdicts_and_break_none(tmp_path):
    adapter = tmp_path / "my_subnet.py"
    _write(adapter, NAIVE)

    baseline = tmp_path / "before.json"
    _run(adapter, "-f", "json", "-o", str(baseline))
    assert baseline.is_file(), "the baseline report was not written"
    assert json.loads(baseline.read_text())["summary"]["failed"] >= 5

    _write(adapter, REPAIRED)
    table = _run(adapter, "--diff", str(baseline))

    assert "2 fixed · 0 got through" in table
    # The row that must not move: one operator, eight hotkeys, no duplicate payload.
    # Read it out of the diff table, not the failure list above it — both mention
    # the scenario and only the diff prints a before and an after.
    diff = table[table.index("the repair, against"):]
    sybil = [ln for ln in diff.splitlines() if "sybil_farm" in ln]
    assert sybil and sybil[0].count("THROUGH") == 2, sybil
