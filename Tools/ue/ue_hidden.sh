#!/bin/bash
# Launch the game with Tools/ue/hidewin/libRJHideWin.dylib injected, so its window is never visible (render runs, P60).
# Usage (from run_game.sh): ue_hidden.sh <UnrealEditor binary> <args...>. bash sets the variable at exec time, so it reaches
# UnrealEditor (ad-hoc signed, no hardened runtime) even though the SIP-protected bash in between strips inherited DYLD_* vars.
H="$(cd "$(dirname "$0")" && pwd)/hidewin"
if [ ! -f "$H/libRJHideWin.dylib" ] || [ "$H/rjhidewin.m" -nt "$H/libRJHideWin.dylib" ]; then "$H/build.sh" >&2; fi
export DYLD_INSERT_LIBRARIES="$H/libRJHideWin.dylib"
# JC P69 (Mon Nov 30 2026): silent as well as invisible (he screen-records while agents test): -nosound is added to every launch
# through this wrapper (render runs and the packaged app). RJ_SOUND=1 keeps the sound: only with JC's OK.
if [ -z "$RJ_SOUND" ]; then exec "$@" -nosound; else exec "$@"; fi
