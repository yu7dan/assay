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
