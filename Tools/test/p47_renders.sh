#!/bin/bash
# P47-crash: rendered evidence of the crash matrix (game camera + fixed side camera -rjdbgcam=90,<arm>,-8), one run per scenario.
# Usage: Tools/test/p47_renders.sh <prefix> [scenario:quit ...]   -> Saved/RJTest/<prefix>_<cam>_<scenario>/ shots + csv
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-p47r}; shift
LIST=${@:-"crash_p47_a0:32 crash_p47_a30:32 crash_p47_a60:32 crash_p47_low:10 crash_p47_terrain:9"}
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
for item in $LIST; do
  IFS=: read -r S Q <<< "$item"
  for CAM in game side; do
    TAG="${P}_${CAM}_${S}"; EXTRA=""
    [ "$CAM" = "side" ] && EXTRA="-rjdbgcam=90,4500,-8"
    "$R/Tools/ue/run_game.sh" "$TAG" render "$LTEST" -rjbot=$S -rjlog=$TAG.csv -rjquit=$Q -rjshots=$TAG -rjshotevery=0.1 $EXTRA > /dev/null
    while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
    echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  done
done
echo DONE
