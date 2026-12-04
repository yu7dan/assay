"""Two-pass loudness mastering to about -14 LUFS, then mux."""

import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FFMPEG = os.environ.get('FFMPEG') or 'ffmpeg'
VIDEO = os.path.join(HERE, 'out', 'video.mp4')
MUSIC = os.path.join(HERE, 'out', 'music.wav')
OUT = os.path.join(HERE, 'assay-brand.mp4')

TARGET_I, TARGET_TP, TARGET_LRA = -14.0, -1.5, 11.0

p = subprocess.run([FFMPEG, '-v', 'info', '-i', MUSIC, '-af',
                    f'loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:print_format=json',
                    '-f', 'null', '-'], capture_output=True, text=True)
m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', p.stderr, re.S).group(0))
print('measured:', m['input_i'], 'LUFS', m['input_tp'], 'dBTP', m['input_lra'], 'LRA')

af = (f'loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:'
      f'measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:measured_LRA={m["input_lra"]}:'
      f'measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}:linear=true')
subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', VIDEO, '-i', MUSIC, '-map', '0:v', '-map', '1:a',
                '-c:v', 'copy', '-af', af, '-ar', '48000', '-c:a', 'aac', '-b:a', '192k',
                '-movflags', '+faststart', '-shortest', OUT], check=True)
print('wrote', OUT)
