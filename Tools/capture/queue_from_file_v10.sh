#!/bin/bash
# v10 check: run queue_takes_v7.sh with one "<tag>|<W|T>|<bot args>" item per line of a list file.
# Usage: queue_from_file_v10.sh <list.txt>
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"
ITEMS=()
while IFS= read -r line; do
  [ -n "$line" ] && ITEMS+=("$line")
done < "$1"
exec "$R/Tools/capture/queue_takes_v7.sh" "${ITEMS[@]}"
