"""assay brand film — the score.

Everything here is synthesised from oscillators and noise: no sample library,
no generated-music service, nothing to license. That is deliberate: a hackathon
submission will be asked where its music came from, and the answer is this file.

120 BPM, 4/4, D minor, 28 bars = 56.000 s. Every cut in the film is a bar line,
so the bar is the unit of the edit as well as of the music.

Writes out/music.wav (48 kHz stereo, 16-bit).
"""

import os

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
BPM = 120
BEAT = 60.0 / BPM
BAR = BEAT * 4
DUR = 56.0
N = int(DUR * SR)

rng = np.random.default_rng(20261205)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def db(x):
    return 10 ** (x / 20.0)


def env_exp(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-t / max(decay, 1e-4))


def adsr(n, a, d, s, r):
    t = np.arange(n) / SR
    total = n / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = np.clip((total - t) / max(r, 1e-4), 0, 1)
    return e * rel


# ------------------------------------------------------------------ filters --
def lowpass(x, fc, order=2):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(x.shape[0], 1 / SR)
    H = 1.0 / np.sqrt(1 + (f / fc) ** (2 * order))
    return np.fft.irfft(X * (H[:, None] if x.ndim == 2 else H), n=x.shape[0], axis=0)


def highpass(x, fc, order=2):
    return x - lowpass(x, fc, order)


def bandpass(x, f0, f1, order=2):
    return lowpass(highpass(x, f0, order), f1, order)


# ------------------------------------------------------------------- voices --
def saw(freq, n, detune=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n)
    K = max(1, min(18, int(7000 / freq)))
    for k in range(1, K + 1):
        out += np.sin(2 * np.pi * k * freq * (1 + detune) * t) / k
    return out


def pad_note(m, dur, gain=1.0):
    n = int(dur * SR)
    f = hz(m)
    x = saw(f, n, -0.004) + saw(f, n, 0.004) + 0.6 * np.sin(2 * np.pi * f * 0.5 * np.arange(n) / SR)
    e = adsr(n, 0.35, 1.2, 0.75, 0.5)
    return x * e * gain * 0.16


def pluck(m, dur=0.5, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.05)
    x += 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t / 0.02)
    return x * env_exp(n, 0.002, 0.16) * gain * 0.5


def bell(m, dur=3.0, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    mod = np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t / 0.6) * 2.2
    x = np.sin(2 * np.pi * f * t + mod)
    return x * env_exp(n, 0.003, 1.1) * gain * 0.35


def kick(gain=1.0, long=False):
    n = int((0.5 if long else 0.32) * SR)
    t = np.arange(n) / SR
    f = 46 + 96 * np.exp(-t / 0.028)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / (0.22 if long else 0.13))
    click = rng.standard_normal(n) * np.exp(-t / 0.003) * 0.25
    return (x + click) * gain


def clap(gain=1.0):
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for off in (0.0, 0.011, 0.023):
        i = int(off * SR)
        x[i:] += rng.standard_normal(n - i) * np.exp(-t[: n - i] / 0.012)
    x += rng.standard_normal(n) * np.exp(-t / 0.09) * 0.5
    return bandpass(x, 900, 5200) * gain * 0.5


def hat(gain=1.0, open_=False):
    n = int((0.16 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n) * np.exp(-t / (0.06 if open_ else 0.014))
    return highpass(x, 7000) * gain * 0.35


def bass(m, dur, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * 2 * f * t) + 0.1 * np.sin(2 * np.pi * 3 * f * t)
    return x * adsr(n, 0.006, 0.25, 0.7, 0.06) * gain * 0.5


def boom(gain=1.0):
    """The cut marker: a low thud with a short reversed swell in front of it."""
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = 40 + 60 * np.exp(-t / 0.05)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.3)
    air = bandpass(rng.standard_normal(n), 200, 1800) * np.exp(-t / 0.08) * 0.25
    return (x + air) * gain


def swell(dur=0.5, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = bandpass(rng.standard_normal(n), 600, 6000)
    e = (t / dur) ** 3
    return x * e * gain * 0.3


def tick(gain=1.0):
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 2100 * t) * np.exp(-t / 0.006)
    return x * gain * 0.3


