# The demo film

**`assay-demo.mp4` — 3 minutes 30.73 seconds, 1920×1080, 30 fps.**

> This line said "2 minutes 41 seconds" until 2026-12-04. The committed file
> is 3:30.73 — verified with `ffmpeg -i docs/video/assay-demo.mp4`, which is
> also what the hackathon page reports (210.7 s). A film whose own page
> misstates its length is the same defect this project keeps fixing in its
> reports: a number with no file behind it.

Every character of terminal output in this film was read from a file produced by
actually running the command. Nothing is a mock-up, and nothing is retyped by
hand.

## Scene map

| time | scene | source |
|---|---|---|
| 0:00 | title | — |
| 0:08 | one miner takes the whole reward | synthetic distribution |
| 0:22 | seven adversaries, validator side, live chain data | — |
| 0:35 | `assay run examples/winner_take_all.py` — one FAIL, six INVALID | real stdout |
| 0:53 | why the baseline failed: 2.78 effective suppliers vs a floor of 3.5 | real stdout |
| 1:08 | `assay run examples/hardened.py` — 7 of 7 held | real stdout |
| 1:20 | what makes a pass meaningful | — |
| 1:40 | **the gate** — FAIL / INVALID / SKIP, and why a green check that measured nothing is worse than no check | — |
| 1:56 | `assay consensus` — validator-side capture | real stdout |
| 2:13 | `assay scan` — live mainnet supply shapes | real stdout |
| 2:20 | `assay scan` continued, on the largest subnets | real stdout |
| 2:40 | `assay rate` — structural scores, two scenes | real stdout |
| 3:05 | close | — |

Two rows were missing from this table until 2026-12-04: the gate scene at
1:40 and both `assay rate` scenes at 2:40. The table is written by hand, and a
hand-written index of a film drifts from the film — the same class of defect as a
hand-written count in a report. When the film is re-cut, re-read the file and
rewrite this table; do not edit the timings from memory.

## How it is made

No video model, no stock footage, no screen recording. Every frame is drawn in
code and piped as raw RGB into ffmpeg; narration is synthesized text-to-speech;
subtitles are burned in from a generated SRT.

**The renderer is not in this repository.** It lived in a `film/` directory whose
path this file used to instruct a reader to run (`python film/render_film.py`);
that directory is not in the tree, so the instruction was unexecutable. What *is*
here is the half that matters for verification — the captured stdout the film
reads from:

```bash
cd assay
make video-captures
# -> /tmp/vid/{wta,hardened,scan,rate,consensus}.txt
```

Those five files are the film's only source of terminal text. If a number in the
film and a number in `README.md` disagree, one of them did not come from here.

## Known defect in the committed cut

Between **1:05 and 1:30** the caption strip overlaps the third body line of the
`honest_baseline` scene ("six numbers that look fine and prove nothing"); frames
62 s, 78 s and 88 s show two different captions sitting on the same line. The
rule at the top of this file says nothing overlaps anything, so the film breaks its
own rule for about 25 seconds.

For any re-cut, the layout must **reserve the caption band** and assert it: compute
the strip's `y` range while laying out the frame, and fail the render if any text
line's bottom edge enters it. A rule that lives only in prose survives exactly as
long as nobody re-renders.

`film/render_film.py` caches narration and the silent frame sequence in a work
directory. The frame cache is keyed on a hash of the renderer plus the scene
order, so editing the renderer always invalidates it — an earlier version reused
stale frames silently, which cost three re-render cycles that appeared to change
nothing.

## Design rules this film follows

**One logo.** The brand is a charcoal A with an orange thread through it,
ending in three connector nodes. It is placed on paper here. The dark variant
exists for surfaces that must be dark; there are none in this film, and using it
on dark backgrounds produced a white mark that is not the logo.

**Nothing overlaps anything.** Type sits in its own band, charts in theirs,
captions get the bottom strip. Where a frame already carries its own copy — the
title card, the closing card, the "one miner" chart — the caption is suppressed
rather than stacked on top of it.

**Captions are sentences.** The first version broke cues at 78 characters and
produced fragments like "trusted." on its own line. Subtitles are read, not
parsed.

**Terminal rows are re-columned, not wrapped.** assay's rows are too wide to read
at 1080p. Soft-wrapping put the value on its own line and destroyed the table, so
rows are laid out at fixed x offsets with the criterion truncated.

## What is deliberately not in it

- **No music.** A synthesised score would compete with the narration.
- **No stock footage, no people, no b-roll.** The subject is a command that prints
  a table.
- **No claim that the tool has made a subnet safer.** It has not, and the film
  does not imply otherwise.
