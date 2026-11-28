# Subnets assay has touched

Every netuid listed here was read from Bittensor mainnet (`finney`) during
development, on the dates shown. Nothing in this file is estimated.

> **`incentive` is a per-epoch quantity.** A miner with `incentive == 0` earned
> nothing *in that epoch*; it does not mean permanently unpaid. Every number
> below is a snapshot, not a verdict about a subnet's quality.

---

## 1. How assay reaches a subnet

assay does not run on-chain code and does not submit weights. It has two
read-only paths:

| path | what it reads | requires |
|---|---|---|
| **metagraph** | `incentive`, `stake`, `validator_permit`, `emission`, `weights` for every UID | `assay-bittensor[chain]` (bittensor ≥ 11 + python-socks) |
| **saved snapshot** | the same, serialised to JSON — for CI where the chain is unreachable | nothing |

Both paths are the same data. `--snapshot` exists so a test suite can replay a
real subnet without network access, which is what the CI workflow does.

```bash
pip install 'assay-bittensor[chain]'   # adds bittensor >= 11 and python-socks
assay live   --netuid 64               # read a subnet now
assay rate   --top 12                  # read twelve, score their supply shape
assay history --record --top 24        # append today's observation
```

Without the `chain` extra the package still installs and all 174 tests still
pass — the four chain-dependent tests SKIP rather than fail, and
`assay conformance` reports `N passed, M skipped — NOT verified` instead of
claiming a pass it did not earn.

---

## 2. Subnets used as evidence

These were chosen because they are **the largest** subnets, not because they are
the worst. Reading them was the point; finding defects in them was not.

### 2.1 Verified reward model — 17 subnets

`assay fidelity` reconstructs each miner's on-chain `incentive` from real
validator weights and real stake:

```
incentive[m] = Σ_v (stake_v × weight[v][m]) / Σ_v stake_v
```

Result on **2026-11-28**, across **17 mainnet subnets**: **16 of 17 within
TVD ≤ 0.05, median TVD 0.001.**

This matters because every verdict the tool issues sits downstream of that
transformation. It is verified against what the chain actually paid, not assumed.

Every verdict assay produces about a *mechanism* is a simulation. The one claim
that is not a simulation is this reconstruction, and it is tested against
reality.

### 2.2 Supply-structure scan — 24 subnets

`assay scan --top 24` on **2026-11-28**:

| measure | result |
|---|---|
| subnets paying validators only, no miner earning | **7 of 24** |
| subnets with fewer than 5 paid miners | **6 of 24** |
| median paid miner count | **3** |
| median `gini*` among paid sets | **0.219** |

Individual shapes worth naming:

| netuid | subnet | paid miners | top-1 share | `gini*` | what it shows |
|---|---|---|---|---|---|
| **15** | ORO | 70 | **94.9%** | 0.950 | one operator takes almost the entire paid set |
| **6** | Numinous | 163 | 7.6% | 0.895 | no single dominant miner, but a long tail earning crumbs |
| **4** | Targon | 2 | 71.5% | 0.215 | the commodity comes from two hotkeys |
| **24** | ms.computer | 958 | 0.8% | 0.598 | 1024 UID slots, 93.6% of registered miners earn |
| **5** | Hone | 239 | 0.7% | 0.197 | broad and even — what a healthy subnet looks like |
| **22** | Desearch | 240 | 0.8% | 0.092 | broad and even |

**netuid 15 and netuid 6 are the two that matter.** They have almost the same
`gini*` (0.950 vs 0.895) and completely different causes: 15 is one operator
taking 95%, 6 is a long tail where most earn almost nothing. A single
concentration number cannot tell those apart, which is why `rate` reports
components rather than one score.

### 2.3 Subnets used for trend development

`assay history` was developed against **netuid 8 (Vanta)** and **netuid 64
(Chutes)** — small enough to read in full, active enough to change.

**As of 2026-11-29 each has exactly one observation.** A trend requires three.
This is stated here rather than hidden because the trend feature is currently
unexercised on real data: the code is tested against synthetic series, and the
first real three-point trend will not exist until roughly **2026-12-06**.

---

## 3. What assay does NOT integrate with

Stated so a reader does not overestimate coverage:

| not done | why it matters |
|---|---|
| **No weight submission.** assay never writes to the chain. | It cannot be a validator. It reads and simulates. |
| **No mechanism source ingestion.** It does not fetch a subnet's repo. | You supply the mechanism as a Python adapter. It cannot audit code you have not given it. |
| **No testnet.** All reads are mainnet. | The tool is an observer; there is nothing to deploy to testnet. |
| **No stake, no emission, no bonds, no immunity periods.** | Consensus modelling uses stake as a *weight*, not as an economic simulation. |
| **No per-subnet domain logic.** | The scenario library is generic. A subnet whose commodity has a domain-specific exploit needs an adapter that knows about it. |

---

## 4. Reproducing any of this

```bash
git clone https://github.com/yu7dan/assay && cd assay
make install
make fidelity     # the 17-subnet reward-model check
make rate         # structural scores across the largest subnets
make track        # record today, then read the trend back
```

The exact figures above will drift as the network changes — that is the point of
`assay history`. What should not drift is the direction of the findings: most
subnets pay validators only, the median paid miner count is in single digits,
and the two most concentrated subnets fail for opposite reasons.
