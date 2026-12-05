"""The mechanism every subnet starts from: RaoFoundation's official template.

This is not a strawman. It is `template/validator/reward.py` from
`RaoFoundation/bittensor-subnet-template` — the reference scaffold for a new
subnet, archived on 2026-07-10 and read-only since — reproduced faithfully:

    def reward(query: int, response: int) -> float:
        return 1.0 if response == query * 2 else 0

Every miner that answers correctly scores 1.0; every miner that does not scores
0.0. `get_rewards` sums those per miner across the batch.

The point of running it here is not to call the template bad — it is a
starting point, and it says so. The point is that a rule with no partial credit
and no identity check has a specific set of failure modes, and they are not the
ones a first-time subnet owner is watching for.

    assay run examples/real/subnet_template.py

What is reproduced exactly: the scoring rule. What is adapted: the plumbing,
because assay's `Batch` carries opaque payload bytes rather than a typed
synapse, and it has no `query` field.
"""

from __future__ import annotations

from assay import Batch, Mechanism


class SubnetTemplateReward(Mechanism):
    """RaoFoundation/bittensor-subnet-template, unmodified scoring rule.

    The template's `reward(query, response)` returns 1.0 for an exact match and
    0.0 otherwise, with no partial credit and no penalty for submitting nothing.

    In the template, correctness is decided by comparing against the query. assay
    has no query, so correctness is read from the evaluator instead: a response
    whose measured quality clears the same bar the honest baseline clears is
    treated as correct. That keeps the *shape* of the rule — binary, exact, no
    partial credit — which is the part that determines how it behaves under
    attack.

    A binary rule is what makes this worth testing. `weight_copying` fails it not
    because the copier's answer is wrong but because the rule has no way to tell
    two identical answers apart, and `lazy_miner` fails it because returning
    nothing scores the same as returning something wrong.
    """

    name = "bittensor-subnet-template"

    #: The template grants full credit above this measured quality and nothing
    #: below it. 0.5 is the natural reading of "correct" on a 0..1 scale and is
    #: what the honest baseline's own threshold implies.
    CORRECT_AT = 0.5

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        weights: dict[int, float] = {}

        for resp in batch.responses:
            if resp.is_empty:
                # The template does not punish an empty submission — it simply
                # never reaches the reward function. assay records that as 0.
                weights[resp.uid] = 0.0
                continue

            quality = evaluate(resp)
            weights[resp.uid] = 1.0 if quality >= self.CORRECT_AT else 0.0

        return weights


MECHANISM = SubnetTemplateReward()
