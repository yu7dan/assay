// assay brand film — the picture. render(t) draws one frame.
//
//   node render.js frames      raw RGB24 on stdout, for ffmpeg
//   node render.js check       the film's own rules, asserted (fails the build)
//   node render.js stills      PNG stills, into out/
//
// No stock footage, no screen capture, no generated imagery: every pixel is
// drawn here. The only bitmap is the repository's own logo.

const path = require('path');
const fs = require('fs');
const { createCanvas, GlobalFonts, loadImage } = require('@napi-rs/canvas');
const T = require('./timeline.js');

const HERE = __dirname;
GlobalFonts.registerFromPath(path.join(HERE, 'fonts/InstrumentSerif-Regular.ttf'), 'Instrument Serif');
GlobalFonts.registerFromPath(path.join(HERE, 'fonts/JetBrainsMono.ttf'), 'JetBrains Mono');

const { W, H, FPS, RING, BEAT, EIGHTH, BAR, DUR, ORBIT, SAT_R, SATS } = T;
const TAU = Math.PI * 2;

// ---------------------------------------------------------------- palette ---
const INK = '#14100D';
const IVORY = '#F4EFE6';
const CREAM = '#F3ECDD';
const MUTED = '#A2978A';
const GOLD = '#F2B03C';
const GOLD_HI = '#FFE39A';
const GOLD_LO = '#B8742A';
const MOLTEN = '#FF7A1A';
const EMBER = '#E44A0A';

// One ground per world. A dark family for the questions and the work; ivory for
// the close. The glow keeps every frame well clear of black.
const GROUNDS = {
  coin: { base: '#261A11', glow: 'rgba(150,74,18,0.62)' },
  dial: { base: '#14212A', glow: 'rgba(28,78,104,0.62)' },
  eye: { base: '#241A22', glow: 'rgba(96,40,76,0.62)' },
  void: { base: '#1A1A21', glow: 'rgba(60,60,84,0.52)' },
  copy: { base: '#271B11', glow: 'rgba(150,74,18,0.62)' },
  eight: { base: '#132224', glow: 'rgba(24,82,76,0.62)' },
  echo: { base: '#20172B', glow: 'rgba(76,40,116,0.62)' },
  suite: { base: '#241A12', glow: 'rgba(140,70,18,0.60)' },
  breath: { base: '#32261A', glow: 'rgba(170,96,34,0.62)' },
  crucible: { base: IVORY, glow: 'rgba(255,214,140,0.55)' },
  logo: { base: IVORY, glow: 'rgba(255,214,140,0.55)' },
};

// ----------------------------------------------------------------- helpers ---
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, p) => a + (b - a) * p;
const easeOut = (p) => 1 - Math.pow(1 - clamp(p), 3);
const easeInOut = (p) => { p = clamp(p); return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; };
const smooth = (p) => { p = clamp(p); return p * p * (3 - 2 * p); };

function shotAt(t) {
  for (const s of T.shots) if (t >= s.t0 && t < s.t1) return s;
  return T.shots[T.shots.length - 1];
}

const SUITE_GROUND = { template: 'suite', sn34: 'eight', sn22: 'eye', sn44: 'echo', hardened: 'suite' };
// The ground never changes inside a shot, so it is drawn once and blitted.
const groundCache = {};
function ground(ctx, shot) {
  const key = shot.world === 'suite' ? SUITE_GROUND[shot.suite] : shot.world;
  if (!groundCache[key]) {
    const c = createCanvas(W, H);
    const x = c.getContext('2d');
    const g = GROUNDS[key];
    x.fillStyle = g.base;
    x.fillRect(0, 0, W, H);
    const grad = x.createRadialGradient(RING.cx, RING.cy, 0, RING.cx, RING.cy, 1250);
    grad.addColorStop(0, g.glow);
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = grad;
    x.fillRect(0, 0, W, H);
    groundCache[key] = c;
  }
  ctx.drawImage(groundCache[key], 0, 0);
}

function halo(ctx, cx, cy, r, color, spread, alpha) {
  if (alpha <= 0) return;
  const g = ctx.createRadialGradient(cx, cy, Math.max(0, r - spread), cx, cy, r + spread);
  g.addColorStop(0, 'rgba(0,0,0,0)');
  g.addColorStop(0.5, color);
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(cx, cy, r + spread, 0, TAU);
  ctx.fill();
  ctx.restore();
}

function ringStroke(ctx, cx, cy, r, w, color, alpha = 1) {
  if (alpha <= 0) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.lineWidth = w;
  ctx.strokeStyle = color;
  ctx.beginPath();
  ctx.arc(cx, cy, r - w / 2, 0, TAU);
  ctx.stroke();
  ctx.restore();
}

