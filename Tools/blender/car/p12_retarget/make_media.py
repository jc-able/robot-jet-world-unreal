#!/usr/bin/env python3
"""make_media.py (lambo_p12; copied from p2_retarget, config-driven, every clip, N parallel Blender renders) - review media:
  SourceArt/car/p2_retarget/media/<clip>_side_by_side.mp4   960x540 H.264, 24 fps: left = the jet clip, right = the car robot
      clip; the SAME camera relative to each root over the SAME world-fixed 1 m grid, each at its own real-time speed
  SourceArt/car/p2_retarget/media/contact_sheet.png         6 keys per clip, the car robot framed to its own height, the jet's
      pose inset top-left (framed to its own height) for comparison
Frame folders are deleted after encoding.  Run: make_media.py [videos] [sheet] [-j N] [-- A_Idle ...]  (contact_sheet.jpg)"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p12cfg

CFG = p12cfg.load()
TAG = os.environ.get("P12_TAG", "")
MEDIA = CFG["dirs"]["media"]
BL = ["/bin/bash", f"{RJ_ROOT}/Tools/memgate_opt.sh", "run", "--need", "4", "--",
      "/Applications/Blender.app/Contents/MacOS/Blender", "-b", "--factory-startup", os.path.join(CFG["dirs"]["work"], "rest.blend"),
      "--python", os.path.join(HERE, "render_compare.py"), "--"]
ALL = list(p12cfg.jet_clips(CFG))
args = sys.argv[1:]
clips = args[args.index("--") + 1:] if "--" in args else ALL
modes = [a for a in args if a in ("videos", "sheet")] or ["videos", "sheet"]
NJOB = int(args[args.index("-j") + 1]) if "-j" in args else 3


def plan(clip):
    """seconds of video and the repeat period: loops play at least one jet cycle (<= 8 s); one-shots play once + 0.5 s,
    short ones (< 1.2 s) three times"""
    car, jet = info(clip)
    dj = float(jet["duration"])
    if car["loop"]:
        return min(max(dj, 2.0), 8.0), None
    per = dj + 0.4
    return (round(3 * per, 3), per) if dj < 1.2 else (round(dj + 0.5, 3), None)
F18 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 17)
F14 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
F26 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 26)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def label(d, xy, text, font):
    x, y = xy
    d.rectangle([x - 4, y - 3, x + d.textlength(text, font=font) + 4, y + font.size + 4], fill=(15, 15, 18))
    d.text((x, y), text, fill=(235, 235, 235), font=font)


def info(clip):
    car = json.load(open(os.path.join(CFG["dirs"]["clips"], clip + TAG + ".json")))
    jet = json.load(open(os.path.join(CFG["snap"]["jet_sidecars"], clip + ".json")))
    return car, jet


def video(clip):
    secs, period = plan(clip)
    fd = os.path.join(MEDIA, "_frames", clip)
    shutil.rmtree(fd, ignore_errors=True); os.makedirs(fd)
    cmd = BL + [clip, "frames", fd, str(secs)] + ([str(period)] if period else [])
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    if "FRAMES_DONE" not in r.stdout:
        print("RENDER_FAIL", clip, r.stdout[-1500:], r.stderr[-1500:], flush=True); return None
    car, jet = info(clip)
    n = int(round(secs * 24))
    for f in range(n):
        im = Image.new("RGB", (960, 540))
        im.paste(Image.open(os.path.join(fd, f"jet_{f:04d}.png")).convert("RGB"), (0, 0))
        im.paste(Image.open(os.path.join(fd, f"car_{f:04d}.png")).convert("RGB"), (480, 0))
        d = ImageDraw.Draw(im)
        d.line([(480, 0), (480, 540)], fill=(15, 15, 18), width=3)
        label(d, (10, 8), f"JET {clip}  8.00 m  {jet['carrier_speed']:.2f} m/s", F18)
        label(d, (490, 8), f"CAR ROBOT {CFG['version']}  4.89 m  {car['carrier_speed']:.2f} m/s", F18)
        t = f / 24.0 if not period else (f / 24.0) % period
        label(d, (10, 512), f"t {t:5.2f} s   same camera + 1 m grid", F14)
        label(d, (490, 512), f"s_r {car['mapping']['s_r']:.3f}  time x{car['mapping']['k_eff']:.3f}  "
                             f"{car['duration']:.2f} s vs jet {jet['duration']:.2f} s", F14)
        im.save(os.path.join(fd, f"comp_{f:04d}.png"))
    out = os.path.join(MEDIA, f"{clip}{TAG}_side_by_side.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(fd, "comp_%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(fd)
    print("VIDEO", clip, out, os.path.getsize(out), flush=True)
    return out


if "videos" in modes:
    with ThreadPoolExecutor(NJOB) as ex:
        list(ex.map(video, clips))

if "sheet" in modes:
    CW, CH, PAD = 240, 285, 26
    rows = []
    for clip in clips:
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
        d.text((8, 5), f"{clip}   car {dur:.2f} s (jet {jet['duration']:.2f} s)   carrier {car['carrier_speed']:.2f} m/s   "
                       f"inset = the jet at the same phase", fill=(235, 235, 235), font=F14)
        for i, t in enumerate(ts):
            c = Image.open(os.path.join(fd, f"car_t{i}.png")).convert("RGB").resize((CW, CH), Image.LANCZOS)
            j = Image.open(os.path.join(fd, f"jet_t{i}.png")).convert("RGB").resize((72, 86), Image.LANCZOS)
            c.paste(j, (4, 4))
            dc = ImageDraw.Draw(c); dc.rectangle([3, 3, 76, 90], outline=(230, 230, 230))
            label(dc, (8, CH - 24), f"t {t:.2f} s", F14)
            row.paste(c, (i * CW, PAD))
        rows.append(row)
        shutil.rmtree(fd)
    head = Image.new("RGB", (6 * CW, 44), (12, 12, 14))
    ImageDraw.Draw(head).text((10, 8), f"Car robot {CFG['version']}: the jet's clips retargeted (P12, pods hinge + shoulder slide)",
                              fill=(255, 255, 255), font=F26)
    sheet = Image.new("RGB", (6 * CW, 44 + sum(r.height for r in rows)))
    sheet.paste(head, (0, 0)); y = 44
    for r_ in rows:
        sheet.paste(r_, (0, y)); y += r_.height
    out = os.path.join(MEDIA, f"contact_sheet{TAG}.jpg")
    sheet.save(out, quality=85, optimize=True)
    print("SHEET", out, sheet.size, os.path.getsize(out))
shutil.rmtree(os.path.join(MEDIA, "_frames"), ignore_errors=True)
print("MEDIA_DONE")
