#!/bin/bash
# P47-repair: rendered verification runs (real renderer, 1280x720 unless RJ_RES, -FPS=60 -Deterministic, a shot every 0.1 s),
# one after another under the project lock; then check_rules on every render CSV.
# Usage: Tools/test/r47_renders.sh <prefix> "<name>|<T|W>|<bot args>" ...
#   -> Saved/RJTest/<prefix>_<name>.csv (+ shots in the -rjshots folder), report Saved/RJTest/<prefix>_render_rules.txt
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-r47r}; shift
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
CSVS=""
for item in "$@"; do
  IFS='|' read -r N MP ARGS <<< "$item"
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  TAG="${P}_${N}"
  # shellcheck disable=SC2086
  "$R/Tools/ue/run_game.sh" "$TAG" render "$MAPARG" -rjlog=$TAG.csv -rjshots=$TAG -rjshotevery=0.1 -rjnocard $ARGS > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  CSVS="$CSVS $R/Saved/RJTest/$TAG.csv"
done
python3 "$R/Tools/test/check_rules.py" $CSVS --json "$R/Saved/RJTest/${P}_render_rules.json" > "$R/Saved/RJTest/${P}_render_rules.txt" 2>&1
echo "rules: $?"; echo DONE