// The gold ring. Its outer radius is exactly r, so the relay measures cleanly.
function goldRing(ctx, cx, cy, r, o = {}) {
  const w = o.w || 13;
  const alpha = o.alpha === undefined ? 1 : o.alpha;
  if (alpha <= 0) return;
  halo(ctx, cx, cy, r, 'rgba(242,176,60,0.55)', r * 0.32, 0.5 * alpha);
  const g = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
  g.addColorStop(0, GOLD_HI);
  g.addColorStop(0.45, GOLD);
  g.addColorStop(1, GOLD_LO);
  ringStroke(ctx, cx, cy, r, w, g, alpha);
}

function crackedRing(ctx, cx, cy, r, w, alpha = 1, seed = 0) {
  if (alpha <= 0) return;
  halo(ctx, cx, cy, r, 'rgba(255,90,20,0.85)', r * 0.75, 0.75 * alpha);
  const gaps = [[0.06, 0.17], [0.42, 0.5], [0.76, 0.86]];
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.lineWidth = w + 2;
  ctx.strokeStyle = '#FF5A14';
  ctx.lineCap = 'butt';
  let a = gaps[gaps.length - 1][1] - 1;
  for (const [g0, g1] of gaps) {
    ctx.beginPath();
    ctx.arc(cx, cy, r - w / 2, a * TAU, g0 * TAU);
    ctx.stroke();
    a = g1;
  }
  ctx.lineWidth = Math.max(3, w * 0.42);
  ctx.strokeStyle = '#FFD9A0';
  for (const [g0, g1] of gaps) {
    const ang = ((g0 + g1) / 2) * TAU + seed;
    const c = Math.cos(ang), s = Math.sin(ang);
    ctx.beginPath();
    ctx.moveTo(cx + c * (r - w * 1.7), cy + s * (r - w * 1.7));
    ctx.lineTo(cx + c * (r + w * 1.5), cy + s * (r + w * 1.5));
    ctx.stroke();
  }
  ctx.restore();
}

function dashedRing(ctx, cx, cy, r, w, color, alpha = 1) {
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.setLineDash([9, 9]);
  ctx.lineWidth = w;
  ctx.strokeStyle = color;
  ctx.beginPath();
  ctx.arc(cx, cy, r - w / 2, 0, TAU);
  ctx.stroke();
  ctx.restore();
}

// The bead: one revolution per bar, so it is at 12 o'clock on every bar line.
function beadAngle(t) {
  return -Math.PI / 2 + TAU * (((t % T.BEAD_PERIOD) + T.BEAD_PERIOD) % T.BEAD_PERIOD) / T.BEAD_PERIOD;
}
function bead(ctx, t, cx, cy, r, alpha = 1, color = GOLD_HI) {
  if (alpha <= 0) return;
  const a = beadAngle(t);
  const bx = cx + Math.cos(a) * (r - 6);
  const by = cy + Math.sin(a) * (r - 6);
  halo(ctx, bx, by, T.BEAD_R, 'rgba(255,227,154,0.9)', 26, 0.7 * alpha);
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(bx, by, T.BEAD_R, 0, TAU);
  ctx.fill();
  ctx.restore();
}

function satPos(i, n, orbit) {
  const ang = -Math.PI / 2 + (TAU / n) * (i + 0.5);
  return { x: RING.cx + Math.cos(ang) * orbit, y: RING.cy + Math.sin(ang) * orbit };
}

// ------------------------------------------------------------------ worlds --
function worldCoin(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  const p = 0.45 + 0.55 * easeOut(u / 0.2);
  halo(ctx, cx, cy, r, 'rgba(242,176,60,0.8)', r * 0.6, 0.6 * p);
  const g = ctx.createRadialGradient(cx - r * 0.35, cy - r * 0.4, r * 0.1, cx, cy, r);
  g.addColorStop(0, GOLD_HI);
  g.addColorStop(0.55, GOLD);
  g.addColorStop(1, GOLD_LO);
  ctx.save();
  ctx.globalAlpha = p;
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, TAU);
  ctx.fill();
  ctx.restore();
  ringStroke(ctx, cx, cy, r, 11, 'rgba(255,240,200,0.85)', 0.9 * p);
  ringStroke(ctx, cx, cy, r * 0.68, 5, 'rgba(120,66,20,0.55)', 0.8 * p);
  bead(ctx, t, cx, cy, r, 1, '#FFF6DC');
}

function worldDial(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  goldRing(ctx, cx, cy, r);
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(-u * 0.35);
  for (let i = 0; i < 60; i++) {
    const major = i % 5 === 0;
    const a = (i / 60) * TAU;
    const r0 = r + 20;
    const r1 = r + (major ? 52 : 34);
    ctx.globalAlpha = major ? 0.95 : 0.5;
    ctx.strokeStyle = major ? GOLD_HI : GOLD;
    ctx.lineWidth = major ? 4 : 2;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
    ctx.lineTo(Math.cos(a) * r1, Math.sin(a) * r1);
    ctx.stroke();
  }
  ctx.restore();
  bead(ctx, t, cx, cy, r);
}

