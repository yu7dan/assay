# assay demo film — a walkthrough, start to finish

**`assay-demo.mp4` — 2 minutes 14 seconds, 1920×1080, 24 fps, h264 + aac, −14.1 LUFS.**

A demonstration, not a pitch: six steps, each one a real command with its real
output on screen, and a narration that says what is being done, why, and what
the result means. It supersedes `docs/video/assay-demo.mp4` (3:30.73).

Read `STORYBOARD.md` for the shot list, and `FACTS.md` for every number on
screen and where it comes from.

## Build

```sh
cd film/demo
npm install                        # once: @napi-rs/canvas
pip install numpy soundfile edge-tts faster-whisper   # once
sh build.sh                        # capture → voice → checks → picture → mux → verify
```

`build.sh` needs `ffmpeg` and `ffprobe`; set `FFMPEG=` / `FFPROBE=` if they are
not on `PATH`. `PYTHON` selects the interpreter used for `voice.py`,
`make_timeline.py`, `sound.py` and `asr_check.py`.

The captures run the checkout with `uv run`; `assay scan` and `assay check`
add `--extra chain` for the optional chain dependencies.

Two switches, both of which print what they skipped rather than passing
silently:

- `SKIP_CAPTURE=1` reuses the committed captures. `capture.sh` re-runs the six
  local `uv run` commands; `assay scan` and `assay check --netuid` read the live
  chain, so a fresh capture changes the scan rows and can change the check
  ranking.
- `SKIP_VOICE=1` reuses `voice/*.mp3`.

## What the build asserts

`node render.js check` fails the build if any of these break:

- **No frame enters the caption band.** The lowest content edge is measured on
  all 3,216 frames, not eyeballed. The old film had a 25 s overlap at
  1:05–1:30 that this check would have caught.
- **Captions hold.** Every cue is a full sentence, on screen ≥ 1.8 s and ≥ the
  spoken line, never across the cut of the shot it belongs to, and never
  wrapping to a one-word last line.
- **Terminal output is real.** Every terminal string drawn — the command, the
  rows, the paragraphs, the summary lines — is a verbatim substring of a file
  in `captures/`, or of the `.cmd` file recording the command that was run.
  Strings that are ours rather than the tool's (the re-columned table headers,
  the `captured … · excerpt` label, the paper notes) are tracked separately and
  are not held to that rule.
- **A re-colummed table may move a value, never reorder one.** On every frame
  the tokens drawn as terminal text must appear in the same order as in the
  capture they came from, so a re-columned table cannot drift out of the tool's
  order.
- **A terminal card carries only that shot's capture.** Every string drawn
  inside a card must be a substring of the capture that shot was cut from (or
  of its `.cmd`), or be in the `OURS` list in `render.js` — the shell prompt,
  the three re-columned column names, the `captured … · excerpt` label — or be a
  caption. Checking against the shot's own capture is the point: `verdict` is a
  word in `check.txt`, and it must not pass as a column name in a table cut
  from `template.txt`, which never prints it.
- **Terminal text stays inside its card.** The shots that quote a capture on
  paper (`s05`, `s06`, the two commands on the close) are the only exceptions.
  This catches a card drawn shorter than the rows it holds.
- **The finding is in the film.** The official template's `3 of 7 scenarios
  measured past the line this project draws` line is in the capture *and* is
  drawn.
- **No banned jargon** in body copy or captions, and **no version number**
  anywhere on screen.

`build.sh` then runs `asr_check.py`, which transcribes every narration line back
and compares it with the script. If faster-whisper is not installed the build
prints `SKIPPED: asr_check.py needs faster-whisper` and continues — a green
build without that line is not a claim that the narration was verified.

`verify.sh` checks the file that was written, not the plan that produced it:
container and streams, `blackdetect` over the whole file, and the integrated
loudness from `ebur128`.

## Regenerating the captures

```sh
sh capture.sh     # writes captures/*.{txt,cmd,exit} and captures/SHA256SUMS
```

## Files

| file | what |
|---|---|
| `STORYBOARD.md` | the shot list and the rules this cut keeps |
| `FACTS.md` | every number and claim, with its source |
| `CREDITS` | third-party assets and licences |
| `script.py` | the narration, the shot list, and the two speech allowances |
| `voice.py` | synthesises the narration with edge-tts |
| `make_timeline.py` | builds `timeline.json` from the measured voice durations |
| `render.js` | the picture: `render(t)` draws one frame; `check` asserts the rules |
| `sound.py` | voice placement, print foley, mix |
| `asr_check.py` | speech-to-text check of the narration |
| `capture.sh` | runs the six commands and writes the captures |
| `verify.sh` | checks the finished file |
| `timeline.json` | generated; do not hand-edit |
| `subtitles_en.srt` | sidecar subtitles (the film also has them burned in) |
