#!/bin/zsh
# pass 3: stills, compare, tests, full renders, videos + contact sheet (all logged)
cd "$(dirname "$0")/.."
B="blender"; R=scripts/run.sh
PW_HEAD_OUT=13_pass3_head.png PW_BODY_OUT=skip $R still_13 "$B" -b tmp/paint_final3.blend -P scripts/s14_pass2_stills.py
$R posed_14 "$B" -b scene_v05.blend -P scripts/s07_posed.py -- "$PWD/tmp/14_pass3_final.png" "$PWD/compare_final.jpg" 64
cp tmp/14_pass3_final.png steps/14_pass3_final.png
$R headcmp_final3 "$B" -b tmp/14_pass3_final.blend -P scripts/s11_headcmp.py -- "$PWD/rounds/head_final3.png" "$PWD/rounds/headcmp_final3.jpg" 32
$R tests_v05 "$B" -b scene_v05.blend -P scripts/s09_tests.py
find walk walk_side turntable -name "*.png" -delete
$R render_final_v05 "$B" -b scene_v05.blend -P scripts/s10_render.py -- all 32
sed -i '' 's#steps/10_pass2_head.png steps/11_pass2_body.png steps/12_pass2_final.png#steps/10_pass2_head.png steps/13_pass3_head.png steps/14_pass3_final.png#' scripts/finish.sh
$R finish_pass3 zsh scripts/finish.sh
echo "$(date '+%F %T') | note | pass 3 done: scene_v05.blend, all outputs re-rendered" >> build_log.txt
