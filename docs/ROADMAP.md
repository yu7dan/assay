# Roadmap and positioning

This document exists so that two things are never confused: **what is being
submitted to a hackathon this week**, and **what this is meant to become**.
Both are true at once, and saying so plainly is cheaper than letting a reader
guess.

---

## What it is, stated once

`assay` is a testing tool for Bittensor subnet incentive mechanisms.

It is **developer infrastructure** — the same category as a linter, a fuzzer, or a
CI gate. It does not hold funds, does not run validators, does not custody
anything, and does not have a token. It reads the chain and reports.

Hackathon track: **Track 2, Bittensor Developer Tools & Infrastructure.**

---

## Why the distinction matters

A tool that audits incentive design is only useful if it is trusted. Trust comes
from being boring, verifiable, and honest about its own gaps:

- Every claim in the README is either reproducible from the repo or attributed to
  a published source.
- The tool has found three bugs in itself during development, and all three are
  documented rather than quietly patched.
- `assay conformance` checks against a signature published in the Bittensor docs.
  That is a falsifiable claim, not a marketing one.

Boring is the feature. Everything below follows from it.

---

## Stages

### Stage 1 — the tool (current)

**Shipped:**

| capability | what it answers |
|---|---|
| `assay run` | does my mechanism survive six scripted adversaries and an honest baseline? |
| `assay consensus` | what can a hostile validator do to it? |
| `assay scan` | which subnets look structurally fragile right now? |
| `assay live` | what does one real subnet look like? |
| `assay fidelity` | is the tool's model of rewards actually correct? |
| `assay conformance` | does `btauth/1` match the published vectors? |
| GitHub Action | run it on every mechanism PR, fail on regression |

**Evidence:** the test count on [`STATUS.md`](STATUS.md) — not repeated here, because
this line said "132 tests" for five releases after the suite had tripled — across
Python 3.10–3.13, on PyPI, reward model verified against 17 mainnet subnets (median
TVD 0.001).

**What is not proven:** that any subnet has been made safer by it. No real users
yet. That is the gap between "works" and "matters".

### Stage 2 — history (next)

Right now `scan` produces a snapshot. A snapshot answers "what does this subnet
look like"; it cannot answer "is it getting better or worse", which is the
question that matters to anyone deciding whether to depend on a subnet.

Storing snapshots and diffing them turns:

- *"netuid 15 has a paid-set gini of 0.95"* (a fact about one moment)

into:

- *"netuid 15's supply base has been concentrated for six weeks and the top-1
  share is rising"* (an observation about a trend)

That is the foundation everything later sits on, and the data is already being
fetched — it is not being kept.

Concretely, three questions a time series can answer that a snapshot cannot:

1. Is the number of **paid** miners growing or shrinking?
2. Is the top-1 share rising (capture) or falling (diversification)?
3. Are **new** UIDs earning each period, or is the paid set closed?

These are structural facts. They are not price predictions, and this project
should never produce price predictions.

### Stage 3 — real inputs instead of modelled ones

Today, validator stake is configured by hand in scenarios. The next step is to
read actual on-chain weight vectors from a specific subnet and replay them as
adversarial input.

This closes the last gap between "modelled" and "real" in the attack path. After
that, a run against a live netuid is measuring that subnet, not a stand-in for it.

### Stage 4 — the operational product

Only worth building if stages 1–3 find users:

- **Hosted CI** — run on every mechanism PR, keep report history, alert on regression
- **Mechanism audits** — a written review before a subnet launches on mainnet

These are ordinary software businesses: someone has a problem, pays money to make
it go away. No token required.

---

## On tokens and financial exposure

Written down because it will come up, and because being vague about it would
undermine the credibility the tool needs.

**There is no token, and none is planned during the hackathon period.**

The reasoning is not modesty, it is consistency:

1. **The product is an incentive-design auditor.** Launching a token is launching
   an incentive design. Doing both at once invites the obvious question — *how is
   yours* — at the exact moment the tool has no track record to answer with.
2. **There is nothing to capture yet.** A token needs a reason to hold value. Open
   source, free, zero users, zero revenue is not that reason. A token issued on
   that footing has one source of value: the next buyer.
3. **It would cost the thing that is scarcest.** The audience is subnet owners and
   infrastructure funds — technical people who read a project by its repo. A
   testing tool that suddenly ships a token reads as a change of subject.
4. **Regulatory exposure is personal.** Token issuance with investment framing is a
   real legal risk in many jurisdictions, and it lands on individuals, not on a
   repository.

### The legitimate version of the same intuition

Bittensor is a network where **subnet tokens are the instruments**, and selecting
good subnets is the core skill. That is a real thing to be interested in.

If, after stages 1–3, `assay` produces a defensible view on which subnets have a
widening vs narrowing supply base, then that judgement has financial meaning
without issuing anything:

- hold TAO
- stake into subnets the analysis favours
- publish the method so the record is auditable

That is **analysis expressed through existing instruments**, not a new token. It
requires no white paper, no fundraising, and no community management — and it
cannot be faked, because the track record either exists or it does not.

The distinction that matters: *"this subnet's supply base is narrowing"* is a
verifiable observation. *"this subnet will go up"* is not, and this project should
never say it.

### Revisit criteria

Concrete, not aspirational:

- [ ] 10+ subnet owners or developers have run the tool
- [ ] first paid engagement (audit or hosted CI)
- [ ] six months without a correctness incident

Until all three hold, "should this be community-governed" is a question without a
subject.

---

## How progress will be judged

Not by features shipped. By whether the claims stay true:

| claim | how it is checked |
|---|---|
| the reward model matches the chain | `assay fidelity` against live netuids, re-run any time |
| the wire format matches the spec | `assay conformance` against published golden vectors |
| the harness can tell broken from good | CI fails if a known-bad mechanism starts passing |
| the tool reports its own gaps | `NOT verified` when checks skip; "what this does NOT test" section |

If any of those stop holding, the project is not going well regardless of what
else is added.
