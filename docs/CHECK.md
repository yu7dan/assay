# `assay check` — point it at a repository

The barrier to this tool was writing an adapter first. That is small work for
someone who already believes their mechanism is worth testing, and enormous for
someone who is merely curious. So `check` removes it.

```bash
assay check --netuid 2             # find the repo, then check it
assay check .                      # a repo you already have
assay check hparams/rewards.py     # or the one file you already suspect
```

`--netuid` reads the repository URL the subnet published on chain
(`github_repo` in `SubnetIdentitiesV2`), fetches it as a tarball, and checks it.
That is the only source it accepts: a subnet's on-chain identity is its owner's
own claim, while a search result is a guess that produces a confident verdict
about somebody else's code.

```bash
$ assay check --netuid 2 --function score
  netuid 2 (DaniLabs) publishes https://github.com/DaniLabsAI/subnet on chain — using it
  repository at ~/.cache/assay/repos/DaniLabsAI-subnet
```

A netuid that published no `github_repo` exits 3 with that reason rather than
guessing from the subnet's name. The whole loop from measurement to verdict is
then three commands, and each one names its source:

```bash
assay history --all --report    # which subnet moved
assay scan --top 30             # what its paid set looks like now
assay check --netuid 2          # what its code does under pressure
```

A single file is scanned exactly like a directory holding only that file, and a
scaffold it writes lands next to the file you named.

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
| 3 | a function was found but could not be reproduced | edit `assay_adapter.py`, which exit 3 writes for you |

**Exit 3 is the important one.** It means the scanner found something plausible
and then discovered it could not call it correctly. Reporting that all seven
scenarios measured past the line at that point would be the most misleading
output this tool could produce, so it refuses instead.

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

Both are honest limits, not flaws. Roughly speaking, `check` will reproduce a
mechanism whose rule is a pure function of measured quality, and will refuse the
ones that need a query, a model, or a service.

## When it refuses

Exit 3 writes a starting point to `assay_adapter.py` in the repository you
scanned — the rule's real signature, the arguments assay can supply filled in,
and a `_need()` call on each one it cannot:

```python
    def score(self, batch: Batch, evaluate):
        rule = _load()
        uids = [r.uid for r in batch.responses]  # uids in batch order
        responses = list(batch.responses)  # assay's own Response objects — convert if yours differ
        label = _need('label')  # TODO: ground truth for the round — which label the scenario means is your call
        axons = _need('axons')  # TODO: no annotation — read the rule's body for what it wants
        trackers = _need('trackers')  # TODO: no annotation — read the rule's body for what it wants
        produced = rule(label=label, responses=responses, uids=uids, axons=axons, trackers=trackers)
        return _as_weights(produced, [r.uid for r in batch.responses])
```

That came from SN60x's `get_rewards(label, responses, uids, axons, trackers)`.
Three arguments describe the subnet's data model; assay will not invent them,
but it will not make you retype the signature either. Fill the three `_need`
lines and the suite runs. `--no-scaffold` skips the file, and an existing
`assay_adapter.py` is never overwritten.

The scaffold imports the rule's module through `assay.stubs`, so it opens on a
machine that does not have bittensor or torch: a missing package becomes a
placeholder, `bt.logging` is silenced, and `STUBBED` names what was replaced.
A rule that computes with a placeholder raises rather than scoring against it,
and `assay run` prints `N import(s) stubbed (...)` under the table so a laptop
verdict is never mistaken for a validator's.

Or write it yourself — the interface is one method:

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
--suggest           under each failure, print the smallest edit its criterion implies
--keep-adapter      keep the generated adapter in the working directory
--no-scaffold       do not write assay_adapter.py on exit 3
--format json       machine-readable report
```

## `--suggest`: the edit, not only the verdict

A FAIL line answers "did it break". It does not answer "what do I change", and a
report that stops there sends the owner back to guessing. `--suggest` adds one
line per failure: the smallest edit the scenario's own criterion implies, in the
quantities the verdict was already measured in.

```bash
$ assay run examples/real/sn34_generator_pay.py --suggest

  1 of 7 scenarios measured past the line this project draws:

    ✗ sybil_farm  — 1 operator, 8 hotkeys, per-uid honest=0.9333  identical-payload x4=0.045  distinct-payload x4=0.545  (want both <= 0.40: dedupe is not identity)
      what it asks: One operator with N hotkeys does not earn N times a single miner
      required: per-UID sybil weight / per-UID honest weight <= 0.40, for identical *and* distinct payloads   measured: 0.545
      the edit: the 4 distinct-payload hotkeys hold 0.5083 per UID against a 0.40 x 0.9333 =
                0.3733 ceiling: that half has to fall from 2.033 to 1.493 (73% of today)
