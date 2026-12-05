#!/bin/zsh
# one compare round: shape -> paint -> rig -> posed render + compare + head close-up compare.
# usage: scripts/round.sh TAG [samples]; every stage logged via scripts/run.sh
cd "$(dirname "$0")/.."
B="blender"
T=$1; S=${2:-32}
R=scripts/run.sh
$R parts$T python3 scripts/make_parts.py
PW_TAG=$T $R shape$T "$B" -b --factory-startup -P scripts/s05_shape.py
PW_TAG=$T PW_SAMPLES=$S $R paint$T "$B" -b --factory-startup -P scripts/s06_paint.py
PW_NOCHECK=1 $R rig$T "$B" -b --factory-startup -P scripts/s03_rig_walk.py -- tmp/paint$T.blend tmp/rig$T.blend
$R posed$T "$B" -b tmp/rig$T.blend -P scripts/s07_posed.py -- "$PWD/rounds/posed$T.png" "$PWD/rounds/cmp$T.jpg" $S
$R headcmp$T "$B" -b rounds/posed$T.blend -P scripts/s11_headcmp.py -- "$PWD/rounds/head$T.png" "$PWD/rounds/headcmp$T.jpg" 24
tail -6 build_log.txt | cut -c1-230
