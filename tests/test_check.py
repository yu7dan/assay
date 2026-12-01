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
    reason, stubbed = check.run_self_check(out)
    assert reason is not None
    assert "single constant" in reason or "same value" in reason
    assert stubbed == []


def test_self_check_passes_a_usable_rule(tmp_path):
    write(tmp_path, "reward.py", """
        def reward(quality) -> float:
            return quality
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason, _ = check.run_self_check(out)
    assert reason is None


def test_missing_dependency_is_stubbed_and_named(tmp_path):
    """Every real reward module imports bittensor; this machine does not have it.

    Refusing at the first ImportError made `check` useless on real repositories,
    so a missing module becomes a placeholder — and the footer has to name it,
    because a verdict obtained without bittensor is a verdict about the rule as
    it runs without bittensor.
    """
    write(tmp_path, "reward.py", """
        import not_a_real_module_xyz
        from not_a_real_module_xyz.protocol import Thing

        def reward(quality) -> float:
            Thing()  # constructed by nothing that matters; must not be fatal
            return quality
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason, stubbed = check.run_self_check(out)
    assert reason is None
    assert stubbed == ["not_a_real_module_xyz"]


def test_strict_imports_refuses_instead_of_stubbing(tmp_path):
    write(tmp_path, "reward.py", """
        import not_a_real_module_xyz

        def reward(quality) -> float:
            return quality
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py", stub_imports=False)
    reason, stubbed = check.run_self_check(out)
    assert reason is not None
    assert "could not import" in reason


def test_a_rule_that_computes_with_the_stub_is_refused(tmp_path):
    """The guard that makes stubbing safe: arithmetic on a placeholder raises.

    A rule that genuinely needs numpy must not be scored as if it returned what
    it would have returned with numpy — it has to fail here.
    """
    write(tmp_path, "reward.py", """
        import numpy_not_installed_here as np

        def reward(quality) -> float:
            return np.sqrt(quality)
    """)
    found = check.discover(tmp_path)
    out = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason, stubbed = check.run_self_check(out)
    assert "numpy_not_installed_here" in stubbed
    assert reason is not None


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
    """The real-subnet adapters in this repo are mechanisms, not subnets.

    Counted by name rather than by number: a test that says `== 3` is a test that
    goes red when the fourth real adapter lands, which is the wrong signal from
    the right change.
    """
    root = Path(__file__).resolve().parents[1] / "examples" / "real"
    found = check.discover(root)
    names = {candidate.path.name for candidate in found.native}
    assert names == {
        "ranked_reward.py",
        "sn22_paid_volume.py",
        "sn34_generator_pay.py",
        "sn44_score_vision.py",
        "subnet_template.py",
    }
    assert not found.ambiguous


# ---------------------------------------------------------------------------
# call shape — one quality, or the whole batch
#
# SN22's `weights_from_shares` imported cleanly and then raised
# `TypeError: object of type 'float' has no len()`, because the wrapper handed it
# one quality judged as a scalar and the rule iterates a mapping. Being able to
# import a rule is not the same as being able to call it.
# ---------------------------------------------------------------------------


def test_annotated_mapping_rule_gets_a_mapping_wrapper(tmp_path):
    write(tmp_path, "rewards/weights.py", """
        def weights_from_scores(scores: dict[str, float]) -> dict[str, float]:
            total = sum(scores.values()) or 1.0
            return {uid: value / total for uid, value in scores.items()}
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "weights_from_scores"
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    assert "SHAPE = 'mapping'" in adapter.read_text(encoding="utf-8")
    reason, _stubs = check.run_self_check(adapter)
    assert reason is None, reason


def test_unannotated_mapping_rule_is_detected_from_its_body(tmp_path):
    write(tmp_path, "rewards/weights.py", """
        def weights_from_scores(scores):
            return {uid: value for uid, value in scores.items()}
    """)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    assert "SHAPE = 'mapping'" in adapter.read_text(encoding="utf-8")


def test_scalar_rule_still_gets_a_scalar_wrapper(tmp_path):
    write(tmp_path, "rewards/reward.py", """
        def reward(quality: float) -> float:
            return max(0.0, quality)
    """)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    assert "SHAPE = 'scalar'" in adapter.read_text(encoding="utf-8")
    reason, _stubs = check.run_self_check(adapter)
    assert reason is None, reason


def test_mapping_rule_that_ignores_its_input_is_still_refused(tmp_path):
    """The shape fix must not create a new way to report a lie."""
    write(tmp_path, "rewards/weights.py", """
        def weights_from_scores(scores: dict[str, float]) -> dict[str, float]:
            return {uid: 0.25 for uid in scores}
    """)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason, _stubs = check.run_self_check(adapter)
    assert reason is not None
    assert "constant" in reason


def test_two_argument_rule_of_identifiers_and_values_gets_the_pair_wrapper(tmp_path):
    """`compute_weights(hotkeys, scores)` is the shape most subnets write.

    Nothing here is invented: the identifiers go over as short unique strings and
    the values are the scenario's measured qualities, so the mapping back to a
    uid is positional.
    """
    write(tmp_path, "subnet/validator/weights.py", """
        def compute_weights(hotkeys: list[str], scores: dict[str, float]) -> dict[str, float]:
            total = sum(scores.values()) or 1.0
            return {hotkey: scores[hotkey] / total for hotkey in hotkeys}
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    text = adapter.read_text(encoding="utf-8")
    assert "SHAPE = 'pair:ids,values'" in text
    assert "PAIR_ORDER = 'ids,values'" in text
    reason, _stubs = check.run_self_check(adapter)
    assert reason is None, reason


def test_pair_arguments_in_the_other_order_are_read_from_their_names(tmp_path):
    """`(scores, uids)` is the same rule written the other way round."""
    write(tmp_path, "validator/rewards.py", """
        def distribute(scores, uids):
            total = sum(scores.values()) or 1.0
            return {uid: scores[uid] / total for uid in uids}
    """)
    found = check.discover(tmp_path)
    assert found.best is not None, found
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    text = adapter.read_text(encoding="utf-8")
    assert "PAIR_ORDER = 'values,ids'" in text
    reason, _stubs = check.run_self_check(adapter)
    assert reason is None, reason


def test_emit_tuple_is_read_as_uids_and_weights(tmp_path):
    """bittensor's own emit format is `(uids, weights)`, not a mapping.

    `discover` does not offer a tuple-returning function as a candidate, so this
    is the adapter's own reader under test — a rule that *is* picked and then
    hands back the emit pair must not be read as a two-element weight vector.
    """
    write(tmp_path, "subnet/validator/weights.py", """
        def compute_weights(hotkeys: list[str], scores: dict[str, float]) -> dict[str, float]:
            total = sum(scores.values()) or 1.0
            return {hotkey: scores[hotkey] / total for hotkey in hotkeys}
    """)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")

    import importlib.util

    spec = importlib.util.spec_from_file_location("_emit_gen", adapter)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.MECHANISM._to_weights((["0", "1"], [0.25, 0.75]), ["0", "1"]) == {
        0: 0.25,
        1: 0.75,
    }


def test_pair_rule_that_ignores_its_values_is_refused(tmp_path):
    """A pair wrapper must not open a new way to report a constant as a verdict."""
    write(tmp_path, "validator/weights.py", """
        def compute_weights(hotkeys: list[str], scores: dict[str, float]) -> dict[str, float]:
            return {hotkey: 1.0 for hotkey in hotkeys}
    """)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason, _stubs = check.run_self_check(adapter)
    assert reason is not None
    assert "constant" in reason


def test_two_argument_rule_refuses_with_its_signature(tmp_path):
    """SN22's real rule: (hotkeys, shares) — no generic wrapper can invent that.

    `shares` is `{pool: {hotkey: share}}`, so even the mapping wrapper would have
    to invent the outer key. This is the scaffold shape, and the refusal names
    the arguments a reader has to fill rather than blaming the call.
    """
    write(tmp_path, "neurons/validators/weights.py", """
        def weights_from_shares(hotkeys: list[str], shares: dict[str, dict[str, float]]):
            weights = {h: 0.0 for h in hotkeys}
            for hotkey, share in shares.get("crawl", {}).items():
                weights[hotkey] = share
            return weights
    """)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    reason, _stubs = check.run_self_check(adapter)
    assert reason is not None
    assert "hotkeys" in reason and "shares" in reason


# ---------------------------------------------------------------------------
# the shape wall
#
# `get_rewards(label, responses, uids, axons, trackers)` is SN60x's actual
# signature. Three of those five belong to the subnet's data model. Iteration 9
# refused this correctly and then ended with "write an adapter by hand", asking
# the reader to retype a signature the scanner had already parsed. It writes the
# skeleton instead.
# ---------------------------------------------------------------------------

FIVE_ARGUMENT_RULE = """
    REWARD_CURVE_EXPONENT = 1.5


    def get_rewards(label, responses, uids, axons, trackers):
        out = {}
        for response, uid in zip(responses, uids):
            out[uid] = _agreement(label, response) ** REWARD_CURVE_EXPONENT
        return out


    def _agreement(label, response):
        return 0.7
"""


def test_five_argument_rule_gets_a_scaffold_not_a_wrapper(tmp_path):
    write(tmp_path, "rewards.py", FIVE_ARGUMENT_RULE)
    found = check.discover(tmp_path)
    assert found.best is not None
    assert found.best.function == "get_rewards"

    assert check._call_shape(found.best, tmp_path) == "scaffold"
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")
    text = adapter.read_text(encoding="utf-8")

    # the signature is the one fact the scanner actually has — it is filled in
    assert "Signature: (label, responses, uids, axons, trackers)" in text
    # the two arguments a Batch can supply are supplied, with their provenance
    assert "responses = list(batch.responses)" in text
    assert "uids = [r.uid for r in batch.responses]" in text
    # the three it cannot are TODOs, one line each, and none is filled with a guess
    assert "_need('label')" in text
    assert "_need('axons')" in text
    assert "_need('trackers')" in text
    assert "rule(label=label, responses=responses, uids=uids, axons=axons, trackers=trackers)" in text


def test_the_scaffold_imports_and_raises_only_at_its_todos(tmp_path):
    """A scaffold that does not import is not something to edit; it is a typo."""
    import importlib.util

    from assay.types import Batch, Response

    write(tmp_path, "rewards.py", FIVE_ARGUMENT_RULE)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "gen.py")

    spec = importlib.util.spec_from_file_location("_scaffold_mod", adapter)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # no bittensor here, no import tricks needed

    batch = Batch(
        round_index=0,
        responses=tuple(
            Response(uid=u, payload=b"abc", latency_ms=1.0, submitted_at_ns=0) for u in (0, 1)
        ),
        history=(),
        registered_uids=frozenset({0, 1}),
    )
    with pytest.raises(NotImplementedError) as caught:
        module.MECHANISM.score(batch, lambda r: 0.5)
    assert "label" in str(caught.value)

    reason = module._self_check()
    assert "3 of them (label, axons, trackers)" in reason


def test_scaffold_imports_when_the_subnet_dependency_is_missing(tmp_path):
    """The scaffold is meant to be filled on a laptop, not on a validator.

    Iteration 10's scaffold imported the rule's module at load time, so on any
    machine without bittensor/torch the first thing a user saw was
    `ModuleNotFoundError` — before they could reach a TODO. A file you are told
    to edit has to open.
    """
    import importlib.util

    write(tmp_path, "subnet/weights.py", """
        import bittensor as bt
        import not_a_real_module_xyz
        from not_a_real_module_xyz.protocol import Thing

        LOGGER = bt.logging
        Thing()


        def get_rewards(label, responses, uids, axons, trackers):
            return {uid: 1.0 for uid in uids}
    """)
    found = check.discover(tmp_path)
    assert found.best is not None
    adapter = check.write_adapter(found, found.best, tmp_path / "assay_adapter.py")

    spec = importlib.util.spec_from_file_location("_scaffold_nodeps", adapter)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # must not raise

    # and loading the rule stubs exactly what is missing, naming it
    module._load()
    assert "not_a_real_module_xyz" in module.STUBBED

    from assay.types import Batch, Response

    batch = Batch(
        round_index=0,
        responses=(Response(uid=1, payload=b"a", latency_ms=1.0, submitted_at_ns=0),),
        history=(),
        registered_uids=frozenset({1}),
    )
    with pytest.raises(NotImplementedError) as caught:
        module.MECHANISM.score(batch, lambda r: 0.5)
    assert "label" in str(caught.value)
    # the self-check says the verdict would be obtained through placeholders
    assert "not_a_real_module_xyz" in module._self_check()


def test_stubs_refuse_arithmetic(tmp_path):
    """What makes stubbing safe rather than a lie: a placeholder is not a number."""
    from assay import stubs

    write(tmp_path, "rule.py", """
        import numpy_not_installed_here as np

        def scorer(x):
            return np.sqrt(x) * 2
    """)
    module = stubs.load_module(tmp_path / "rule.py")
    with pytest.raises(TypeError):
        module.scorer(4.0)
    assert "numpy_not_installed_here" in stubs.STUBBED


def test_strict_mode_names_the_missing_dependency(tmp_path):
    from assay import stubs

    # a name no other test stubs: the stub registry is process-global on purpose
    # (a generated adapter installs it once and imports for the rest of the run)
    write(tmp_path, "rule.py", """
        import not_a_real_module_strict_xyz

        def scorer(x):
            return x
    """)
    with pytest.raises(ModuleNotFoundError) as caught:
        stubs.load_module(tmp_path / "rule.py", allow_stubs=False)
    assert "not_a_real_module_strict_xyz" in str(caught.value)


def test_filling_the_todos_makes_the_scaffold_run(tmp_path):
    """The claim this feature makes: three edits and the suite runs.

    Not "the file exists" — the whole path, ending in seven verdicts through the
    CLI, which is what a user does next.
    """
    import subprocess
    import sys

    write(tmp_path, "rewards.py", FIVE_ARGUMENT_RULE)
    found = check.discover(tmp_path)
    adapter = check.write_adapter(found, found.best, tmp_path / "assay_adapter.py")

    text = adapter.read_text(encoding="utf-8")
    text = text.replace("label = _need('label')", "label = 'A'")
    text = text.replace("axons = _need('axons')", "axons = [None for _ in uids]")
    text = text.replace("trackers = _need('trackers')", "trackers = {}")
    adapter.write_text(text, encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, "-m", "assay.cli", "run", str(adapter), "--no-color"],
        capture_output=True,
        text=True,
    )
    assert "scenarios broke your mechanism" in proc.stdout or "held" in proc.stdout
    assert proc.returncode in (0, 1)


def test_scaffold_is_not_written_over_an_existing_file(tmp_path):
    from assay import scaffold

    write(tmp_path, "rewards.py", FIVE_ARGUMENT_RULE)
    found = check.discover(tmp_path)
    target = tmp_path / "assay_adapter.py"

    first = scaffold.write_scaffold(found, found.best, target)
    assert first == target
    target.write_text("# my edits\n", encoding="utf-8")

    assert scaffold.write_scaffold(found, found.best, target) is None
    assert target.read_text(encoding="utf-8") == "# my edits\n"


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


def test_discovery_on_a_file_matches_discovery_on_its_directory(tmp_path):
    """One file is a directory holding one file, and must rank identically."""
    write(tmp_path, "rewards.py", """
        from typing import Dict


        def weights_for_scores(peer_scores: Dict[str, float]) -> Dict[str, float]:
            total = sum(peer_scores.values()) or 1.0
            return {uid: s / total for uid, s in peer_scores.items()}
    """)
    write(tmp_path, "other.py", """
        def helper(x):
            return x
    """)

    by_dir = check.discover(tmp_path)
    by_file = check.discover(tmp_path / "rewards.py")

    assert by_dir.best is not None and by_file.best is not None
    assert by_file.best.function == by_dir.best.function
    assert by_file.best.score == by_dir.best.score
    # the candidate's path is relative to the file's directory, as always
    assert by_file.best.path == Path("rewards.py")
    # and it resolves to the file that was named
    assert by_file.resolve(by_file.best) == (tmp_path / "rewards.py").resolve()


def test_a_non_python_file_yields_nothing(tmp_path):
    """A `.txt` or a directory of data is not a rule; it must not be parsed."""
    (tmp_path / "notes.txt").write_text("def reward(x): return 1.0\n", encoding="utf-8")
    assert check.discover(tmp_path / "notes.txt").best is None
