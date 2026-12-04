#!/bin/sh
# assay Short Pitch — one command, from captures to mp4.
#
#   sh build.sh            full build
#   sh build.sh check      rule checks only
#
# Needs: node 20+, ffmpeg, python3 with numpy + soundfile.
# Set FFMPEG / FFPROBE if they are not on PATH.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"

FFMPEG=${FFMPEG:-ffmpeg}
FFPROBE=${FFPROBE:-ffprobe}
export FFMPEG FFPROBE

# 1. the timeline, from the measured voice durations
python3 make_timeline.py

# 2. rule checks on real frames (caption band, caption holds, verbatim captures)
node render.js check

# 3. sound: voice + print foley, no music
python3 sound.py

# 4. picture, frame by frame, piped as raw RGB
node render.js frames | "$FFMPEG" -y -v error \
  -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 24 -i - \
  -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p -movflags +faststart \
  out/video.mp4

# 5. mux and master to -14 LUFS
"$FFMPEG" -y -v error -i out/video.mp4 -i out/mix.wav -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k \
  -movflags +faststart assay-pitch.mp4

# 6. subtitles, for a player that wants them beside the burned-in ones
node render.js srt

echo "wrote $HERE/assay-pitch.mp4"
