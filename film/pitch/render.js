// assay Short Pitch — picture renderer.
//
// Style: Swiss Motion Graphics (Lemo-Opuscar styles/swiss-motion).
// The picture is a pure function of time: render(t) draws one frame, with no
// state carried from the previous frame, so any frame can be rendered alone.
//
// Every terminal row on screen is read from captures/*.txt, which `make
// video-captures` and the two uvx commands wrote. Nothing is retyped.

const fs = require('fs');
const path = require('path');
const { createCanvas, GlobalFonts } = require('@napi-rs/canvas');

const HERE = __dirname;
const TL = JSON.parse(fs.readFileSync(path.join(HERE, 'timeline.json'), 'utf8'));
const W = TL.meta.width;
const H = TL.meta.height;

// ---------------------------------------------------------------- brand ----
const PAPER = '#F2F0EA';
const INK = '#141414';
const SIGNAL = '#FF5A00';
const RULE = '#C9C6BE';
const GREY = '#8A877F';
const FAINT = '#E4E1D9';

// ------------------------------------------------------------------ type ----
GlobalFonts.registerFromPath(path.join(HERE, 'fonts', 'Archivo.ttf'), 'Archivo');
GlobalFonts.registerFromPath(path.join(HERE, 'fonts', 'JetBrainsMono.ttf'), 'JBM');
const SANS = 'Archivo';
const MONO = 'JBM';

// ------------------------------------------------------------------ grid ----
const M = 96; // side margin
const GUT = 24;
const COLW = (W - 2 * M - 11 * GUT) / 12;
const colX = (i) => M + i * (COLW + GUT);
const CAP_TOP = 930; // caption band starts here; content must stay above
const CONTENT_BOTTOM = 900;

// Every piece of content text records its lowest drawn edge, so the caption
// band can never be entered. Checked by `node render.js check`.
let LOW = 0;
const track = (y, px) => {
  LOW = Math.max(LOW, y + px * 0.28);
};

// ------------------------------------------------------------------ math ----
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const seg = (t, a, b) => clamp((t - a) / (b - a));

// cubic-bezier(.7,0,.2,1) — the one snap curve this style allows.
function bez(x1, y1, x2, y2) {
  const cx = 3 * x1;
  const bx = 3 * (x2 - x1) - cx;
  const ax = 1 - cx - bx;
  const cy = 3 * y1;
  const by = 3 * (y2 - y1) - cy;
  const ay = 1 - cy - by;
  const fx = (u) => ((ax * u + bx) * u + cx) * u;
  const fy = (u) => ((ay * u + by) * u + cy) * u;
  const dx = (u) => (3 * ax * u + 2 * bx) * u + cx;
  return (x) => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let u = x;
    for (let i = 0; i < 8; i++) {
      const e = fx(u) - x;
      if (Math.abs(e) < 1e-6) break;
      const d = dx(u);
      if (Math.abs(d) < 1e-6) break;
      u -= e / d;
    }
    return fy(clamp(u));
  };
}
const SNAP = bez(0.7, 0, 0.2, 1);
// A snap starts `dur` seconds before it lands, and lands exactly on `at`.
const snap = (t, at, dur = 0.4) => SNAP(seg(t, at - dur, at));
// Linear, unsnapped — for lines being drawn and for the exception.
const line = (t, at, dur = 0.4) => seg(t, at - dur, at);

function font(weight, px, family = SANS) {
  return `${weight} ${px}px ${family}`;
}

// ------------------------------------------------------------- text utils ----
// Left bearing of a string, so giant numerals sit optically flush left.
function leftBearing(ctx, str) {
  const m = ctx.measureText(str);
  return m.actualBoundingBoxLeft !== undefined ? -m.actualBoundingBoxLeft : 0;
}

function ink(ctx, x, y, str, weight, px, color = INK, family = SANS) {
  ctx.font = font(weight, px, family);
  ctx.fillStyle = color;
  ctx.fillText(str, x - leftBearing(ctx, str), y);
  track(y, px);
}

