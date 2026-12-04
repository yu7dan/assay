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
assay history --record --full-network  # append today's observation
```

Without the `chain` extra the package still installs and all
<<<<<<< HEAD
<!-- gen:tests -->744<!-- /gen:tests --> tests still pass — the four chain-dependent
=======
<!-- gen:tests -->741<!-- /gen:tests --> tests still pass — the four chain-dependent
>>>>>>> 4f8374d (guards: the regression test actually runs the command, and the count follows it)
tests SKIP rather than fail, and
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
| **15** | ORO | 70 | **94.9%** | 0.950 | one uid holds 94.9% — a designated slot, see §2.2.1 |
| **6** | Numinous | 163 | 7.6% | 0.895 | no single dominant miner, but a long tail earning crumbs |
| **4** | Targon | 2 | 71.5% | 0.215 | the commodity comes from two hotkeys |
| **24** | ms.computer | 958 | 0.8% | 0.598 | 1024 UID slots, 93.6% of registered miners earn |
| **5** | Hone | 239 | 0.7% | 0.197 | broad and even — what a healthy subnet looks like |
| **22** | Desearch | 240 | 0.8% | 0.092 | broad and even |

**netuid 15 and netuid 6 are the two that matter.** They have almost the same
`gini*` (0.950 vs 0.895) and completely different shapes: 15 is one slot holding
almost everything with a thin ladder under it, 6 is a crowd where nobody
dominates and most earn crumbs. A single concentration number cannot tell those
apart, which is why `rate` reports components rather than one score.

What it cannot tell you is *why*, and this document used to answer that anyway:
it called 15 "one operator taking almost the entire paid set". Nobody measured
who that operator is. §2.2.1 is what the subnet's own code says instead.

#### 2.2.1 Why netuid 15's 94.9% is a design, not a capture

A concentration number describes a payout split. It does not say whether a miner
*won* that share or was *handed* it. On 15 the difference is decisive, and both
halves are checkable by anyone.

**What the chain read shows.** `assay live --netuid 15`, block 9623724,
2026-12-01. The table above is the 2026-11-28 scan, which counted 70 paid; this
read counts 78. Different dates, and the 2026-11-28 number stays as recorded.

| uid | share of the paid set | note |
|---|---|---|
| **77** | **94.85%** | one UID; emission 139.914 |
| 77 others | 5.15% | ladder from 0.1358% down to 0.00153%; first:last **89:1** |
| **0** | **0.000%** | incentive `0.0`, emission `0.0`, stake 431.9 |

**What the subnet's code says.** `subnet/validator/weight_distribution.py` in
[ORO-AI/oro](https://github.com/ORO-AI/oro), read 2026-12-01. The weight is a
u16 vector built from three parts, not from a scoring curve:

- **the top slot** goes to the admin-designated "current top for emissions"
  (`/v1/public/top`) and is pinned at `U16_MAX = 65535`. With no eligible
  designation that share is not handed to rank-1 of the race — it burns.
- **the burn slot** is uid 0, and gets `round(t_burn * total) - tail_sum`,
  clamped at zero: what the tail does not consume.
- **the tail** is the survivor set — every qualifier that finished and was
  neither eliminated nor discarded — weighted `M, M-1, …, 1` in rank order. Its
  stated purpose is deregistration protection: a survivor has to keep
  `Emission > 0` to survive `get_neuron_to_prune` after its immunity period.

In the low-burn branch the top is pinned at `U16_MAX` and the burn clamps to
zero, so the top slot normalises to `65535 / (65535 + tail_sum)` — 94.85%
against a 5.15% tail. All three predictions land on the read: one slot near the
u16 maximum, uid 0 at exactly zero, and a monotone ladder carrying the rest.

Every figure above is re-derived from the committed read by
`tests/test_sn15_evidence.py` (`tests/data/sn15-9623724.json`), which also
fails if the numbers stop appearing in this document.

**What this does not establish.** The deployed `t_burn` is not recoverable from
on-chain incentive: the repo's comment cites 0.75 / 0.25 as the current split
while the vector read here is ≈0.95 / 0.05, so either that comment or the
deployed config is out of date and this document cannot say which. The exact
integers do not survive Yuma consensus, which is why the ladder's ratio is 89:1
and not the 77:1 a clean 77-entry taper would give. And nothing here says who
operates uid 77 — assay reads weights, not identities.

What survives is the part the old wording got wrong. 94.9% is one **slot**, and
the mechanism puts it there on purpose; the other 77 UIDs are held at a positive
but near-zero emission so they are not pruned between races. Reading that as a
miner capturing a pool is a claim about intent that a weight vector cannot
support — which is the same objection this tool raises against subnet code.

### 2.3 The observed series

`assay history` was developed against **netuid 8 (Vanta)** and **netuid 64
(Chutes)** — small enough to read in full, active enough to change. The recorder
has since moved to a panel chosen by size rather than by what the project finds
interesting: `assay history --record --full-network` twice a day from launchd
(`io.as2ay.history`), so the panel grows with the network instead of being a
number that falls behind it. (Before 0.9.47 the recorder asked for `--top 130`,
which was the whole network on the day it was written and one subnet short of it
two days later.)

**As of block 9,626,349 (2026-12-01T10:17Z)**: 31 subnets in the store, 152 chain
reads, 5 full passes over the same 30-subnet panel, window **2026-11-28T16:04Z →
2026-12-01T10:17Z** (2.8 days at the widest). 30 subnets carry five observations;
64 (Chutes) carries one ad-hoc read taken before the panel was set and is reported
as a point count with no direction.

Those counts move every twelve hours, so treat the block height above — not the
paragraph — as the identifier for this measurement. `reports/structure-<date>.md`
regenerates them from the store and prints its own coverage block — and every row
of its table carries the two blocks that row's own values were read at, which is
the pair to quote for a single subnet. A number quoted from here without a block
is a number from whenever this was typed.

That window is wide enough to read a direction and not wide enough to call it a
trend — which is why the report never uses the word. Over it: 13 subnets moved;
6 finished with the same paid count and a share the reading calls no direction;
2 gained paid miners while the share held; 3 paid exactly one miner on every
read; and 6 paid no miner on any read. The last two are broken out of the 6
"held" because neither measured a structure: a paid set of one has a top-1 of
1.0 by definition, and a paid set of zero has no top-1 at all. The dated
artifacts are the point, and every printed figure comes out of the CSV:

| file | what it is |
|---|---|
| `reports/structure-<date>.md` | the report, dated |
| `reports/structure-<date>.html` | the same page, standalone |
| `reports/series-<date>.csv` | one row per chain read — the evidence |
| `reports/series-<date>.columns.md` | the column dictionary for that CSV |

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
make fidelity     # the reward model against SN64's live weights, one subnet per run
make rate         # structural scores across the largest subnets
make track        # record today, then read the trend back
```

The exact figures above will drift as the network changes — that is the point of
`assay history`. What should not drift is the direction of the findings: most
subnets pay validators only, the median paid miner count is in single digits,
and the two most concentrated subnets are concentrated for opposite reasons —
15 by one designated slot, 6 by a long tail.
