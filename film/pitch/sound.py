"""assay Short Pitch — voice placement, foley and mix.

No music: the repo rule forbids it. Rhythm is carried by dry print foley on
the timeline's 120 bpm grid, plus a low room tone so the silences are silences
and not digital zero.

Writes out/mix.wav (48 kHz stereo).
"""

import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
TL = json.load(open(os.path.join(HERE, "timeline.json")))
DUR = TL["dur"]
N = int(DUR * SR)
FFMPEG = os.environ.get("FFMPEG") or "ffmpeg"

rng = np.random.default_rng(20261128)


def db(x):
    return 10 ** (x / 20.0)


def place(buf, sig, at, gain=1.0, pan=0.0):
    """Add a mono signal into the stereo buffer at `at` seconds."""
    i = int(at * SR)
    if i >= N or i < 0:
        return
    sig = sig[: N - i]
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    buf[i : i + len(sig), 0] += sig * gain * l
    buf[i : i + len(sig), 1] += sig * gain * r


def env(n, a, d):
    """Linear attack, exponential decay."""
    t = np.arange(n) / SR
    e = np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-t / max(d, 1e-4))
    return e


def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def highpass(x, fc):
    return x - lowpass(x, fc)


# ------------------------------------------------------------------ foley ----
# Dry and close, no reverb: the materials of print.
def clack():
    """Letterpress clack: a short broadband hit with a hard front."""
    n = int(0.09 * SR)
    x = rng.standard_normal(n) * env(n, 0.0005, 0.012)
    x = highpass(x, 900)
    return x / (np.abs(x).max() + 1e-9)


def snap_block():
    """A block snapping onto the grid."""
    n = int(0.11 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.018)
    tick = rng.standard_normal(n) * np.exp(-t / 0.004)
    x = body * 0.8 + highpass(tick, 2000) * 0.5
    return x / (np.abs(x).max() + 1e-9)


def snick():
    """Guillotine snick: a fast, thin metallic cut."""
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n) * env(n, 0.002, 0.03)
    x = highpass(x, 3500)
    ring = np.sin(2 * np.pi * 5200 * t) * np.exp(-t / 0.05) * 0.25
    x = x + ring
    return x / (np.abs(x).max() + 1e-9)


def pen():
    """Ruling pen: a soft, breathy line."""
    n = int(0.32 * SR)
    x = rng.standard_normal(n)
    x = highpass(lowpass(x, 6000), 1800)
    e = np.minimum(np.arange(n) / (0.03 * SR), 1.0) * np.minimum(
        (n - np.arange(n)) / (0.12 * SR), 1.0
    )
    x = x * e
    return x / (np.abs(x).max() + 1e-9)


def thump():
    """Felt thump: a soft, low landing."""
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (90 - 30 * t / 0.22) * t) * np.exp(-t / 0.05)
    x += lowpass(rng.standard_normal(n), 300) * np.exp(-t / 0.03) * 0.3
    return x / (np.abs(x).max() + 1e-9)


def stamp():
    """Rubber stamp: a dull, short, decisive hit."""
    n = int(0.18 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 120 * t) * np.exp(-t / 0.035)
    x += highpass(rng.standard_normal(n), 1200) * np.exp(-t / 0.008) * 0.35
    return x / (np.abs(x).max() + 1e-9)


def paper():
    """Paper slide: a soft, moving bed under a pan."""
    n = int(0.45 * SR)
    x = rng.standard_normal(n)
    x = highpass(lowpass(x, 4200), 700)
    t = np.arange(n) / n
    e = np.sin(np.pi * t) ** 1.5
    x = x * e
    return x / (np.abs(x).max() + 1e-9)


# ------------------------------------------------------------------- voice ----
def load_voice(rel):
    """Decode a voice line to mono float at 48 kHz through ffmpeg."""
    src = os.path.join(HERE, rel)
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", src, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def compress(x, thr_db=-18.0, ratio=3.0, makeup_db=4.0):
    """Feed-forward compressor, then normalise by RMS."""
    envl = np.abs(x)
    a = np.exp(-1.0 / (0.005 * SR))
    for i in range(1, len(envl)):
        envl[i] = max(envl[i], a * envl[i - 1])
    lvl = 20 * np.log10(envl + 1e-9)
    over = np.maximum(lvl - thr_db, 0.0)
    gain = db(-over * (1 - 1 / ratio) + makeup_db)
    y = x * gain
    rms = np.sqrt(np.mean(y**2) + 1e-12)
    return y * (db(-20.0) / rms)


def main():
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    mix = np.zeros((N, 2))

    # room tone: very low, so the two real silences are silences, not zeros
    tone = lowpass(rng.standard_normal(N), 400)
    tone = highpass(tone, 60)
    tone /= np.abs(tone).max() + 1e-9
    mix[:, 0] += tone * db(-52)
    mix[:, 1] += np.roll(tone, 977) * db(-52)

    # voice
    for cue in TL["cues"]:
        v = TL["voice"][cue["voice"]]
        sig = compress(load_voice(v["file"]))
        place(mix, sig, cue["at"], gain=db(4.0))

    # foley, read from the timeline so it can never drift from the picture
    ev = []
    shot = {s["id"]: s for s in TL["shots"]}

    def t0(sid):
        return shot[sid]["t0"]

    for s in TL["shots"]:
        ev.append((s["t0"] + 0.15, "clack", -6.0))
        ev.append((s["t0"] + 0.45, "pen", -14.0))

    # the seven cells arriving
    for i in range(7):
        ev.append((t0("s02_what") + 0.9 + i * (1.7 / 7), "snap", -8.0))

    # the three FAIL rows
    for i in range(3):
        ev.append((t0("s04_who") + 0.5 + i * 1.5, "snick", -7.0))

    # the two big numerals landing
    ev.append((t0("s03_template") + 1.7, "stamp", -6.0))
    ev.append((t0("s05_hardened") + 1.2, "stamp", -6.0))

    # the two real silences: a single felt thump after each
    ev.append((t0("s06_fail") + 0.35, "thump", -8.0))
    ev.append((t0("s11_where") + 0.45, "thump", -8.0))

    # the hard pans between pages
    for sid in ("s07_who_pays", "s08_when", "s09_sell", "s10_cheap"):
        ev.append((t0(sid), "paper", -13.0))

    # the rule being struck in "when it breaks"
    ev.append((t0("s08_when") + 1.4, "snick", -9.0))

    # the logo
    ev.append((t0("s12_logo") + 0.3, "thump", -8.0))

    bank = {
        "clack": clack,
        "snap": snap_block,
        "snick": snick,
        "pen": pen,
        "thump": thump,
        "stamp": stamp,
        "paper": paper,
    }
    for at, name, g in ev:
        place(mix, bank[name](), at, gain=db(g))

    # one-shot limiter, so nothing clips before the master
    peak = np.abs(mix).max()
    if peak > db(-1.0):
        mix *= db(-1.0) / peak

    out = os.path.join(HERE, "out", "mix.wav")
    sf.write(out, mix, SR, subtype="PCM_24")
    print(out, f"{DUR}s", f"peak {20*np.log10(np.abs(mix).max()+1e-9):.1f} dBFS")


if __name__ == "__main__":
    sys.exit(main())