function worldEye(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  const blink = Math.max(0, 1 - Math.abs((u - 2.75) / 0.18));
  const open = 1 - 0.82 * smooth(blink);
  ctx.save();
  ctx.globalAlpha = 0.75;
  ctx.strokeStyle = CREAM;
  ctx.lineWidth = 5;
  for (const sgn of [-1, 1]) {
    ctx.beginPath();
    ctx.ellipse(cx, cy, r + 46, (r + 46) * 0.62 * open, 0, sgn > 0 ? 0 : Math.PI, sgn > 0 ? Math.PI : TAU);
    ctx.stroke();
  }
  ctx.restore();
  halo(ctx, cx, cy, r, 'rgba(242,176,60,0.5)', r * 0.3, 0.5);
  ctx.save();
  ctx.fillStyle = '#0C080B';
  ctx.beginPath();
  ctx.arc(cx, cy, r - 6, 0, TAU);
  ctx.fill();
  ctx.restore();
  goldRing(ctx, cx, cy, r);
  const look = Math.sin(clamp((u - 0.5) / 3.0) * TAU) * 52;
  ctx.save();
  ctx.fillStyle = CREAM;
  ctx.beginPath();
  ctx.arc(cx + look, cy, 62, 0, TAU);
  ctx.fill();
  ctx.fillStyle = '#0C080B';
  ctx.beginPath();
  ctx.arc(cx + look, cy, 27, 0, TAU);
  ctx.fill();
  ctx.fillStyle = 'rgba(255,255,255,0.85)';
  ctx.beginPath();
  ctx.arc(cx + look - 18, cy - 20, 9, 0, TAU);
  ctx.fill();
  ctx.restore();
  bead(ctx, t, cx, cy, r);
}

function worldVoid(ctx, shot, t) {
  const { cx, cy, r } = RING;
  halo(ctx, cx, cy, r, 'rgba(243,236,221,0.35)', r * 0.3, 0.5);
  ringStroke(ctx, cx, cy, r, 4, CREAM, 0.9);
  bead(ctx, t, cx, cy, r, 1, CREAM);
}

function worldCopy(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  const p = easeOut((u - 0.25) / 0.5);
  const ox = 300;
  goldRing(ctx, cx, cy, r);
  goldRing(ctx, cx + ox * p, cy, r, { alpha: p });
  bead(ctx, t, cx, cy, r);
}

function worldEight(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  for (let i = 0; i < 7; i++) {
    const at = 0.25 + i * 0.125;
    const p = easeOut((u - at) / 0.18);
    if (p <= 0) continue;
    const s = satPos(i, 7, ORBIT);
    goldRing(ctx, s.x, s.y, SAT_R * (0.6 + 0.4 * p), { w: 9, alpha: p });
  }
  goldRing(ctx, cx, cy, r);
  bead(ctx, t, cx, cy, r);
}

function worldEcho(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  for (let k = 0; k < 4; k++) {
    const ph = ((u / 1.5) + k / 4) % 1;
    ringStroke(ctx, cx, cy, r + ph * 100, 5, GOLD, Math.pow(1 - ph, 1.6) * 0.55);
  }
  goldRing(ctx, cx, cy, r);
  bead(ctx, t, cx, cy, r);
}

function worldSuite(ctx, shot, t) {
  const u = t - shot.t0;
  const { cx, cy, r } = RING;
  const kind = shot.suite;

  if (kind === 'sn34') {
    // one becomes eight: the satellites arrive on sixteenths
    for (let i = 0; i < 7; i++) {
      const at = 0.25 + i * 0.125;
      const p = easeOut((u - at) / 0.18);
      if (p <= 0) continue;
      const s = satPos(i, 7, ORBIT);
      goldRing(ctx, s.x, s.y, SAT_R * (0.6 + 0.4 * p), { w: 9, alpha: p });
    }
    goldRing(ctx, cx, cy, r);
    bead(ctx, t, cx, cy, r);
    return;
  }

  const cracked = { template: [1, 3, 5], sn22: [2], sn44: [4], hardened: [1, 3, 5] }[kind] || [];
  const dashed = kind === 'sn22' ? [0] : [];
  const echoing = kind === 'sn44' ? [1] : [];

  for (let i = 0; i < SATS; i++) {
    const s = satPos(i, SATS, ORBIT);
    if (echoing.includes(i)) {
      for (let k = 0; k < 3; k++) {
        const ph = ((u / 1.0) + k / 3) % 1;
        ringStroke(ctx, s.x, s.y, SAT_R + ph * 44, 4, GOLD_HI, Math.pow(1 - ph, 1.5) * 0.7);
      }
      goldRing(ctx, s.x, s.y, SAT_R, { w: 10 });
      continue;
    }
    if (dashed.includes(i)) { dashedRing(ctx, s.x, s.y, SAT_R, 8, MUTED, 0.95); continue; }
    if (cracked.includes(i)) {
      let a = 1;
      if (kind === 'template') a = clamp((u - (1.0 + cracked.indexOf(i) * 0.5)) / 0.12);
      if (kind === 'hardened') a = 1 - clamp((u - (1.0 + cracked.indexOf(i) * 1.0)) / 0.25);
      if (a <= 0) { goldRing(ctx, s.x, s.y, SAT_R, { w: 10 }); continue; }
      crackedRing(ctx, s.x, s.y, SAT_R, 10, a, i * 0.7);
      if (a < 1) goldRing(ctx, s.x, s.y, SAT_R, { w: 10, alpha: 1 - a });
      continue;
    }
    goldRing(ctx, s.x, s.y, SAT_R, { w: 10 });
  }
  goldRing(ctx, cx, cy, r);
  bead(ctx, t, cx, cy, r);
}

