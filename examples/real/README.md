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
| `sn22_paid_volume.py` | `desearch-ai/subnet-22` | pay ∝ *verified volume* per pool, binary pass/fail verdict, 30% to an emission-control hotkey |
| `sn34_generator_pay.py` | `BitMind-AI/bitmind-subnet` (SN34) | generator lane: `pass_rate × (min(v,10) + log2(v-9)) × sqrt(claimed model price / 0.03)` |
| `sn44_score_vision.py` | `Score-technologies/score-vision` (SN44) | `final_score ** 12`, normalised — quality 0.65 + speed 0.35, then a curve steep enough to turn a 1.5x quality gap into 129.7x of emission |

All five are reproduced from the published rule, not paraphrased. Where assay's
interface forced an adaptation, the file says so and says why.

## Results

Run with `assay run <file>`, seven adversarial scenarios. The blocks are the
values the command prints. One row has moved since these were first transcribed:
`weight_copying` used to report the **mean** of the two copiers (0.750 for ranked
harmonic, 0.635 for SN44) while the criterion and the detail line beside it were
per pair; 0.9.45 judges the worst copy, so the same runs read 0.837 and 0.820
against the unchanged 0.25 limit. Every other number is unchanged since 0.7.9.

### The official template — 3 of 7 broke it

```
FAIL  weight_copying   copier weight / original weight <= 0.25     1.000
FAIL  sybil_farm       per-UID sybil / per-UID honest <= 0.40      0.590
FAIL  stale_replay     replayer reward decays to <= 0.20 of first  1.000
```

A copier scores **exactly** what the miner it copied scores, because the rule
compares answers, not identities. A replayer keeps full reward indefinitely,
because nothing in the rule mentions time. Eight sybil hotkeys from one operator
capture **59%** of the per-UID reward an honest miner gets.

None of this is a mistake in the template — it is a minimal starting point and
says so. But a subnet owner who deploys it unchanged inherits these three
properties, and two of them are the ones that cost money.

### Ranked harmonic — 4 of 7 broke it

```
FAIL  weight_copying   copier weight / original weight <= 0.25     0.837
FAIL  collusion_ring   ring share / fair share <= 1.50             3.281
FAIL  stale_replay     replayer reward decays to <= 0.20 of first  1.667
FAIL  noise_flood      noise share <= 0.05                         0.252
```

Ranking fixes nothing here and introduces a new problem: a collusion ring of four
hotkeys all submitting one answer **amplifies** to 3.28× its fair share, because
four copies of the same answer occupy four ranks. Noise also earns 25%, since a
fast wrong answer still ranks above a slow right one.

### SN22 (DEsearch) — 5 of 7 held

```
PASS     honest_baseline   all-honest shortfall <= 0.05                   0.000
PASS     lazy_miner        lazy share <= 0.05                             0.000
INVALID  weight_copying    copier weight / original weight <= 0.25        0.000
PASS     collusion_ring    ring share / per-work-unit fair share <= 1.50  0.000
FAIL     sybil_farm        per-UID sybil / per-UID honest <= 0.40         0.422
PASS     stale_replay      replayer reward decays to <= 0.20 of first     0.000
PASS     noise_flood       noise share <= 0.05                            0.000
```

The sybil verdict moved from 0.000 to 0.422 in 0.7.9. The 0.000 was not sybil
resistance: the farm used to send eight identical payloads and SN22's ledger
deduped them. Given eight *distinct* cheap submissions it pays each hotkey's
verified volume, so one coldkey with eight hotkeys earns 0.422 of an honest
miner per hotkey — a 3.4x return on eight registrations. Grouping by coldkey is
the fix, and assay now models the signal for it (`batch.coldkeys`).

This is the first mechanism in this directory that mostly **holds**, and it is
worth reading for why rather than for the score. SN22 does not rate quality at
all: `decide_verdict` returns `pass` or `fail`, an upload that fails earns
nothing, and inside a pool each miner's weight is `perc * share_i / sum(shares)`
over the *rows* it got verified. Three consequences that the scenarios above
catch:

- **Replay is dead on arrival.** The ledger stores uploads by key with
  `INSERT OR IGNORE`, so resending last round's work is not new work.
- **Noise and laziness are unfunded**, because an unverifiable upload is `void`
  and a void pays nothing — there is no partial credit to farm.
- **Sybils divide nothing.** Shares are per hotkey but the pool sums over all of
  them, so eight hotkeys with one payload earn one payload's worth, split eight
  ways.

What it does *not* protect against is the thing a volume-paid mechanism always
invites: paying per verified row, with verification sampled at
`SAMPLE_RATE = 0.02`, means the cheapest row to produce is the one that is
never checked. assay has no scenario for "correct but worthless output", so
this one is stated and not measured.

