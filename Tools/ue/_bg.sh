#!/bin/bash
# Internal: run "$@" in the background with a pid + status file.  Usage: _bg.sh <dir> <tag> <cmd...>
D="$1"; TAG="$2"; shift 2; mkdir -p "$D"
( echo "RUNNING $(date +%H:%M:%S)" > "$D/$TAG.status"; "$@" > "$D/$TAG.log" 2>&1; RC=$?; echo "DONE rc=$RC $(date +%H:%M:%S)" > "$D/$TAG.status" ) &
echo $! > "$D/$TAG.pid"
echo "started $TAG pid $(cat "$D/$TAG.pid"); log $D/$TAG.log; status $D/$TAG.status"
