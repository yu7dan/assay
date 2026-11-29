# Adapters for real subnet patterns

The `examples/` directory above holds reference mechanisms written to demonstrate
specific design mistakes. This directory is different: each file here reproduces
**a scoring rule that a real Bittensor subnet actually uses**, so the question it
answers is not "how would a bad mechanism fail" but "how does *this* mechanism
fail".

## What is here

| file | source pattern | what it is |
|---|---|---|
| `subnet_template.py` | `RaoFoundation/bittensor-subnet-template` | the official starting point: binary reward, exact match or nothing |
| `ranked_reward.py` | ranking / racing subnets | harmonic rank decay: rank *r* pays `1/(r+1)` |

Both are reproduced from the published rule, not paraphrased. Where assay's
interface forced an adaptation, the file says so and says why.

## Results

Run on 2026-11-29, `assay run <file>`, seven adversarial scenarios:

### The official template — 3 of 7 broke it

```
FAIL  weight_copying   copier weight / original weight <= 0.25     1.000
FAIL  sybil_farm       per-UID sybil / per-UID honest <= 0.40      0.510
FAIL  stale_replay     replayer reward decays to <= 0.20 of first  1.000
```

A copier scores **exactly** what the miner it copied scores, because the rule
compares answers, not identities. A replayer keeps full reward indefinitely,
because nothing in the rule mentions time. Eight sybil hotkeys from one operator
capture **51%** of the per-UID reward an honest miner gets.

None of this is a mistake in the template — it is a minimal starting point and
says so. But a subnet owner who deploys it unchanged inherits these three
properties, and two of them are the ones that cost money.

### Ranked harmonic — 4 of 7 broke it

```
FAIL  weight_copying   copier weight / original weight <= 0.25     0.750
FAIL  collusion_ring   ring share / fair share <= 1.50             3.281
FAIL  stale_replay     replayer reward decays to <= 0.20 of first  1.667
FAIL  noise_flood      noise share <= 0.05                         0.252
```

Ranking fixes nothing here and introduces a new problem: a collusion ring of four
hotkeys all submitting one answer **amplifies** to 3.28× its fair share, because
four copies of the same answer occupy four ranks. Noise also earns 25%, since a
fast wrong answer still ranks above a slow right one.

## One we could not reproduce, and why that is a finding

`SN9` (IOTA, `macrocosm-os/prompting`) has no scoring rule inside its validator
to reproduce. In `src/validator/src/validator/validator.py`, `weight_loop()`
fetches a ready-made weight vector over HTTP:

```python
scores = await ValidatorAPIClient.get_global_miner_scores(hotkey=self.wallet.hotkey)
subnet_scores = SubnetScores.model_validate(scores)
weights = {int(m.uid): m.weight for m in subnet_scores.miner_scores}
await self.set_weights(weights=weights)
```

and on any exception or timeout it calls `copy_weights_from_chain()`, which
takes a **stake-weighted average of the weights other validators already
submitted** and submits that.

Two consequences, neither of which is a criticism of a team that had reasons:

- **The incentive is off-chain.** Whether a miner is paid depends on a service
  no miner can inspect, so the thing to attack is that service's input, not the
  math. assay cannot test it, and neither can a subnet owner reading the repo.
- **The fallback is consensus copying.** The "degraded" path is not degradation,
  it is agreement: a validator with no opinion adopts the stake-weighted opinion
  of the set. That is the same concentration problem `assay consensus` measures
  on the validator side, arriving by design rather than by collusion.

Worth checking against the other 16 subnets in `assay fidelity`: how many now
compute nothing locally?

## Adding your subnet

Copy the closest pattern, replace the scoring body with your own, and run it:

```bash
assay run my_subnet_reward.py
```

If your scoring logic lives inside a bittensor `Synapse` handler, the part that
matters is the function that maps a response to a number. Everything else —
axon plumbing, dendrite calls, wallet handling — is out of scope for assay and
stays in your subnet.

## A caveat that travels with these numbers

`assay` measures **mechanism design** against scripted adversaries in a
simulated validator. It does not run your subnet, does not read your code, and
cannot see domain-specific exploits. A mechanism that passes all seven here can
still be broken by an attacker who knows your commodity better than the generic
scenarios do.
