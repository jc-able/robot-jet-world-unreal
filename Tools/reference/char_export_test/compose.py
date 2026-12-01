import sys, json
import numpy as np
from PIL import Image, ImageDraw
D = sys.argv[1]; tag = sys.argv[2]
out = {}
rows = []
for f in (445, 452, 455, 470):
    a = Image.open(f"{D}/master_f{f}.png").convert("RGBA"); b = Image.open(f"{D}/reimport_{tag}_f{f}.png").convert("RGBA")
    bg = Image.new("RGBA", a.size, (46, 48, 54, 255))
    A = Image.alpha_composite(bg, a).convert("RGB"); Bm = Image.alpha_composite(bg, b).convert("RGB")
    na, nb = np.asarray(A).astype(np.int16), np.asarray(Bm).astype(np.int16)
    d = np.abs(na - nb).max(2)
    cov_a = np.asarray(a)[:, :, 3] > 0; cov_b = np.asarray(b)[:, :, 3] > 0
    out[f] = {"mean_abs_diff": round(float(d.mean()), 3), "pct_px_diff_gt_16": round(float((d > 16).mean() * 100), 3),
              "coverage_master_px": int(cov_a.sum()), "coverage_reimport_px": int(cov_b.sum()),
              "coverage_xor_px": int((cov_a ^ cov_b).sum())}
    D3 = Image.fromarray(np.clip(d * 4, 0, 255).astype(np.uint8)).convert("RGB")
    row = Image.new("RGB", (a.width * 3, a.height), (0, 0, 0))
    for i, im in enumerate((A, Bm, D3)):
        row.paste(im, (i * a.width, 0))
    dr = ImageDraw.Draw(row)
    for i, t in enumerate((f"master.blend f{f}", f"FBX re-import f{f}", "abs diff x4")):
        dr.text((i * a.width + 8, 6), t, fill=(255, 235, 120))
    row.save(f"{D}/compare_{tag}_f{f}.png")
    rows.append(row)
sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)))
y = 0
for r in rows:
    sheet.paste(r, (0, y)); y += r.height
sheet.save(f"{D}/compare_{tag}_sheet.png")
json.dump(out, open(f"{D}/pixel_diff_{tag}.json", "w"), indent=1)
print(json.dumps(out))
