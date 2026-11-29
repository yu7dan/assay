# Loop state

This file is the project's working memory across loop iterations. Every
iteration reads it first and updates it last. If a claim here is stale, the next
iteration will act on a lie, so it is corrected immediately rather than appended
to.

Last updated: 2026-11-29 (iteration 2 — `assay init` was broken in every release)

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
| tests | 216 passing (was 190 — 26 are CLI tests that did not exist) |
| commands | 11 |
| docs pages | 20 |
| demo film | 3:30, rendered from real stdout |
| history observations | 30 subnets × 1 point, 1 subnet × 2 |
| sdist | 120 KB (was 8.9 MB) |
| **PyPI** | **0.4.1 — two releases behind the repo's 0.6.0** |
| real users | **zero** |
| revenue | none |

**The release is the gap that matters now.** `assay init` is broken in the
only two versions anyone can `pip install` (0.4.0, 0.4.1). The repo has 0.6.0
with the fix, built and verified, but not uploaded. Everything else in this
project is measured against a package whose first command crashes.

## Known weaknesses, stated plainly

1. **What PyPI serves is broken and the repo is not.** 0.4.1 is the newest
   upload; `assay init` there dies with `KeyError: 'uid'`. The fix is committed
   and pushed (aa1fc0f, green on 3.10–3.13) and built into `dist/`. The only
   thing between it and users is a missing trusted-publisher entry on PyPI —
   cause confirmed from the failed CI logs, not inferred. Needs the user.
2. **No evidence anyone needs this.** The product thesis — that a subnet owner
   who runs it finds a defect before an attacker does — is untested. Nobody has
   been asked.
3. **History is 1-2 points deep.** `assay history --record` skips observations
   inside 30 minutes, so a real trend needs days of wall-clock time, not effort.
   Not fixable in an iteration; needs the loop to keep running.
4. **The live path needs `bittensor` installed**, which is a heavy dependency
   with proxy requirements that break on flaky networks.
5. **No GitHub Action on the marketplace.** `action.yml` exists but is unreleased
   and unlisted.
6. **Nothing is dated.** No blog, no monthly report, no reason for anyone to
   come back.
7. **The site's status is unknown from here.** This machine's DNS is
   intercepted; see next-up #2. Unverified, not broken.

## Next up (ordered, replace when done)

1. **BLOCKED ON THE USER: upload 0.6.0 to PyPI.** The cause is now known
   exactly, from CI, not guessed. `.github/workflows/publish.yml` ran twice
   (run 46141403363, tag `v0.4.0`) and both failed at the upload step with:

   ```
   invalid-publisher: valid token, but no corresponding publisher
   (Publisher with matching claims was not found)
   ```

   So the PyPI **project exists but has no trusted publisher configured**. The
   OIDC token GitHub mints is fine — PyPI just has no claim set to match it
   against. Fix: https://pypi.org/manage/account/publishing/ → add
   owner `yu7dan`, repository `assay`, workflow `publish.yml`, environment
   `pypi`. Then push a `v0.6.0` tag; the workflow does the rest. (0.4.0/0.4.1
   themselves were uploaded by token, before OIDC was wired up.)

   Meanwhile users install 0.4.1 where `assay init` raises `KeyError: 'uid'`.
2. **Verify the site from a network that is not intercepted.** From this
   machine `assay-bittensor.vercel.app` resolves to 108.160.167.156 (a
   known-poisoned address here) and returns no HTTP response; DoH is blocked
   too, so this says nothing about the site. Do not act on it. Check from a
   normal connection before touching the README badge. Site source: `../site`.
3. **Add 3 more real subnet adapters.** Two is a demo; five is a category. Good
   candidates: macrocosm-os/data-universe (data desirability), taoshidev/time-series
   (prediction scoring), and a subnet with a custom quality model.
4. Publish the real-subnet results to the docs site — currently they only exist in
   the repo README, which most judges will not scroll to.
5. Look at the site on a phone. Never checked at 390px.
6. Verify a clean-machine install including the chain extra. The offline install
   is verified (see iteration 2); the `[chain]` extra needs the network.

## Needs the user

1. **One click on PyPI.** Add a trusted publisher at
   https://pypi.org/manage/account/publishing/ with exactly these values —
   CI already proved they are the claims being sent:

   | field | value |
   |---|---|
   | PyPI project name | `assay-bittensor` |
   | Owner | `yu7dan` |
   | Repository | `assay` |
   | Workflow name | `publish.yml` |
   | Environment | `pypi` |

   Then I can tag `v0.6.0` and the release goes out by itself. If you would
   rather not, `./publish.sh <token>` works too — `dist/` is built and
   verified.
2. **A yes/no on whether the demo film should ship at all.** It is 8.9 MB, now
   excluded from the sdist, still in the repo. Fine either way — recording it
   here so the decision is not made twice.

## Iteration log

Newest first. One entry per loop, three lines max.

### 2 — `assay init` was broken in every published release
Walked the on-ramp as a stranger on a clean venv: `assay init my_subnet.py`
raised `KeyError: 'uid'` before writing anything. The template docstring holds
`{uid: ...}` and `cmd_init` passes it through `str.format`. Shipped in 0.4.0 and
0.4.1. Same crash confirmed inside the published 0.4.1 wheel.

Fixed the braces, then fixed the reason it shipped: there was no CLI test at
all. `tests/test_cli.py` now walks scaffold → load → run → JSON → re-render →
exit code, plus every error path and `--help` on all 11 commands (26 tests,
216 total). Also sized the verdict table's criterion column to its content — it
was truncating at 46 chars and cutting the thresholds themselves — added
`[project.urls]` (the PyPI page had zero links to the repo), and cut the sdist
from 8.9 MB to 120 KB by excluding the demo film and caches. Built 0.6.0
offline, installed it into a clean venv, re-walked the whole path.

Pushed (aa1fc0f…2ae0b11); CI green, 7/7 jobs, 3.10–3.13. Chased the release
blocker to its root in the CI logs: `invalid-publisher`, so the workflow and
the OIDC token are fine and only the PyPI-side publisher is missing. Corrected
two false statements found on the way — the changelog implied 0.6.0 had
shipped, and README's status table said "v0.6.0, published on PyPI" when the
installable version is 0.4.1. **Still blocked on the user for the upload.**

### 1 — real subnet adapters
Added `examples/real/` with two scoring rules reproduced from published subnet
code. Official template fails 3/7, ranked harmonic 4/7. Committed b00ecd0.

### 0 — bootstrap
Created this file and the cron loop. Recorded history for 30 subnets (now 2
points each). No code changes.
