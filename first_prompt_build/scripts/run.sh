#!/bin/zsh
# usage: run.sh <stage> <blender args...>   -> appends one line to build_log.txt
D="$(dirname "$0")/.."
BL="blender"
stage=$1; shift
cd "$D"
start=$(date +%H:%M:%S)
"$BL" -b --factory-startup "$@" > "logs/${stage}.log" 2>&1
code=$?
end=$(date +%H:%M:%S)
res=$(grep -E "BUILD DONE|RENDER DONE|Error|Traceback|BODY VERTS|VGROUPS" "logs/${stage}.log" | tr '\n' ' ' | cut -c1-200)
echo "$start -> $end | $stage | Blender -b --factory-startup $* | exit $code | $res" >> build_log.txt
echo "$start -> $end | $stage | exit $code | $res"
