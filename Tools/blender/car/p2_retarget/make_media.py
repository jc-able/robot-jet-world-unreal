#!/usr/bin/env python3
"""make_media.py (lambo_p2) - review media for the retarget proof:
  SourceArt/car/p2_retarget/media/<clip>_side_by_side.mp4   960x540 H.264, 24 fps: left = the jet clip, right = the car robot
      clip; the SAME camera relative to each root over the SAME world-fixed 1 m grid, each at its own real-time speed
  SourceArt/car/p2_retarget/media/contact_sheet.png         6 keys per clip, the car robot framed to its own height, the jet's
      pose inset top-left (framed to its own height) for comparison
Frame folders are deleted after encoding.  Run: make_media.py [videos] [sheet] [-- A_Idle ...]"""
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

RJW = f"{RJ_ROOT}"
P2 = os.path.join(RJW, "SourceArt", "car", "p2_retarget")
HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA = os.path.join(P2, "media"); os.makedirs(MEDIA, exist_ok=True)
BL = ["/bin/bash", f"{RJ_ROOT}/Tools/memgate_opt.sh", "run", "--need", "4", "--",
      "/Applications/Blender.app/Contents/MacOS/Blender", "-b", "--factory-startup", os.path.join(P2, "work", "rest.blend"),
      "--python", os.path.join(HERE, "render_compare.py"), "--"]
PLAN = {"A_Idle": (8.0, None), "A_Walk": (4.7, None), "A_Run": (3.0, None), "A_PunchCross_R": (3.0, 1.0), "A_LandRoll": (5.8, 2.9)}
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
args = sys.argv[1:]
clips = args[args.index("--") + 1:] if "--" in args else list(PLAN)
modes = [a for a in args if a in ("videos", "sheet")] or ["videos", "sheet"]
F18 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 17)
F14 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
F26 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 26)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def label(d, xy, text, font):
    x, y = xy
    d.rectangle([x - 4, y - 3, x + d.textlength(text, font=font) + 4, y + font.size + 4], fill=(15, 15, 18))
    d.text((x, y), text, fill=(235, 235, 235), font=font)


def info(clip):
    car = json.load(open(os.path.join(P2, "clips", clip + ".json")))
    jet = json.load(open(os.path.join(RJW, "SourceArt", "character", SRC[clip], clip + ".json")))
    return car, jet


if "videos" in modes:
    for clip in clips:
        secs, period = PLAN[clip]
        fd = os.path.join(MEDIA, "_frames", clip)
        shutil.rmtree(fd, ignore_errors=True); os.makedirs(fd)
        cmd = BL + [clip, "frames", fd, str(secs)] + ([str(period)] if period else [])
        r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
        if "FRAMES_DONE" not in r.stdout:
            print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
        car, jet = info(clip)
        n = int(round(secs * 24))
        for f in range(n):
            im = Image.new("RGB", (960, 540))
            im.paste(Image.open(os.path.join(fd, f"jet_{f:04d}.png")).convert("RGB"), (0, 0))
            im.paste(Image.open(os.path.join(fd, f"car_{f:04d}.png")).convert("RGB"), (480, 0))
            d = ImageDraw.Draw(im)
            d.line([(480, 0), (480, 540)], fill=(15, 15, 18), width=3)
            label(d, (10, 8), f"JET {clip}  8.00 m  {jet['carrier_speed']:.2f} m/s", F18)
            label(d, (490, 8), f"CAR ROBOT retarget  4.89 m  {car['carrier_speed']:.2f} m/s", F18)
            t = f / 24.0 if not period else (f / 24.0) % period
            label(d, (10, 512), f"t {t:5.2f} s   same camera + 1 m grid", F14)
            label(d, (490, 512), f"s_r {car['mapping']['s_r']:.3f}  time x{car['mapping']['k_eff']:.3f}  "
                                 f"{car['duration']:.2f} s vs jet {jet['duration']:.2f} s", F14)
            im.save(os.path.join(fd, f"comp_{f:04d}.png"))
        out = os.path.join(MEDIA, f"{clip}_side_by_side.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(fd, "comp_%04d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", "-movflags", "+faststart", out], check=True)
        shutil.rmtree(fd)
        print("VIDEO", clip, out, os.path.getsize(out), flush=True)

if "sheet" in modes:
    CW, CH, PAD = 320, 380, 30
    rows = []
    for clip in PLAN:
        car, jet = info(clip)
        dur = car["duration"]
        ts = [round(k * dur / (6 if car["loop"] else 5), 4) for k in range(6)]
        fd = os.path.join(MEDIA, "_frames", "sheet_" + clip)
        shutil.rmtree(fd, ignore_errors=True); os.makedirs(fd)
        r = subprocess.run(BL + [clip, "stills", fd, ",".join(map(str, ts)), "sheet"], capture_output=True, text=True, env=ENV)
        if "STILLS_DONE" not in r.stdout:
            print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
        row = Image.new("RGB", (6 * CW, CH + PAD), (24, 24, 28))
        d = ImageDraw.Draw(row)
        d.text((8, 6), f"{clip}   car {dur:.2f} s (jet {jet['duration']:.2f} s)   carrier {car['carrier_speed']:.2f} m/s   "
                       f"inset = the jet's pose (framed to its own 8 m height)", fill=(235, 235, 235), font=F18)
        for i, t in enumerate(ts):
            c = Image.open(os.path.join(fd, f"car_t{i}.png")).convert("RGB").resize((CW, CH), Image.LANCZOS)
            j = Image.open(os.path.join(fd, f"jet_t{i}.png")).convert("RGB").resize((96, 114), Image.LANCZOS)
            c.paste(j, (4, 4))
            dc = ImageDraw.Draw(c); dc.rectangle([3, 3, 100, 118], outline=(230, 230, 230))
            label(dc, (8, CH - 24), f"t {t:.2f} s", F14)
            row.paste(c, (i * CW, PAD))
        rows.append(row)
        shutil.rmtree(fd)
    head = Image.new("RGB", (6 * CW, 44), (12, 12, 14))
    ImageDraw.Draw(head).text((10, 8), "Miami Blue car robot: the jet's clips retargeted at the group-bone level (P2 proof, Tripo parts)",
                              fill=(255, 255, 255), font=F26)
    sheet = Image.new("RGB", (6 * CW, 44 + sum(r.height for r in rows)))
    sheet.paste(head, (0, 0)); y = 44
    for r_ in rows:
        sheet.paste(r_, (0, y)); y += r_.height
    out = os.path.join(MEDIA, "contact_sheet.png")
    sheet.save(out, optimize=True)
    print("SHEET", out, sheet.size, os.path.getsize(out))
shutil.rmtree(os.path.join(MEDIA, "_frames"), ignore_errors=True)
print("MEDIA_DONE")
