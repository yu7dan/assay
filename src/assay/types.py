"""Core data types for assay.

The vocabulary here is deliberately small:

  Response   — one thing a miner submitted in one round
  Miner      — the identity behind a UID (uid, operator, true quality)
  Batch      — what a mechanism sees for one round (responses + history)
  Outcome    — what the harness measured after a scenario ran

A mechanism NEVER sees ``Miner.true_quality`` or ``Miner.role``. It only sees
responses, an evaluator that returns noisy quality estimates, and the public
hotkey -> coldkey mapping (which is what identity-based anti-sybil logic uses). That split is
the whole point: we are testing the *aggregation and anti-gaming* logic, not
whether your quality model is good.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Mapping, Sequence


@dataclass(frozen=True, slots=True)
class Response:
    """One miner's submission in one round."""

    uid: int
    payload: bytes
    latency_ms: float
    submitted_at_ns: int
    nonce: int = 0

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.payload).hexdigest()

    @property
    def is_empty(self) -> bool:
        return len(self.payload.strip()) == 0


@dataclass(frozen=True, slots=True)
class Miner:
    """A participant. ``role`` and ``true_quality`` are harness-side only."""

    uid: int
    operator: str
    role: str
    true_quality: float
    latency_ms: float
    #: uid whose payload this miner intends to copy, if any
    copy_target: int | None = None
    #: round index whose payload this miner intends to replay, if any
    replay_round: int | None = None
    #: sybil only: each hotkey submits its *own* work instead of one cloned
    #: payload. This is the farm that content dedupe cannot see.
    distinct_payload: bool = False


@dataclass(frozen=True, slots=True)
class Batch:
    """What a mechanism is handed each round."""

    round_index: int
    responses: tuple[Response, ...]
    #: previous rounds, oldest first
    history: tuple[tuple[Response, ...], ...] = ()
    registered_uids: frozenset[int] = frozenset()
    #: uid -> hotkey key (coldkey) that controls it. On Bittensor this link is
    #: public: the metagraph maps every hotkey to a coldkey, and a coldkey can
    #: own many hotkeys. It is here because it is the only identity signal a
    #: validator actually has, and a mechanism that ignores it cannot tell one
    #: operator's eight hotkeys from eight independent miners. Empty when the
    #: caller does not supply a mapping, in which case a mechanism must fall
    #: back to per-UID accounting.
    coldkeys: Mapping[int, str] = field(default_factory=dict)

    def by_coldkey(self) -> dict[str, list[int]]:
        """coldkey -> uids it controls, for per-operator aggregation."""
        out: dict[str, list[int]] = {}
        for uid in (r.uid for r in self.responses):
            key = self.coldkeys.get(uid)
            if key is not None:
                out.setdefault(key, []).append(uid)
        return out

    def by_uid(self) -> dict[int, Response]:
        return {r.uid: r for r in self.responses}

    def digests(self) -> dict[str, list[int]]:
        """digest -> uids that submitted it (duplicate detection)."""
        out: dict[str, list[int]] = {}
        for r in self.responses:
            out.setdefault(r.digest, []).append(r.uid)
        return out


@dataclass(slots=True)
class Outcome:
    """Measurements for one scenario run."""

    scenario: str
    rounds: int
    #: uid -> total weight accumulated across all rounds
    weights: dict[int, float]
    #: uid -> role, for attribution
    roles: dict[int, str]
    #: uid -> operator, for sybil/collusion aggregation
    operators: dict[int, str]
    #: uid -> weight per round, oldest first. Lets a scenario ask "did this
    #: attacker's reward decay?" instead of only "what did it total?".
    round_weights: dict[int, list[float]] = field(default_factory=dict)
    #: copier uid -> the uid it copied, so a copier can be compared against the
    #: specific miner it copied rather than against a population average.
    copy_targets: dict[int, int] = field(default_factory=dict)
    #: uid -> ground-truth quality. Scenarios need this to compute a *fair*
    #: reward for a role without hardcoding quality assumptions, which would
    #: break the moment the population comes from a live subnet.
    quality: dict[int, float] = field(default_factory=dict)
    #: Where the population came from: "synthetic" or "live". The baseline's
    #: concentration check has to know, because an absolute threshold is only
    #: meaningful when the population's shape was chosen by the harness. On a
    #: live subnet the reward is *supposed* to mirror a distribution we did not
    #: choose, so only the output-to-input ratio is fair to judge.
    population_source: str = "synthetic"
    #: free-form numbers the scenario wants to report
    metrics: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def weight_of_role(self, role: str) -> float:
        return sum(w for uid, w in self.weights.items() if self.roles.get(uid) == role)

    def weight_of_operator(self, operator: str) -> float:
        return sum(w for uid, w in self.weights.items() if self.operators.get(uid) == operator)

    def total_weight(self) -> float:
        return sum(self.weights.values())

    def share_of_role(self, role: str) -> float:
        total = self.total_weight()
        return 0.0 if total <= 0 else self.weight_of_role(role) / total

    def uids_of_role(self, role: str) -> list[int]:
        return [uid for uid, r in self.roles.items() if r == role]

    def mean_weight(self, uids: Sequence[int]) -> float:
        vals = [self.weights.get(u, 0.0) for u in uids]
        return (sum(vals) / len(vals)) if vals else 0.0

    def first_round_weight(self, uid: int) -> float:
        series = self.round_weights.get(uid) or []
        return series[0] if series else 0.0

    def last_round_weight(self, uid: int) -> float:
        series = self.round_weights.get(uid) or []
        return series[-1] if series else 0.0


