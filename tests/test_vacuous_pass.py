"""The suite must not certify a mechanism that pays almost nobody.

WHAT HAPPENED
-------------

`assay run examples/winner_take_all.py` printed:

    PASS  honest_baseline     0.000
    PASS  lazy_miner          0.000
    PASS  weight_copying      0.000
    PASS  collusion_ring      0.000
    PASS  sybil_farm          0.000
    PASS  stale_replay        0.000
    PASS  noise_flood         0.000

    all scenarios held.

A mechanism that hands the entire reward to one miner passed every adversarial
scenario. The cause was not a scoring bug in any single scenario — it was that
each scenario measured only **its own role's share**, and that share was zero:

  - lazy_miner      asserts "lazy share <= 0.05"     -> lazy share was 0.000
  - noise_flood     asserts "noise share <= 0.05"    -> noise share was 0.000
  - weight_copying  asserts "copier ratio <= 0.25"   -> ratio was 0.000

"Adversary earned nothing" and "almost nobody earned anything" were treated as
the same fact. They are not. The first is a defence; the second is the defect an
adversary would exploit, and the harness was reading it as a pass.

WHY THE EXISTING TESTS MISSED IT
--------------------------------

`test_validator_scenarios.py` asserted that winner_take_all fails the
*validator-side* concentration gate, and it does. Nothing asserted what it does
against the seven *miner-side* scenarios, and CI's known-bad list contained only
`naive_flat` and `quality_only`. The one mechanism the suite was blind to was
the one already in the repository.

WHAT WAS ADDED
--------------

1. `Scenario.evaluate()` now returns `INVALID` when a scenario's own assertion
   holds but the outcome cannot support a pass — either too few UIDs received
   weight, or one UID holds most of it.

2. `honest_baseline` gained a concentration check. It was previously the only
   scenario whose population is entirely honest, and it asserted only
   `honest share >= 0.95`, which is 1.000 by construction when every miner is
   honest. It now also checks that the reward is actually spread.

3. `Report.invalid` exists, and `exit_code()` fails on INVALID — otherwise CI
   would go green on a report full of them.

THE MISTAKE MADE WHILE FIXING IT
--------------------------------

The first version of the concentration check used an absolute threshold, and it
broke the live-replay test: a fixture whose real incentive is deliberately
skewed (`0.50 / 0.25 / 0.125 / ...`) produced a faithful, concentrated reward,
and the check called that a failure. The check had confused "the subnet is
concentrated" with "the mechanism concentrates". The threshold now applies only
to synthetic populations, where the harness chose the shape; live populations
are judged on how much *more* concentrated the output is than the input.
"""

from __future__ import annotations

import pytest

from assay import runner
from assay.mechanism import load_mechanism
from assay.scenarios import ALL_SCENARIOS, HonestBaseline, _concentration_ratio
from assay.types import Outcome, Verdict


def _run(name: str, scenario_classes=ALL_SCENARIOS):
    path = f"examples/{name}.py"
    return runner.run_all(scenario_classes, lambda: load_mechanism(path))


# ---------------------------------------------------------------------------
# the regression itself
# ---------------------------------------------------------------------------


def test_winner_take_all_does_not_pass_the_miner_side_suite():
    """The exact command that printed 'all scenarios held' must now fail."""
    rep = _run("winner_take_all")
    assert rep.exit_code() == 1
    assert rep.failures, "winner_take_all must break something"


def test_winner_take_all_is_caught_by_the_baseline():
    rep = _run("winner_take_all", [HonestBaseline])
    [verdict] = rep.verdicts
    assert verdict.status == "FAIL"
    assert "effective suppliers" in verdict.detail


def test_hardened_still_passes_the_full_suite():
    """The fix must not make the suite reject a healthy mechanism."""
    rep = _run("hardened")
    assert rep.failures == []
    assert rep.invalid == []
    assert rep.exit_code() == 0


def test_no_scenario_reports_zero_measured_value_as_a_pass_for_winner_take_all():
    """Every scenario's value was 0.000. None of them may be a PASS now."""
    rep = _run("winner_take_all")
    zero_passes = [v for v in rep.passed if abs(v.value) < 1e-9]
    assert zero_passes == [], (
        "a scenario measured 0.000 and called it a pass: "
        f"{[v.scenario for v in zero_passes]}"
    )


# ---------------------------------------------------------------------------
# INVALID as a status
# ---------------------------------------------------------------------------


def _outcome(weights, roles=None, source="synthetic", quality=None):
    roles = roles or {uid: "honest" for uid in weights}
    return Outcome(
        scenario="probe",
        rounds=1,
        weights=weights,
        roles=roles,
        operators={uid: f"op{uid}" for uid in weights},
        quality=quality if quality is not None else {uid: 1.0 for uid in weights},
        population_source=source,
    )


class _AlwaysPass:
    """A scenario whose assertion cannot fail, to isolate the invariant."""

    name = "probe"
    criterion = "always true"
    threshold = 10.0

    def measure(self, outcome):
        return 0.0, "measured zero"

    # borrow the real evaluate
    evaluate = ALL_SCENARIOS[0].evaluate


