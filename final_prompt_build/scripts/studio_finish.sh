#!/bin/zsh
# shared-studio videos + side-by-side sheet for both builds
cd "$(dirname "$0")/.."
F="ffmpeg"
for D in studio ../pale_walker_first/studio; do
  for n in turntable walk walk_side; do
    [ -f $D/$n/0001.png ] || continue
    $F -y -loglevel error -framerate 30 -i $D/$n/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 16 $D/$n.mp4 && echo "made $D/$n.mp4"
  done
done
$F -y -loglevel error -i studio/steps_final.png -i ../pale_walker_first/studio/steps_final.png -filter_complex "hstack" studio/compare_studio_pass4_vs_first.jpg
$F -y -loglevel error -i studio/turntable/0001.png -i studio/turntable/0019.png -i studio/turntable/0037.png -i studio/walk/0009.png \
  -i ../pale_walker_first/studio/turntable/0001.png -i ../pale_walker_first/studio/turntable/0019.png -i ../pale_walker_first/studio/turntable/0037.png -i ../pale_walker_first/studio/walk/0009.png \
  -filter_complex "[0][1][2][3]hstack=4[a];[4][5][6][7]hstack=4[b];[a][b]vstack,scale=1920:-1" studio/studio_sheet.jpg && echo "made studio sheet"