function worldBreath(ctx, shot, t) {
  const u = t - shot.t0;
  const p = easeInOut(u / (shot.t1 - shot.t0));
  const { cx, cy } = RING;
  const r = lerp(RING.r, T.RING_END_R, p);
  const fade = 1 - clamp(u / 0.6);
  if (fade > 0) {
    for (let i = 0; i < SATS; i++) {
      const s = satPos(i, SATS, ORBIT + (1 - fade) * 60);
      goldRing(ctx, s.x, s.y, SAT_R, { w: 10, alpha: fade });
    }
  }
  goldRing(ctx, cx, cy, r, { w: lerp(13, 10, p) });
  bead(ctx, t, cx, cy, r);
}

function moltenFill(ctx, cx, cy, r, u, alpha = 1) {
  const swirl = Math.sin(u * 1.6) * 0.12;
  const g = ctx.createRadialGradient(cx + swirl * r, cy + r * 0.25, 4, cx, cy, r);
  g.addColorStop(0, '#FFF3C4');
  g.addColorStop(0.35, '#FFC64A');
  g.addColorStop(0.75, MOLTEN);
  g.addColorStop(1, '#B83A06');
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(cx, cy, r - 5, 0, TAU);
  ctx.fill();
  ctx.restore();
}

function worldCrucible(ctx, shot, t, logo) {
  const u = t - shot.t0;
  if (shot.logoAt && t >= shot.logoAt) return worldLogo(ctx, shot, t, logo);
  const { cx, cy } = RING;
  const r = T.RING_END_R;
  // sparks rise out of the mouth
  for (let k = 0; k < 9; k++) {
    const ph = ((u / 2.4) + k / 9) % 1;
    const sx = cx + Math.sin(k * 2.4 + ph * 3) * r * 0.55;
    const sy = cy - ph * r * 2.4;
    ctx.save();
    ctx.globalAlpha = Math.pow(1 - ph, 1.4) * 0.8;
    ctx.fillStyle = k % 2 ? '#FF9A2E' : '#E44A0A';
    ctx.beginPath();
    ctx.arc(sx, sy, 3 + 3 * (1 - ph), 0, TAU);
    ctx.fill();
    ctx.restore();
  }
  moltenFill(ctx, cx, cy, r, u);
  halo(ctx, cx, cy, r, 'rgba(242,176,60,0.55)', r * 0.45, 0.55);
  ringStroke(ctx, cx, cy, r, 10, '#C98524', 1);
  bead(ctx, t, cx, cy, r, 1, '#B8742A');
}

// -------------------------------------------------------------------- type ---
// Type always sits in the top band; the subject always sits below it.
const TEXT_BASELINE = 190;
const NUMBER_SIZE = 132;
const LABEL_X = 96;
const LABEL_Y = 132;

let SENTENCE_SIZE = null;
function sentenceSize(ctx) {
  if (SENTENCE_SIZE) return SENTENCE_SIZE;
  let size = 116;
  for (const s of T.shots) {
    if (!s.words) continue;
    ctx.font = `${size}px "Instrument Serif"`;
    const sp = ctx.measureText(' ').width;
    const total = s.wordList.reduce((a, w) => a + ctx.measureText(w).width, 0) + sp * (s.wordList.length - 1);
    if (total > 1560) size = Math.floor((size * 1560) / total);
  }
  SENTENCE_SIZE = size;
  return size;
}

function layout(ctx, words, size, baseline) {
  ctx.font = `${size}px "Instrument Serif"`;
  const sp = ctx.measureText(' ').width;
  const ws = words.map((w) => ctx.measureText(w).width);
  const total = ws.reduce((a, b) => a + b, 0) + sp * (words.length - 1);
  let x = (W - total) / 2;
  const xs = ws.map((w) => { const v = x; x += w + sp; return v; });
  return { size, xs, ws, total, baseline };
}

