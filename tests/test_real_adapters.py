"""Pins on `examples/real/`: the numbers a real subnet's rule actually produces.

These files are documentation as much as code, and a docstring that drifts from
its arithmetic is worse than no adapter. The checks here are the two claims the
SN34 file makes that a reader would otherwise have to trust.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

from assay.types import Batch, Response


def _load(name: str):
    path = Path(__file__).resolve().parents[1] / "examples" / "real" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_sn34_volume_curve_saturates_then_grows_by_halves():
    sn34 = _load("sn34_generator_pay")
    assert sn34.volume(0) == 0.0
    assert sn34.volume(10) == 10.0          # the flat part of the curve
    assert sn34.volume(26) == pytest.approx(10 + math.log2(17))
    assert sn34.volume(82) == pytest.approx(10 + math.log2(73))
    assert sn34.volume(40) - sn34.volume(20) > sn34.volume(1000) - sn34.volume(500)
    # The point of the curve: 10x the submissions is not 10x the pay.
    assert sn34.volume(1000) < 2 * sn34.volume(10)


def test_sn34_pays_identical_media_once():
    """`media_ids_to_mark`: the same bytes are one generation, not two."""
    sn34 = _load("sn34_generator_pay")
    mech = sn34.Sn34GeneratorPay()
    batch = Batch(
        round_index=0,
        responses=(
            Response(uid=0, payload=b"a still frame", latency_ms=100.0, submitted_at_ns=0),
            Response(uid=1, payload=b"a still frame", latency_ms=100.0, submitted_at_ns=0),
        ),
    )
    weights = mech.score(batch, lambda response: 1.0)
    assert weights.get(1, 0.0) == 0.0
    assert weights[0] > 0.0
