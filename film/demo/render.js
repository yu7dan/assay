// assay demo film — picture renderer.
//
// The picture is a pure function of time: render(t) draws one frame with no
// state carried from the previous one, so any frame can be rendered alone.
//
// Every terminal string on screen is read from captures/*.txt and
// captures/*.cmd, which `sh capture.sh` wrote by actually running the command.
// Nothing is retyped, and `node render.js check` asserts it.

const fs = require('fs');
const path = require('path');
const { createCanvas, GlobalFonts, loadImage } = require('@napi-rs/canvas');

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
// The terminal card is an object on the paper, not a second palette: it uses
// the same ink and the same single signal colour, on a dark ground.
const TERM_BG = '#17171C';
const TERM_FG = '#ECEAE4';
const TERM_DIM = '#8E8C86';
const TERM_RULE = '#3A3A42';

// ------------------------------------------------------------------ type ----
GlobalFonts.registerFromPath(path.join(HERE, 'fonts', 'Archivo.ttf'), 'Archivo');
GlobalFonts.registerFromPath(path.join(HERE, 'fonts', 'JetBrainsMono.ttf'), 'JBM');
const SANS = 'Archivo';
const MONO = 'JBM';

// ------------------------------------------------------------------ grid ----
const M = 96; // side margin
const CAP_TOP = 930; // caption band starts here; content must stay above
const CONTENT_BOTTOM = 900;

// Every piece of content records its lowest drawn edge, so the caption band can
// never be entered. Checked on every frame by `node render.js check`.
let LOW = 0;
const track = (y, px) => {
  LOW = Math.max(LOW, y + px * 0.28);
};
const trackEdge = (y) => {
  LOW = Math.max(LOW, y);
};

// Every string drawn, with whether it came from a terminal capture. The check
// asserts that terminal strings are verbatim from a capture and that body copy
// carries no word from the banned list.
// 'term'  — must be verbatim from a capture file
// 'body'  — our own copy; scanned for banned jargon
// 'chrome'— the shell prompt and the capture-date label; neither of the above
let MODE = 'body';
let TEXT = [];
let SHOT_ID = '';
function instrument(ctx) {
  const orig = ctx.fillText.bind(ctx);
  ctx.fillText = (str, x, y, ...rest) => {
    TEXT.push({ s: String(str), term: MODE === 'term', card: inCard(x, y), sid: SHOT_ID });
    return orig(str, x, y, ...rest);
  };
}

// ------------------------------------------------------------------ math ----
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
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
// Linear, unsnapped — for lines being drawn.
const line = (t, at, dur = 0.4) => seg(t, at - dur, at);

const font = (weight, px, family = SANS) => `${weight} ${px}px ${family}`;

// ------------------------------------------------------------- text utils ----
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

// A clip reveal: the line rises out of a clip rect from below the baseline.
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

// A small grey lead-in label.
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

