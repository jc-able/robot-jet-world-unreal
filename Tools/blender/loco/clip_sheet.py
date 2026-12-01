"""Quick point-cloud contact sheet of built clips (work/clips/<Clip>.json from loco_build*.py), numpy + PIL only (no Blender).
  /opt/homebrew/bin/python3 clip_sheet.py <out.png> <Clip>[@t0,t1,...] [<Clip>...] [--n 8] [--front]
Each clip = one row (side view: forward -Y to the RIGHT, up +Z) and with --front a second row (front view, robot's left to
the right of the image); the body = master_dump group_pts (<= 600 points per group) through our FK; left groups blue, right
orange, torso/head/wings grey; ground z 0 = grey line; label = clip time. Same scale in every tile (metres)."""
import sys, os, json, math, numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
FILM = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch")
rig = json.load(open(f"{FILM}/blockout/chain/fitdata/rig.json"))
PIV = {g: np.array(v) for g, v in rig["pivots"].items()}; PAR = rig["parent"]
DUMP = json.load(open(os.path.join(HERE, "work", "master_dump.json")))
PTS = {g: np.array(v)[::3] for g, v in DUMP["group_pts"].items()}
S = 8.0


def qm(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def fk(row, order):
    wloc = np.array(row[0]); q = {g: np.array(row[1 + i]) for i, g in enumerate(order)}
    R, T = {}, {}
    for g in order:
        p = PAR[g]
        loc = PIV[g] - (PIV[p] if p else 0.0)
        if p is None:
            R[g] = qm(q[g]); T[g] = wloc + S * loc
        else:
            R[g] = R[p] @ qm(q[g]); T[g] = T[p] + S * (R[p] @ loc)
    return R, T


def colour(g):
    return (40, 110, 230) if g.endswith("_L") else (240, 140, 30) if g.endswith("_R") else (110, 110, 110)


args = sys.argv[1:]
OUT = args[0]
N = int(args[args.index("--n") + 1]) if "--n" in args else 8
FRONT = "--front" in args
specs = [a for i, a in enumerate(args[1:], 1) if not a.startswith("--") and args[i - 1] not in ("--n", "--m")]
rows = []
for sp in specs:
    name, _, ts = sp.partition("@")
    d = json.load(open(os.path.join(HERE, "work", "clips", f"{name}.json")))
    n = len(d["frames"]); dur = (n - 1) / d["fps"]
    times = [float(x) for x in ts.split(",")] if ts else list(np.linspace(0, dur, N))
    rows.append((name, d, times, "side"))
    if FRONT:
        rows.append((name, d, times, "front"))
TW, TH = 190, 190
M = float(args[args.index("--m") + 1]) if "--m" in args else 16.0   # tile metres
cols = max(len(r[2]) for r in rows)
img = Image.new("RGB", (TW * cols, TH * len(rows)), (250, 250, 248)); dr = ImageDraw.Draw(img)
for ri, (name, d, times, view) in enumerate(rows):
    order = d["order"]; fps = d["fps"]; root = np.array(d["root"])
    for k, t in enumerate(times):
        i = min(len(d["frames"]) - 1, int(round(t * fps)))
        R, T = fk(d["frames"][i], order)
        ox, oy = k * TW, ri * TH
        sc = TW / M
        ref = root[i]
        def pt(p):
            h = (-(p[1] - ref[1])) if view == "side" else (p[0] - ref[0])
            return (ox + TW / 2 + h * sc, oy + TH - 14 - p[2] * sc)
        gy = oy + TH - 14
        dr.line([(ox, gy), (ox + TW, gy)], fill=(180, 180, 180))
        for g in order:
            W = PTS[g] @ R[g].T * S + T[g]
            for p in W:
                x, y = pt(p); dr.point((x, y), fill=colour(g))
        c = np.array(d["centroid_world"][i]); cx, cy = pt(c); dr.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], outline=(200, 0, 0))
        rx, ry = pt(ref); dr.line([(rx - 4, ry), (rx + 4, ry)], fill=(0, 150, 0), width=2)
        lab = (f"{name} " if k == 0 else "") + f"{t:.2f}s" + (" front" if view == "front" and k == 0 else "")
        dr.text((ox + 3, oy + 2), lab, fill=(0, 0, 0))
        dr.rectangle([ox, oy, ox + TW - 1, oy + TH - 1], outline=(225, 225, 225))
if img.width > 1600:
    img = img.resize((1600, int(img.height * 1600 / img.width)))
img.save(OUT)
print("SHEET", OUT, img.size)
