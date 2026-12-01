#!/bin/bash
# Run the game (editor binary, -game) IN THE BACKGROUND under the project lock.
# Usage: Tools/ue/run_game.sh <tag> [render|null] [extra args...]   -> Saved/RJTest/<tag>.{log,status,pid}
# render = windowed (RJ_RES=WxH env, default 1280x720) for pictures, the window kept invisible and click-through on JC's screens, no sound
# (Tools/ue/ue_hidden.sh injects hidewin/libRJHideWin.dylib + -rjhidewin; RJ_SHOW=1 shows it); null = -nullrhi -nosound for logic only. Always -FPS=60 -Deterministic unless you pass -rjfree.
# No -log: on a Mac it opens a log window in front of JC's work (the log still goes to stdout = Saved/RJTest/<tag>.log).
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
TAG=${1:-game}; MODE=${2:-null}; shift 2; R="$RJ_ROOT"; UE="${RJ_UE:-/Users/Shared/Epic Games/UE_5.9}"   # engine: RJ_UE
RES=${RJ_RES:-1280x720}; RX=${RES%x*}; RY=${RES#*x}
if [ "$MODE" = "render" ]; then M="-windowed -ResX=$RX -ResY=$RY"; NEED=16; [ -z "$RJ_SHOW" ] && M="$M -rjhidewin"; else M="-nullrhi -nosound"; NEED=8; fi
# JC P69 (Mon Nov 30 2026): he screen-records while agents test, so every run is SILENT: render runs get -nosound too (the audio
# checks read the cue logs / CSV and offline mixes, never the speakers). RJ_SOUND=1 plays sound: only with JC's OK.
if [ "$MODE" = "render" ] && [ -z "$RJ_SOUND" ]; then M="$M -nosound"; fi
WRAP=""; [ "$MODE" = "render" ] && [ -z "$RJ_SHOW" ] && WRAP="$R/Tools/ue/ue_hidden.sh"
DET="-FPS=60 -Deterministic"; for a in "$@"; do [ "$a" = "-rjfree" ] && DET=""; done
"$R/Tools/ue/_bg.sh" "$R/Saved/RJTest" "$TAG" python3 "$R/Tools/ue/ue_lock.py" \
  "$RJ_ROOT/Tools/memgate_opt.sh" run --need $NEED -- \
  $WRAP "$UE/Engine/Binaries/Mac/UnrealEditor" "$R/RobotJetWorld.uproject" -game $M $DET \
  -unattended -NoSplash -stdout "$@"
