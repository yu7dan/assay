# The written pitch, for the submission form

**Status: draft for the owner to paste.** Short Pitch accepts a deck *or* a written
statement; the film alone may not satisfy it. Four sentences, one per thing a judge
asks: who pays, what they buy, why it is cheap, and where this actually stands.

## The statement (paste as-is)

> Bittensor subnets pay miners by a scoring rule their owner writes in code, and that
> rule is the subnet's entire economy. `assay` runs six scripted adversaries against
> a rule — lazy miners, weight copiers, collusion rings, Sybil farms, stale replays,
> noise floods, and an honest baseline — and reports which ones get through, with the
> measured ratio against the rule's own limit. The customer is a subnet owner about to
> launch on mainnet or about to change a scoring rule: we sell a written audit of the
> mechanism before launch, and a hosted check that runs on every subsequent change to
> the rule, on the argument that one audit costs less than one payout round paid to
> the wrong miners. Today there are zero paying customers; the first paid audit is
> the next milestone.

## Where every clause comes from

| clause | source |
|---|---|
| "a subnet pays miners by a scoring rule its owner writes in code" | `README.md` opening; `docs/PRODUCT.md` |
| the six adversaries and the baseline, by name | `README.md`, `docs/LOOP-PROMPT.md` |
| "the measured ratio against the rule's own limit" | every row of `docs/FINDINGS.md` |
| the customer | `docs/ROADMAP.md` Stage 4 — the only one of the three directions whose precondition is already met (`docs/PRODUCT.md` requires a track record for the other two) |
| audit before launch, hosted check afterwards | `docs/ROADMAP.md` Stage 4 |
| the pricing argument | an argument, not a measurement: the repository holds no price and no mispayment figure. It is stated as "our argument" in the pitch film for the same reason. |
| zero paying customers | `docs/STATUS.md`, `README.md` |

## What the statement must not become

- **Not a forecast.** No subnet token is mentioned, no price is predicted, no "when
  this works" is promised. `docs/ROADMAP.md` says structure, not value.
- **Not a traction claim.** "Zero paying customers" stays in the statement. Removing
  it makes every other sentence a boast.
- **Not a second product.** The audit and the hosted check are the same tool sold two
  ways; the reading side (`as2ay`) is free and stays out of the pitch.