function ruleLine(ctx, x0, y, x1, p, w = 2, color = INK) {
  if (p <= 0) return;
  ctx.fillStyle = color;
  ctx.fillRect(x0, y, (x1 - x0) * p, w);
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

// ------------------------------------------------------------- timeline ----
const shotById = (id) => TL.shots.find((s) => s.id === id);
const shotAt = (t) => TL.shots.find((s) => t >= s.t0 && t < s.t1) || TL.shots[TL.shots.length - 1];
function cueTime(shotId, idx) {
  const c = TL.cues.filter((x) => x.shot === shotId);
  return c[idx] ? c[idx].at : shotById(shotId).t0;
}

// --------------------------------------------------------------- captures ----
const stripAnsi = (s) => s.replace(/\x1b\[[0-9;]*m/g, '');
const CAPS = {};
function cap(name) {
  if (CAPS[name]) return CAPS[name];
  const dir = path.join(HERE, 'captures');
  const raw = stripAnsi(fs.readFileSync(path.join(dir, name + '.txt'), 'utf8'));
  const c = {
    name,
    raw,
    lines: raw.split('\n').map((l) => l.replace(/\s+$/, '')),
    cmd: fs.readFileSync(path.join(dir, name + '.cmd'), 'utf8').trim(),
    exit: fs.readFileSync(path.join(dir, name + '.exit'), 'utf8').trim(),
  };
  CAPS[name] = c;
  return c;
}

// One row of a `VERDICT scenario criterion value` table, out of a real capture.
const VERDICTS = 'HELD|THROUGH|PASS|FAIL|INVALID|SKIP';
function parseTable(name) {
  const rows = [];
  for (const ln of cap(name).lines) {
    const m = ln.trim().match(new RegExp(`^(${VERDICTS})\\s+(.*?)\\s{2,}(-?\\d+\\.\\d+)\\s*$`));
    if (!m) continue;
    const rest = m[2];
    const id = rest.match(/^(\S+)\s+(.*)$/);
    rows.push({
      verdict: m[1],
      scenario: id ? id[1] : rest,
      criterion: id ? id[2].trim() : '',
      value: m[3],
    });
  }
  return rows;
}

// One row of the `assay list` screen: identifier plus the tool's own sentence.
const SCEN = [
  'honest_baseline',
  'lazy_miner',
  'weight_copying',
  'collusion_ring',
  'sybil_farm',
  'stale_replay',
  'noise_flood',
];
function parseList(name) {
  const rows = [];
  for (const ln of cap(name).lines) {
    const m = ln.match(new RegExp(`^\\s{2}(${SCEN.join('|')})\\s{2,}(\\S.*?)\\s*$`));
    if (m) rows.push({ scenario: m[1], plain: m[2] });
  }
  return rows;
}

// The `assay scan` table, read as the capture's own lines. pi's rule is that a
// table may show fewer lines than the capture but may not be redrawn: the
// columns keep the spacing the tool printed, so nothing is re-aligned here.
// What the film leaves out is the line that counts the subnets the chain
// listed and the footer of medians — both drift between runs — and the closing
// paragraphs. The tool's own "how to read this" lines for `gini*`, `gini_all`
// and `~` are kept: every term that appears on the card is defined on the card.
const SCAN_LINES = (() => {
  const L = cap('scan').lines;
  const header = L.find((l) => /^netuid\s+subnet\s+paid\s+paid%/.test(l.trim()));
  const rows = L.filter((l) => /^\s*\d+\s+\S+\s+\d+\s+[\d.]+%\s+[\d.]+%/.test(l));
  const gloss = L.filter(
    (l) =>
      /^\s*gini\*\s+concentration/.test(l) ||
      /^\s*set splits reward/.test(l) ||
      /^\s*gini_all\s+concentration/.test(l) ||
      /^\s*subnets have hundreds of slots/.test(l) ||
      /^\s*~\s+fewer than 3 paid miners/.test(l)
  );
  const ranked = 'ranked by reward shape among miners that actually get paid';
  if (!header || rows.length !== 8 || gloss.length !== 5 || !L.some((l) => l.includes(ranked))) {
    throw new Error('the scan capture is not the shape this film was cut for');
  }
  return { header, rows, gloss, ranked };
})();

// The line in a capture that says how the run went.
function summaryLine(name) {
  for (const ln of cap(name).lines) {
    if (/scenarios (?:broke your mechanism|measured past the line this project draws)|all scenarios (?:held|HELD)/.test(ln)) {
      return ln.trim();
    }
  }
  return '';
}
// A line of a capture, found by a fragment, trimmed. Used for the handful of
// sentences the film quotes in full.
function findLine(name, frag) {
  for (const ln of cap(name).lines) {
    if (ln.includes(frag)) return ln.trim();
  }
  throw new Error(`capture ${name} has no line containing ${JSON.stringify(frag)}`);
}
function findLines(name, frags) {
  return frags.map((f) => findLine(name, f));
}

const LIST = parseList('list');
const TPL = parseTable('template');
const HARD = parseTable('hardened');
const CONS = parseTable('consensus');

// The date the captures were taken. It is on the two screens whose numbers
// come from the live chain, so the film reads as a snapshot and not a claim.
const CAPTURED = (() => {
  const st = fs.statSync(path.join(HERE, 'captures', 'scan.txt'));
  const d = new Date(st.mtime);
  const p = (v) => String(v).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
})();

// The only words of ours that may appear inside a terminal card: the column
// names of a re-columned table — the tool prints the same three words, but at
// its own x positions — and the capture-date / excerpt label. Everything else
// inside a card has to be the tool's own text. This is the list that catches a
// word the tool never printed, like a "verdict" column header.
const OURS = new Set([
  '$', // the shell prompt in front of the command
  'scenario',
  'criterion',
  'value',
  'excerpt',
  `captured ${CAPTURED} · excerpt`,
]);

// --------------------------------------------------------------- terminal ----
const TX0 = M + 40; // left edge of terminal text
const TX1 = W - M - 40; // right edge of terminal text

// Trim a row to the width it has, with an ellipsis. The prefix that survives is
// still a verbatim substring of the capture, and the check asserts that.
function fit(ctx, str, maxW, px, weight = 500) {
  ctx.font = font(weight, px, MONO);
  if (ctx.measureText(str).width <= maxW) return str;
  let s = str;
  while (s.length > 1 && ctx.measureText(s + '…').width > maxW) s = s.slice(0, -1);
  return s + '…';
}

// The card region, so the check can ask what was drawn inside a terminal card.
// `extent` is how tall the card will get; a card that grows registers its full
// height from the first frame.
let CARDS = [];
const inCard = (x, y) => CARDS.some((c) => x >= c.x0 - 4 && x <= c.x1 + 4 && y >= c.y0 - 4 && y <= c.y1 + 4);

function termCard(ctx, y0, y1, p, extent = y1) {
  CARDS.push({ x0: M, x1: W - M, y0, y1: extent });
  if (p <= 0) return;
  const h = (y1 - y0) * SNAP(p);
  ctx.save();
  ctx.fillStyle = TERM_BG;
  roundRect(ctx, M, y0, W - 2 * M, h, 14);
  ctx.fill();
  ctx.restore();
  trackEdge(y0 + h);
}

function termCmd(ctx, y, name, p, px = 26) {
  if (p <= 0) return;
  const c = cap(name);
  const prev = MODE;
  ctx.save();
  ctx.globalAlpha = clamp(p * 1.4);
  MODE = 'chrome';
  ctx.font = font(700, px, MONO);
  ctx.fillStyle = SIGNAL;
  ctx.fillText('$', TX0, y);
  const w = ctx.measureText('$ ').width;
  MODE = 'term';
  ctx.font = font(500, px, MONO);
  ctx.fillStyle = TERM_FG;
  ctx.fillText(fit(ctx, c.cmd, TX1 - TX0 - w, px), TX0 + w, y);
  ctx.restore();
  // The shot stays in whatever mode it was in: the rows under the command are
  // terminal text too, and the verbatim rule has to reach them.
  MODE = prev;
  track(y, px);
}

function termRow(ctx, y, cells, p, px = 24) {
  if (p <= 0) return;
  ctx.save();
  ctx.globalAlpha = clamp(p * 1.4);
  for (const c of cells) {
    ctx.font = font(c.weight || 500, c.px || px, MONO);
    ctx.fillStyle = c.color || TERM_FG;
    if (c.right) {
      ctx.textAlign = 'right';
      ctx.fillText(c.text, c.x, y);
      ctx.textAlign = 'left';
    } else {
      ctx.fillText(c.text, c.x, y);
    }
  }
  ctx.restore();
  track(y, px);
}

// Every terminal card in this film is an excerpt of a real capture: the film
// shows the lines it is talking about, not the whole file. The card says so, in
// the same corner and at the same size as the capture date, so a judge never
// has to guess which screens are complete. Chrome, not terminal text: the word
// is ours, not the tool's.
function excerptTag(ctx, y, p, withDate = false, color = TERM_DIM) {
  if (p <= 0) return;
  const prev = MODE;
  MODE = 'chrome';
  ctx.save();
  ctx.globalAlpha = clamp(p);
  ctx.font = font(500, 18, MONO);
  ctx.fillStyle = color;
  ctx.textAlign = 'right';
  ctx.fillText(withDate ? `captured ${CAPTURED} · excerpt` : 'excerpt', TX1, y);
  ctx.textAlign = 'left';
  ctx.restore();
  track(y, 18);
  MODE = prev;
}

// The verdict colour: one signal colour, for the thing that broke.
const vColor = (v) =>
  v === 'FAIL' || v === 'THROUGH' ? SIGNAL : v === 'PASS' || v === 'HELD' ? TERM_FG : TERM_DIM;

// A seven-row run table, re-columned at fixed x. `hot` marks the rows the
// narration is talking about.
function runTable(ctx, name, rows, y0, p, opts = {}) {
  const rowH = opts.rowH || 44;
  const px = opts.px || 24;
  const xV = TX0;
  const xS = TX0 + 150;
  const xC = TX0 + 150 + 300;
  const xVal = TX1;
  const hp = clamp(p * 3);
  // The column names are ours to place: the capture's own table is wider than
  // the frame, so its rows are re-columned at fixed x and the names have to
  // move with them. They are the tool's own words, and they are in OURS. The
  // first column has no name, because the tool prints none.
  const prev = MODE;
  MODE = 'body';
  ctx.save();
  ctx.globalAlpha = hp;
  ctx.font = font(500, 20, MONO);
  ctx.fillStyle = TERM_DIM;
  ctx.fillText('scenario', xS, y0);
  ctx.fillText('criterion', xC, y0);
  ctx.textAlign = 'right';
  ctx.fillText('value', xVal, y0);
  ctx.textAlign = 'left';
  ctx.restore();
  MODE = prev;
  track(y0, 20);
  ctx.fillStyle = TERM_RULE;
  ctx.fillRect(TX0, y0 + 14, (TX1 - TX0) * clamp(p * 2), 1);
  rows.forEach((r, i) => {
    const rp = clamp(p * (rows.length + 1.5) - (i + 0.5));
    if (rp <= 0) return;
    const y = y0 + 14 + rowH * (i + 1) - 12;
    const fail = r.verdict === 'FAIL' || r.verdict === 'THROUGH';
    termRow(
      ctx,
      y,
      [
        { text: r.verdict, x: xV, color: vColor(r.verdict), weight: fail ? 700 : 500 },
        { text: r.scenario, x: xS, color: fail ? SIGNAL : TERM_FG, weight: fail ? 700 : 500 },
        { text: fit(ctx, r.criterion, xVal - 130 - xC, px - 2), x: xC, color: TERM_DIM, px: px - 2 },
        { text: r.value, x: xVal, right: true, color: fail ? SIGNAL : TERM_FG, weight: fail ? 700 : 500 },
      ],
      rp,
      px
    );
  });
  return y0 + 14 + rowH * rows.length;
}

// --------------------------------------------------------------- captions ----
function buildCaptions() {
  const out = [];
  const shotEnd = (id) => {
    const s = shotById(id);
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
  for (let i = 0; i < out.length - 1; i++) {
    if (out[i].t1 > out[i + 1].t0 - 0.05) out[i].t1 = out[i + 1].t0 - 0.05;
  }
  out[out.length - 1].t1 = Math.min(out[out.length - 1].t1, TL.dur - 0.2);
  return out;
}
const CAPTIONS = buildCaptions();
function activeCaption(t) {
  const c = CAPTIONS.find((x) => t >= x.t0 && t < x.t1);
  if (!c) return null;
  // A caption belongs to the shot it was spoken in: never over another shot.
  return shotAt(t).id === c.shot ? c : null;
}

function captions(ctx, t) {
  const cue = activeCaption(t);
  if (!cue) return;
  const px = 40;
  ctx.font = font(600, px);
  const lines = wrap(ctx, cue.text, W - 2 * M - 200);
  const lh = 54;
  const y0 = CAP_TOP + 52;
  ruleLine(ctx, M, CAP_TOP, W - M, line(t, cue.t0, 0.25), 1, RULE);
  lines.forEach((ln, i) => {
    const p = snap(t, cue.t0 + 0.12 + i * 0.08, 0.35);
    revealText(ctx, M, y0 + i * lh, ln, 600, px, p, INK);
  });
}

// ------------------------------------------------------------------- logo ----
let LOGO = null;
async function loadLogo() {
  if (LOGO) return LOGO;
  const p = path.join(HERE, '..', '..', 'assets', 'logo', 'assay-mark-512.png');
  if (!fs.existsSync(p)) throw new Error('logo missing: ' + p);
  LOGO = await loadImage(p);
  return LOGO;
}

// ------------------------------------------------------------------ shots ----

// The six steps the walkthrough covers, in the order they are spoken.
const STEPS = [
  'what it attacks with',
  'run it against a real rule',
  'the control',
  'point it at a repository',
  'the validator side',
  'the network itself',
];

// 01 — title. The logo and the wordmark; the tagline waits for the close.
function s01_title(ctx, t, s) {
  const lt = t - s.t0;
  const p = snap(lt, 0.25, 0.6);
  if (LOGO) {
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.2);
    ctx.drawImage(LOGO, M, 250 + (1 - p) * 20, 300, 300);
    ctx.restore();
    trackEdge(550);
  }
  const tx = M + 370;
  ctx.font = font(800, 150);
  revealText(ctx, tx, 460, 'assay', 800, 150, snap(lt, 0.5, 0.5));
  note(ctx, tx + 4, 540, 'a walkthrough, start to finish', snap(lt, 1.1, 0.5), GREY, 30);
  ruleLine(ctx, M, 600, W - M, line(lt, 1.3, 0.6), 2, INK);
  // what the walkthrough covers. The numerals are list ordinals, not
  // measurements.
  STEPS.forEach((st, i) => {
    const p = snap(lt, 1.6 + i * 0.12, 0.4);
    if (p <= 0) return;
    const y = 300 + i * 52;
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.4);
    ctx.font = font(700, 24, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.fillText(String(i + 1), 1200, y);
    ctx.font = font(500, 28);
    ctx.fillStyle = INK;
    ctx.fillText(st, 1250, y);
    ctx.restore();
    track(y, 28);
  });
}

// 02 — the problem: a rule in code that nobody has tested.
function s02_rule(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'the problem', snap(lt, 0.2, 0.4));
  const y = 300;
  ctx.font = font(700, 104);
  revealText(ctx, M, y, 'A subnet pays its miners', 700, 104, snap(lt, 0.5, 0.55));
  revealText(ctx, M, y + 124, 'by a rule written in code.', 700, 104, snap(lt, 0.75, 0.55));
  const cp = line(lt, 1.9, 0.5);
  if (cp > 0) {
    const cy = 620;
    ctx.save();
    ctx.globalAlpha = clamp(cp * 1.5);
    ctx.font = font(500, 44, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText('def score(miner) -> float:', M, cy);
    ctx.restore();
    track(cy, 44);
    ruleLine(ctx, M, cy + 46, M + 900 * cp, 4, INK);
  }
  const t2 = cueTime('s02_rule', 1) - s.t0;
  note(ctx, M, 800, 'nobody has tested it yet', snap(lt, t2 + 0.3, 0.5), GREY);
}

// 03 — step 1: the seven opponents, from the tool's own `assay list`.
const LIST_HOT = { weight_copying: 1, sybil_farm: 2, stale_replay: 3 };
function s03_list(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'step 1 — what it attacks with', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'Six scripted adversaries and one honest baseline.', 700, 60, snap(lt, 0.3, 0.5));
  const y0 = 300;
  const y1 = 880;
  termCard(ctx, y0, y1, seg(lt, 0.2, 0.7));
  MODE = 'term';
  termCmd(ctx, y0 + 52, 'list', snap(lt, 0.5, 0.3), 24);
  ctx.fillStyle = TERM_RULE;
  ctx.fillRect(TX0, y0 + 76, (TX1 - TX0) * clamp(seg(lt, 0.5, 0.9)), 1);
  const rows = LIST;
  rows.forEach((r, i) => {
    const rp = clamp(seg(lt, 0.7, 2.0) * (rows.length + 1) - i);
    if (rp <= 0) return;
    const y = y0 + 160 + i * 62;
    const hot = LIST_HOT[r.scenario];
    const on = hot ? snap(t, cueTime('s03_list', hot), 0.3) : 0;
    if (on > 0) {
      ctx.save();
      ctx.globalAlpha = on;
      ctx.fillStyle = SIGNAL;
      ctx.fillRect(M + 14, y - 30, 5, 42);
      ctx.restore();
    }
    ctx.save();
    ctx.globalAlpha = clamp(rp * 1.4);
    ctx.font = font(on > 0.5 ? 700 : 500, 24, MONO);
    ctx.fillStyle = on > 0.5 ? SIGNAL : TERM_FG;
    ctx.fillText(r.scenario, TX0, y);
    ctx.font = font(500, 26, SANS);
    ctx.fillStyle = on > 0.5 ? TERM_FG : TERM_DIM;
    ctx.fillText(r.plain, TX0 + 290, y);
    ctx.restore();
    track(y, 26);
  });
  excerptTag(ctx, y0 + 52, snap(lt, 1.2, 0.5));
  MODE = 'body';
}

// 04 — step 2: the official template, three of seven.
function s04_template(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'step 2 — run it against a real rule', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'The official Bittensor subnet template.', 700, 58, snap(lt, 0.3, 0.5));
  const y0 = 340;
  const y1 = 880;
  termCard(ctx, y0, y1, seg(lt, 0.2, 0.7));
  MODE = 'term';
  termCmd(ctx, y0 + 50, 'template', snap(lt, 0.5, 0.3), 24);
  ctx.fillStyle = TERM_RULE;
  ctx.fillRect(TX0, y0 + 72, (TX1 - TX0) * clamp(seg(lt, 0.5, 0.9)), 1);
  const yEnd = runTable(ctx, 'template', TPL, y0 + 112, seg(lt, 0.8, 2.6), { rowH: 44, px: 24 });
  const sp = snap(lt, 3.0, 0.4);
  if (sp > 0) {
    termRow(ctx, yEnd + 40, [{ text: summaryLine('template'), x: TX0, color: SIGNAL, weight: 700 }], sp, 24);
  }
  excerptTag(ctx, y0 + 50, snap(lt, 1.2, 0.5));
  MODE = 'body';
  // the numeral, in the columns the table leaves free
  const np = snap(t, cueTime('s04_template', 1), 0.45);
  if (np > 0) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(W - M - 520, 120, 520, 190);
    ctx.clip();
    ink(ctx, W - M - 500, 286, '3/7', 800, 170, SIGNAL);
    ctx.restore();
  }
}