function wordAlpha(t, at) {
  const p = clamp((t - at) / 0.2);
  return { a: easeOut(p), rise: (1 - easeOut(p)) * 16 };
}

function drawWords(ctx, words, times, size, baseline, color, t, base = 1) {
  const L = layout(ctx, words, size, baseline);
  ctx.font = `${size}px "Instrument Serif"`;
  ctx.fillStyle = color;
  ctx.textBaseline = 'alphabetic';
  for (let i = 0; i < words.length; i++) {
    const { a, rise } = wordAlpha(t, times[i]);
    if (a <= 0) continue;
    ctx.globalAlpha = a * base;
    ctx.fillText(words[i], L.xs[i], baseline + rise);
  }
  ctx.globalAlpha = 1;
}

function drawSentence(ctx, shot, t, color) {
  if (!shot.words) return;
  const fade = shot.fadeOut ? 1 - clamp((t - shot.fadeOut) / 0.4) : 1;
  if (fade <= 0) return;
  ctx.save();
  ctx.globalAlpha = fade;
  drawWords(ctx, shot.wordList, shot.reveal, sentenceSize(ctx), TEXT_BASELINE, color, t);
  ctx.restore();
}

function drawNumber(ctx, shot, t, color) {
  if (!shot.number) return;
  const words = shot.number.split(' ');
  const times = words.map((_, i) => shot.t0 + 0.5 + i * EIGHTH);
  drawWords(ctx, words, times, NUMBER_SIZE, TEXT_BASELINE, color, t);
}

function drawLabel(ctx, shot, t, color, glossColor) {
  if (!shot.label) return;
  const a = clamp((t - shot.t0) / 0.12);
  ctx.textBaseline = 'alphabetic';
  ctx.globalAlpha = a * 0.94;
  ctx.font = '30px "JetBrains Mono"';
  ctx.fillStyle = color;
  ctx.fillText(shot.label, LABEL_X, LABEL_Y);
  if (shot.gloss) {
    ctx.globalAlpha = a * 0.85;
    ctx.font = '22px "JetBrains Mono"';
    ctx.fillStyle = glossColor;
    ctx.fillText(shot.gloss, LABEL_X, LABEL_Y + 38);
  }
  ctx.globalAlpha = 1;
}

// -------------------------------------------------------------------- logo ---
let logoCanvas = null;
async function loadLogo() {
  if (logoCanvas) return logoCanvas;
  const img = await loadImage(path.join(HERE, '../../assets/logo/assay-mark-512.png'));
  const c = createCanvas(img.width, img.height);
  const x = c.getContext('2d');
  x.imageSmoothingEnabled = false;
  x.drawImage(img, 0, 0);
  logoCanvas = c;
  return c;
}

const LOGO_BLOCK = 10;
const S = T.LOGO_SCALE;
const LOGO_X = RING.cx - T.MOUTH.sx * S;
const LOGO_Y = RING.cy - T.MOUTH.sy * S;
const WORDMARK_Y = TEXT_BASELINE;
const WORDMARK_SIZE = 120;
const COMMAND_Y = 896;

function worldLogo(ctx, shot, t, logo) {
  const u = t - (shot.logoAt || shot.t0);
  const { cx, cy } = RING;
  const r = T.RING_END_R;

  // the ring hands over to the furnace mouth
  const hand = 1 - clamp(u / 1.2);
  if (hand > 0) {
    moltenFill(ctx, cx, cy, r, u, hand);
    ringStroke(ctx, cx, cy, r, 10, '#C98524', hand);
  }

  // the furnace assembles outward from its own mouth
  const reveal = clamp((u - 0.15) / 1.85);
  const maxD = Math.hypot(512 - T.MOUTH.sx, 512 - T.MOUTH.sy) * S;
  const reach = reveal * (maxD + 120);
  ctx.save();
  ctx.imageSmoothingEnabled = false;
  for (let by = 0; by < 512; by += LOGO_BLOCK) {
    for (let bx = 0; bx < 512; bx += LOGO_BLOCK) {
      const d = Math.hypot((bx + LOGO_BLOCK / 2 - T.MOUTH.sx) * S, (by + LOGO_BLOCK / 2 - T.MOUTH.sy) * S);
      const a = clamp((reach - d) / 90);
      if (a <= 0) continue;
      ctx.globalAlpha = a;
      ctx.drawImage(logo, bx, by, LOGO_BLOCK, LOGO_BLOCK,
        LOGO_X + bx * S, LOGO_Y + by * S, LOGO_BLOCK * S, LOGO_BLOCK * S);
    }
  }
  ctx.restore();
  ctx.globalAlpha = 1;

  // the wisp lifts once the body is down
  const lift = easeOut((u - 1.6) / 0.9);
  if (lift > 0) {
    ctx.save();
    ctx.globalAlpha = lift;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(logo, 150, 28, 210, 90,
      LOGO_X + 150 * S, LOGO_Y + 28 * S - lift * 10, 210 * S, 90 * S);
    ctx.restore();
  }

  const logoT0 = shot.logoAt || shot.t0;
  const wm = wordAlpha(t, logoT0 + 2.0);
  if (wm.a > 0) {
    ctx.font = `${WORDMARK_SIZE}px "Instrument Serif"`;
    ctx.fillStyle = INK;
    ctx.globalAlpha = wm.a;
    const tw = ctx.measureText(T.WORDMARK).width;
    ctx.fillText(T.WORDMARK, (W - tw) / 2, WORDMARK_Y + wm.rise);
    ctx.globalAlpha = 1;
  }

  const cmd = T.CLOSING_COMMAND;
  const chars = Math.round(clamp((t - (logoT0 + 2.5)) / 1.5) * cmd.length);
  if (chars > 0) {
    ctx.font = '38px "JetBrains Mono"';
    ctx.fillStyle = '#3A2E24';
    const full = ctx.measureText(cmd).width;
    ctx.fillText(cmd.slice(0, chars), (W - full) / 2, COMMAND_Y);
  }
  bead(ctx, t, cx, cy, r, clamp(1 - u / 1.2), '#B8742A');
}

