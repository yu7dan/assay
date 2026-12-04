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
            # public on chain: hotkey -> coldkey. The one identity signal a
            # validator legitimately has, so a mechanism may aggregate on it.
            coldkeys={m.uid: m.operator for m in population.miners},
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
        population_source="live" if population_builder is not None else "synthetic",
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


def _top_uid(row: dict[int, float]) -> int | None:
    if not row:
        return None
    return max(row.items(), key=lambda kv: kv[1])[0]


def run_consensus_scenario(
    scenario,
    mechanism_factory: Callable[[], Mechanism],
    *,
    seed: int = 0,
    eval_sigma: float = 0.12,
    population_builder: Callable[[str], "pop.Population"] | None = None,
) -> Outcome:
    """Run a validator-side scenario through stake-weighted consensus.

    Different from `run_scenario` in the way that matters: each validator gets
    its *own* mechanism instance and its own evaluator noise, exactly as
    independent operators running the same code would. Their submissions are
    then combined by stake using the formula verified in `fidelity`.

    Returns the aggregated distribution, plus the per-validator rows in
    ``metrics``-adjacent structures the scenario needs.
    """
    from . import consensus as cons

    rng = random.Random(seed)
    population = (
        population_builder(scenario.name) if population_builder else scenario.build(rng)
    )
    uids = [m.uid for m in population.miners]
    truth = population.truth()
    quality = population.truth()

    validators = list(scenario.validators())
    stakes = {v.uid: v.stake for v in validators}
    mechanisms = {v.uid: mechanism_factory() for v in validators}

    history: list[tuple] = []
    totals: dict[int, float] = {uid: 0.0 for uid in uids}
    per_round: dict[int, list[float]] = {uid: [] for uid in uids}
    churns: list[float] = []
    top1_disagreements = 0
    top1_compared = 0
    peak_shares: list[float] = []

    for round_index in range(scenario.rounds):
        responses = pop.build_responses(
            population,
            round_index,
            rng=random.Random(seed * 1000 + round_index),
            previous_rounds=tuple(history),
        )
        truth_by_digest: dict[str, float] = {}
        for resp, miner in zip(responses, population.miners):
            truth_by_digest.setdefault(resp.digest, miner.true_quality)

        batch = Batch(
            round_index=round_index,
            responses=responses,
            history=tuple(history),
            registered_uids=frozenset(uids),
            # public on chain: hotkey -> coldkey. The one identity signal a
            # validator legitimately has, so a mechanism may aggregate on it.
            coldkeys={m.uid: m.operator for m in population.miners},
        )

        # each validator evaluates independently, with its own noise
        own: dict[int, dict[int, float]] = {}
        for v in validators:
            if v.role == "copier":
                continue  # computed in the behaviour pass, from someone else's row
            evaluator = NoisyEvaluator(
                truth_by_digest,
                sigma=eval_sigma,
                seed=seed * 7919 + round_index * 31 + v.uid,
            )
            raw = mechanisms[v.uid].score(batch, evaluator)
            own[v.uid] = clamp_weights(raw, uids)

        submitted: dict[int, dict[int, float]] = {}
        for v in validators:
            submitted[v.uid] = cons.apply_behaviour(
                v,
                own_weights=own.get(v.uid, {}),
                rows=submitted,  # copiers see whoever submitted before them
                miners=uids,
            )

        aggregated = cons.aggregate(submitted, stakes)
        for uid in uids:
            value = aggregated.get(uid, 0.0)
            totals[uid] = totals.get(uid, 0.0) + value
            per_round[uid].append(value)

        if aggregated:
            peak_shares.append(max(aggregated.values()) / max(1e-12, sum(aggregated.values())))

        # agreement between two honest validators this round, when there are two
        honest_rows = [own[v.uid] for v in validators if v.role == "honest" and v.uid in own]
        if len(honest_rows) >= 2:
            churns.append(cons.consensus_churn(honest_rows[0], honest_rows[1]))
            top1_compared += 1
            if _top_uid(honest_rows[0]) != _top_uid(honest_rows[1]):
                top1_disagreements += 1

        history.append(responses)

    rounds = max(1, scenario.rounds)
    return Outcome(
        scenario=scenario.name,
        rounds=scenario.rounds,
        weights={uid: value / rounds for uid, value in totals.items()},
        roles=population.roles(),
        operators=population.operators(),
        round_weights=per_round,
        copy_targets={
            m.uid: m.copy_target for m in population.miners if m.copy_target is not None
        },
        quality=quality,
        metrics={
            "churn": sum(churns) / len(churns) if churns else 0.0,
            # "do two honest validators agree who is best?" — the only question
            # that matters on a winner-takes-all subnet, and a sharper signal
            # than churn because TVD gets diluted across many miners
            "top1_disagreement": (
                top1_disagreements / top1_compared if top1_compared else 0.0
            ),
            # concentration must be a per-round maximum: averaging a
            # winner-takes-all mechanism over rounds halves it and hides it
            "peak_share": max(peak_shares) if peak_shares else 0.0,
            "validator_count": float(len(validators)),
            "largest_stake_share": cons.largest_stake_share(validators),
            "honest_stake_share": sum(
                v.stake for v in validators if v.role == "honest"
            )
            / max(1e-12, cons.total_stake(validators)),
        },
    )


def run_all(
    scenario_classes: Iterable[type[Scenario]],
    mechanism_factory: Callable[[], Mechanism],
    *,
    seed: int = 0,
    eval_sigma: float = 0.12,
    on_scenario: Callable[[Scenario, Verdict], None] | None = None,
    population_builder: Callable[[str], "pop.Population"] | None = None,
    suggest: bool = False,
) -> Report:
    """Run every scenario with a fresh mechanism each time (no state leakage).

    ``suggest`` asks each failing scenario for the smallest edit its criterion
    implies. It is off by default because a suggestion is an addition to the
    report, not part of it: the range of ``-f json`` output that CI and the
    findings generator parse predates this field, and a PASS row has nothing to
    say here.
    """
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
        verdict = scenario.evaluate(outcome, suggest=suggest)
        verdicts.append(verdict)
        if on_scenario is not None:
            on_scenario(scenario, verdict)
    return Report(mechanism=mech_name, verdicts=verdicts, seed=seed, sigma=eval_sigma)


def run_all_consensus(
    scenario_classes: Iterable,
    mechanism_factory: Callable[[], Mechanism],
    *,
    seed: int = 0,
    eval_sigma: float = 0.12,
    population_builder: Callable[[str], "pop.Population"] | None = None,
) -> Report:
    """Run every validator-side scenario with a fresh mechanism per validator."""
    verdicts: list[Verdict] = []
    mech_name = "mechanism"
    for cls in scenario_classes:
        scenario = cls()
        probe = mechanism_factory()
        mech_name = getattr(probe, "name", cls.__name__)
        outcome = run_consensus_scenario(
            scenario,
            mechanism_factory,
            seed=seed,
            eval_sigma=eval_sigma,
            population_builder=population_builder,
        )
        verdicts.append(scenario.evaluate(outcome))
    return Report(mechanism=mech_name, verdicts=verdicts, seed=seed, sigma=eval_sigma)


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
