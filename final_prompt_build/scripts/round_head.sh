#!/bin/zsh
# pass-5 head round: shape -> paint -> rig -> studio head close-up (960) next to the reference head+shoulders crop
cd "$(dirname "$0")/.."
B="blender"; R=scripts/run.sh
F="ffmpeg"
REF="../media/reference.png"
T=$1
$R parts$T python3 scripts/make_parts.py
PW_TAG=$T $R shape$T "$B" -b --factory-startup -P scripts/s05_shape.py
PW_TAG=$T PW_SAMPLES=16 $R paint$T "$B" -b --factory-startup -P scripts/s06_paint.py
PW_NOCHECK=1 $R rig$T "$B" -b --factory-startup -P scripts/s03_rig_walk.py -- tmp/paint$T.blend tmp/rig$T.blend
PW_STUDIO_RES=960 PW_HEAD_NAME=round$T.png $R studiohead$T "$B" -b tmp/rig$T.blend -P scripts/s12_studio.py -- head "$PWD/rounds" 14
$F -y -loglevel error -i "$REF" -i rounds/head/round$T.png -filter_complex "[0]crop=760:760:470:40,scale=960:960[a];[a][1]hstack" rounds/headstudio_cmp$T.jpg
tail -1 build_log.txt | cut -c1-120
