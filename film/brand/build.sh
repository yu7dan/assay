#!/bin/sh
# assay brand film — one command, from timeline to mp4.
#
#   sh build.sh          full build
#   sh build.sh check    the film's own rules only
#
# Needs node 20+ with @napi-rs/canvas, ffmpeg, and python3 with numpy + soundfile.
# Set FFMPEG / FFPROBE if they are not on PATH, NODE_PATH for the canvas module,
# PYTHON for the interpreter.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"

FFMPEG=${FFMPEG:-ffmpeg}
FFPROBE=${FFPROBE:-ffprobe}
PYTHON=${PYTHON:-python3}
export FFMPEG FFPROBE

# 1. the timeline, as data, for the checker
node render.js json > timeline.json

# 2. the film's own rules: grid, one sentence per shot, one number, no overlap,
#    the relay holds on every cut, no frame near black
node render.js check

if [ "$1" = "check" ]; then exit 0; fi

# 3. the score, synthesised
"$PYTHON" music.py

# 4. picture, frame by frame, piped as raw RGBA. Split across cores, then joined
#    without re-encoding: every part starts on a keyframe.
PARTS=${PARTS:-4}
TOTAL=$("$PYTHON" -c "import json;print(round(json.load(open('timeline.json'))['dur']*json.load(open('timeline.json'))['fps']))")
: > out/parts.txt
i=0
while [ "$i" -lt "$PARTS" ]; do
  S=$(( i * TOTAL / PARTS ))
  E=$(( (i + 1) * TOTAL / PARTS ))
  node render.js frames "$S" "$E" | "$FFMPEG" -y -v error \
    -f rawvideo -pix_fmt rgba -s 1920x1080 -r 30 -i - \
    -c:v libx264 -preset medium -crf 19 -pix_fmt yuv420p out/part$i.mp4 &
  echo "file 'part$i.mp4'" >> out/parts.txt
  i=$(( i + 1 ))
done
wait
"$FFMPEG" -y -v error -f concat -safe 0 -i out/parts.txt -c copy -movflags +faststart out/video.mp4

# 5. master to about -14 LUFS and mux
"$PYTHON" master.py

# 6. measure the encoded file
"$PYTHON" check.py assay-brand.mp4