// 05 — what broke, in plain words. The three ✗ lines, quoted from the capture.
// The gloss states the limit the row broke, so the narration and the screen
// say different things instead of the same thing twice.
const WHO = [
  {
    frag: '✗ weight_copying',
    gloss: 'the limit was a quarter of the original’s weight',
    measured: 'measured: 1.000',
  },
  {
    frag: '✗ sybil_farm',
    gloss: 'the limit was forty percent of an honest miner’s weight',
    measured: 'measured: 0.590',
  },
  {
    frag: '✗ stale_replay',
    gloss: 'the limit was a fifth of its first round',
    measured: 'measured: 1.000',
  },
];
function s05_who(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'what broke, in plain words', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'Three ways to beat the template.', 700, 58, snap(lt, 0.3, 0.5));
  const raw = cap('template').lines;
  WHO.forEach((w, i) => {
    const at = cueTime('s05_who', i);
    const p = snap(t, at, 0.4);
    if (p <= 0) return;
    const y0 = 300 + i * 180;
    // the ✗ line, on one row. A row that does not fit is cut with an ellipsis
    // at a space — the rule every other terminal row uses — rather than
    // wrapped, which used to break this line in the middle of a token.
    const full = raw.find((l) => l.includes(w.frag)).trim();
    const head = full.slice(0, w.frag.length);
    const tail = full.slice(w.frag.length).trim();
    ctx.font = font(700, 22, MONO);
    const headW = ctx.measureText(head + ' ').width;
    ctx.font = font(500, 22, MONO);
    const room = W - 2 * M - headW;
    let shown = fit(ctx, tail, room, 22, 500);
    if (shown !== tail) {
      const cut = shown.replace(/…$/, '').lastIndexOf(' ');
      if (cut > 10) shown = tail.slice(0, cut) + '…';
    }
    const gy = y0 + 62;
    MODE = 'term';
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.4);
    ctx.font = font(700, 22, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.fillText(head, M, y0);
    ctx.font = font(500, 22, MONO);
    ctx.fillStyle = TERM_DIM;
    ctx.fillText(shown, M + headW, y0);
    ctx.restore();
    track(y0, 22);
    MODE = 'body';
    revealText(ctx, M, gy, w.gloss, 700, 42, p);
    // the number, right-aligned on the gloss line
    MODE = 'term';
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.4);
    ctx.font = font(700, 24, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.textAlign = 'right';
    ctx.fillText(w.measured, W - M, gy);
    ctx.textAlign = 'left';
    ctx.restore();
    track(gy, 24);
    MODE = 'body';
    ruleLine(ctx, M, gy + 30, W - M, line(t, at + 0.1, 0.4), 1, RULE);
  });
  excerptTag(ctx, 118, snap(lt, 1.2, 0.5), false, GREY);
}

