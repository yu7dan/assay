#!/usr/bin/env python
"""Synthesise the score for the assay brand film.

Every sound here is built from oscillators and filtered noise inside this
file. There is no sample, no loop pack and no third-party recording, so there
is nothing to license and nothing to clear for the hackathon submission.

The only inputs are the film's own timeline, restated here in frames so the
score can be regenerated without Node:

    30 fps, 120 BPM -> a beat is 15 frames and a bar is 60 frames
    1080 frames = 18 bars = 36 s
    the seven cells land on the floor at frames 26, 35, ... 80
    the seven cells are fed to the furnace at frames 344, 359, ... 434
    the flare and the cut at frame 480, the beam crossing 484-536
    the lower third (the one number) lands at frame 540
    the two proof cards at frames 720 and 780
    the lockup starts at frame 840

Usage:  python tools/make_score.py [--out public/audio/score.wav]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import wave

import numpy as np
from scipy import signal
from scipy.ndimage import minimum_filter1d

SR = 48000
FPS = 30
TOTAL_FRAMES = 1080
TOTAL = TOTAL_FRAMES / FPS
N = int(round(TOTAL * SR))

BEAT = 0.5
BAR = 2.0
BARS = 18

TARGET_LUFS = -14.0
CEILING = 0.84  # about -1.5 dBFS, so the true peak stays under -1 dBTP

rng = np.random.default_rng(20261205)


def f2t(frame: float) -> float:
    return frame / FPS


def midi(note: float) -> float:
    return 440.0 * 2.0 ** ((note - 69) / 12.0)


def place(buf: np.ndarray, sig: np.ndarray, t: float, gain: float = 1.0, pan: float = 0.0) -> None:
    """Mix a mono signal into the stereo buffer at time t, in seconds."""
    start = int(round(t * SR))
    if start >= N:
        return
    if start < 0:
        sig = sig[-start:]
        start = 0
    length = min(len(sig), N - start)
    if length <= 0:
        return
    angle = (pan + 1.0) * np.pi / 4.0
    buf[start : start + length, 0] += sig[:length] * gain * np.cos(angle)
    buf[start : start + length, 1] += sig[:length] * gain * np.sin(angle)


def band_noise(length: int, low: float, high: float, order: int = 2) -> np.ndarray:
    high = min(high, SR * 0.45)
    x = rng.standard_normal(length)
    b, a = signal.butter(order, [low / (SR / 2), high / (SR / 2)], "band")
    return signal.lfilter(b, a, x)


def lowpass(x: np.ndarray, cutoff: float, order: int = 2) -> np.ndarray:
    b, a = signal.butter(order, cutoff / (SR / 2), "low")
    return signal.lfilter(b, a, x, axis=0)


def tail_fade(x: np.ndarray, seconds: float = 0.01) -> np.ndarray:
    n = len(x)
    ramp = np.minimum(1.0, (n - np.arange(n)) / (seconds * SR))
    return x * ramp


# --------------------------------------------------------------------------
# instruments
# --------------------------------------------------------------------------


def kick(dur: float = 0.46, f_hi: float = 158.0, f_lo: float = 44.0, tau: float = 0.17) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    freq = f_lo + (f_hi - f_lo) * np.exp(-t / 0.028)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-t / tau)
    click = lowpass(rng.standard_normal(n) * np.exp(-t / 0.0035), 3600) * 0.35
    return tail_fade(np.tanh(1.8 * (body + click)))


def hat(open_: bool = False) -> np.ndarray:
    dur = 0.34 if open_ else 0.09
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-t / (0.09 if open_ else 0.02))
    return tail_fade(band_noise(n, 6800, 15000) * env, 0.004)


def snare(dur: float = 0.3) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = band_noise(n, 1300, 9000) * np.exp(-t / 0.075)
    tone = np.sin(2 * np.pi * 186 * t) * np.exp(-t / 0.045)
    tone += 0.5 * np.sin(2 * np.pi * 331 * t) * np.exp(-t / 0.03)
    return tail_fade(np.tanh(1.4 * (0.9 * noise + 0.55 * tone)))


def bass_note(note: float, dur: float, cutoff: float = 430.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    freq = midi(note)
    x = np.zeros(n)
    for k in range(1, 9):
        if k * freq > 6000:
            break
        x += np.sin(2 * np.pi * k * freq * t) / k
    x = lowpass(x, cutoff)
    env = np.minimum(1.0, t / 0.006) * np.exp(-t / (dur * 0.9))
    return tail_fade(np.tanh(1.5 * x * env))


def pad_chord(notes, dur: float, cutoff: float = 1500.0, attack: float = 0.35, release: float = 0.6) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for note in notes:
        freq = midi(note)
        for detune in (-0.08, 0.0, 0.08):
            f = freq * 2.0 ** (detune / 12.0)
            for k in range(1, 7):
                if k * f > 7000:
                    break
                out += np.sin(2 * np.pi * k * f * t + rng.uniform(0, 2 * np.pi)) / k
    out = lowpass(out, cutoff)
    env = np.clip(np.minimum(t / attack, (dur - t) / release), 0.0, 1.0)
    return out * env / (len(notes) * 3.0)


def pluck(note: float, dur: float = 0.34, tau: float = 0.09, cutoff: float = 3400.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    freq = midi(note)
    x = np.zeros(n)
    for k in range(1, 11):
        if k * freq > 9000:
            break
        x += np.sin(2 * np.pi * k * freq * t) / k * np.exp(-t * k * 6.0)
    x = lowpass(x, cutoff)
    env = np.minimum(1.0, t / 0.003) * np.exp(-t / tau)
    return tail_fade(x * env)


def whoosh(dur: float = 0.62, peak: float = 0.55, low: float = 260.0, high: float = 7000.0) -> np.ndarray:
    """Noise that sweeps up through three bands and back down in level."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    out = np.zeros(n)
    bands = [(low, low * 3.0), (low * 3.0, low * 9.0), (low * 9.0, high)]
    for i, (a, b) in enumerate(bands):
        centre = (i + 0.5) / len(bands)
        out += band_noise(n, a, b) * np.exp(-(((u - centre) / 0.28) ** 2))
    env = np.where(u < peak, (u / peak) ** 2.0, ((1.0 - u) / (1.0 - peak)) ** 1.5)
    return out * env


