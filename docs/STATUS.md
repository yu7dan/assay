# assay — status

Owner: [@yu7dan](https://github.com/yu7dan) · Repo: [github.com/yu7dan/assay](https://github.com/yu7dan/assay)
Last updated: 2026-11-28 · v0.4

---

## One line

`assay` tells a Bittensor subnet owner whether their incentive mechanism pays for
work or pays for gaming — by running a library of scripted adversaries against
their scoring logic.

## Where it stands

| | |
|---|---|
| Version | v0.4 |
| Tests | 129 passing |
| CI | 7 jobs green: `verify`, `compat` × 4 (Python 3.10–3.13), `action-selftest`, `action-detects-bad` |
| Runtime deps | none (bittensor is an optional extra) |
| License | MIT |
| Commands | `run` · `consensus` · `list` · `live` · `scan` · `fidelity` · `conformance` · `report` · `init` |
| GitHub Action | composite, self-tested on GitHub |

**Verify it in three commands:**

```bash
cd assay && make install
make test     # 129 tests
make probe    # three reference mechanisms, side by side
```

## Evidence A — three-tier comparison

Same suite, same seeds, same evaluator noise — only the policy differs:

| scenario | `naive_flat` | `quality_only` | `hardened` |
|---|---|---|---|
| honest_baseline | ✅ | ✅ | ✅ |
| lazy_miner | ❌ 0.500 | ✅ 0.000 | ✅ 0.000 |
| weight_copying | ❌ 1.000 | ❌ 0.958 | ✅ 0.000 |
| collusion_ring | ❌ 6.40× | ❌ 3.20× | ✅ 0.00× |
| sybil_farm | ❌ 1.000 | ❌ 0.551 | ✅ 0.067 |
| stale_replay | ❌ 1.000 | ❌ 0.996 | ✅ 0.000 |
| noise_flood | ❌ 0.500 | ❌ 0.121 | ✅ 0.000 |

`quality_only` is the load-bearing row: a competent first-pass mechanism — honest
scoring, median of three samples, empty submissions rejected — still loses 5 of 7.

## Evidence B — 24 real subnets

`assay scan --top 24`, 2026-11-28:

| | |
|---|---|
| subnets paying validators only (no miner earned) | **7 / 24** |
| subnets with thin supply (<5 paid miners) | **6 / 24** |
| median paid miner count | **3** |
| median `gini*` among paid sets | **0.219** |

| netuid | subnet | paid miners | top-1 share | gini* | reading |
|---|---|---|---|---|---|
| 15 | ORO | 70 | **94.9%** | 0.950 | one miner takes almost all |
| 6 | Numinous | 163 | 7.6% | 0.895 | long tail, most earn crumbs |
| 4 | Targon | 2 | 71.5% | 0.215 | thin supply |
| 24 | ms.computer | 958 | 0.8% | 0.598 | 1024 slots, 93.6% paid |
| 5 | Hone | 239 | 0.7% | 0.197 | healthy |
| 22 | Desearch | 240 | 0.8% | 0.092 | healthy |

Caveat that must travel with this table: `incentive` is per-epoch. A zero means
"earned nothing in this epoch", not "permanently unpaid".

## Evidence C — the model is verified

`assay fidelity` reconstructs on-chain incentive from real validator weights and
real stake, then measures the distance from what the chain actually paid:

```
incentive[m] = Σ_v (stake_v × weight[v][m]) / Σ_v stake_v
```

**17 mainnet subnets, 2026-11-28: 16 within TVD ≤ 0.05, median 0.001.**

This matters because every verdict the tool produces sits downstream of that
transformation. It is now verified against reality rather than assumed.

### The bug that check found in itself

The first version reported **TVD 0.37** on netuid 24 and it looked like a
topology difference worth documenting. It was a bug: the chain stores a weight
row for *any* hotkey that submits one, but a row from a hotkey **without a
validator permit** never enters consensus. One non-permitted hotkey held 37% of
that subnet's stake with a full weight vector.

Filtering to permit-holders took it from 0.37 to **0.0054**. Eight of the 17
subnets had such rows — the common case, silently corrupting an innocent-looking
number.

## Evidence D — validator-side: what is and is not the mechanism's fault

`assay consensus` runs the mechanism once per validator and combines the results
by stake. Three behaviours: honest, outlier, copier.

| Scenario | Gated? | Result on the reference population |
|---|---|---|
| `weight_concentration` | **yes** | `winner_take_all` takes **100%** → FAIL; healthy mechanisms ~12–18% → PASS |
| `validator_outlier` | no | 1 of 6 validators holding 1/6 stake hands **0.167** of emission to a zero-work miner |
| `validator_capture` | no | 40% outlier + 20% copier (never runs the code) = **0.600** of emission |

Two of three are informational and always will be: a hostile validator overwrites
the result *after* the mechanism runs. No scoring rule prevents it. What the
numbers buy is a price on a given stake distribution.

The copier is the cheapest capture available — consensus is stake-weighted, so a
validator that resubmits someone else's vector contributes its stake to that
judgement without producing an opinion of its own.

### A scenario I wrote, then deleted

`mechanism_agreement` compared two honest validators' top choice. Four
mechanisms from naive to hardened scored identically, because the outcome is
governed by the population's quality gap relative to evaluator noise — not by
anything the mechanism does. A test that cannot separate broken from good is
worse than no test, because it implies coverage it does not have.

Its one mechanism-owned fragment survives as a measurement: sensitivity to
evaluator noise (TVD between σ=0.10 and σ=0.25 runs) is 0.000 for `naive_flat`,
0.110 for median-of-3, 0.184 for a single sample. Real, but not strong enough
to gate across all mechanism shapes.

## Evidence D — btauth/1 conformance

`assay conformance` verifies the v11 signed-request format against the golden
vectors published in the docs, including the pinned ed25519 signature checked
byte-for-byte. Correctness there is not a matter of opinion.

## What's built

- [x] 7-scenario adversary library with one-sided assertions
- [x] `honest_baseline` guard against vacuously passing a null mechanism
- [x] `btauth/1` conformance (ed25519 golden signature, tamper, wrong-receiver, sr25519)
- [x] three reference mechanisms at three quality tiers
- [x] live metagraph replay (`--netuid`, `--snapshot`), offline-testable
- [x] batch scan with supply-structure ranking
- [x] fidelity check verifying the weights-into-rewards model
- [x] composite GitHub Action, self-tested against a passing and a failing mechanism
- [x] `assay report` for re-rendering saved runs
- [x] CI gate that fails if a known-bad mechanism ever starts passing
- [x] Python 3.10–3.13 matrix

## What's next

| # | Task | Why it matters |
|---|---|---|
| [#5](https://github.com/yu7dan/assay/issues/5) | publish to PyPI | needs the owner's PyPI account — **blocked on a human** |

All engineering issues are closed. The remaining work is the demo video and the
two Typeform checkpoints, both of which need the owner.

## Hackathon context

2026 Bittensor Global Hackathon, Track 2 (Developer Tools & Infrastructure).
$3,000 pool, $1,500 first. Submission closes 2027-01-12 23:59 UTC+8.

| Deadline | What | Status |
|---|---|---|
| 2026-12-01 → 12-06 | Checkpoint #1: project proposal | draft ready: [08-checkpoint-1-proposal.md](08-checkpoint-1-proposal.md) |
| 2026-12-07 → 12-18 | Phase 3 core building sprint | — |
| 2026-12-14 → 12-22 | Checkpoint #2: working prototype | — |
| 2027-01-12 | Final: repo, demo video, pitch | — |

### Track 2 scoring self-check

| Weight | Criterion | How assay answers it |
|---|---|---|
| 25% | Practical utility & impact | one command instead of "deploy and watch", with a named fix per failure |
| 25% | Technical execution & reliability | 89 tests, 4-version CI matrix, self-tested action, verified model, conformance oracle |
| 15% | Developer experience | 10-line adapter, `assay init` scaffold, JSON/markdown, CI in 5 lines |
| 15% | Interoperability & extensibility | plain Python protocol; composite action; wraps any existing reward function |
| 10% | Problem relevance | official v11 template archived, no replacement exists |
| 10% | Originality | nothing else tests incentive mechanisms adversarially |

## Judgement calls I made, and why

1. **No Docker.** A local chain needs admin rights this machine does not grant,
   and it is unnecessary: mainnet and testnet are both reachable read-only, so
   replay runs on real data instead of a simulation.
2. **The scan metric was rebuilt.** The first version measured participation,
   which is structural on this network and produced identical verdicts for every
   subnet. It now measures supply.
3. **The fidelity check shipped a bug and then caught it.** Documented rather
   than quietly fixed — a tool that reports its own errors is more trustworthy
   than one that only reports yours.
4. **Findings are framed as observations, not accusations.** A zero incentive is
   a per-epoch fact. Nothing here attributes intent to an operator.
