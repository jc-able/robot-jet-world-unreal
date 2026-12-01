#!/bin/bash
# p40_capture: render takes on L_World at true 1920x1080 (RJ_RES + -ForceRes + r.SetRes), one after another through
# Tools/ue/run_game.sh (project lock + memgate), a shot every 2nd 60 fps frame (30 fps video), -rjnocard.
# Usage: queue_takes_v5.sh "<tag>|<bot args...>" ...   -> Saved/Capture/frames_<tag>/, Saved/RJTest/<tag>.{csv,log,status}
#   e.g. "v5capA_film|-rjbot=film -rjquit=40"
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"
export RJ_RES=1920x1080
for item in "$@"; do
  TAG="${item%%|*}"; ARGS="${item#*|}"
  FR="$R/Saved/Capture/frames_$TAG"; mkdir -p "$FR"
  # shellcheck disable=SC2086
  "$R/Tools/ue/run_game.sh" "$TAG" render -ForceRes '-ExecCmds=r.SetRes 1920x1080w' -rjnocard -rjmap=/Game/RobotJet/Maps/L_World \
    -rjlog=$TAG.csv -rjshots="$FR" -rjshotevery=0.0333333 $ARGS > /dev/null
  sleep 2
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 3; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status") frames $(ls "$FR" | wc -l)"
done
echo QUEUE_DONE
