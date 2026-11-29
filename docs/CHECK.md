# `assay check` — point it at a repository

The barrier to this tool was writing an adapter first. That is small work for
someone who already believes their mechanism is worth testing, and enormous for
someone who is merely curious. So `check` removes it.

```bash
git clone https://github.com/your-org/your-subnet && cd your-subnet
assay check .
```

It scans the repository, finds the function that maps a miner's response to a
reward, generates an adapter that calls it, and runs the seven scenarios.

## What it will do, and what it will not

**Will** read Python, rank candidate functions by explainable signals, wrap the
best one, and run it.

**Will not** execute the repository's code to decide what to test. It imports
exactly one function, in a child process, and prints which function it chose and
why.

## The three outcomes

| exit | meaning | what to do |
|---|---|---|
| 0 / 1 | the suite ran; 0 means all seven held | read the table |
| 2 | no scoring function found in this repository | write an adapter by hand |
| 3 | a function was found but could not be reproduced | write an adapter by hand |

**Exit 3 is the important one.** It means the scanner found something plausible
and then discovered it could not call it correctly. Reporting "your mechanism
failed seven of seven" at that point would be the most misleading output this
tool could produce, so it refuses instead.

Real reasons a scan ends at exit 3, from actually running it:

```
template/validator/reward.py:24 reward()  ->  returns a constant regardless of input
    reward(query, response) compares two arguments. assay has no query, so the
    adapter has to pass the same value twice, and the rule then returns the same
    thing whatever the miner submitted. That is indistinguishable from a
    mechanism that pays nobody.

rewards/data.py:368 get_data_source_weight()  ->  could not import the rule
    ModuleNotFoundError: No module named 'torch'. The reward lives behind a
    heavy dependency chain that is not installed here.
```

Both are honest limits, not defects. Roughly speaking, `check` will reproduce a
mechanism whose rule is a pure function of measured quality, and will refuse the
ones that need a query, a model, or a service.

## When it refuses

Write the adapter by hand. It is ten lines:

```python
from assay import Batch, Mechanism

class Mine(Mechanism):
    name = "my-subnet"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        return {r.uid: evaluate(r) for r in batch.responses if not r.is_empty}

MECHANISM = Mine()
```

Everything the scanner does is in `src/assay/check.py`, and the generated adapter
is written to a temp directory — pass `--keep-adapter` to inspect it.

## Options

```
--function NAME     name the rule explicitly, skipping the ranking
--scenario NAME     run only this scenario (repeatable)
--keep-adapter      keep the generated adapter in the working directory
--format json       machine-readable report
```

## A repository that is already an adapter

Point `check` at a directory of assay mechanisms and it says so instead of
wrapping `Mechanism.score()` in another wrapper that would call it with a float:

```
  Already 3 assay mechanisms.

  No inference needed — these files implement assay's own interface
  and run as they are. Nothing to wrap, nothing to guess.

    ranked_reward.py  (RankedReward)
    sn22_paid_volume.py  (Sn22PaidVolume)
    subnet_template.py  (SubnetTemplateReward)
```

It then runs the first one directly — no generated file, no self-check — or the
one you name with `--function Owner.method` (every mechanism's method is called
`score`, so the function name alone is not enough).

## Measured on two real subnets

The ranking is not fitted to examples. It was run against shallow clones, and
the first version got both of these wrong:

| repository | 0.7.0 picked | what it picks now |
|---|---|---|
| `desearch-ai/subnet-22` | `scoring.py:380 format_score()` (rank 4: the real rule) | `weights.py:23 weights_from_shares()` |
| `taoshidev/proprietary-trading-network` | `scoring.py:358 normalize_scores()` | `scoring.py:281 combine_scores()` |

Two lessons are in the code:

- `format_score(value: float) -> str` looks like a rule on name, directory and
  argument type alone. The return annotation is the only thing that says it is a
  formatter, so `-> str`, `-> None` and `-> bytes` now score as negatively as
  `-> bool`.
- `normalize_scores()` divides by the sum of a mapping it was handed. It is a
  rescaling inside a pipeline, and wrapping it would produce a verdict about the
  rescaling. Names that begin with a transformation verb lose points.

Twelve lines of the two are reproduced as fixtures in `tests/test_check.py`, so
the ranking cannot silently regress.

## Two ways to call a rule

A subnet rule comes in two shapes and they need different wrappers:

| shape | example | wrapper |
|---|---|---|
| one submission → one reward | `reward(quality: float) -> float` | called once per miner |
| the batch → weights | `weights_from_shares(scores: dict[str, float]) -> dict` | called once with `{uid: quality}` |

`check` picks by the signature: a first parameter annotated `dict`/`Mapping`, or
one whose body iterates `.items()`, gets the batch form. The rule may return a
uid→weight mapping or a weight vector — numpy-returning rules produce the latter,
and positions are matched to the order the mapping was handed over.

The distinction is not academic. `weights_from_shares()` on SN22 imports cleanly,
and the scalar wrapper failed on it with `TypeError: object of type 'float' has
no len()` — a refusal that blamed the subnet's code for the wrapper's mistake.

What no wrapper can fix: a rule that takes *two* subnet-specific structures, like
`weights_from_shares(hotkeys, shares)` where `shares` is nested per pool. `check`
prints the signature and refuses rather than inventing one.

## Why the ranking is heuristic, and says so

Finding "the reward function" in an arbitrary repository cannot be exact. The
scanner scores candidates on explainable signals — the function's name, its
arguments, its return annotation, whether it lives in `reward.py` or beside a
`rewards/` directory — and prints the reasons behind its choice.

When the top two candidates score closely and neither wraps the other, it says
**ambiguous** rather than picking one. A coin flip presented as a finding is
worse than an honest "I do not know".
