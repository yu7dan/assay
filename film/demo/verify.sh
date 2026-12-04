#!/bin/sh
# Verify the file that was written, not the plan that produced it.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
FFMPEG=${FFMPEG:-ffmpeg}
FFPROBE=${FFPROBE:-ffprobe}
F=assay-demo.mp4

echo "--- container"
"$FFPROBE" -v error -show_entries format=duration,size -of default=nw=1 "$F"
"$FFPROBE" -v error -select_streams v:0 -show_entries \
  stream=codec_name,width,height,r_frame_rate,pix_fmt -of default=nw=1 "$F"
"$FFPROBE" -v error -select_streams a:0 -show_entries \
  stream=codec_name,sample_rate,channels -of default=nw=1 "$F"

echo "--- black frames"
if "$FFMPEG" -v info -i "$F" -vf "blackdetect=d=0.04:pix_th=0.10" -an -f null - 2>&1 \
    | grep -q black_start; then
  echo "FAIL: a black frame was detected"
  "$FFMPEG" -v info -i "$F" -vf "blackdetect=d=0.04:pix_th=0.10" -an -f null - 2>&1 \
    | grep black_start
  exit 1
fi
echo "OK: no black frame in the whole file"

echo "--- loudness"
"$FFMPEG" -v info -i "$F" -af "ebur128=peak=true" -vn -f null - 2>&1 \
  | grep -E "^\s+I:|LRA:|Peak:" | tail -3
