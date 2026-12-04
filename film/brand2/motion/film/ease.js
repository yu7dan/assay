// Pure helpers. Every value is a function of its inputs, so any frame can be
// rendered on its own (Remotion renders out of order).

export const clamp01 = (value) => Math.min(1, Math.max(0, value));

export const lerp = (a, b, t) => a + (b - a) * t;

/** Progress of `frame` through [start, start + length], clamped to 0..1. */
export const span = (frame, start, length) =>
  clamp01((frame - start) / Math.max(1, length));

export const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);

export const easeInOutCubic = (t) =>
  t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

export const easeOutQuint = (t) => 1 - Math.pow(1 - t, 5);

export const easeInCubic = (t) => t * t * t;

export const easeOutExpo = (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * t));

/** Overshoots past 1 and settles: the "commit then brake" curve. */
export const easeOutBack = (t, overshoot = 1.4) => {
  const c3 = overshoot + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + overshoot * Math.pow(t - 1, 2);
};

/** Deterministic 0..1 from an integer, for per-cell stagger without Math.random. */
export const hash01 = (n) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

/** Cubic-bezier easing, evaluated directly (no CSS, no browser state). */
export const bezier = (x1, y1, x2, y2) => {
  const cx = 3 * x1;
  const bx = 3 * (x2 - x1) - cx;
  const ax = 1 - cx - bx;
  const cy = 3 * y1;
  const by = 3 * (y2 - y1) - cy;
  const ay = 1 - cy - by;
  const sampleX = (t) => ((ax * t + bx) * t + cx) * t;
  const sampleY = (t) => ((ay * t + by) * t + cy) * t;
  const slopeX = (t) => (3 * ax * t + 2 * bx) * t + cx;
  return (x) => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let t = x;
    for (let i = 0; i < 8; i += 1) {
      const dx = sampleX(t) - x;
      if (Math.abs(dx) < 1e-5) break;
      const d = slopeX(t);
      if (Math.abs(d) < 1e-6) break;
      t -= dx / d;
    }
    return sampleY(clamp01(t));
  };
};

export const swift = bezier(0.22, 1, 0.36, 1); // fast commit, long brake
export const whip = bezier(0.7, 0, 0.16, 1); // anticipation then snap

/** Blend two #rrggbb colours. Pure, so any frame can be rendered alone. */
export const mixHex = (from, to, t) => {
  const parse = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
  const a = parse(from);
  const b = parse(to);
  const k = clamp01(t);
  return `#${a
    .map((channel, i) =>
      Math.round(lerp(channel, b[i], k))
        .toString(16)
        .padStart(2, "0")
    )
    .join("")}`;
};
