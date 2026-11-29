# Loop state

This file is the project's working memory across loop iterations. Every
iteration reads it first and updates it last. If a claim here is stale, the next
iteration will act on a lie, so it is corrected immediately rather than appended
to.

Last updated: 2026-11-29 (iteration 8 — installed 0.7.2 from PyPI into a clean
venv, found it crashed on the exact case stubbing exists for, and shipped the fix
as 0.7.4 with the refusal text corrected. Still no verdict on a real subnet's
mechanism: SN22's rule takes `(hotkeys, shares)` where `shares` is pool-keyed.)

**Note for the next iteration: two loop instances ran concurrently on
2026-11-29 19:31–19:50 and interleaved commits in the same files.** Check
`git log` timestamps against this file before assuming a clean hand-off.

---

## What this project is

`assay` tests Bittensor subnet incentive mechanisms. You write your reward rules
as a Python adapter; assay runs seven scripted adversaries against them and exits
non-zero when one breaks. Plus a validator-side suite, live subnet scanning, and
observation history.

- PyPI: `assay-bittensor` v0.7.3 (three releases today: 0.7.1 ranking, 0.7.2
  batch wrapper, 0.7.3 a crash in the stub footer). 0.7.1's full install path was
  verified in a clean 3.13 venv; later ones were built and published by the same
  workflow
- Repo: github.com/yu7dan/assay
- Site: assay-bittensor.vercel.app
- Track: Bittensor Developer Tools & Infrastructure ($3,000 pool, $1,500 first)

## Where it actually stands

| | |
|---|---|
| tests | 254 passing |
| commands | 12 |
| docs pages | 20 |
| demo film | 3:30, rendered from real stdout |
| history observations | 30 subnets × 1 point, 1 subnet × 2 |
| sdist | 126 KB |
| **PyPI** | **0.7.4 — verified from PyPI in a clean 3.12 venv: `assay check` on a repo importing `bittensor` now prints a verdict that names the stub instead of raising AttributeError** |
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
4. **Real-subnet evidence is three adapters, one named.** `examples/real/` holds
   the official template pattern, harmonic rank decay, and SN22 (DEsearch) —
   the first reproduced from a named subnet's repository and the first that
   mostly holds (6 of 7). Two is a demo, three is a habit, five is a category.
5. **`assay check` has still never produced a verdict on real subnet code.**
   Aim is right on both repositories measured, and SN22's real module now
   imports, but the rule it tops out at — `weights_from_shares(hotkeys, shares)` —
   wants two subnet-specific structures (a hotkey list and per-pool nested
   shares) that no generic wrapper can invent. Refusals are now accurate and
   specific, which is the honest outcome, but the feature's value claim rests on
   a run that has not happened. Next: a subnet whose top-ranked rule takes ONE
   mapping and returns weights.
6. **No GitHub Action on the marketplace.** `action.yml` exists but is unreleased
   and unlisted.
7. **Nothing is dated.** No blog, no monthly report, no reason for anyone to
   come back.
8. **The site's deployment is unverified from here.** This machine's DNS is
   intercepted. The site builds locally and is pushed; whether Vercel picked it
   up is unknown. Do not read anything into a failed fetch from this host.

## Next up (ordered, replace when done)

1. **Get one real verdict.** Find a subnet whose top-ranked rule takes a single
   `dict` and returns weights — the shape the new batch wrapper handles — with no
   module-level side effects in its file. Then `assay check` produces its first
   third-party verdict, which is the feature's whole claim. Fetch the tarball via
   `codeload.github.com/<org>/<repo>/tar.gz/refs/heads/main` (clone is dead here).
   SN22 is ruled out for this: `weights_from_shares(hotkeys, shares)` takes a
   *pool-keyed* dict (`{"crawl": {uid: share}, "embed": {...}}`) that no generic
   wrapper can invent, so it is a correct refusal, not a bug. Its `score()` in
   `scoring.py` returns a verdict dict, not weights. Need a subnet whose whole
   mechanism is `def compute(scores: dict[str, float]) -> dict[...]`.
   **Try the two test fixtures that now prove the shape works**
   (`stubshape`/`mapshape`, 30 scored, 2 PASS 5 FAIL) as the template for what a
   good candidate looks like, then search subnets for that signature.
2. **Add 2 more real subnet adapters** — five is a category. Skip SN8 (the code
   needs pandas and a whole asset-class model); it is a `check`-ranking test
   case, not an adapter. Good candidates: subnets whose validator computes a
   reward from a `dict` of responses in <200 lines.
3. **Look at the site on a phone.** Never checked at 390px. (The real-subnet
   page now carries SN22 and the `check` measurements — iteration 6.)
4. Verify a clean-machine install including the `[chain]` extra. The base extra
   is verified from PyPI (iteration 3); `[chain]` still needs the network.
5. Get `action.yml` onto the GitHub Marketplace (needs a release with it in the
   root — v0.7.1 qualifies — plus ticking the listing in the UI; check whether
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

### 8 — the published `check` crashed on the case stubbing exists for (0.7.3, 0.7.4)
Installed 0.7.2 from PyPI into a clean 3.12 venv (not editable) and pointed it at
a repo whose `weights.py` imports `bittensor`: `AttributeError: module
'assay.check' has no attribute 'paint'` — the stub footer called a helper defined
inside one render function. Every test on this machine runs where bittensor is
installed, so nothing was ever stubbed and the branch had never executed; two CLI
subprocess tests now walk it. Then the refusal *text* was wrong: 0.7.3 told SN22
"this is the module, not the rule" when the module imported fine and the wrapper
passed one argument to a two-argument rule — decided by `"_Any" in guard`, which
matches any stubbed type used as a *return annotation*. Guard now states its own
failure mode. 254 tests, 0.7.3 + 0.7.4 both published and verified from PyPI.

### 7 — the wrapper only knew one way to call a rule (0.7.2)
Pulled the whole SN22 checkout (8 MB tarball via codeload — GitHub cloning is
dead here). `check` now imports its real module and *ranks* `weights_from_shares`
first, then failed on `TypeError: float has no len()`: the wrapper handed one
scalar to a rule that iterates a mapping. The wrapper is now chosen by signature
(dict annotation, or `.items()` in the body) and accepts a mapping or a weight
vector back. Two refusals got honest: a shape mismatch prints the rule's real
signature, and a module that constructs a stubbed dependency at import is named
as *the module* rather than blamed on arguments. 251 tests. Also learned: SN22's
`validator.py` cannot be imported at all here (builds a `Validator` at module
level, needs aiohttp/wandb/pyarrow), so "rule imports cleanly" must mean "the
file has no side effects", not "the repo is importable".

### 6 — `check` now aims at the mechanism, measured on two real subnets
Fixed the ranking: `-> str`/`-> None` penalised like `-> bool`, a `dict[...]`
return or a body building `{uid: weight}` is the strongest positive, payout
vocabulary (`reward`/`weight`/`incentive`) outranks `score`, transformation
names (`normalize*`, `format*`) lose points, print-only functions are not rules.
Re-measured on raw files pulled with `curl` (GitHub is 100+ s slow here; clone
timed out, `raw.githubusercontent.com` is instant): SN22 `format_score()` (rank
4 before) → `weights_from_shares()` rank 1; SN8 `normalize_scores()` → 
`combine_scores()`. Also `examples/real` now reports "Already 3 assay mechanisms"
and runs the leader directly instead of wrapping `Mechanism.score` in a wrapper
that would call it with a float; `--function Owner.method` disambiguates.
240 tests; shipped as **0.7.1** (tag 11:25 UTC, publish run success) and verified
from PyPI in a clean 3.13 venv: `pip install` → `assay init` → `assay run` (7
verdicts) → `assay check` on a small repo (all 7 verdicts, no self-check
refusal). That last one is the first time `check` has produced a verdict from an
installed build. The site's "Real subnet rules" page
was stale at two adapters — it now has SN22, the `check` measurement table, and
"three shapes, three verdicts"; `next build` green.
**Network note: `git push` over the default HTTP/2 hangs past 120 s from this
host and HTTP/1.1 finishes in 3 (`git -c http.version=HTTP/1.1 push`).
`git clone` times out entirely — fetch single files from
`raw.githubusercontent.com` instead, which is instant.**

### 5 — SN22 reproduced, and it mostly holds
`examples/real/sn22_paid_volume.py` models `desearch-ai/subnet-22`: weight is
`perc * share_i / sum(shares)` over *verified rows* per pool, behind a binary
pass/fail verdict, with 30% to an emission-control hotkey. 6 of 7 held; the
seventh is INVALID, not PASS, because SN22 rejects copies via per-task URL
assignment and assay's opaque payloads cannot express that. Two modelling
mistakes were made and fixed in-file: assigning the burn bucket to
`max(registered_uids)` made a lazy miner "earn" 0.300, and treating contested
payloads as payable gave a copier 2.07× its target. Also fixed a report that
printed "1 scenario(s) could not be trusted" and "all scenarios held." in the
same breath (`tests/test_report_summary.py`). 234 tests pass.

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
