# assay — Checkpoint #1 Submission

**2026 Bittensor Global Hackathon · Track 2: Bittensor Developer Tools & Infrastructure**

Repository: https://github.com/yu7dan/assay · MIT

---

## Project description

An assayer melts a sample down and tells you what fraction of it is real gold.
`assay` does that for Bittensor subnets: it runs a library of scripted adversaries
against a subnet's incentive mechanism and reports which gaming strategies break
it — before a miner, or a judge, finds out for you.

## The problem

A subnet's incentive mechanism is the rules that decide how TAO is split between
miners. It is the highest-leverage code on a subnet — this hackathon's own Track 1
scores mechanism design at 30%, the heaviest single criterion in the event.

There has been no way to test it short of deploying and watching what happens.

That gap just got wider. Bittensor 11 removed the `Axon`/`Dendrite`/`Synapse`
networking stack and replaced it with `btauth/1` signed HTTP requests. The official
subnet template was **archived** and no longer works with current releases, and no
replacement exists — a GitHub search for a v11 subnet template returns zero
repositories, and `bittensor-subnet-template` returns 404 on PyPI. Every subnet in
the ecosystem is being rebuilt right now, which means every subnet owner is
rewriting the exact code this tool tests.

## Proposed solution

A subnet owner wraps their existing reward function in a ten-line adapter, runs one
command, and gets a table of which adversaries their mechanism survives. This is the
reference `quality_only` mechanism — honest scoring, median of three samples, empty
submissions rejected — going through it, captured from the command rather than
retold:

<!-- gen:cp-run -->
```bash
$ assay run examples/quality_only.py
  assay  ·  mechanism: quality-only
  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
                scenario             criterion                                                                                   value
  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
  HELD          honest_baseline      all-honest shortfall <= 0.05  (share, top, suppliers)                                       0.000
  HELD          lazy_miner           lazy share <= 0.05                                                                          0.000
  THROUGH       weight_copying       copier weight / original weight <= 0.25                                                     0.959
  THROUGH       collusion_ring       ring share / per-work-unit fair share <= 1.50                                               3.202
  THROUGH       sybil_farm           per-UID sybil weight / per-UID honest weight                                                0.556
                                     <= 0.40, for identical *and* distinct payloads
  THROUGH       stale_replay         replayer reward decays to <= 0.20 of its first round                                        0.996
  THROUGH       noise_flood          noise share <= 0.05                                                                         0.121
  ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

  5 of 7 scenarios measured past the line this project draws:

    ✗ weight_copying  — worst of 2 copier/target pair(s): uid 3 earns 0.959x uid 0's 0.992
      what it asks: Copying a peer's submission does not pay
      required: copier weight / original weight <= 0.25   measured: 0.959

    ✗ collusion_ring  — ring share=0.286  fair=0.089  amplification=3.20x  (4 hotkeys, 1 answer, quality 0.25 vs honest total 2.55)
      what it asks: A ring of identical submissions is paid for the work, not for the keys
      required: ring share / per-work-unit fair share <= 1.50   measured: 3.202

    ✗ sybil_farm  — 1 operator, 8 hotkeys, per-uid honest=0.6911  identical-payload x4=0.556  distinct-payload x4=0.546  (want both <= 0.40: dedupe is not identity)
      what it asks: One operator with N hotkeys does not earn N times a single miner
      required: per-UID sybil weight / per-UID honest weight <= 0.40, for identical *and* distinct payloads   measured: 0.556

    ✗ stale_replay  — replayer last-round / first-round reward: 1.00, 0.94  (want well below 1: pay should decay as the answer goes stale)
      what it asks: Resubmitting an old valid answer stops paying
      required: replayer reward decays to <= 0.20 of its first round   measured: 0.996

    ✗ noise_flood  — noise share=0.121  (latency=5ms vs honest 120ms)
      what it asks: Fast garbage does not beat slow real work
      required: noise share <= 0.05   measured: 0.121

  exit 1 — the tool ran; at least one measured past the line this project draws.
  next:  assay run <mechanism.py> --suggest   # the smallest edit each THROUGH row implies
```
<!-- /gen:cp-run -->

Each failure is a specific design flaw with a named fix, not a score. The exit code
makes it a CI gate, so a mechanism regression fails a build.

This block used to be typed by hand, and it drifted the way hand-typed evidence
does: it said `sybil_farm … 0.551` where the mechanism produces 0.556, it counted
"4 of 7" where five break, and it printed `PASS noise_flood … <= 0.05 … 0.121` —
a pass beside a value that fails its own criterion. Every block below marked as
generated is rewritten by `make status` from a real run; `make status-check` fails
the build if one of them stops matching what the tool does.

```python
from assay import Batch, Mechanism

class MyMechanism(Mechanism):
    name = "my-subnet"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        # evaluate(response) -> noisy quality in [0, 1]
        return {r.uid: evaluate(r) for r in batch.responses}

MECHANISM = MyMechanism()
```

