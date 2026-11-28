# The demo film

**`assay-demo.mp4` — 2 minutes 58 seconds, 1920×1080, 30 fps.**

Every character of terminal output in this film was read from a file produced by
actually running the command. Nothing is a mock-up, and nothing is retyped by
hand.

## What it shows

| time | scene | source |
|---|---|---|
| 0:00 | title | — |
| 0:08 | the problem: one miner takes everything | synthetic distribution |
| 0:22 | what assay does | — |
| 0:35 | `assay run examples/winner_take_all.py` — one FAIL, six INVALID | real stdout |
| 0:54 | why the baseline failed (2.78 effective suppliers) | real stdout |
| 1:09 | `assay run examples/hardened.py` — 7 of 7 held | real stdout |
| 1:20 | the v0.5.0 bug: seven green checks, every value zero | real stdout from v0.5.0 |
| 1:39 | the v0.6.0 fix: INVALID fails the build | — |
| 1:55 | `assay consensus` — validator-side capture | real stdout |
| 2:13 | `assay scan` — live mainnet supply shapes | real stdout |
| 2:33 | the numbers: 7 of 24 pay validators only | real scan output |
| 2:51 | close | — |

## How it is made

There is no video model and no stock footage. Every frame is drawn with Pillow
and piped as raw RGB into ffmpeg; narration is synthesized locally-bound
text-to-speech; subtitles are burned in from a generated SRT.

```bash
# 1. capture real output — do this first, the film reads from these files
cd assay
make video-captures

# 2. render
cd ..
python film/render_film.py            # full render
python film/render_film.py --script   # just print the scene list and durations
```

`film/render_film.py` caches the expensive stages in a work directory: narration
per scene, `silent.mp4`, the mixed track. Re-running with the same directory
reuses them, so a subtitle tweak costs twenty seconds rather than ten minutes.

## Why the captions are sentences

The first version broke cues at 78 characters and produced fragments like
"trusted." on its own line. Subtitles are read, not parsed; a cue should be a
sentence, and it should sit above whatever the frame is showing rather than on
top of it.

## What is deliberately not in it

- **No music.** A synthesised score would compete with the narration and add
  nothing to a technical argument.
- **No stock footage, no people, no office b-roll.** The subject is a command
  that prints a table.
- **No claim that the tool has made a subnet safer.** It has not, and the film
  says so in the same place it says what the tool does.
