#!/bin/bash
# v10 check (copy of post_v9.sh writing to v11/): per render run analysis -> Saved/Capture/v11/analysis/<tag>.txt
# check_rules (all rules), foot_slide_v8.py (control scenarios: c_fl/c_fr tokens), slide_audit_v9.py (no exemptions),
# pose_pop_v9.py on every start / stop / reversal (with labelled strips in v11/strips/) when POP=1.
# Usage: post_v9.sh <tag> [POP=1]
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; PY=python3; T="$1"; POP="${2:-0}"
CSV="$R/Saved/RJTest/$T.csv"; FR="$R/Saved/Capture/frames_$T"; O="$R/Saved/Capture/v11/analysis/$T.txt"
{
echo "== $T  ($(ls "$FR" 2>/dev/null | wc -l | tr -d ' ') frames, $(grep -c . "$CSV") csv rows)  $(cat "$R/Saved/RJTest/$T.status")"
F=$(ls "$FR" | head -1); [ -n "$F" ] && $PY -c "from PIL import Image; import sys; print('frame size', Image.open(sys.argv[1]).size)" "$FR/$F"
echo "-- check_rules"; $PY "$R/Tools/test/check_rules.py" "$CSV" --json "$R/Saved/Capture/v11/analysis/$T.rules.json" | grep -E "rule (1|2|3|8|16|18|19|20|21|22|23|24|25|26|27):|FAIL"
echo "-- foot_slide_v8 (whole run)"; $PY "$R/Tools/capture/foot_slide_v8.py" "$CSV" 0 999
echo "-- slide_audit_v9 (no exemptions, > 15 cm)"; $PY "$R/Tools/capture/slide_audit_v9.py" "$CSV"
if [ "$POP" = "1" ]; then echo "-- pose_pop_v9"; $PY "$R/Tools/capture/pose_pop_v9.py" "$FR" "$CSV" --strips "$R/Saved/Capture/v11/strips"; fi
} > "$O" 2>&1
echo "$O"