// ------------------------------------------------------------------- frame ---
// A static paper tooth over the whole film: it keeps the gradients from
// banding, it costs the encoder almost nothing, and it is drawn once.
let grainCanvas = null;
function makeGrain() {
  const c = createCanvas(W, H);
  const x = c.getContext('2d');
  const d = x.createImageData(W, H);
  let s = 1234567;
  for (let i = 0; i < d.data.length; i += 4) {
    s = (s * 1103515245 + 12345) & 0x7fffffff;
    const v = 112 + ((s >> 8) % 44);
    d.data[i] = d.data[i + 1] = d.data[i + 2] = v;
    d.data[i + 3] = 255;
  }
  x.putImageData(d, 0, 0);
  grainCanvas = c;
}

function drawGrain(ctx) {
  ctx.save();
  ctx.globalAlpha = 0.04;
  ctx.globalCompositeOperation = 'overlay';
  ctx.drawImage(grainCanvas, 0, 0);
  ctx.restore();
}

const WORLDS = {
  coin: worldCoin, dial: worldDial, eye: worldEye, void: worldVoid, copy: worldCopy,
  eight: worldEight, echo: worldEcho, suite: worldSuite, breath: worldBreath,
  crucible: worldCrucible, logo: worldLogo,
};

function drawFrame(ctx, t, logo, frame) {
  const shot = shotAt(t);
  ground(ctx, shot);
  const light = shot.world === 'crucible';
  WORLDS[shot.world](ctx, shot, t, logo);
  drawLabel(ctx, shot, t, light ? INK : CREAM, light ? '#6E6357' : MUTED);
  drawSentence(ctx, shot, t, light ? INK : CREAM);
  drawNumber(ctx, shot, t, light ? INK : CREAM);
  drawGrain(ctx);
  return shot;
}

// -------------------------------------------------------------- subject box -
function subjectBox(shot) {
  const { cx, cy, r } = RING;
  const pad = 26;
  switch (shot.world) {
    case 'dial': return [cx - r - 58, cy - r - 58, cx + r + 58, cy + r + 58];
    case 'eye': return [cx - r - 52, cy - r - 52, cx + r + 52, cy + r + 52];
    case 'copy': return [cx - r - pad, cy - r - pad, cx + 300 + r + pad, cy + r + pad];
    case 'echo': return [cx - r - 106, cy - r - 106, cx + r + 106, cy + r + 106];
    case 'eight':
    case 'suite':
    case 'breath': {
      const n = shot.world === 'eight' ? 7 : SATS;
      let b = [cx - r - pad, cy - r - pad, cx + r + pad, cy + r + pad];
      for (let i = 0; i < n; i++) {
        const s = satPos(i, n, ORBIT);
        b = [Math.min(b[0], s.x - SAT_R - pad), Math.min(b[1], s.y - SAT_R - pad), Math.max(b[2], s.x + SAT_R + pad), Math.max(b[3], s.y + SAT_R + pad)];
      }
      return b;
    }
    case 'crucible':
      if (!shot.logoAt) return [cx - r - 40, cy - r - 40, cx + r + 40, cy + r + 40];
      return [LOGO_X + 129 * S, LOGO_Y + 28 * S, LOGO_X + 376 * S, LOGO_Y + 433 * S];
    default: return [cx - r - pad, cy - r - pad, cx + r + pad, cy + r + pad];
  }
}

