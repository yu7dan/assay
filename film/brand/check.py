"""assay brand film — measurements taken from the encoded file.

Nothing here reads the renderer. It decodes the mp4 and measures:

  1. container: size, fps, duration, codecs
  2. black frames (ffmpeg blackdetect)
  3. loudness (ffmpeg ebur128)
  4. cuts: detected from the picture, compared with the 120 BPM grid
  5. the relay: on both sides of every cut, the ring's outer radius and centre
  6. whitespace: how much of each shot is untouched ground

Writes out/CHECKS.md and out/cuts.png (the frame before and after every cut).
"""

import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FFMPEG = os.environ.get('FFMPEG') or 'ffmpeg'
FFPROBE = os.environ.get('FFPROBE') or 'ffprobe'
VIDEO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'assay-brand.mp4')
TL = json.load(open(os.path.join(HERE, 'timeline.json')))
W, H, FPS = TL['width'], TL['height'], TL['fps']
BEAT, BAR = TL['beat'], TL['bar']
RING, RING_END = TL['ring'], TL['ringEndR']

lines = []
fails = []


def say(s=''):
    lines.append(s)
    print(s)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


# ---------------------------------------------------------------- 1. container
p = run([FFPROBE, '-v', 'error', '-show_entries',
         'stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels:format=duration,size',
         '-of', 'json', VIDEO])
info = json.loads(p.stdout)
v = next(s for s in info['streams'] if s['codec_type'] == 'video')
a = next(s for s in info['streams'] if s['codec_type'] == 'audio')
dur = float(v['duration']) if 'duration' in v else float(info['format']['duration'])
say('## 1. Container')
say()
say(f'| item | value |')
say(f'|---|---|')
say(f'| file | `{os.path.relpath(VIDEO, os.path.join(HERE, "..", ".."))}` |')
say(f'| size | {os.path.getsize(VIDEO) / 1e6:.2f} MB |')
say(f'| duration | {dur:.3f} s |')
say(f'| video | {v["codec_name"]} {v["width"]}x{v["height"]} {v["r_frame_rate"]} fps {v["pix_fmt"]} |')
say(f'| audio | {a["codec_name"]} {a["sample_rate"]} Hz {a["channels"]} ch |')
say()
if not (v['width'] == W and v['height'] == H):
    fails.append('resolution')
if v['codec_name'] != 'h264' or a['codec_name'] != 'aac':
    fails.append('codecs')
if not (45 <= dur <= 60):
    fails.append('duration outside 45-60 s')

# ------------------------------------------------------------------ 2. black
p = run([FFMPEG, '-v', 'info', '-i', VIDEO, '-vf', 'blackdetect=d=0.03:pix_th=0.10:pic_th=0.98', '-an', '-f', 'null', '-'])
blacks = [l.split('blackdetect')[-1].strip() for l in p.stderr.splitlines() if 'black_start' in l]
say('## 2. Black frames')
say()
say(f'blackdetect (d=0.03, pix_th=0.10, pic_th=0.98): **{len(blacks)}** intervals' + (f' — {blacks}' if blacks else ''))
say()
if blacks:
    fails.append('black frames')

# --------------------------------------------------------------- 3. loudness
p = run([FFMPEG, '-v', 'info', '-i', VIDEO, '-af', 'ebur128=peak=true', '-vn', '-f', 'null', '-'])
lufs = tp = None
for l in p.stderr.splitlines():
    if l.strip().startswith('I:'):
        lufs = float(l.split('I:')[1].split('LUFS')[0])
    if l.strip().startswith('Peak:'):
        tp = float(l.split('Peak:')[1].split('dBFS')[0])
say('## 3. Loudness')
say()
say(f'integrated **{lufs} LUFS**, true peak **{tp} dBFS**')
say()
if lufs is None or abs(lufs + 14) > 1.0:
    fails.append(f'loudness {lufs} LUFS is not about -14')

# ------------------------------------------------------------- 3b. the beat
raw = subprocess.run([FFMPEG, '-v', 'error', '-i', VIDEO, '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'],
                     capture_output=True).stdout