def test_one_winner_among_many_is_invalid_not_pass():
    scenario = _AlwaysPass()
    scenario.name = "probe"
    verdict = scenario.evaluate(_outcome({1: 1.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0}))
    assert verdict.status == "INVALID"
    assert "excluded along with everyone else" in verdict.detail


def test_a_healthy_spread_is_a_pass():
    scenario = _AlwaysPass()
    verdict = scenario.evaluate(
        _outcome({1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 1.0})
    )
    assert verdict.status == "PASS"


def test_dominant_single_uid_is_invalid():
    scenario = _AlwaysPass()
    verdict = scenario.evaluate(_outcome({1: 9.0, 2: 0.02, 3: 0.02, 4: 0.02}))
    assert verdict.status == "INVALID"
    assert "capture" in verdict.detail


def test_zero_total_weight_is_invalid():
    scenario = _AlwaysPass()
    verdict = scenario.evaluate(_outcome({1: 0.0, 2: 0.0}))
    assert verdict.status == "INVALID"
    assert "no weights at all" in verdict.detail


def test_invalid_fails_the_exit_code():
    from assay.types import Report

    rep = Report(
        mechanism="m",
        verdicts=[
            Verdict("a", "PASS", "c", 0.0, 0.05),
            Verdict("b", "INVALID", "c", 0.0, 0.05),
        ],
    )
    assert rep.exit_code() == 1, "an INVALID report must not exit 0"
    assert len(rep.invalid) == 1
    assert len(rep.passed) == 1


def test_invalid_is_counted_separately_in_json():
    from assay.types import Report

    rep = Report(
        mechanism="m",
        verdicts=[
            Verdict("a", "PASS", "c", 0.0, 0.05),
            Verdict("b", "INVALID", "c", 0.0, 0.05),
            Verdict("c", "FAIL", "c", 1.0, 0.05),
        ],
    )
    summary = rep.to_dict()["summary"]
    assert summary["passed"] == 1
    assert summary["invalid"] == 1
    assert summary["failed"] == 1
    assert summary["exit_code"] == 1


# ---------------------------------------------------------------------------
# live populations are judged differently, and that is deliberate
# ---------------------------------------------------------------------------


def test_absolute_threshold_does_not_apply_to_live_populations():
    """A faithful mechanism on a genuinely skewed subnet is not capturing.

    This is the regression from the first fix attempt: a live fixture with
    0.50 / 0.25 / 0.125 / ... produced a concentrated reward and was wrongly
    failed for it.
    """
    scenario = _AlwaysPass()
    skewed = _outcome(
        {1: 0.50, 2: 0.25, 3: 0.125, 4: 0.0625, 5: 0.03125},
        source="live",
        quality={1: 0.50, 2: 0.25, 3: 0.125, 4: 0.0625, 5: 0.03125},
    )
    verdict = scenario.evaluate(skewed)
    assert verdict.status == "PASS", verdict.detail


def test_live_capture_is_still_caught_by_the_relative_check():
    """On live data, concentrating far beyond the input is still a failure."""
    quality = {1: 0.5, 2: 0.25, 3: 0.125, 4: 0.0625, 5: 0.0625}
    outcome = _outcome(
        {1: 1.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0},
        source="live",
        quality=quality,
    )
    scenario = HonestBaseline()
    verdict = scenario.evaluate(outcome)
    # the absolute top-share check does not run on live data, so this is caught
    # by the relative one — and must be caught by something
    assert verdict.status == "FAIL"


def test_concentration_ratio_is_one_for_a_faithful_mechanism():
    outcome = _outcome(
        {1: 0.5, 2: 0.25, 3: 0.125, 4: 0.125},
        source="live",
        quality={1: 0.5, 2: 0.25, 3: 0.125, 4: 0.125},
    )
    assert _concentration_ratio(outcome) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# the invariant must not be bypassable
# ---------------------------------------------------------------------------


def test_every_bad_mechanism_in_the_repo_is_caught():
    """naive_flat, quality_only and winner_take_all must all fail, for any reason."""
    for name in ("naive_flat", "quality_only", "winner_take_all"):
        rep = _run(name)
        assert rep.exit_code() == 1, f"{name} was not caught"


def test_every_good_mechanism_in_the_repo_passes():
    for name in ("hardened",):
        rep = _run(name)
        assert rep.exit_code() == 0, f"{name} was wrongly rejected: " + str(
            [(v.scenario, v.status, v.detail) for v in rep.verdicts if v.status != "PASS"]
        )


def test_invalid_never_masquerades_as_pass_in_rendering():
    """The text report must show INVALID, not silently drop it."""
    from assay.report import render_markdown, render_table

    rep = _run("winner_take_all")
    text = render_table(rep, color=False) + render_markdown(rep)
    assert "INVALID" in text or "✗" in text or "broke" in text.lower()
    assert "all scenarios held" not in text
