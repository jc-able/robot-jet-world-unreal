#!/bin/bash
# Run an editor Python script headless IN THE BACKGROUND under the project lock (commandlet rendering ON, never -nullrhi).
# Usage: Tools/ue/run_py.sh <script.py: absolute, or relative to the repo root> <tag>   -> Saved/PyLogs/<tag>.{log,status,pid}
# Engine: RJ_UE (default /Users/Shared/Epic Games/UE_5.9).
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
S="$1"; TAG=${2:-py}; R="$RJ_ROOT"; UE="${RJ_UE:-/Users/Shared/Epic Games/UE_5.9}"
case "$S" in /*) ;; *) S="$R/$S" ;; esac
"$R/Tools/ue/_bg.sh" "$R/Saved/PyLogs" "$TAG" python3 "$R/Tools/ue/ue_lock.py" \
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need 12 -- \
  "$UE/Engine/Binaries/Mac/UnrealEditor-Cmd" "$R/RobotJetWorld.uproject" \
  -run=pythonscript -script="$S" -unattended -AllowCommandletRendering -stdout -AllowStdOutLogVerbosity -NoSound
