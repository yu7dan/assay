"""The harness loop."""

from __future__ import annotations

import random
from typing import Callable, Iterable, Sequence

from . import population as pop
from .mechanism import Evaluator, Mechanism, NoisyEvaluator, clamp_weights
from .scenarios import Scenario
from .types import Batch, Outcome, Report, Verdict


def run_scenario(
    scenario: Scenario,
    mechanism: Mechanism,
    *,
    seed: int = 0,
    eval_sigma: float = 0.12,
    population_builder: Callable[[str], "pop.Population"] | None = None,
) -> Outcome:
    """Run one scenario against one mechanism instance and collect weights.

    ``population_builder`` overrides the scenario's synthetic population — this
    is how live-chain replay substitutes a real subnet's miner distribution
    while keeping the scenario's assertion. It receives the scenario name so it
    can decline to inject adversaries into ``honest_baseline``, where their
    presence would make the baseline meaningless.
    """
    rng = random.Random(seed)
    population = (
        population_builder(scenario.name) if population_builder else scenario.build(rng)
    )
    uids = [m.uid for m in population.miners]

    history: list[tuple] = []
    totals: dict[int, float] = {uid: 0.0 for uid in uids}
    per_round: dict[int, list[float]] = {uid: [] for uid in uids}

    for round_index in range(scenario.rounds):
        responses = pop.build_responses(
            population,
            round_index,
            rng=random.Random(seed * 1000 + round_index),
            previous_rounds=tuple(history),
        )
        # truth is a property of the *content*, so a copy inherits the original's
        # quality. First writer wins, which is what a validator observing payloads
        # would conclude.
        truth_by_digest: dict[str, float] = {}
        for resp, miner in zip(responses, population.miners):
            truth_by_digest.setdefault(resp.digest, miner.true_quality)

        evaluator: Evaluator = NoisyEvaluator(
            truth_by_digest, sigma=eval_sigma, seed=seed * 7919 + round_index
        )
        batch = Batch(
            round_index=round_index,
            responses=responses,
            history=tuple(history),
            registered_uids=frozenset(uids),
        )
        raw = mechanism.score(batch, evaluator)
        normalized = clamp_weights(raw, uids)
        for uid, w in normalized.items():
            totals[uid] = totals.get(uid, 0.0) + w
        for uid in uids:
            per_round[uid].append(normalized.get(uid, 0.0))
        history.append(responses)

    return Outcome(
        scenario=scenario.name,
        rounds=scenario.rounds,
        weights=totals,
        roles=population.roles(),
        operators=population.operators(),
        round_weights=per_round,
        copy_targets={
            m.uid: m.copy_target
            for m in population.miners
            if m.copy_target is not None
        },
        quality=population.truth(),
    )


def run_all(
    scenario_classes: Iterable[type[Scenario]],
    mechanism_factory: Callable[[], Mechanism],
    *,
    seed: int = 0,
    eval_sigma: float = 0.12,
    on_scenario: Callable[[Scenario, Verdict], None] | None = None,
    population_builder: Callable[[str], "pop.Population"] | None = None,
) -> Report:
    """Run every scenario with a fresh mechanism each time (no state leakage)."""
    verdicts: list[Verdict] = []
    mech_name = "mechanism"
    for cls in scenario_classes:
        mechanism = mechanism_factory()
        mech_name = getattr(mechanism, "name", cls.__name__)
        scenario = cls()
        outcome = run_scenario(
            scenario,
            mechanism,
            seed=seed,
            eval_sigma=eval_sigma,
            population_builder=population_builder,
        )  # noqa: E501
        verdict = scenario.evaluate(outcome)
        verdicts.append(verdict)
        if on_scenario is not None:
            on_scenario(scenario, verdict)
    return Report(mechanism=mech_name, verdicts=verdicts)


def sanity_check(report: Report) -> list[str]:
    """Warnings that change how the rest of the report should be read."""
    warnings: list[str] = []
    baseline = next((v for v in report.verdicts if v.scenario == "honest_baseline"), None)
    if baseline is not None and baseline.status == "FAIL":
        warnings.append(
            "honest_baseline failed: this mechanism does not pay honest miners correctly, "
            "so any PASS below is vacuous. Fix the baseline before trusting the attack results."
        )
    if not report.verdicts:
        warnings.append("no scenarios ran")
    return warnings


def ordered_scenarios(names: Sequence[str] | None, all_classes: Sequence[type[Scenario]]) -> list[type[Scenario]]:
    """Select and order scenarios. ``honest_baseline`` is always first."""
    by_name = {cls().name: cls for cls in all_classes}
    if not names:
        return list(all_classes)
    chosen: list[type[Scenario]] = []
    for n in names:
        n = n.strip()
        if n not in by_name:
            raise KeyError(f"unknown scenario {n!r}; known: {', '.join(sorted(by_name))}")
        chosen.append(by_name[n])
    base = by_name.get("honest_baseline")
    if base is not None and base not in chosen:
        chosen.insert(0, base)
    return chosen