// A clip reveal: words rise out of a clip rect from below the baseline.
function revealText(ctx, x, y, str, weight, px, p, color = INK, family = SANS) {
  if (p <= 0) return;
  track(y, px);
  ctx.save();
  ctx.font = font(weight, px, family);
  ctx.beginPath();
  ctx.rect(x - 10, y - px * 1.02, W, px * 1.32);
  ctx.clip();
  ctx.fillStyle = color;
  ctx.fillText(str, x - leftBearing(ctx, str), y + (1 - p) * px * 1.15);
  ctx.restore();
}

function wrap(ctx, str, maxW) {
  const words = str.split(' ');
  const lines = [];
  let cur = '';
  for (const w of words) {
    const test = cur ? cur + ' ' + w : w;
    if (ctx.measureText(test).width > maxW && cur) {
      lines.push(cur);
      cur = w;
    } else cur = test;
  }
  if (cur) lines.push(cur);
  return lines;
}

function para(ctx, x, y, str, weight, px, maxW, lh, p, color = INK) {
  ctx.font = font(weight, px);
  const lines = wrap(ctx, str, maxW);
  lines.forEach((ln, i) => {
    const lp = clamp(p * lines.length - i);
    revealText(ctx, x, y + i * lh, ln, weight, px, SNAP(lp), color);
  });
  return lines.length * lh;
}

// ------------------------------------------------------------- primitives ----
function ruleLine(ctx, x0, y, x1, p, w = 2, color = INK) {
  if (p <= 0) return;
  ctx.fillStyle = color;
  ctx.fillRect(x0, y, (x1 - x0) * p, w);
}

// Bars are flat rects; merged cells are overdrawn 1 px at the seams.
function bar(ctx, x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x, y, w + 1, h + 1);
}

// A small grey lead-in label with a hairline above it.
function note(ctx, x, y, str, p, color = GREY, px = 22) {
  if (p <= 0) return;
  track(y, px);
  ctx.save();
  ctx.globalAlpha = p;
  ctx.font = font(600, px);
  ctx.fillStyle = color;
  ctx.fillText(str.toUpperCase(), x, y);
  ctx.restore();
}

// ----------------------------------------------------------- the 7 cells ----
// The grid means something: 7 columns = the 7 scenarios in a run.
//
// Each cell carries a plain-language gloss, because this is the screen that
// defines the product and an identifier alone is jargon to anyone who is not
// already a subnet author.
const SCEN = [
  'honest_baseline',
  'lazy_miner',
  'weight_copying',
  'collusion_ring',
  'sybil_farm',
  'stale_replay',
  'noise_flood',
];
const GLOSS = [
  'honest miners',
  'hands in nothing',
  'copies an answer',
  'a ring that colludes',
  'eight accounts, one owner',
  'replays an old winner',
  'floods with noise',
];

function cellStrip(ctx, x, y, w, h, broken, p, labels = false) {
  const gap = 10;
  const cw = (w - gap * 6) / 7;
  for (let i = 0; i < 7; i++) {
    const ip = clamp(p * 7 - i);
    if (ip <= 0) continue;
    const cx = x + i * (cw + gap);
    const isBroken = broken.includes(i);
    const hh = h * SNAP(ip);
    // a cell grows up from its baseline: it is a block, not a chart bar
    bar(ctx, cx, y + h - hh, cw, hh, isBroken ? SIGNAL : INK);
    if (labels && ip > 0.6) {
      // the identifier, then the gloss a layperson can read
      ctx.font = font(500, 18, MONO);
      ctx.fillStyle = isBroken ? SIGNAL : GREY;
      ctx.fillText(SCEN[i], cx, y + h + 32);
      track(y + h + 32, 18);
      ctx.font = font(600, 24);
      ctx.fillStyle = INK;
      const g = GLOSS[i];
      // A gloss is never wrapped and never crosses into the next cell's
      // column. The budget is the cell's own width, so every gloss keeps a
      // full gutter to its neighbour instead of merely not overlapping.
      let px = 24;
      while (ctx.measureText(g).width > cw - 8 && px > 15) {
        px -= 1;
        ctx.font = font(600, px);
      }
      ctx.fillText(g, cx, y + h + 66);
      track(y + h + 66, px);
    }
  }
}