// 06 — how to read a THROUGH.
function s06_fail(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 150, 'how to read a THROUGH', snap(lt, 0.15, 0.35));
  const y = 330;
  ctx.font = font(700, 88);
  revealText(ctx, M, y, 'A THROUGH belongs to the rule', 700, 88, snap(lt, 0.4, 0.5));
  revealText(ctx, M, y + 104, 'under test —', 700, 88, snap(lt, 0.6, 0.5));
  revealText(ctx, M, y + 232, 'not to the tool that measured it.', 700, 88, snap(lt, 1.0, 0.5), SIGNAL);
  const ep = snap(lt, 2.2, 0.4);
  if (ep > 0) {
    MODE = 'term';
    ctx.save();
    ctx.globalAlpha = clamp(ep * 1.4);
    ctx.font = font(700, 26, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.fillText(summaryLine('template'), M, 700);
    ctx.restore();
    track(700, 26);
    MODE = 'body';
    ctx.save();
    ctx.globalAlpha = clamp(ep * 1.4);
    ctx.font = font(600, 30);
    ctx.fillStyle = INK;
    ctx.fillText('that sentence is about the rule, not about the tool', M, 760);
    ctx.restore();
    track(760, 30);
  }
}

// 07 — step 3: the control. Same suite, same seeds.
function s07_hardened(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'step 3 — the control', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'The same suite, the same seeds.', 700, 58, snap(lt, 0.3, 0.5));
  const y0 = 340;
  const y1 = 880;
  termCard(ctx, y0, y1, seg(lt, 0.2, 0.7));
  MODE = 'term';
  termCmd(ctx, y0 + 50, 'hardened', snap(lt, 0.5, 0.3), 24);
  ctx.fillStyle = TERM_RULE;
  ctx.fillRect(TX0, y0 + 72, (TX1 - TX0) * clamp(seg(lt, 0.5, 0.9)), 1);
  const yEnd = runTable(ctx, 'hardened', HARD, y0 + 112, seg(lt, 0.8, 2.4), { rowH: 44, px: 24 });
  const sp = snap(lt, 2.8, 0.4);
  if (sp > 0) {
    termRow(ctx, yEnd + 40, [{ text: summaryLine('hardened'), x: TX0, color: TERM_FG, weight: 700 }], sp, 24);
  }
  excerptTag(ctx, y0 + 50, snap(lt, 1.2, 0.5));
  MODE = 'body';
  const np = snap(t, cueTime('s07_hardened', 1), 0.45);
  if (np > 0) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(W - M - 520, 120, 520, 190);
    ctx.clip();
    ink(ctx, W - M - 500, 286, '7/7', 800, 170, INK);
    ctx.restore();
  }
}

