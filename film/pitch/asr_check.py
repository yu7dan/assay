"""Speech-to-text check of every narration line.

A line passes when what the model hears is the script, allowing for the two
things Whisper does to this script that are not audio errors:

- it spells an unusual product name phonetically ("Bittensor" -> "bit tensor",
  "assay" -> "a say");
- it writes small numbers as digits ("One" -> "1").

Each accepted difference is listed in the `asr` field of timeline.json, so the
allowance is explicit rather than a loosened threshold.
"""
import json, os, re, subprocess, sys
import numpy as np
from faster_whisper import WhisperModel

HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.environ.get("FFMPEG", "ffmpeg")
NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
       "six": "6", "seven": "7", "eight": "8", "nine": "9", "zero": "0"}


def load(p):
    raw = subprocess.run([FF, "-v", "error", "-i", p, "-f", "f32le", "-ac", "1",
                          "-ar", "16000", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def norm(s):
    s = re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " "))
    return [NUM.get(w, w) for w in s.split()]


def main():
    tl = json.load(open(os.path.join(HERE, "timeline.json")))
    m = WhisperModel("base.en", device="cpu", compute_type="int8")
    bad = 0
    for vid, v in tl["voice"].items():
        segs, _ = m.transcribe(load(os.path.join(HERE, v["file"])), language="en", beam_size=5)
        heard = " ".join(s.text.strip() for s in segs)
        want = v.get("asr", v["text"])
        ok = norm(want) == norm(heard)
        if not ok:
            bad += 1
        print(("ok   " if ok else "DIFF ") + vid)
        if not ok:
            print("   want:", want)
            print("   got :", heard)
    print("FAIL" if bad else f"all {len(tl['voice'])} lines transcribe back correctly")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
