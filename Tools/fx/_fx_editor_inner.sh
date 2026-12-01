#!/bin/zsh
# internal (run_fx_editor.sh, under the project lock): memgate-gated headless editor + a 9-minute watchdog on its own children
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
L=$HOME/RobotJetWorld_fx/Saved/FXLogs
tag=$1; script=$2
UE="/Users/Shared/Epic Games/UE_5.9/Engine/Binaries/Mac/UnrealEditor-Cmd"
"$RJ_ROOT/Tools/memgate_opt.sh" run --need 12 -- \
  "$UE" $HOME/RobotJetWorld_fx/RobotJetWorld_fx.uproject -ExecutePythonScript="$script" \
  -unattended -RenderOffscreen -UseFixedTimeStep -FPS=30 -nosplash -nop4 -nosound -stdout -DDC=FxFS -NoLiveCoding -abslog=$L/$tag.log \
  > $L/$tag.out 2>&1 &
gate=$!
echo $gate > $L/$tag.gate.pid
( /bin/sleep 540; for c in $(pgrep -P $gate); do kill $c 2>/dev/null; done; echo "WATCHDOG" >> $L/$tag.out ) &
dog=$!
wait $gate
rc=$?
kill $dog 2>/dev/null
exit $rc