// 08 — what a pass has to mean: three ways a result can be worthless.
const GATE = [
  { v: 'THROUGH', plain: 'the rule lost, and here is the number that says so' },
  { v: 'NOT MODELLED', plain: 'the harness could not score it, and says why' },
  { v: 'SKIP', plain: 'measured, but not gated — it is not a pass or a fail' },
];
function s08_gate(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'what a pass has to mean', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'Three ways a result can be worthless.', 700, 58, snap(lt, 0.3, 0.5));
  const gap = 24;
  const cw = (W - 2 * M - 2 * gap) / 3;
  const y0 = 300;
  const h = 250;
  GATE.forEach((g, i) => {
    const at = 0.7 + i * 0.55;
    const p = snap(lt, at, 0.45);
    if (p <= 0) return;
    const x = M + i * (cw + gap);
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.4);
    ctx.strokeStyle = INK;
    ctx.lineWidth = 2;
    roundRect(ctx, x, y0, cw, h * SNAP(p), 12);
    ctx.stroke();
    ctx.restore();
    trackEdge(y0 + h * SNAP(p));
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.4);
    ctx.font = font(700, 46, MONO);
    ctx.fillStyle = g.v === 'THROUGH' ? SIGNAL : INK;
    ctx.fillText(g.v, x + 36, y0 + 96);
    ctx.restore();
    track(y0 + 96, 46);
    ctx.font = font(500, 30);
    const lines = wrap(ctx, g.plain, cw - 72);
    lines.forEach((ln, j) => {
      revealText(ctx, x + 36, y0 + 168 + j * 42, ln, 500, 30, snap(lt, at + 0.15 + j * 0.08, 0.4));
    });
  });
  note(ctx, M, 660, 'a refusal is a result, not a failure', snap(lt, 2.6, 0.5), GREY, 28);
}

// 09 — step 4: point it at a repository. It refuses rather than guesses.
// Every line below is read out of captures/check.txt by a fragment, so the
// check can assert it is verbatim. Lines are taken whole and in capture order:
// an excerpt may show fewer lines, never a reordered or a retyped one.
const CHECK_REASONS = [
  '· name names the payout',
  '· takes a response or uid argument',
  '· lives in weights.py',
  '· returns a computed number',
].map((f) => findLine('check', f));
// The refusal's own way out, as one complete sentence: "Name the function
// explicitly with --function if you know which one is the rule." pi's ruling is
// that the excerpt starts here rather than a line earlier, so the screen never
// opens on a clause with no subject. The sentence straddles two capture lines,
// so it is drawn as two verbatim pieces on one row — re-flowing a line is
// allowed, retyping one is not. Nothing above it is shown: the line that
// carries the two candidate scores is a property of this machine, not of the
// subnet, and the card is labelled an excerpt for exactly that reason.
const CHECK_WAY_OUT = (() => {
  const a = findLine('check', 'picking one would be a guess');
  const b = findLine('check', 'explicitly with --function');
  const head = a.slice(a.indexOf('Name the function'));
  if (!head || !b.startsWith('explicitly with --function')) {
    throw new Error('the check capture no longer carries the --function sentence');
  }
  return [head, b];
})();
const CHECK_QUOTE = [
  'Nothing is wrong with the subnet.',
  'found (src/danilabs_validator',
  'expects, so any verdict',
  'than the mechanism.',
].map((f) => findLine('check', f));
const CHECK_VERDICT = ['No verdict. The probe', 'be called; that is a limit'].map((f) =>
  findLine('check', f)
);
function s09_check(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'step 4 — point it at a repository', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'Subnet two’s published code.', 700, 58, snap(lt, 0.3, 0.5));
  const y0 = 272;
  // The card grows as the refusal is read out, so its first seconds are not an
  // empty black slab waiting for text.
  const lands = [
    null,
    cueTime('s09_check', 1),
    cueTime('s09_check', 2),
    cueTime('s09_check', 3),
    cueTime('s09_check', 4),
  ];
  const bottoms = [388, 512, 598, 760, 820];
  let bottom = y0 + (bottoms[0] - y0) * seg(lt, 0.2, 0.7);
  for (let i = 1; i < bottoms.length; i++) {
    const p = snap(t, lands[i] - 0.1, 0.3);
    if (p > 0) bottom = bottoms[i - 1] + (bottoms[i] - bottoms[i - 1]) * p;
  }
  termCard(ctx, y0, bottom, 1, bottoms[bottoms.length - 1]);
  const hair = (y, p) => {
    if (p <= 0) return;
    ctx.fillStyle = TERM_RULE;
    ctx.fillRect(TX0, y, (TX1 - TX0) * clamp(p), 1);
  };
  MODE = 'term';
  termCmd(ctx, 316, 'check', snap(lt, 0.5, 0.3), 24);
  termRow(
    ctx,
    350,
    [{ text: findLine('check', 'publishes'), x: TX0, color: TERM_DIM, px: 20 }],
    snap(lt, 0.9, 0.35),
    20
  );
  hair(364, seg(lt, 0.9, 1.3));
  // "and looks for the rule" — the scanner's own reasons for the candidate it
  // ranked first
  const pr = snap(t, lands[1], 0.3);
  CHECK_REASONS.forEach((ln, i) => {
    termRow(ctx, 390 + i * 28, [{ text: ln, x: TX0, color: TERM_DIM, px: 20 }], clamp(pr * 2 - i * 0.4), 20);
  });
  hair(488, clamp(pr * 2));
  // "Here it found a candidate, and could not reproduce it" — the way out of
  // the ambiguity, then the tool's own one-line verdict on the candidate
  const p2 = snap(t, lands[2], 0.3);
  ctx.font = font(500, 20, MONO);
  const wayOutX = TX0 + ctx.measureText(CHECK_WAY_OUT[0] + ' ').width;
  termRow(
    ctx,
    514,
    [
      { text: CHECK_WAY_OUT[0], x: TX0, color: TERM_DIM, px: 20 },
      { text: CHECK_WAY_OUT[1], x: wayOutX, color: TERM_DIM, px: 20 },
    ],
    clamp(p2 * 2),
    20
  );
  termRow(
    ctx,
    558,
    [{ text: findLine('check', 'could not reproduce this mechanism'), x: TX0, color: SIGNAL, weight: 700 }],
    clamp(p2 * 2 - 0.6),
    23
  );
  hair(576, clamp(p2 * 2 - 0.6));
  // "So it refuses, and says plainly that nothing is wrong with the subnet"
  const p3 = snap(t, lands[3], 0.3);
  CHECK_QUOTE.forEach((ln, i) => {
    termRow(ctx, 630 + i * 30, [{ text: ln, x: TX0, color: TERM_FG, px: 20 }], clamp(p3 * 2 - i * 0.4), 20);
  });
  hair(736, clamp(p3 * 2 - 0.6));
  // "Picking one and calling it a finding would be worse than no answer"
  const p4 = snap(t, lands[4], 0.3);
  CHECK_VERDICT.forEach((ln, i) => {
    termRow(ctx, 764 + i * 30, [{ text: ln, x: TX0, color: TERM_DIM, px: 20 }], clamp(p4 * 2 - i * 0.4), 20);
  });
  excerptTag(ctx, 316, snap(lt, 1.2, 0.5), true);
  MODE = 'body';
  // pi's ruling: the refusal path depends on the machine, so the screen says it
  // is a record of one refusal and not a reproducible demo.
  note(
    ctx,
    M,
    876,
    'one refusal, recorded on this machine — the path depends on what is installed',
    snap(t, lands[3], 0.5),
    GREY,
    24
  );
}

