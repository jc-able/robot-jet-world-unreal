#!/bin/zsh
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
V="$RJ_ROOT"/Tools/blender/car/p2_retarget/verify
W="$RJ_ROOT"/SourceArt/car/p2_retarget/work
B=("$RJ_ROOT/Tools/memgate_opt.sh" run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup $W/rest.blend --python $V/close_render.py --)
"${B[@]}" A_PunchCross_R 0.167 R shoulder $V/img/r_punch_R_0167.png
"${B[@]}" A_PunchCross_R 0.167 R shoulder $V/img/r_punch_R_0167_tex.png textured
"${B[@]}" A_LandRoll 0.25 R shoulder $V/img/r_roll_R_025.png
"${B[@]}" A_Run 0.583 L shoulder $V/img/r_run_L_0583.png
echo RENDERS_DONE