def riser(dur: float = 2.0, low: float = 200.0, high: float = 9000.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    out = np.zeros(n)
    bands = [(low, low * 2.5), (low * 2.5, low * 6.0), (low * 6.0, low * 14.0), (low * 14.0, high)]
    for i, (a, b) in enumerate(bands):
        centre = (i + 0.5) / len(bands)
        out += band_noise(n, a, b) * np.exp(-(((u - centre) / 0.22) ** 2))
    return out * u ** 1.8


def impact(dur: float = 2.6) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    sub = np.sin(2 * np.pi * (38 + 60 * np.exp(-t / 0.06)) * t) * np.exp(-t / 0.6)
    boom = np.sin(2 * np.pi * (56 + 92 * np.exp(-t / 0.05)) * t) * np.exp(-t / 0.22)
    noise = band_noise(n, 200, 9000) * np.exp(-t / 0.18)
    return tail_fade(np.tanh(1.5 * (0.9 * sub + 0.7 * boom + 0.5 * noise)), 0.05)


def ping_pong(x: np.ndarray, time: float = 0.375, feedback: float = 0.4, mix: float = 0.3, repeats: int = 5) -> np.ndarray:
    """A dotted-eighth delay that swaps sides on every repeat."""
    delay = int(time * SR)
    out = x.copy()
    tap = x.copy()
    for _ in range(repeats):
        tap = np.vstack([np.zeros((delay, 2)), tap[:-delay]])
        tap = tap[:, ::-1] * feedback
        out += tap * mix
    return out


def room(x: np.ndarray, decay: float = 1.7, mix: float = 0.17) -> np.ndarray:
    """A synthetic room: exponentially decaying filtered noise as the impulse."""
    n = int(decay * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-t / (decay / 5.0))[:, None]
    ir = lowpass(ir, 6000)
    ir[: int(0.012 * SR)] = 0.0
    ir /= np.sqrt((ir ** 2).sum(axis=0)).max()
    wet = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[:N] for c in (0, 1)], axis=1)
    return x * (1.0 - mix) + wet * mix


# --------------------------------------------------------------------------
# arrangement
# --------------------------------------------------------------------------

CHORD = {
    "Am": dict(bass=45, pad=[57, 60, 64, 69], arp=[57, 60, 64, 69, 72, 76]),
    "F": dict(bass=41, pad=[53, 57, 60, 65], arp=[53, 57, 60, 65, 69, 72]),
    "C": dict(bass=48, pad=[55, 60, 64, 67], arp=[55, 60, 64, 67, 72, 76]),
    "G": dict(bass=43, pad=[55, 59, 62, 67], arp=[55, 59, 62, 67, 71, 74]),
}

# 18 bars. Three and a half turns of the loop, then the tonic under the lockup.
PROGRESSION = ["Am", "F", "C", "G"] * 3 + ["Am", "F", "C", "C", "C", "C"]
assert len(PROGRESSION) == BARS

ARP_SHAPE = [0, 1, 2, 3, 4, 5, 4, 3, 2, 3, 4, 5, 4, 3, 2, 1]

