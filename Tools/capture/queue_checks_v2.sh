#!/bin/bash
# m3_capture check runs on L_World at RJ_RES=1920x1080 (true 16:9 via -ForceRes + r.SetRes), one after another through
# Tools/ue/run_game.sh (lock + memgate). HUD left on (card / fade visible). Usage: queue_checks_v2.sh <prefix> "<scenario> <quit> <shotevery>" ...
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P="$1"; shift
export RJ_RES=1920x1080
for item in "$@"; do
  set -- $item; S="$1"; Q="$2"; E="$3"
  TAG="${P}_${S}"; mkdir -p "$R/Saved/Capture/$TAG"
  "$R/Tools/ue/run_game.sh" "$TAG" render -ForceRes '-ExecCmds=r.SetRes 1920x1080w' -rjmap=/Game/RobotJet/Maps/L_World \
    -rjbot=$S -rjlog=$TAG.csv -rjshots="$R/Saved/Capture/$TAG" -rjshotevery=$E -rjquit=$Q > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 3; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
done
echo QUEUE_DONE
