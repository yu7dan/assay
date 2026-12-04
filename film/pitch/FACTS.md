# FACTS — every claim in the film, and where it comes from

Checked on 2026-12-04 against this working tree and against a live PyPI query.

## Numbers on screen

| on screen | value | source | how it was checked |
|---|---|---|---|
| official template | 3 of 7 | `captures/uvx_template.txt` | `uvx --from assay-bittensor assay run subnet_template.py` → `3 of 7 scenarios broke your mechanism`, exit 1 |
| hardened control | 7 of 7 | `captures/uvx_hardened.txt` | `uvx --from assay-bittensor assay run hardened.py` → `all scenarios held.`, exit 0 |
| seven scenarios | 7 | `src/assay` scenario library; `docs/FINDINGS.md` | the capture lists exactly seven rows |

No other quantity appears on screen. Two digit strings do, and neither is a
quantity: `exit 1` on the FAIL screen is the run's own exit code (the capture's
`exit 1`), and `01` / `02` on the what-we-sell screen are list ordinals for the
two things sold. The measured values (1.000 / 0.590 / 1.000) and their
thresholds are **not** in this film: a screen may carry at most two numbers, and
those belong in the re-cut demo film.

## Version

The film shows no version number. For the record: the tree is `0.9.51`
(`pyproject.toml`), and PyPI's latest `assay-bittensor` is **0.9.51** as of
2026-12-04 — so the two agree and there is no "published 0.9.50" gap to
disclose on screen.

## Terminal output

Every terminal string on screen is a verbatim substring of a capture file,
asserted by `node render.js check`:

- `captures/uvx_template.txt` — the `$ uvx …` command line, the `verdict` and
  `scenario` columns of all seven rows, and the summary line.
- `captures/uvx_hardened.txt` — the same, for the control.

The two `.py` files in `captures/` are the ones `curl -O` fetched from
`raw.githubusercontent.com/yu7dan/assay/main/examples/…`, so the run is the
published one, not a local edit.

## Plain-language glosses on screen

These are on-screen text, not narration and not measurements. Each one restates
something the film already shows, so a viewer who pauses is never left with an
identifier or a term alone.

| on screen | gloss of | source |
|---|---|---|
| honest miners / hands in nothing / copies an answer / a ring that colludes / eight accounts, one owner / replays an old winner / floods with noise | the seven `scenario` identifiers under the cells | the `scenario` column of `captures/uvx_template.txt`; `docs/FINDINGS.md` §1 for the three FAILs |
| "the official Bittensor subnet template" | the eyebrow on the 3-of-7 screen | the capture's `mechanism: bittensor-subnet-template`; the file run is `examples/real/subnet_template.py` |
| "the same rule, rewritten to resist them" | "hardened" | `docs/STATUS.md` Evidence A, `hardened` column; the capture's `mechanism: hardened-reference` |
| "epoch = one payout round" | the code's `epoch` against the narration's "payout round" | the two are the same unit; stated so they do not read as two different things |
| "argument, not a measurement" | labels the audit-cost line as an argument | that line is an argument, and is labelled as one rather than shown as a figure |
| "the tool is free and open source; the audit is the product" | what is sold | `pyproject.toml` — `license = { text = "MIT" }`; `docs/ROADMAP.md` Stage 4 |

## Claims in the narration

| line | source |
|---|---|
| "A Bittensor subnet pays its miners by a rule its owner writes in code." | `docs/ROADMAP.md` — "a testing tool for Bittensor subnet incentive mechanisms"; `docs/STATUS.md` one-liner |
| "assay sends seven scripted opponents at that rule, and reports which ones won." | `docs/STATUS.md` — "running a library of scripted adversaries against their scoring logic"; 7-scenario library |
| "The official template loses to three of the seven." | `docs/FINDINGS.md` §1; the capture |
| "One copies an answer. Eight accounts, one person. One replays an old winner." | `docs/FINDINGS.md` §1 — the three FAIL rows, `weight_copying` / `sybil_farm` / `stale_replay` |
| "A hardened version holds all seven." | `docs/STATUS.md` Evidence A, `hardened` column; the capture |
| "A FAIL belongs to the rule under test, not to the tool that measured it." | `docs/FINDINGS.md` — "a FAIL is a defect with a measured value…"; stated in plain words because exit 1 reads as a broken tool in CI |
| "The customer is a subnet owner about to launch on mainnet, or about to change a scoring rule." | `docs/ROADMAP.md` Stage 4 — "Mechanism audits — a written review before a subnet launches on mainnet"; "Hosted CI — run on every mechanism PR" |
| "A rule change is exactly when a mechanism breaks, and exactly when nobody is testing it." | positioning claim; `docs/ROADMAP.md` Stage 4 |
| "We sell a written audit of the mechanism before launch." | `docs/ROADMAP.md` Stage 4 |
| "After launch, a hosted check runs on every change to the scoring rule." | `docs/ROADMAP.md` Stage 4 — hosted CI on every mechanism PR |
| "We think an audit should cost less than one payout round paid to the wrong miners." | an argument, labelled as one on screen ("argument, not a measurement") |
| "Today there are zero paying customers." | `docs/STATUS.md` — "What is *not* done is anyone installing it"; "No real users yet" |
| "The first paid audit is our next milestone." | `docs/STATUS.md` — "The demo video and the two Typeform checkpoints need the owner" |

## What the film deliberately does not say

- Not that any subnet has been made safer. `docs/STATUS.md`: "What is not
  proven: that any subnet has been made safer by it."
- Not that any subnet has adopted it. No owner has been contacted
  (`docs/FINDINGS.md`).
- No price, no token, no customer count other than zero.
- `winner_take_all` is not the first run shown: its 1 FAIL + 6 INVALID reads to
  a layperson as "the tool mostly does not work".

## Known discrepancy

`docs/video/README.md` describes the brand mark as "a charcoal A with an orange
thread through it, ending in three connector nodes". The mark actually in
`assets/logo/` is a pixel-art furnace with a rising wisp and two connector
nodes. This film uses the asset that is in the repository, because that is what
the README, the site and the favicons all use. If the A is the intended mark,
it needs to be added to `assets/logo/` and the film re-rendered.
