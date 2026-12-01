#!/bin/bash
# Run bot scenarios headless one after another (each through Tools/ue/run_game.sh: lock + memgate), then check the rules.
# Usage: Tools/test/run_scenarios.sh <prefix> [scenario:quit[:map] ...]   (default: the SPEC 8 set on L_Test)
#   map = T (L_Test, default; forced with an ini override since GameDefaultMap is L_World) or W (L_World).
#   forest_run, mountain_pass, slopes and afterburner_unfold default to W.
# Logs: Saved/RJTest/<prefix>_<scenario>.csv ; report: Saved/RJTest/<prefix>_rules.txt
# Extra args for every run: RJ_EXTRA="..." (e.g. RJ_EXTRA="-rjspawn=Forest", RJ_EXTRA="-rjchar=car").
# Extra rule scripts: RJ_RULES="rules_car.py ..." (lambo_phase1b, SPEC_LAMBO 6.2 row 1): each runs after check_rules.py on the
#   same CSVs as `<script> <csv ...> --json <out>` (a bare name = Tools/test/<name>; exit 0 = pass), report
#   Saved/RJTest/<prefix>_rules_<name>.txt/json and a line "rules <name>: <exit>". Unset = today's run, unchanged.
# Lambo finish (world role): RJ_BASE_RULES=check_rules_car.py replaces check_rules.py as the base rules (the jet's rules 1-27 with the
#   car constants on char=car rows, SPEC_LAMBO 4.1; unset = check_rules.py exactly). An item may carry a 4th field, the run's own
#   character, replacing any -rjchar of RJ_EXTRA: car | carproxy | jet | firstlaunch (= -rjfirstlaunch -rjsettings=<a fresh empty
#   scratch file Saved/RJTest/<tag>_settings.ini>, no -rjchar: SPEC_LAMBO 4.5 car_first_launch). No 4th field = today's run.
# Lambo finish (transforms): a 5th field "render" runs that item as a hidden rendered run (run_game.sh render: the Slate pad path needs
#   a real Slate; no screenshots unless RJ_EXTRA asks), e.g. car_unfold_40:26:T:car:render.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-run}; shift
LIST=${@:-"film:45 street_folds:45 standstill:14 blocked_dash:14 ledge_fold:14 jet_tour:34 unfold_low:40 unfold_high:70 landings:62 turns:26 relatch:30 probe_kb:70 probe_pad:70 water:16 unfold_speed:40 afterburner:30 afterburner_unfold:45"}
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
CSVS=""
for item in $LIST; do
  IFS=: read -r S Q MP XT RM <<< "$item"
  MODE=null; [ "$RM" = "render" ] && MODE=render   # Lambo finish (transforms): a 5th field "render" = a hidden rendered run (the Slate pad
                                                  # scenarios: Slate is not initialised under -nullrhi); no jet suite item has it
  SUF=""; [ -n "$MP" ] && SUF="_$MP"   # P41: an explicit map gets its own tag (film:45:W and film:45:T no longer overwrite each other)
  if [ -z "$MP" ]; then case "$S" in forest_run|mountain_pass|slopes|afterburner_unfold) MP=W;; *) MP=T;; esac; fi
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  TAG="${P}_${S}${SUF}"
  EXTRA="$RJ_EXTRA"
  if [ -n "$XT" ]; then
    TAG="${TAG}_${XT}"   # (its own tag: the same scenario may run on two characters in one suite)
    EXTRA=$(echo "$RJ_EXTRA" | sed -E 's/-rjchar=[^ ]*//g')
    if [ "$XT" = "firstlaunch" ]; then
      : > "$R/Saved/RJTest/${TAG}_settings.ini"
      EXTRA="$EXTRA -rjfirstlaunch -rjsettings=$R/Saved/RJTest/${TAG}_settings.ini"
    else
      EXTRA="$EXTRA -rjchar=$XT"
    fi
  fi
  "$R/Tools/ue/run_game.sh" "$TAG" $MODE "$MAPARG" -rjbot=$S -rjlog=$TAG.csv -rjquit=$Q $EXTRA > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  CSVS="$CSVS $R/Saved/RJTest/$TAG.csv"
done
BASE=${RJ_BASE_RULES:-check_rules.py}
python3 "$R/Tools/test/$BASE" $CSVS --json "$R/Saved/RJTest/${P}_rules.json" > "$R/Saved/RJTest/${P}_rules.txt" 2>&1
echo "rules: $?"
for RS in $RJ_RULES; do
  case "$RS" in /*) ;; *) RS="$R/Tools/test/$RS";; esac
  N=$(basename "$RS" .py)
  python3 "$RS" $CSVS --json "$R/Saved/RJTest/${P}_rules_${N}.json" > "$R/Saved/RJTest/${P}_rules_${N}.txt" 2>&1
  echo "rules $N: $?"
done
echo DONE
