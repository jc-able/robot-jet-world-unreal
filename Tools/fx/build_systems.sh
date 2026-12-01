#!/bin/zsh
# usage: build_systems.sh <tag> [NS_Name ...]   (no names = every system)
# Deletes the systems' .uasset files from the SIDE project before the engine starts (an in-session delete-and-recreate
# of a Niagara system crashes on save), then runs build_fx.py (FX_STAGE=systems) in the background via run_fx.sh.
# Report: ~/RobotJetWorld_fx/Saved/FXLogs/<tag>.json
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
tag=$1; shift
C=$HOME/RobotJetWorld_fx/Content/RobotJet/FX
if [[ $# -eq 0 ]]; then
  names=(NS_Afterburner NS_FootDust NS_FootGrass NS_SnowPuff NS_Splash NS_Wake NS_LandDust NS_Debris NS_Sparks NS_ScrapeSparks NS_JetWash NS_WindLines NS_VaporCone \
         NS_BlasterBolt NS_BlasterMuzzle NS_BlasterImpact NS_Tracer_Jet NS_JetMuzzle NS_GunImpact NS_PunchImpact NS_CrashImpact \
         NS_Explosion_Big NS_DamageSmoke NS_MissileTrail NS_OverheatVent)
else
  names=($@)
fi
for n in $names; do rm -f "$C/$n.uasset"; done
export FX_STAGE=systems FX_ONLY=${(j:,:)names} FX_REPORT=$tag
exec "$RJ_ROOT"/Tools/fx/run_fx.sh $tag "$RJ_ROOT"/Tools/fx/build_fx.py
