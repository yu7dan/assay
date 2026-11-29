# Loop state

This file is the project's working memory across loop iterations. Every
iteration reads it first and updates it last. If a claim here is stale, the next
iteration will act on a lie, so it is corrected immediately rather than appended
to.

Last updated: 2026-11-29 (iteration 3 — release shipped; output now says what it
measures)

---

## What this project is

`assay` tests Bittensor subnet incentive mechanisms. You write your reward rules
as a Python adapter; assay runs seven scripted adversaries against them and exits
non-zero when one breaks. Plus a validator-side suite, live subnet scanning, and
observation history.

- PyPI: `assay-bittensor` v0.6.1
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
| sdist | 126 KB |
| **PyPI** | **0.6.1 — `pip install` + `assay init` + `assay run` verified from PyPI in a clean 3.13 venv** |
| real users | **zero** |
| revenue | none |

**The release gap is closed.** 0.6.0 went out at 10:44 UTC through the trusted
publisher (run 46253773281, two uploads, 200 OK), after the user configured the
publisher entry. 0.6.1 followed, same path. Anyone who `pip install
assay-bittensor` now gets a working `assay init`. What is *not* closed is that
nobody has done so.

## Known weaknesses, stated plainly

1. **No evidence anyone needs this.** The product thesis — that a subnet owner
   who runs it finds a defect before an attacker does — is untested. Nobody has
   been asked. This is now the top problem, because the installable artifact
   finally works and is still uninstalled.
2. **History is 1-2 points deep.** `assay history --record` skips observations
   inside 30 minutes, so a real trend needs days of wall-clock time, not effort.
   Not fixable in an iteration; needs the loop to keep running.
3. **The live path needs `bittensor` installed**, which is a heavy dependency
   with proxy requirements that break on flaky networks. Untested end to end
   since the last machine change.
4. **Real-subnet evidence is two adapters.** `examples/real/` holds the official
   template pattern and harmonic rank decay, both reproduced by hand, neither
   named to a specific subnet. Two is a demo; five is a category.
5. **No GitHub Action on the marketplace.** `action.yml` exists but is unreleased
   and unlisted.
6. **Nothing is dated.** No blog, no monthly report, no reason for anyone to
   come back.
7. **The site's deployment is unverified from here.** This machine's DNS is
   intercepted. The site builds locally and is pushed; whether Vercel picked it
   up is unknown. Do not read anything into a failed fetch from this host.

## Next up (ordered, replace when done)

1. **Add 3 more real subnet adapters — and record what the first attempt
   found.** Two is a demo; five is a category. Start here because there is now
   a dead end documented: **SN9 (IOTA) cannot be reproduced as a scoring rule.**
   `macrocosm-os/prompting@main`, `src/validator/src/validator/validator.py`,
   `weight_loop()` does not score anything — it fetches a global weight vector
   from an orchestrator over HTTP, and on any exception or timeout it calls
   `copy_weights_from_chain()`. So SN9's mechanism lives off-chain in a service
   the miner cannot see, and its validator's local behaviour is "reuse whatever
   the chain last said". That is a real finding, not an adapter: a subnet whose
   incentive is unauditable from the repo. Worth a section in the README's
   real-subnets part, and worth checking how many of the 17 modelled subnets
   have since moved the same way. Pick the three adapters from subnets that
   still compute a reward in published Python.
2. **Publish the real-subnet results to the site docs** — they exist in the repo
   README only, which most judges will not scroll to. 20 doc pages are authored
   in `../site/lib/docs.ts`; there is no page for `examples/real/`.
3. Look at the site on a phone. Never checked at 390px.
4. Verify a clean-machine install including the `[chain]` extra. The base extra
   is verified from PyPI (iteration 3); `[chain]` still needs the network.
5. Get `action.yml` onto the GitHub Marketplace (needs a release with it in the
   root — v0.6.1 qualifies — plus ticking the listing in the UI; check whether
   that needs the user).
6. Write the first dated artifact since the film. Nothing on this project has a
   date that says it is alive.

## Needs the user

1. **Five people to ask, and a channel to ask them in.** The product's untested
   claim is that a subnet owner finds a defect before an attacker does. That
   needs one sentence sent to real subnet owners (Discord `#subnet-owners`, or
   the Bittensor forum). I will not send anything without approval — say how you
   want it addressed and where, and I will draft it for you to send.
2. **A yes/no on whether the demo film should ship at all.** It is 8.9 MB, now
   excluded from the sdist, still in the repo. Fine either way — recording it
   here so the decision is not made twice.

## Iteration log

Newest first. One entry per loop, three lines max.

### 3 — release out; output stopped contradicting itself
Verified 0.6.0 from PyPI in a clean 3.13 venv: `pip install` → `assay init` →
`assay run` works, exit 1 on 5/7 failures. Then found the one row the harness
uses to prove it is not stuck: `PASS honest_baseline … honest share >= 0.95
… 0.000`. The value is the shortfall, so the number and the sentence read as
opposites. Criterion renamed to `all-honest shortfall <= 0.05`, shipped as
0.6.1 (run 46254225937, verified again from PyPI), site + hero terminal updated
to the real numbers. Also learned: PyPI's simple page caches for 600 s, so
`pip install --upgrade` served 0.6.0 for a minute after 0.6.1 was live.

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
