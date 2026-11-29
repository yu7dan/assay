"""Tests for `assay check` — scanning a repository and generating an adapter.

The feature's whole value is that it refuses to lie. A scanner that guesses
wrong and then reports "your mechanism fails seven of seven" is worse than no
scanner, because the number looks like a finding. So most of these tests are
about the refusal paths, not the happy path.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from assay import check


def write(root: Path, rel: str, body: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------


def test_finds_a_plain_reward_function(tmp_path):
    write(tmp_path, "validator/reward.py", """
        def reward(query: int, response: int) -> float:
            return 1.0 if response == query * 2 else 0
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "reward"


def test_ignores_private_functions(tmp_path):
    write(tmp_path, "reward.py", """
        def _helper(x) -> float:
            return 1.0
    """)
    assert check.discover(tmp_path).best is None


def test_ignores_test_directories(tmp_path):
    write(tmp_path, "tests/test_reward.py", """
        def reward(query, response) -> float:
            return 1.0
    """)
    assert check.discover(tmp_path).best is None


def test_bool_returning_function_is_penalised(tmp_path):
    """`should_set_weights() -> bool` was ranked joint-first on a real repo."""
    write(tmp_path, "validator.py", """
        def should_set_weights(self, uid) -> bool:
            return True
    """)
    write(tmp_path, "rewards/data.py", """
        def get_data_source_weight(source) -> float:
            return 0.5
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "get_data_source_weight"


def test_rewards_directory_is_a_strong_signal(tmp_path):
    write(tmp_path, "other/thing.py", """
        def compute_value(quality) -> float:
            return quality
    """)
    write(tmp_path, "rewards/thing.py", """
        def compute_value(quality) -> float:
            return quality
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.path.parts[0] == "rewards"


def test_wrapper_does_not_make_the_leader_ambiguous(tmp_path):
    """`get_rewards()` calls `reward()`; they are not rival answers."""
    write(tmp_path, "reward.py", """
        def reward(response) -> float:
            return 1.0

        def get_rewards(responses) -> float:
            return sum(reward(r) for r in responses)
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "reward"
    assert not found.ambiguous


def test_two_unrelated_close_candidates_are_ambiguous(tmp_path):
    write(tmp_path, "a/scoring.py", """
        def score_alpha(quality) -> float:
            return quality * 2
    """)
    write(tmp_path, "b/scoring.py", """
        def score_beta(quality) -> float:
            return quality * 3
    """)
    found = check.discover(tmp_path)
    assert found.candidates
    assert found.ambiguous


def test_method_owner_is_recorded(tmp_path):
    write(tmp_path, "rewards/calc.py", """
        class DataValueCalculator:
            def get_score(self, quality) -> float:
                return quality
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.owner == "DataValueCalculator"


def test_unparseable_file_is_recorded_not_fatal(tmp_path):
    write(tmp_path, "broken.py", "def reward(:\n")
    write(tmp_path, "reward.py", """
        def reward(response) -> float:
            return 1.0
    """)
    found = check.discover(tmp_path)
    assert found.unparseable
    assert found.best is not None


def test_empty_repository_produces_a_readable_report(tmp_path):
    text = check.render_discovery(check.discover(tmp_path), color=False)
    assert "No scoring function found" in text
    assert "orchestrator" in text  # explains where a mechanism might live instead


# ---------------------------------------------------------------------------
# generated adapters
# ---------------------------------------------------------------------------


def test_generated_adapter_calls_the_rule(tmp_path):
    write(tmp_path, "reward.py", """
        def reward(quality) -> float:
            return quality * 0.5
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")

    import importlib.util

    spec = importlib.util.spec_from_file_location("gen_ok", out)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    from assay.types import Batch, Response

    resp = Response(uid=3, payload=b"x", latency_ms=1.0, submitted_at_ns=0)
    batch = Batch(round_index=0, responses=(resp,), history=(), registered_uids=frozenset({3}))
    weights = module.MECHANISM.score(batch, lambda _r: 0.8)
    assert weights[3] == pytest.approx(0.4)


def test_self_check_flags_a_constant_rule(tmp_path):
    """A rule comparing two arguments gets the same value twice from the wrapper.

    That produces a constant, which is indistinguishable from "pays nobody".
    The guard must catch it rather than let the suite report a catastrophe.
    """
    write(tmp_path, "reward.py", """
        def reward(query, response) -> float:
            return 1.0 if response == query * 2 else 0
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason = check.run_self_check(out)
    assert reason is not None
    assert "single constant" in reason or "same value" in reason


def test_self_check_passes_a_usable_rule(tmp_path):
    write(tmp_path, "reward.py", """
        def reward(quality) -> float:
            return quality
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    assert check.run_self_check(out) is None


def test_self_check_reports_import_failure(tmp_path):
    write(tmp_path, "reward.py", """
        import not_a_real_module_xyz
        def reward(quality) -> float:
            return quality
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason = check.run_self_check(out)
    assert reason is not None
    assert "could not import" in reason


# ---------------------------------------------------------------------------
# ranking on the shapes real repositories actually have
#
# Each test below encodes a measurement made on a shallow clone, not a guess:
# the version of this heuristic that shipped in 0.6.1 picked the function named
# in the docstring of every one of them.
# ---------------------------------------------------------------------------


def test_formatter_is_not_mistaken_for_the_rule(tmp_path):
    """SN22 (desearch-ai/subnet-22): `format_score` beat `weights_from_shares`.

    `format_score(value: float) -> str` scored 12 of 8 on name, directory and
    argument type alone, and outranked the mechanism at rank 4.
    """
    write(tmp_path, "neurons/validators/scoring.py", """
        def format_score(value: float) -> str:
            return f"{value:.4f}"
    """)
    write(tmp_path, "neurons/validators/weights.py", """
        def weights_from_shares(shares: dict[int, float]) -> dict[int, float]:
            total = sum(shares.values())
            return {uid: share / total for uid, share in shares.items()}
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "weights_from_shares"


def test_mapping_built_by_hand_outranks_a_normaliser(tmp_path):
    """The loop form: `weights[uid] = ...` is how most subnets emit the answer."""
    write(tmp_path, "vali_objects/scoring/scoring.py", """
        def normalize_scores(scores: dict) -> dict:
            top = max(scores.values()) or 1.0
            return {k: v / top for k, v in scores.items()}
    """)
    write(tmp_path, "vali_objects/scoring/incentive.py", """
        def compute_incentive(asset_scores, miner_scores) -> dict:
            weights = {}
            for uid, value in miner_scores.items():
                weights[uid] = value * asset_scores.get(uid, 0.0)
            return weights
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "compute_incentive"


def test_rescaling_step_does_not_lead_the_ranking(tmp_path):
    """SN8 (taoshidev/proprietary-trading-network): `normalize_scores()` led.

    It rescales a mapping it was handed; the mechanism is the aggregation that
    builds that mapping from per-miner percentile ranks.
    """
    write(tmp_path, "vali_objects/scoring/scoring.py", """
        def normalize_scores(scores: dict[str, float]) -> dict[str, float]:
            total = sum(scores.values())
            return {miner: score / total for miner, score in scores.items()}

        def combine_scores(scoring_dict: dict) -> dict:
            combined = {}
            for asset_class, asset_scores in scoring_dict.items():
                per_miner = {}
                for config in asset_scores["metrics"].values():
                    for miner, rank in config["scores"]:
                        if miner not in per_miner:
                            per_miner[miner] = 0
                        per_miner[miner] += config["weight"] * rank
                for miner, penalty in asset_scores["penalties"].items():
                    if miner in per_miner:
                        per_miner[miner] *= penalty
                combined[asset_class] = per_miner
            return combined
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "combine_scores"


def test_print_only_helper_is_not_the_rule(tmp_path):
    write(tmp_path, "rewards/report.py", """
        def report_scores(scores) -> None:
            for uid, value in scores.items():
                print(uid, value)
    """)
    write(tmp_path, "rewards/reward.py", """
        def reward(quality) -> float:
            return quality
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "reward"


def test_assay_mechanism_is_recognised_not_wrapped(tmp_path):
    """`assay check examples/real` used to find nothing at all."""
    write(tmp_path, "my_rule.py", """
        from assay import Batch, Mechanism

        class MyRule(Mechanism):
            name = "mine"

            def score(self, batch, evaluate):
                return {r.uid: evaluate(r) for r in batch.responses}
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "score"
    assert found.best.assay_native
    assert found.best.owner == "MyRule"
    text = check.render_discovery(found, color=False)
    assert "Already 1 assay mechanism" in text
    assert "Ambiguous" not in text


def test_own_reference_mechanisms_are_found():
    """The three real-subnet adapters in this repo are mechanisms, not subnets."""
    root = Path(__file__).resolve().parents[1] / "examples" / "real"
    found = check.discover(root)
    assert len(found.native) == 3
    assert not found.ambiguous


def test_bittensor_logging_is_shimmed(tmp_path, monkeypatch):
    """bittensor v11 removed bt.logging; a subnet's rule must still be callable."""
    fake = tmp_path / "fakebt"
    fake.mkdir()
    (fake / "bittensor.py").write_text("VERSION = '11'\n", encoding="utf-8")
    write(tmp_path, "reward.py", """
        def reward(quality) -> float:
            import bittensor as bt
            bt.logging.info("scoring")
            return quality
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    # fakebt has no `logging`, so the shim is what makes this pass
    import subprocess
    import sys

    code = (
        f"import sys; sys.path.insert(0, {str(fake)!r})\n"
        "import importlib.util\n"
        f"spec = importlib.util.spec_from_file_location('g', {str(out)!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "print(m._self_check())\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert "AttributeError" not in proc.stdout
    assert "AttributeError" not in proc.stderr


# ---------------------------------------------------------------------------
# ranking lessons from real repositories
# ---------------------------------------------------------------------------


def test_vendored_template_does_not_outrank_the_real_rule(tmp_path):
    """PolarisCloudAI/polarisvalidator keeps the official template beside its own.

    Before the penalty, `template/validator/reward.py::reward()` won on filename
    and directory alone and the subnet's actual rule came fourth.
    """
    write(tmp_path, "template/validator/reward.py", """
        def reward(response) -> float:
            return 1.0
    """)
    write(tmp_path, "neurons/alpha_penalty.py", """
        def apply_penalties_to_scores(scores) -> dict:
            out = {}
            for uid, value in scores.items():
                out[uid] = value * 0.5
            return out
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "apply_penalties_to_scores"


def test_mapping_return_outranks_a_scalar_helper(tmp_path):
    """A reward is the aggregate that emits {uid: weight}, not one input to it."""
    write(tmp_path, "utils/gpu_specs.py", """
        def get_gpu_weight(specs) -> float:
            return 1.0
    """)
    write(tmp_path, "rewards/core.py", """
        def distribute(scores) -> dict[int, float]:
            out = {}
            for uid, value in scores.items():
                out[uid] = value
            return out
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "distribute"


def test_utils_helper_is_penalised_against_a_sibling(tmp_path):
    write(tmp_path, "utils/weight_utils.py", """
        def normalize_scores(scores) -> float:
            return sum(scores)
    """)
    write(tmp_path, "rewards/weights.py", """
        def build_weights(scores) -> float:
            return sum(scores)
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.path.parts[0] == "rewards"


def test_three_similar_penalty_functions_are_reported_ambiguous(tmp_path):
    """On the real repo this happens; picking one would be a guess."""
    for name in ("alpha", "beta", "gamma"):
        write(tmp_path, f"neurons/{name}.py", f"""
            def apply_penalties(scores) -> dict:
                out = {{}}
                for uid, value in scores.items():
                    out[uid] = value
                return out
        """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.ambiguous
