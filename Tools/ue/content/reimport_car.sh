#!/bin/bash
# reimport_car.sh <tag> [steps] - the car robot's whole re-import for one fold export tag, one command (lambo_moves, PLAN wave 2):
#   loco    Blender: the 26 P12 on-foot clips exported onto <tag>'s skeleton (export_loco_car.py, RJ_CHAR_CONFIG=car_<tag>.json)
#           -> SourceArt/car/export/<tag>/loco/ ; then verify_loco_car.py in a fresh Blender (loco/verify_loco.json)
#   patch   Blender (role midlook): Tools/blender/car/export/patch_mid34_look.py <tag> on <tag>/_input/car_master_p10.blend, then
#           python3 -> <tag>/patched/mid34/T_CarLook34_mid_basecolor.png + _mask.png (stage 34's look for the fold's / unfold's
#           middle; textures only, look_car.py puts them on MI_Car34 + MI_Graphite34);
#           Blender (role carmesh): Tools/blender/car/export/patch_tyres_glass.py <tag> -> <tag>/patched/RJ_Character.fbx (round
#           tyres + car glass) + patch_checks.py (wobble, rigidity, skeleton) -> <tag>/patched/checks_patched.json
#   import  look_car.py's Blender dump + python3 prep for <tag> (SourceArt/car/look/<tag>/: tail lamps, graphite, glass / tyre
#           constants), then Unreal: import_car_robot.py <tag> (fresh skeleton + meshes from patched/ when the patch matches the
#           export + materials + sockets + every clip of <tag>/clips and <tag>/loco), then look_car.py (car material values after
#           every import, incl. MI_CarGlass / MI_CarTyre on the new slots)
#   config  Unreal: make_config_car.py <tag> step car (clip data, DA_GameConfig_Car with every role, DA_Car), then the sound role's
#           set_car_cues.py when it exists (DA_GameConfig_Car.AudioCues = DA_AudioCues_Car, PLAN contract 1)
#   check   clipcheck_prep_car_robot.py + clipcheck_ue_car_robot.py (part bones vs the P12 clips, 0.1 cm)
# steps default: loco,patch,import,config,check (comma list). Every Unreal step goes through Tools/ue/run_py.sh (project lock + memgate)
# and waits for its status file; every Blender step runs -b --factory-startup under memgate. Logs: Saved/PyLogs/reimport_<tag>_*.
# The jet is never touched (every write lands in /Game/RobotJet/Car/Character or /Game/RobotJet/Data/Car).
# The <tag>'s export config must exist: ~/MiamiBlueTransformer/07_chain/export_tools/configs/car_<tag>.json (fold9 / P11 export).
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -u
TAG=${1:?usage: reimport_car.sh <tag> [loco,import,config,check]}
STEPS=${2:-loco,patch,import,config,check}
R="$RJ_ROOT"; C="$R/Tools/ue/content"; L="$R/Saved/PyLogs"; mkdir -p "$L"
BL=("$RJ_ROOT/Tools/memgate_opt.sh" run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1)
CFG="$HOME/MiamiBlueTransformer/07_chain/export_tools/configs/car_${TAG}.json"
[ -f "$CFG" ] || { echo "no export config $CFG"; exit 2; }
MASTER=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['paths']['master'])" "$CFG")
run_ue() {   # <tag-suffix> <script> [env...]
  local T="reimport_${TAG}_$1" S="$2"; shift 2
  env "$@" RJ_CAR_TAG="$TAG" "$R/Tools/ue/run_py.sh" "$S" "$T" > /dev/null
  while ! grep -q DONE "$L/$T.status" 2>/dev/null; do sleep 5; done
  echo "$T $(cat "$L/$T.status")"
}
has() { case ",$STEPS," in *",$1,"*) return 0;; *) return 1;; esac; }
if has loco; then
  RJ_CHAR_CONFIG="car_${TAG}.json" "${BL[@]}" "$MASTER" --python "$R/Tools/blender/car/export/export_loco_car.py" > "$L/reimport_${TAG}_loco.log" 2>&1 \
    && echo "loco export: $(grep LOCO_DONE "$L/reimport_${TAG}_loco.log")" || { echo "loco export FAILED (log $L/reimport_${TAG}_loco.log)"; exit 1; }
  RJ_CHAR_CONFIG="car_${TAG}.json" "${BL[@]}" --python "$R/Tools/blender/car/export/verify_loco_car.py" > "$L/reimport_${TAG}_verify.log" 2>&1
  echo "loco verify: $(grep VERIFY_LOCO "$L/reimport_${TAG}_verify.log" | cut -c1-300)"