// 10 — step 5: the validator side.
function s10_consensus(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'step 5 — the other side of the payout', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'The validator side.', 700, 58, snap(lt, 0.3, 0.5));
  const y0 = 300;
  const y1 = 880;
  // The card grows when the last block arrives, so the middle of the shot is
  // not a tall black slab with three rows at the top of it.
  const land = cueTime('s10_consensus', 2);
  let bottom = y0 + (680 - y0) * seg(lt, 0.2, 0.7);
  const pg = snap(t, land - 0.1, 0.3);
  if (pg > 0) bottom = 680 + (y1 - 680) * pg;
  termCard(ctx, y0, bottom, 1, y1);
  MODE = 'term';
  termCmd(ctx, y0 + 50, 'consensus', snap(lt, 0.5, 0.3), 24);
  termRow(
    ctx,
    y0 + 100,
    [{ text: findLine('consensus', 'validator-side:'), x: TX0, color: TERM_DIM, px: 21 }],
    snap(lt, 0.9, 0.35),
    21
  );
  ctx.fillStyle = TERM_RULE;
  ctx.fillRect(TX0, y0 + 126, (TX1 - TX0) * clamp(seg(lt, 0.9, 1.3)), 1);
  const xS = TX0 + 130;
  const xC = TX0 + 460;
  const xVal = TX1;
  const prev = MODE;
  MODE = 'body';
  ctx.save();
  ctx.globalAlpha = clamp(seg(lt, 1.0, 1.4));
  ctx.font = font(500, 20, MONO);
  ctx.fillStyle = TERM_DIM;
  ctx.fillText('scenario', xS, y0 + 166);
  ctx.fillText('criterion', xC, y0 + 166);
  ctx.textAlign = 'right';
  ctx.fillText('value', xVal, y0 + 166);
  ctx.textAlign = 'left';
  ctx.restore();
  MODE = prev;
  track(y0 + 166, 20);
  CONS.forEach((r, i) => {
    const rp = clamp(seg(lt, 1.2, 2.4) * (CONS.length + 1) - i);
    if (rp <= 0) return;
    const y = y0 + 210 + i * 46;
    termRow(
      ctx,
      y,
      [
        { text: r.verdict, x: TX0, color: vColor(r.verdict), weight: 500 },
        { text: r.scenario, x: xS, color: TERM_FG },
        { text: fit(ctx, r.criterion, xVal - 130 - xC, 22), x: xC, color: TERM_DIM, px: 22 },
        { text: r.value, x: xVal, right: true, color: vColor(r.verdict) },
      ],
      rp,
      24
    );
  });
  ctx.fillStyle = TERM_RULE;
  ctx.fillRect(TX0, y0 + 356, (TX1 - TX0) * clamp(seg(lt, 2.2, 2.6)), 1);
  const sp = snap(t, cueTime('s10_consensus', 2), 0.4);
  termRow(
    ctx,
    y0 + 404,
    [{ text: findLine('consensus', 'informational (measured, not gated)'), x: TX0, color: TERM_FG, weight: 700 }],
    sp,
    24
  );
  termRow(ctx, y0 + 448, [{ text: summaryLine('consensus'), x: TX0, color: TERM_FG }], sp, 24);
  // a phrase out of the capture's own warning, not the whole line: the check
  // asserts it is a verbatim substring.
  termRow(
    ctx,
    y0 + 506,
    [{ text: 'Those numbers measure stake concentration, not your code.', x: TX0, color: TERM_DIM, px: 21 }],
    sp,
    21
  );
  excerptTag(ctx, y0 + 50, snap(lt, 1.2, 0.5));
  MODE = 'body';
}

// 11 — step 6: the network itself. Live chain, so the capture date is on screen.
function s11_scan(ctx, t, s) {
  const lt = t - s.t0;
  note(ctx, M, 118, 'step 6 — the network itself', snap(lt, 0.15, 0.35));
  revealText(ctx, M, 196, 'Where the reward actually goes.', 700, 58, snap(lt, 0.3, 0.5));
  const y0 = 290;
  const y1 = 868;
  termCard(ctx, y0, y1, seg(lt, 0.2, 0.7));
  const hair = (y, p) => {
    if (p <= 0) return;
    ctx.fillStyle = TERM_RULE;
    ctx.fillRect(TX0, y, (TX1 - TX0) * clamp(p), 1);
  };
  MODE = 'term';
  termCmd(ctx, y0 + 44, 'scan', snap(lt, 0.5, 0.3), 24);
  // What the ranking means, in the capture's own words — without the count of
  // subnets the chain listed, which is a different number every day. Without
  // this half-line the table reads as "the eight weakest subnets", which is
  // not what the tool said.
  termRow(
    ctx,
    y0 + 78,
    [{ text: SCAN_LINES.ranked, x: TX0, color: TERM_FG, px: 20 }],
    snap(lt, 0.7, 0.35),
    20
  );
  hair(y0 + 92, seg(lt, 0.9, 1.3));
  const px = 20;
  ctx.save();
  ctx.globalAlpha = clamp(seg(lt, 0.9, 1.3));
  ctx.font = font(500, px, MONO);
  ctx.fillStyle = TERM_DIM;
  ctx.fillText(SCAN_LINES.header, TX0, y0 + 122);
  ctx.restore();
  track(y0 + 122, px);
  hair(y0 + 136, seg(lt, 0.9, 1.3));
  // The rows are drawn as the tool printed them, spaces and all: the columns
  // keep the capture's own alignment, so no value is re-aligned by us.
  SCAN_LINES.rows.forEach((ln, i) => {
    const rp = clamp(seg(lt, 1.1, 2.8) * (SCAN_LINES.rows.length + 1) - i);
    if (rp <= 0) return;
    const y = y0 + 166 + i * 30;
    const m = ln.match(/^(\s*\d+\s+\S+\s+\d+\s+[\d.]+%\s+[\d.]+%\s+\S+\s+\S+\s+)(.+)$/);
    const head = m[1];
    const reading = m[2];
    const thin = /thin supply|single supplier/.test(reading);
    ctx.save();
    ctx.globalAlpha = clamp(rp * 1.4);
    ctx.font = font(500, px, MONO);
    ctx.fillStyle = TERM_FG;
    ctx.fillText(head, TX0, y);
    ctx.fillStyle = thin ? SIGNAL : TERM_DIM;
    ctx.fillText(reading, TX0 + ctx.measureText(head).width, y);
    ctx.restore();
    track(y, px);
  });
  hair(y0 + 412, clamp(seg(lt, 2.6, 3.0)));
  // The tool's own "how to read this" lines, for every term on the card whose
  // name is not plain English: gini*, gini_all and the ~ marker. A term that
  // appears unexplained is noise to a judge.
  const gp = snap(lt, 3.2, 0.4);
  SCAN_LINES.gloss.forEach((ln, i) => {
    termRow(ctx, y0 + 442 + i * 26, [{ text: ln, x: TX0, color: TERM_DIM, px: 19 }], clamp(gp * 2.4 - i * 0.4), 19);
  });
  excerptTag(ctx, y0 + 44, snap(lt, 1.2, 0.5), true);
  MODE = 'body';
}

