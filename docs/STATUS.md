# assay — status

Owner: [@yu7dan](https://github.com/yu7dan) · Repo: [github.com/yu7dan/assay](https://github.com/yu7dan/assay)
Last updated: 2026-11-28

---

## What this is, in one line

`assay` tells a Bittensor subnet owner whether their incentive mechanism pays for
work or pays for gaming — by running a library of scripted adversaries against
their scoring logic.

## Where it stands

| | |
|---|---|
| Version | v0.1 + live-chain replay |
| Tests | 42 passing |
| CI | green on Python 3.10 / 3.11 / 3.12 / 3.13 |
| Runtime deps | none (bittensor is an optional extra) |
| License | MIT |

**Verify it yourself, three commands:**

```bash
cd assay && make install
make test          # 42 tests
make probe         # three reference mechanisms, side by side
```

## The evidence it produces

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

`quality_only` is the row that matters: it is what a competent engineer writes
first — honest scoring, median of three samples, empty submissions rejected — and
it still loses 5 of 7, because copying, Sybil farming and replay are *identity*
problems, not *quality* problems.

## Real subnet data

Read 2026-11-28, block 9,604,793 via `assay live`:

| netuid | subnet | registered miners | earning this epoch | top-5 share | gini |
|---|---|---|---|---|---|
| 1 | Apex | 246 | 3 (1.2%) | 100% | 0.989 |
| 4 | Targon | 242 | 2 (0.8%) | 100% | 0.994 |
| 8 | Vanta | 240 | 18 (7.5%) | 41.3% | 0.943 |
| 64 | Chutes | 238 | 13 (5.5%) | 64.6% | 0.965 |

Caveat that must travel with this table: `incentive` is per-epoch, so a zero
means "earned nothing in this epoch", not "will never earn". The honest reading
is that an observer cannot distinguish idle from squeezed-out from
badly-timed-snapshot — which is exactly the gap the tool fills.

## What's built

- [x] 7-scenario adversary library with one-sided assertions
- [x] `honest_baseline` guard against vacuously passing a null mechanism
- [x] `btauth/1` conformance, ed25519 signature verified byte-for-byte against
      the published golden vectors, plus tamper / wrong-receiver / sr25519 cases
- [x] three reference mechanisms at three quality tiers
- [x] live metagraph replay (`--netuid`, `--snapshot`), offline-testable
- [x] CI gate that fails if a known-bad mechanism ever starts passing
- [x] Python 3.10–3.13 matrix

## What's next

Tracked as [issues](https://github.com/yu7dan/assay/issues):

1. [#1](https://github.com/yu7dan/assay/issues/1) read actual weights from the chain
2. [#2](https://github.com/yu7dan/assay/issues/2) stake-weighted and validator-permit scenarios
3. [#3](https://github.com/yu7dan/assay/issues/3) batch report ranking subnets by structural fragility
4. [#4](https://github.com/yu7dan/assay/issues/4) reusable GitHub Action with PR comment
5. [#5](https://github.com/yu7dan/assay/issues/5) publish to PyPI

## Hackathon context

2026 Bittensor Global Hackathon, Track 2 (Developer Tools & Infrastructure).
$3,000 pool, $1,500 first. Submission closes 2027-01-12 23:59 UTC+8.

| Deadline | What |
|---|---|
| **2026-12-01 → 12-06** | Checkpoint #1: project proposal (Typeform) |
| 2026-12-07 → 12-18 | Phase 3 core building sprint |
| **2026-12-14 → 12-22** | Checkpoint #2: working prototype |
| 2027-01-12 | Final submission: repo, demo video, pitch |

Track 2 judging weights, and where this project sits against each:

| Weight | Criterion | How assay answers it |
|---|---|---|
| 25% | Practical utility & impact | saves a subnet owner the weeks it takes to discover they're being farmed |
| 25% | Technical execution & reliability | 42 tests, 4-version CI matrix, objective conformance oracle |
| 15% | Developer experience | `pip install -e ".[chain]"`, one command, exit codes for CI |
| 15% | Interoperability & extensibility | plain Python protocol; wraps any existing reward function in ~10 lines |
| 10% | Problem relevance | the official subnet template is archived and incompatible with v11 |
| 10% | Originality | nothing else tests incentive mechanisms adversarially |