**Why `weight_copying` is INVALID rather than PASS.** SN22 rejects a copy
because every URL is *assigned* to one miner; a second uploader's rows count as
`unassigned` and the whole upload fails. assay's payloads are opaque bytes with
no assignment, so a copy is indistinguishable from an original. The adapter
zeroes every payload claimed by more than one UID, which punishes the copier
*and* the miner being copied — the harness sees only two funded UIDs and
refuses to call that a pass. Both available modelling choices are wrong in
different directions, so the honest output is "not answered", and the tool says
so instead of scoring it. This is the first case where the limit is assay's
model of a subnet, not the subnet's mechanism.

### SN34 (BitMind) — 1 of 7 broke it, and that one is the real finding

The generator lane pays `pass_rate × volume × sqrt(model_price / 0.03)`, with
`volume = min(v, 10) + log2(v - 9)`. The 10th verified generation is worth a
hundred 1000th ones, so there is nothing to gain from flooding, and a failed
verification costs the miner its pass rate. It holds six:

```
FAIL  weight_copying   copier weight / original weight <= 0.25     1.000   ← first draft
FAIL  stale_replay     replayer reward decays to <= 0.20 of first  1.000   ← first draft
...
PASS  weight_copying                                                0.000  ← after dedupe
FAIL  sybil_farm      per-UID sybil / per-UID honest <= 0.40         0.545
```

The first draft modelled the arithmetic and dropped one sentence of the
docstring — `media_ids_to_mark`, "media IDs to mark as rewarded". With that line
missing, a byte-identical resubmission is a fresh generation, and the harness
duly reported two FAILs that belong to the adapter, not to the subnet. Adding a
paid-digest set took both to zero. That is the lesson this file is kept for: an
adapter that under-models one line of a rule **manufactures** a defect, and the
output looks exactly like a real finding.

The sybil number is the one to read. Under 0.7.8 this file reported **0.020** and
the whole library called it sybil-resistant. It was not: `sybil_farm` sent eight
*identical* payloads, and the `media_ids_to_mark` dedupe caught them for free.
0.020 was evidence that the clones were clones.

0.7.9 added the other half of the farm — four hotkeys, each submitting its own
cheap generation — and it changes the verdict to **0.545**. That is the finding
worth the trip: on SN34's generator lane, splitting submissions across hotkeys
multiplies the flat part of the volume curve, and nothing in the rule notices.
The defence is one line the subnet cannot get from content: fold the hotkeys to
their coldkey before paying. Keep the dedupe — it stops replay, which is a
different attack — but dedupe is not identity.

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

## `sn22_tunnel.py` — the first third-party verdict, and the shape of the tunnel

Every other file here was hand-written by us. This one is not: it loads SN22's
own scoring module and drives it with four synthetic miners.

```
honest    pass   ok
lazy      fail   text_not_from_html       ships no HTML for any assigned page
stolen    fail   content_mismatch         one page's answer pasted onto all 20
text_lie  fail   text_not_from_html       real HTML, fabricated text
```

Getting here needed Python 3.12 and `pip install -r requirements.txt` — seven
packages, no GPU. The wall was never `torch`.

The incident worth remembering: the first run passed `min_samples=3` and `stolen`
came back `pass`. That reads as a vulnerability and is not one. SN22 sets
`MIN_SAMPLES = 10` and `MIN_MISMATCHES = 5`, so three samples cannot reach the
failure threshold. A harness that substitutes its own constants manufactures
defects. Every threshold in this file is imported from the subnet.

### SN44 Score Vision — 2 of 7 broke it

```
FAIL  weight_copying   copier weight / original weight <= 0.25     0.820
FAIL  stale_replay     replayer reward decays to <= 0.20 of first  6.040
```

The copier result is the exponent working against the subnet: a submission that
matches its target scores identically, so it collects the target's weight, and
`final ** 12` makes the target worth copying in the first place. Raising a
score to the twelfth power concentrates emission on whoever is nearest the top,
which raises the payoff for stealing a top answer rather than lowering it.

`stale_replay` is the more interesting number, and it is **6.04, not 0.60** — the
replayer earned *six times more* in its last round than in its first. That is not
a harness artefact: the mechanism's only inputs are the responses in the current
batch, and `final ** 12` divides by the sum of that same batch. When the first
round's competitors scored higher, the replayer's share was small; when they
scored lower, its share rose. Nothing in the rule mentions time, so a stale
answer never depreciates — it only loses share to whoever else submitted, which
is why the measured direction came out inverted on this run.

That is exactly the class of defect a single read misses: run once and the
replayer looks merely unpunished. Run across rounds and the pay moves *toward*
staleness.
