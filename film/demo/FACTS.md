# FACTS — every claim in the film, and where it comes from

Checked on 2026-12-05 against this working tree, against live local `uv run`
runs from assay 0.9.52, and against pi's rulings on the three open questions.

## Numbers on screen

| on screen | value | source |
|---|---|---|
| official template | 3 of 7 | `captures/template.txt` — `3 of 7 scenarios measured past the line this project draws:`, exit 1 |
| the three measured values | 1.000 / 0.590 / 1.000 | the `value` column of the same capture; `docs/FINDINGS.md` §1 |
| the three limits | 0.25 / 0.40 / 0.20 | the `criterion` column of the same capture |
| hardened control | 7 of 7 | `captures/hardened.txt` — `all scenarios HELD.`, exit 0 |
| validator side | 0.178 HELD, 0.167 SKIP, 0.600 SKIP | `captures/consensus.txt` |
| live subnets | the eight `assay scan` rows, every column the tool printed | `captures/scan.txt`, marked `captured 2026-12-05 · excerpt` on screen |

**No other quantity appears.** The six numerals on the title card are list
ordinals for the six steps, not measurements. No version number, no test count,
no chain-read count and no subnet total is on screen: `node render.js check`
fails the build if a version string is drawn, and the film's own numbers are the
ones above.

### What is deliberately *not* on screen

- **The candidate scores in `assay check` (14 / 12 / 9) and the "within 2
  points" clause.** pi ruled that the refusal path depends on the machine, so
  those numbers are a property of this run and not of the subnet. The film
  shows the scanner's *reasons*, which carry no score, and one complete
  sentence from the paragraph below — "Name the function explicitly with
  --function if you know which one is the rule." — re-flowed onto a single row
  from the two capture lines it straddles. The card is labelled `excerpt`
  because the rest of that paragraph is not on screen.
- **The `assay scan` header ("8 of 133 subnets the chain listed") and its
  footer (medians, coverage).** They drift between runs. The half of that
  header which is not a number — "ranked by reward shape among miners that
  actually get paid" — *is* on screen: without it the table reads as "the eight
  weakest subnets", which is not what the tool said.
- **The rest of `assay scan`'s commentary** — the closing paragraphs. The two
  `gini` columns and the `~` marker are on screen, exactly as printed, and so
  are the tool's own five "how to read this" lines that define `gini*`,
  `gini_all` and `~`: pi's rule is that a term may appear once it is explained,
  and a table whose columns were dropped and re-spaced would be a redrawn table
  rather than the tool's output.
- **Exit codes.** pi's rule is that a caption carries the meaning of an exit
  code, not the number. The film therefore says "3 of 7 scenarios measured past
  the line this project draws", "all scenarios HELD" and "No verdict" — the
  tool's own words — and never prints `exit 1` or `exit 3`. The exit codes are
  still recorded in `captures/*.exit`, and the tool's closing line is in
  `captures/template.txt`; this cut does not put that line on screen.

## Terminal output

Every terminal string on screen is a verbatim substring of a file in
`captures/`, asserted by `node render.js check`:

| capture | what the film draws from it |
|---|---|
| `list.txt` | the `$ …` line, the seven scenario identifiers and the tool's own sentence for each |
| `template.txt` | the `$ …` line, the seven verdict / scenario / criterion / value rows, the three `✗` lines, the summary line |
| `hardened.txt` | the same, for the control |
| `consensus.txt` | the `$ …` line, the validator-side header, the three rows, `2 informational (measured, not gated):`, `all scenarios HELD.`, and the phrase `Those numbers measure stake concentration, not your code.` |
| `check.txt` | the `$ …` line, the chain-published repository line, the four scanner reasons, the sentence "Name the function explicitly with --function if you know which one is the rule." (drawn as the two verbatim pieces it is made of, on one row), `could not reproduce this mechanism`, the four-line "Nothing is wrong with the subnet" paragraph, and the two-line "No verdict" paragraph |
| `scan.txt` | the `$ …` line, the phrase "ranked by reward shape among miners that actually get paid", the column header, the eight rows exactly as printed, and the tool's own five "how to read this" lines defining `gini*`, `gini_all` and `~` |

`captures/*.cmd` records the exact command line that was run, and the film draws
that string rather than a retyped one. `captures/SHA256SUMS` holds the hashes of
every file the film was rendered from.

Two mechanical exceptions, both asserted by the check:

- **ANSI colour codes are stripped at read time.** `assay check` emits dim
  sequences even with `--no-color`; the strip is a pure text transform and the
  check compares against the stripped text.
- **A criterion that does not fit the frame is cut with an ellipsis.** The
  prefix that survives is still a verbatim substring, and the check tests the
  prefix.

## The refusal scene, and why it is worded the way it is

`assay check --netuid 2` reads the repository the subnet published on chain,
ranks candidate scoring functions, and here could not reproduce the one it
ranked first. pi's own run on the same day reached exit 3 by a different route
(a missing `certifi`), so the film says only what is true on every machine:

- the tool refused instead of guessing;
- the tool itself says `Nothing is wrong with the subnet.`;
- the tool itself says `that is a limit of the probe, not of the subnet.`;
- the tool itself says what to do next: "Name the function explicitly with
  --function if you know which one is the rule."

The narration says "Here it found a candidate, and could not reproduce it" and
"So it refuses, and says plainly that nothing is wrong with the subnet". It
never mentions a score, a margin, or which candidate won.

## Claims in the narration

