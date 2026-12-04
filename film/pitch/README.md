# assay Short Pitch — ~60 s project pitch film

`assay-pitch.mp4` — 62.0 s, 1920×1080, 24 fps, −14.2 LUFS, stereo.

Structure (plan A): about 27 s product, about 31.5 s go-to-market, 3.5 s close.
The product detail stays in `docs/video/assay-demo.mp4`.

## Build

```sh
cd film/pitch
npm install                       # once: @napi-rs/canvas
pip install numpy soundfile faster-whisper   # once
sh build.sh                       # timeline → checks → sound → picture → mux
```

`build.sh` needs `ffmpeg` and `ffprobe`; set `FFMPEG=` / `FFPROBE=` if they are
not on `PATH`. `PYTHON` selects the interpreter used for both `sound.py` and
`asr_check.py`; set it if the default `python3` lacks numpy, soundfile or
faster-whisper. Everything else is in this folder.

## What the build asserts

`node render.js check` fails the build if any of these break:

- **No frame enters the caption band.** The lowest content edge across all
  1,488 frames is measured, not eyeballed; the existing demo film had a 25 s
  overlap at 1:05–1:30 that this check would have caught.
- **Captions hold.** Every cue is a full sentence, on screen ≥ 1.8 s and ≥ the
  spoken line, and never across the cut of the shot it belongs to.
- **Terminal output is real.** Every terminal string drawn is a verbatim
  substring of a file in `captures/`.

`build.sh` then runs `asr_check.py`, which transcribes every narration line back
and compares it with the script. If faster-whisper is not installed the build
prints `SKIPPED: asr_check.py needs faster-whisper` and continues — it says so
rather than passing silently, so a green build without that line is not a
claim that the narration was verified.

## Regenerating the captures

The film reads `captures/*.txt`. To refresh them:

```sh
cd ../..                                     # the repo root
make video-captures                          # writes /tmp/vid/*.txt
cd film/pitch/captures
curl -O https://raw.githubusercontent.com/yu7dan/assay/main/examples/real/subnet_template.py
curl -O https://raw.githubusercontent.com/yu7dan/assay/main/examples/hardened.py
uvx --from assay-bittensor assay run subnet_template.py --no-color > uvx_template.txt
uvx --from assay-bittensor assay run hardened.py --no-color > uvx_hardened.txt
```

Then re-run `sh build.sh`.

## Files

| file | what |
|---|---|
| `TREATMENT.md` | structure, shot list, sound design |
| `FACTS.md` | every number and claim, with its source |
| `CREDITS` | third-party assets and licences |
| `timeline.json` | generated; do not hand-edit |
| `make_timeline.py` | builds the timeline from measured voice durations |
| `render.js` | the picture: `render(t)` draws one frame |
| `sound.py` | voice placement, print foley, mix |
| `asr_check.py` | speech-to-text check of the narration |
| `subtitles_en.srt` | sidecar subtitles (the film also has them burned in) |
