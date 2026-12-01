#!/bin/bash
# p44_capture: rebuild a take's soundtrack (build_soundtrack_v7.py, same --seg list as its last encode, read from <out>_sound.json)
# and swap it into <out>.mp4 and <out>_phone.mp4 without re-encoding the picture.  Usage: remux_sound_v7.sh <out_basename>
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -e
R="$RJ_ROOT"; OUT="$R/Saved/Capture"; PY=python3; B="$1"
SEGS=$("$PY" -c "
import json,sys; r=json.load(open(sys.argv[1]))
print(' '.join(f\"--seg {s['csv']} {s['t0']} {s['video_to']-s['video_from']}\" for s in r['segments']))" "$OUT/${B}_sound.json")
# shellcheck disable=SC2086
"$PY" "$R/Tools/capture/build_soundtrack_v7.py" "$OUT/${B}_sound.wav" $SEGS --report "$OUT/${B}_sound.json" | cut -c1-300
for f in "$B" "${B}_phone"; do
  ffmpeg -v error -y -i "$OUT/$f.mp4" -i "$OUT/${B}_sound.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest "$OUT/${f}_tmp.mp4"
  mv "$OUT/${f}_tmp.mp4" "$OUT/$f.mp4"
  echo "$f $(stat -f %z "$OUT/$f.mp4") bytes $(ffmpeg -nostats -i "$OUT/$f.mp4" -map 0:a -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak):" | tr -s " " | tr "\n" " ")"
done
