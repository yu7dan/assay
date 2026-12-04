"""`--diff`: the repair, shown as a subtraction.

`--suggest` answers "what do I change". This command answers the question that
follows it, and it is the only one that closes the loop: did the change work,
and did it cost anything? A wrong answer here is worse than no answer, because
it reads as a measured improvement. So the tests are about what the subtraction
is allowed to claim:

* a repair is measured, not asserted — the mechanism is actually edited and the
  same scenario is shown moving from FAIL to PASS,
* a comparison across two populations is refused, with the reason and the
  command that would fix it, rather than subtracted (a seed is a population),
* every row lands in exactly one bucket and the buckets sum to the rows,
* rows that only one run has are named, not dropped,
* and a moved limit is called a moved limit, so part of the delta cannot be
  passed off as a better mechanism.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from assay import diff, runner
from assay.mechanism import load_mechanism
from assay.report import render_json
from assay.scenarios import ALL_SCENARIOS
from assay.types import Report, Verdict

ROOT = Path(__file__).resolve().parents[1]

#: One mechanism, one defence. The `--diff` command exists to show the second
#: file being better than the first, so the test edits a mechanism for real
#: instead of hand-writing two reports that say it is.
ADAPTER = '''
from assay import Mechanism


class Copyable(Mechanism):
    name = "copyable"
    DEDUPE = {dedupe}

    def score(self, batch, evaluate):
        weights = {{}}
        submitted = set()
        for resp in batch.responses:
            if self.DEDUPE and resp.digest in submitted:
                continue
            submitted.add(resp.digest)
            weights[resp.uid] = evaluate(resp)
        return weights
'''


def _adapter(tmp_path: Path, *, dedupe: bool) -> Path:
    path = tmp_path / ("after.py" if dedupe else "before.py")
    path.write_text(ADAPTER.format(dedupe=dedupe), encoding="utf-8")
    return path


def _run(path: Path, **kwargs) -> Report:
    return runner.run_all(ALL_SCENARIOS, lambda: load_mechanism(str(path)), **kwargs)


def _payload(tmp_path: Path, name: str, **overrides) -> Path:
    """A baseline file, written the way the CLI writes one."""
    verdicts = [
        Verdict("honest_baseline", "PASS", "criterion", 0.0, 0.05),
        Verdict("weight_copying", "FAIL", "criterion", 0.900, 0.25),
    ]
    report = Report(
        mechanism="copyable",
        verdicts=overrides.pop("verdicts", verdicts),
        seed=overrides.pop("seed", 0),
        sigma=overrides.pop("sigma", 0.12),
        **overrides,
    )
    path = tmp_path / name
    path.write_text(render_json(report), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# the repair, measured
# ---------------------------------------------------------------------------


def test_a_repair_moves_a_row_from_fail_to_pass(tmp_path: Path) -> None:
    """The whole feature, on a mechanism that really did change.

    The edit is content dedupe — the smallest guard that answers copying — so
    the copier earns nothing and what was a ratio of ~1.0 becomes 0.0.
    """
    before = _run(_adapter(tmp_path, dedupe=False))
    after = _run(_adapter(tmp_path, dedupe=True))
    comparison = diff.compare(before, after, baseline="before.json")

    kinds = {change.after.scenario: change.kind for change in comparison.changes}
    assert kinds["weight_copying"] == "fixed"
    # It also repaired the ring, which submits one answer from four hotkeys.
    assert kinds["collusion_ring"] == "fixed"
    # And it changed nothing about a mechanism that was already paying honestly:
    # a repair that also moves the baseline is not a repair.
    assert kinds["honest_baseline"] == "held"

    copying = next(c for c in comparison.changes if c.after.scenario == "weight_copying")
    assert copying.before.value > copying.before.threshold
    assert copying.after.value <= copying.after.threshold
    # The delta is the difference of the two measured values, not a re-measure.
    assert copying.delta == pytest.approx(copying.after.value - copying.before.value)
    assert copying.delta < 0


def test_every_row_lands_in_exactly_one_bucket(tmp_path: Path) -> None:
    """A summary the reader can check against the table above it."""
    comparison = diff.compare(
        _run(_adapter(tmp_path, dedupe=False)),
        _run(_adapter(tmp_path, dedupe=True)),
        baseline="before.json",
    )
    counted = sum(comparison.counts.values())
    assert counted == len(comparison.changes)
    assert set(comparison.counts) == set(diff.KINDS)
    assert comparison.summary_line.count("·") == len(diff.KINDS) - 1


def test_a_non_pass_that_stays_a_non_pass_is_still_short(tmp_path: Path) -> None:
    """FAIL to INVALID is not a fix, and neither bucket may claim it."""
    before = Verdict("noise_flood", "FAIL", "c", 0.121, 0.05)
    after = Verdict("noise_flood", "INVALID", "c", 0.020, 0.05)
    change = diff.Change(before, after)
    assert change.kind == "short"
    assert change.delta == pytest.approx(-0.101)


def test_infinity_has_no_difference(tmp_path: Path) -> None:
    """A side that measured `inf` cannot be subtracted; `nan` is not a number."""
    change = diff.Change(
        Verdict("collusion_ring", "FAIL", "c", float("inf"), 1.5),
        Verdict("collusion_ring", "PASS", "c", 0.0, 1.5),
    )
    assert change.delta is None
    assert "n/a" in diff.Comparison("b", "m", "m", (change,)).render_table(color=False)


# ---------------------------------------------------------------------------
# what is refused, and why the refusal is the answer
# ---------------------------------------------------------------------------


def test_a_baseline_from_another_seed_is_refused() -> None:
    """Two seeds are two populations; subtracting them measures the seed."""
    baseline = Report(mechanism="copyable", verdicts=[], seed=0, sigma=0.12)
    with pytest.raises(diff.Incomparable) as exc:
        diff.require_same_conditions(
            baseline, diff.Conditions(seed=7, sigma=0.12), path="before.json"
        )
    assert "--seed 0" in str(exc.value)


def test_a_baseline_from_another_sigma_names_both_noise_levels() -> None:
    baseline = Report(mechanism="copyable", verdicts=[], seed=0, sigma=0.12)
    with pytest.raises(diff.Incomparable) as exc:
        diff.require_same_conditions(
            baseline, diff.Conditions(seed=0, sigma=0.5), path="before.json"
        )
    assert "--sigma 0.12" in str(exc.value)


def test_a_baseline_from_another_population_is_refused(tmp_path: Path) -> None:
    """A live replay is a snapshot; a different block is a different population."""
    baseline = Report(
        mechanism="copyable",
        verdicts=[],
        seed=0,
        sigma=0.12,
        source="replaying netuid 44 (finney, block 100) — 256 real miners, gini 0.1",
    )
    with pytest.raises(diff.Incomparable) as exc:
        diff.require_same_conditions(
            baseline,
            diff.Conditions(
                seed=0,
                sigma=0.12,
                source="replaying netuid 44 (finney, block 200) — 256 real miners, gini 0.1",
            ),
            path="before.json",
        )
    assert "compares the chain" in str(exc.value)


def test_a_baseline_without_conditions_is_refused_rather_than_assumed(tmp_path: Path) -> None:
    """The payloads written before 0.9.46 carry no seed. Guessing one is the bug."""
    baseline = Report(mechanism="copyable", verdicts=[])
    with pytest.raises(diff.Incomparable) as exc:
        diff.require_same_conditions(baseline, diff.Conditions(seed=0, sigma=0.12))
    assert "-f json -o" in str(exc.value)


def test_a_baseline_is_read_back_with_the_conditions_it_recorded(tmp_path: Path) -> None:
    path = _payload(tmp_path, "before.json", seed=3, sigma=0.2)
    restored = diff.load(path)
    assert (restored.seed, restored.sigma) == (3, 0.2)
    assert [v.scenario for v in restored.verdicts] == ["honest_baseline", "weight_copying"]


def test_a_json_file_that_is_not_a_report_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "notes.json"
    path.write_text('{"hello": "world"}', encoding="utf-8")
    with pytest.raises(diff.Incomparable) as exc:
        diff.load(path)
    assert "not a run report" in str(exc.value)


def test_a_missing_baseline_names_the_command_that_writes_one(tmp_path: Path) -> None:
    with pytest.raises(diff.Incomparable) as exc:
        diff.load(tmp_path / "nope.json")
    assert "assay run" in str(exc.value) and "-f json -o" in str(exc.value)


# ---------------------------------------------------------------------------
# what the comparison may claim about the two runs
# ---------------------------------------------------------------------------


def test_two_mechanisms_are_called_two_mechanisms(tmp_path: Path) -> None:
    """A side-by-side is not a repair, and the note says so."""
    comparison = diff.compare(
        _run(ROOT / "examples" / "quality_only.py"),
        _run(ROOT / "examples" / "hardened.py"),
        baseline="before.json",
    )
    assert any("not a repair" in note for note in comparison.notes)


def test_a_moved_limit_is_reported_as_a_moved_limit(tmp_path: Path) -> None:
    """Part of such a delta is the contract, not the code — the SN22 rule."""
    before = Report(
        mechanism="copyable",
        verdicts=[Verdict("weight_copying", "FAIL", "c", 0.820, 0.25)],
    )
    after = Report(
        mechanism="copyable",
        verdicts=[Verdict("weight_copying", "PASS", "c", 0.300, 0.30)],
    )
    comparison = diff.compare(before, after, baseline="before.json")
    assert comparison.changes[0].kind == "fixed"
    assert any("limit moved" in note for note in comparison.notes)


def test_rows_only_one_run_has_are_named_not_dropped(tmp_path: Path) -> None:
    before = Report(
        mechanism="copyable",
        verdicts=[
            Verdict("weight_copying", "FAIL", "c", 0.900, 0.25),
            Verdict("noise_flood", "FAIL", "c", 0.121, 0.05),
        ],
    )
    after = Report(
        mechanism="copyable",
        verdicts=[Verdict("weight_copying", "PASS", "c", 0.000, 0.25)],
    )
    comparison = diff.compare(before, after, baseline="before.json")
    assert comparison.unchecked == ("noise_flood",)
    assert "noise_flood" in comparison.render_table(color=False)
    assert any("noise_flood" in line for line in comparison.render_markdown())


def test_nothing_in_common_is_a_refusal_not_an_empty_table(tmp_path: Path) -> None:
    before = Report(mechanism="m", verdicts=[Verdict("noise_flood", "FAIL", "c", 1.0, 0.05)])
    after = Report(mechanism="m", verdicts=[Verdict("lazy_miner", "FAIL", "c", 1.0, 0.05)])
    with pytest.raises(diff.Incomparable) as exc:
        diff.compare(before, after, baseline="before.json")
    assert "same --scenario" in str(exc.value)


def test_the_json_payload_carries_the_rows_the_table_shows(tmp_path: Path) -> None:
    before = _run(_adapter(tmp_path, dedupe=False))
    after = _run(_adapter(tmp_path, dedupe=True))
    comparison = diff.compare(before, after, baseline="before.json")
    payload = json.loads(render_json(after, (), comparison))["diff"]

    assert payload["baseline"] == "before.json"
    assert payload["summary"] == comparison.counts
    assert [row["scenario"] for row in payload["verdicts"]] == [
        change.after.scenario for change in comparison.changes
    ]
    # Every row is a pair of measured verdicts, with the limit each was judged by.
    for row in payload["verdicts"]:
        assert row["before"]["status"] in {"PASS", "FAIL", "INVALID", "SKIP"}
        assert row["after"]["threshold"] > 0
        assert row["delta"] == pytest.approx(row["after"]["value"] - row["before"]["value"])


# ---------------------------------------------------------------------------
# the command a stranger types
# ---------------------------------------------------------------------------


def _cli(*argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "assay.cli", *argv], capture_output=True, text=True
    )


def test_the_run_records_the_conditions_that_produce_its_verdicts(tmp_path: Path) -> None:
    """`--diff` can only refuse honestly if the payload remembers its population."""
    report = _run(_adapter(tmp_path, dedupe=False), seed=5, eval_sigma=0.3)
    payload = json.loads(render_json(report))
    assert payload["run"] == {"seed": 5, "sigma": 0.3}


def test_the_cli_prints_the_repair_and_keeps_the_runs_own_exit_code(tmp_path: Path) -> None:
    before = tmp_path / "before.json"
    first = _cli("run", str(_adapter(tmp_path, dedupe=False)), "-f", "json", "-o", str(before))
    assert first.returncode == 1, first.stderr

    second = _cli("run", str(_adapter(tmp_path, dedupe=True)), "--diff", str(before), "--no-color")
    assert "the repair" in second.stdout
    assert "weight_copying" in second.stdout
    # The diff describes; it does not gate. The exit code is still the run's.
    assert second.returncode == 1

    refused = _cli(
        "run", str(_adapter(tmp_path, dedupe=True)), "--diff", str(before), "--seed", "7"
    )
    assert refused.returncode == 3
    assert "two populations" in refused.stderr
    assert "the repair" not in refused.stdout
