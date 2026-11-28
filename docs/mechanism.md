# How assay verifies the Bittensor part

This project is **Track 2 — Developer Tools & Infrastructure**, not a subnet. There
is no mechanism to submit, no netuid, and nothing deployed to testnet. What has to
be verifiable instead is the claim that assay reads real Bittensor data correctly
and models real Bittensor behaviour honestly.

This document states each claim, the code that implements it, and the command that
proves it. Where a claim is a simulation rather than a measurement, it says so.

---

## Claim 1 — The reward model matches the chain

**Claim.** Given real validator weights and real stake, the tool reconstructs each
miner's on-chain `incentive` correctly.

**Implementation.** `src/assay/live.py` — `_expected_incentive()`:

```
incentive[m] = Σ_v (stake_v × weight[v][m]) / Σ_v stake_v
```

summed over validators holding a permit, ignoring weights from hotkeys without one.

**Verification.**

```bash
assay fidelity --netuid 24
```

Measures total variation distance between reconstructed and actual incentive.

**Result, 2026-11-28, 17 mainnet subnets: 16 within TVD ≤ 0.05, median 0.001.**

**Why this is the load-bearing claim.** Every scenario verdict, every scan figure
and every rating sits downstream of this transformation. If it were wrong, nothing
else would mean anything. It is the one part of this project verified against
reality rather than against fixtures.

**The bug this found in itself.** The first version reported TVD 0.37 on netuid 24,
which looked like a chain anomaly. It was the tool: weights from hotkeys **without a
validator permit** were being included. After adding the permit filter, 8 of 17
subnets had such rows. Without this check the tool would have silently produced
wrong incentive estimates and every downstream number would have inherited the error.

---

### The bug this found in itself, second occurrence

`assay run examples/winner_take_all.py` reported **all seven scenarios held, every
value 0.000**, for a mechanism that pays exactly one miner.

Each scenario measured only its own role's share — lazy share, noise share, copier
ratio — and that share was zero because the mechanism weighted one UID. "The
adversary earned nothing" and "almost nobody earned anything" were being treated
as the same fact. The first is a defence; the second is the defect.

Verified now by `INVALID` as a verdict status: a scenario's own assertion holding
is not sufficient for a PASS. If fewer than three UIDs received weight, or one UID
holds more than 55%, the outcome cannot support a pass and the report says so.

```bash
assay run examples/winner_take_all.py   # exits 1, 6 scenarios INVALID
assay run examples/hardened.py          # exits 0, 7 PASS
```

**And the fix was wrong once before it was right.** The first version of the
concentration check used an absolute threshold, which failed a live replay of a
genuinely skewed subnet — a fixture with `0.50 / 0.25 / 0.125 / …` produced a
faithful, concentrated reward and was wrongly rejected. The check had confused
*the subnet is concentrated* with *the mechanism concentrates*. Thresholds now
apply only to synthetic populations; live ones are judged on how much more
concentrated the output is than the input.

## Claim 2 — Reads are read-only

**Claim.** assay never writes to the chain. It holds no wallet, submits no weights,
and requires no stake.

**Implementation.** `src/assay/live.py` uses `bt.Subtensor` for reads only. There is
no `set_weights`, no `add_stake`, no extrinsic construction anywhere in the package.

**Verification.**

```bash
grep -rn "set_weights\|add_stake\|submit_extrinsic\|compose_call" src/ || echo "none"
```

Running it on this repository prints nothing.

**Why it matters.** A tool that audits incentive mechanisms and can also move stake
is a tool whose findings cannot be trusted to be disinterested. Read-only is a design
constraint with a security consequence, not a convenience.

---

## Claim 3 — Adversarial testing is a simulation, and is labelled as one

**Claim, stated precisely.** `assay run` executes a mechanism against seven
adversarial strategies in a deterministic simulated environment. It finds
*mechanism design* defects. It does **not** run on-chain code and cannot discover
defects that only appear under real chain conditions.

**Implementation.** `src/assay/runner.py`, `src/assay/scenarios.py`,
`src/assay/population.py`. The mechanism under test is a Python adapter with
`evaluate(batch) -> list[float]`; the runner supplies adversarial batches and compares
the resulting reward distribution to a pre-adversary baseline.

