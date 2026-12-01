#!/bin/bash
# Lambo finish (transforms role, SPEC_LAMBO 4.4 "rendered runs are the verdict"): hidden rendered runs of the transform scenarios. Each
# item scenario:quit:map:char[:every] runs at RJ_RES (default 960x540) with a shot every <every> s (default RJ_SHOTEVERY 0.05; 0.0167 =
# every frame), then: rules_car.py on the rendered CSV, a review MP4 (960 px), an overview sheet (one frame per RJ_SHEET_EVERY s, 30 tiles)
# and the swap sheet (tf_sheets.py swaps: the frames around every stage hand-over) in <outdir>; the frames are DELETED after the sheets
# unless RJ_KEEP is set. Stops below RJ_MIN_FREE_GB (15: BASE.md's render-run rule).
# Usage: Tools/test/render_tf.sh <prefix> <outdir> car_fold_run_L:12:T:car:0.0167 [...]
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-rtf}; OUT=${2:-$R/Saved/RJTest/ltrans/$P}; shift 2; mkdir -p "$OUT"
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
export RJ_RES=${RJ_RES:-960x540}
for item in "$@"; do
  IFS=: read -r S Q MP XT EV <<< "$item"
  EVERY=${EV:-${RJ_SHOTEVERY:-0.05}}
  FPSV=$(python3 -c "print(round(1/$EVERY))")
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  FREE=$(df -g ~ | awk 'NR==2{print $4}')
  if [ "$FREE" -lt ${RJ_MIN_FREE_GB:-15} ]; then echo "only ${FREE} GB free: stop before $S"; exit 3; fi
  TAG="${P}_${S}"
  "$R/Tools/ue/run_game.sh" "$TAG" render "$MAPARG" -rjbot=$S -rjlog=$TAG.csv -rjquit=$Q -rjshots=$TAG -rjshotevery=$EVERY -rjchar=${XT:-car} $RJ_RENDER_EXTRA > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  D="$R/Saved/RJTest/$TAG"
  N=$(ls "$D" 2>/dev/null | grep -c '\.png$')
  echo "$TAG frames $N"
  if [ "$N" -gt 0 ]; then
    mkdir -p "$D/seq"; i=0
    for f in $(ls "$D" | grep '\.png$' | sort); do ln -s "$D/$f" "$D/seq/$(printf %06d $i).png"; i=$((i+1)); done
    "${RJ_FFMPEG:-ffmpeg}" -y -loglevel error -framerate $FPSV -i "$D/seq/%06d.png" -vf "scale=960:-2" -c:v libx264 -crf 28 -preset veryfast -pix_fmt yuv420p "$OUT/$TAG.mp4"
    rm -rf "$D/seq"
    python3 "$R/Tools/test/contact_sheet.py" "$D" "$OUT/sheet_$S.jpg" --csv "$R/Saved/RJTest/$TAG.csv" --every ${RJ_SHEET_EVERY:-1.0} --cols 5 --prefix "$S" > /dev/null 2>&1
    python3 "$R/Tools/test/tf_sheets.py" swaps "$D" "$R/Saved/RJTest/$TAG.csv" "$OUT/swaps_$S.jpg" > /dev/null 2>&1
    if [ -z "$RJ_KEEP" ]; then rm -f "$D"/*.png; rmdir "$D" 2>/dev/null; echo "$TAG frames deleted"; else echo "$TAG frames KEPT in $D (RJ_KEEP: delete them after looking)"; fi
    echo "$TAG mp4 $(du -h "$OUT/$TAG.mp4" 2>/dev/null | cut -f1)"
  fi
  python3 "$R/Tools/test/rules_car.py" "$R/Saved/RJTest/$TAG.csv" --json "$OUT/${TAG}_rules_car.json" > "$OUT/${TAG}_rules_car.txt" 2>&1
  echo "rules_car: $?"
done
echo DONE