# The picture's own cue points, in frames.
DROPS = [26 + 9 * i for i in range(7)]
FEEDS = [344 + 15 * i for i in range(7)]
FLARE = 480
BEAM = (484, 536)
NUMBER = 540
BAND_OUT = 660
CARDS = (720, 780)
LOCKUP = 840


def thud(dur: float = 0.22, freq: float = 92.0) -> np.ndarray:
    """A soft, short landing: a cell hitting the floor."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (freq + 40 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.055)
    tick = lowpass(rng.standard_normal(n) * np.exp(-t / 0.004), 2500) * 0.25
    return tail_fade(np.tanh(1.3 * (body + tick)))


def sweep(dur: float, f_from: float, f_to: float) -> np.ndarray:
    """A rising tone: the beam crossing the row."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    freq = f_from * (f_to / f_from) ** (u ** 1.4)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    tone = np.sin(phase) + 0.35 * np.sin(2 * phase)
    env = np.sin(np.pi * np.clip(u, 0, 1)) ** 0.8
    return tone * env


def build() -> np.ndarray:
    dry = np.zeros((N, 2))  # drums and bass: no reverb, they carry the low end
    wet = np.zeros((N, 2))  # pad, arp, transitions: these get the room

    k = kick()
    s = snare()
    h_closed = hat(False)
    h_open = hat(True)

    for bar in range(BARS):
        t0 = bar * BAR
        chord = CHORD[PROGRESSION[bar]]
        last = bar >= 14

        # ---- pad: one chord per bar, then one long tonic chord --------------
        if not last:
            place(wet, pad_chord(chord["pad"], BAR + 0.5), t0, 0.5)
        elif bar == 14:
            place(
                wet,
                pad_chord(CHORD["C"]["pad"], 8.0, cutoff=1800.0, attack=0.05, release=3.2),
                t0,
                0.6,
            )

        # ---- arp -------------------------------------------------------------
        if bar < 2:
            steps, gain, notes = 4, 0.3, chord["arp"][:4]
        elif bar < 4:
            steps, gain, notes = 8, 0.36, chord["arp"][:4] + chord["arp"][1:5]
        elif bar < 14:
            steps, gain, notes = 16, 0.4, [chord["arp"][i] for i in ARP_SHAPE]
            if bar in (8, 9, 10):
                gain = 0.26  # leave room for the beam and the number
        elif bar < 17:
            steps, gain, notes = 8, 0.34 - 0.1 * (bar - 14), chord["arp"][:4] + chord["arp"][1:5]
        else:
            steps, gain, notes = 0, 0.0, []
        for i in range(steps):
            place(
                wet,
                pluck(notes[i % len(notes)] + (12 if bar >= 4 and i % 4 == 3 else 0)),
                t0 + i * BAR / steps,
                gain,
                pan=0.35 * np.sin(i * 1.7),
            )

        # ---- drums -----------------------------------------------------------
        if 2 <= bar <= 7:
            for b in range(4) if bar < 7 else (0, 1, 2):
                place(dry, k, t0 + b * BEAT, 0.95)
        elif bar in (9, 10):
            place(dry, k, t0, 1.0)
            if bar == 10:
                place(dry, k, t0 + 2 * BEAT, 0.85)
        elif 11 <= bar <= 13:
            for b in range(4):
                place(dry, k, t0 + b * BEAT, 0.95)

        if 2 <= bar <= 13:
            sparse = bar in (8, 9, 10)
            for i in range(8):
                if sparse and i % 2 == 1:
                    continue
                accent = 0.2 if i % 2 == 0 else 0.3
                if bar >= 4 and i % 4 == 3 and not sparse:
                    place(dry, h_open, t0 + i * BEAT / 2, 0.2, pan=0.2)
                else:
                    place(dry, h_closed, t0 + i * BEAT / 2, accent, pan=-0.2)
            if bar >= 5 and not sparse:
                for i in range(16):
                    if i % 2 == 1:
                        place(dry, h_closed, t0 + i * BEAT / 4, 0.11, pan=0.3)

        if 4 <= bar <= 7 or 11 <= bar <= 13:
            for b in (1, 3):
                place(dry, s, t0 + b * BEAT, 0.5)
        if bar in (9, 10):
            place(dry, s, t0 + 2 * BEAT, 0.55)
        if bar == 7:
            # the build into the flare: sixteenths, crescendo
            for i in range(8):
                place(dry, s, t0 + 2 * BEAT + i * BEAT / 8, 0.28 + 0.06 * i)
        if bar == 13:
            for i in range(8):
                place(dry, s, t0 + 2 * BEAT + i * BEAT / 8, 0.3 + 0.06 * i)

        # ---- bass ------------------------------------------------------------
        if 2 <= bar <= 7 or 11 <= bar <= 13:
            for i in range(8):
                note = chord["bass"] + (12 if i == 7 else 0)
                place(dry, bass_note(note, BEAT / 2 * 0.92), t0 + i * BEAT / 2, 0.5)
        elif bar in (9, 10):
            place(dry, bass_note(chord["bass"], 1.9, cutoff=360.0), t0, 0.5)
        elif bar == 14:
            place(dry, bass_note(CHORD["C"]["bass"], 4.0, cutoff=300.0), t0, 0.45)

    # ---- the picture's own cues ---------------------------------------------
    # the seven cells land on the floor
    for i, frame in enumerate(DROPS):
        place(dry, thud(freq=84.0 + 5 * i), f2t(frame), 0.42, pan=-0.5 + i / 6.0)
    # the seven cells go into the fire: a low roar each, and a rising pitch
    for i, frame in enumerate(FEEDS):
        place(wet, whoosh(0.5, peak=0.35, low=180.0, high=3600.0), f2t(frame) - 0.12, 0.34)
        place(dry, thud(0.26, freq=64.0), f2t(frame), 0.5)
        place(wet, pluck(57 + 2 * i, dur=0.4, tau=0.12, cutoff=2600.0), f2t(frame), 0.22)

    place(wet, riser(2.0), f2t(FLARE - 60), 0.36)
    place(dry, impact(2.2), f2t(FLARE), 0.8)
    place(wet, sweep(f2t(BEAM[1] - BEAM[0]), 420.0, 1500.0), f2t(BEAM[0]), 0.2, pan=0.0)

    place(dry, impact(2.6), f2t(NUMBER), 0.95)
    place(wet, whoosh(0.5, peak=0.4, low=400.0, high=4000.0), f2t(BAND_OUT) - 0.1, 0.2)

    for frame in CARDS:
        place(wet, whoosh(0.6, peak=0.5), f2t(frame) - 0.3, 0.5)
    place(wet, riser(2.0, low=240.0), f2t(LOCKUP - 60), 0.4)
    place(dry, impact(3.0), f2t(LOCKUP), 1.0)

    mix = dry + ping_pong(wet) * 0.9 + room(wet) * 0.1
    # the tail: the last bar fades so the file ends in silence, not in a cut
    fade = np.clip((TOTAL - np.arange(N) / SR) / 1.6, 0.0, 1.0)[:, None]
    return mix * fade