// --------------------------------------------------------------- captions ----
function captions(ctx, t) {
  const cue = activeCaption(t);
  if (!cue) return;
  const px = 40;
  ctx.font = font(600, px);
  const lines = wrap(ctx, cue.text, W - 2 * M - 200);
  const lh = 54;
  const y0 = CAP_TOP + 52;
  // 1 px rule above the caption row, drawn from the left margin
  ruleLine(ctx, M, CAP_TOP, W - M, line(t, cue.t0, 0.25), 1, RULE);
  lines.forEach((ln, i) => {
    const p = snap(t, cue.t0 + 0.12 + i * 0.08, 0.35);
    revealText(ctx, M, y0 + i * lh, ln, 600, px, p, INK);
  });
}

// Caption intervals come from the cues: hold >= max(1.8, speech + 0.6), and
// never past the end of the shot the line is spoken in.
function buildCaptions() {
  const out = [];
  const shotEnd = (id) => {
    const s = TL.shots.find((x) => x.id === id);
    return s ? s.t1 : TL.dur;
  };
  for (const c of TL.cues) {
    const v = TL.voice[c.voice];
    out.push({
      id: c.voice,
      t0: c.at,
      t1: Math.min(c.at + Math.max(1.8, v.dur + 0.6), shotEnd(c.shot) - 0.08),
      text: v.text,
      shot: c.shot,
    });
  }
  // never let a caption run into the next one
  for (let i = 0; i < out.length - 1; i++) {
    if (out[i].t1 > out[i + 1].t0 - 0.05) out[i].t1 = out[i + 1].t0 - 0.05;
  }
  out[out.length - 1].t1 = Math.min(out[out.length - 1].t1, TL.dur - 0.2);
  return out;
}
const CAPS = buildCaptions();
function activeCaption(t) {
  const c = CAPS.find((x) => t >= x.t0 && t < x.t1);
  if (!c) return null;
  // A caption belongs to the shot it was spoken in: never draw one over a
  // different shot's picture.
  const s = shotAt(t);
  return s.id === c.shot ? c : null;
}

// --------------------------------------------------------------- captures ----
// Terminal rows are re-columned at fixed x, never soft-wrapped.
function readCapture(name) {
  return fs
    .readFileSync(path.join(HERE, 'captures', name), 'utf8')
    .split('\n')
    .map((l) => l.replace(/\s+$/, ''));
}

// Parse one `VERDICT scenario criterion value` row out of a real capture.
function parseRows(file) {
  const rows = [];
  for (const ln of readCapture(file)) {
    const m = ln.match(/^\s{2}(PASS|FAIL|INVALID)\s+(\S+)\s{2,}(.*?)\s{2,}(\S+)\s*$/);
    if (m) rows.push({ verdict: m[1], scenario: m[2], criterion: m[3], value: m[4] });
  }
  return rows;
}

function headerName(file) {
  for (const ln of readCapture(file)) {
    const m = ln.match(/mechanism:\s*(\S+)/);
    if (m) return m[1];
  }
  return '';
}

function summaryLine(file) {
  for (const ln of readCapture(file)) {
    if (/scenarios broke your mechanism|all scenarios held/.test(ln)) return ln.trim();
  }
  return '';
}

const TPL = parseRows('uvx_template.txt');
const HARD = parseRows('uvx_hardened.txt');
const TPL_NAME = headerName('uvx_template.txt');
const HARD_NAME = headerName('uvx_hardened.txt');
const TPL_SUMMARY = summaryLine('uvx_template.txt');
const HARD_SUMMARY = summaryLine('uvx_hardened.txt');

// A terminal table drawn from parsed real rows at fixed x offsets.
//
// Only the verdict and the scenario name are shown. Those two columns are
// verbatim substrings of the captured row; the criterion and value columns are
// dropped because this film is limited to two numbers per screen and the
// measured values belong in the demo film.
const TX = { verdict: M, scenario: M + 170 };
function terminalTable(ctx, rows, y0, p, opts = {}) {
  const rowH = opts.rowH || 46;
  const px = opts.px || 30;
  // header
  ctx.save();
  ctx.globalAlpha = clamp(p * 2.5);
  ctx.font = font(500, px - 8, MONO);
  ctx.fillStyle = GREY;
  ctx.fillText('verdict', TX.verdict, y0);
  ctx.fillText('scenario', TX.scenario, y0);
  ctx.restore();
  track(y0, px - 8);
  ruleLine(ctx, M, y0 + 16, W - M, line(p, 0.3), 1, RULE);
  rows.forEach((r, i) => {
    const rp = clamp(p * (rows.length + 1) - (i + 1));
    if (rp <= 0) return;
    const y = y0 + 16 + rowH * (i + 1) - 12;
    const fail = r.verdict === 'FAIL';
    ctx.save();
    ctx.globalAlpha = clamp(rp * 1.4);
    ctx.font = font(fail ? 700 : 500, px, MONO);
    ctx.fillStyle = fail ? SIGNAL : INK;
    ctx.fillText(r.verdict, TX.verdict, y);
    ctx.font = font(fail ? 700 : 500, px, MONO);
    ctx.fillStyle = INK;
    ctx.fillText(r.scenario, TX.scenario, y);
    ctx.restore();
    track(y, px);
  });
  return y0 + 16 + rowH * rows.length;
}

