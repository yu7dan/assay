"""assay — adversarial test harness for Bittensor subnet incentive mechanisms.

Point it at your mechanism, get a table of which gaming strategies break it.

    from assay import Mechanism, Batch, Response
"""

from .types import (
    Batch,
    Miner,
    Outcome,
    Report as AssayReport,
    Response,
    Verdict,
)
from .mechanism import Evaluator, Mechanism, NoisyEvaluator, clamp_weights, load_mechanism
from .runner import run_all, run_scenario, sanity_check
from .scenarios import ALL_SCENARIOS, Scenario

__version__ = "0.9.12"

__all__ = [
    "Batch",
    "Miner",
    "Outcome",
    "Response",
    "Verdict",
    "AssayReport",
    "Mechanism",
    "Evaluator",
    "NoisyEvaluator",
    "clamp_weights",
    "load_mechanism",
    "run_all",
    "run_scenario",
    "sanity_check",
    "Scenario",
    "ALL_SCENARIOS",
    "__version__",
]