function textBoxes(ctx, shot) {
  const out = [];
  if (shot.words) {
    const size = sentenceSize(ctx);
    const L = layout(ctx, shot.wordList, size, TEXT_BASELINE);
    out.push({ what: 'sentence', box: [L.xs[0], TEXT_BASELINE - size * 0.78, L.xs[L.xs.length - 1] + L.ws[L.ws.length - 1], TEXT_BASELINE + size * 0.24] });
  }
  if (shot.number) {
    const L = layout(ctx, shot.number.split(' '), NUMBER_SIZE, TEXT_BASELINE);
    out.push({ what: 'number', box: [L.xs[0], TEXT_BASELINE - NUMBER_SIZE * 0.78, L.xs[L.xs.length - 1] + L.ws[L.ws.length - 1], TEXT_BASELINE + NUMBER_SIZE * 0.24] });
  }
  if (shot.label) {
    ctx.font = '30px "JetBrains Mono"';
    const w1 = ctx.measureText(shot.label).width;
    let w2 = 0;
    if (shot.gloss) { ctx.font = '22px "JetBrains Mono"'; w2 = ctx.measureText(shot.gloss).width; }
    out.push({ what: 'label', box: [LABEL_X, LABEL_Y - 32, LABEL_X + Math.max(w1, w2), shot.gloss ? LABEL_Y + 46 : LABEL_Y + 10] });
  }
  if (shot.world === 'crucible' && shot.logoAt) {
    ctx.font = `${WORDMARK_SIZE}px "Instrument Serif"`;
    const tw = ctx.measureText(T.WORDMARK).width;
    out.push({ what: 'wordmark', box: [(W - tw) / 2, WORDMARK_Y - WORDMARK_SIZE * 0.78, (W + tw) / 2, WORDMARK_Y + WORDMARK_SIZE * 0.24] });
    ctx.font = '38px "JetBrains Mono"';
    const cw = ctx.measureText(T.CLOSING_COMMAND).width;
    out.push({ what: 'command', box: [(W - cw) / 2, COMMAND_Y - 30, (W + cw) / 2, COMMAND_Y + 12] });
  }
  return out;
}

const hit = (a, b, m = 0) => !(a[2] + m < b[0] || b[2] + m < a[0] || a[3] + m < b[1] || b[3] + m < a[1]);

