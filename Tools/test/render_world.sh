#!/bin/bash
# Lambo finish (world role, SPEC_LAMBO 4.4 "rendered runs are the verdict"): rendered (hidden-window) runs of the world scenarios:
# car_switch (every dip frame captured: switch_dip_check.py), car_guns, car_enemies, car_crash_*. Each item scenario:quit:map:char runs
# at RJ_RES (default 960x540: small frames, the disk is shared) with a shot every RJ_SHOTEVERY s (default 0.1), then: rules_car.py on the rendered CSV, the dip check
# (car_switch), a review MP4 (960 px) and contact sheets in <outdir>; the frames are DELETED after the hook (<= ~0.3 GB a run). Stops below RJ_MIN_FREE_GB (30).
# Usage: Tools/test/render_world.sh <prefix> <outdir> car_switch:60:T:car [...]
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
R="$RJ_ROOT"; P=${1:-rw}; OUT=${2:-$R/Saved/RJTest/$P}; shift 2; mkdir -p "$OUT"
LTEST="-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
EVERY=${RJ_SHOTEVERY:-0.1}; export RJ_RES=${RJ_RES:-960x540}; FPSV=$(python3 -c "print(round(1/$EVERY))")
for item in "$@"; do
  IFS=: read -r S Q MP XT <<< "$item"
  if [ "$MP" = "W" ]; then MAPARG="-rjmap=/Game/RobotJet/Maps/L_World"; else MAPARG="$LTEST"; fi
  FREE=$(df -g ~ | awk 'NR==2{print $4}')
  if [ "$FREE" -lt ${RJ_MIN_FREE_GB:-30} ]; then echo "only ${FREE} GB free: stop before $S"; exit 3; fi
  CH="-rjchar=${XT:-car}"; [ "$XT" = "firstlaunch" ] && { : > "$R/Saved/RJTest/${P}_${S}_settings.ini"; CH="-rjfirstlaunch -rjsettings=$R/Saved/RJTest/${P}_${S}_settings.ini"; }
  TAG="${P}_${S}"
  "$R/Tools/ue/run_game.sh" "$TAG" render "$MAPARG" -rjbot=$S -rjlog=$TAG.csv -rjquit=$Q -rjshots=$TAG -rjshotevery=$EVERY $CH > /dev/null
  while ! grep -q DONE "$R/Saved/RJTest/$TAG.status" 2>/dev/null; do sleep 2; done
  echo "$TAG $(cat "$R/Saved/RJTest/$TAG.status")"
  D="$R/Saved/RJTest/$TAG"
  N=$(ls "$D" 2>/dev/null | grep -c '\.png$')
  echo "$TAG frames $N"
  if [ "$N" -gt 0 ]; then
    if [ "$S" = "car_switch" ]; then python3 "$R/Tools/test/switch_dip_check.py" "$D" "$R/Saved/RJTest/$TAG.csv" "$OUT" > "$OUT/${TAG}_dip.txt" 2>&1; echo "dip check: $?"; fi
    mkdir -p "$D/seq"; i=0
    for f in $(ls "$D" | grep -v '^dip' | grep '\.png$' | sort); do ln -s "$D/$f" "$D/seq/$(printf %06d $i).png"; i=$((i+1)); done
    "${RJ_FFMPEG:-ffmpeg}" -y -loglevel error -framerate $FPSV -i "$D/seq/%06d.png" -vf "scale=960:-2" -c:v libx264 -crf 28 -preset veryfast -pix_fmt yuv420p "$OUT/$TAG.mp4"
    python3 "$R/Tools/test/contact_sheet.py" "$D" "$OUT/sheet_$S.jpg" --csv "$R/Saved/RJTest/$TAG.csv" --every ${RJ_SHEET_EVERY:-1.0} --cols 5 --prefix "$S" > /dev/null 2>&1
    rm -rf "$D/seq"
    if [ -z "$RJ_KEEP" ]; then rm -f "$D"/*.png; rmdir "$D" 2>/dev/null; echo "$TAG frames deleted"; else echo "$TAG frames KEPT in $D (RJ_KEEP: delete them after looking)"; fi
    echo "$TAG mp4 $(du -h "$OUT/$TAG.mp4" 2>/dev/null | cut -f1)"
  fi
  python3 "$R/Tools/test/rules_car.py" "$R/Saved/RJTest/$TAG.csv" --json "$OUT/${TAG}_rules_car.json" > "$OUT/${TAG}_rules_car.txt" 2>&1
  echo "rules_car: $?"
done
echo DONE