| line | source |
|---|---|
| "This is assay. It tests the scoring rule of a subnet, before the miners do." | `README.md` tagline; `docs/STATUS.md` |
| "On Bittensor, a subnet pays its miners by a rule its owner writes in code." | `docs/ROADMAP.md`; `docs/STATUS.md` |
| "Nobody tests that rule until the miners find a way around it." | positioning; `docs/ROADMAP.md` Stage 4 |
| "First, here is what it attacks with: six scripted adversaries and one honest baseline." | `captures/list.txt` — six adversaries plus the honest baseline |
| "One copies a neighbor's answer." / "One runs eight accounts from a single desk." / "One replays an old winning answer." | the `weight_copying` / `sybil_farm` / `stale_replay` rows of `captures/list.txt` and `captures/template.txt` |
| "Now run it against the official Bittensor subnet template." | `examples/real/subnet_template.py`; `docs/FINDINGS.md` §1 |
| "Three of the seven measured past the line." | `captures/template.txt` |
| "A copier earns exactly what the miner it copied earns." | `captures/template.txt` — `uid 3 earns 1.000x uid 0's 1.000` |
| "One operator with eight accounts keeps fifty-nine percent of honest weight." | `captures/template.txt` — `1 operator, 8 hotkeys … distinct-payload x4=0.590` |
| "And an old answer keeps paying, round after round." | `captures/template.txt` — `replayer last-round / first-round reward: 1.00, 1.00` |
| "A THROUGH belongs to the rule under test, not to the tool that measured it." | `docs/FINDINGS.md` — "THROUGH is a value past the line…" |
| "Same tests, same seeds, against a rule rewritten to resist them." | `examples/hardened.py`; `docs/STATUS.md` Evidence A |
| "All seven hold. That is what a pass is worth." | `captures/hardened.txt` |
| "A pass only means something if the tool can also refuse to answer." | `docs/CHECK.md` — the three outcomes |
| "A result that looks fine but proves nothing is worse than a refusal." | `docs/CHECK.md`; `docs/video/README.md` |
| "Next, give it a whole repository: subnet two's published code." | `captures/check.txt` — `netuid 2 (DaniLabs) publishes … on chain` |
| "It reads the repo the subnet published on chain, and looks for the rule." | `captures/check.txt`; `docs/CHECK.md` |
| "Here it found a candidate, and could not reproduce it." | `captures/check.txt` — `could not reproduce this mechanism` |
| "So it refuses, and says plainly that nothing is wrong with the subnet." | `captures/check.txt` — `Nothing is wrong with the subnet.` |
| "Picking one and calling it a finding would be worse than no answer." | `docs/CHECK.md` — "A coin flip presented as a finding is worse than an honest 'I do not know'" |
| "The validator side changes the payout." | `docs/mechanism.md`; `captures/consensus.txt` |
| "A miner can only lie about its own work. A validator lies about everyone's." | `captures/consensus.txt` — `a hostile validator overwrites the mechanism's output after it runs` |
| "On this side the rule holds, and two more numbers are measured but not gated." | `captures/consensus.txt` — `all scenarios HELD.` and `2 informational (measured, not gated):` |
| "Finally, the network itself. This is not a simulation." | `captures/scan.txt` is a live chain read |
| "It reads the chain and ranks subnets by how their reward is actually split." | `captures/scan.txt` — `ranked by reward shape among miners that actually get paid` |
| "That is assay. Test the scoring rule before the miners do." | `README.md` tagline |

## Plain-language glosses on screen

These are on-screen text, not narration and not measurements. Each restates
something the film already shows.

| on screen | gloss of |
|---|---|
| "the limit was a quarter of the original's weight" / "…forty percent of an honest miner's weight" / "…a fifth of its first round" | the `criterion` limits 0.25 / 0.40 / 0.20 in `captures/template.txt` |
| "the rule lost, and here is the number that says so" / "the harness could not score it, and says why" / "measured, but not gated — it is not a pass or a fail" | THROUGH / NOT MODELLED / SKIP, the human words in the captures (JSON keeps `FAIL` / `INVALID`) |
| "a refusal is a result, not a failure" | `docs/FINDINGS.md` — "A refusal is a result." |
| "that sentence is about the rule, not about the tool" | the summary line under the THROUGH sentence |
| "captured 2026-12-05" | the date the two live-chain captures were taken |
| "excerpt" | every terminal card shows the lines the narration is about, not the whole capture file |
| "one refusal, recorded on this machine — the path depends on what is installed" | pi's ruling: the `assay check` refusal path depends on the machine, so the screen is a record of one refusal and not a reproducible demo |

## Pronunciation and speech-to-text allowances

Two mechanical allowances, both explicit rather than a loosened threshold:

- **`SAY` in `script.py`** — the speech engine reads "Bittensor" as
  "bit-ten-sor", so the hyphenated spelling `Bit-tensor` is sent to the engine
  while the caption keeps `Bittensor`. The words are the same.
- **`ASR` in `script.py`** — what Whisper hears where it differs from the script
  only in spelling ("assay" → "a say", "miner" → "minor") or in writing a
  number as digits ("fifty-nine percent" → "59%"). The audio is correct;
  `asr_check.py` compares against these and fails on anything else.

## What the film deliberately does not say

- Not that any subnet has been made safer. `docs/STATUS.md`: "What is not
  proven: that any subnet has been made safer by it."
- Not that any subnet has adopted it, and not that any owner was contacted.
- No price, no token, no customer count.
- No claim about which candidate function `assay check` should have picked.

## Version

The film shows no version number. For the record: the tree is `0.9.52`
(`pyproject.toml`) and `uv run --quiet assay --version` reported `assay 0.9.52`
on 2026-12-05, so the captures come from the release this branch is sync'd to.