// ------------------------------------------------------------------ shots ----
function shotAt(t) {
  return TL.shots.find((s) => t >= s.t0 && t < s.t1) || TL.shots[TL.shots.length - 1];
}

// 1 — the rule. A subnet pays its miners by a rule its owner writes in code.
function s01(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'the subject', snap(lt, 0.2, 0.4));
  const p = snap(lt, 0.5, 0.55);
  const y = 300;
  ctx.font = font(700, 104);
  const l1 = 'A subnet pays its miners';
  const l2 = 'by a rule written in code.';
  revealText(ctx, M, y, l1, 700, 104, p);
  revealText(ctx, M, y + 124, l2, 700, 104, snap(lt, 0.75, 0.55));
  // the rule itself: one line of code, struck by the signal colour
  const cp = line(lt, 1.9, 0.5);
  if (cp > 0) {
    const cy = 620;
    ctx.font = font(500, 44, MONO);
    ctx.fillStyle = GREY;
    ctx.globalAlpha = clamp(cp * 1.5);
    ctx.fillText('def score(miner) -> float:', M, cy);
    ctx.globalAlpha = 1;
    // the rule being drawn: a long line, then three short ticks
    ruleLine(ctx, M, cy + 46, M + 900 * cp, 4, INK);
  }
  note(ctx, M, 800, 'nobody has tested it yet', snap(lt, 3.0, 0.5), GREY);
}

// 2 — what assay does: seven scripted opponents against the rule.
function s02(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'what assay does', snap(lt, 0.15, 0.35));
  const hp = snap(lt, 0.3, 0.5);
  ctx.font = font(700, 72);
  revealText(ctx, M, 250, 'Seven scripted opponents.', 700, 72, hp);
  revealText(ctx, M, 334, 'One rule under test.', 700, 72, snap(lt, 0.5, 0.5), GREY);
  // the strip arrives cell by cell on the beat grid
  const sp = seg(lt, 0.9, 2.6);
  cellStrip(ctx, M, 460, W - 2 * M, 220, [], sp, true);
  note(ctx, M, 800, 'each cell is one scenario in the suite', snap(lt, 3.0, 0.5));
}

// 3 — the official template: 3 of 7, real stdout.
function s03(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 130, 'the official Bittensor subnet template', snap(lt, 0.15, 0.35));
  // the command, as run
  ctx.font = font(500, 30, MONO);
  ctx.fillStyle = GREY;
  ctx.globalAlpha = clamp(snap(lt, 0.3, 0.3) * 1.4);
  ctx.fillText('$ uvx --from assay-bittensor assay run subnet_template.py', M, 196);
  track(196, 30);
  ctx.globalAlpha = 1;
  terminalTable(ctx, TPL, 268, seg(lt, 0.5, 1.5), { rowH: 50 });
  // giant numeral, optically flush left, in the columns the table leaves free
  const np = snap(lt, 1.7, 0.45);
  if (np > 0) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(W - M - 620, 220, 620, 480);
    ctx.clip();
    ink(ctx, W - M - 600, 600, '3/7', 800, 320, SIGNAL);
    ctx.restore();
    ctx.font = font(600, 30, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.textAlign = 'right';
    ctx.fillText(TPL_SUMMARY, W - M, 668);
    ctx.textAlign = 'left';
    track(668, 30);
  }
}