**Verification.**

```bash
make probe                        # four mechanisms, four expected outcomes
assay run examples/hardened.py    # must hold
assay run examples/winner_take_all.py  # must fail the gate
```

Both directions matter. A suite that only shows a good mechanism passing could be
measuring nothing; the same suite must reject a mechanism whose defect is
unambiguous. `winner_take_all.py` exists for exactly this, and CI asserts it fails.

**What is not simulated.** Stake dynamics, emission, bonds, immunity periods,
real latency distributions, and validator non-determinism. These are out of scope
and listed again in `docs/limits` on the website and in the README.

---

## Claim 4 — Conformance is verified against published vectors, or says it is not

**Claim.** The `btauth/1` signed-request format this tool emits matches the published
test vectors byte-for-byte.

**Implementation.** `src/assay/conformance.py`.

**Verification.**

```bash
assay conformance
```

**The bug this found in itself.** The first version printed *"all checks held"* while
4 of 6 checks had been **SKIPped** — the signature vectors were absent, so nothing
was actually verified. A pass was being claimed for work not done. It now prints
`N passed, M skipped — NOT verified` and names the extra needed to actually verify,
and a real FAIL still takes precedence over any number of SKIPs.

This is the failure mode that motivated the project: a green check that means
nothing is worse than no check, because someone will deploy on it.

---

## Claim 5 — Consensus modelling separates what a mechanism owns

**Claim.** A mechanism is responsible for what it does under honest inputs / and what it does with hostile validators is a **different** question, which must not be collapsed into the first.

**Implementation.** `src/assay/validator_scenarios.py` — three scenarios:

| scenario | gate? | why |
|---|---|---|
| `WeightConcentration` | **yes** | the mechanism itself concentrates weights; no hostile validator required |
| `ValidatorOutlier` | no | informational — a validator being wrong is not the mechanism's defect |
| `ValidatorCapture` | no | informational — detects a zero-work miner being paid |

**Verification.**

```bash
assay consensus examples/winner_take_all.py   # must fail
assay consensus examples/hardened.py          # must hold
make consensus                                # both
```

**Two measurement bugs this found.**

1. `capture_multiple` returned `0.0` when a miner's fair share was zero, so the
   scenario **passed vacuously against exactly the zero-work miner it existed to
   catch**. It now returns `inf`.
2. Concentration was averaged across rounds, so winner-take-all read as 37.5% and
   slipped under the 0.60 gate. It now measures the **worst round**, because an
   average of a defect is how defects hide.

And one scenario was **deleted** rather than shipped: `mechanism_agreement` scored
four different mechanisms at 0.250 each, i.e. it had become a constant. A scenario
that cannot discriminate is not coverage, it is the appearance of coverage.

---

## What a reader should conclude

| claim | status |
|---|---|
| reads Bittensor data correctly | **verified** against the chain, 17 subnets, median TVD 0.001 |
| never writes to the chain | **verified** by absence of write calls |
| finds mechanism-design defects | **demonstrated** on four reference mechanisms, one of which it rejects |
| models hostile validators | **demonstrated** in simulation, with the mechanism's own responsibility separated from the validator's |
| makes a subnet safer | **not proven.** No subnet has been changed by this tool. |

That last row is the honest one and appears in the README too. A tool that
overstates its coverage is worse than no tool, because the overstatement is what
gets relied on.

---

## Code map

| file | responsibility |
|---|---|
| `live.py` | chain reads, metagraph snapshots, incentive reconstruction |
| `scan.py` | batch profiling, supply-structure metrics |
| `history.py` | append-only observation log, trend reading |
| `rate.py` | structural score composition, ceilings |
| `scenarios.py` | seven miner-side adversarial scenarios |
| `validator_scenarios.py` | three validator-side scenarios |
| `consensus.py` | stake-weighted aggregation |
| `conformance.py` | `btauth/1` wire-format check |
| `runner.py` | executes an adapter against scenarios |
| `report.py` | renders a run |