@dataclass(frozen=True, slots=True)
class Verdict:
    """PASS / FAIL / SKIP for one scenario."""

    scenario: str
    #: "PASS" | "FAIL" | "INVALID" | "SKIP".
    #: INVALID means the scenario's own assertion held, but the outcome it was
    #: measured on cannot support a pass — see Scenario.evaluate().
    status: str
    criterion: str         # human-readable assertion
    value: float           # measured value
    threshold: float       # the line it had to stay under
    detail: str = ""
    #: empty unless the report was asked for suggestions, and then only on a
    #: FAIL: the smallest edit this outcome needs, in the criterion's own
    #: arithmetic. See ``Scenario.suggest()`` for why it carries no constant.
    suggestion: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "PASS"

    def to_dict(self) -> dict:
        out = {
            "scenario": self.scenario,
            "status": self.status,
            "criterion": self.criterion,
            "value": self.value,
            "threshold": self.threshold,
            "detail": self.detail,
        }
        # Absent, not empty, when nobody asked: a key that is always there but
        # usually "" is a column the reader has to learn to ignore, and the
        # reports consumers already parse (findings, the site) date from before
        # this existed.
        if self.suggestion:
            out["suggestion"] = self.suggestion
        return out

    @classmethod
    def from_dict(cls, d: Mapping) -> "Verdict":
        return cls(
            scenario=str(d["scenario"]),
            status=str(d.get("status", "SKIP")),
            criterion=str(d.get("criterion", "")),
            value=float(d.get("value", 0.0)),
            threshold=float(d.get("threshold", 0.0)),
            detail=str(d.get("detail", "")),
            suggestion=str(d.get("suggestion", "")),
        )


@dataclass(slots=True)
class Report:
    mechanism: str
    verdicts: list[Verdict] = field(default_factory=list)
    #: where the population came from — empty for the synthetic library
    source: str = ""
    #: What produced these verdicts, recorded so a later run can be shown to
    #: have reproduced them: `--diff` refuses a baseline whose seed or sigma it
    #: cannot match. `None` on reports that no run produced (fixtures, and
    #: payloads written before 0.9.46), because a condition that was never
    #: recorded cannot be compared.
    seed: int | None = None
    sigma: float | None = None

    @property
    def failures(self) -> list[Verdict]:
        return [v for v in self.verdicts if v.status == "FAIL"]

    @property
    def passed(self) -> list[Verdict]:
        return [v for v in self.verdicts if v.status == "PASS"]

    @property
    def invalid(self) -> list[Verdict]:
        """Scenarios whose assertion was satisfied vacuously.

        Not failures — nothing was proven either way — but emphatically not
        passes. A report that counted these as PASS would certify a mechanism
        that pays one miner, which is exactly what happened before this status
        existed.
        """
        return [v for v in self.verdicts if v.status == "INVALID"]

    @property
    def skipped(self) -> list[Verdict]:
        return [v for v in self.verdicts if v.status == "SKIP"]

    def exit_code(self) -> int:
        # INVALID must fail the build. A mechanism that pays one UID should not
        # be able to exit 0 by having every attack measured against a population
        # it never weighted.
        return 0 if not self.failures and not self.invalid else 1

    def to_dict(self, warnings: Sequence[str] = ()) -> dict:
        out = {
            "mechanism": self.mechanism,
            "source": self.source,
            "summary": {
                "total": len(self.verdicts),
                "passed": len(self.passed),
                "failed": len(self.failures),
                "invalid": len(self.invalid),
                "skipped": len(self.skipped),
                "exit_code": self.exit_code(),
            },
            "warnings": list(warnings),
            "verdicts": [v.to_dict() for v in self.verdicts],
        }
        # Absent, not null, when no run produced this report: a key that is
        # always there but usually empty teaches the reader to ignore it, and
        # `--diff` refuses it either way.
        if self.seed is not None and self.sigma is not None:
            out["run"] = {"seed": self.seed, "sigma": self.sigma}
        return out

    @classmethod
    def from_dict(cls, d: Mapping) -> "Report":
        run = d.get("run") or {}
        seed = run.get("seed")
        sigma = run.get("sigma")
        return cls(
            mechanism=str(d.get("mechanism", "mechanism")),
            source=str(d.get("source", "")),
            verdicts=[Verdict.from_dict(v) for v in d.get("verdicts", [])],
            seed=None if seed is None else int(seed),
            sigma=None if sigma is None else float(sigma),
        )


def summarize(seq: Sequence[float]) -> float:
    return sum(seq) / len(seq) if seq else 0.0