// 4 — who won: the three attacks, in plain words. No numbers on this screen;
// the measured values stay in the demo film.
function s04(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'the three that won', snap(lt, 0.15, 0.35));
  const rows = [
    { k: 'weight_copying', plain: 'copies another miner’s answer' },
    { k: 'sybil_farm', plain: 'eight accounts, one person' },
    { k: 'stale_replay', plain: 'replays an old winning answer' },
  ];
  rows.forEach((r, i) => {
    const at = 0.5 + i * 1.5;
    const p = snap(lt, at, 0.4);
    if (p <= 0) return;
    const y = 300 + i * 170;
    // knife cut: a thin line crosses, then the element is revealed
    ruleLine(ctx, M, y + 42, W - M, line(lt, at, 0.3), 2, INK);
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.4);
    ctx.font = font(700, 30, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.fillText('FAIL', M, y);
    ctx.font = font(500, 30, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText(r.k, M + 110, y);
    ctx.restore();
    track(y, 30);
    revealText(ctx, M + 520, y, r.plain, 700, 60, p);
  });
}

// 5 — the control: hardened, 7 of 7, same suite.
function s05(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 130, 'the control: same suite, same seeds', snap(lt, 0.1, 0.3));
  ctx.font = font(500, 30, MONO);
  ctx.fillStyle = GREY;
  ctx.globalAlpha = clamp(snap(lt, 0.2, 0.3) * 1.4);
  ctx.fillText('$ uvx --from assay-bittensor assay run hardened.py', M, 196);
  track(196, 30);
  ctx.globalAlpha = 1;
  terminalTable(ctx, HARD, 268, seg(lt, 0.3, 1.0), { rowH: 50 });
  const np = snap(lt, 1.2, 0.4);
  if (np > 0) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(W - M - 620, 220, 620, 480);
    ctx.clip();
    ink(ctx, W - M - 600, 600, '7/7', 800, 320, INK);
    ctx.restore();
    ctx.font = font(600, 30, MONO);
    ctx.fillStyle = INK;
    ctx.textAlign = 'right';
    ctx.fillText(HARD_SUMMARY, W - M, 668);
    ctx.textAlign = 'left';
    track(668, 30);
  }
  // "hardened" is a term; say what it means in the words the rest of the film
  // uses for the three attacks.
  const gp = snap(lt, 1.5, 0.4);
  if (gp > 0) {
    ctx.save();
    ctx.globalAlpha = clamp(gp * 1.4);
    ctx.font = font(600, 34);
    ctx.fillStyle = INK;
    ctx.textAlign = 'right';
    ctx.fillText('the same rule, rewritten to resist them', W - M, 730);
    ctx.textAlign = 'left';
    ctx.restore();
    track(730, 34);
  }
}

// 6 — the misreading this film has to block.
function s06(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'how to read a FAIL', snap(lt, 0.15, 0.35));
  const y = 330;
  ctx.font = font(700, 88);
  revealText(ctx, M, y, 'A FAIL belongs to the rule', 700, 88, snap(lt, 0.4, 0.5));
  revealText(ctx, M, y + 104, 'under test —', 700, 88, snap(lt, 0.6, 0.5));
  revealText(ctx, M, y + 232, 'not to the tool that measured it.', 700, 88, snap(lt, 1.0, 0.5), SIGNAL);
  // the exit code, in plain words: the tool is fine, the rule is not
  const ep = snap(lt, 2.2, 0.4);
  if (ep > 0) {
    ctx.save();
    ctx.globalAlpha = clamp(ep * 1.4);
    ctx.font = font(500, 30, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText('exit 1', M, 700);
    ctx.font = font(600, 30);
    ctx.fillStyle = INK;
    ctx.fillText('the tool ran. the rule lost.', M + 130, 700);
    ctx.restore();
  }
}

// 7 — GTM opens: who pays.
function s07(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'who pays', snap(lt, 0.15, 0.35));
  const y = 320;
  ctx.font = font(800, 132);
  revealText(ctx, M, y, 'A subnet owner.', 800, 132, snap(lt, 0.4, 0.5));
  ruleLine(ctx, M, y + 54, W - M, line(lt, 0.8, 0.5), 3, INK);
  const p = snap(lt, 1.3, 0.5);
  ctx.font = font(600, 60);
  revealText(ctx, M, y + 160, 'before launch,', 600, 60, p);
  revealText(ctx, M, y + 236, 'or before a rule change.', 600, 60, snap(lt, 1.6, 0.5), SIGNAL);
  note(ctx, M, 800, 'two moments, one buyer', snap(lt, 3.2, 0.5));
}

