#!/bin/bash
# check_v11: encode_take_v9.sh with the P48 soundtrack (build_soundtrack_v11.py: enemy fire + metal hits from the game cue log <take>_cues.csv).
# v9 check (P46): encode_take_v7.sh with the phone copy sized to 26 MiB and checked <= 28 MiB. Was: p44_capture (v7): encode_take_v6.sh with the P44 soundtrack (build_soundtrack_v11.py). Earlier: p41_capture, the P41 soundtrack (build_soundtrack_v7.py). Was: encode_take_v3.sh for one or more rendered segments joined with hard cuts, soundtrack from the NEW cues.json
# (build_soundtrack_v11.py). Every segment = "<frames_dir> <take.csv> <t_start|auto> <t_end>" (game s; auto = first non-black
# frame). PNGs must be 1920x1080 (never a stretched 4:3 clamp). Master: 1920x1080 30 fps H.264 crf 20 + AAC 192k; phone copy
# 1280x720 two-pass sized to ~28 MiB, checked <= 30 MiB.
# Usage: encode_take_v5.sh <out_basename> "<seg1>" ["<seg2>" ...]   -> Saved/Capture/<out>.mp4, <out>_phone.mp4, <out>_sound.{wav,json}
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -e
R="$RJ_ROOT"; OUT="$R/Saved/Capture"; PY=python3
B="$1"; shift
LIST="$OUT/${B}_frames.txt"; : > "$LIST"
SEGARGS=(); TOT=0
for seg in "$@"; do
  set -- $seg
  FR="$1"; CSV="$2"; TS="$3"; TE="$4"
  if [ "$TS" = "auto" ]; then
    TS=$("$PY" - "$FR" <<'P'
import glob, os, re, sys
from PIL import Image, ImageStat
fs = sorted((float(re.search(r'_(\d+\.\d+)\.png$', f).group(1)), f) for f in glob.glob(os.path.join(sys.argv[1], '*.png')))
for t, f in fs:
    if ImageStat.Stat(Image.open(f).convert('L').resize((96, 54))).mean[0] > 1.0:
        print(f"{max(0.0, t - 0.04):.2f}"); break
P
)
    echo "auto t_start $TS ($FR)"
  fi
  INFO=$("$PY" - "$FR" "$TS" "$TE" "$LIST" <<'E'
import glob, os, re, sys
from PIL import Image
d, ts, te, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
fs = []
for f in glob.glob(os.path.join(d, '*.png')):
    m = re.search(r'_(\d+\.\d+)\.png$', f)
    if m and ts <= float(m.group(1)) <= te: fs.append((float(m.group(1)), f))
fs.sort()
for t, f in (fs[0], fs[len(fs) // 2], fs[-1]):
    if Image.open(f).size != (1920, 1080): sys.exit(f"PNG size {Image.open(f).size} in {f}, not 1920x1080")
with open(out, 'a') as o:
    for t, f in fs: o.write(f"file '{f}'\nduration 0.0333333\n")
print(fs[0][0], len(fs) / 30.0, len(fs))
E
) || exit 1
  set -- $INFO
  echo "segment $FR: t0 $1, $3 frames, $2 s"
  SEGARGS+=(--seg "$CSV" "$1" "$2")
  LAST=$(tail -2 "$LIST" | head -1)
done
echo "$LAST" >> "$LIST"
DUR=$("$PY" -c "import sys; print(sum(float(sys.argv[i]) for i in range(4, len(sys.argv), 4)))" "${SEGARGS[@]}")
echo "video length $DUR s"
"$PY" "$R/Tools/capture/build_soundtrack_v11.py" "$OUT/${B}_sound.wav" "${SEGARGS[@]}" --report "$OUT/${B}_sound.json"
ffmpeg -v error -y -f concat -safe 0 -i "$LIST" -i "$OUT/${B}_sound.wav" -map 0:v -map 1:a \
  -vf "scale=1920:1080:flags=lanczos,fps=30,format=yuv420p" -c:v libx264 -preset slow -crf 20 -profile:v high \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest "$OUT/$B.mp4"
BYTES=$((26 * 1024 * 1024)); VBR=$(( (BYTES * 8 / ${DUR%.*} - 200000) / 1000 ))
[ $VBR -gt 5000 ] && VBR=5000   # 720p: 5 Mb/s is plenty (a short take must not come out larger than its master)
cd "$OUT"
ffmpeg -v error -y -i "$OUT/$B.mp4" -vf "scale=1280:720:flags=lanczos" -c:v libx264 -preset slow -b:v ${VBR}k -pass 1 \
  -passlogfile "$OUT/${B}_pass" -an -f mp4 /dev/null
ffmpeg -v error -y -i "$OUT/$B.mp4" -vf "scale=1280:720:flags=lanczos" -c:v libx264 -preset slow -b:v ${VBR}k -pass 2 \
  -passlogfile "$OUT/${B}_pass" -c:a copy -movflags +faststart "$OUT/${B}_phone.mp4"
rm -f "$OUT/${B}_pass"*
ffprobe -v error -show_entries stream=width,height,r_frame_rate -show_entries format=duration,size -of csv=p=0 "$OUT/$B.mp4"
ffprobe -v error -show_entries stream=width,height -show_entries format=duration,size -of csv=p=0 "$OUT/${B}_phone.mp4"
PS=$(stat -f %z "$OUT/${B}_phone.mp4"); [ "$PS" -le $((28 * 1024 * 1024)) ] && echo "phone OK ($PS bytes <= 28 MiB)" || echo "PHONE TOO BIG ($PS bytes)"
for f in "$OUT/$B.mp4" "$OUT/${B}_phone.mp4"; do echo "$(basename "$f") $(ffmpeg -nostats -i "$f" -map 0:a -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak):" | tr -s " " | tr "\n" " ")"; done
