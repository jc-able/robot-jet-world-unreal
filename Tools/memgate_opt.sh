#!/bin/bash
# Optional RAM gate for the heavy tools (Unreal, Blender). Usage: Tools/memgate_opt.sh run --need <GB> -- <command...>
# When RJ_MEMGATE names a RAM-gate script with the same command line (`<script> run --need <GB> -- <command...>`; the author used
# one so that agents never launched more work than the Mac's free memory allows), the command runs under it; otherwise the
# command runs directly. Nothing else is needed to use this repo.
if [ "$1" != run ] || [ "$2" != --need ] || [ "$4" != -- ]; then
  echo "usage: Tools/memgate_opt.sh run --need <GB> -- <command...>" >&2; exit 64
fi
NEED="$3"; shift 4
if [ -n "$RJ_MEMGATE" ] && [ -f "$RJ_MEMGATE" ]; then exec "${RJ_PYTHON:-python3}" "$RJ_MEMGATE" run --need "$NEED" -- "$@"; fi
exec "$@"