au = np.frombuffer(raw, np.float32)
X = np.fft.rfft(au)
f = np.fft.rfftfreq(len(au), 1 / 48000)
X[f > 140] = 0
low = np.abs(np.fft.irfft(X, len(au)))
hop = 48  # 1 ms
env = low[: len(low) // hop * hop].reshape(-1, hop).mean(axis=1)
on = np.clip(np.diff(env, prepend=env[0]), 0, None)
n_env = len(on)
beat_ms = int(round(BEAT * 1000))
pulse = np.zeros(n_env)
pulse[::beat_ms] = 1.0
best_lag, best_c = 0, -1.0
for lag in range(-250, 251):
    a = on[max(0, lag):n_env + min(0, lag)]
    b = pulse[max(0, -lag):n_env - max(0, lag)]
    c = float((a * b).sum())
    if c > best_c:
        best_lag, best_c = lag, c
ac = np.correlate(on - on.mean(), on - on.mean(), 'full')[n_env - 1:]
ac /= ac[0]
say('## 3b. The beat in the music')
say()
say(f'low-band onset envelope cross-correlated with a 120 BPM pulse train: the grid it finds is '
    f'offset **{best_lag} ms** from the film\'s grid.')
say(f'autocorrelation of that envelope: {ac[250]:.2f} at 250 ms, **{ac[500]:.2f} at 500 ms (one beat)**, '
    f'{ac[375]:.2f} at 375 ms, **{ac[2000]:.2f} at 2000 ms (one bar)**.')
say()
if abs(best_lag) > 12:
    fails.append(f'the music beat is {best_lag} ms off the grid')
if ac[500] <= ac[250]:
    fails.append('the beat is not the dominant short period of the music')

# --------------------------------------------------------- decode for the rest
raw = subprocess.run([FFMPEG, '-v', 'error', '-i', VIDEO, '-vf', 'scale=320:180', '-pix_fmt', 'rgb24',
                      '-f', 'rawvideo', '-'], capture_output=True).stdout
small = np.frombuffer(raw, np.uint8).reshape(-1, 180, 320, 3).astype(np.float32)
nframes = small.shape[0]
diff = np.abs(np.diff(small, axis=0)).mean(axis=(1, 2, 3))
med = np.median(diff)
thr = max(4.0, med * 6)
cand = [i + 1 for i in range(len(diff)) if diff[i] > thr and diff[i] >= diff[max(0, i - 2):i + 3].max()]
detected = [c / FPS for c in cand]

# --------------------------------------------------------------- 4. cut timing
say('## 4. Cuts against the beat grid')
say()
say(f'cut detection: mean absolute RGB frame difference at 320x180, threshold {thr:.2f} (median {med:.2f})')
say()
say('| cut | detected at (s) | nearest beat (s) | offset (ms) | nearest bar line | offset (ms) |')
say('|---|---|---|---|---|---|')
expected = [s['t0'] for s in TL['shots']]
worst = 0.0
for e in expected:
    if e == 0.0:
        say('| 0.000 | first frame of the film | 0.000 | — | 0.000 | — |')
        continue
    near = min(detected, key=lambda d: abs(d - e)) if detected else None
    if near is None or abs(near - e) > 0.2:
        say(f'| {e:.3f} | **not detected** | {round(e / BEAT) * BEAT:.3f} | — | {round(e / BAR) * BAR:.3f} | — |')
        fails.append(f'cut at {e} not detected')
        continue
    ob = near - round(near / BEAT) * BEAT
    obar = near - round(near / BAR) * BAR
    worst = max(worst, abs(ob))
    say(f'| {e:.3f} | {near:.3f} | {round(near / BEAT) * BEAT:.3f} | {ob * 1000:+.1f} | {round(near / BAR) * BAR:.3f} | {obar * 1000:+.1f} |')
extra = [d for d in detected if all(abs(d - e) > 0.2 for e in expected)]
say()
say(f'worst offset from a beat: **{worst * 1000:.1f} ms** (one frame is {1000 / FPS:.1f} ms)')
say(f'cuts found that are not in the timeline: {len(extra)}' + (f' — {[round(x, 3) for x in extra]}' if extra else ''))
say()
if worst > 1.5 / FPS:
    fails.append(f'a cut is {worst * 1000:.0f} ms off the beat')

# ------------------------------------------------------------------ 5. relay
_wanted = {}
_frames = {}


def want(t):
    n = int(round(t * FPS))
    _wanted[n] = None
    return n


_loaded = [False]


def load_frames():
    """One decode pass for every frame the report needs."""
    if _loaded[0]:
        return
    _loaded[0] = True
    if not _wanted:
        return
    idx = sorted(_wanted)
    expr = '+'.join(f'eq(n\\,{n})' for n in idx)
    raw = subprocess.run([FFMPEG, '-v', 'error', '-i', VIDEO, '-vf', f'select={expr}', '-vsync', '0',
                          '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True).stdout
    arr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.int16)
    assert arr.shape[0] == len(idx), (arr.shape, len(idx))
    for n, a in zip(idx, arr):
        _frames[n] = a


def frame_at(t):
    return _frames[want(t)]


def ring_metrics(img):
    """The outer radius of the ring, and its centre.

    The mask is "differs from this frame's ground by more than 150", so a gold
    ring, a thin cream ring and a ring on ivory all count, while a soft halo
    (about 140 at its brightest) and a fading echo (about 144) do not. The ring
    is then the largest radius whose circle is at least 85% mask: a satellite
    or a second ring only covers part of a circle, so it cannot be mistaken for
    the relay shape.
    """
    patch = np.concatenate([
        img[:80, :80].reshape(-1, 3), img[:80, -80:].reshape(-1, 3),
        img[-80:, :80].reshape(-1, 3), img[-80:, -80:].reshape(-1, 3)])
    gnd = np.median(patch, axis=0)
    dist = np.sqrt(((img - gnd) ** 2).sum(axis=2))
    mask = dist > 150

    ang = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    best, best_cov = None, 0.0
    for R in range(60, 341):
        x = np.clip(np.round(RING['cx'] + ca * R).astype(int), 0, W - 1)
        y = np.clip(np.round(RING['cy'] + sa * R).astype(int), 0, H - 1)
        cov = float(mask[y, x].mean())
        if cov >= 0.85 and R > (best or 0):
            best, best_cov = R, cov
    if best is None:
        return None, 0.0, None
    yy, xx = np.mgrid[0:H, 0:W]
    rad = np.hypot(xx - RING['cx'], yy - RING['cy'])
    sel = (rad > best - 26) & (rad < best + 8) & mask
    if not sel.any():
        return best, best_cov, None
    return best, best_cov, (float(np.median(xx[sel])), float(np.median(yy[sel])))


# register every frame the report needs, then decode them all in one pass
for i, sh in enumerate(TL['shots']):
    if i:
        want(TL['shots'][i - 1]['t1'] - 1.0 / FPS)
        want(sh['t0'] + 1.0 / FPS)
    want(min(sh['t1'] - 1.0 / FPS, sh['t0'] + (sh['t1'] - sh['t0']) * 0.9))
load_frames()

say('## 5. The relay, measured on both sides of every cut')
say()
say('| cut | ring radius before -> after (px) | centre before -> after | verdict |')
say('|---|---|---|---|')
pairs = []
for i, s in enumerate(TL['shots']):
    if i == 0:
        continue
    prev = TL['shots'][i - 1]
    tb, ta = prev['t1'] - 1.0 / FPS, s['t0'] + 1.0 / FPS
    fb, fa = frame_at(tb), frame_at(ta)
    rb, covb, cb = ring_metrics(fb)
    ra, cova, ca = ring_metrics(fa)
    expect_r = RING_END if (s['world'] in ('crucible', 'logo') or prev['world'] == 'breath') else RING['r']
    okr = rb is not None and ra is not None and abs(rb - ra) <= 3
    okc = bool(cb and ca and abs(cb[0] - ca[0]) <= 30 and abs(cb[1] - ca[1]) <= 30)
    verdict = 'same shape, same place' if (okr and okc) else 'CHECK'
    if not (okr and okc):
        fails.append(f'relay break at {s["id"]}')
    say(f'| {prev["id"]} -> {s["id"]} | {rb} -> {ra} (expected {expect_r}) | '
        f'{None if not cb else (round(cb[0]), round(cb[1]))} -> {None if not ca else (round(ca[0]), round(ca[1]))} | {verdict} |')
    pairs.append((prev['id'], s['id'], fb, fa))
say()

# contact sheet of every cut, before over after
import struct
import zlib


def write_png(path, arr):
    h, w, _ = arr.shape
    raw = b''.join(b'\x00' + arr[y].tobytes() for y in range(h))
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
    open(path, 'wb').write(png)


if pairs:
    tw, th = 480, 270
    rows = []
    for _, _, fb, fa in pairs:
        pair = np.concatenate([fb, fa], axis=1).astype(np.uint8)
        rows.append(pair[::4, ::4])
    write_png(os.path.join(HERE, 'out', 'cuts.png'), np.concatenate(rows, axis=0))
    say(f'frame pairs written to `out/cuts.png` ({len(pairs)} cuts, before | after)')
    say()

# ------------------------------------------------------------- 6. whitespace
say('## 6. Whitespace and rhythm')
say()
say('| shot | words | reveal (s) | hold after last word (s) | ground untouched |')
say('|---|---|---|---|---|')
for s in TL['shots']:
    img = frame_at(min(s['t1'] - 1.0 / FPS, s['t0'] + (s['t1'] - s['t0']) * 0.9))
    # untouched = pixels that are neither warm-bright nor text-bright nor dark-ring
    r, g, b = img[..., 0].astype(int), img[..., 1].astype(int), img[..., 2].astype(int)
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b)
    edge = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1])) + np.abs(np.diff(lum, axis=0, prepend=lum[:1]))
    touched = (edge > 16)
    # dilate a little so halos and type count as touched
    k = 15
    pad = np.pad(touched, k, mode='edge')
    dil = np.zeros_like(touched)
    for dy in range(0, 2 * k + 1, 3):
        for dx in range(0, 2 * k + 1, 3):
            dil |= pad[dy:dy + H, dx:dx + W]
    untouched = 1.0 - dil.mean()
    n = len(s['words'].split()) if s['words'] else 0
    rev = f'{s["reveal"][0]:.2f}–{s["reveal"][-1]:.2f}' if s['reveal'] else '—'
    hold = f'{s["t1"] - s["reveal"][-1]:.2f}' if s['reveal'] else '—'
    say(f'| {s["id"]} | {n if n else "—"} | {rev} | {hold} | {untouched * 100:.0f}% |')
say()

say('## Result')
say()
say('all measurements inside the brief' if not fails else 'FAILURES: ' + '; '.join(fails))
open(os.path.join(HERE, 'out', 'CHECKS.md'), 'w').write('\n'.join(lines) + '\n')
sys.exit(1 if fails else 0)
