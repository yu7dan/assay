"""assay demo film — voice placement, foley and mix.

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

rng = np.random.default_rng(20261205)


def db(x):
    return 10 ** (x / 20.0)


def place(buf, sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= N or i < 0:
        return
    sig = sig[: N - i]
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    buf[i : i + len(sig), 0] += sig * gain * l
    buf[i : i + len(sig), 1] += sig * gain * r


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-t / max(d, 1e-4))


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
def clack():
    n = int(0.09 * SR)
    x = rng.standard_normal(n) * env(n, 0.0005, 0.012)
    x = highpass(x, 900)
    return x / (np.abs(x).max() + 1e-9)


def snap_block():
    n = int(0.11 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.018)
    tick = rng.standard_normal(n) * np.exp(-t / 0.004)
    x = body * 0.8 + highpass(tick, 2000) * 0.5
    return x / (np.abs(x).max() + 1e-9)


def snick():
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n) * env(n, 0.002, 0.03)
    x = highpass(x, 3500)
    x = x + np.sin(2 * np.pi * 5200 * t) * np.exp(-t / 0.05) * 0.25
    return x / (np.abs(x).max() + 1e-9)


def pen():
    n = int(0.32 * SR)
    x = highpass(lowpass(rng.standard_normal(n), 6000), 1800)
    e = np.minimum(np.arange(n) / (0.03 * SR), 1.0) * np.minimum(
        (n - np.arange(n)) / (0.12 * SR), 1.0
    )
    x = x * e
    return x / (np.abs(x).max() + 1e-9)


def thump():
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (90 - 30 * t / 0.22) * t) * np.exp(-t / 0.05)
    x += lowpass(rng.standard_normal(n), 300) * np.exp(-t / 0.03) * 0.3
    return x / (np.abs(x).max() + 1e-9)


def stamp():
    n = int(0.18 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 120 * t) * np.exp(-t / 0.035)
    x += highpass(rng.standard_normal(n), 1200) * np.exp(-t / 0.008) * 0.35
    return x / (np.abs(x).max() + 1e-9)


def paper():
    n = int(0.45 * SR)
    x = highpass(lowpass(rng.standard_normal(n), 4200), 700)
    e = np.sin(np.pi * np.arange(n) / n) ** 1.5
    x = x * e
    return x / (np.abs(x).max() + 1e-9)


# ------------------------------------------------------------------- voice ----
def load_voice(rel):
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", os.path.join(HERE, rel), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def compress(x, thr_db=-18.0, ratio=3.0, makeup_db=4.0):
    envl = np.abs(x)
    a = np.exp(-1.0 / (0.005 * SR))
    for i in range(1, len(envl)):
        envl[i] = max(envl[i], a * envl[i - 1])
    lvl = 20 * np.log10(envl + 1e-9)
    over = np.maximum(lvl - thr_db, 0.0)
    y = x * db(-over * (1 - 1 / ratio) + makeup_db)
    rms = np.sqrt(np.mean(y**2) + 1e-12)
    return y * (db(-20.0) / rms)


def main():
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    mix = np.zeros((N, 2))

    tone = lowpass(rng.standard_normal(N), 400)
    tone = highpass(tone, 60)
    tone /= np.abs(tone).max() + 1e-9
    mix[:, 0] += tone * db(-52)
    mix[:, 1] += np.roll(tone, 977) * db(-52)

    for cue in TL["cues"]:
        v = TL["voice"][cue["voice"]]
        place(mix, compress(load_voice(v["file"])), cue["at"], gain=db(4.0))

    shot = {s["id"]: s for s in TL["shots"]}
    cues = {}
    for c in TL["cues"]:
        cues.setdefault(c["shot"], []).append(c["at"])

    def t0(sid):
        return shot[sid]["t0"]

    def cue(sid, i):
        return cues[sid][i]

    ev = []
    for s in TL["shots"]:
        ev.append((s["t0"] + 0.15, "clack", -8.0))
        ev.append((s["t0"] + 0.45, "pen", -16.0))

    # 01 — the logo lands
    ev.append((t0("s01_title") + 0.25, "thump", -9.0))
    # 02 — the rule being drawn
    ev.append((t0("s02_rule") + 1.9, "pen", -12.0))
    # 03 — seven rows arrive, then three are named
    for i in range(7):
        ev.append((t0("s03_list") + 0.7 + i * (1.3 / 7), "snap", -11.0))
    for i in (1, 2, 3):
        ev.append((cue("s03_list", i), "snick", -9.0))
    # 04 — seven rows, then the numeral
    for i in range(7):
        ev.append((t0("s04_template") + 0.8 + i * (1.8 / 7), "snap", -11.0))
    ev.append((cue("s04_template", 1), "stamp", -7.0))
    # 05 — one cut per broken row
    for i in range(3):
        ev.append((cue("s05_who", i), "snick", -8.0))
    # 06 — the silence before the sentence, and one landing
    ev.append((t0("s06_fail") + 0.35, "thump", -9.0))
    # 07 — seven rows, then the numeral
    for i in range(7):
        ev.append((t0("s07_hardened") + 0.8 + i * (1.6 / 7), "snap", -11.0))
    ev.append((cue("s07_hardened", 1), "stamp", -7.0))
    # 08 — three cards
    for i in range(3):
        ev.append((t0("s08_gate") + 0.7 + i * 0.55, "snap", -9.0))
    # 09 — the refusal
    ev.append((cue("s09_check", 2), "snick", -8.0))
    ev.append((cue("s09_check", 3), "thump", -10.0))
    # 10 — three validator-side rows
    for i in range(3):
        ev.append((t0("s10_consensus") + 1.2 + i * (1.2 / 3), "snap", -11.0))
    # 11 — eight subnets
    for i in range(8):
        ev.append((t0("s11_scan") + 1.1 + i * (1.7 / 8), "snap", -12.0))
    # 12 — the logo, the close
    ev.append((t0("s12_close") + 0.3, "thump", -9.0))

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

    peak = np.abs(mix).max()
    if peak > db(-1.0):
        mix *= db(-1.0) / peak

    out = os.path.join(HERE, "out", "mix.wav")
    sf.write(out, mix, SR, subtype="PCM_24")
    print(out, f"{DUR}s", f"peak {20*np.log10(np.abs(mix).max()+1e-9):.1f} dBFS")


if __name__ == "__main__":
    sys.exit(main())
