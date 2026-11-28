# assay — status

Owner: [@yu7dan](https://github.com/yu7dan) · Repo: [github.com/yu7dan/assay](https://github.com/yu7dan/assay)
Last updated: 2026-11-28 · v0.2

---

## One line

`assay` tells a Bittensor subnet owner whether their incentive mechanism pays for
work or pays for gaming — by running a library of scripted adversaries against
their scoring logic.

## Where it stands

| | |
|---|---|
| Version | v0.2 (adversary library + live chain + batch scan) |
| Tests | 58 passing |
| CI | green on Python 3.10 / 3.11 / 3.12 / 3.13 |
| Runtime deps | none (bittensor is an optional extra) |
| License | MIT |
| Commands | `run` · `list` · `live` · `scan` · `conformance` · `init` |

**Verify it in three commands:**

```bash
cd assay && make install
make test     # 58 tests
make probe    # three reference mechanisms, side by side
```

## Evidence A — the three-tier comparison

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

Individual shapes:

| netuid | subnet | paid miners | top-1 share | gini* | reading |
|---|---|---|---|---|---|
| 15 | ORO | 70 | **94.9%** | 0.950 | one miner takes almost all |
| 6 | Numinous | 163 | 7.6% | 0.895 | long tail, most earn crumbs |
| 4 | Targon | 2 | 71.5% | 0.215 | thin supply |
| 24 | ms.computer | 958 | 0.8% | 0.598 | 1024 slots, 93.6% paid |
| 5 | Hone | 239 | 0.7% | 0.197 | healthy |
| 22 | Desearch | 240 | 0.8% | 0.092 | healthy |

Caveat that must travel with this table: `incentive` is per-epoch. A zero means
"earned nothing in this epoch", not "permanently unpaid". The scan ranks where to
investigate; it does not accuse anyone.

## Evidence C — btauth/1 conformance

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
- [x] CI gate that fails if a known-bad mechanism ever starts passing
- [x] Python 3.10–3.13 matrix

## What's next

| # | Task | Why it matters |
|---|---|---|
| [#1](https://github.com/yu7dan/assay/issues/1) | read actual weights from the chain | closes the gap between "modelled" and "real consensus" |
| [#2](https://github.com/yu7dan/assay/issues/2) | stake-weighted + validator-permit scenarios | stake decides whose vote matters; not modelled yet |
| [#4](https://github.com/yu7dan/assay/issues/4) | reusable GitHub Action | the adoption path |
| [#5](https://github.com/yu7dan/assay/issues/5) | publish to PyPI | `uvx assay-bittensor` vs "clone this" |
| [#3](https://github.com/yu7dan/assay/issues/3) | ~~batch report~~ | **done in v0.2** |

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
| 25% | Technical execution & reliability | 58 tests, 4-version CI matrix, objective conformance oracle, exit-code gate |
| 15% | Developer experience | 10-line adapter, `assay init` scaffold, JSON/markdown output |
| 15% | Interoperability & extensibility | plain Python protocol; wraps any existing reward function |
| 10% | Problem relevance | official v11 template archived, no replacement exists |
| 10% | Originality | nothing else tests incentive mechanisms adversarially |

## Judgement calls I made, and why

1. **No Docker.** A local chain needs admin rights this machine does not grant,
   and it is unnecessary: mainnet and testnet are both reachable read-only, so
   replay runs on real data instead of a simulation. Fewer dependencies, stronger
   claim.
2. **The scan metric was rebuilt.** The first version measured participation
   (how many registered UIDs earn), which is structural on this network and
   produced identical verdicts for every subnet. It now measures supply.
3. **Findings are framed as observations, not accusations.** A zero incentive is
   a per-epoch fact. Nothing here attributes intent to an operator, and every
   output carries that caveat.