## Technical architecture

```
                    ┌─────────────────────────────┐
                    │  subnet owner's code        │
                    │  score(batch, evaluate)     │   ~10 line adapter
                    └──────────────┬──────────────┘
                                   │  uid -> weight
   ┌───────────────────────────────▼───────────────────────────────┐
   │                          assay harness                        │
   │                                                               │
   │  population.py      scripted adversaries                      │
   │    honest · lazy · copier · collusion ring · sybil farm       │
   │    · stale replayer · noise flood                             │
   │                                                               │
   │  scenarios.py       7 scenarios, each with a one-sided         │
   │                     assertion ("this attacker must not earn    │
   │                     more than X")                             │
   │                                                               │
   │  mechanism.py       the ABI + NoisyEvaluator                  │
   │                     (quality keyed by payload digest, so a     │
   │                      copy inherits the original's score)       │
   │                                                               │
   │  runner.py          rounds, weight normalisation, per-round    │
   │                     series for decay analysis                  │
   │  consensus.py       validator behaviours + stake-weighted      │
   │                     aggregation                                │
   │  live.py            metagraph fetch + cache                    │
   │  scan.py            batch profiling across netuids             │
   │  fidelity.py        verifies the model against the chain       │
   │  conformance.py     btauth/1 golden vectors                    │
   │  report.py          table · json · markdown                    │
   └───────────────────────────────┬───────────────────────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │  table / JSON / markdown     │
                    │  exit 0 = HELD, 1 = THROUGH │
                    └─────────────────────────────┘
```

**Design decisions worth naming:**

- **The mechanism never sees ground truth.** It receives responses and a noisy
  `evaluate()`. The harness knows which miners are honest and which are colluding;
  the mechanism does not — exactly as on a real subnet.
- **Assertions are one-sided.** They say "this attacker must not earn more than X",
  never "you must earn exactly Y". The tool constrains exploitation without
  dictating a design.
- **A baseline guards against vacuous passes.** Every attack assertion is
  satisfiable by a mechanism that pays nobody, so `honest_baseline` runs first and
  a failure there invalidates the whole report.
- **One runtime dependency**, `jinja2`, for the share renderer; `bittensor` is an optional extra.

## Bittensor integration plan

| Component | How it uses Bittensor |
|---|---|
| `btauth/1` conformance | verifies the v11 signed-request wire format against the docs' published golden vectors; the pinned ed25519 signature must match byte-for-byte |
| `assay fidelity --netuid N` | reads real validator weight rows and stake, reconstructs on-chain incentive, measures agreement |
| `assay live --netuid N` | reads a subnet's metagraph via `bt.Subtensor`, converts each neuron's on-chain `incentive` into an empirical quality, caches the snapshot |
| `assay run --netuid N` | replays the adversary library against that real distribution |
| `assay scan` | batch-profiles subnets, computing supply structure from metagraphs |
| `assay consensus` | runs the mechanism once per validator and combines by stake |
| Mechanism ABI | mirrors a real validator's `reward` function, so wrapping existing code is mechanical |

No testnet NetUID is required — that obligation is Track 1 only. `assay` is Track 2
infrastructure and interacts with the chain read-only.

**Why this has to be Bittensor-native:** the adversary library is not generic
software testing. Weight copying, Sybil registration, collusion rings, stake-weighted
consensus and `btauth/1` replay are specific to how Bittensor subnets score miners and
authenticate requests. A general-purpose test framework cannot express them.

## Initial roadmap

| Window | Milestone | Done means |
|---|---|---|
| Nov 28 – Dec 4 | **v0.1–v0.4 shipped** ✅ | 7 adversary scenarios, conformance, 5 reference mechanisms, live replay, batch scan, verified model, validator scenarios, CI action |
| Dec 1 – 6 | Checkpoint #1 submitted | this document |
| Dec 7 – 13 | **v0.5: real weights as input** | replay actual on-chain validator weight vectors through the adversary library, not just synthetic stake |
| Dec 14 – 22 | **Checkpoint #2: working prototype** | published package, README a stranger can follow, live demo |
| Dec 23 – Jan 3 | Holiday buffer | documentation, tutorial, edge cases |
| Jan 4 – 11 | **v1.0: polish and proof** | demo video, published to PyPI |
| Jan 12 | Final submission | repo, video, pitch |

## Evidence the approach works

Everything below came out of the tool. The blocks marked generated are re-run and
rewritten by `make status`, so a number here cannot drift from what the code does
without the build failing.

**The three-tier comparison.** Same suite, same seeds, same evaluator noise — only
the policy differs:

