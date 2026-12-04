// assay brand film — the single source of truth for cuts, type and sound events.
// Hand-authored: there is no narration to measure, so the grid is the clock.
//
//   120 BPM, 4/4. beat = 0.500 s = 15 frames. bar = 2.000 s = 60 frames.
//   Every cut is a bar line. Word reveals land on the eighth-note grid.

const FPS = 30;
const W = 1920;
const H = 1080;
const BPM = 120;
const BEAT = 60 / BPM; // 0.5
const BAR = BEAT * 4; // 2.0
const EIGHTH = BEAT / 2; // 0.25
const DUR = 56.0; // 28 bars

// The relay shape. Never moves; only the world around it changes.
const RING = { cx: 960, cy: 620, r: 200 };
// The bead rides the ring once per bar, so it is at 12 o'clock on every bar line.
const BEAD_PERIOD = BAR;
const BEAD_R = 7;

// Where the ring lands in the last shot: the mouth of the pixel furnace.
const MOUTH = { sx: 255, sy: 297, sr: 72 }; // in the 512 px source logo
const RING_END_R = 90;
const LOGO_SCALE = RING_END_R / MOUTH.sr; // 1.25

const CLOSING_COMMAND = 'uvx --from assay-bittensor assay run my_mechanism.py';
const WORDMARK = 'assay';

// ---------------------------------------------------------------- shots ------
// world: which drawing routine. words: the sentence, revealed one word at a time.
const shots = [
  { id: 's01_coin', t0: 0.0, t1: 4.0, world: 'coin', act: 1,
    words: 'Who decides who gets paid?' },
  { id: 's02_dial', t0: 4.0, t1: 8.0, world: 'dial', act: 1,
    words: 'A scoring rule, written in code.' },
  { id: 's03_eye', t0: 8.0, t1: 12.0, world: 'eye', act: 1,
    words: 'Who checks it?' },
  { id: 's04_void', t0: 12.0, t1: 16.0, world: 'void', act: 1,
    words: 'Nobody checks it before the miners do.' },
  { id: 's05_copy', t0: 16.0, t1: 20.0, world: 'copy', act: 1,
    words: 'What if copying pays as much as creating?' },
  { id: 's06_eight', t0: 20.0, t1: 24.0, world: 'eight', act: 1,
    words: 'What if one account becomes eight?' },
  { id: 's07_echo', t0: 24.0, t1: 28.0, world: 'echo', act: 1,
    words: "What if yesterday's answer wins again?" },

  { id: 's08_template', t0: 28.0, t1: 32.0, world: 'suite', act: 2, suite: 'template',
    label: 'subnet_template.py', gloss: 'the official Bittensor subnet template',
    number: '3 of 7' },
  { id: 's09_sn34', t0: 32.0, t1: 34.0, world: 'suite', act: 2, suite: 'sn34',
    label: 'sn34_generator_pay.py' },
  { id: 's10_sn22', t0: 34.0, t1: 36.0, world: 'suite', act: 2, suite: 'sn22',
    label: 'sn22_paid_volume.py' },
  { id: 's11_sn44', t0: 36.0, t1: 38.0, world: 'suite', act: 2, suite: 'sn44',
    label: 'sn44_score_vision.py' },
  { id: 's12_hardened', t0: 38.0, t1: 44.0, world: 'suite', act: 2, suite: 'hardened',
    label: 'hardened.py' },
  { id: 's13_breath', t0: 44.0, t1: 46.0, world: 'breath', act: 2 },

  // One continuous take: the ring is the mouth of a crucible, the sentence
  // arrives, and the furnace assembles around that same mouth. The cut into it
  // is at 46.0; the logo lands on the bar line at 50.0 without a cut.
  { id: 's14_ivory', t0: 46.0, t1: 56.0, world: 'crucible', act: 3,
    words: 'Test the scoring rule before the miners do.', fadeOut: 49.5, logoAt: 50.0 },
];

// ------------------------------------------------------------- derived -------
// Word reveal: one word per beat when the sentence is short, one per eighth
// otherwise. Always starts half a beat after the cut, so the cut itself is the
// first thing the eye gets.
function revealTimes(shot) {
  if (!shot.words) return [];
  const words = shot.words.split(' ');
  const step = words.length <= 5 ? BEAT : EIGHTH;
  return words.map((_, i) => shot.t0 + BEAT / 1 + i * step);
}

for (const s of shots) {
  s.reveal = revealTimes(s);
  s.wordList = s.words ? s.words.split(' ') : [];
}

// The suite geometry: the ring plus six satellites on an orbit.
const ORBIT = 280;
const SAT_R = 44;
const SATS = 6;

module.exports = {
  FPS, W, H, BPM, BEAT, BAR, EIGHTH, DUR,
  RING, BEAD_PERIOD, BEAD_R, MOUTH, RING_END_R, LOGO_SCALE,
  CLOSING_COMMAND, WORDMARK,
  shots, ORBIT, SAT_R, SATS,
};
