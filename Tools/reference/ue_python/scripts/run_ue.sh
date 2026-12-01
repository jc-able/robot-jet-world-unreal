#!/bin/zsh
# usage: run_ue.sh <name> <script.py> [extra UnrealEditor-Cmd args...]
# Launches the probe commandlet in the background through memgate (--need 12) and records PIDs.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
W="$RJ_ROOT"/Tools/reference/ue_python
name=$1; script=$2; shift 2
UE="/Users/Shared/Epic Games/UE_5.9/Engine/Binaries/Mac/UnrealEditor-Cmd"
rm -f "$W/logs/$name.out" "$W/logs/$name.ue.log"
nohup "$RJ_ROOT/Tools/memgate_opt.sh" run --need 12 -- \
  "$UE" "$W/PyProbe/PyProbe.uproject" -run=pythonscript -script="$script" \
  -unattended -stdout -nosplash -nop4 -nosound -DDC=ProbeFS -abslog="$W/logs/$name.ue.log" "$@" \
  > "$W/logs/$name.out" 2>&1 &
echo $! > "$W/logs/$name.pid"
sleep 2
pgrep -P $(cat "$W/logs/$name.pid") > "$W/logs/$name.child.pid" 2>/dev/null
echo "memgate pid $(cat $W/logs/$name.pid) child $(cat $W/logs/$name.child.pid 2>/dev/null)"
