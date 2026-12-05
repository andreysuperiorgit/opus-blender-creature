#!/bin/zsh
# pass 5: scene_v07 build + walk checks + shared-studio renders (still, head close-up, turntable, walk)
cd "$(dirname "$0")/.."
B="blender"; R=scripts/run.sh
S="$PWD/studio"
$R parts_final5 python3 scripts/make_parts.py
PW_TAG=_final5 $R shape_final5 "$B" -b --factory-startup -P scripts/s05_shape.py
PW_TAG=_final5 PW_SAMPLES=24 $R paint_final5 "$B" -b --factory-startup -P scripts/s06_paint.py
$R rig_walk_v07 "$B" -b --factory-startup -P scripts/s03_rig_walk.py -- tmp/paint_final5.blend scene_v07.blend
$R cams_apply_v07 "$B" -b scene_v07.blend -P scripts/s13_cams.py -- apply "$PWD/tmp/cams_v03.json"
PW_STILL_NAME=steps/18_pass5_final.png $R studio_v07_still "$B" -b scene_v07.blend -P scripts/s12_studio.py -- still "$S" 14
PW_HEAD_NAME=pass5.png $R studio_v07_head "$B" -b scene_v07.blend -P scripts/s12_studio.py -- head "$S" 14
find studio/turntable studio/walk -name "*.png" -delete
$R studio_v07_turn "$B" -b scene_v07.blend -P scripts/s12_studio.py -- turn "$S" 14
PW_STUDIO_ONLY30=1 $R studio_v07_walk "$B" -b scene_v07.blend -P scripts/s12_studio.py -- walk "$S" 14
F="ffmpeg"
for n in turntable walk; do $F -y -loglevel error -framerate 30 -i studio/$n/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 16 studio/$n.mp4; done
$F -y -loglevel error -i studio/head/first.png -i studio/head/pass4.png -i studio/head/pass5.png -filter_complex "hstack=3,scale=2880:-1" studio/head/heads_first_pass4_pass5.jpg
echo "$(date '+%F %T') | note | pass 5 done: scene_v07 + studio still/head/turntable/walk" >> build_log.txt
