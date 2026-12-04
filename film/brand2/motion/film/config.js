// One place for every constant the film reads.

export const FILM = Object.freeze({
  fps: 30,
  width: 1920,
  height: 1080,
});

// 120 BPM at 30 fps: a beat is 15 frames and a bar is 60 frames, so every cut
// sits on a bar line and the score is written against the picture frame for
// frame.
export const TEMPO = Object.freeze({ bpm: 120, beat: 15, bar: 60 });

// 18 bars = 36 s.
export const DURATION_FRAMES = 1080;

// Colours read from the live site's own stylesheets (site/app/globals.css and
// the site theme): --color-background-surface, --color-accent,
// --color-background-card.
export const COLOR = Object.freeze({
  ivory: "#faf8f4",
  ink: "#111318",
  night: "#0a0b0d",
  panel: "#111317",
  steel: "#191c22",
  hairline: "#262a32",
  accent: "#e44a0a",
  accentHot: "#ff5a1f",
  gold: "#ffb347",
  whiteHot: "#ffe9c9",
  mute: "#7b8494",
  tileFrom: "#fbe9e5",
  tileTo: "#f5ecec",
  tileEdge: "#dcd3d2",
});

export const FONT = Object.freeze({
  sans: '"Inter Variable", "Inter", system-ui, sans-serif',
  mono: '"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, monospace',
  wordmark: '"Silkscreen", ui-monospace, monospace',
});

// Shot boundaries in frames. `surface` and `furnace` share one stage and one
// camera move; the cut between `furnace` and `result` is a flare on the bar
// line.
export const SHOT = Object.freeze({
  rule: { from: 0, to: 120 },
  surface: { from: 120, to: 300 },
  furnace: { from: 300, to: 480 },
  result: { from: 480, to: 720 },
  proof: { from: 720, to: 840 },
  lockup: { from: 840, to: 1080 },
});

// The seven cells: the film's actors. They are identical from the outside —
// that is the point — until the beam shows which three are hollow.
export const CELL = Object.freeze({
  count: 7,
  size: 140,
  gap: 44,
  radius: 26,
  rowY: 540,
  // the three that break, by index
  broken: [0, 3, 5],
});

// Cell centres on the 1920-wide stage. The fourth cell sits dead centre.
export const CELL_X = Object.freeze(
  Array.from({ length: CELL.count }, (_, index) => {
    const total = CELL.count * CELL.size + (CELL.count - 1) * CELL.gap;
    return (1920 - total) / 2 + CELL.size / 2 + index * (CELL.size + CELL.gap);
  })
);

// The furnace mouth the cells are fed into, on the same stage, below the row.
export const FURNACE = Object.freeze({
  cx: 960,
  cy: 1010,
  width: 1240,
  height: 430,
  radius: 46,
});

// The lower third: the one number this film states, and what it is about.
export const BAND = Object.freeze({
  from: 540, // bar 9, the downbeat the score hits
  rise: 12,
  to: 660,
  fall: 12,
  height: 132,
});

// The two real captures of the live site, each on screen for two seconds and
// each inside a card, not a scrolling recording. `zoom` is screen pixels per
// page CSS pixel inside the card. `cx`/`cy` are the centre of the shot in the
// page's CSS pixels: both are chosen so the card's edges fall in the page's own
// whitespace and no line of the real page is cut through.
export const PROOF = Object.freeze({
  width: 1180,
  height: 664,
  cards: [
    {
      src: "site/tools-check.jpg",
      crop: "tools-check",
      // the whole "Official v11 Template" panel, header included
      cx: 1206,
      cy: 821,
      zoom: 1.05,
      zoomTo: 1.08,
      from: 720,
      to: 780,
    },
    {
      src: "site/full-findings.jpg",
      crop: "full-findings",
      // finding 1, from its heading down to the last row of its score table
      cx: 1065,
      cy: 1085,
      zoom: 1.2,
      zoomTo: 1.24,
      from: 780,
      to: 840,
    },
  ],
});

export const HOST = "assay-bittensor.vercel.app";

export const COPY = Object.freeze({
  supers: [
    { from: 18, to: 112, text: "every subnet runs a scoring rule" },
    { from: 136, to: 292, text: "on the surface, they all look the same" },
    { from: 316, to: 470, text: "assay runs the adversaries against it" },
  ],
  number: "3 of 7",
  attribution: "scenarios broken by the official Bittensor subnet template",
  proofLabel: "the live site",
  wordmark: "assay",
  tagline: "Test the scoring rule before the miners do.",
});

// The lockup starts on the bar line, as the last card leaves.
export const LOCKUP_FROM = 840;
