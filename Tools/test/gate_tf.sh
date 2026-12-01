#!/bin/bash
# Lambo finish (transforms role) gate: rule J (the 58 jet scenarios + golden exact; the -rjchar=jetdef subset exact), then the WHOLE car
# suite (Tools/test/suite_car.txt: the proxy items on -rjchar=carproxy, the :car / :firstlaunch items on their own character, the
# transforms' items included) with check_rules_car.py + rules_car.py. Usage: Tools/test/gate_tf.sh <prefix> [jet|car|all]
#   -> Saved/RJTest/ltrans/<prefix>_*.txt (a .jet / .done marker when each part ends)
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-tg1}; W=${2:-all}; O=$R/Saved/RJTest/ltrans; mkdir -p $O
cd $R
df -h ~ | tail -1 > $O/${P}_disk.txt
if [ "$W" != "car" ]; then
  Tools/test/run_scenarios.sh ${P}j $(cat Tools/test/suite_jet.txt) > $O/${P}_j.log 2>&1
  python3 Tools/test/golden_diff.py ${P}j > $O/${P}_j_golden.txt 2>&1; echo "golden exit $?" >> $O/${P}_j_golden.txt
  grep -c "rule [0-9]*: FAIL" Saved/RJTest/${P}j_rules.txt > $O/${P}_j_fails.txt
  RJ_EXTRA="-rjchar=jetdef" Tools/test/run_scenarios.sh ${P}d probe_pad:70:T first_minutes:100:W unfold_speed:40:T player_death_respawn:14:T enemy_jet_duel:48:T > $O/${P}_d.log 2>&1
  python3 Tools/test/golden_diff.py ${P}d --only probe_pad,first_minutes,unfold_speed,player_death_respawn,enemy_jet_duel > $O/${P}_d_golden.txt 2>&1; echo "golden exit $?" >> $O/${P}_d_golden.txt
  echo JET_DONE > $O/${P}.jet
  df -h ~ | tail -1 >> $O/${P}_disk.txt
fi
if [ "$W" != "jet" ]; then
  RJ_EXTRA="-rjchar=carproxy" RJ_BASE_RULES=check_rules_car.py RJ_RULES=rules_car.py Tools/test/run_scenarios.sh ${P}c $(cat Tools/test/suite_car.txt) > $O/${P}_c.log 2>&1
  grep -c ": FAIL" Saved/RJTest/${P}c_rules_rules_car.txt > $O/${P}_c_fails.txt
  grep -c "rule [0-9]*: FAIL" Saved/RJTest/${P}c_rules.txt >> $O/${P}_c_fails.txt
  df -h ~ | tail -1 >> $O/${P}_disk.txt
fi
echo GATE_DONE > $O/${P}.done
