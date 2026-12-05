# STORYBOARD — assay demo film (re-shoot)

A walkthrough, not a pitch. Every shot shows a real command or a real result,
and the narration says what is being done, why, and what the result means.
Target 2:15–2:45, 1920×1080, 24 fps, h264 + aac, −14 LUFS.

Supersedes `docs/video/assay-demo.mp4` (3:30.73). The defects pi adopted from
`DEMO-RECUT.md` are fixed here:

| defect | how this cut fixes it |
|---|---|
| the strongest finding was not in the film | `s04`/`s05` run the official template: 3 of 7, 1.000 / 0.590 / 1.000 |
| the first terminal screen was 1 FAIL + 6 INVALID | the first terminal screen is `assay list` — seven opponents, all PASS-shaped |
| scan + rate took ~40 s | one `assay scan` table, ~10 s; `assay rate` is cut entirely |
| captions overlapped body copy | `node render.js check` measures the lowest content edge on **every** frame and fails the build if it enters the caption band |
| "reciprocal of the Herfindahl index" | the whole `honest_baseline` explainer is cut; no jargon from the banned list appears in body copy |

## What the film is

The viewer is a judge who has never touched Bittensor. So every shot answers
three questions in order: **what am I looking at**, **why are we doing this**,
**what does the result mean**. The terminal is the subject; the paper around it
is the explanation.

## Structure

| # | shot | what is on screen | narration (one sentence per cue) |
|---|---|---|---|
| 01 | `s01_title` | the pixel furnace, the wordmark `assay`, "a walkthrough, start to finish", and the six steps the film will take | This is assay. It tests the scoring rule of a subnet, before the miners do. |
| 02 | `s02_rule` | one sentence + one line of code, `def score(miner) -> float:` | On Bittensor, a subnet pays its miners by a rule its owner writes in code. / Nobody tests that rule until the miners find a way around it. |
| 03 | `s03_list` | terminal: `uv run --quiet assay list` — seven rows, identifier + the tool's own plain sentence; the three rows that will matter are marked as they are named | First, here is what it attacks with: six scripted adversaries and one honest baseline. / One copies a neighbor's answer. / One runs eight accounts from a single desk. / One replays an old winning answer. |
| 04 | `s04_template` | terminal: `uv run --quiet assay run examples/real/subnet_template.py` — seven rows, HELD/THROUGH verdict / scenario / criterion / value, and a large `3/7` | Now run it against the official Bittensor subnet template. / Three of the seven measured past the line. |
| 05 | `s05_who` | the three `✗` lines from the same capture, each with the limit it broke and the value it measured | A copier earns exactly what the miner it copied earns. / One operator with eight accounts keeps fifty-nine percent of honest weight. / And an old answer keeps paying, round after round. |
| 06 | `s06_fail` | one sentence, signal colour on the second half, and the tool's own summary line under it | A THROUGH belongs to the rule under test, not to the tool that measured it. |
| 07 | `s07_hardened` | same table, `uv run --quiet assay run examples/hardened.py`, large `7/7` | Same tests, same seeds, against a rule rewritten to resist them. / All seven hold. That is what a pass is worth. |
| 08 | `s08_gate` | three verdict cards: THROUGH / NOT MODELLED / SKIP, each with a plain meaning | A pass only means something if the tool can also refuse to answer. / A result that looks fine but proves nothing is worse than a refusal. |
| 09 | `s09_check` | terminal: `uv run --quiet --extra chain assay check --netuid 2` — the chain-published repo, the scanner's four reasons, the one sentence that says `--function` is the way out, `could not reproduce this mechanism`, the "Nothing is wrong with the subnet" paragraph, `No verdict.` The card grows as each part is read out, so its first seconds are not an empty slab. | Next, give it a whole repository: subnet two's published code. / It reads the repo the subnet published on chain, and looks for the rule. / Here it found a candidate, and could not reproduce it. / So it refuses, and says plainly that nothing is wrong with the subnet. / Picking one and calling it a finding would be worse than no answer. |
| 10 | `s10_consensus` | terminal: `uv run --quiet assay consensus examples/hardened.py` — three validator-side rows, one HELD and two SKIP; the card grows when the `2 informational (measured, not gated):` block arrives, so the middle of the shot is not a tall empty slab | The validator side changes the payout. / A miner can only lie about its own work. A validator lies about everyone's. / On this side the rule holds, and two more numbers are measured but not gated. |
| 11 | `s11_scan` | terminal: `uv run --quiet --extra chain assay scan --top 8` — the capture's own title phrase ("ranked by reward shape among miners that actually get paid"), its header and its eight rows drawn exactly as printed, and the tool's own five "how to read this" lines, so that `gini*`, `gini_all` and `~` all appear defined. Marked `captured 2026-12-05 · excerpt` | Finally, the network itself. This is not a simulation. / It reads the chain and ranks subnets by how their reward is actually split. |
| 12 | `s12_close` | the pixel furnace, the wordmark, the tagline, the two commands, the site and the repo | That is assay. Test the scoring rule before the miners do. |

Captions are burned in for every cue except `s06_fail` and `s12_close`, whose
frames already carry the sentence the voice says.

## Rules this cut keeps

- **Real output only.** Every terminal string is read from `captures/*.txt`,
  written by `sh capture.sh` running the command in `captures/*.cmd`. Nothing is
  retyped; `node render.js check` asserts it.
- **Every terminal card is labelled `excerpt`.** All seven show the lines the
  narration is talking about, not the whole file, so all seven say so — in the
  same corner and at the same size as the capture date. An excerpt may show
  fewer lines; it may not reorder, retype or re-align one.
- **No version numbers, no volatile counters.** No test count, no chain-read
  count, no subnet total, no `assay` version, and no exit-code number — pi's
  rule is that the meaning is written, not the number.
- **No candidate scores in the `assay check` scene.** They are a property of
  the machine that ran the command, not of the subnet.
- **The two live-chain screens carry their capture date**, so they read as a
  snapshot and not as an assertion.
- **One logo.** `assets/logo/assay-mark-512.png`, the pixel furnace, on paper.
- **Paper ground, one signal colour, no music, no stock footage, no people.**
- **Captions are sentences**, one per cue, held ≥ 1.8 s and ≥ the spoken line,
  never across the cut of the shot they belong to, never wrapping to a one-word
  last line.
- **Nothing enters the caption band** — asserted per frame, not by eye.
- **No claim that a subnet was made safer, and no claim of adoption.**

## Terminal layout

assay's run tables are far wider than 1080p can show, so their rows are
re-columned at fixed x offsets and a criterion that does not fit is cut with an
ellipsis (`DEMO-RECUT.md`: "终端行按固定 x 重排"). The drawn prefix is still a
verbatim substring of the capture, and the check asserts that too.

`assay scan` is the exception, and deliberately so: pi ruled that a table whose
columns have been dropped and re-spaced is a redrawn table, not the tool's. Its
header and its eight rows are therefore drawn as the capture printed them,
spaces and all, with the tool's own `gini*` definition underneath. What the film
leaves out is the count of subnets the chain listed and the footer of medians —
both drift between runs — which is why the card is labelled `excerpt`.

A dark terminal card on paper separates *the tool's output* from *our
explanation of it*.

## Sound

Narration only, plus dry print foley on the shot grid and a low room tone. No
music. Mastered to −14 LUFS.

## Out of scope for this cut

- `assay rate` — the least differentiated screen in the old film.
- The `honest_baseline` number-line explainer — the most technical 20 s of the
  old film, and its point now lives in `s06_fail` and `s08_gate`.
- `assay init` / the repair loop — a second film, not a second act.
