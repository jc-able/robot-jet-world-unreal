#!/bin/bash
# Mac Shipping package (m3_package) IN THE BACKGROUND under the project lock + memgate.
# Usage: Tools/package/package_mac.sh <tag>   -> Saved/PackageLogs/<tag>.{log,status,pid}; poll the .status (DONE rc=0 = success)
# Then: Tools/package/finish_app.sh  (copy to Build/RobotJetWorld.app, rename, re-sign, verify)
# RJ_PKG_PROJ=<dir> packages a snapshot of the project in <dir> instead (logs still go to Saved/PackageLogs here)
# RJ_PKG_ARCHIVE=0 skips the archive copy (finish_app.sh then takes the app from Saved/StagedBuilds: about 1.2 GB less disk)
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
TAG=${1:-pkg}; R="$RJ_ROOT"; P="${RJ_PKG_PROJ:-$R}"; UE="${RJ_UE:-/Users/Shared/Epic Games/UE_5.9}"   # engine: RJ_UE
FREE=$(df -g "$P" | awk 'NR==2{print $4}')
MINF=${RJ_MIN_FREE_GB:-30}; if [ "${FREE:-0}" -lt "$MINF" ]; then echo "only ${FREE} GB free; need >= ${MINF} GB before cooking (RJ_MIN_FREE_GB overrides)"; exit 1; fi
ARCH="$P/Saved/PackageArchive"; ARCHARGS=(-archive -archivedirectory="$ARCH"); [ "${RJ_PKG_ARCHIVE:-1}" = "0" ] && ARCHARGS=()
# Build/ is git-ignored: the Retina/name plist template is kept in Tools/package/ and put in place here
mkdir -p "$P/Build/Mac/Resources"; cp "$R/Tools/package/Info.Template.plist" "$P/Build/Mac/Resources/Info.Template.plist"
"$R/Tools/ue/_bg.sh" "$R/Saved/PackageLogs" "$TAG" python3 "$R/Tools/ue/ue_lock.py" --wait 1800 \
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need 24 -- \
  "$UE/Engine/Build/BatchFiles/RunUAT.sh" BuildCookRun -project="$P/RobotJetWorld.uproject" -platform=Mac \
  -clientconfig=Shipping -installed -nop4 -utf8output -unattended -nocompileeditor -skipbuildeditor \
  -unrealexe="$UE/Engine/Binaries/Mac/UnrealEditor-Cmd" \
  -build -cook -map=/Game/RobotJet/Maps/L_World+/Game/RobotJet/Maps/L_Test+/Engine/Maps/Entry \
  -stage -package -pak -iostore -compressed -prereqs "${ARCHARGS[@]}"