# -------------------------------------------------------------------- score --
# bar index -> chord
CHORDS = {
    'Dm': dict(pad=[50, 57, 60, 65], arp=[62, 69, 72, 74, 77, 74, 72, 69], root=38),
    'Bb': dict(pad=[46, 53, 58, 62], arp=[58, 65, 69, 70, 74, 70, 69, 65], root=34),
    'F': dict(pad=[41, 53, 57, 60, 67], arp=[60, 65, 69, 72, 79, 72, 69, 65], root=41),
    'C': dict(pad=[48, 55, 60, 65], arp=[60, 67, 72, 77, 79, 77, 72, 67], root=36),
}
BARS = (
    ['Dm', 'Bb', 'F', 'C'] * 3 + ['Dm', 'Bb']      # 1-14  the questions
    + ['Dm', 'Bb', 'F', 'C'] * 2                   # 15-22 the labels
    + ['C']                                        # 23   the breath
    + ['Bb', 'C']                                  # 24-25 the sentence
    + ['F', 'F', 'F']                              # 26-28 the logo
)
assert len(BARS) == 28, len(BARS)

# the closing melody, one note per eighth
MELODY = {
    24: [74, 77, 81, 86, 81, 77, 74, 77],
    25: [76, 79, 84, 88, 84, 79, 76, 79],
    26: [77, 81, 84, 89, 84, 81, 77, 81],
    27: [81, 77, 72, 77, 81, 77, 72, 69],
    28: [77, 72, 69, 65, 69, 72, 77, 81],
}

CUTS = [0.0, 4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 28.0, 32.0, 34.0, 36.0, 38.0, 40.0, 44.0, 46.0, 50.0]
WORD_TICKS = []
for t0, t1, n, step in [
    (0.5, 2.5, 5, 0.5), (4.5, 5.75, 6, 0.25), (8.5, 9.5, 3, 0.5), (12.5, 14.0, 7, 0.25),
    (16.5, 18.25, 8, 0.25), (20.5, 21.75, 6, 0.25), (24.5, 25.75, 6, 0.25), (46.5, 48.25, 8, 0.25),
    (28.5, 29.0, 3, 0.25),
]:
    for i in range(n):
        WORD_TICKS.append(t0 + i * step)

dry = np.zeros((N, 2))
wet = np.zeros((N, 2))  # reverb send


def place(buf, sig, at, gain=1.0, pan=0.0):
    i = int(round(at * SR))
    if i >= N or i < 0:
        return
    sig = sig[: N - i]
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    if sig.ndim == 1:
        buf[i:i + len(sig), 0] += sig * gain * l
        buf[i:i + len(sig), 1] += sig * gain * r
    else:
        buf[i:i + len(sig)] += sig * gain


for b, name in enumerate(BARS):
    bar = b + 1
    t0 = b * BAR
    ch = CHORDS[name]
    act1 = bar <= 14
    act2 = 15 <= bar <= 22
    breath = bar == 23
    act3 = bar >= 24

    # pad — always there, it is the film's floor
    pad_gain = db(-13 if act1 else -11 if act2 else -11 if breath else -10)
    for m in ch['pad']:
        note = pad_note(m, BAR + 0.4)
        place(wet, note, t0, pad_gain, pan=(m % 5 - 2) * 0.18)
        place(dry, note, t0, pad_gain * db(-7), pan=(m % 5 - 2) * 0.18)

    # bass
    if act2:
        pat = [0, 0, 12, 0, 0, 12, 0, 7]
        for i, off in enumerate(pat):
            place(dry, bass(ch['root'] + off, BEAT / 2 * 0.95), t0 + i * BEAT / 2, db(-8))
    elif act3 and bar <= 26:
        place(dry, bass(ch['root'], BAR * 0.95), t0, db(-11))
    elif breath:
        place(dry, bass(ch['root'], BAR * 0.95), t0, db(-12))
    else:
        place(dry, bass(ch['root'], BEAT * 1.8), t0, db(-9))

    # drums
    if act1:
        place(dry, kick(), t0, db(-8))
        place(dry, kick(), t0 + 2 * BEAT, db(-13))
        if bar >= 9:
            for i in range(8):
                place(dry, hat(), t0 + i * BEAT / 2, db(-22 if i % 2 else -26), pan=0.25)
    elif act2:
        for i in range(4):
            place(dry, kick(), t0 + i * BEAT, db(-6))
        for i in (1, 3):
            place(dry, clap(), t0 + i * BEAT, db(-9))
            place(wet, clap(), t0 + i * BEAT, db(-16))
        for i in range(8):
            place(dry, hat(open_=(i == 7)), t0 + i * BEAT / 2, db(-17 if i % 2 else -21), pan=0.3)
    elif breath:
        place(dry, kick(1.0, long=True), t0, db(-5))
    elif act3:
        if bar in (24, 25):
            place(dry, kick(), t0, db(-8))
            place(dry, kick(), t0 + 2 * BEAT, db(-12))
            place(dry, clap(), t0 + 3 * BEAT, db(-14))
            place(wet, clap(), t0 + 3 * BEAT, db(-20))
            for i in range(8):
                place(dry, hat(), t0 + i * BEAT / 2, db(-27), pan=0.3)
        elif bar == 26:
            place(dry, kick(1.0, long=True), t0, db(-4))
            place(dry, clap(), t0, db(-10))
            place(wet, clap(), t0, db(-15))
            place(dry, kick(), t0 + 2 * BEAT, db(-10))
            place(dry, clap(), t0 + 3 * BEAT, db(-12))
            for i in range(8):
                place(dry, hat(), t0 + i * BEAT / 2, db(-26), pan=0.3)
        else:
            place(dry, kick(), t0, db(-9))
            place(dry, kick(), t0 + 2 * BEAT, db(-13))
            place(dry, clap(), t0 + 3 * BEAT, db(-15))
            for i in range(8):
                place(dry, hat(), t0 + i * BEAT / 2, db(-28), pan=0.3)

    # plucked line
    if act1:
        for i in (0, 2, 4, 6):
            place(dry, pluck(ch['arp'][i], 0.6), t0 + i * BEAT / 2, db(-12), pan=-0.25)
            place(wet, pluck(ch['arp'][i], 0.6), t0 + i * BEAT / 2, db(-18), pan=0.25)
    elif act2:
        for i in range(8):
            place(dry, pluck(ch['arp'][i], 0.45), t0 + i * BEAT / 2, db(-13), pan=-0.3 if i % 2 else 0.3)
            place(wet, pluck(ch['arp'][i], 0.45), t0 + i * BEAT / 2, db(-19), pan=0.3 if i % 2 else -0.3)
    elif breath:
        place(dry, pluck(72, 1.2), t0, db(-14))
        place(wet, pluck(72, 1.2), t0, db(-18))
    elif act3:
        for i, m in enumerate(MELODY[bar]):
            g = db(-13 if bar == 26 else -14)
            place(dry, pluck(m, 0.7), t0 + i * BEAT / 2, g, pan=-0.2 if i % 2 else 0.2)
            place(wet, pluck(m, 0.7), t0 + i * BEAT / 2, g * db(-5), pan=0.2 if i % 2 else -0.2)