// ------------------------------------------------------------------- modes ---
async function main() {
  const mode = process.argv[2] || 'frames';
  const logo = await loadLogo();
  makeGrain();
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');

  if (mode === 'frames') {
    // optional [start] [end] frame range, so the render can be split across cores
    const total = Math.round(DUR * FPS);
    const f0 = process.argv[3] ? parseInt(process.argv[3], 10) : 0;
    const f1 = process.argv[4] ? parseInt(process.argv[4], 10) : total;
    for (let f = f0; f < f1; f++) {
      drawFrame(ctx, f / FPS, logo, f);
      process.stdout.write(ctx.getImageData(0, 0, W, H).data);
    }
    return;
  }

  if (mode === 'json') {
    const out = { fps: FPS, width: W, height: H, bpm: T.BPM, beat: BEAT, bar: BAR, dur: DUR,
      ring: RING, ringEndR: T.RING_END_R, shots: T.shots.map((s) => ({ id: s.id, t0: s.t0, t1: s.t1, world: s.world, suite: s.suite || null, words: s.words || null, label: s.label || null, number: s.number || null, reveal: s.reveal })) };
    process.stdout.write(JSON.stringify(out, null, 2) + '\n');
    return;
  }

  if (mode === 'stills') {
    fs.mkdirSync(path.join(HERE, 'out'), { recursive: true });
    const times = process.argv.slice(3).map(Number);
    const list = times.length ? times : T.shots.flatMap((s) => [s.t0 + 0.001, s.t1 - 1 / FPS]);
    for (const t of list) {
      drawFrame(ctx, t, logo, Math.round(t * FPS));
      fs.writeFileSync(path.join(HERE, 'out', `still_${t.toFixed(2).padStart(5, '0')}.png`), canvas.toBuffer('image/png'));
    }
    console.log(`wrote ${list.length} stills to out/`);
    return;
  }

  if (mode === 'check') {
    const fails = [];
    const ok = (cond, msg) => { if (!cond) fails.push(msg); };

    for (const s of T.shots) {
      ok(Math.abs(s.t0 / BAR - Math.round(s.t0 / BAR)) < 1e-9, `${s.id}: cut at ${s.t0} is not a bar line`);
      ok(Math.abs(s.t0 / BEAT - Math.round(s.t0 / BEAT)) < 1e-9, `${s.id}: cut at ${s.t0} is not on the beat`);
    }
    ok(Math.abs(DUR / BAR - Math.round(DUR / BAR)) < 1e-9, `duration ${DUR} is not a whole number of bars`);

    for (const s of T.shots) {
      for (const r of s.reveal) ok(Math.abs(r / EIGHTH - Math.round(r / EIGHTH)) < 1e-9, `${s.id}: word at ${r} is off the grid`);
      if (s.reveal.length) {
        const hold = s.t1 - s.reveal[s.reveal.length - 1];
        ok(hold >= 1.0, `${s.id}: only ${hold.toFixed(2)}s of hold after the last word`);
        const perWord = (s.reveal[s.reveal.length - 1] - s.reveal[0]) / Math.max(1, s.reveal.length - 1);
        ok(perWord <= BEAT, `${s.id}: ${perWord}s per word is too slow to read as one sentence`);
        ok(s.wordList.length <= 9, `${s.id}: ${s.wordList.length} words in one shot`);
      }
    }

    for (const s of T.shots) {
      if (!s.words) continue;
      const stops = (s.words.match(/[.!?]/g) || []).length;
      ok(stops <= 1, `${s.id}: ${stops} sentences in one shot`);
    }

    const strings = [];
    for (const s of T.shots) { if (s.words) strings.push([s.id, s.words]); if (s.number) strings.push([s.id, s.number]); if (s.label) strings.push([s.id, s.label]); if (s.gloss) strings.push([s.id, s.gloss]); }
    strings.push(['wordmark', T.WORDMARK]);
    strings.push(['command', T.CLOSING_COMMAND]);
    const digits = [];
    for (const [id, str] of strings) {
      if (!/\d/.test(str)) continue;
      const shot = T.shots.find((x) => x.id === id);
      if (shot && shot.label === str) continue;
      digits.push(`${id}:${str}`);
    }
    ok(digits.length === 1 && digits[0] === 's08_template:3 of 7', `numbers on screen: ${JSON.stringify(digits)}`);

    for (const s of T.shots) {
      if (!s.label) continue;
      const found = ['examples/real/' + s.label, 'examples/' + s.label].some((f) => fs.existsSync(path.join(HERE, '../..', f)));
      ok(found, `${s.id}: label ${s.label} is not a file in this repository`);
    }

    const banned = [/safer/i, /secure/i, /adopt/i, /customer/i, /production/i, /trusted by/i, /used by/i, /as2ay/i];
    for (const [id, str] of strings) for (const b of banned) ok(!b.test(str), `${id}: "${str}" trips ${b}`);

    ok(T.shots.some((s) => s.words && /scoring rule/.test(s.words)), 'no shot names the scoring rule');
    ok(/scoring rule/.test(T.shots.find((s) => s.id === 's14_ivory').words), 'the closing sentence does not name the scoring rule');

    for (const s of T.shots) {
      const a = beadAngle(s.t0);
      ok(Math.abs(a + Math.PI / 2) < 1e-9, `${s.id}: bead is not at 12 o'clock on the cut`);
    }

    for (const s of T.shots) {
      const sb = subjectBox(s);
      for (const tb of textBoxes(ctx, s)) {
        ok(!hit(sb, tb.box, 12), `${s.id}: ${tb.what} overlaps the subject (${tb.box.map(Math.round)} vs ${sb.map(Math.round)})`);
      }
    }

    const ringAt = (s) => (s.world === 'crucible' ? T.RING_END_R : RING.r);
    for (let i = 1; i < T.shots.length; i++) {
      const a = T.shots[i - 1], b = T.shots[i];
      const ra = a.world === 'breath' ? T.RING_END_R : ringAt(a);
      ok(Math.abs(ra - ringAt(b)) < 1e-9, `${a.id} -> ${b.id}: ring radius ${ra} -> ${ringAt(b)}`);
    }

    ok(DUR >= 45 && DUR <= 60, `duration ${DUR}s is outside 45-60s`);

    let darkest = 255;
    for (const s of T.shots) {
      for (const frac of [0, 0.25, 0.5, 0.75, 0.999]) {
        const t = s.t0 + (s.t1 - s.t0) * frac;
        drawFrame(ctx, t, logo, Math.round(t * FPS));
        const d = ctx.getImageData(0, 0, W, H).data;
        let sum = 0;
        const n = Math.ceil(d.length / (4 * 97));
        for (let i = 0; i < d.length; i += 4 * 97) sum += 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
        const mean = sum / n;
        darkest = Math.min(darkest, mean);
        ok(mean > 26, `${s.id} at ${t.toFixed(2)}s: mean luma ${mean.toFixed(1)} is too close to black`);
      }
    }
    console.log(`darkest sampled frame: mean luma ${darkest.toFixed(1)}`);

    if (fails.length) { console.error('FAIL\n' + fails.map((f) => '  - ' + f).join('\n')); process.exit(1); }
    console.log('check: ok');
    return;
  }

  console.error(`unknown mode ${mode}`);
  process.exit(2);
}

main().catch((e) => { console.error(e); process.exit(1); });
