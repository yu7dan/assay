#!/bin/sh
# assay demo film — one command, from real captures to mp4.
#
#   sh build.sh                  capture, voice, checks, picture, mux, verify
#   SKIP_CAPTURE=1 sh build.sh   reuse the committed captures (no network)
#   SKIP_VOICE=1 sh build.sh     reuse the synthesised narration
#
# Needs: node 20+ with @napi-rs/canvas, ffmpeg, and a python3 with numpy,
# soundfile, edge-tts and faster-whisper. Set FFMPEG / FFPROBE / PYTHON if they
# are not on PATH.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"

FFMPEG=${FFMPEG:-ffmpeg}
FFPROBE=${FFPROBE:-ffprobe}
PYTHON=${PYTHON:-python3}
export FFMPEG FFPROBE

# 1. captures: the terminal output on screen, produced by actually running it
if [ -z "$SKIP_CAPTURE" ]; then
  sh capture.sh
else
  echo "SKIPPED: capture.sh (SKIP_CAPTURE=1) — using the committed captures"
fi

# 2. narration
if [ -z "$SKIP_VOICE" ]; then
  "$PYTHON" voice.py
else
  echo "SKIPPED: voice.py (SKIP_VOICE=1)"
fi

# 3. the timeline, from the measured voice durations
"$PYTHON" make_timeline.py

# 4. narration must transcribe back to the script. Skipped only when
#    faster-whisper is missing, and it says so rather than passing silently.
if "$PYTHON" -c "import faster_whisper" 2>/dev/null; then
  "$PYTHON" asr_check.py
else
  echo "SKIPPED: asr_check.py needs faster-whisper (pip install faster-whisper)"
fi

# 5. rule checks on real frames: caption band, caption holds, verbatim captures,
#    the 3-of-7 finding on screen, no banned jargon, no version number
node render.js check

# 6. sound: voice + print foley, no music
"$PYTHON" sound.py

# 7. picture, frame by frame, piped as raw RGB
node render.js frames | "$FFMPEG" -y -v error \
  -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 24 -i - \
  -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p -movflags +faststart \
  out/video.mp4

# 8. mux and master to -14 LUFS
"$FFMPEG" -y -v error -i out/video.mp4 -i out/mix.wav -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k \
  -movflags +faststart assay-demo.mp4

# 9. subtitles, for a player that wants them beside the burned-in ones
node render.js srt

# 10. verify the file that was actually written
sh verify.sh

echo "wrote $HERE/assay-demo.mp4"
