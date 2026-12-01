#!/bin/zsh
# usage: run_fx.sh <tag> <abs script.py> [extra args]
# Runs a Python commandlet on the fx SIDE project (~/RobotJetWorld_fx, never the main project) in the background,
# under the shared project lock (Tools/ue/ue_lock.py: waits while another role compiles / runs Unreal), gated by memgate
# (--need 12), rendering on (-AllowCommandletRendering, never -nullrhi).
# Writes ~/RobotJetWorld_fx/Saved/FXLogs/<tag>.{out,log,pid,status}; poll <tag>.status (RUNNING / DONE rc=N).
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
L=$HOME/RobotJetWorld_fx/Saved/FXLogs
mkdir -p $L
tag=$1; script=$2; shift 2
UE="/Users/Shared/Epic Games/UE_5.9/Engine/Binaries/Mac/UnrealEditor-Cmd"
rm -f $L/$tag.out $L/$tag.log
echo RUNNING > $L/$tag.status
(
  python3 "$RJ_ROOT"/Tools/ue/ue_lock.py \
    "$RJ_ROOT/Tools/memgate_opt.sh" run --need 12 -- \
    "$UE" $HOME/RobotJetWorld_fx/RobotJetWorld_fx.uproject -run=pythonscript -script="$script" \
    -unattended -AllowCommandletRendering -stdout -nosplash -nop4 -nosound -DDC=FxFS -abslog=$L/$tag.log "$@" \
    > $L/$tag.out 2>&1
  echo "DONE rc=$?" > $L/$tag.status
) > /dev/null 2>&1 < /dev/null &
echo $! > $L/$tag.pid
echo "started $tag pid $(cat $L/$tag.pid)"
