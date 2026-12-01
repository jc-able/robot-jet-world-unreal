"""ue_content: world prep OUTSIDE Unreal (system python3 + numpy + PIL). Re-runnable; writes Tools/ue/content/_gen/.
- terrain_samples.json : heightmap samples (UE cm) the landscape readback is checked against (build_world.py)
- water.json           : one water plane per terrain.json water polygon (bbox + margin, surface z)
- forest.json          : forest scatter (forest_gen.py, m4_world): film tree protos as flat 3x4 UE-metre matrices per proto
                         (ARJInstanceActor.add_mesh_instances_flat) + trunk collider points, cut into 2 km cells; also
                         forest_mask.png (forest floor for M_Landscape) and the Forest test start
Run: /opt/homebrew/bin/python3 Tools/ue/content/prep_world.py"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os, sys, time
import numpy as np
from PIL import Image

R = f"{RJ_ROOT}"
W = f"{R}/SourceArt/world"
GEN = f"{R}/Tools/ue/content/_gen"
os.makedirs(GEN, exist_ok=True)
Image.MAX_IMAGE_PIXELS = None

T = json.load(open(f"{W}/terrain.json"))
N = T["size"]; Q = T["quad_m"]; O = T["origin_m"][0]
ZMIN, ZSTEP = T["z_min_m"], T["z_step_m"]
SEED = 4065
FOREST_CELL_M = 2000.0
SEA_FAR_M = 60000.0

t0 = time.time()
H = np.asarray(Image.open(f"{W}/{T['heightmap']}")).astype(np.float64) * ZSTEP + ZMIN     # [row j = Y, col i = X] metres
MASK = {k: np.asarray(Image.open(f"{W}/{v}")).astype(np.float32) / 255.0 for k, v in T["layers"].items()}
print("loaded", H.shape, round(time.time() - t0, 1), "s", "z", H.min(), H.max())


def xy_to_ij(X, Y):
    return (X - O) / Q, (Y - O) / Q


def height_at(X, Y):
    fi, fj = xy_to_ij(np.asarray(X, float), np.asarray(Y, float))
    i0 = np.clip(np.floor(fi).astype(int), 0, N - 2); j0 = np.clip(np.floor(fj).astype(int), 0, N - 2)
    a = fi - i0; b = fj - j0
    return (H[j0, i0] * (1 - a) * (1 - b) + H[j0, i0 + 1] * a * (1 - b) + H[j0 + 1, i0] * (1 - a) * b + H[j0 + 1, i0 + 1] * a * b)


# ------------------------------------------------------------------ 1. samples for the landscape readback check
rng = np.random.default_rng(SEED)
samples = []
named = {"tower_c": (0.0, -983.0), "tower_nw": (-32.0, -1028.0), "tower_se": (32.0, -938.0), "spawn": (0.0, -1000.0)}
pk = np.unravel_index(np.argmax(H), H.shape)
named["peak"] = (O + Q * pk[1], O + Q * pk[0])
lo = np.unravel_index(np.argmin(H), H.shape)
named["lowest"] = (O + Q * lo[1], O + Q * lo[0])
for k, (X, Y) in named.items():
    i, j = int(round((X - O) / Q)), int(round((Y - O) / Q))
    samples.append({"name": k, "i": i, "j": j, "x_cm": (O + Q * i) * 100, "y_cm": (O + Q * j) * 100, "z_cm": round(H[j, i] * 100, 3)})
for _ in range(200):
    i, j = int(rng.integers(0, N)), int(rng.integers(0, N))
    samples.append({"name": "rnd", "i": i, "j": j, "x_cm": (O + Q * i) * 100, "y_cm": (O + Q * j) * 100, "z_cm": round(H[j, i] * 100, 3)})
for s_ in samples:
    s_["w"] = {k: round(float(MASK[k][s_["j"], s_["i"]]), 4) for k in MASK}
json.dump({"n": N, "samples": samples}, open(f"{GEN}/terrain_samples.json", "w"), indent=0)
print("samples", len(samples))

# ------------------------------------------------------------------ 2. water planes
water = []
for w in T["water"]:
    p = np.asarray(w["polygon_m"], float)
    mn, mx = p.min(0) - 40.0, p.max(0) + 40.0
    mn = np.maximum(mn, O - 2000.0); mx = np.minimum(mx, -O + 2000.0)
    if w["name"].startswith("River") and p[:, 1].min() <= O + 1.0:
        mn[1] = O - 2600.0      # m2_world: rivers run on into the far terrain's filling channels north of the edge
    if w["name"] == "Sea":
        # m2_world: the sea runs to the horizon (60 km) south, east and west; the far terrain (SM_FarTerrain) keeps its
        # land above the water north of the extended coast, so the slab only shows where the far coast is sea
        mx = np.array([SEA_FAR_M, SEA_FAR_M]); mn[0] = -SEA_FAR_M
    water.append({"name": w["name"], "z_m": w["z_m"], "min_m": [float(mn[0]), float(mn[1])], "max_m": [float(mx[0]), float(mx[1])]})
json.dump(water, open(f"{GEN}/water.json", "w"), indent=1)
print("water", [(w["name"], w["min_m"], w["max_m"]) for w in water])

# ------------------------------------------------------------------ 3. forest scatter (m4_world: forest_gen.py)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forest_gen  # noqa: E402
forest_gen.run(H, MASK, T)


# ------------------------------------------------------------------ 4. texture means (linear) for the city material tints
def srgb_to_lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


TJ = json.load(open(f"{W}/textures/textures.json"))["textures"]
means = {}
for k, v in TJ.items():
    a = np.asarray(Image.open(f"{W}/textures/{v['maps']['albedo']}").convert("RGB").resize((256, 256))).astype(np.float64)
    r = np.asarray(Image.open(f"{W}/textures/{v['maps']['roughness']}").convert("L").resize((256, 256))).astype(np.float64) / 255.0
    means[k] = {"albedo_lin": [round(float(x), 4) for x in srgb_to_lin(a).reshape(-1, 3).mean(0)], "rough": round(float(r.mean()), 3)}
json.dump(means, open(f"{GEN}/tex_means.json", "w"), indent=1)
print("tex means", {k: v["albedo_lin"] for k, v in means.items()})
