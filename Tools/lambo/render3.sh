#!/bin/bash
# lambo gate (SPEC_LAMBO 4.6 item 3): the three rendered jet runs (probe_pad, first_minutes on L_World, unfold_speed) at
# 1280x720, a shot every 2nd frame (-rjshotevery=0.03333 at -FPS=60), then per run: check_rules on the CSV, a small review MP4
# (960 px), a contact sheet, and the frames DELETED at once. Checks >= 12 GB free before each run.
# Usage: Tools/lambo/render3.sh <prefix> [outdir]   -> Saved/RJTest/<prefix>_<scenario>.{csv,log}, <outdir>/<prefix>_<scenario>.mp4
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-p1br}; OUT=${2:-$R/Saved/RJTest/$P}; mkdir -p "$OUT"
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
for item in probe_pad:70:T first_minutes:100:W unfold_speed:40:T; do
  IFS=: read -r S Q MP <<< "$item"
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  FREE=$(df -g / | awk 'NR==2{print $4}')
  if [ "$FREE" -lt 12 ]; then echo "only ${FREE} GB free: stop before $S"; exit 3; fi
  TAG="${P}_${S}"
  "$R/Tools/ue/run_game.sh" "$TAG" render "$MAPARG" -rjbot=$S -rjlog=$TAG.csv -rjquit=$Q -rjshots=$TAG -rjshotevery=0.03333 $RJ_EXTRA > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  D="$R/Saved/RJTest/$TAG"
  N=$(ls "$D" 2>/dev/null | grep -c '\.png$')
  echo "$TAG frames $N"
  if [ "$N" -gt 0 ]; then
    /opt/homebrew/bin/ffmpeg -y -loglevel error -framerate 30 -pattern_type glob -i "$D/*.png" -vf "scale=960:-2" -c:v libx264 -crf 28 -preset veryfast -pix_fmt yuv420p "$OUT/$TAG.mp4"
    python3 "$R/Tools/test/contact_sheet.py" "$D" "$OUT/sheet_$S.jpg" --csv "$R/Saved/RJTest/$TAG.csv" --every 4 --cols 5 > /dev/null 2>&1
    rm -f "$D"/*.png; rmdir "$D" 2>/dev/null
    echo "$TAG mp4 $(du -h "$OUT/$TAG.mp4" | cut -f1); frames deleted"
  fi
done
python3 "$R/Tools/test/check_rules.py" "$R/Saved/RJTest/${P}_probe_pad.csv" "$R/Saved/RJTest/${P}_first_minutes.csv" \
  "$R/Saved/RJTest/${P}_unfold_speed.csv" --json "$OUT/${P}_render_rules.json" > "$OUT/${P}_render_rules.txt" 2>&1
echo "rules: $?"; echo DONE
