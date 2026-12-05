#!/bin/zsh
# pass 4: scene_v06 build + checks + stills, then the shared-studio renders of v06
cd "$(dirname "$0")/.."
B="blender"; R=scripts/run.sh
$R parts_final4 python3 scripts/make_parts.py
PW_TAG=_final4 $R shape_final4 "$B" -b --factory-startup -P scripts/s05_shape.py
PW_TAG=_final4 PW_SAMPLES=32 $R paint_final4 "$B" -b --factory-startup -P scripts/s06_paint.py
$R rig_walk_v06 "$B" -b --factory-startup -P scripts/s03_rig_walk.py -- tmp/paint_final4.blend scene_v06.blend
$R cams_apply_v06 "$B" -b scene_v06.blend -P scripts/s13_cams.py -- apply "$PWD/tmp/cams_v03.json"
PW_HEAD_OUT=15_pass4_head.png PW_BODY_OUT=skip $R still_15 "$B" -b tmp/paint_final4.blend -P scripts/s14_pass2_stills.py
$R posed_16 "$B" -b scene_v06.blend -P scripts/s07_posed.py -- "$PWD/tmp/16_pass4_final.png" "$PWD/compare_final.jpg" 48
cp tmp/16_pass4_final.png steps/16_pass4_final.png
$R headcmp_final4 "$B" -b tmp/16_pass4_final.blend -P scripts/s11_headcmp.py -- "$PWD/rounds/head_final4.png" "$PWD/rounds/headcmp_final4.jpg" 32
S="$PWD/studio"; mkdir -p "$S"
$R studio_v06_still "$B" -b scene_v06.blend -P scripts/s12_studio.py -- still "$S" 6
$R studio_v06_turn "$B" -b scene_v06.blend -P scripts/s12_studio.py -- turn "$S" 6
PW_STUDIO_ONLY30=1 $R studio_v06_walk "$B" -b scene_v06.blend -P scripts/s12_studio.py -- walk "$S" 6
PW_STUDIO_ONLY30=1 $R studio_v06_walkside "$B" -b scene_v06.blend -P scripts/s12_studio.py -- walk_side "$S" 6
echo "$(date '+%F %T') | note | pass 4 v06 chain done" >> build_log.txt
