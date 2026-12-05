# The demo film

> **Superseded on 2026-12-05.** The current demo film is
> [`film/demo/assay-demo.mp4`](../../film/demo/assay-demo.mp4) — a 2:14.00
> walkthrough built by `film/demo/build.sh`, with its shot list in
> `film/demo/STORYBOARD.md` and every number sourced in
> `film/demo/FACTS.md`. Everything below describes the previous cut, the
> file in this directory, and is kept because the file is still here.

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

**There are no seconds in this table, on purpose.** Two versions of this file
carried them and both were wrong: the first said the film runs 2:41 (it runs
3:30.73), and the second — written the same day by an assistant who took a
reviewer's word instead of reading the file — put the gate at 1:40 and `assay
rate` at 2:40. Frames say otherwise: 1:20 is the `honest_baseline` explanation
(2.78 suppliers against a floor of 3.5) and 1:50 is `hardened` reporting all seven scenarios HELD;
the two `assay rate` scenes sit around 3:00–3:15.

A table of seconds needs a render to keep it true, and the renderer is not in this
repository. So this lists the scenes in order and leaves the clock to the file.

| # | scene | source |
|---|---|---|
| 1 | title | — |
| 2 | one miner takes the whole reward | synthetic distribution |
| 3 | six adversaries + honest baseline, validator side, live chain data | — |
| 4 | `assay run examples/winner_take_all.py` — one THROUGH, six NOT MODELLED | real stdout |
| 5 | why the baseline failed: 2.78 effective suppliers vs a floor of 3.5 | real stdout |
| 6 | `assay run examples/hardened.py` — 7 of 7 HELD | real stdout |
| 7 | what makes a pass meaningful — THROUGH / NOT MODELLED / SKIP | — |
| 8 | `assay consensus` — validator-side capture | real stdout |
| 9 | `assay scan` — live mainnet supply shapes | real stdout |
| 10 | `assay scan` continued, on the largest subnets | real stdout |
| 11 | `assay rate` — structural scores, two scenes | real stdout |
| 12 | close | — |

If you need the clock, read it off the file:

```bash
ffmpeg -i docs/video/assay-demo.mp4 2>&1 | grep Duration
ffmpeg -ss 90 -i docs/video/assay-demo.mp4 -frames:v 1 /tmp/frame.png   # any second
```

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

## Words that stay out of the frame

Terminal output is quoted verbatim, but the *body copy* — the lines drawn beside it
— is written by whoever renders the film, and it drifts into jargon the film never
defines. Found in the committed cut at ~1:20: **"It is the reciprocal of the
Herfindahl index over the paid set…"**. A judge who does not know the index learns
nothing from the sentence, and the scene it sits in is the one scheduled for
deletion anyway.

The list, for any re-cut: `Herfindahl`, `TVD`, `gini*`, `btauth`, `conformance`,
`epoch` (say "payout round"), `PR` (say "every change to the scoring rule"),
`extrinsic` (say "a signed call"). If one of them has to appear, the same frame
carries a plain-language clause; otherwise it is cut. The banned list lives here,
next to the caption rule, because both are layout rules and both were broken by a
render nobody re-checked.

## Known defect in the committed cut

In the `honest_baseline` scene the caption strip sits on top of the body text.
Checked at **t=80 s**: the black caption bar covers the line "It is the reciprocal
of the Herfindahl index over the paid set…" and clips "six numbers that look fine
and prove nothing" underneath it. The reviewer who first saw it sampled 62 s /
78 s / 88 s and found the same overlap, so it lasts roughly 25 seconds. The rule at
the top of this file says nothing overlaps anything, so the film breaks its own
rule.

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

**One logo.** The mark is a pixel-art furnace: grey stone blocks, a mouth of
molten gold, and a curl of smoke above it, drawn at 24–32 px and scaled up by whole
integers so the pixels stay square (`assets/logo/assay-mark-{16..256}.png`). It is
placed on paper here. The white-on-transparent variant exists for dark surfaces;
there are none in this film, and using it on paper produced a mark that is not the
logo.

> This paragraph described "a charcoal A with an orange thread through it, ending
> in three connector nodes" until 2026-12-04 — a mark the project stopped using
> when the pixel furnace was adopted, and one that is not in `assets/` at all. The
> film had always used the real asset; only the document was behind. If the two
> ever disagree again, `assets/logo/` is the record.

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