# the logo: a bell on the downbeat of bar 26, and a low octave under it
for m, g in ((65, -15), (72, -17), (77, -19), (81, -21)):
    place(wet, bell(m, 4.5), 50.0, db(g))
    place(dry, bell(m, 4.5), 50.0, db(g - 6))

# every cut gets a thud, and a short swell leading into it
for c in CUTS:
    place(dry, boom(), c, db(-7))
    place(wet, boom(), c, db(-14))
    if c > 0:
        place(dry, swell(0.35), c - 0.35, db(-16))

# the breath bar rises into the ivory
place(dry, swell(2.0), 44.0, db(-10))
place(wet, swell(2.0), 44.0, db(-14))
place(dry, swell(1.0), 49.0, db(-12))

# type ticks: every word that lands on screen
for t in WORD_TICKS:
    place(dry, tick(), t, db(-20), pan=0.0)

# ------------------------------------------------------------------ reverb ---
ir_n = int(2.4 * SR)
t = np.arange(ir_n) / SR
ir = rng.standard_normal((ir_n, 2)) * np.exp(-t / 0.55)[:, None]
ir = lowpass(ir, 5200)
ir[: int(0.012 * SR)] *= 0.0
ir /= np.sqrt((ir ** 2).sum(axis=0)).max()
rev = np.zeros_like(wet)
for c in range(2):
    A = np.fft.rfft(wet[:, c], N + ir_n)
    B = np.fft.rfft(ir[:, c], N + ir_n)
    rev[:, c] = np.fft.irfft(A * B, N + ir_n)[:N]

mix = dry + wet * 0.85 + rev * 0.42

# ------------------------------------------------------------------ master ---
mix = highpass(mix, 28)
mix = lowpass(mix, 15000)
# the last bar fades so the file ends in air, not in a click
fade = np.ones(N)
tail = int(1.6 * SR)
fade[-tail:] = np.linspace(1.0, 0.0, tail) ** 1.6
mix *= fade[:, None]
peak = np.abs(mix).max()
mix = np.tanh(mix / peak * 1.25) / np.tanh(1.25)
mix *= db(-1.0) / np.abs(mix).max()

os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
sf.write(os.path.join(HERE, 'out', 'music.wav'), mix, SR, subtype='PCM_16')
rms = np.sqrt((mix ** 2).mean())
print(f'wrote out/music.wav  {DUR:.3f}s  peak {np.abs(mix).max():.3f}  rms {20 * np.log10(rms):.1f} dBFS')
