"""Report terrain cells below the water level outside the water polygons, and land inside them (by 200 m bins)."""
import json, collections, sys
import numpy as np
from PIL import Image, ImageDraw
R = sys.argv[1] if len(sys.argv) > 1 else "SourceArt/world"
t = json.load(open(f"{R}/terrain.json"))
c = np.array(Image.open(f"{R}/heightmap_4065.png")).astype(np.float32)
H = t["z_min_m"] + c * t["z_step_m"]
wm = Image.new("L", (4065, 4065), 0); d = ImageDraw.Draw(wm)
for w in t["water"]:
    d.polygon([((x + 8128) / 4, (y + 8128) / 4) for x, y in w["polygon_m"]], fill=255)
wm = np.array(wm) > 0
# polygon edges sit inside the walls / under the banks: judge land-in-water one cell inside the edge
we = wm.copy()
for sh in ((0, 1), (0, -1), (1, 0), (-1, 0)):
    we &= np.roll(wm, sh, (0, 1))
for name, m in (("dry_below_water", (H < -1.51) & ~wm), ("land_in_water", we & (H > -1.0))):
    jj, ii = np.nonzero(m); X = -8128 + 4 * ii; Y = -8128 + 4 * jj
    cnt = collections.Counter(zip((X // 200 * 200).tolist(), (Y // 200 * 200).tolist()))
    print(name, int(m.sum()), cnt.most_common(12))
    if name == "dry_below_water" and m.sum():
        print("  depth below water of dry cells: max", float((-1.5 - H[m]).max()), "p50", float(np.median(-1.5 - H[m])))
    if name == "land_in_water" and m.sum():
        print("  height of land in water: max", float(H[m].max()), "p50", float(np.median(H[m])))
