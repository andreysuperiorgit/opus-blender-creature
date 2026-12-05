#!/bin/zsh
# usage: scripts/run.sh <stage-name> <command...>
# appends "start -> end | stage | command | rc | last result line" to build_log.txt,
# full console output goes to logs/<stage>_<HHMMSS>.log
cd "$(dirname "$0")/.."
name=$1; shift
t0=$(date "+%F %T"); log="logs/${name}_$(date +%H%M%S).log"
"$@" > "$log" 2>&1; rc=$?
res=$(grep -E "\[pw|\[rig|\[walk|\[check|\[sdf|slide|Error|Traceback|frame diff" "$log" | tail -1 | cut -c1-160)
cmd=$(echo "$*" | sed 's#blender#blender#; s#$(dirname "$0")/../##g')
echo "$t0 -> $(date "+%T") | $name | $cmd | rc=$rc | $res" >> build_log.txt
grep -E "Error|Traceback" "$log" | head -5
exit $rc
