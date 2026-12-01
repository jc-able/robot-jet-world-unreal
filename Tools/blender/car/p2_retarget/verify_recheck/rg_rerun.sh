#!/bin/zsh
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
cd "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify_recheck
"$RJ_ROOT/Tools/memgate_opt.sh" run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify_recheck/rg_rerun.py -- A_Run A_PunchCross_R A_LandRoll
