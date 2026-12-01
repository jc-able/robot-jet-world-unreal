#!/bin/bash
# Contact sheets for a take (Tools/test/contact_sheet.py, read only): sheets.sh <shots_dir> <csv> <name> "t0 t1 every tag" ...
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; D="$1"; C="$2"; N="$3"; shift 3; mkdir -p "$R/Saved/Capture/sheets"
for p in "$@"; do
  set -- $p
  python3 "$R/Tools/test/contact_sheet.py" "$D" "$R/Saved/Capture/sheets/${N}_$4.png" --csv "$C" --t0 $1 --t1 $2 --every $3 --cols 6
done
