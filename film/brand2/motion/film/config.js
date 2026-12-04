// One place for every constant the sample film reads.

export const FILM = Object.freeze({
  fps: 30,
  width: 1920,
  height: 1080,
});

// Colours read from the live site's stylesheet (site/app/globals.css and
// site/themes/as2ay/as2ay.css): --color-background-surface, --color-accent,
// --color-background-card.
export const COLOR = Object.freeze({
  ivory: "#faf8f4",
  ink: "#111318",
  night: "#0a0b0d",
  panel: "#111317",
  hairline: "#1d2026",
  accent: "#e44a0a",
  accentHot: "#ff5a1f",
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

// Shot boundaries in frames. Overlaps are the transitions.
export const SHOT = Object.freeze({
  hero: { from: 0, to: 90 },
  findings: { from: 78, to: 154 },
  lockup: { from: 138, to: 240 },
});

export const DURATION_FRAMES = 240;

// Camera targets, in the live page's own CSS pixels (1920 wide).
export const CAMERA = Object.freeze({
  hero: {
    start: { cx: 640, cy: 380, zoom: 1.5 },
    end: { cx: 960, cy: 540, zoom: 1.0 },
  },
  findings: {
    start: { cx: 960, cy: 1090, zoom: 1.0 },
    end: { cx: 880, cy: 1205, zoom: 1.9 },
  },
});

export const COPY = Object.freeze({
  number: "3 of 7",
  attribution: "the official Bittensor subnet template",
  wordmark: "assay",
  tagline: "Test the scoring rule before the miners do.",
});
