#!/bin/bash
# Launch the packaged Build/RobotJetWorld.app once IN THE BACKGROUND under the project lock + memgate, with the game's own
# harness flags (they work in Shipping): screenshots every 5 s, quit after RJ_QUIT game seconds (default 20).
# Usage: Tools/package/run_app.sh <tag> [extra args]  -> Saved/PackageLogs/<tag>.{log,status,pid}
# The app is sandboxed: its Saved folder (shots, csv, logs) is under
#   ~/Library/Containers/com.robotjetworld.RobotJetWorld/Data/Library/Application Support/Epic/RobotJetWorld/Saved
# A watchdog stops the app (its own child only) if it is still running after RJ_WATCHDOG seconds (default 150).
# RJ_RES=WxH windowed size (default 1280x720); RJ_RES=native = what a double-click gives (no window/resolution flags)
# The window is kept invisible and the run silent (Tools/ue/ue_hidden.sh, as render runs: test runs must not disturb whoever
# works on the Mac); RJ_SHOW=1 launches it directly instead: a visible window, with sound.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
TAG=${1:-app}; shift; R="$RJ_ROOT"; RES=${RJ_RES:-1280x720}; RX=${RES%x*}; RY=${RES#*x}
if [ "$RES" = "native" ]; then WIN=""; else WIN="-windowed -ResX=$RX -ResY=$RY"; fi
EXE="$R/Build/RobotJetWorld.app/Contents/MacOS/RobotJetWorld-Mac-Shipping"
HID=""; [ -z "$RJ_SHOW" ] && { HID="$R/Tools/ue/ue_hidden.sh"; WIN="$WIN -rjhidewin"; }
WD=${RJ_WATCHDOG:-150}; Q=${RJ_QUIT:-20}
"$R/Tools/ue/_bg.sh" "$R/Saved/PackageLogs" "$TAG" python3 "$R/Tools/ue/ue_lock.py" --wait 1800 \
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need 16 -- \
  /bin/bash -c '"$0" "$@" & P=$!; echo $P > "'"$R/Saved/PackageLogs/$TAG.app.pid"'"; ( sleep '"$WD"'; kill $P 2>/dev/null && echo "watchdog stopped $P" ) & W=$!; wait $P; RC=$?; kill $W 2>/dev/null; exit $RC' \
  $HID "$EXE" $WIN -NoSplash -rjshots="pkg_$TAG" -rjshotevery=5 -rjquit=$Q -rjlog="pkg_$TAG.csv" "$@"
