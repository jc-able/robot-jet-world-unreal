#!/bin/zsh
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
for v in measured a20; do
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need 3 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-expr "import sys; sys.dont_write_bytecode=True" --python car_master.py -- --variant $v > logs/master_$v.log 2>&1
done
python3 clip_rules_car.py measured > logs/rules_measured.txt 2>&1
python3 clip_rules_car.py a20 > logs/rules_a20.txt 2>&1
echo DONE
