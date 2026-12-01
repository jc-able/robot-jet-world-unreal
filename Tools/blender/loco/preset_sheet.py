"""Stick-figure contact sheet of every action in a Tripo presets npz (extract_tripo.py output), numpy + PIL only.
  /opt/homebrew/bin/python3 preset_sheet.py <presets.npz> <out_dir> [--n 10]
One PNG per npz (<= 1600 px wide), two rows per action: side view (Tripo +X = forward to the right), row 2 front view (Tripo +Y to the left),
left limbs blue, right orange, spine grey; the ground line z 0; label = native time (s). Bone names: v2.5 (L_Thigh ...) or v1.0
(any name holding 'Left'/'Right' or 'L_'/'R_' / '.L'/'.R'): every bone is drawn from its parent's head to its head."""
import sys, os, numpy as np
from PIL import Image, ImageDraw

args = sys.argv[1:]
NPZ, OUT = args[0], args[1]
N = int(args[args.index("--n") + 1]) if "--n" in args else 10
os.makedirs(OUT, exist_ok=True)
d = np.load(NPZ)
bones = [str(b) for b in d["bones"]]; par = [str(p) for p in d["parent"]]; bi = {b: i for i, b in enumerate(bones)}
SKIP = ("BoneRoot", "Root", "root", "Twist", "Share", "Pinky", "Ring", "Mid", "Index", "Thumb", "Eye", "Facial", "End", "end")


def side_of(n):
    l = n.lower()
    if n.startswith("L_") or ".L" in n or "left" in l or n.endswith("_L") or n.startswith("l_"):
        return "L"
    if n.startswith("R_") or ".R" in n or "right" in l or n.endswith("_R") or n.startswith("r_"):
        return "R"
    return ""


COL = {"L": (40, 110, 230), "R": (240, 140, 30), "": (90, 90, 90)}
TW, TH = 150, 150
acts = [str(a) for a in d["actions"]]
img = Image.new("RGB", (TW * N, TH * 2 * len(acts)), (250, 250, 248)); dr = ImageDraw.Draw(img)
keep = [i for i, b in enumerate(bones) if not any(s in b for s in SKIP)]
for ai, an in enumerate(acts):
    P = d[f"A{ai}_pose"]; nf = len(P)
    idx = np.linspace(0, nf - 1, N).astype(int)
    heads = P[:, :, :3, 3]
    H = heads[:, keep]
    span = max(1e-6, float(max(np.ptp(H[:, :, a], axis=1).max() for a in range(3))))
    zmin = float(min(0.0, H[..., 2].min()))
    for k, f in enumerate(idx):
        for row, (ax_h, sgn) in enumerate(((0, 1), (1, -1))):
            ox, oy = k * TW, (2 * ai + row) * TH
            cx = float(np.mean(H[f, :, ax_h])) * sgn
            sc = (TH - 24) / (span - zmin * 0 + 1e-9) * 0.85
            def pt(p):
                return (ox + TW / 2 + (p[ax_h] * sgn - cx) * sc, oy + TH - 10 - (p[2] - zmin) * sc)
            dr.line([(ox, oy + TH - 10 + zmin * sc), (ox + TW, oy + TH - 10 + zmin * sc)], fill=(190, 190, 190))
            for i in keep:
                pn = par[i]
                if not pn or pn not in bi or bi[pn] not in keep:
                    continue
                dr.line([pt(heads[f, bi[pn]]), pt(heads[f, i])], fill=COL[side_of(bones[i])], width=3)
            lab = f"{an} {f / float(d['fps']):.2f}s" if k == 0 and row == 0 else (f"{f / float(d['fps']):.2f}s" if row == 0 else ("front" if k == 0 else ""))
            dr.text((ox + 3, oy + 2), lab, fill=(0, 0, 0))
            dr.rectangle([ox, oy, ox + TW - 1, oy + TH - 1], outline=(220, 220, 220))
    print("SHEET", an, nf, round((nf - 1) / float(d["fps"]), 2), flush=True)
if img.width > 1600:
    img = img.resize((1600, int(img.height * 1600 / img.width)))
name = os.path.splitext(os.path.basename(NPZ))[0]
img.save(os.path.join(OUT, f"{name}.png"))
