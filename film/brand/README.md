# assay brand film — 56 s

**`assay-brand.mp4` — 56.000 s, 1920×1080, 30 fps, h264 + aac, −14.0 LUFS, stereo.**

A brand film, not an explainer. One shape carries the whole film: a gold ring that is
always the same size and in the same place, and a bead that rides it once per bar, so
that on every cut the bead is at twelve o'clock. What changes at each cut is the world
the ring is in. The ring ends as the mouth of the pixel furnace in `assets/logo/`.

No narration, no terminal, no code on screen, no table, no list, no price, no version.
One number in the whole film: **3 of 7**.

## Build

```sh
cd film/brand
npm install                                   # once: @napi-rs/canvas
pip install numpy soundfile                   # once
sh build.sh                                   # timeline → rules → music → picture → master → measure
```

`build.sh` needs `ffmpeg` and `ffprobe`; set `FFMPEG=` / `FFPROBE=` if they are not on
`PATH`, `NODE_PATH=` for the canvas module, `PYTHON=` for the interpreter. Set `PARTS=1`
to render on one core.

## What the build asserts

`node render.js check` fails the build if any of these break:

- **The grid.** Every cut is a bar line at 120 BPM; every word lands on the eighth-note
  grid; no shot has fewer than 1.0 s of hold after its last word.
- **One sentence per shot**, nine words at most.
- **One number in the film**, and it is `3 of 7`. Every other string on screen is checked
  for digits, and every file-name label is checked to be a file that exists in this
  repository.
- **Nothing the repository says is unproven.** No string on screen may contain *safer*,
  *secure*, *adopt*, *customer*, *production*, *trusted by*, *used by*, or *as2ay*.
- **The object under test is named.** A shot must say *scoring rule*.
- **Type never touches the subject.** Each text box is tested against the subject's box.
- **The relay.** The bead is at twelve o'clock on every cut, and the ring's radius is the
  same on both sides of every cut.
- **No frame is near black.** Five frames per shot are sampled and their mean luma must
  stay above 26.

`check.py` then measures the encoded file — cuts against the beat grid, the relay on both
sides of every cut, black frames, loudness, whitespace — and writes `out/CHECKS.md`.

## Files

| file | what |
|---|---|
| `STORYBOARD.md` | the shot list and the beat grid |
| `FACTS.md` | every string and claim in the film, with its source |
| `CREDITS` | third-party assets and licences |
| `timeline.js` | the single source of truth for cuts, type and geometry |
| `render.js` | the picture: `render(t)` draws one frame |
| `music.py` | the score, synthesised |
| `master.py` | two-pass loudness mastering and mux |
| `check.py` | measurements taken from the encoded file |
| `timeline.json` | generated; do not hand-edit |
