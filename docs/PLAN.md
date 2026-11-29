# Working plan — 2026-11-30 → 2027-01-12

Written for the owner to approve before the loop resumes. Every number here was
measured today, not remembered.

---

## 1. Where the project actually is

| | measured |
|---|---|
| version | 0.8.1, on PyPI |
| tests | 279 passing, CI green on 3.10–3.13 |
| commands | 12 |
| docs pages | 21 |
| real subnet adapters | 3 (`examples/real/`) |
| **history depth** | **31 subnets, 30 of them with a single observation** |
| **real users** | **0** |
| **external feedback received** | **0** |

The first four rows are healthy. The last three are the whole problem.

### The one number that matters

`assay history` needs **three** observations, days apart, before it will report a
trend at all — it refuses below that, by design. Today it has one.

That means the single thing this project claims to do that nobody else does —
*show whether a subnet's supply base is widening or narrowing* — has **never
produced a real result**. Not once.

Everything else is downstream of that.

---

## 2. What is genuinely unfinished (technical)

1. **`assay check` cannot reproduce any third-party subnet mechanism.** Every
   attempt dies at import (`torch`, `desearch`, a whole `vali_objects` tree). The
   scanner now ranks candidates correctly and, when it cannot call the rule,
   leaves a scaffold with the real signature — but a scaffold is a handoff, not a
   verdict. **No third-party subnet has ever received a score from this tool.**
2. **The `[chain]` extra is unverified from a clean machine.** Base install is
   verified from PyPI; the chain path is not.
3. **`action.yml` is not on the GitHub Marketplace.** It exists and CI exercises
   it, but nobody can find it.

## 3. What is wrong with the plan, not the code

The loop has run ~20 iterations and shipped 8 versions. It has been optimising
against a priority list I wrote, which puts "make it more usable" above "make
anyone want it". That ordering produced a genuinely good tool that **nobody has
asked for**.

I am not going to pretend a feature list fixes that. The gap is not features.

---

## 4. The plan

### Phase A — make the claim true (this week)

The product's only unique claim is "we can see a supply base narrowing over
time". It has never been demonstrated. Fix that first.

| # | Task | Done when |
|---|---|---|
| A1 | Record history for the 30 largest subnets, **twice daily**, unattended | 3+ points on ≥30 subnets |
| A2 | Write `assay history --report` → one dated markdown: what changed, week over week | A real file, with real numbers, committed |
| A3 | Publish that report to the site under `/reports/<date>` | A URL that exists |
| A4 | Get `history` to survive gaps: a missed day must not make a trend unreadable | test proving 3 points across 5 days still reports |

**Why first:** A2/A3 output is the first artefact in this project that has a date
on it and says something a stranger might want. It is also the only work whose
value grows with wall-clock time — every day of delay costs a day of data that
can never be recovered.

### Phase B — one real subnet, scored end to end (next week)

`check` has never produced a verdict on code it did not write. Close that.

| # | Task | Done when |
|---|---|---|
| B1 | Pick 5 subnets whose reward logic is importable with stdlib+numpy only; document why each other candidate failed | 5 named subnets, ranked by importability |
| B2 | Get one of them through `check` to a full 7-scenario verdict | A table with that subnet's name on it |
| B3 | Write the adapter by hand for two more, from their published code | 3 real adapters total, each with a paragraph on what it revealed |

**Why:** This is the difference between "a tool" and "a tool that has been used on
something real". It also produces the content for the report in Phase A.

### Phase C — put it in front of people (week 3)

Not cold outreach — the owner ruled that out, correctly. Outbound goes through
artefacts that stand on their own.

| # | Task | Done when |
|---|---|---|
| C1 | The first dated structural report, public | linked from README + site |
| C2 | `action.yml` on the Marketplace | listed |
| C3 | A one-page "how to test your subnet in 10 minutes" | a URL a stranger can follow |
| C4 | Post the report to the channels that already exist (the hackathon Telegram, the Bittensor co-learning communities — both found through HackQuest's MCP) | posted by the owner, not by me |

**Why C4 is owner-only:** I have no accounts and will not create any on your
behalf. I write, you send.

### Phase D — the DeFi branch (after there is a track record)

Recorded in `docs/PRODUCT.md`, deliberately not scheduled here. Insurance pricing
and basket weights both require the score to have a history of being right. That
history starts accumulating in Phase A and does not exist before it.

---

## 5. What the loop will actually do

One hour per iteration, and each iteration must produce one of:

- a commit that makes something measurably more true, or
- a measurement written down that was not known before.

Explicitly **not** acceptable as an iteration's output: a new doc page, a design
tweak, a refactor with no behaviour change, or a plan.

Priority order for the loop's own judgement:

1. Anything that makes the **history depth** grow (it is the clock I cannot reset)
2. Anything that gets a **real subnet to a verdict**
3. Anything that makes the project **findable** (report, marketplace, docs)
4. Polish — last, and only when 1–3 are done for the day

## 6. Needs the owner

| # | What | Blocking? |
|---|---|---|
| 1 | Approve this plan | blocking the loop |
| 2 | Post the report to Telegram/communities when it exists (C4) | not blocking |
| 3 | Confirm the two `as2ay`/`assay` naming decisions are settled | not blocking |

---

## 7. What I will not do without asking

- Create any account, on any platform, for any purpose
- Send any message to any person as you
- Publish anything to a channel that speaks for the project
- Change the PyPI package name or the CLI command name

## 8. Honest risk

The most likely outcome of this plan is still that nobody uses the tool. The
subnet owners may simply not care about mechanism robustness — most subnets copy a
template and never revisit it. If that turns out to be true, the report in Phase A
will show it, and that finding is worth more than another feature: it would say
the demand is in *staking*, not in *building*, which changes the product entirely.