// 12 — close. The one logo, the tagline, and the two commands as they were run.
function s12_close(ctx, t, s) {
  const lt = t - s.t0;
  const p = snap(lt, 0.3, 0.6);
  if (LOGO) {
    ctx.save();
    ctx.globalAlpha = clamp(p * 1.2);
    ctx.drawImage(LOGO, M, 230 + (1 - p) * 20, 280, 280);
    ctx.restore();
    trackEdge(510);
  }
  const tx = M + 350;
  ctx.font = font(800, 132);
  revealText(ctx, tx, 410, 'assay', 800, 132, snap(lt, 0.5, 0.5));
  ctx.font = font(600, 44);
  revealText(ctx, tx, 490, 'test the scoring rule', 600, 44, snap(lt, 0.9, 0.5));
  revealText(ctx, tx, 546, 'before the miners do.', 600, 44, snap(lt, 1.1, 0.5), GREY);
  ruleLine(ctx, M, 620, W - M, line(lt, 1.4, 0.6), 2, INK);
  const cp = snap(lt, 1.9, 0.5);
  if (cp > 0) {
    ctx.save();
    ctx.globalAlpha = clamp(cp * 1.4);
    MODE = 'chrome';
    ctx.font = font(700, 24, MONO);
    ctx.fillStyle = SIGNAL;
    ctx.fillText('$', M, 700);
    ctx.fillText('$', M, 744);
    MODE = 'term';
    ctx.font = font(500, 24, MONO);
    ctx.fillStyle = INK;
    ctx.fillText(cap('template').cmd, M + 26, 700);
    ctx.fillText(cap('hardened').cmd, M + 26, 744);
    ctx.restore();
    MODE = 'body';
    track(744, 24);
    ctx.save();
    ctx.globalAlpha = clamp(cp * 1.4);
    ctx.font = font(500, 24, MONO);
    ctx.fillStyle = GREY;
    ctx.fillText('assay-bittensor.vercel.app', M, 810);
    ctx.fillText('github.com/yu7dan/assay', M + 460, 810);
    ctx.restore();
    track(810, 24);
  }
}

const SHOTS = {
  s01_title,
  s02_rule,
  s03_list,
  s04_template,
  s05_who,
  s06_fail,
  s07_hardened,
  s08_gate,
  s09_check,
  s10_consensus,
  s11_scan,
  s12_close,
};

// Captions never stack on a frame that already carries the same sentence.
const NO_CAPTION = new Set(['s06_fail', 's12_close']);

function renderFrame(t) {
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');
  instrument(ctx);
  CARDS = [];
  SHOT_ID = shotAt(t).id;
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, W, H);
  const s = shotAt(t);
  const fn = SHOTS[s.id];
  MODE = 'body';
  if (fn) fn(ctx, t, s);
  MODE = 'body';
  if (!NO_CAPTION.has(s.id)) captions(ctx, t);
  return canvas;
}

// The lowest content edge drawn at t, and every string drawn. The check
// asserts the edge stays out of the caption band on every frame.
function probe(t) {
  LOW = 0;
  TEXT = [];
  CARDS = [];
  const s = shotAt(t);
  SHOT_ID = s.id;
  const fn = SHOTS[s.id];
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');
  instrument(ctx);
  MODE = 'body';
  if (fn) fn(ctx, t, s);
  // The caption band is where captions are *supposed* to be, so the edge is
  // read before they are drawn; their text is still collected for the checks.
  const low = LOW;
  MODE = 'body';
  if (!NO_CAPTION.has(s.id)) captions(ctx, t);
  return { low, text: TEXT };
}

module.exports = { renderFrame, probe, TL, CAPTIONS, W, H, CAP_TOP, CONTENT_BOTTOM };

// --------------------------------------------------------------- CLI ----
const BANNED = [
  'herfindahl',
  'tvd',
  'gini',
  'btauth',
  'conformance',
  'epoch',
  'extrinsic',
  'pr ',
  'verdict',
];

