#!/bin/bash
# Compile the editor target (Development) IN THE BACKGROUND under the project lock.
# Usage: Tools/ue/build_editor.sh <tag>   -> Saved/BuildLogs/<tag>.{log,status,pid}; poll the .status (DONE rc=0 = success)
# Engine: RJ_UE (default /Users/Shared/Epic Games/UE_5.9).
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
TAG=${1:-build}; R="$RJ_ROOT"; UE="${RJ_UE:-/Users/Shared/Epic Games/UE_5.9}"
"$R/Tools/ue/_bg.sh" "$R/Saved/BuildLogs" "$TAG" python3 "$R/Tools/ue/ue_lock.py" \
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need 8 -- \
  "$UE/Engine/Build/BatchFiles/Mac/Build.sh" RobotJetWorldEditor Mac Development \
  -Project="$R/RobotJetWorld.uproject" -WaitMutex
