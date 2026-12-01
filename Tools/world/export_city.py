"""Robot Jet World: export the film's city (city v7) for Unreal, in FINAL UE metres.

Run headless on the WORKING COPY only:
  memgate run --need 8 -- Blender -b --factory-startup Tools/world/_work/city_work.blend \
      --python Tools/world/export_city.py -- SourceArt/world/city
Never saves the .blend. FBX axes = Blender's (axis_forward 'Y', axis_up 'Z', metres): UE's FBX importer maps a file vertex
(x, y, z) to UE (x, -y, z). Every static mesh is written in that file space with the city offset applied, so after import
it sits at its final place with the actor at the origin. city_instances.json holds UE-space 3x4 matrices (already mirrored).
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
import ast
import json
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(ARGV[0] if ARGV else os.path.join(os.path.dirname(__file__), "..", "..", "SourceArt", "world", "city"))
ONLY = set(ARGV[1].split(",")) if len(ARGV) > 1 else None     # optional: "protos,cells,ground,banks,tower,json"
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
BUILD_CITY = f"{_RJ_HOME}/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blender_ultra/build_city.py"
OFF = -L.CITY_OFFSET_Y          # +950: Blender-space shift so that UE Y = -(y + 950)
CELL = 400.0
S = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))
REPORT = {"meshes": [], "warnings": []}
CONTACTS = {}                    # mesh -> sampled UE (x, y, z) of vertices with z < 0.25 (for verify_city.py)


def log(*a):
    print(f"[export_city {time.time() - T0:7.1f}s]", *a, flush=True)


def want(k):
    return ONLY is None or k in ONLY


# ============================================================================================== facade table (exact)
FACADE_STYLES_FALLBACK = [
    ("FAC_glass_blue", "curtain", (0.16, 0.18, 0.20), (0.20, 0.30, 0.40), 1.5, 4.0, 0.05, 0.24, 0.02, 0.85),
    ("FAC_glass_teal", "curtain", (0.20, 0.22, 0.22), (0.18, 0.32, 0.32), 1.6, 3.9, 0.06, 0.20, 0.03, 0.80),
    ("FAC_glass_dark", "curtain", (0.06, 0.06, 0.07), (0.10, 0.12, 0.15), 1.5, 4.2, 0.04, 0.26, 0.02, 0.90),
    ("FAC_glass_silver", "curtain", (0.55, 0.56, 0.57), (0.30, 0.34, 0.38), 3.0, 4.0, 0.06, 0.30, 0.05, 0.75),
    ("FAC_stone_beige", "punched", (0.62, 0.55, 0.45), (0.06, 0.07, 0.08), 3.2, 3.6, 0.27, 0.22, 0.18, 0.35),
    ("FAC_stone_grey", "punched", (0.50, 0.50, 0.48), (0.06, 0.07, 0.08), 2.8, 3.5, 0.25, 0.25, 0.17, 0.35),
    ("FAC_brick_red", "punched", (0.36, 0.17, 0.11), (0.05, 0.06, 0.07), 2.6, 3.3, 0.28, 0.25, 0.20, 0.30),
    ("FAC_brick_brown", "punched", (0.30, 0.21, 0.15), (0.05, 0.06, 0.07), 2.7, 3.4, 0.27, 0.25, 0.20, 0.30),
    ("FAC_concrete_white", "punched", (0.72, 0.71, 0.68), (0.07, 0.08, 0.10), 2.4, 3.6, 0.15, 0.18, 0.10, 0.45),
]
TOWER_GLASS = ("TOWER_glass", "curtain", (0.10, 0.11, 0.12), (0.16, 0.24, 0.32), 3.0, 4.0, 0.06, 0.24, 0.02, 0.88)


def facade_styles():
    try:
        src = open(BUILD_CITY).read()
        tree = ast.parse(src)
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "FACADE_STYLES":
                st = [tuple(x) if not isinstance(x, tuple) else x for x in ast.literal_eval(node.value)]
                if st != FACADE_STYLES_FALLBACK:
                    REPORT["warnings"].append("FACADE_STYLES in build_city.py differ from the fallback; using the file")
                return st, "build_city.py (parsed)"
    except Exception as e:  # noqa: BLE001
        REPORT["warnings"].append(f"could not parse build_city.py FACADE_STYLES: {e}")
    return FACADE_STYLES_FALLBACK, "fallback copy"


STYLES, STYLE_SRC = facade_styles()
STYLE_INDEX = {s[0]: i for i, s in enumerate(STYLES)}
STYLE_INDEX["TOWER_glass"] = 9
FACADE_SLOT = "M_Facade"


# ============================================================================================== mesh reading
def read_mesh(ob):
    """World-space (Blender) arrays of a mesh object: verts (n,3), loop_start, loop_total, loop_verts, mat names per poly,
    brand per poly."""
    me = ob.data
    nv, npoly, nl = len(me.vertices), len(me.polygons), len(me.loops)
    co = np.empty(nv * 3, np.float64); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mw = np.array(ob.matrix_world, np.float64)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    ls = np.empty(npoly, np.int64); me.polygons.foreach_get("loop_start", ls)
    lt = np.empty(npoly, np.int64); me.polygons.foreach_get("loop_total", lt)
    lv = np.empty(nl, np.int64); me.loops.foreach_get("vertex_index", lv)
    mi = np.empty(npoly, np.int64); me.polygons.foreach_get("material_index", mi)
    names = [m.name if m else "None" for m in me.materials] or ["None"]
    mats = np.array(names, dtype=object)[np.clip(mi, 0, len(names) - 1)]
    br = np.zeros(npoly, np.float64)
    for an in ("brand", "leafrand"):
        a = me.attributes.get(an)
        if a is not None and a.domain == "FACE" and len(a.data) == npoly:
            a.data.foreach_get("value", br)
            break
    return {"co": co, "ls": ls, "lt": lt, "lv": lv, "mats": mats, "brand": br, "name": ob.name}


def components(m):
    """Connected component id per polygon (label propagation + pointer jumping)."""
    nv = len(m["co"]); lab = np.arange(nv)
    lv, ls = m["lv"], m["ls"]
    if len(ls) == 0:
        return np.zeros(0, np.int64), lab
    poly_of_loop = np.repeat(np.arange(len(ls)), m["lt"])
    for _ in range(200):
        pmin = np.minimum.reduceat(lab[lv], ls)
        new = lab.copy()
        np.minimum.at(new, lv, pmin[poly_of_loop])
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    return lab[lv[ls]], lab


# ============================================================================================== buckets -> meshes
class Bucket:
    """Accumulates polygons (file-space verts) with per-poly material name and per-corner colour."""
    def __init__(self, name, collision, nanite, kind):
        self.name, self.collision, self.nanite, self.kind = name, collision, nanite, kind
        self.co, self.faces, self.mats, self.col = [], [], [], []
        self.nv = 0

    def add(self, co_file, faces, mats, cols):
        """co_file (n,3) file-space verts; faces: list of index tuples (local); mats: names; cols: (r, g) per face."""
        self.co.append(co_file)
        self.faces += [tuple(int(i) + self.nv for i in f) for f in faces]
        self.mats += list(mats); self.col += list(cols)
        self.nv += len(co_file)

    def build(self):
        co = np.concatenate(self.co, 0) if self.co else np.zeros((0, 3))
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(v) for v in co.tolist()], [], self.faces)
        me.update()
        names = sorted(set(self.mats), key=lambda s: (s != FACADE_SLOT, s))
        for n in names:
            mat = bpy.data.materials.get(n) or bpy.data.materials.new(n)
            me.materials.append(mat)
        idx = {n: i for i, n in enumerate(names)}
        me.polygons.foreach_set("material_index", [idx[n] for n in self.mats])
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        lt = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_total", lt)
        c = np.array([[r, g, 0.0, 1.0] for (r, g) in self.col], np.float32)
        ca.data.foreach_set("color", np.repeat(c, lt, 0).ravel())
        me.color_attributes.active_color = ca
        try:
            me.color_attributes.render_color_index = 0
        except Exception:  # noqa: BLE001
            pass
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def to_file(co_bl):
    """Blender world (m) -> FBX file space with the city offset (UE = (x, -y, z) of this)."""
    out = co_bl.copy(); out[:, 1] += OFF
    return out


def export_fbx(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, axis_forward="Y", axis_up="Z",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", global_scale=1.0,
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, colors_type="LINEAR",
                             use_triangles=False, bake_space_transform=False, add_leaf_bones=False,
                             path_mode="AUTO", embed_textures=False, use_custom_props=False, use_tspace=False)


def mesh_stats(ob):
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mw = np.array(ob.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    if len(co):
        lo, hi = co.min(0), co.max(0)
        # report bounds in UE metres
        bmin = [float(lo[0]), float(-hi[1]), float(lo[2])]; bmax = [float(hi[0]), float(-lo[1]), float(hi[2])]
    else:
        bmin = bmax = [0, 0, 0]
    return tris, len(me.vertices), bmin, bmax, [m.name for m in me.materials]


def write_bucket(b, sub="static"):
    if not b.faces:
        return None
    ob = b.build()
    d = os.path.join(OUT, sub); os.makedirs(d, exist_ok=True)
    fn = f"{b.name}.fbx"
    export_fbx(ob, os.path.join(d, fn))
    tris, nv, bmin, bmax, mats = mesh_stats(ob)
    co = np.concatenate(b.co, 0)
    low = co[co[:, 2] < 0.25]
    if len(low):
        pick = np.random.default_rng(1).choice(len(low), min(400, len(low)), replace=False)
        CONTACTS[b.name] = [[round(float(v[0]), 2), round(float(-v[1]), 2), round(float(v[2]), 3)] for v in low[pick]]
    rec = {"fbx": f"{sub}/{fn}", "mesh": b.name, "kind": b.kind, "collision": b.collision, "nanite": b.nanite,
           "tris": tris, "verts": nv, "bounds_min_m": [round(v, 2) for v in bmin], "bounds_max_m": [round(v, 2) for v in bmax],
           "materials": mats}
    REPORT["meshes"].append(rec)
    bpy.data.objects.remove(ob, do_unlink=True)
    return rec


def cell_key(X, Y):
    return (int(math.floor(X / CELL)), int(math.floor(Y / CELL)))


def cell_name(prefix, k):
    return f"{prefix}_x{k[0]:+03d}_y{k[1]:+03d}".replace("+", "p").replace("-", "m")


# ============================================================================================== static city geometry
def poly_loops(ls, lt):
    tot = int(lt.sum())
    return np.repeat(ls - np.concatenate([[0], np.cumsum(lt)[:-1]]), lt) + np.arange(tot)


def add_polys(bucket, m, pidx, facade=True, offset=True):
    """Append polygons pidx of mesh record m to the bucket (file space; facade slots merged, colours R brand G style)."""
    if len(pidx) == 0:
        return
    ls, lt = m["ls"][pidx], m["lt"][pidx]
    loops = poly_loops(ls, lt)
    vids = m["lv"][loops]
    uniq, inv = np.unique(vids, return_inverse=True)
    co = to_file(m["co"][uniq]) if offset else m["co"][uniq].copy()
    faces = np.split(inv, np.cumsum(lt)[:-1])
    mats, cols = [], []
    for k in pidx:
        nm = m["mats"][k]; br = float(m["brand"][k])
        if facade and nm in STYLE_INDEX:
            mats.append(FACADE_SLOT); cols.append((br, STYLE_INDEX[nm] / 10.0))
        else:
            mats.append(nm); cols.append((br, 0.0))
    bucket.add(co, faces, mats, cols)


def comp_boxes(m, comp_v, comp_p):
    """Per component: bbox in Blender world coords."""
    ids, inv = np.unique(comp_v, return_inverse=True)
    n = len(ids)
    lo = np.full((n, 3), np.inf); hi = np.full((n, 3), -np.inf)
    np.minimum.at(lo, inv, m["co"]); np.maximum.at(hi, inv, m["co"])
    pid = np.searchsorted(ids, comp_p)
    return ids, lo, hi, pid


def ue_xy(xb, yb):
    return xb, -yb + L.CITY_OFFSET_Y


def static_city():
    buckets = {}

    def B(prefix, key, collision, nanite, kind):
        nm = cell_name(prefix, key) if key is not None else prefix
        if nm not in buckets:
            buckets[nm] = Bucket(nm, collision, nanite, kind)
        return buckets[nm]

    lm = L.landmarks_ue()
    stats = {"blocks": 0, "far_boxes_kept": 0, "far_boxes_dropped": 0, "parapet_parts": 0, "landmark_parts": 0}
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    for ob in objs:
        n = ob.name
        is_bld = n.startswith("BLD_")
        is_far = n.startswith("FAR_")
        if not (is_bld or is_far):
            continue
        m = read_mesh(ob)
        comp_p, comp_v = components(m)
        ids, lo, hi, pid = comp_boxes(m, comp_v, comp_p)
        cxb = (lo[:, 0] + hi[:, 0]) / 2; cyb = (lo[:, 1] + hi[:, 1]) / 2
        X, Y = ue_xy(cxb, cyb)
        ymax_ue = -lo[:, 1] + L.CITY_OFFSET_Y
        dims = hi - lo
        keep = np.ones(len(ids), bool)
        landmark = n == "FAR_landmarks"
        if is_far and not landmark:
            keep = (np.maximum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) <= L.FAR_KEEP_ABS_X + 60.0) & (ymax_ue <= L.CITY_CLIP_Y)
            stats["far_boxes_kept"] += int(keep.sum()); stats["far_boxes_dropped"] += int((~keep).sum())
        par = (dims[:, 2] > 0.85) & (dims[:, 2] < 0.95) & (np.minimum(dims[:, 0], dims[:, 1]) > 0.35) & \
              (np.minimum(dims[:, 0], dims[:, 1]) < 0.45) & (lo[:, 2] > 1.0)
        if is_bld:
            stats["blocks"] += 1
        # group polygons per (kind, cell)
        groups = {}
        for ci in range(len(ids)):
            if not keep[ci]:
                continue
            if landmark:
                j = int(np.argmin([(X[ci] - a) ** 2 + (Y[ci] - b) ** 2 for a, b, _ in lm]))
                key = ("Bld", cell_key(lm[j][0], lm[j][1])); stats["landmark_parts"] += 1
            elif par[ci]:
                key = ("Parapet", cell_key(X[ci], Y[ci])); stats["parapet_parts"] += 1
            else:
                key = ("Bld", cell_key(X[ci], Y[ci]))
            groups.setdefault(key, []).append(ci)
        for (kind, ck), cis in groups.items():
            sel = np.nonzero(np.isin(pid, np.array(cis)))[0]
            if kind == "Parapet":
                b = B("SM_City_Parapet", ck, "RJ_Parapet", True, "parapets")
            else:
                b = B("SM_City_Bld", ck, "RJ_World", True, "buildings")
            add_polys(b, m, sel)
    log("blocks/far read", stats)

    # tower (whole objects)
    for n, (bn, col, kind) in {"TOWER_core": ("SM_City_Tower", "RJ_World", "tower"),
                               "TOWER_fins": ("SM_City_Tower", "RJ_World", "tower"),
                               "TOWER_roof_equipment": ("SM_City_Tower", "RJ_World", "tower"),
                               "TOWER_parapet": ("SM_City_TowerParapet", "RJ_Parapet", "parapets"),
                               "TOWER_beacons": ("SM_City_TowerBeacons", "None", "tower_lights")}.items():
        ob = bpy.data.objects.get(n)
        if ob is None:
            REPORT["warnings"].append(f"missing {n}"); continue
        m = read_mesh(ob)
        add_polys(B(bn, None, col, True, kind), m, np.arange(len(m["ls"])))

    # street meshes per cell (STREET_ground dropped: the 16 x 11 km asphalt box)
    street = {"STREET_tower_plaza": ("SM_City_Ground", "RJ_World", "ground"), "STREET_median": ("SM_City_Ground", "RJ_World", "ground"),
              "STREET_paint": ("SM_City_Decal", "None", "street_decals"), "STREET_manholes": ("SM_City_Decal", "None", "street_decals"),
              "STREET_signage": ("SM_City_Signs", "RJ_Prop", "street_props")}
    for ob in objs:
        n = ob.name
        spec = street.get(n) or (("SM_City_Signs", "RJ_Prop", "street_props") if n.startswith("BILLBOARD") else None)
        if spec is None:
            continue
        m = read_mesh(ob)
        comp_p, comp_v = components(m)
        ids, lo, hi, pid = comp_boxes(m, comp_v, comp_p)
        X, Y = ue_xy((lo[:, 0] + hi[:, 0]) / 2, (lo[:, 1] + hi[:, 1]) / 2)
        ck = np.array([cell_key(a, b) for a, b in zip(X, Y)])
        gsz = 2 if spec[2] == "ground" else 1          # ground pieces join the 800 m ground cells
        for key in set(map(tuple, ck.tolist())):
            sel_c = np.nonzero((ck[:, 0] == key[0]) & (ck[:, 1] == key[1]))[0]
            sel = np.nonzero(np.isin(pid, sel_c))[0]
            k2 = (key[0] // gsz, key[1] // gsz) if gsz > 1 else key
            add_polys(B(spec[0], k2, spec[1], spec[2] != "street_decals", spec[2]), m, sel)
    for n in ("STREET_ground", "RIVER_E", "RIVER_W", "EMBANK_E", "EMBANK_W"):
        if bpy.data.objects.get(n) is not None:
            REPORT.setdefault("dropped_objects", []).append(n)

    # generated: island / far-shore ground (asphalt, 100 m quads, z 0) + banks + quay (800 m cells)
    gb = GenBuf()
    rects = [(-L.ISLAND_X, L.ISLAND_X, L.ISLAND_Y[0], L.QUAY_Y),
             (L.FAR_SHORE_X[0], L.FAR_SHORE_X[1], L.FAR_SHORE_Y[0], L.QUAY_Y),
             (-L.FAR_SHORE_X[1], -L.FAR_SHORE_X[0], L.FAR_SHORE_Y[0], L.QUAY_Y)]
    for (lx, ly, lr) in lm:
        inside = any(r[0] <= lx <= r[1] and r[2] <= ly <= r[3] for r in rects)
        if not inside:
            e = lr * 1.0 + 25.0
            rects.append((lx - e, lx + e, ly - e, ly + e))
    for (x0, x1, y0, y1) in rects:
        xs = np.unique(np.concatenate([np.arange(math.ceil(x0 / 100) * 100, x1, 100.0), [x0, x1]]))
        ys = np.unique(np.concatenate([np.arange(math.ceil(y0 / 100) * 100, y1, 100.0), [y0, y1]]))
        for a, b in zip(xs[:-1], xs[1:]):
            for c, d in zip(ys[:-1], ys[1:]):
                gb.quad_ue(a, b, c, d, 0.0, "STREET_asphalt", cell_key((a + b) / 2, (c + d) / 2))
    z0, z1 = L.EMBANK_Z
    for s in (1, -1):
        for (a, b) in (L.EMBANK_ISLAND, L.EMBANK_SHORE):
            for yy0 in np.arange(L.RIVER_STRAIGHT_Y0, L.QUAY_Y, CELL):
                yy1 = min(yy0 + CELL, L.QUAY_Y)
                xa, xb = sorted((s * a, s * b))
                gb.box_ue(xa, xb, yy0, yy1, z0, z1, "STREET_sidewalk", cell_key((xa + xb) / 2, (yy0 + yy1) / 2))
    for (xa, xb) in ((-L.QUAY_X, -L.RIVER_X[1]), (-L.RIVER_X[0], L.RIVER_X[0]), (L.RIVER_X[1], L.QUAY_X)):
        for x0 in np.arange(xa, xb, CELL):
            x1 = min(x0 + CELL, xb)
            gb.box_ue(x0, x1, L.QUAY_Y, L.QUAY_Y + L.QUAY_W, z0, z1, "STREET_sidewalk", cell_key((x0 + x1) / 2, L.QUAY_Y))
    for key, (co, faces, mats) in gb.items():
        k2 = (key[0] // 2, key[1] // 2)
        B("SM_City_Ground", k2, "RJ_World", True, "ground").add(co, faces, mats, [(0.0, 0.0)] * len(faces))
    REPORT["static_stats"] = stats
    return buckets


class GenBuf:
    """Generated geometry in UE metres, written to file space (y -> -y) with outward winding preserved."""
    def __init__(self):
        self.d = {}

    def _get(self, key):
        return self.d.setdefault(key, ([], [], []))

    def quad_ue(self, x0, x1, y0, y1, z, mat, key):
        co, faces, mats = self._get(key)
        # file space y = -Y ; build CCW-from-above in file space (normal +Z)
        fy0, fy1 = -y1, -y0
        b = sum(len(c) for c in co)
        co.append(np.array([(x0, fy0, z), (x1, fy0, z), (x1, fy1, z), (x0, fy1, z)], np.float64))
        faces.append((b, b + 1, b + 2, b + 3)); mats.append(mat)

    def box_ue(self, x0, x1, y0, y1, z0, z1, mat, key):
        co, faces, mats = self._get(key)
        fy0, fy1 = -y1, -y0
        b = sum(len(c) for c in co)
        co.append(np.array([(x0, fy0, z0), (x1, fy0, z0), (x1, fy1, z0), (x0, fy1, z0),
                            (x0, fy0, z1), (x1, fy0, z1), (x1, fy1, z1), (x0, fy1, z1)], np.float64))
        q = lambda *k: tuple(b + i for i in k)
        for f in (q(4, 5, 6, 7), q(0, 1, 5, 4), q(2, 3, 7, 6), q(3, 0, 4, 7), q(1, 2, 6, 5), q(0, 3, 2, 1)):
            faces.append(f); mats.append(mat)

    def items(self):
        for k, (co, faces, mats) in self.d.items():
            yield k, (np.concatenate(co, 0), faces, mats)


# ============================================================================================== protos + instances
PROTO_COLL = {"ROOF": "RJ_Prop", "TREE": "RJ_Prop", "LAMP": "RJ_Prop", "CAR": "RJ_Prop", "FURN": "RJ_Prop"}


def proto_class(n):
    """(collision, cull_m, nanite, family) per proto (SPEC 2.8)."""
    if n.startswith("rp_"):
        big = n in ("rp_03_water_tower", "rp_04_bulkhead")
        return ("RJ_World" if big else "RJ_Prop"), (3000 if big else 1200), True, "roof_prop"
    if n.startswith("tree_"):
        return ("None" if n.endswith("_pit") else "RJ_Prop"), (600 if n.endswith("_pit") else 3000), True, "tree"
    if n == "streetlight":
        return "RJ_Prop", 1500, True, "lamp"
    if n == "trafficlight":
        return "RJ_Prop", 1500, True, "signal"
    if n.startswith("car_"):
        return ("None" if n.endswith("_parts") else "RJ_Prop"), 1500, True, "car"
    if n.startswith("fu_"):
        return "RJ_Prop", 500, True, "furniture"
    return "RJ_Prop", 1000, True, "other"


def ue_matrix(mbl):
    """Blender world matrix -> UE 3x4 row-major list (mirror Y, city offset)."""
    T = Matrix.Translation((0.0, OFF, 0.0))
    M = S @ T @ mbl @ S
    return [round(M[r][c], 5) if c < 3 else round(M[r][c], 4) for r in range(3) for c in range(4)]


def proto_objects():
    out = {}
    for c in bpy.data.collections:
        if c.name.startswith("PROTO_"):
            for o in c.objects:
                if o.type == "MESH":
                    out[o.name] = o
    return out


def gather_instances():
    sc = bpy.context.scene
    sc.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    groups = {}
    for inst in dg.object_instances:
        if not inst.is_instance:
            continue
        proto = inst.object.original.name
        par = inst.parent.original if inst.parent else None
        pn = par.name if par else ""
        if pn == "ROOF_props":
            g = "film_roof_props"
        elif pn == "TOWER_roof_props":
            g = "film_tower_roof_props"
        elif pn == "STREET_furniture":
            g = "film_furniture"
        elif pn.startswith("tree_"):
            g = "film_trees"
        elif pn.startswith("lamp_"):
            g = "film_lamps"
        elif pn.startswith("tl"):
            g = "film_signals"
        elif par is not None and any(c.name == "CITY_TRAFFIC" for c in par.users_collection):
            anim = bool(par.animation_data and par.animation_data.action)
            g = "film_traffic_f1" if anim else "film_parked_cars"
        else:
            g = "film_other"
        groups.setdefault((proto, g), []).append(inst.matrix_world.copy())
    return groups


# ---------------------------------------------------------------------------------------------- procedural dressing
def block_rows():
    rows = [(-92.0, 150.0)]
    y = 168.0
    while y < 1400:
        rows.append((y, y + 62.0)); y += 80.0
    k = 1
    while True:
        top = -110.0 - 80 * (k - 1); bot = -92.0 - 80 * k
        if bot < -3300:
            break
        rows.append((bot, top)); k += 1
    return sorted(rows)


COLS = [(18.0, 256.0), (284.0, 526.0), (554.0, 760.0)]
AVE_GAPS = [(256.0, 284.0), (526.0, 554.0)]
TREE_SPECIES = 4


def dressing(film_groups):
    """Lamps every 40 m at the kerb (arm over the road), trees on the 6 m sidewalks of the side avenues, parked cars at the
    kerb of the side avenues and cross streets. Blender-space matrices; flagged dressing."""
    rng = random.Random(4065)
    rows = block_rows()
    gaps = [(a[1], b[0]) for a, b in zip(rows[:-1], rows[1:])]          # cross streets (y0 < y1), 18 m
    ylo, yhi = rows[0][0], rows[-1][1]
    out = {}

    def put(proto, g, x, y, z, rz, sc=1.0):
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((sc, sc, sc, 1.0))
        out.setdefault((proto, g), []).append(M)

    def in_row(y, margin):
        return any(r0 + margin <= y <= r1 - margin for r0, r1 in rows)

    # film parked-car headings (angle of local +X) at the east (x>0) and west (x<0) kerbs of the main avenue
    def yaw_of(M):
        return math.atan2(M[1][0], M[0][0])
    east = [yaw_of(M) for (p, g), Ms in film_groups.items() if g == "film_parked_cars" and not p.endswith("_parts")
            for M in Ms if M[0][3] > 10]
    west = [yaw_of(M) for (p, g), Ms in film_groups.items() if g == "film_parked_cars" and not p.endswith("_parts")
            for M in Ms if M[0][3] < -10]
    def circ_mode(a):
        if not a:
            return None
        v = np.round(np.array(a) / (math.pi / 2)) % 4
        return float(np.bincount(v.astype(int)).argmax() * (math.pi / 2))
    yE = circ_mode(east); yW = circ_mode(west)
    if yE is None or yW is None:
        yE, yW = math.pi / 2, -math.pi / 2
        REPORT["warnings"].append("no film parked cars found to copy headings; using +-90 deg")
    REPORT["parked_heading_bl"] = {"east_kerb_rotz_deg": math.degrees(yE), "west_kerb_rotz_deg": math.degrees(yW)}
    kinds = [("sedan", 0.40), ("suv", 0.27), ("taxi", 0.14), ("van", 0.15), ("bus", 0.04)]

    def car(x, y, rz, g):
        k = rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
        rz += math.radians(rng.uniform(-1.5, 1.5))
        put(f"car_{k}", g, x, y, 0.0, rz); put(f"car_{k}_parts", g, x, y, 0.0, rz)

    n = {"lamps": 0, "trees": 0, "cars": 0}
    for s in (1, -1):
        for (a0, a1) in AVE_GAPS:
            xlo, xhi = sorted((s * a0, s * a1))
            wide_hi = (s > 0)            # the 6 m sidewalk is on the kerb away from the main avenue
            # lamps both kerbs, 40 m, staggered 20 m
            for kerb, x, rz, off in ((0, xlo - 0.6, 0.0, 0.0), (1, xhi + 0.6, math.pi, 20.0)):
                y = ylo + 10.0 + off
                while y < yhi - 5:
                    if in_row(y, 3.0):
                        put("streetlight", "dress_lamps", x, y, 0.15, rz); n["lamps"] += 1
                    y += 40.0
            # trees on the wide kerb, every 16 m, not within 6 m of a lamp of that kerb
            tx = (xhi + 2.6) if wide_hi else (xlo - 2.6)
            loff = 20.0 if wide_hi else 0.0
            y = ylo + 8.0
            while y < yhi - 5:
                dl = (y - (ylo + 10.0 + loff)) % 40.0
                if in_row(y, 5.0) and min(dl, 40.0 - dl) > 6.0:
                    sp = rng.randrange(TREE_SPECIES); rz = rng.uniform(0, 2 * math.pi); sc = rng.uniform(0.85, 1.15)
                    for part in ("wood", "leaves", "pit"):
                        put(f"tree_{sp}_{part}", "dress_trees", tx, y, 0.15, rz, sc)
                    n["trees"] += 1
                y += 16.0
            # parked cars both lanes (kerb + 1.25 m), 7 m slots, 28 % occupancy, not near intersections
            for x, rz in ((xlo + 1.25, yW), (xhi - 1.25, yE)):
                y = ylo + 6.0
                while y < yhi - 6:
                    if in_row(y, 6.0) and rng.random() < 0.28:
                        car(x + rng.uniform(-0.1, 0.1), y, rz, "dress_parked_cars"); n["cars"] += 1
                    y += 7.0
    # cross streets: lamps on both kerbs every 40 m (staggered), parked cars 10 %
    spans = [(s * a, s * b) for s in (1, -1) for (a, b) in COLS]
    for (g0, g1) in gaps:
        for (p, q) in spans:
            x0, x1 = sorted((p, q))
            x0 = max(x0, 30.0) if x0 >= 0 else x0
            x1 = min(x1, -30.0) if x1 <= 0 else x1
            if x1 - x0 < 20:
                continue
            for y, rz, off in ((g0 - 0.6, math.pi / 2, 0.0), (g1 + 0.6, -math.pi / 2, 20.0)):
                x = x0 + 6.0 + off
                while x < x1 - 6.0:
                    put("streetlight", "dress_lamps", x, y, 0.15, rz); n["lamps"] += 1
                    x += 40.0
            for y, rz in ((g0 + 1.25, yW + math.pi / 2), (g1 - 1.25, yE + math.pi / 2)):
                x = x0 + 8.0
                while x < x1 - 8.0:
                    if rng.random() < 0.10:
                        car(x, y + rng.uniform(-0.1, 0.1), rz, "dress_parked_cars"); n["cars"] += 1
                    x += 7.0
    REPORT["dressing_counts"] = n
    return out


def export_protos(protos):
    recs = []
    d = os.path.join(OUT, "protos"); os.makedirs(d, exist_ok=True)
    for name, ob in sorted(protos.items()):
        m = read_mesh(ob)
        b = Bucket(name, *proto_class(name)[0:1], proto_class(name)[2], "proto")
        add_polys(b, m, np.arange(len(m["ls"])), facade=False, offset=False)
        mo = b.build()
        export_fbx(mo, os.path.join(d, f"{name}.fbx"))
        tris, nv, bmin, bmax, mats = mesh_stats(mo)
        col, cull, nan, fam = proto_class(name)
        recs.append({"fbx": f"protos/{name}.fbx", "mesh": name, "kind": "proto", "family": fam, "collision": col,
                     "nanite": nan, "cull_m": cull, "tris": tris, "verts": nv, "materials": mats,
                     "local_bounds_min_m": [round(v, 3) for v in bmin], "local_bounds_max_m": [round(v, 3) for v in bmax],
                     "vertex_color": "R = " + ("leafrand" if "leaves" in name else "brand") + " (face attribute), G = 0"})
        bpy.data.objects.remove(mo, do_unlink=True)
    return recs


# ============================================================================================== materials
def mat_constants(names):
    out = {}
    for n in sorted(names):
        if n == FACADE_SLOT:
            continue
        m = bpy.data.materials.get(n)
        if m is None:
            out[n] = {"missing": True}; continue
        e = {"viewport_color": [round(c, 4) for c in m.diffuse_color[:3]]}
        p = None
        if m.node_tree:
            p = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
        if p is not None:
            for key, sock in (("base_color", "Base Color"), ("roughness", "Roughness"), ("metallic", "Metallic"),
                              ("emission_color", "Emission Color"), ("emission_strength", "Emission Strength"),
                              ("coat", "Coat Weight"), ("alpha", "Alpha"), ("ior", "IOR")):
                s = p.inputs.get(sock)
                if s is None:
                    continue
                if s.is_linked:
                    e[key] = "procedural"
                else:
                    v = s.default_value
                    e[key] = [round(x, 4) for x in v[:3]] if hasattr(v, "__len__") else round(float(v), 4)
            e["node_count"] = len(m.node_tree.nodes)
        if e.get("base_color") == "procedural":
            e["base_color_fallback"] = e["viewport_color"]
        out[n] = e
    return out


def materials_json(used):
    styles = []
    for i, st in enumerate(list(STYLES) + [TOWER_GLASS]):
        name, kind, wall, tint, bay, flr, wu, wv0, wv1, metal = st
        styles.append({"index": i, "g_value": round(i / 10.0, 2), "name": name, "kind": kind, "wall_rgb": list(wall),
                       "glass_rgb": list(tint), "bay_m": bay, "floor_m": flr, "win_u": wu, "win_v0": wv0, "win_v1": wv1,
                       "metal": metal})
    return {
        "source": f"FACADE_STYLES from {STYLE_SRC} ({BUILD_CITY}); TOWER_glass from build_city.py:1105-1106",
        "facade_material": {
            "slot": FACADE_SLOT,
            "vertex_color": "LINEAR. R = 'brand' (per building 0..1), G = style index / 10 (decode round(G * 10); 0..9), "
                            "B = 0, A = 1. Non-facade slots carry R = brand, G = 0.",
            "coordinates": "The film's facade math runs in Blender object space = Blender world (block objects at the "
                           "origin). From UE world metres: x_bl = X, y_bl = -(Y + 950), z = Z. "
                           "So h = x_bl + y_bl = X - Y - 950.",
            "grid": "gsc = 0.88 + 0.3 * brand; u = h / (gsc * bay); v = z / (gsc * floor); fu = frac(u), fv = frac(v); "
                    "window = band(fu, win_u, 1 - win_u) * band(fv, win_v0, 1 - win_v1)",
            "ground_floor": "z < 4.6 m: storefront bays 4 m: band(frac(h / 4), 0.05, 0.95) * band(z, 0.35, 3.9); shop "
                            "interiors emissive (strip 2.5 at z 3.25-3.45; ~85 % of shops lit, 0.25-0.4 elsewhere), "
                            "emission colour (1.0, 0.82, 0.6)",
            "wall_tint_by_brand": "ramp brand 0 -> (0.85, 0.85, 0.85), 0.5 -> (1, 1, 1), 1 -> (1.12, 1.08, 1.02) multiplied on wall_rgb",
            "punched": "brick (names *brick*: width 0.223, row 0.073, mortar 0.008, mortar colour (0.42, 0.40, 0.37)) or "
                       "ashlar (width 1.20, row 0.60, mortar 0.006, (0.40, 0.39, 0.36)) in (h, z) space, faded to the flat "
                       "colour between 45 and 75 m view distance; window frame colour by brand < 0.455 -> (0.70, 0.69, 0.66) "
                       "else (0.06, 0.055, 0.05); glass (0.10, 0.13, 0.17) mixed with a dark interior; sills/lintels "
                       "(0.66, 0.64, 0.60), string course every 4 floors; wall roughness 0.8, metal 0 (glass 0.57-0.63)",
            "curtain": "mullion frame = 1 - band(fu, win_u, 1 - win_u) plus transoms at fv = win_v0 and fv > 0.988, "
                       "frame colour = wall_rgb; glass = mix(glass_rgb, interior x 0.35, 0.45); spandrel fv < win_v0 "
                       "darker; glass metallic = metal - 0.03 + 0.06 rnd, roughness 0.06-0.10; frame roughness 0.35, metal 0.6",
            "interior": "per window cell white noise: dark (0.027-0.033), blinds on ~8 % (greys 0.35-0.55), curtains ~4 % "
                        "(0.36-0.50); no lit windows in daylight (v7)",
            "grime": "vertical streaks (noise of (3h, 13 brand, 0.06 z)) darken up to 16 % punched / 8 % curtain; base "
                     "band darker up to 30 % below ~3.5-7.5 m",
            "bump": "0.6 punched / 0.25 curtain, distance 0.08 (windows recessed)",
        },
        "styles": styles,
        "materials": mat_constants(used),
        "notes": "All city materials in Blender are procedural (no images, no UVs). Use world-aligned CC0 textures "
                 "(SourceArt/world/textures) for asphalt / sidewalk / roofs; car paint colour from PerInstanceRandom "
                 "(8 film paints, build_city.py CAR_COLOURS); leaves hue +-0.04 from vertex R (leafrand).",
    }


# ============================================================================================== main
def main():
    log("out", OUT, "styles from", STYLE_SRC)
    for o in list(bpy.context.scene.objects):
        o.select_set(False)
    protos = proto_objects()
    used = set()
    meshes = []
    if want("cells"):
        buckets = static_city()
        log("buckets", len(buckets))
        for nm in sorted(buckets):
            b = buckets[nm]
            used |= set(b.mats)
            sub = {"buildings": "buildings", "parapets": "parapets", "ground": "ground"}.get(b.kind, "street")
            if b.kind in ("tower", "tower_lights"):
                sub = "tower"
            write_bucket(b, sub)
        meshes += REPORT["meshes"]
        log("static meshes written", len(REPORT["meshes"]))
    if want("protos"):
        precs = export_protos(protos)
        meshes += precs
        for r in precs:
            used |= set(r["materials"])
        log("protos written", len(precs))
    if want("json"):
        film = gather_instances()
        dress = dressing(film)
        inst = []
        tot = {"film": 0, "dressing": 0}
        for (proto, g), Ms in sorted(list(film.items()) + list(dress.items())):
            col, cull, nan, fam = proto_class(proto)
            dr = g.startswith("dress_")
            inst.append({"proto": proto, "fbx": f"protos/{proto}.fbx", "collision": col, "cull_m": cull, "group": g,
                         "family": fam, "dressing": dr, "optional": g == "film_traffic_f1",
                         "count": len(Ms), "transforms": [ue_matrix(M) for M in Ms]})
            tot["dressing" if dr else "film"] += len(Ms)
        missing = sorted(set(protos) - {e["proto"] for e in inst})
        if missing:
            REPORT["warnings"].append(f"protos without instances: {missing}")
        with open(os.path.join(OUT, "city_instances.json"), "w") as f:
            json.dump(inst, f, separators=(",", ":"))
        REPORT["instances"] = tot
        REPORT["instance_groups"] = {f"{e['group']}/{e['proto']}": e["count"] for e in inst}
        log("instances", tot)
    if want("cells") and want("protos"):
        with open(os.path.join(OUT, "city_meshes.json"), "w") as f:
            json.dump({"units": "metres; FBX axes forward Y, up Z (Blender's); UE import maps (x, y, z) -> (x, -y, z)",
                       "import": {"generate_lightmap_uvs": False, "vertex_color": "Replace (linear, no sRGB)",
                                  "distance_fields": True, "combine_meshes": True, "transform_vertex_to_absolute": True,
                                  "collision": "simple box/convex per proto; complex-as-simple for buildings/tower/ground"},
                       "meshes": meshes}, f, indent=1)
        with open(os.path.join(OUT, "city_materials.json"), "w") as f:
            json.dump(materials_json(used), f, indent=1)
    if CONTACTS:
        with open(os.path.join(OUT, "_ground_contacts.json"), "w") as f:
            json.dump(CONTACTS, f, separators=(",", ":"))
    with open(os.path.join(OUT, "_export_report.json"), "w") as f:
        json.dump({k: v for k, v in REPORT.items() if k != "meshes"}, f, indent=1)
    log("DONE", json.dumps(REPORT.get("warnings")))


main()