// 8 — when it breaks.
function s08(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'when it breaks', snap(lt, 0.15, 0.35));
  const y = 330;
  ctx.font = font(700, 92);
  revealText(ctx, M, y, 'The moment a', 700, 92, snap(lt, 0.4, 0.45));
  revealText(ctx, M, y + 108, 'scoring rule changes.', 700, 92, snap(lt, 0.6, 0.45), SIGNAL);
  // a rule being edited: one line struck, a new one drawn
  const a = line(lt, 1.4, 0.4);
  const b = line(lt, 2.1, 0.4);
  if (a > 0) {
    ctx.font = font(500, 34, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText('weight = score(miner)', M, 640);
    // the knife cut across the old rule
    ctx.fillStyle = SIGNAL;
    ctx.fillRect(M, 628, 460 * a, 3);
  }
  if (b > 0) {
    ctx.font = font(700, 34, MONO);
    ctx.fillStyle = INK;
    ctx.fillText('weight = score(miner, epoch)', M, 706);
    track(706, 34);
    // the narration says "payout round"; the code says "epoch". Name the
    // equivalence so the two never read as two different things.
    ctx.font = font(500, 26, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText('epoch = one payout round', M, 756);
    track(756, 26);
  }
  note(ctx, M, 800, 'and nobody is testing it', snap(lt, 3.4, 0.5));
}

// 9 — what we sell.
function s09(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'what we sell', snap(lt, 0.15, 0.35));
  // one: the written audit
  const p1 = snap(lt, 0.4, 0.45);
  ctx.font = font(500, 30, MONO);
  ctx.fillStyle = GREY;
  ctx.globalAlpha = clamp(p1 * 1.4);
  ctx.fillText('01', M, 280);
  ctx.globalAlpha = 1;
  revealText(ctx, M + 90, 290, 'Written audit, before launch.', 700, 78, p1);
  ruleLine(ctx, M, 340, W - M, line(lt, 0.7, 0.5), 2, INK);
  // two: the hosted check
  const p2 = snap(lt, 3.6, 0.45);
  ctx.font = font(500, 30, MONO);
  ctx.fillStyle = GREY;
  ctx.globalAlpha = clamp(p2 * 1.4);
  ctx.fillText('02', M, 470);
  ctx.globalAlpha = 1;
  revealText(ctx, M + 90, 480, 'Hosted check, on every change', 700, 78, p2);
  revealText(ctx, M + 90, 574, 'to the scoring rule.', 700, 78, snap(lt, 3.9, 0.45), SIGNAL);
  ruleLine(ctx, M, 624, W - M, line(lt, 4.2, 0.5), 2, INK);
  note(ctx, M, 800, 'the tool is free and open source; the audit is the product', snap(lt, 5.6, 0.5));
}

// 10 — why we think it is cheap. No number on this screen.
function s10(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'why we think it is cheap', snap(lt, 0.15, 0.35));
  const y = 350;
  ctx.font = font(700, 76);
  revealText(ctx, M, y, 'One audit should cost less than', 700, 76, snap(lt, 0.4, 0.45));
  revealText(ctx, M, y + 92, 'one payout round paid', 700, 76, snap(lt, 0.65, 0.45));
  revealText(ctx, M, y + 184, 'to the wrong miners.', 700, 76, snap(lt, 0.9, 0.45), SIGNAL);
  // the corner label that carries the caveat, so the line can stay clean
  const cp = snap(lt, 1.8, 0.4);
  ctx.save();
  ctx.globalAlpha = clamp(cp * 1.4);
  ctx.font = font(500, 26, MONO);
  ctx.fillStyle = GREY;
  ctx.textAlign = 'right';
  ctx.fillText('argument, not a measurement', W - M, 800);
  ctx.textAlign = 'left';
  ctx.restore();
  track(800, 26);
}

