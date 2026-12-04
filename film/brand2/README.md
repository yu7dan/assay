# assay brand film v2 — vibe-motion build

The brand film, rebuilt on the open-source vibe-motion stack
(`npm create vibe-motion@latest` → Remotion 4 + pnpm) instead of hand-drawn SVG.

## What is here

| path | what |
|---|---|
| `out/assay-brand-sample.mp4` | the 8.0 s style sample: 1920×1080, 30 fps, h264 + aac, silent |
| `motion/film/config.js` | every constant: palette, fonts, shot boundaries, camera targets, copy |
| `motion/film/Scene.jsx` | the three shots and the two transitions |
| `motion/film/SiteLayer.jsx` | frames a real capture of the live site with a camera |
| `motion/film/FurnaceMark.jsx` | the logo motion, one cell at a time |
| `motion/film/ease.js` | pure easing and stagger helpers |
| `src/logo-cells.json` | the official mark quantised to a 4 px grid (3 966 cells) |
| `src/site-crops.json` | where each site capture sits in the page's own CSS pixels |
| `tools/vectorize_logo.py` | the quantiser that produced `public/brand/assay-mark.svg` |
| `ASSETS.md` | every asset, its source and its licence |

## The sample, shot by shot

| frames | shot | what moves |
|---|---|---|
| 0–90 | the live home page | the camera pulls back from the site's own headline, "Test the scoring rule. Before the miners do." |
| 78–154 | the live findings page | one fast scroll carries the home page out and the findings page in; the camera pushes in on the row that reads `Broke it · 3 of 7`; a lower third states the number and attributes it |
| 138–240 | the mark and the wordmark | the lower third grows into the night the logo is built on; the furnace assembles from its own pixels, the fire catches, the gold pours, the wisp climbs, two bubbles pop; `assay` cascades in; the tagline settles |

Transitions are the same element doing the next job: the scroll is the page
change, and the caption band is the background of the last shot.

## Build

```sh
cd film/brand2
pnpm install                      # once
node scripts/remotion-ensure-browser.mjs   # once: Chrome Headless Shell

# one frame
node scripts/remotion-cli.mjs still AssayBrandSample out/stills/f120.png --frame=120

# the film
node scripts/remotion-cli.mjs render AssayBrandSample out/assay-brand-sample.mp4 \
  --codec=h264 --pixel-format=yuv420p --image-format=png --crf=16 --concurrency=2
```

`scripts/remotion-cli.mjs` is the scaffold's own wrapper; it pins the shared
Chrome Headless Shell from `~/Library/Caches/com.zjucat.create-vive-motion`.

## How the logo was vectorised

The mark in `assets/logo/assay-mark-512.png` is pixel art drawn on an irregular
5–7 px lattice with antialiased edges, so it is not traced — it is quantised onto
a regular grid, and each cell keeps the alpha-weighted mean colour of the source
pixels it covers. That is the pixel2motion route (raster → minimal geometry →
motion), and it keeps the mark's own pixels rather than redrawing it:

| cell | cells | silhouette IoU vs the PNG |
|---|---|---|
| 8 px | 1 012 | 0.955 |
| 6 px | 1 763 | 0.961 |
| **4 px** | **3 966** | **0.979** |

4 px is used. Cells are grouped into five semantic parts — `furnace`, `fire`,
`gold`, `wisp`, `bubble` — and each part is choreographed separately. The last ten
frames of the logo motion cross-fade to the official PNG, so the film lands on
the repository's own asset and not on a rendering of it.

## Rules this build keeps

- Real material only: captures of the deployed site, the repository's logo, the
  site's own fonts and colours. Nothing staged, nothing generated.
- One number stated by the film: `3 of 7`, attributed on screen to the official
  Bittensor subnet template.
- The object under test is called the **scoring rule**; the wordmark is **assay**.
- No claim that anything was made safer, adopted, or runs in production.
- The vibe-motion skills are installed locally and used as tools; none of their
  files are in this repository.
