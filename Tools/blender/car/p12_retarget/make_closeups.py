#!/usr/bin/env python3
"""make_closeups.py (lambo_p12) - close renders of the worst keys, BEFORE (a tagged variant, e.g. _rest = P2's mapping with the
pods at rest) and AFTER (this round's clip) at the same key: one Blender session (close_renders.py) renders every shot textured
(EEVEE) + group-coloured (Workbench, pods red / wheel dark / upper arm yellow / chest magenta) + the jet at the same phase.
  make_closeups.py <shots.json> <name>      ->  OUT/media/<name>.mp4 (960x540, 2.5 s per before/after pair) + <name>.jpg (sheet)
Shots come in pairs "<x>_before" / "<x>_after" (see closeup_shots_proof.json). Stills go to OUT/media/closeups/ (local).
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, subprocess, sys, shutil
from PIL import Image, ImageDraw, ImageFont
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p12cfg

C = p12cfg.load()
SHOTS, NAME = sys.argv[1], sys.argv[2]
OUTD = os.path.join(C["dirs"]["media"], "closeups", NAME); os.makedirs(OUTD, exist_ok=True)
r = subprocess.run(["/bin/bash", f"{RJ_ROOT}/Tools/memgate_opt.sh", "run", "--need", "4", "--",
                    "/Applications/Blender.app/Contents/MacOS/Blender", "-b", "--factory-startup", os.path.join(C["dirs"]["work"], "rest.blend"),
                    "--python", os.path.join(HERE, "close_renders.py"), "--", os.path.abspath(SHOTS), OUTD],
                   capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
if "CLOSE_DONE" not in r.stdout:
    print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
F = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15)
sh = json.load(open(SHOTS)); by = {s["name"]: s for s in sh}
pairs = sorted({s["name"].rsplit("_", 1)[0] for s in sh})


def lab(d, xy, t):
    d.rectangle([xy[0] - 3, xy[1] - 2, xy[0] + d.textlength(t, font=F) + 3, xy[1] + 19], fill=(12, 12, 14))
    d.text(xy, t, fill=(240, 240, 240), font=F)


frames = []
fd = os.path.join(OUTD, "_comp"); os.makedirs(fd, exist_ok=True)
for p in pairs:
    b, a = by[p + "_before"], by[p + "_after"]
    im = Image.new("RGB", (960, 540), (20, 20, 24))
    for i, (nm, txt) in enumerate(((b["name"] + "_tex", "BEFORE"), (a["name"] + "_tex", "AFTER"), (a["name"] + "_grp", "AFTER, groups"))):
        t = Image.open(os.path.join(OUTD, nm + ".png")).convert("RGB").resize((320, 360))
        im.paste(t, (i * 320, 60))
        lab(ImageDraw.Draw(im), (i * 320 + 8, 66), txt)
    j = Image.open(os.path.join(OUTD, a["name"] + "_jet.png")).convert("RGB").resize((96, 108))
    im.paste(j, (960 - 100, 430))
    d = ImageDraw.Draw(im)
    lab(d, (10, 8), b["label"][:118]); lab(d, (10, 32), a["label"][:118])
    lab(d, (10, 440), "groups: pod shell red, pod wheel dark, upper arm yellow, forearm green, hand blue, chest (HOOD) magenta")
    lab(d, (10, 464), "jet at the same phase: inset (right)")
    frames.append(im)
sheet = Image.new("RGB", (960, 540 * len(frames)))
for i, im in enumerate(frames):
    sheet.paste(im, (0, 540 * i))
    for k in range(60):                                       # 2.5 s per pair at 24 fps
        im.save(os.path.join(fd, f"f_{i * 60 + k:05d}.png"))
sheet.save(os.path.join(C["dirs"]["media"], NAME + ".jpg"), quality=88)
out = os.path.join(C["dirs"]["media"], NAME + ".mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(fd, "f_%05d.png"), "-c:v", "libx264",
                "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", out], check=True)
shutil.rmtree(fd)
print("CLOSEUPS", out, os.path.getsize(out), len(frames), "pairs")
