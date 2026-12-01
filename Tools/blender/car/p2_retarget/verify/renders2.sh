#!/bin/zsh
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
V="$RJ_ROOT"/Tools/blender/car/p2_retarget/verify
W="$RJ_ROOT"/SourceArt/car/p2_retarget/work
B=("$RJ_ROOT/Tools/memgate_opt.sh" run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup $W/rest.blend --python $V/close_render.py --)
"${B[@]}" A_PunchCross_R 0.208 R chest $V/img/r_punch_chest_0208.png
"${B[@]}" A_PunchCross_R 0.208 R chest_top $V/img/r_punch_chesttop_0208.png
"${B[@]}" A_PunchCross_R 0.208 R chest $V/img/r_punch_chest_0208_tex.png textured
echo RENDERS_DONE
