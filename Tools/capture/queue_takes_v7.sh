#!/bin/bash
# p44_capture: render takes at true 1920x1080 (RJ_RES + -ForceRes + r.SetRes) one after another through Tools/ue/run_game.sh
# (project lock + memgate), -rjnocard, a shot every 2nd 60 fps frame (30 fps video) unless SHOT_EVERY is set.
# Usage: queue_takes_v7.sh "<tag>|<W|T>|<bot args...>" ...   W = L_World, T = L_Test (ini override, as run_scenarios.sh)
#   -> Saved/Capture/frames_<tag>/, Saved/RJTest/<tag>.{csv,log,status}
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"
export RJ_RES=1920x1080
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
EVERY=${SHOT_EVERY:-0.0333333}
for item in "$@"; do
  TAG="${item%%|*}"; REST="${item#*|}"; MP="${REST%%|*}"; ARGS="${REST#*|}"
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  FR="$R/Saved/Capture/frames_$TAG"; mkdir -p "$FR"
  # shellcheck disable=SC2086
  "$R/Tools/ue/run_game.sh" "$TAG" render -ForceRes '-ExecCmds=r.SetRes 1920x1080w' -rjnocard "$MAPARG" \
    -rjlog=$TAG.csv -rjshots="$FR" -rjshotevery=$EVERY $ARGS > /dev/null
  sleep 2
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 3; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status") frames $(ls "$FR" | wc -l)"
done
echo QUEUE_DONE