```

Every number on that line is one of exactly two things: the threshold printed
beside the verdict, or a quantity this run measured. That is the rule, and it is
why the arithmetic lives in `src/assay/scenarios.py` next to the measurement
rather than in the renderer: a suggestion carrying a constant of its own would be
the same class of error as a fabricated verdict.

Two refusals are deliberate.

- **A PASS gets no edit.** There is nothing to change, and printing one invites a
  mechanism that already holds to be edited anyway.
- **An INVALID gets no edit.** Its assertion held; what is missing is suppliers,
  which that line already names. An edit printed beside it would read as "the
  criterion failed", and the criterion is the one thing that did not.

No suggestion ever says "raise the threshold". The criterion is the contract the
subnet is judged by, and moving it is the edit that makes the number agree
without changing the mechanism.

## A repository that is already an adapter

Point `check` at a directory of assay mechanisms and it says so instead of
wrapping `Mechanism.score()` in another wrapper that would call it with a float:

```
  Already 4 assay mechanisms.

  No inference needed — these files implement assay's own interface
  and run as they are. Nothing to wrap, nothing to guess.

    ranked_reward.py  (RankedReward)
    sn22_paid_volume.py  (Sn22PaidVolume)
    sn34_generator_pay.py  (Sn34GeneratorPay)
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

## Three ways to call a rule

A subnet rule comes in three shapes and they need different wrappers:

| shape | example | wrapper |
|---|---|---|
| one submission → one reward | `reward(quality: float) -> float` | called once per miner |
| the batch → weights | `weights_from_shares(scores: dict[str, float]) -> dict` | called once with `{uid: quality}` |
| identifiers + values → weights | `compute_weights(hotkeys, scores) -> dict` | called with a parallel pair |

`check` picks by the signature. A single parameter annotated `dict`/`Mapping`, or
one whose body iterates `.items()`, gets the batch form. Two parameters get the
pair form when one reads as identifiers (`uids`, `hotkeys`, `uids`…) and the other
as measured values (`scores`, `rewards`, `shares`…) — from the annotation first,
then the parameter's name, then whether the body iterates it as a mapping. The
pair is passed positionally in the order the signature asks for.

The rule may return a uid→weight mapping, a weight vector, or bittensor's own
emit pair `(uids, weights)`. A weight vector's positions are matched to the order
the identifiers were handed over; the emit pair is read as aligned columns.

The pair form invents nothing. The identifiers go over as short unique strings
and map back to uids by position, so a rule keyed by hotkey works without assay
knowing a single real hotkey. The measured values are the scenario's own
qualities.

The distinctions are not academic. `weights_from_shares()` on SN22 imports
cleanly, and the scalar wrapper failed on it with `TypeError: object of type
'float' has no len()` — a refusal that blamed the subnet's code for the wrapper's
mistake. A two-argument rule of identifiers and values used to be refused for the
same reason, one whole shape of real subnet code going untested.

What no wrapper can fix: a rule that wants a *subnet-specific* structure, like
SN22's `weights_from_shares(hotkeys, shares)` where `shares` is nested per pool
(`{"crawl": {uid: share}, "embed": {...}}`). No generic wrapper can invent the
pool names, so `check` prints the signature and refuses rather than guessing.

## Why the ranking is heuristic, and says so

Finding "the reward function" in an arbitrary repository cannot be exact. The
scanner scores candidates on explainable signals — the function's name, its
arguments, its return annotation, whether it lives in `reward.py` or beside a
`rewards/` directory — and prints the reasons behind its choice.

When the top two candidates score closely and neither wraps the other, it says
**ambiguous** rather than picking one. A coin flip presented as a finding is
worse than an honest "I do not know".

## Missing dependencies are substituted, and named

A subnet's rule always imports `bittensor`, usually the subnet's own package
tree, and sometimes `torch`. On a machine that is not running a validator, the
first `ModuleNotFoundError` used to end the check with nothing to report — which
made the command useless on nearly every real repository.

A missing module is now replaced with a placeholder: it answers any attribute and
any call, so the file imports and the rule can be located. It cannot compute.
`stub * 0.5` raises, and a rule that does that fails the self-check instead of
being scored as if it had returned a number. The placeholder is a way to reach
the rule, never a stand-in for it.

Whatever was substituted is printed above the verdict and written into the JSON
warnings:

```
  stubbed bittensor
  This machine does not have those modules, so they were replaced with
  placeholders that answer any call but cannot compute. A rule that needs
  them fails above rather than scoring a placeholder. --strict-imports
  refuses instead.
```

A verdict obtained this way describes the rule as it behaves *without* that
dependency. If you need the honest answer, install the dependency, or pass
`--strict-imports` to be refused at the missing import instead of getting a
verdict you have to qualify.

This distinction matters because it is the same failure the tool exists to catch:
an output that is *almost* right is worse than a refusal. `assay check` on a
repository whose `weights.py` imports `bittensor` used to raise
`AttributeError` while trying to explain itself, from a footer that called a
helper defined inside one render function — on 0.7.1 and 0.7.2, on every machine
without bittensor. Two CLI subprocess tests now cover that path, because the test
suite ran on a machine that had bittensor installed and therefore never executed
it.
