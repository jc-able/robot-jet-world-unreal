#!/bin/zsh
# run_car_export.sh <tag> [step ...]      steps: snapshot config character clips verify   (default: config character clips verify)
# One command per step; every step reads only the snapshot SourceArt/car/export/<tag>/_input (snapshot step: needs
# MASTER_DIR and CHAIN_DIR) and writes only SourceArt/car/export/<tag>/ + export_tools/configs/car_<tag>.json.
#   zsh run_car_export.sh r8B
#   MASTER_DIR=SourceArt/car/master/fix9X CHAIN_DIR=~/MiamiBlueTransformer/07_chain/car/fix9X \
#     zsh run_car_export.sh r9X snapshot config character clips verify
# Logs: SourceArt/car/export/<tag>/_run/<step>.log ; Blender 5.2 -b --factory-startup under the RAM gate.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -u
TAG=${1:?tag}; shift
STEPS=(${@:-config character clips verify})
HERE=${0:A:h}
OUT="$RJ_ROOT"/SourceArt/car/export/$TAG
IN=$OUT/_input
RUN=$OUT/_run
mkdir -p $RUN
export RJ_CHAR_CONFIG=car_$TAG.json
B=(/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1)
gate() { "$RJ_ROOT/Tools/memgate_opt.sh" run --need $1 -- ${@:2} }
for st in $STEPS; do
  t0=$SECONDS
  case $st in
    snapshot)  zsh $HERE/snapshot_inputs.sh ${MASTER_DIR:?} ${CHAIN_DIR:?} $TAG > $RUN/snapshot.log 2>&1 ;;
    config)    gate 4 $B $IN/car_master_p10.blend --python $HERE/make_car_config.py -- $TAG > $RUN/config.log 2>&1 ;;
    character) gate 12 $B $IN/car_master_p10.blend --python $HERE/export_character_car.py > $RUN/character.log 2>&1 ;;
    clips)     gate 8 $B $IN/car_master_p10.blend --python $HERE/export_clips_car.py > $RUN/clips.log 2>&1 ;;
    verify)    gate 6 $B --python $HERE/verify_clips_car.py > $RUN/verify.log 2>&1 ;;
    *) print "unknown step $st"; exit 2 ;;
  esac
  rc=$?
  print "$st rc=$rc $((SECONDS - t0)) s  ($(grep -hE 'CONFIG|CHARACTER_DONE|CLIPS_DONE|VERIFY_DONE|SNAPSHOT|Error|Traceback' $RUN/$st.log | tail -2 | tr '\n' ' '))"
  (( rc == 0 )) || exit $rc
done
