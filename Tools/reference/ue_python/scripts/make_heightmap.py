# Generates a 1009x1009 16-bit heightmap (PNG + R16) for a landscape at Location.Z = 0, Scale.Z = 100:
# stored = 32768 + height_cm * 128 / ScaleZ  ->  height_m * 128 at ScaleZ = 100 (range +-256 m).
import numpy as np, sys, json
from PIL import Image
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1009
OUT = sys.argv[2]
rng = np.random.default_rng(7)
def fbm(n, octaves=6):
    h = np.zeros((n, n))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        res = 4 * 2 ** o
        g = rng.standard_normal((res + 1, res + 1))
        # bilinear upsample of a random grid (value noise)
        xs = np.linspace(0, res, n)
        x0 = np.floor(xs).astype(int).clip(0, res - 1); fx = xs - x0
        a = g[x0][:, x0]; b = g[x0][:, x0 + 1]; c = g[x0 + 1][:, x0]; d = g[x0 + 1][:, x0 + 1]
        sx = fx * fx * (3 - 2 * fx)
        top = a + (b - a) * sx[None, :]; bot = c + (d - c) * sx[None, :]
        h += amp * (top + (bot - top) * sx[:, None]); total += amp; amp *= 0.5
    return h / total
h = fbm(N)
h = (h - h.min()) / (h.max() - h.min())
# flatten a city plateau in the middle (x,y in 0..1), heights in metres
yy, xx = np.mgrid[0:N, 0:N] / (N - 1)
r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
hm = -20.0 + 220.0 * h ** 1.6
city = np.clip((r - 0.12) / 0.08, 0, 1)
hm = 20.0 * (1 - city) + hm * city
stored = np.clip(np.round(32768 + hm * 128.0), 0, 65535).astype(np.uint16)
Image.fromarray(stored, mode='I;16').save(OUT + '.png')
stored.astype('<u2').tofile(OUT + '.r16')
probe = {f'{x},{y}': float(hm[y, x]) for x, y in [(0, 0), (504, 504), (100, 900), (1008, 1008), (300, 200)] if x < N and y < N}
json.dump({'N': N, 'min_m': float(hm.min()), 'max_m': float(hm.max()), 'probe_heights_m': probe}, open(OUT + '.json', 'w'), indent=1)
print('ok', N, hm.min(), hm.max(), probe)
