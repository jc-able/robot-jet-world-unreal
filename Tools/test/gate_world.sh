#!/bin/bash
# lambo_world gate chain (Lambo finish, world role): rule J (the 58 jet scenarios + golden exact; the -rjchar=jetdef subset exact),
# then the car suite (Tools/test/suite_car.txt: the proxy items on -rjchar=carproxy, the :car / :firstlaunch items on their own
# character) with check_rules_car.py + rules_car.py. Usage: Tools/test/gate_world.sh <prefix>   -> Saved/RJTest/lworld/<prefix>_*.txt
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-wg1}; O=$R/Saved/RJTest/lworld; mkdir -p $O
cd $R
df -h ~ | tail -1 > $O/${P}_disk.txt
Tools/test/run_scenarios.sh ${P}j $(cat Tools/test/suite_jet.txt) > $O/${P}_j.log 2>&1
python3 Tools/test/golden_diff.py ${P}j > $O/${P}_j_golden.txt 2>&1; echo "golden exit $?" >> $O/${P}_j_golden.txt
grep -c "rule [0-9]*: FAIL" Saved/RJTest/${P}j_rules.txt > $O/${P}_j_fails.txt
RJ_EXTRA="-rjchar=jetdef" Tools/test/run_scenarios.sh ${P}d probe_pad:70:T first_minutes:100:W unfold_speed:40:T player_death_respawn:14:T enemy_jet_duel:48:T > $O/${P}_d.log 2>&1
python3 Tools/test/golden_diff.py ${P}d --only probe_pad,first_minutes,unfold_speed,player_death_respawn,enemy_jet_duel > $O/${P}_d_golden.txt 2>&1; echo "golden exit $?" >> $O/${P}_d_golden.txt
echo JET_DONE > $O/${P}.jet
df -h ~ | tail -1 >> $O/${P}_disk.txt
RJ_EXTRA="-rjchar=carproxy" RJ_BASE_RULES=check_rules_car.py RJ_RULES=rules_car.py Tools/test/run_scenarios.sh ${P}c $(cat Tools/test/suite_car.txt) > $O/${P}_c.log 2>&1
grep -c ": FAIL" Saved/RJTest/${P}c_rules_rules_car.txt > $O/${P}_c_fails.txt
grep -c "rule [0-9]*: FAIL" Saved/RJTest/${P}c_rules.txt >> $O/${P}_c_fails.txt
df -h ~ | tail -1 >> $O/${P}_disk.txt
echo GATE_DONE > $O/${P}.done
