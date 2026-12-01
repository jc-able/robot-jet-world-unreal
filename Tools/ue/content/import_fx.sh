#!/bin/bash
# ue_content item 5b: copy the fx side project's /Game/RobotJet/FX into the main project, then load/compile/resave it.
# Refuses while the side project's FX folder is changing (any file modified in the last 120 s: a build may be mid-write).
# (An engine-process check is not used: a crashed side-project commandlet can hang around for a long time.) Copy under the lock.
# Usage: Tools/ue/content/import_fx.sh <tag>   (the resave runs in the background via run_py.sh; poll Saved/PyLogs/<tag>.status)
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; SRC="$HOME/RobotJetWorld_fx/Content/RobotJet/FX"; DST="$R/Content/RobotJet/FX"; TAG=${1:-fx}
RECENT=$(python3 -c "import os,sys,time; t=time.time(); print(next((os.path.join(d,f) for d,_,fs in os.walk(sys.argv[1]) for f in fs if t-os.path.getmtime(os.path.join(d,f))<120),''))" "$SRC")
[ -z "$RECENT" ] || { echo "fx folder changed in the last 120 s ($RECENT): not copying"; exit 3; }
[ -f "$SRC/NS_Afterburner.uasset" ] || { echo "no FX in $SRC"; exit 2; }
mkdir -p "$DST"
python3 "$R/Tools/ue/ue_lock.py" --wait 600 /usr/bin/rsync -a --delete --exclude 'NS_Probe.uasset' "$SRC/" "$DST/" || exit $?
echo "copied $(find "$DST" -name '*.uasset' | wc -l | tr -d ' ') assets"
"$R/Tools/ue/run_py.sh" "$R/Tools/ue/content/import_fx.py" "$TAG"
