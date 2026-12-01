#!/bin/zsh
# usage: run_fx_editor.sh <tag> <abs script.py>
# Previews need a world with an FX system, which commandlets never create (UWorld::CreateFXSystem skips
# IsRunningCommandlet), so Niagara cannot activate under -run=pythonscript. This runs the SIDE project's editor loop
# headless instead: UnrealEditor-Cmd -ExecutePythonScript, offscreen rendering (never -nullrhi), unattended, under the
# shared project lock (Tools/ue/ue_lock.py), gated by memgate, in the background, with a 9-minute watchdog that starts once
# the lock is held (_fx_editor_inner.sh). The script quits the editor itself when done.
# Writes ~/RobotJetWorld_fx/Saved/FXLogs/<tag>.{out,log,pid,status}.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
L=$HOME/RobotJetWorld_fx/Saved/FXLogs
mkdir -p $L
tag=$1; script=$2
rm -f $L/$tag.out $L/$tag.log
echo RUNNING > $L/$tag.status
(
  python3 "$RJ_ROOT"/Tools/ue/ue_lock.py /bin/zsh "$RJ_ROOT"/Tools/fx/_fx_editor_inner.sh $tag "$script"
  echo "DONE rc=$?" > $L/$tag.status
) > /dev/null 2>&1 < /dev/null &
echo $! > $L/$tag.pid
echo "started $tag pid $(cat $L/$tag.pid)"
