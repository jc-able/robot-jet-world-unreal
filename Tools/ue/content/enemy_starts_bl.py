"""P44 enemy spawn points, picked OFFLINE from the city's own export (headless Blender, --factory-startup, via memgate):
the editor commandlet's line traces only see the landscape (the city's Nanite static meshes have no physics state in a fresh
-run=pythonscript session; see _out/probe_spawn_trace.json), so the roofs and streets are found here by BVH ray casts on
SourceArt/world/city (buildings, parapets, ground, tower) + the instance positions of city_instances.json.
Writes Tools/ue/content/_out/enemy_starts.json (UE metres) that place_enemy_starts.py places on L_World.
Run: Tools/memgate_opt.sh run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
       --python Tools/ue/content/enemy_starts_bl.py
Rules (SPEC v3 7.4: 2 air over the city, 2 roofs, 2 streets; EnemyRespawnMinDist 1.5 km from the tower-roof spawn):
- roof   : 9 rays at +-12 m all hit a roof face (normal z > 0.95) within 0.6 m of each other, >= 25 m up, no city instance
           (roof props, water towers) within 16 m, open sky (relaxed tiers +-9 m / 11 m, +-7 m / 8 m when a zone has
           no such roof); start z = roof + 4.05 m.
- street : 9 rays at +-10 m hit the ground (z <= 0.3 m), 4 horizontal 30 m rays at 3 m clear of buildings, no instance
           (cars, trees, lamps, signals, furniture) within 12 m; start z = ground + 4.05 m.
- air    : 450 m above the highest hit in a +-60 m square."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, json, math, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

R = f"{RJ_ROOT}"
CITY = f"{R}/SourceArt/world/city"
OUT = f"{R}/Tools/ue/content/_out/enemy_starts.json"
SPAWN = (0.0, -1000.0)
ZONES = {"roof": [((-700, 700), (600, 1700), (0, 1000)), ((-700, 700), (-3400, -2600), (0, -2900))],
         "street": [((-700, 700), (600, 1700), (0, 900)), ((-700, 700), (-3400, -2600), (0, -2800))]}
AIR = [(250.0, 1300.0), (-250.0, -3000.0)]
AIR_AGL = 450.0
log = []


def L(*a):
    s = " ".join(str(x) for x in a)
    log.append(s)
    print("ESTARTS", s, flush=True)


meshes = json.load(open(f"{CITY}/city_meshes.json"))["meshes"]


def overlaps(m, pad=200.0):
    """keep the meshes whose UE bounds touch the zones (plus the tower for calibration)"""
    if m["kind"] == "tower":
        return True
    if m["kind"] not in ("buildings", "parapets", "ground"):
        return False
    mn, mx = m["bounds_min_m"], m["bounds_max_m"]
    for zl in ZONES.values():
        for (x0, x1), (y0, y1), _ in zl:
            if mn[0] <= x1 + pad and mx[0] >= x0 - pad and mn[1] <= y1 + pad and mx[1] >= y0 - pad:
                return True
    for ax, ay in AIR:
        if mn[0] <= ax + 100 and mx[0] >= ax - 100 and mn[1] <= ay + 100 and mx[1] >= ay - 100:
            return True
    return False


bpy.ops.wm.read_factory_settings(use_empty=True)
sel = [m for m in meshes if overlaps(m)]
L("importing", len(sel), "of", len(meshes))
for m in sel:
    bpy.ops.import_scene.fbx(filepath=f"{CITY}/{m['fbx']}", axis_forward="Y", axis_up="Z")
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
dg = bpy.context.evaluated_depsgraph_get()
verts, polys = [], []
for o in objs:
    me = o.evaluated_get(dg).to_mesh()
    mw = o.matrix_world
    base = len(verts)
    verts.extend(mw @ v.co for v in me.vertices)
    polys.extend([base + i for i in p.vertices] for p in me.polygons)
    o.evaluated_get(dg).to_mesh_clear()
bvh = BVHTree.FromPolygons(verts, polys)
L("bvh verts", len(verts), "polys", len(polys))
# calibration: the tower's Blender bbox vs its UE bounds (x, y) -> sign of y
tw = next(o for o in objs if o.name.startswith("SM_City_Tower") and "Parapet" not in o.name and "Beacon" not in o.name)
bb = [tw.matrix_world @ Vector(c) for c in tw.bound_box]
cy = (min(v.y for v in bb) + max(v.y for v in bb)) / 2
SY = 1.0 if abs(cy - (-983.0)) < abs(cy - 983.0) else -1.0          # UE tower centre y = -983 m
L("tower blender centre y", round(cy, 2), "-> UE y = %+d * blender y" % SY, "top z", round(max(v.z for v in bb), 2))


def ray(x, y, z0=1500.0, z1=-50.0):
    """UE metres in, hit (z, normal z) out"""
    o = Vector((x, SY * y, z0))
    hit = bvh.ray_cast(o, Vector((0, 0, -1)), z0 - z1)
    if hit[0] is None:
        return None
    return hit[0].z, abs(hit[1].z)


def hray(x, y, z, dx, dy, dist):
    hit = bvh.ray_cast(Vector((x, SY * y, z)), Vector((dx, SY * dy, 0)).normalized(), dist)
    return hit[0] is not None


inst = json.load(open(f"{CITY}/city_instances.json"))
pts = []
for e in inst:
    for T in e["transforms"]:
        pts.append((T[3], T[7], T[11], e["group"]))
L("instances", len(pts))


def near_instance(x, y, r, zmin=None, zmax=None):
    for px, py, pz, g in pts:
        if abs(px - x) < r and abs(py - y) < r and math.hypot(px - x, py - y) < r:
            if zmin is not None and pz < zmin:
                continue
            if zmax is not None and pz > zmax:
                continue
            return g
    return None


def square(x, y, h):
    hits = []
    for dx in (-h, 0, h):
        for dy in (-h, 0, h):
            r = ray(x + dx, y + dy)
            if r is None:
                return None
            hits.append(r)
    zs = [z for z, _ in hits]
    if min(n for _, n in hits) < 0.95 or max(zs) - min(zs) > 0.6:
        return None
    return hits[4][0]


def pick(kind, zone):
    """roofs: strict first (+-12 m flat, no instance within 16 m), then relaxed tiers (+-9 / 11 m, +-7 / 8 m)"""
    if kind == "roof":
        for half, clear in ((12.0, 16.0), (9.0, 11.0), (7.0, 8.0)):
            p = pick1(kind, zone, half, clear)
            if p:
                p["tier"] = [half, clear]
                return p
        return None
    return pick1(kind, zone, 10.0, 12.0)


def pick1(kind, zone, half, clear):
    (x0, x1), (y0, y1), (tx, ty) = zone
    step = 5.0
    cand = [(x0 + i * step, y0 + j * step) for i in range(int((x1 - x0) / step) + 1) for j in range(int((y1 - y0) / step) + 1)]
    cand.sort(key=lambda p: (p[0] - tx) ** 2 + (p[1] - ty) ** 2)
    n = 0
    for x, y in cand:
        d = math.hypot(x - SPAWN[0], y - SPAWN[1])
        if not 1600.0 <= d <= 2600.0:
            continue
        n += 1
        if kind == "roof":
            z = square(x, y, half)
            if z is None or z < 25.0:
                continue
            if ray(x, y, z0=z + 200.0, z1=z + 1.0) is not None:    # something above the roof point
                continue
            g = near_instance(x, y, clear, zmin=z - 5.0)
            if g:
                continue
        else:
            z = square(x, y, half)
            if z is None or z > 0.3:
                continue
            if any(hray(x, y, z + 3.0, dx, dy, 30.0) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            if near_instance(x, y, clear):
                continue
        L(kind, zone[2], half, clear, "tested", n, "->", (x, y, round(z, 2)))
        return {"x": x, "y": y, "z": round(z, 3), "tested": n}
    L(kind, zone[2], half, clear, "tested", n, "-> none")
    return None


def yaw_to_spawn(x, y):
    return round(math.degrees(math.atan2(SPAWN[1] - y, SPAWN[0] - x)), 1)


out = {"units": "UE metres; loc_m = feet (roof / street) or body (air); actor_loc_m = PlayerStart location (+4.05 m on the ground)",
       "made_by": "Tools/ue/content/enemy_starts_bl.py", "starts": []}
for kind, tag in (("roof", "EnemyRoof"), ("street", "EnemyStreet")):
    for i, zone in enumerate(ZONES[kind]):
        p = pick(kind, zone)
        if p:
            out["starts"].append({"tag": tag, "label": f"PlayerStart_{tag}_{i + 1}", "loc_m": [p["x"], p["y"], p["z"]],
                                  "actor_loc_m": [p["x"], p["y"], round(p["z"] + 4.05, 3)], "yaw_deg": yaw_to_spawn(p["x"], p["y"]),
                                  "dist_spawn_km": round(math.hypot(p["x"] - SPAWN[0], p["y"] - SPAWN[1]) / 1000, 2),
                                  "tier": p.get("tier")})
for i, (x, y) in enumerate(AIR):
    zs = [r[0] for r in (ray(x + dx, y + dy) for dx in (-60, 0, 60) for dy in (-60, 0, 60)) if r]
    top = max(zs) if zs else 0.0
    out["starts"].append({"tag": "EnemyAir", "label": f"PlayerStart_EnemyAir_{i + 1}", "loc_m": [x, y, round(top + AIR_AGL, 2)],
                          "actor_loc_m": [x, y, round(top + AIR_AGL, 2)], "yaw_deg": yaw_to_spawn(x, y), "below_top_m": round(top, 2),
                          "dist_spawn_km": round(math.hypot(x - SPAWN[0], y - SPAWN[1]) / 1000, 2)})
# check: the tower roof and the Street start (known UE heights 240 m / 0 m)
out["calibration"] = {"tower_roof_ray_z": ray(0.0, -1000.0), "street_start_ray_z": ray(7.8, -913.0)}
out["log"] = log
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, "w"), indent=1)
L("wrote", OUT, len(out["starts"]), "starts")
