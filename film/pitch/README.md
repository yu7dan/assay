# assay Short Pitch — ~60 s project pitch film

`assay-pitch.mp4` — 61.5 s, 1920×1080, 24 fps, −14.2 LUFS, stereo.

Structure (plan A): about 26 s product, about 32 s go-to-market, 3.5 s close.
The product detail stays in `docs/video/assay-demo.mp4`.

## Build

```sh
cd film/pitch
npm install                       # once: @napi-rs/canvas
pip install numpy soundfile       # once
sh build.sh                       # timeline → checks → sound → picture → mux
```

`build.sh` needs `ffmpeg` and `ffprobe`; set `FFMPEG=` / `FFPROBE=` if they are
not on `PATH`. Everything else is in this folder.

## What the build asserts

`node render.js check` fails the build if any of these break:

- **No frame enters the caption band.** The lowest content edge across all
  1,476 frames is measured, not eyeballed; the existing demo film had a 25 s
  overlap at 1:05–1:30 that this check would have caught.
- **Captions hold.** Every cue is a full sentence, on screen ≥ 1.8 s and ≥ the
  spoken line, and never across the cut of the shot it belongs to.
- **Terminal output is real.** Every terminal string drawn is a verbatim
  substring of a file in `captures/`.

`python3 asr_check.py` transcribes every narration line back and compares it
with the script.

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
