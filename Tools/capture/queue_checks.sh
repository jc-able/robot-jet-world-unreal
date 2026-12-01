#!/bin/bash
# m2_capture check runs on L_World, one after another through Tools/ue/run_game.sh (lock + memgate), rendered 1280x720.
# Usage: queue_checks.sh <prefix> "<scenario> <quit> <shotevery> [extra args]" ...
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P="$1"; shift
for item in "$@"; do
  set -- $item; S="$1"; Q="$2"; E="$3"; shift 3
  TAG="${P}_${S}"
  "$R/Tools/ue/run_game.sh" "$TAG" render -rjmap=/Game/RobotJet/Maps/L_World -rjbot=$S -rjlog=$TAG.csv \
    -rjshots="$R/Saved/Capture/chk_$S" -rjshotevery=$E -rjquit=$Q "$@" > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 3; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
done
echo QUEUE_DONE
