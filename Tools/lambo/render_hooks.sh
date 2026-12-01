#!/bin/bash
# Lambo 2A fix: RJ_FRAMES_HOOK for Tools/lambo/render_car.sh (runs before the frames are deleted): the image framing check on
# every rendered car run, plus the 4.4 wheel-crop check on car_wheel_speeds. Usage: render_hooks.sh <frames dir> <csv> <outdir>
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; D="$1"; C="$2"; O="$3"
python3 "$R/Tools/lambo/frame_edge_check.py" "$D" "$C" "$O"; e=$?
case "$C" in *car_wheel_speeds*) python3 "$R/Tools/lambo/wheel_crop_check.py" "$D" "$C" "$O"; e=$((e + $?));; esac
exit $e
