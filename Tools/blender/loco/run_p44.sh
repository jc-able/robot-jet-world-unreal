#!/bin/zsh
# P44 char_anims: build -> export -> FBX re-import verify (headless; memgate). Usage: run_p44.sh [Clip ...] (default: all P44 clips)
# Logs + status in work/p44/ (build_all.log, export_all.log, verify_all.log, all.status); tiles in work/p44/fbx_tiles
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
cd ${0:A:h}
CLIPS_ALL=(A_FallLoop A_LandRoll_Mirror A_LandRoll_Tuck A_CrashFallBack A_LandBack A_GetUpBack A_KnockBack A_PunchJab_L A_PunchCross_R A_PunchHook_R A_ShootAim_R A_ShootRecoil_R A_HurtFlinch_F A_HurtFlinch_L A_HurtFlinch_R A_TurnInPlace_L90 A_TurnInPlace_R90 A_TurnInPlace_L180 A_TurnInPlace_R180)
CLIPS=(${@:-$CLIPS_ALL})
MG="$RJ_ROOT/Tools/memgate_opt.sh run --need 6 --"
BL=/Applications/Blender.app/Contents/MacOS/Blender
echo "RUN build $(date +%T)" > work/p44/all.status
${=MG} $BL -b --factory-startup --python loco_build_p44.py -- $CLIPS > work/p44/build_all.log 2>&1 || { echo "DONE rc=1 build" >> work/p44/all.status; exit 1; }
echo "RUN export $(date +%T)" >> work/p44/all.status
${=MG} $BL -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python loco_export.py -- $CLIPS > work/p44/export_all.log 2>&1 || { echo "DONE rc=2 export" >> work/p44/all.status; exit 1; }
echo "RUN verify $(date +%T)" >> work/p44/all.status
[ $# -eq 0 ] && rm -rf work/p44/fbx_tiles
${=MG} $BL -b --factory-startup --python loco_verify.py -- work/p44/fbx_tiles $CLIPS > work/p44/verify_all.log 2>&1 || { echo "DONE rc=3 verify" >> work/p44/all.status; exit 1; }
echo "DONE rc=0 $(date +%T)" >> work/p44/all.status