# --------------------------------------------------------------------------
# mastering and output
# --------------------------------------------------------------------------


def limiter(x: np.ndarray, ceiling: float = CEILING, lookahead: float = 0.005, release: float = 0.09) -> np.ndarray:
    peak = np.max(np.abs(x), axis=1)
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    window = int(lookahead * SR) * 2 + 1
    gain = minimum_filter1d(need, size=window, mode="nearest")
    smoothed = np.empty_like(gain)
    coefficient = np.exp(-1.0 / (release * SR))
    previous = 1.0
    for i in range(len(gain)):
        target = gain[i]
        previous = target if target < previous else coefficient * previous + (1.0 - coefficient) * target
        smoothed[i] = previous
    return x * smoothed[:, None]


def write_wav(path: str, x: np.ndarray) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    pcm = np.clip(x, -1.0, 1.0)
    pcm = (pcm * 32767.0).round().astype("<i2")
    with wave.open(path, "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(pcm.tobytes())


def measure(path: str, ffmpeg: str) -> tuple[float, float]:
    """Integrated loudness and true peak, read out of ffmpeg's ebur128 filter."""
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    summary = result.stderr[result.stderr.rfind("Summary:") :]
    integrated = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))
    peak = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary).group(1))
    return integrated, peak


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="public/audio/score.wav")
    parser.add_argument(
        "--ffmpeg",
        default="/tmp/pitchtools/node_modules/ffmpeg-static/ffmpeg",
        help="only used to measure loudness; any ffmpeg with ebur128 works",
    )
    args = parser.parse_args()

    mix = build()
    mix = mix / np.max(np.abs(mix)) * 0.5
    mix = limiter(mix)
    write_wav(args.out, mix)
    integrated, peak = measure(args.out, args.ffmpeg)
    print(f"pass 1: {integrated:.2f} LUFS, true peak {peak:.2f} dBFS")

    # Two more passes: a static gain to land on the target, then the limiter
    # again. The limiter eats a little loudness, so the gain is nudged up.
    for attempt in range(3):
        if abs(integrated - TARGET_LUFS) <= 0.15:
            break
        gain = 10.0 ** ((TARGET_LUFS - integrated) / 20.0)
        mix = limiter(mix * gain)
        write_wav(args.out, mix)
        integrated, peak = measure(args.out, args.ffmpeg)
        print(f"pass {attempt + 2}: {integrated:.2f} LUFS, true peak {peak:.2f} dBFS")

    print(f"wrote {args.out} ({N / SR:.2f} s, {SR} Hz stereo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
