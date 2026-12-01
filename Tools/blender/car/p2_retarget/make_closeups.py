#!/usr/bin/env python3
"""make_closeups.py (lambo_p2, p2_fix) - composes close_renders.py output into review media for G1:
  SourceArt/car/p2_retarget/media/closeups/<name>.png   960x540: left the car textured, right the same camera with the groups
      coloured (pod red, pod wheel near-black, upper arm yellow, forearm green, hand blue, hood magenta, shin purple), the jet at
      the same phase inset top-left (local only: *.png is git-ignored)
  SourceArt/car/p2_retarget/media/car_closeups.mp4      the same frames, 2.5 s each, 960x540 H.264 (committed)
Run after close_renders.py:  make_closeups.py"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, subprocess, shutil
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
P2 = f"{RJ_ROOT}/SourceArt/car/p2_retarget"
SRC = os.path.join(P2, "media", "closeups")
SHOTS = json.load(open(os.path.join(HERE, "closeup_shots.json")))
F16 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 16)
F13 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 13)


def label(d, xy, text, font):
    x, y = xy
    d.rectangle([x - 4, y - 3, x + d.textlength(text, font=font) + 4, y + font.size + 4], fill=(15, 15, 18))
    d.text((x, y), text, fill=(240, 240, 240), font=font)


tmp = os.path.join(P2, "media", "_frames_closeups"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
n = 0
for k, sh in enumerate(SHOTS):
    im = Image.new("RGB", (960, 540))
    im.paste(Image.open(os.path.join(SRC, sh["name"] + "_tex.png")).convert("RGB"), (0, 0))
    im.paste(Image.open(os.path.join(SRC, sh["name"] + "_grp.png")).convert("RGB"), (480, 0))
    jet = Image.open(os.path.join(SRC, sh["name"] + "_jet.png")).convert("RGB").resize((128, 144), Image.LANCZOS)
    im.paste(jet, (6, 34))
    d = ImageDraw.Draw(im)
    d.rectangle([5, 33, 134, 178], outline=(230, 230, 230))
    d.line([(480, 0), (480, 540)], fill=(15, 15, 18), width=3)
    label(d, (10, 8), f"{k + 1}/{len(SHOTS)}  CAR ROBOT close-up (P2 retarget, after p2_fix)", F16)
    label(d, (490, 8), "same camera, groups coloured", F16)
    label(d, (10, 182), "jet, same phase", F13)
    label(d, (10, 514), sh["label"], F16)
    out = os.path.join(SRC, sh["name"] + ".png"); im.save(out)
    for _ in range(60):  # 2.5 s at 24 fps
        os.link(out, os.path.join(tmp, f"f_{n:05d}.png")); n += 1
mp4 = os.path.join(P2, "media", "car_closeups.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(tmp, "f_%05d.png"), "-c:v", "libx264",
                "-pix_fmt", "yuv420p", "-crf", "21", "-movflags", "+faststart", mp4], check=True)
shutil.rmtree(tmp)
print("CLOSEUPS", mp4, os.path.getsize(mp4), len(SHOTS))