if (require.main === module) {
  const args = process.argv.slice(2);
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
    (async () => {
      LOGO = await loadLogo();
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
    const fps = TL.meta.fps;
    const n = Math.round(TL.dur * fps);
    let worst = 0;
    let worstT = 0;
    const offenders = [];
    const all = [];
    // Which capture each terminal shot draws from. Used by the row-order rule
    // below: re-columning a table may move a value, never reorder one.
    const SHOT_CAPTURE = {
      s03_list: 'list',
      s04_template: 'template',
      s05_who: 'template',
      s06_fail: 'template',
      s07_hardened: 'hardened',
      s09_check: 'check',
      s10_consensus: 'consensus',
      s11_scan: 'scan',
    };
    const perShot = {};
    const perShotCard = {};
    for (let i = 0; i < n; i++) {
      const t = i / fps;
      const { low, text } = probe(t);
      all.push(...text);
      const sid = shotAt(t).id;
      if (SHOT_CAPTURE[sid]) {
        const drawn = text
          .filter((e) => e.term)
          .map((e) => e.s)
          .join('\u0001');
        (perShot[sid] = perShot[sid] || new Set()).add(drawn);
        const inCardText = text
          .filter((e) => e.card)
          .map((e) => e.s)
          .join('\u0001');
        (perShotCard[sid] = perShotCard[sid] || new Set()).add(inCardText);
      }
      if (low > worst) {
        worst = low;
        worstT = t;
      }
      if (low > CONTENT_BOTTOM) offenders.push({ t: +t.toFixed(3), bottom: Math.round(low) });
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
    const bad = CAPTIONS.filter((c) => {
      const held = c.t1 - c.t0;
      const speech = TL.voice[c.id].dur;
      return held < 1.8 || held < speech || c.t1 > shotById(c.shot).t1;
    });
    if (bad.length) {
      console.log('FAIL: captions that break the hold or cut rule');
      bad.forEach((c) =>
        console.log(`  ${c.id} held ${(c.t1 - c.t0).toFixed(2)}s speech ${TL.voice[c.id].dur}s`)
      );
      process.exit(1);
    }
    console.log(`OK: ${CAPTIONS.length} captions hold >= 1.8 s and >= speech, inside their own shot`);

    // Rule: a caption that wraps must not leave a one-word last line. The
    // first cut of the old film broke cues at 78 characters and produced
    // fragments like "trusted." on a line of its own.
    const probeCanvas = createCanvas(W, H);
    const pctx = probeCanvas.getContext('2d');
    const widows = CAPTIONS.filter((c) => {
      pctx.font = font(600, 40);
      const lines = wrap(pctx, c.text, W - 2 * M - 200);
      return lines.length > 1 && lines[lines.length - 1].split(' ').length < 3;
    });
    if (widows.length) {
      console.log('FAIL: captions that leave a short last line');
      widows.forEach((c) => console.log(`  ${c.id}: ${c.text}`));
      process.exit(1);
    }
    console.log('OK: no caption leaves a short last line');

    // Rule: every terminal string on screen must be a verbatim substring of a
    // real capture file, or of the .cmd file that records the command run.
    const dir = path.join(HERE, 'captures');
    const blobs = fs
      .readdirSync(dir)
      .filter((f) => /\.(txt|cmd)$/.test(f))
      .map((f) => stripAnsi(fs.readFileSync(path.join(dir, f), 'utf8')));
    const terms = new Map();
    for (const e of all) {
      if (!e.term) continue;
      const s = e.s.replace(/…$/, '').trim();
      if (!s) continue;
      terms.set(s, (terms.get(s) || 0) + 1);
    }
    const notFound = [...terms.keys()].filter((s) => !blobs.some((b) => b.includes(s)));
    if (notFound.length) {
      console.log('FAIL: terminal strings not found verbatim in a capture file');
      notFound.forEach((s) => console.log('  ' + JSON.stringify(s)));
      process.exit(1);
    }
    console.log(`OK: all ${terms.size} distinct terminal strings are verbatim from the capture files`);

    // Rule: a terminal card may only carry the text of the capture that shot
    // was cut from. Every string drawn inside a card has to be a substring of
    // that capture or of its .cmd (a row cut with an ellipsis is a substring
    // too), or be in OURS, or be a caption. Checking against the shot's own
    // capture rather than against all of them is the point: "verdict" is a
    // word in check.txt, and it must not pass as a column name in a table cut
    // from template.txt, which never prints it.
    const norm = (s) =>
      s
        .replace(/…$/, '')
        .trim()
        .replace(/\s+/g, ' ');
    const captionTexts = new Set(CAPTIONS.map((c) => norm(c.text)));
    const notFromTool = [];
    let cardStrings = 0;
    for (const [sid, name] of Object.entries(SHOT_CAPTURE)) {
      const src = norm(cap(name).raw) + ' ' + norm(cap(name).cmd);
      const seen = new Set();
      for (const drawn of perShotCard[sid] || []) {
        for (const s of drawn.split('\u0001')) {
          if (seen.has(s)) continue;
          seen.add(s);
          cardStrings++;
          const n = norm(s);
          if (!n || OURS.has(n) || captionTexts.has(n)) continue;
          if (!src.includes(n)) notFromTool.push(`${sid}: ${JSON.stringify(s)}`);
        }
      }
    }
    if (notFromTool.length) {
      console.log('FAIL: text inside a terminal card that the tool did not print');
      notFromTool.forEach((s) => console.log('  ' + s));
      process.exit(1);
    }
    console.log(`OK: all ${cardStrings} strings inside a card come from that shot's capture, or are ours by list`);

    // Rule: terminal text belongs inside its card. The shots that quote a
    // capture on paper — s05's three rows, s06's summary line, the two commands
    // on the close — are the only exceptions. This catches a card that is drawn
    // shorter than the rows it holds.
    const ON_PAPER = new Set(['s05_who', 's06_fail', 's12_close']);
    const outside = [];
    for (const e of all) {
      if (!e.term || e.card) continue;
      const sid = e.sid;
      if (sid && !ON_PAPER.has(sid)) outside.push(`${sid}: ${JSON.stringify(e.s)}`);
    }
    if (outside.length) {
      console.log('FAIL: terminal text drawn outside its card');
      [...new Set(outside)].slice(0, 8).forEach((s) => console.log('  ' + s));
      process.exit(1);
    }
    console.log('OK: no terminal text is drawn outside its card');

    // Rule: a re-colummed table may move a value, never reorder one. On every
    // frame, the tokens drawn as terminal text, in the order they are drawn,
    // must appear in the same order in the capture they came from. This is what
    // keeps a re-colummed table from quietly drifting out of the tool's order.
    const toks = (s) =>
      s
        .replace(/…$/, '')
        .trim()
        .split(/\s+/)
        .filter(Boolean);
    const cmdBlobs = fs
      .readdirSync(dir)
      .filter((f) => /\.cmd$/.test(f))
      .map((f) => fs.readFileSync(path.join(dir, f), 'utf8'));
    const refCache = {};
    const orderBad = [];
    for (const [sid, name] of Object.entries(SHOT_CAPTURE)) {
      const ref = refCache[name] || (refCache[name] = toks(cap(name).raw));
      for (const drawn of perShot[sid] || []) {
        const seq = [];
        for (const s of drawn.split('\u0001')) {
          const t = s.replace(/…$/, '').trim();
          if (!t) continue;
          // the command line is recorded in the .cmd file, not in the output
          if (cmdBlobs.some((b) => b.includes(t))) continue;
          seq.push(...toks(t));
        }
        let i = 0;
        for (const tk of seq) {
          while (i < ref.length && ref[i] !== tk) i++;
          if (i >= ref.length) {
            orderBad.push({ sid, tk, drawn });
            break;
          }
          i++;
        }
      }
    }
    if (orderBad.length) {
      console.log('FAIL: terminal text drawn out of the order the capture has it in');
      orderBad.slice(0, 8).forEach((o) => console.log(`  ${o.sid}: ${JSON.stringify(o.tk)}`));
      process.exit(1);
    }
    console.log('OK: every terminal token is drawn in the capture\'s own order');

    // Rule: the finding the film exists to show is in the film.
    const tplSummary = summaryLine('template');
    if (!/3 of 7 scenarios measured past the line this project draws/.test(tplSummary)) {
      console.log('FAIL: the official template is not 3 of 7 in the capture');
      process.exit(1);
    }
    if (!terms.has(tplSummary)) {
      console.log('FAIL: the 3 of 7 summary line is never drawn');
      process.exit(1);
    }
    console.log('OK: the official template, 3 of 7, is on screen');

    // Rule: no word from the banned list in body copy or in a caption.
    const body = new Set();
    for (const e of all) if (!e.term) body.add(e.s);
    for (const c of CAPTIONS) body.add(c.text);
    const hits = [...body].filter((s) => BANNED.some((b) => s.toLowerCase().includes(b)));
    if (hits.length) {
      console.log('FAIL: banned jargon on screen or in a caption');
      hits.forEach((s) => console.log('  ' + JSON.stringify(s)));
      process.exit(1);
    }
    console.log(`OK: no banned term in ${body.size} distinct body/caption strings`);

    // Rule: no exit code and no version number is drawn as a bare number.
    const leaks = [...terms.keys(), ...body].filter((s) => /\bassay \d+\.\d+/.test(s));
    if (leaks.length) {
      console.log('FAIL: a version number is on screen');
      leaks.forEach((s) => console.log('  ' + JSON.stringify(s)));
      process.exit(1);
    }
    console.log('OK: no version number on screen');
  } else if (args[0] === 'srt') {
    const ts = (x) => {
      const ms = Math.round(x * 1000);
      const p = (v, w = 2) => String(v).padStart(w, '0');
      return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)},${p(ms % 1000, 3)}`;
    };
    const body = CAPTIONS.map((c, i) => `${i + 1}\n${ts(c.t0)} --> ${ts(c.t1)}\n${c.text}\n`).join('\n');
    const f = path.join(HERE, 'subtitles_en.srt');
    fs.writeFileSync(f, body);
    console.log(f);
  }
}
