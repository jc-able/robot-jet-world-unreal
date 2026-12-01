#!/bin/zsh
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
B=("$RJ_ROOT/Tools/memgate_opt.sh" run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup "$RJ_ROOT"/SourceArt/car/p2_retarget/work/rest.blend --python "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify/close_render.py --)
"${B[@]}" A_LandRoll 1.50833 R knee "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify/img/k_roll_R_181.png
"${B[@]}" A_LandRoll 1.51667 R knee "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify/img/k_roll_R_182.png
"${B[@]}" A_LandRoll 0.71667 L knee "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify/img/k_roll_L_086.png
"${B[@]}" A_LandRoll 0.725 L knee "$RJ_ROOT"/Tools/blender/car/p2_retarget/verify/img/k_roll_L_087.png
echo RENDERS_DONE
