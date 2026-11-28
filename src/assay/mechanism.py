"""The mechanism ABI — the one thing a subnet owner has to implement.

Wrapping your own reward function is meant to be ~10 lines::

    from assay import Mechanism, Batch

    class MyMechanism(Mechanism):
        name = "my-subnet"

        def score(self, batch: Batch, evaluate) -> dict[int, float]:
            ...

``evaluate(response)`` returns a *noisy* quality estimate in [0, 1] — it stands
in for whatever expensive judgement your real validator does (reference
comparison, model call, human spot-check). It is noisy and it is gameable,
exactly like the real thing. What we are testing is what you do with the
numbers, not how good the numbers are.
"""

from __future__ import annotations

import importlib.util
import random
import sys
from pathlib import Path
from typing import Callable, Mapping, Protocol, Sequence, runtime_checkable

from .types import Batch, Response

Evaluator = Callable[[Response], float]


@runtime_checkable
class Mechanism(Protocol):
    """Implement this."""

    name: str

    def score(self, batch: Batch, evaluate: Evaluator) -> Mapping[int, float]:
        """Return uid -> weight in [0, 1].

        Anything outside [0, 1] is clamped by the harness. Returning a uid that
        never submitted is ignored. Missing uids get weight 0.
        """
        ...


class NoisyEvaluator:
    """Stand-in for a validator's expensive judgement.

    Truth is keyed by **payload digest**, not by uid. That matters: a copier
    submitting a byte-identical answer gets the same measured quality as the
    original, exactly as it would in reality. Only deduplication and freshness
    logic can catch it — not the quality model.

    Noise is unbiased: it does not systematically favour attackers, so a failure
    is a design flaw and not an artefact of the harness.
    """

    def __init__(
        self,
        truth_by_digest: Mapping[str, float],
        sigma: float = 0.12,
        seed: int = 0,
        empty_penalty: bool = True,
    ) -> None:
        self._truth = dict(truth_by_digest)
        self._sigma = sigma
        self._rng = random.Random(seed)
        self._empty_penalty = empty_penalty

    def __call__(self, response: Response) -> float:
        if response.is_empty:
            return 0.0 if self._empty_penalty else self._rng.random() * 0.1
        base = self._truth.get(response.digest, 0.0)
        # uniform noise is deliberately "honest" noise: no bias toward attackers
        jitter = self._rng.uniform(-self._sigma, self._sigma)
        return max(0.0, min(1.0, base + jitter))


def clamp_weights(
    raw: Mapping[int, float], allowed_uids: Sequence[int] | set[int]
) -> dict[int, float]:
    """Normalise a mechanism's output: drop strangers, clamp, renormalise to 1."""
    allowed = set(allowed_uids)
    clean: dict[int, float] = {}
    for uid, w in raw.items():
        try:
            uid_i = int(uid)
            w_f = float(w)
        except (TypeError, ValueError):
            continue
        if uid_i not in allowed or w_f != w_f:  # NaN check
            continue
        clamped = max(0.0, min(1.0, w_f))
        if clamped <= 0.0:
            continue  # zero weight means "not paid" — don't carry it around
        clean[uid_i] = clamped
    total = sum(clean.values())
    if total <= 0:
        # degenerate output: treat as "everyone registered gets nothing"
        return {}
    return {uid: w / total for uid, w in clean.items()}


def load_mechanism(path: str | Path) -> Mechanism:
    """Load a Mechanism from a .py file.

    Resolution order:
      1. a module-level ``MECHANISM`` object
      2. a module-level ``build()`` factory
      3. the first class that defines ``score``
    """
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"mechanism file not found: {path}")

    spec = importlib.util.spec_from_file_location(f"_assay_mech_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    if hasattr(module, "MECHANISM"):
        return module.MECHANISM
    if hasattr(module, "build"):
        return module.build()

    import inspect

    for _, obj in vars(module).items():
        if inspect.isclass(obj) and hasattr(obj, "score") and obj.__module__ == module.__name__:
            try:
                return obj()
            except TypeError:
                continue
    raise AttributeError(
        f"{path} exposes no MECHANISM, no build(), and no instantiable class with .score()"
    )
