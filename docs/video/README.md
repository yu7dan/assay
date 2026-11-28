# The demo film

**`assay-demo.mp4` — 2 minutes 41 seconds, 1920×1080, 30 fps.**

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
| 1:38 | `assay consensus` — validator-side capture | real stdout |
| 1:56 | `assay scan` — live mainnet supply shapes | real stdout |
| 2:13 | `assay scan` continued, on the largest subnets | real stdout |
| 2:31 | close | — |

## How it is made

No video model, no stock footage, no screen recording. Every frame is drawn with
Pillow and piped as raw RGB into ffmpeg; narration is synthesized
text-to-speech; subtitles are burned in from a generated SRT.

```bash
# 1. capture real output — the film reads from these files
cd assay
make video-captures

# 2. render
cd ..
python film/render_film.py            # full render
python film/render_film.py --script   # print the scene list and durations
```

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