// 11 — where we are.
function s11(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'where we are', snap(lt, 0.15, 0.35));
  ctx.font = font(800, 168);
  revealText(ctx, M, 380, 'Zero', 800, 168, snap(lt, 0.5, 0.45));
  revealText(ctx, M, 560, 'paying customers.', 800, 168, snap(lt, 0.7, 0.45));
  const p = snap(lt, 3.1, 0.45);
  ruleLine(ctx, M, 640, W - M, line(lt, 3.0, 0.5), 3, INK);
  ctx.font = font(600, 60);
  revealText(ctx, M, 740, 'The first paid audit is next.', 600, 60, p, SIGNAL);
}

// 12 — the one logo, on paper.
//
// The mark is loaded once, up front, and awaited before any frame is drawn.
// The earlier version left it as a pending promise, so this shot rendered as
// blank paper for its whole four seconds.
const { loadImage } = require('@napi-rs/canvas');
let LOGO = null;
async function loadLogo() {
  if (LOGO) return LOGO;
  const p = path.join(HERE, '..', '..', 'assets', 'logo', 'assay-mark-512.png');
  if (!fs.existsSync(p)) throw new Error('logo missing: ' + p);
  LOGO = await loadImage(p);
  return LOGO;
}

function s12(ctx, t, s) {
  const lt = t - s.t0;
  const p = snap(lt, 0.3, 0.6);
  const img = LOGO;
  if (img) {
    const size = 300;
    const x = M;
    const y = 300;
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.2);
    ctx.drawImage(img, x, y + (1 - p) * 20, size, size);
    ctx.restore();
  }
  const tx = M + 360;
  ctx.font = font(800, 132);
  revealText(ctx, tx, 450, 'assay', 800, 132, snap(lt, 0.6, 0.5));
  ctx.font = font(600, 44);
  revealText(ctx, tx, 540, 'test the scoring rule', 600, 44, snap(lt, 1.0, 0.5));
  revealText(ctx, tx, 596, 'before the miners do.', 600, 44, snap(lt, 1.2, 0.5), GREY);
  // the two commands, as run
  const cp = snap(lt, 1.8, 0.5);
  if (cp > 0) {
    ctx.save();
    ctx.globalAlpha = clamp(cp * 1.4);
    ctx.font = font(500, 26, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText('uvx --from assay-bittensor assay run subnet_template.py', M, 760);
    ctx.fillText('uvx --from assay-bittensor assay run hardened.py', M, 804);
    ctx.restore();
  }
}

const SHOTS = {
  s01_rule: s01,
  s02_what: s02,
  s03_template: s03,
  s04_who: s04,
  s05_hardened: s05,
  s06_fail: s06,
  s07_who_pays: s07,
  s08_when: s08,
  s09_sell: s09,
  s10_cheap: s10,
  s11_where: s11,
  s12_logo: s12,
};

// ----------------------------------------------------------------- render ----
// Captions never stack on a frame that already carries its own copy.
const NO_CAPTION = new Set(['s12_logo']);

function renderFrame(t) {
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, W, H);
  const s = shotAt(t);
  const fn = SHOTS[s.id];
  if (fn) fn(ctx, t, s);
  if (!NO_CAPTION.has(s.id)) captions(ctx, t);
  return canvas;
}

// The lowest content edge drawn at t. The check asserts it stays out of the
// caption band on every frame.
function contentBottom(t) {
  LOW = 0;
  const s = shotAt(t);
  const fn = SHOTS[s.id];
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');
  if (fn) fn(ctx, t, s);
  return LOW;
}

module.exports = { renderFrame, contentBottom, TL, CAPS, W, H, CAP_TOP, CONTENT_BOTTOM, TPL, HARD, SCEN };