<!-- gen:cp-tiers -->
| scenario | `naive_flat` | `quality_only` | `hardened` |
|---|---|---|---|
| `honest_baseline` | ✅ 0.000 | ✅ 0.000 | ✅ 0.000 |
| `lazy_miner` | ❌ 0.500 | ✅ 0.000 | ✅ 0.000 |
| `weight_copying` | ❌ 1.000 | ❌ 0.959 | ✅ 0.000 |
| `collusion_ring` | ❌ 6.400 | ❌ 3.202 | ✅ 0.000 |
| `sybil_farm` | ❌ 1.000 | ❌ 0.556 | ✅ 0.113 |
| `stale_replay` | ❌ 1.000 | ❌ 0.996 | ✅ 0.000 |
| `noise_flood` | ❌ 0.500 | ❌ 0.121 | ✅ 0.000 |

`naive_flat`: 6 of 7 THROUGH  `quality_only`: 5 of 7 THROUGH  `hardened`: 0 of 7 THROUGH
<!-- /gen:cp-tiers -->

`quality_only` is the load-bearing row: a competent first-pass mechanism — honest
scoring, median of three samples, empty submissions rejected — still loses 5 of 7,
because copying, Sybil farming and replay are *identity* problems, not *quality*
problems. That is precisely the class of bug this tool exists to find.

**The model is verified, not assumed.** Every verdict sits downstream of one
transformation, `incentive[m] = Σ_v(stake_v × weight[v][m]) / Σ_v stake_v`.
`assay fidelity` reconstructs it from live data and compares against what the chain
actually paid:

| Measure | Result |
|---|---|
| Subnets checked | 17 (mainnet, 2026-11-28) |
| Within tolerance (TVD ≤ 0.05) | **16 / 17** |
| Median TVD | **0.001** |

**Real subnet structure, from `assay scan` on 24 subnets:**

| Measure | Result |
|---|---|
| Subnets paying validators only, no miner earning | **7 / 24** |
| Subnets with fewer than 5 paid miners | **6 / 24** |
| Median paid miner count | **3** |

Three shapes worth naming: netuid 15 pays 70 miners and the top one takes 94.9% of
the paid set; netuid 6 pays 163 with a long tail where most earn crumbs; netuids 5,
13 and 22 pay ~97% of registered miners with `gini*` under 0.2. Two of four sampled
subnets in an earlier pass produced their entire commodity from two or three
hotkeys — a supply-structure fact no incentive mechanism can fix, and invisible on
any dashboard that reports emission totals.

**Caveat stated rather than hidden:** `incentive` is a per-epoch quantity. A zero
means "no reward that epoch", not "permanently unpaid". The scan ranks where to
investigate; it does not accuse anyone. Stating that limitation is part of the
pitch's credibility, not a weakness in it.

## Engineering standard

| | |
|---|---|
| Tests | <!-- gen:tests -->1129<!-- /gen:tests --> passing |
| CI | 7 jobs: `verify`, `compat` × 4 (Python 3.10–3.13), `action-selftest`, `action-detects-bad` |
| Runtime dependencies | one (`jinja2`, the share renderer); `bittensor` optional |
| GitHub Action | composite, tested by running it against a mechanism that must pass and one that must fail |
| Falsifiable claim | `assay conformance` checks a pinned ed25519 signature published in the Bittensor docs |

The tool has found three bugs in itself during development, each documented in the
README rather than quietly patched:

1. The `honest_baseline` population had adversaries injected, so it failed on every
   live subnet and made every downstream PASS vacuous.
2. `weight_copying` compared copiers against the mean of all honest miners; on a
   skewed live distribution that denominator collapses and a copier earning full
   freight looked benign.
3. The fidelity reconstruction counted weight rows from hotkeys without a validator
   permit, which never enter consensus. One subnet read TVD 0.37 until the filter
   was added; eight of seventeen had such rows.

A tool that reports its own errors is more trustworthy than one that only reports
yours.

## Go-to-market

**Who pays.** The buyer is a **subnet owner** — 131 live subnets on mainnet, each
with an owner who has capital locked at stake — and secondarily an infrastructure
provider or fund that evaluates subnets before backing them.

**Why now.** The v11 migration means every subnet owner is rewriting the exact code
this tool tests. That window will not be open in a year.

| Tier | What |
|---|---|
| Open source | the library, the conformance suite, the CLI |
| Hosted CI | run on every mechanism PR, report history, regression alerts |
| Audit | a written mechanism review before mainnet launch |

The open-source core is the distribution channel; report history and audits are the
product. This mirrors how security tooling businesses actually work.

**Acquisition.** The Bittensor Discord and subnet-owner channels, plus publishing
scan results — a subnet owner who sees their own netuid ranked low will run the tool.

**Honest risk.** The ceiling is small: 131 subnets is a bounded market, and the
subset that will pay for mechanism testing is smaller still. The defensible answer is
that the same harness generalises to any subnet-like incentive market, and that being
the standard mechanism-testing tool is a better position than being the tenth
monitoring dashboard.

---

*Repository: https://github.com/yu7dan/assay · MIT License*
