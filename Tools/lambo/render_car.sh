#!/bin/bash
# Lambo phase 2 (SPEC_LAMBO 4.4): rendered car runs. Each item scenario:quit:map runs at 1280x720 with a shot every 2nd frame
# (-rjshotevery=0.03333 at -FPS=60), then: rules_car.py + car_model_check.py on the rendered CSV, a small review MP4 (960 px),
# a contact sheet, and the frames DELETED at once. Checks >= 12 GB free before each run (stops otherwise).
# Usage: RJ_EXTRA="-rjchar=carproxy" Tools/lambo/render_car.sh <prefix> <outdir> car_launch:62:T [...]
# 2A fix: RJ_SHOTEVERY=<s> (default 0.03333; 0.016667 = every frame, the 4.4 wheel crop) sets the capture interval and the MP4
# frame rate; RJ_FRAMES_HOOK="<cmd>" runs as `<cmd> <frames dir> <csv> <outdir>` BEFORE the frames are deleted
#   -> Saved/RJTest/<prefix>_<scenario>.{csv,log}, <outdir>/<prefix>_<scenario>.mp4, <outdir>/sheet_<scenario>.jpg, rules txt
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-l2r}; OUT=${2:-$R/Saved/RJTest/$P}; shift 2; mkdir -p "$OUT"
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
items=("$@"); (( ${#items[@]} )) || items=(car_launch:62:T)
EVERY=${RJ_SHOTEVERY:-0.03333}; FPSV=$(python3 -c "print(round(1/$EVERY))")
for item in "${items[@]}"; do
  IFS=: read -r S Q MP <<< "$item"
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  FREE=$(df -g / | awk 'NR==2{print $4}')
  if [ "$FREE" -lt 12 ]; then echo "only ${FREE} GB free: stop before $S"; exit 3; fi
  TAG="${P}_${S}"
  "$R/Tools/ue/run_game.sh" "$TAG" render "$MAPARG" -rjbot=$S -rjlog=$TAG.csv -rjquit=$Q -rjshots=$TAG -rjshotevery=$EVERY $RJ_EXTRA > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  D="$R/Saved/RJTest/$TAG"
  N=$(ls "$D" 2>/dev/null | grep -c '\.png$')
  echo "$TAG frames $N, disk free $(df -g / | awk 'NR==2{print $4}') GB"
  if [ "$N" -gt 0 ]; then
    if [ -n "$RJ_FRAMES_HOOK" ]; then $RJ_FRAMES_HOOK "$D" "$R/Saved/RJTest/$TAG.csv" "$OUT" > "$OUT/${TAG}_hook.txt" 2>&1; echo "hook: $?"; fi
    /opt/homebrew/bin/ffmpeg -y -loglevel error -framerate $FPSV -pattern_type glob -i "$D/*.png" -vf "scale=960:-2" -c:v libx264 -crf 28 -preset veryfast -pix_fmt yuv420p "$OUT/$TAG.mp4"
    python3 "$R/Tools/test/contact_sheet.py" "$D" "$OUT/sheet_$S.jpg" --csv "$R/Saved/RJTest/$TAG.csv" --every 3 --cols 5 > /dev/null 2>&1
    rm -f "$D"/*.png; rmdir "$D" 2>/dev/null
    echo "$TAG mp4 $(du -h "$OUT/$TAG.mp4" | cut -f1); frames deleted"
  fi
  python3 "$R/Tools/test/rules_car.py" "$R/Saved/RJTest/$TAG.csv" --json "$OUT/${TAG}_rules_car.json" > "$OUT/${TAG}_rules_car.txt" 2>&1
  echo "rules_car: $?"
  python3 "$R/Tools/test/car_model_check.py" "$R/Saved/RJTest/$TAG.csv" --json "$OUT/${TAG}_model_check.json" > "$OUT/${TAG}_model_check.txt" 2>&1
  echo "car_model_check: $?"
done
echo DONE