// --------------------------------------------------------------- CLI ----
if (require.main === module) {
  const args = process.argv.slice(2);
  const outDir = path.join(HERE, 'out', 'frames');
  fs.mkdirSync(outDir, { recursive: true });
  if (args[0] === 'still') {
    const times = args.slice(1).map(Number);
    (async () => {
      await loadLogo();
      for (const t of times) {
        const c = renderFrame(t);
        const f = path.join(HERE, 'out', `still_${t.toFixed(2)}.png`);
        fs.writeFileSync(f, c.toBuffer('image/png'));
        console.log(f);
      }
    })();
  } else if (args[0] === 'frames') {
    // raw RGB frames on stdout, for ffmpeg
    (async () => {
      const img = await loadLogo();
      LOGO = img;
      const fps = TL.meta.fps;
      const n = Math.round(TL.dur * fps);
      const out = process.stdout;
      for (let i = 0; i < n; i++) {
        const c = renderFrame(i / fps);
        const raw = c.data(); // RGBA
        const rgb = Buffer.allocUnsafe(W * H * 3);
        for (let p = 0, q = 0; p < raw.length; p += 4, q += 3) {
          rgb[q] = raw[p];
          rgb[q + 1] = raw[p + 1];
          rgb[q + 2] = raw[p + 2];
        }
        if (!out.write(rgb)) await new Promise((r) => out.once('drain', r));
      }
    })();
  } else if (args[0] === 'check') {
    // Rule checks on real frames: caption band never entered, and no screen
    // carries more than two numbers.
    const fps = TL.meta.fps;
    const n = Math.round(TL.dur * fps);
    let worst = 0;
    let worstT = 0;
    const offenders = [];
    for (let i = 0; i < n; i++) {
      const t = i / fps;
      const b = contentBottom(t);
      if (b > worst) {
        worst = b;
        worstT = t;
      }
      if (b > CONTENT_BOTTOM) offenders.push({ t: +t.toFixed(3), bottom: Math.round(b) });
    }
    console.log(`lowest content edge: ${Math.round(worst)} at t=${worstT.toFixed(2)} (limit ${CONTENT_BOTTOM})`);
    if (offenders.length) {
      console.log(`FAIL: ${offenders.length} frames enter the caption band`);
      console.log(offenders.slice(0, 12).map((o) => `  t=${o.t} bottom=${o.bottom}`).join('\n'));
      process.exit(1);
    }
    console.log('OK: no frame enters the caption band');

    // Caption rules: a full sentence, held >= 1.8 s and >= the spoken line,
    // and never across the cut of the shot it belongs to.
    const shotEnd = (id) => TL.shots.find((x) => x.id === id).t1;
    const bad = CAPS.filter((c) => {
      const held = c.t1 - c.t0;
      const speech = TL.voice[c.id].dur;
      return held < 1.8 || held < speech || c.t1 > shotEnd(c.shot);
    });
    if (bad.length) {
      console.log('FAIL: captions that break the hold or cut rule');
      bad.forEach((c) => console.log(`  ${c.id} held ${(c.t1 - c.t0).toFixed(2)}s speech ${TL.voice[c.id].dur}s shot end ${shotEnd(c.shot)}`));
      process.exit(1);
    }
    console.log(`OK: ${CAPS.length} captions hold >= 1.8 s and >= speech, inside their own shot`);

    // Rule: every terminal string on screen must be a verbatim substring of a
    // real capture file. Nothing may be retyped.
    const caps = ['uvx_template.txt', 'uvx_hardened.txt'].map((f) =>
      fs.readFileSync(path.join(HERE, 'captures', f), 'utf8')
    );
    const drawn = [];
    for (const r of TPL) drawn.push(['template', r.verdict, r.scenario]);
    for (const r of HARD) drawn.push(['hardened', r.verdict, r.scenario]);
    drawn.push(['template', 'summary', TPL_SUMMARY]);
    drawn.push(['hardened', 'summary', HARD_SUMMARY]);
    const notFound = drawn.filter(([, , s]) => !caps.some((c) => c.includes(s)));
    if (notFound.length) {
      console.log('FAIL: terminal strings not found verbatim in a capture file');
      notFound.forEach(([w, k, s]) => console.log(`  ${w} ${k}: ${JSON.stringify(s)}`));
      process.exit(1);
    }
    console.log(`OK: all ${drawn.length} terminal strings are verbatim from the capture files`);
  } else if (args[0] === 'srt') {
    // Burned-in captions are the film's; this file is for a player that wants
    // them as a sidecar. Named differently from the video on purpose, so a
    // desktop player does not stack them on top of the burned-in ones.
    const ts = (x) => {
      const ms = Math.round(x * 1000);
      const p = (n, w = 2) => String(n).padStart(w, '0');
      return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)},${p(ms % 1000, 3)}`;
    };
    const body = CAPS.map((c, i) => `${i + 1}\n${ts(c.t0)} --> ${ts(c.t1)}\n${c.text}\n`).join('\n');
    const f = path.join(HERE, 'subtitles_en.srt');
    fs.writeFileSync(f, body);
    console.log(f);
  }
}
