#!/bin/bash
# m4_capture check runs on L_World at true 1920x1080 (RJ_RES + -ForceRes + r.SetRes), one after another through
# Tools/ue/run_game.sh (lock + memgate). -rjnocard: control card hidden, speed/height readout + aim circle + spawn fade kept.
# Usage: queue_checks_v3.sh <prefix> "<scenario> <quit> <shotevery>" ...   -> Saved/Capture/<prefix>_<scenario>/, Saved/RJTest/<tag>.csv
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P="$1"; shift
export RJ_RES=1920x1080
for item in "$@"; do
  set -- $item
  S="$1"; Q="$2"; E="$3"
  TAG="${P}_${S}"; mkdir -p "$R/Saved/Capture/$TAG"
  "$R/Tools/ue/run_game.sh" "$TAG" render -ForceRes '-ExecCmds=r.SetRes 1920x1080w' -rjnocard -rjmap=/Game/RobotJet/Maps/L_World \
    -rjbot=$S -rjlog=$TAG.csv -rjshots="$R/Saved/Capture/$TAG" -rjshotevery=$E -rjquit=$Q > /dev/null
  sleep 2
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 3; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
done
echo QUEUE_DONE
