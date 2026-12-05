#!/bin/zsh
D="$(dirname "$0")/.."
FF="ffmpeg"
cd "$D"
for s in walk walk_side turntable; do
  "$FF" -y -loglevel error -framerate 30 -i "$s/%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$s.mp4" && echo "$s.mp4 ok"
done
