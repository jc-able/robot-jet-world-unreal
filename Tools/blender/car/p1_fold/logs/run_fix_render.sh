#!/bin/zsh
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
cd "$(dirname "$0")/.."
PD=../../../../SourceArt/car/p1_proxy
rm -rf work/render_fix_measured
"$RJ_ROOT/Tools/memgate_opt.sh" run --need 3 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup $PD/car_master_p1_measured.blend --python-expr "import sys; sys.dont_write_bytecode=True" --python render_review.py -- measured work/render_fix_measured > logs/fix_render_measured.log 2>&1
python3 compose_review.py work/render_fix_measured $PD/review measured > logs/fix_compose_measured.log 2>&1
echo DONE
