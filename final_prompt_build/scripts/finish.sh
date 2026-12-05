#!/bin/zsh
# videos, loop-seam check, contact sheet
set -e
cd "$(dirname "$0")/.."
F="ffmpeg"
for n in walk walk_side; do
  $F -y -loglevel error -framerate 30 -i $n/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 16 -movflags +faststart $n.mp4
done
$F -y -loglevel error -framerate 30 -i turntable/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 16 turntable.mp4
# loop seam: frames 29, 30, 1, 2 extracted from the encoded walk.mp4 (0-based n = 28, 29, 0, 1)
mkdir -p rounds/seam
for pair in "28 0029" "29 0030" "0 0001" "1 0002"; do
  set -- ${=pair}
  $F -y -loglevel error -i walk.mp4 -vf "select=eq(n\,$1),scale=480:480" -frames:v 1 rounds/seam/f$2.png
done
$F -y -loglevel error -i rounds/seam/f0029.png -i rounds/seam/f0030.png -i rounds/seam/f0001.png -i rounds/seam/f0002.png \
  -filter_complex "hstack=4" rounds/loop_seam_29_30_1_2.jpg
# numeric seam check: mean abs pixel difference between consecutive frames (seam 30->31 should be like 29->30)
for p in "0029 0030" "0030 0031" "0031 0032" "0001 0002"; do
  set -- ${=p}
  d=$($F -loglevel info -i walk/$1.png -i walk/$2.png -filter_complex "[0][1]blend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG" -f null - 2>&1 | grep -o "YAVG=[0-9.]*" | head -1)
  echo "frame diff $1->$2: $d"
done
# contact sheet: 12 frames across steps, turntable and walk
T=()
for f in steps/01_blockin_a.png steps/03_blockin_full.png steps/04_merge.png steps/10_pass2_head.png steps/13_pass3_head.png steps/14_pass3_final.png \
         turntable/0001.png turntable/0019.png turntable/0037.png walk/0001.png walk/0009.png walk_side/0005.png; do
  T+=(-i $f)
done
$F -y -loglevel error "${T[@]}" -filter_complex \
 "[0]scale=480:480[a0];[1]scale=480:480[a1];[2]scale=480:480[a2];[3]scale=480:480[a3];[4]scale=480:480[a4];[5]scale=480:480[a5];[6]scale=480:480[a6];[7]scale=480:480[a7];[8]scale=480:480[a8];[9]scale=480:480[a9];[10]scale=480:480[a10];[11]scale=480:480[a11];[a0][a1][a2][a3]hstack=4[r0];[a4][a5][a6][a7]hstack=4[r1];[a8][a9][a10][a11]hstack=4[r2];[r0][r1][r2]vstack=3" \
 -q:v 3 contact_sheet.jpg
ls -la *.mp4 contact_sheet.jpg compare_final.jpg rounds/loop_seam_29_30_1_2.jpg
