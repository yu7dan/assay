# Loop state

This file is the project's working memory across loop iterations. Every
iteration reads it first and updates it last. If a claim here is stale, the next
iteration will act on a lie, so it is corrected immediately rather than appended
to.

Last updated: 2026-11-29 (iteration 0 — bootstrap)

---

## What this project is

`assay` tests Bittensor subnet incentive mechanisms. You write your reward rules
as a Python adapter; assay runs seven scripted adversaries against them and exits
non-zero when one breaks. Plus a validator-side suite, live subnet scanning, and
observation history.

- PyPI: `assay-bittensor` v0.6.0
- Repo: github.com/yu7dan/assay
- Site: assay-bittensor.vercel.app
- Track: Bittensor Developer Tools & Infrastructure ($3,000 pool, $1,500 first)

## Where it actually stands

| | |
|---|---|
| tests | 190 passing |
| commands | 11 |
| docs pages | 20 |
| demo film | 3:30, rendered from real stdout |
| history observations | 30 subnets × 2 points (as of iteration 0) |
| real users | **zero** |
| revenue | none |

## Known weaknesses, stated plainly

1. **No evidence anyone needs this.** The product thesis — that a subnet owner
   who runs it finds a defect before an attacker does — is untested. Nobody has
   been asked.
2. **History is 2 points deep.** `assay history` needs 3 to report a trend. It
   has never produced a real trend.
3. **The live path needs `bittensor` installed**, which is a heavy dependency
   with proxy requirements that break on flaky networks.
4. **No GitHub Action on the marketplace.** `action.yml` exists but is unreleased
   and unlisted.
5. **Nothing is dated.** No blog, no monthly report, no reason for anyone to
   come back.

## Next up (ordered, replace when done)

1. Get history to 3+ points and produce the first real trend report.
2. Verify the whole install path from a clean machine, including the chain extra,
   and write down what actually breaks.
3. Look at the site on a phone. It has never been checked at 390px.
4. Decide whether `action.yml` can be published to the GitHub Marketplace.
5. Find and fix one real usability defect by using the tool as a stranger would.

## Needs the user

Nothing blocking right now. Will be added here when something is.

## Iteration log

Newest first. One entry per loop, three lines max.

### 0 — bootstrap
Created this file and the cron loop. Recorded history for 30 subnets (now 2
points each). No code changes.
