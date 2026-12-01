"""Compose loco_apply tiles into one contact sheet per clip (front row over side row, time labels), <= 1400 px wide.
Usage: /opt/homebrew/bin/python3 compose_sheet.py <tiles dir> <out dir> Clip [Clip ...]"""
import sys, os, json
TITLE = os.environ.get("SHEET_TITLE", "top: front   bottom: side (robot's left)   blue = left limbs, orange = right")
SUFFIX = os.environ.get("SHEET_SUFFIX", "_sheet")
from PIL import Image, ImageDraw
T, O = sys.argv[1], sys.argv[2]
man = json.load(open(os.path.join(T, "manifest.json")))
os.makedirs(O, exist_ok=True)
for nm in sys.argv[3:]:
    ent = man[nm]
    ims = {(v, e["k"]): Image.open(os.path.join(T, f"{nm}_{v}_{e['k']}.png")).convert("RGB") for e in ent for v in ("FRONT", "SIDE")}
    w, h = ims[("FRONT", 0)].size
    n = len(ent); lab = 22
    sheet = Image.new("RGB", (w * n, lab + 2 * h), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 4), f"{nm}   {TITLE}", fill=(230, 230, 230))
    for j, e in enumerate(ent):
        sheet.paste(ims[("FRONT", e["k"])], (j * w, lab)); sheet.paste(ims[("SIDE", e["k"])], (j * w, lab + h))
        dr.text((j * w + 6, lab + 4), f"t={e['t']:.2f}s", fill=(255, 255, 0))
    if sheet.width > 1400:
        sheet = sheet.resize((1400, int(sheet.height * 1400 / sheet.width)))
    p = os.path.join(O, f"{nm}{SUFFIX}.png"); sheet.save(p); print(p, sheet.size)
