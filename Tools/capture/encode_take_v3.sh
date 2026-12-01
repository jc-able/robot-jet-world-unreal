#!/bin/bash
# Encode one rendered take (m2_capture; v3 = m4_capture: t_start 'auto' = first non-black frame (the spawn fade-in is kept),
# PNG size checked (must be 1920x1080, never a stretched 4:3 clamp), phone copy checked <= 30 MiB): PNG frames (one every 2nd 60 fps game frame) -> 1920x1080 30 fps H.264 + the offline
# soundtrack (build_soundtrack.py from the take's CSV), plus a phone copy <= 30 MiB.
# Usage: Tools/capture/encode_take.sh <frames_dir> <take.csv> <out_basename> [t_start] [t_end]
#   -> Saved/Capture/<out>.mp4 (crf 20), <out>_phone.mp4 (<= 30 MiB), <out>_sound.wav, <out>_sound.json
# Frames are taken in time order from their file names (<scenario>_TTTT.TT.png); t_start/t_end (game s) trim the take.
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -e
R="$RJ_ROOT"; OUT="$R/Saved/Capture"; PY=python3
FR="$1"; CSV="$2"; B="$3"; TS="${4:-auto}"; TE="${5:-99999}"
if [ "$TS" = "auto" ]; then
  TS=$("$PY" - "$FR" <<'P'
import glob, os, re, sys
from PIL import Image, ImageStat
fs = sorted((float(re.search(r'_(\d+\.\d+)\.png$', f).group(1)), f) for f in glob.glob(os.path.join(sys.argv[1], '*.png')))
w, h = Image.open(fs[len(fs) // 2][1]).size
if (w, h) != (1920, 1080): sys.exit(f"PNG size {w}x{h}, not 1920x1080")
for t, f in fs:
    if ImageStat.Stat(Image.open(f).convert('L').resize((96, 54))).mean[0] > 1.0:
        print(f"{max(0.0, t - 0.04):.2f}"); break
P
) || exit 1
  echo "auto t_start $TS"
fi
LIST="$OUT/${B}_frames.txt"
"$PY" - "$FR" "$TS" "$TE" "$LIST" <<'E'
import glob, os, re, sys
d, ts, te, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
fs = []
for f in glob.glob(os.path.join(d, '*.png')):
    m = re.search(r'_(\d+\.\d+)\.png$', f)
    if m and ts <= float(m.group(1)) <= te: fs.append((float(m.group(1)), f))
fs.sort()
with open(out, 'w') as o:
    for t, f in fs: o.write(f"file '{f}'\nduration 0.0333333\n")
    o.write(f"file '{fs[-1][1]}'\n")
print(len(fs), fs[0][0], fs[-1][0])
open(out + ".t0", "w").write(f"{fs[0][0]} {len(fs) / 30.0}\n")
E
read T0 DUR < "$LIST.t0"
"$PY" "$R/Tools/capture/build_soundtrack.py" "$CSV" "$OUT/${B}_sound.wav" --t0 "$T0" --dur "$DUR" --report "$OUT/${B}_sound.json"
ffmpeg -v error -y -f concat -safe 0 -i "$LIST" -i "$OUT/${B}_sound.wav" -map 0:v -map 1:a \
  -vf "scale=1920:1080:flags=lanczos,fps=30,format=yuv420p" -c:v libx264 -preset slow -crf 20 -profile:v high \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest "$OUT/$B.mp4"
# phone copy: 1280x720, two-pass ABR sized to ~28 MiB (<= 30 MiB), the master's AAC copied
BYTES=$((28 * 1024 * 1024)); VBR=$(( (BYTES * 8 / ${DUR%.*} - 200000) / 1000 ))
[ $VBR -gt 8000 ] && VBR=8000
cd "$OUT"
ffmpeg -v error -y -i "$OUT/$B.mp4" -vf "scale=1280:720:flags=lanczos" -c:v libx264 -preset slow -b:v ${VBR}k -pass 1 \
  -passlogfile "$OUT/${B}_pass" -an -f mp4 /dev/null
ffmpeg -v error -y -i "$OUT/$B.mp4" -vf "scale=1280:720:flags=lanczos" -c:v libx264 -preset slow -b:v ${VBR}k -pass 2 \
  -passlogfile "$OUT/${B}_pass" -c:a copy -movflags +faststart "$OUT/${B}_phone.mp4"
rm -f "$OUT/${B}_pass"*
ls -l "$OUT/$B.mp4" "$OUT/${B}_phone.mp4"
ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$OUT/$B.mp4"
ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$OUT/${B}_phone.mp4"
PS=$(stat -f %z "$OUT/${B}_phone.mp4"); [ "$PS" -le $((30 * 1024 * 1024)) ] && echo "phone OK ($PS bytes <= 30 MiB)" || echo "PHONE TOO BIG ($PS bytes)"
for f in "$OUT/$B.mp4" "$OUT/${B}_phone.mp4"; do echo "$(basename "$f") $(ffmpeg -nostats -i "$f" -map 0:a -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|Peak):" | tr -s " " | tr "\n" " ")"; done