fi
if has patch; then
  "${BL[@]}" "$R/SourceArt/car/export/$TAG/_input/car_master_p10.blend" --python "$R/Tools/blender/car/export/patch_mid34_look.py" -- "$TAG" > "$L/reimport_${TAG}_mid34.log" 2>&1 \
    && python3 "$R/Tools/blender/car/export/patch_mid34_look.py" "$TAG" >> "$L/reimport_${TAG}_mid34.log" 2>&1 \
    && echo "mid34: $(grep MID34_LOOK_DONE "$L/reimport_${TAG}_mid34.log" | cut -c1-220)" || { echo "mid34 FAILED (log $L/reimport_${TAG}_mid34.log)"; exit 1; }
  "${BL[@]}" --python "$R/Tools/blender/car/export/patch_tyres_glass.py" -- "$TAG" > "$L/reimport_${TAG}_patch.log" 2>&1 \
    && echo "patch: $(grep PATCH_DONE "$L/reimport_${TAG}_patch.log" | cut -c1-200)" || { echo "patch FAILED (log $L/reimport_${TAG}_patch.log)"; exit 1; }
  "${BL[@]}" --python "$R/Tools/blender/car/export/patch_checks.py" -- "$TAG" > "$L/reimport_${TAG}_patchcheck.log" 2>&1
  echo "patch checks: $(grep PATCH_CHECKS_DONE "$L/reimport_${TAG}_patchcheck.log" | cut -c1-300)"
fi
if has import; then
  if [ -f "$C/look_car.py" ]; then   # the look role's new-tag prep (its docstring): Blender dump, then python3 textures
    RJ_CAR_TAG="$TAG" "${BL[@]}" "$R/SourceArt/car/export/$TAG/_input/car_master_p10.blend" --python "$C/look_car.py" > "$L/reimport_${TAG}_lookdump.log" 2>&1 \
      && echo "look dump: $(grep LOOK_DUMP "$L/reimport_${TAG}_lookdump.log" | cut -c1-200)" || { echo "look dump FAILED (log $L/reimport_${TAG}_lookdump.log)"; exit 1; }
    RJ_CAR_TAG="$TAG" python3 "$C/look_car.py" > "$L/reimport_${TAG}_lookprep.log" 2>&1 \
      && echo "look prep: $(grep LOOK_PREP "$L/reimport_${TAG}_lookprep.log" | cut -c1-200)" || { echo "look prep FAILED (log $L/reimport_${TAG}_lookprep.log)"; exit 1; }
  fi
  run_ue import "$C/import_car_robot.py" RJ_STEPS=fresh,mesh,mat,sockets,clips
  [ -f "$C/look_car.py" ] && run_ue look "$C/look_car.py"
fi
if has config; then
  run_ue config "$C/make_config_car.py" RJ_MAKE_CONFIG_CAR=1 RJ_CAR_STEPS=car
  [ -f "$C/set_car_cues.py" ] && run_ue cues "$C/set_car_cues.py"
fi
if has check; then
  RJ_CAR_TAG="$TAG" python3 "$C/clipcheck_prep_car_robot.py"
  run_ue clipcheck "$C/clipcheck_ue_car_robot.py"
fi
echo "REIMPORT_DONE $TAG $STEPS"
