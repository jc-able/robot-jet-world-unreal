"""patch_tyres_glass.py - round tyres + car glass, a patch step EVERY car export goes through (Lambo finish round, role
carmesh; the look role's findings in docs/status/lambo_look.md: the Tripo tyres wobble when spun, the side windows are open
holes, the windshield / rear glass read as mottled light grey).

  memgate.py run --need 6 -- Blender -b --factory-startup --python-exit-code 1 \
      --python Tools/blender/car/export/patch_tyres_glass.py -- <tag>

Reads   SourceArt/car/export/<tag>/RJ_Character.fbx, wheels.json, clips/A_CarPose.fbx, verify/_data/parts.json,
        textures/T_MS_Car<id>_basecolor.jpg (all read only: the export scripts and their outputs are never changed)
Writes  SourceArt/car/export/<tag>/patched/RJ_Character.fbx (same skeleton, bones and bind; the stage meshes patched) and
        SourceArt/car/export/<tag>/patched/patch_report.json (every number below; the checks: patch_checks.py)

1. Tyres (wheels.json stage_hubs; default the vehicle stage only: the C++ spins wheel part bones in Drive only,
   ARJCarCharacter::FillWheelPose; RJ_PATCH_TYRE_STAGES=32,34 adds more). Per wheel: the runtime spin axis = the first
   member part's part_axle through its part_hub_cm (UE bone space -> Blender bone space -> bind armature space, cm). Every
   member-part face whose vertices all lie outside R_cut (the tyre zone above the rim lip) is deleted; a revolved tyre
   replaces it: a closed rounded-box profile (tread radius = wheels.json radius_cm, so the contact radius is unchanged;
   sidewall planes = the Tripo tyre's axial extent p0.5 / p99.5 + 0.3 cm, so the kept rim lip bits stay inside it; the
   shoulders rounded; the floor below the cut) lathed about that axis in N_SEG (72) segments, skinned 100 % to the member
   part that carried most of the deleted tyre (the runtime spins every member part about the same axis), slot MS_CarTyre.
   A surface of revolution about the spin axis cannot wobble. The Tripo rim and spokes are kept.
2. Glass (the vehicle stage, posed at A_CarPose's hold): slot MS_CarGlass (a child of the car master in Unreal, so StageFade
   works on it; created by Tools/ue/content/look_car.py)
   a. the windshield and the rear window: the low-saturation faces (5.3 paint is saturated teal) of the largest smooth
      region facing forward-up above the hood / facing rearward behind the cabin; their bright baked patches included;
      moved to MS_CarGlass (no new geometry, they keep their skin)
   b. the side windows: open holes in the Tripo mesh. Rays from each side on a 1 cm grid over the greenhouse: an opening =
      a connected set of rays that pass the near side's skin (first hit deeper than 45 % of the half width), closed above by
      the roof. A panel fills it: x(y, z) = the harmonic (membrane) surface through the frame's skin around the opening,
      0.8 cm inside the skin, reaching 3 cm under the frame on every side (no gap), both faces (outward + inward layer),
      skinned rigidly to the part bone that owns most of the opening's lower frame (the door), so it moves with the door
      through the fold; posed -> bind through that bone's A_CarPose pose.
Everything else in the FBX is the export's own: the importer / exporter round trip (FBX_COMMON of export_tools/rj_skeleton)
keeps the skeleton to < 0.001 cm (patch_checks.py measures it)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TAG = (ARGV[0] if ARGV else os.environ.get("RJ_CAR_TAG", "")).strip()
if not TAG:
    raise SystemExit("usage: ... --python patch_tyres_glass.py -- <tag>")
ROOT = f"{RJ_ROOT}"
CH = f"{ROOT}/SourceArt/car/export/{TAG}"
OUT = f"{CH}/patched"
assert (OUT + "/").startswith(f"{ROOT}/SourceArt/car/export/") and os.path.isdir(CH), CH
os.environ.setdefault("RJ_CHAR_CONFIG", f"car_{TAG}.json")
os.environ["RJ_ALLOW_GAME_OUT"] = "1"                       # as car_export_lib: the config's paths.out is SourceArt/car/export
sys.path.insert(0, os.path.expanduser("~/MiamiBlueTransformer/07_chain/export_tools"))
import rj_skeleton as rj                                     # noqa: E402  (FBX_COMMON: the export's own exporter settings)

N_SEG = int(os.environ.get("RJ_PATCH_SEGMENTS", "72"))
T0 = time.time()
W = json.load(open(f"{CH}/wheels.json"))
PI = json.load(open(f"{CH}/verify/_data/parts.json"))
VEH = str(W["stage"])
TYRE_STAGES = [s.strip() for s in os.environ.get("RJ_PATCH_TYRE_STAGES", VEH).split(",") if s.strip()]
GLASS = os.environ.get("RJ_PATCH_GLASS", "1") != "0"
import hashlib                                                # noqa: E402
REP = {"tag": TAG, "tool": "Tools/blender/car/export/patch_tyres_glass.py", "fbx_in": f"{CH}/RJ_Character.fbx",
       "fbx_in_sha256": hashlib.sha256(open(f"{CH}/RJ_Character.fbx", "rb").read()).hexdigest(),
       "fbx_out": f"{OUT}/RJ_Character.fbx", "tyre_stages": TYRE_STAGES, "segments": N_SEG, "glass": GLASS,
       "fbx_common": {k: (sorted(v) if isinstance(v, set) else v) for k, v in rj.FBX_COMMON.items()}}


def tick(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


# ------------------------------------------------------------------ import
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.fps = 120
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=f"{CH}/RJ_Character.fbx", anim_offset=0.0, automatic_bone_orientation=False,
                         primary_bone_axis="Y", secondary_bone_axis="X", use_custom_normals=True,
                         ignore_leaf_bones=False, force_connect_children=False)
new = [o for o in bpy.data.objects if o not in before]
CHAR = next(o for o in new if o.type == "ARMATURE")
MESH = {o.name: o for o in new if o.type == "MESH"}
CB = CHAR.data.bones
AW = CHAR.matrix_world.copy()                       # armature object -> world (the importer's 0.01: armature space is cm)
REP["bones"] = len(CB)
REP["armature_world_scale"] = round(AW.to_scale()[0], 6)
tick(f"imported {len(CB)} bones, meshes {sorted(MESH)}")


class MeshData:
    """the stage mesh as arrays (bind pose): vertices in ARMATURE space (cm), faces, loops, UVs, corner normals, slots"""

    def __init__(self, o):
        self.o = o
        me = o.data
        self.L2A = np.array(AW.inverted() @ o.matrix_world)           # mesh local -> armature (cm)
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        self.V = co @ self.L2A[:3, :3].T + self.L2A[:3, 3]
        self.ls = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_start", self.ls)
        self.lt = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_total", self.lt)
        self.vi = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", self.vi)
        self.mi = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("material_index", self.mi)
        self.uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", self.uv)
        self.uv = self.uv.reshape(-1, 2)
        self.uv_name = me.uv_layers.active.name
        self.cn = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", self.cn)
        self.cn = self.cn.reshape(-1, 3) @ np.linalg.inv(self.L2A[:3, :3])      # local -> armature (inverse transpose)
        self.cn /= np.maximum(np.linalg.norm(self.cn, axis=1, keepdims=True), 1e-12)
        sf = me.attributes.get("sharp_face")
        self.sharp = np.zeros(len(me.polygons), bool)
        if sf is not None:
            sf.data.foreach_get("value", self.sharp)
        self.mats = [m for m in me.materials]
        self.gnames = [g.name for g in o.vertex_groups]
        gi = np.full(len(me.vertices), -1, np.int64); gw = np.zeros(len(me.vertices)); ng = np.zeros(len(me.vertices), np.int64)
        for v in me.vertices:
            ng[v.index] = len(v.groups)
            if len(v.groups):
                gi[v.index] = v.groups[0].group; gw[v.index] = v.groups[0].weight
        self.rigid = bool((ng == 1).all() and np.allclose(gw, 1.0))
        self.gi = gi
        self.attrs = sorted(a.name for a in me.attributes)
        self.face_part = np.array([self.gnames[g] for g in gi[self.vi[self.ls]]])
        me.calc_loop_triangles()
        self.tris0 = len(me.loop_triangles)
        self.stage = PI["stage_of"][self.face_part[0]]
        # edits
        self.del_faces = np.zeros(len(self.ls), bool)
        self.new_mi = self.mi.copy()
        self.add = []                 # (V (n,3) arm cm, faces list of index lists, normals per face-corner list, uv per corner, slot, part)

    def slot(self, name):
        for i, m in enumerate(self.mats):
            if m is not None and m.name == name:
                return i
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        self.mats.append(m)
        return len(self.mats) - 1

    def faces_of_parts(self, parts):
        return np.where(np.isin(self.face_part, list(parts)))[0]


MD = {}
for n, o in MESH.items():
    m = MeshData(o)
    MD[m.stage] = m
REP["stages"] = {s: {"mesh": m.o.name, "tris_before": m.tris0, "verts_before": len(m.V), "slots_before": [x.name for x in m.mats],
                     "rigid_skin": m.rigid, "attributes": m.attrs} for s, m in MD.items()}
assert all(m.rigid for m in MD.values()), "the export's skin is not rigid (one bone, weight 1, per vertex)"
tick("mesh data read: " + json.dumps({s: m.tris0 for s, m in MD.items()}))


def ub(v):
    """UE bone-space vector -> Blender bone-space vector"""
    return Vector((float(v[0]), -float(v[1]), float(v[2])))


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


# ------------------------------------------------------------------ 1. tyres
def tyre_profile(R, R_in, a_lo, a_hi):
    """closed rounded-box profile (a, r) with outward 2D normals, counter-clockwise in (a, r) so the lathe faces point out.
    Returns points (n, 2), per-point normals for the two segments meeting there (n, 2, 2) and a sharp flag."""
    w2 = (a_hi - a_lo) / 2.0
    rho = float(min(0.3 * w2, 0.35 * (R - R_in), 5.0))
    pts, nrm = [], []

    def add(a, r, n):
        pts.append((a, r)); nrm.append(n)
    # outer sidewall (a_hi) from the floor up, 3 segments
    for t in np.linspace(0.0, 1.0, 4)[:-1]:
        add(a_hi, R_in + t * (R - rho - R_in), (1.0, 0.0))
    # outer shoulder: centre (a_hi - rho, R - rho), phi 0..90
    for ph in np.linspace(0.0, math.pi / 2, 5)[:-1]:
        add(a_hi - rho + rho * math.cos(ph), R - rho + rho * math.sin(ph), (math.cos(ph), math.sin(ph)))
    # tread from a_hi - rho to a_lo + rho (2 segments)
    for t in np.linspace(0.0, 1.0, 3)[:-1]:
        add(a_hi - rho - t * (a_hi - a_lo - 2 * rho), R, (0.0, 1.0))
    # inner shoulder: centre (a_lo + rho, R - rho), phi 90..180
    for ph in np.linspace(math.pi / 2, math.pi, 5)[:-1]:
        add(a_lo + rho + rho * math.cos(ph), R - rho + rho * math.sin(ph), (math.cos(ph), math.sin(ph)))
    # inner sidewall down to the floor
    for t in np.linspace(0.0, 1.0, 4)[:-1]:
        add(a_lo, R - rho - t * (R - rho - R_in), (-1.0, 0.0))
    # floor corner (a_lo, R_in) then back along the floor to (a_hi, R_in) = the first point (closed)
    add(a_lo, R_in, (-1.0, 0.0))
    return np.array(pts), np.array(nrm), rho


def lathe(hub, ax, prof, pnrm, nseg):
    """revolve the closed profile about (hub, ax): vertices, quads, per-corner normals. The floor segment (last -> first
    point) uses the floor normal (-r); every other segment uses the smooth profile normals."""
    e1 = np.cross(ax, [0.0, 0.0, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0.0, 0.0]); e1 = unit(e1)
    e2 = np.cross(ax, e1)
    th = np.linspace(0.0, 2 * math.pi, nseg, endpoint=False)
    npnt = len(prof)
    V = np.zeros((nseg * npnt, 3))
    radial = np.cos(th)[:, None] * e1[None] + np.sin(th)[:, None] * e2[None]          # (nseg, 3)
    for k in range(nseg):
        V[k * npnt:(k + 1) * npnt] = hub[None] + prof[:, 0:1] * ax[None] + prof[:, 1:2] * radial[k][None]
    faces, fnorm, fuv = [], [], []
    for k in range(nseg):
        k2 = (k + 1) % nseg
        for j in range(npnt):
            j2 = (j + 1) % npnt
            floor = j == npnt - 1                                     # the closing segment (a_lo, R_in) -> (a_hi, R_in)
            quad = [k * npnt + j, k2 * npnt + j, k2 * npnt + j2, k * npnt + j2]
            ns = []
            for (kk, jj) in ((k, j), (k2, j), (k2, j2), (k, j2)):
                na, nr = ((0.0, -1.0) if floor else pnrm[jj])
                n = na * ax + nr * radial[kk]
                ns.append(n / np.linalg.norm(n))
            # winding: the quad's geometric normal must agree with the profile normal
            p = V[quad]
            gn = np.cross(p[1] - p[0], p[3] - p[0])
            if gn @ ns[0] < 0:
                quad = quad[::-1]; ns = ns[::-1]
            faces.append(quad); fnorm.append(ns)
            fuv.append([((x // npnt) / nseg, (x % npnt) / npnt) for x in quad])
    return V, faces, fnorm, fuv


def side_sign(wname):
    return 1.0 if wname.endswith("_L") else -1.0       # wheels.json: the axle points to the car's LEFT on all four wheels


REP["tyres"] = {}
def tyre(st, wn, wv, m, lip_ratio=None):
    """one wheel of one stage. lip_ratio None: measure the rim lip ratio only (returned); else build the tyre with it"""
    sh = wv.get("stage_hubs", {}).get(st)
    if not sh or not sh.get("parts"):
        REP["tyres"][f"{wn}|{st}"] = {"skipped": "no stage_hubs parts"}
        return None
    parts = list(sh["parts"])
    p0 = parts[0]
    B = CB[p0].matrix_local
    hub = np.array(B @ ub(sh["parts"][p0]["part_hub_cm"]))
    ax = unit(np.array(B.to_3x3() @ ub(sh["parts"][p0]["part_axle"])))
    # every member part must spin about the same axis (wheels.json measured them in one cylinder)
    spread = 0.0
    for p in parts[1:]:
        Bp = CB[p].matrix_local
        h2 = np.array(Bp @ ub(sh["parts"][p]["part_hub_cm"])); a2 = unit(np.array(Bp.to_3x3() @ ub(sh["parts"][p]["part_axle"])))
        spread = max(spread, float(np.linalg.norm(np.cross(h2 - hub, ax))), float(np.degrees(np.arccos(min(1.0, abs(a2 @ ax))))))
    R = float(sh["radius_cm"])
    fidx = m.faces_of_parts(parts)
    vset = np.unique(np.concatenate([m.vi[m.ls[f]:m.ls[f] + m.lt[f]] for f in fidx]))
    d = m.V - hub
    a_all = d @ ax
    r_all = np.linalg.norm(d - np.outer(a_all, ax), axis=1)
    # tread faces (the export's tyre rule: every vertex beyond 0.8 R) mark the tyre parts; the other member parts are rim
    sgn = side_sign(wn)
    tread_f = [f for f in fidx if (r_all[m.vi[m.ls[f]:m.ls[f] + m.lt[f]]] > 0.8 * R).all()]
    tparts = {}
    for f in tread_f:
        tparts[m.face_part[f]] = tparts.get(m.face_part[f], 0) + 1
    w2 = float(sh["width_cm"]) / 2.0
    # the rim lip (where the new tyre starts): the outer face (spoke side) is dense up to the rim lip and sparse on the
    # tyre's sidewall; the lip = the first radius above the density peak where the density falls below half of it
    # (measured r9D car: 27 / 28 / 29 / 28 cm = 0.73-0.75 R); the stage's wheels share the median ratio (symmetric look)
    ov = vset[(sgn * a_all[vset] > 0.6 * w2) & (r_all[vset] > 0.5 * R) & (r_all[vset] < 0.9 * R)]
    h, e = np.histogram(r_all[ov], bins=np.arange(0.5 * R, 0.9 * R + 1.0, 1.0))
    hs = np.convolve(h, [0.25, 0.5, 0.25], mode="same")
    band = (e[:-1] >= 0.55 * R) & (e[:-1] <= 0.78 * R)
    R_lip_raw = 0.73 * R
    if len(ov) >= 50 and band.any():
        ipk = int(np.argmax(np.where(band, hs, -1)))
        drop = [i for i in range(ipk + 1, len(hs)) if hs[i] < 0.5 * hs[ipk]]
        if drop:
            R_lip_raw = float(e[drop[0]])
    if lip_ratio is None:
        return R_lip_raw / R
    R_lip = lip_ratio * R
    R_in, R_cut = R_lip, R_lip + 1.0
    zone = vset[r_all[vset] > R_cut]
    a_lo = float(np.percentile(a_all[zone], 0.5)) - 0.3
    a_hi = float(np.percentile(a_all[zone], 99.5)) + 0.3
    dele = np.array([f for f in fidx if (r_all[m.vi[m.ls[f]:m.ls[f] + m.lt[f]]] > R_cut).all()], np.int64)
    kept_v = np.unique(np.concatenate([m.vi[m.ls[f]:m.ls[f] + m.lt[f]] for f in np.setdiff1d(fidx, dele)] or [np.zeros(0, np.int64)]))
    kept_v = kept_v[r_all[kept_v] > R_in] if len(kept_v) else kept_v
    if len(kept_v):
        a_lo = min(a_lo, float(a_all[kept_v].min()) - 0.2)
        a_hi = max(a_hi, float(a_all[kept_v].max()) + 0.2)
    # the part that carried most of the deleted tyre (by area) carries the new tyre
    area = {}
    for f in dele:
        p = m.vi[m.ls[f]:m.ls[f] + m.lt[f]]
        A_ = 0.5 * np.linalg.norm(np.cross(m.V[p[1]] - m.V[p[0]], m.V[p[2]] - m.V[p[0]])) * (m.lt[f] - 2)
        area[m.face_part[f]] = area.get(m.face_part[f], 0.0) + A_
    carrier = max(area, key=area.get) if area else p0
    prof, pnrm, rho = tyre_profile(R, R_in, a_lo, a_hi)
    Vt, Ft, Nt, UVt = lathe(hub, ax, prof, pnrm, N_SEG)
    m.del_faces[dele] = True
    m.add.append({"V": Vt, "F": Ft, "N": Nt, "UV": UVt, "slot": "MS_CarTyre", "part": carrier, "kind": f"tyre {wn}"})
    # contact radius of the new tyre: p99 of the centre-tread radial distance (wheels.json tread_radius rule)
    dv = Vt - hub; av = dv @ ax; rv = np.linalg.norm(dv - np.outer(av, ax), axis=1)
    cen = np.abs(av - 0.5 * (a_lo + a_hi)) <= 0.3 * (a_hi - a_lo)
    REP["tyres"][f"{wn}|{st}"] = {
        "parts": parts, "tread_parts": tparts, "carrier_part": carrier, "deleted_faces": int(len(dele)),
        "deleted_area_by_part_cm2": {k: round(v, 1) for k, v in area.items()},
        "hub_bind_cm": [round(float(x), 3) for x in hub], "axle_bind": [round(float(x), 6) for x in ax],
        "member_axis_spread": round(spread, 5), "R_cm": R, "R_lip_cm": round(R_lip, 2), "R_lip_measured_cm": round(R_lip_raw, 2), "lip_ratio": round(lip_ratio, 4), "R_cut_cm": round(R_cut, 2),
        "R_in_cm": round(R_in, 2), "a_lo_cm": round(a_lo, 2), "a_hi_cm": round(a_hi, 2), "width_cm": round(a_hi - a_lo, 2),
        "wheels_json_width_cm": sh["width_cm"], "shoulder_cm": round(rho, 2), "profile_points": int(len(prof)),
        "new_verts": int(len(Vt)), "new_tris": int(2 * len(Ft)),
        "contact_radius_cm": round(float(np.percentile(rv[cen], 99)), 4), "contact_radius_vs_wheels_json_cm": round(float(np.percentile(rv[cen], 99)) - R, 4)}
    tick(f"tyre {wn} stage {st}: R {R} cut {R_cut:.1f} in {R_in:.1f} a [{a_lo:.1f}, {a_hi:.1f}] deleted {len(dele)} -> {carrier}")


for st in TYRE_STAGES:
    if st not in MD:
        continue
    m = MD[st]
    raw = {wn: tyre(st, wn, wv, m) for wn, wv in W["wheels"].items()}
    ratios = [v for v in raw.values() if v is not None]
    ratio = float(np.clip(np.median(ratios), 0.65, 0.80)) if ratios else 0.73
    REP.setdefault("lip_ratio", {})[st] = {"measured": {k: (round(v, 4) if v is not None else None) for k, v in raw.items()}, "used": round(ratio, 4)}
    for wn, wv in W["wheels"].items():
        tyre(st, wn, wv, m, ratio)


# ------------------------------------------------------------------ 2. glass (vehicle stage at A_CarPose's hold)
def pose_vehicle():
    """import A_CarPose, copy its hold pose onto the character; returns posed armature-space vertices (cm) of the vehicle
    stage and the posed bone matrices (armature space, cm)"""
    CPAR = {b.name: (b.parent.name if b.parent else None) for b in CB}
    CREL = {b.name: ((CB[CPAR[b.name]].matrix_local.inverted() @ b.matrix_local) if CPAR[b.name] else b.matrix_local.copy()).inverted()
            for b in CB}
    for pb in CHAR.pose.bones:
        pb.rotation_mode = "QUATERNION"
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f"{CH}/clips/A_CarPose.fbx", anim_offset=0.0)
    added = [o for o in bpy.data.objects if o not in before]
    CA = next(o for o in added if o.type == "ARMATURE")
    keys = json.load(open(f"{CH}/clips/A_CarPose.json"))["keys"]
    sc.frame_set(int(keys // 2))
    P = {pb.name: pb.matrix.copy() for pb in CA.pose.bones}
    for pb in CHAR.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])
    bpy.context.view_layer.update()
    m = MD[VEH]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = m.o.evaluated_get(dg); em = ev.to_mesh()
    co = np.empty(len(em.vertices) * 3); em.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    ev.to_mesh_clear()
    L2A = np.array(AW.inverted() @ m.o.matrix_world)
    Vp = co @ L2A[:3, :3].T + L2A[:3, 3]
    PB = {pb.name: pb.matrix.copy() for pb in CHAR.pose.bones}
    for pb in CHAR.pose.bones:                                         # back to the bind pose (the export is unposed)
        pb.matrix_basis = Matrix.Identity(4)
    for o in added:
        bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    return Vp, PB


def face_colours(m, stage):
    """median sRGB saturation / value of each face's basecolor (3 corners + centroid), the stage's own texture"""
    img = bpy.data.images.load(f"{CH}/textures/T_MS_Car{stage}_basecolor.jpg")
    w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)[..., :3]
    px = np.where(px <= 0.0031308, 12.92 * px, 1.055 * np.power(np.maximum(px, 0), 1 / 2.4) - 0.055)

    def samp(uv):
        x = np.clip((np.mod(uv[:, 0], 1.0) * w).astype(np.int64), 0, w - 1)
        y = np.clip((np.mod(uv[:, 1], 1.0) * h).astype(np.int64), 0, h - 1)
        return px[y, x]
    cols = []; cuv = np.zeros((len(m.ls), 2))
    for k in range(3):
        idx = m.ls + np.minimum(k, m.lt - 1)
        cols.append(samp(m.uv[idx])); cuv += m.uv[idx] / 3.0
    cols.append(samp(cuv))
    C = np.stack(cols, 1)
    mx = C.max(-1); mn = C.min(-1)
    S = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0.0)
    bpy.data.images.remove(img)
    return np.median(S, 1), np.median(mx, 1)


def weld_adjacency(V, m, keep):
    """face adjacency over shared (welded, 0.02 cm) edges among faces `keep` (bool)"""
    key = np.round(V / 0.02).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.reshape(-1)
    emap = {}
    for f in np.where(keep)[0]:
        p = wid[m.vi[m.ls[f]:m.ls[f] + m.lt[f]]]
        for i in range(len(p)):
            e = (min(p[i], p[(i + 1) % len(p)]), max(p[i], p[(i + 1) % len(p)]))
            emap.setdefault(e, []).append(f)
    adj = {}
    for fs in emap.values():
        for a in fs:
            for b in fs:
                if a != b:
                    adj.setdefault(a, set()).add(b)
    return adj


def grow(seed_mask, ok, adj, fnrm, max_deg=28.0, ref=None, cone_deg=180.0):
    """connected components of `ok` faces grown from seeds over smooth edges (normal change < max_deg), optionally only
    faces whose normal lies within cone_deg of `ref` (a planar pane)"""
    cosm = math.cos(math.radians(max_deg))
    if ref is not None:
        ok = ok & (fnrm @ unit(ref) > math.cos(math.radians(cone_deg)))
    lab = -np.ones(len(ok), np.int64); comps = []
    for s in np.where(seed_mask & ok)[0]:
        if lab[s] >= 0:
            continue
        cid = len(comps); lab[s] = cid; st = [s]; comp = [s]
        while st:
            f = st.pop()
            for g in adj.get(f, ()):
                if lab[g] < 0 and ok[g] and fnrm[f] @ fnrm[g] > cosm:
                    lab[g] = cid; st.append(g); comp.append(g)
        comps.append(np.array(comp))
    return comps


def fill_islands(sel, adj, cand, rounds=6):
    """add faces enclosed by the selection (every neighbour selected), e.g. a bright baked patch on the glass"""
    sel = sel.copy()
    for _ in range(rounds):
        add = [f for f in np.where(~sel & cand)[0] if adj.get(f) and all(sel[g] for g in adj[f])]
        if not add:
            break
        sel[add] = True
    return sel


def glass_faces(m, Vp):
    S, Vv = face_colours(m, m.stage)
    fc = np.array([Vp[m.vi[m.ls[f]:m.ls[f] + m.lt[f]]].mean(0) for f in range(len(m.ls))])
    fnr = np.array([np.cross(Vp[m.vi[m.ls[f] + 1]] - Vp[m.vi[m.ls[f]]], Vp[m.vi[m.ls[f] + 2]] - Vp[m.vi[m.ls[f]]]) for f in range(len(m.ls))])
    fa = np.linalg.norm(fnr, axis=1) / 2 * (m.lt - 2)
    fnr = fnr / np.maximum(np.linalg.norm(fnr, axis=1, keepdims=True), 1e-12)
    lo, hi = Vp.min(0), Vp.max(0)
    Hc, half = hi[2] - lo[2], 0.5 * (hi[0] - lo[0])
    wheel_parts = {p for wv in W["wheels"].values() for p in wv.get("stage_hubs", {}).get(m.stage, {}).get("parts", {})}
    notwheel = ~np.isin(m.face_part, list(wheel_parts))
    lowsat = (S < 0.30) & (m.mi == 0) & notwheel & ~m.del_faces
    adj = weld_adjacency(Vp, m, lowsat)
    hubs_y = [W["wheels"][w]["hub_cm"][1] for w in W["wheels"]]                   # UE y (forward +) of the hubs in A_CarPose
    y_front_hub = -max(hubs_y); y_rear_hub = -min(hubs_y)                         # Blender y (nose at -Y)
    upper = fc[:, 2] > lo[2] + 0.62 * Hc
    central = np.abs(fc[:, 0] - 0.5 * (lo[0] + hi[0])) < 0.6 * half
    out = {}
    # windshield: forward-up, between the front hub and the car's middle
    ws_seed = upper & central & (fnr[:, 2] > 0.5) & (fnr[:, 1] < -0.15) & (fc[:, 1] > y_front_hub) & (fc[:, 1] < 0.5 * (y_front_hub + y_rear_hub))
    # rear window: facing rearward (vertical), behind the cabin's middle, ahead of the rear hub
    rw_seed = upper & central & (fnr[:, 1] > 0.85) & (fc[:, 1] > 0.75 * y_front_hub + 0.25 * y_rear_hub) & (fc[:, 1] < y_rear_hub)
    ws_ref = unit(fnr[ws_seed & lowsat].T @ fa[ws_seed & lowsat]) if (ws_seed & lowsat).any() else None
    for name, seed, ref, cone, multi in (("windshield", ws_seed, ws_ref, 42.0, False),
                                         ("rear_window", rw_seed, np.array([0.0, 1.0, 0.0]), 30.0, True)):
        # growth stays in the greenhouse (upper) and, for the flat rear pane, within 30 deg of rearward (no leak into seats)
        comps = grow(seed, lowsat & upper, adj, fnr, ref=ref, cone_deg=cone)
        comps = [c for c in comps if fa[c].sum() > (300.0 if multi else 150.0)]
        if not comps:
            out[name] = {"faces": np.zeros(0, np.int64)}
            continue
        best = np.concatenate(comps) if multi else max(comps, key=lambda c: fa[c].sum())
        sel = np.zeros(len(m.ls), bool); sel[best] = True
        sel = fill_islands(sel, weld_adjacency(Vp, m, (m.mi == 0) & notwheel), (m.mi == 0) & notwheel)
        f = np.where(sel)[0]
        out[name] = {"faces": f, "area_cm2": round(float(fa[f].sum()), 1), "n_faces": int(len(f)),
                     "parts": {p: int((m.face_part[f] == p).sum()) for p in sorted(set(m.face_part[f]))},
                     "mean_normal": [round(float(x), 3) for x in unit(fnr[f].T @ fa[f])],
                     "centroid_cm": [round(float(x), 1) for x in (fc[f].T @ fa[f]) / fa[f].sum()],
                     "texture_v_median": round(float(np.median(Vv[f])), 3), "texture_s_median": round(float(np.median(S[f])), 3),
                     "components_found": len(comps), "islands_filled": int(sel.sum() - len(best))}
    return out, (S, Vv, fc, fnr, fa)


def harmonic(mask_free, X, iters=4000):
    """Laplace solve on a grid: X fixed where ~mask_free, relaxed where mask_free (Jacobi, 4-neighbour)"""
    X = X.copy()
    for _ in range(iters):
        nb = (np.roll(X, 1, 0) + np.roll(X, -1, 0) + np.roll(X, 1, 1) + np.roll(X, -1, 1)) / 4.0
        X[mask_free] = nb[mask_free]
    return X


def components(mask):
    """4-neighbour connected components of a boolean grid -> label grid, count"""
    lab = np.zeros(mask.shape, np.int64); n = 0
    nv, nu = mask.shape
    for j in range(nv):
        for i in range(nu):
            if mask[j, i] and not lab[j, i]:
                n += 1; st = [(j, i)]; lab[j, i] = n
                while st:
                    a, b = st.pop()
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        c, e = a + da, b + db
                        if 0 <= c < nv and 0 <= e < nu and mask[c, e] and not lab[c, e]:
                            lab[c, e] = n; st.append((c, e))
    return lab, n


def dilate(mask, k):
    for _ in range(k):
        mask = mask | np.roll(mask, 1, 0) | np.roll(mask, -1, 0) | np.roll(mask, 1, 1) | np.roll(mask, -1, 1)
    return mask


def side_panels(m, Vp, PB):
    """the side-window holes of the posed vehicle stage -> panel geometry in the BIND pose of their carrier part.
    Rays across the car from each side on a 1 cm (y, z) grid over the greenhouse. A first opening = rays whose first hit is
    deeper than 45 % of the half width (or a miss), closed above by the roof. The panel = a membrane (harmonic) surface
    x(y, z) through the frame around it. The frame ring is fixed at its skin x, except: a hit more than 5 cm further out
    than the door top (the mirror) is looked past (its second hit counts), and a ring ray hitting 4 cm or more BEHIND the
    membrane is the cabin seen through the window, so it joins the opening (the window's real edge follows the door top
    and the pillars; iterated until nothing joins). The panel sits 0.8 cm inside the skin and reaches 3 cm under the frame
    on every side (no gap), both faces; skinned to the part owning most of the lower frame (the door)."""
    polys = [m.vi[m.ls[f]:m.ls[f] + m.lt[f]].tolist() for f in range(len(m.ls)) if not m.del_faces[f]]
    fids = np.array([f for f in range(len(m.ls)) if not m.del_faces[f]])
    bvh = BVHTree.FromPolygons([Vector(v) for v in Vp], polys, all_triangles=False)
    lo, hi = Vp.min(0), Vp.max(0)
    Hc, half, xc = hi[2] - lo[2], 0.5 * (hi[0] - lo[0]), 0.5 * (hi[0] + lo[0])
    ys = np.arange(lo[1] + 0.5, hi[1], 1.0); zs = np.arange(lo[2] + 0.55 * Hc, hi[2] + 4.0, 1.0)
    nv, nu = len(zs), len(ys)
    gi_v = m.gi
    SMALL = {}
    for gidx, name in enumerate(m.gnames):
        pv = Vp[gi_v == gidx]
        if len(pv):
            SMALL[name] = float(np.linalg.norm(pv.max(0) - pv.min(0))) < 60.0
    panels, info = [], []
    for side, sgn in (("left", 1.0), ("right", -1.0)):
        ox = (hi[0] + 20.0) if sgn > 0 else (lo[0] - 20.0)
        d = Vector((-sgn, 0.0, 0.0))
        X = np.full((nv, nu), np.nan); PART = np.full((nv, nu), "", dtype=object); HIT = {}
        for j, z in enumerate(zs):
            for i, y in enumerate(ys):
                loc, nrm, fi, dist = bvh.ray_cast(Vector((ox, y, z)), d)
                if loc is not None:
                    X[j, i] = loc.x; PART[j, i] = m.face_part[fids[fi]]; HIT[(j, i)] = loc
        near = sgn * (X - xc) > 0.45 * half
        lab, n = components(~near)
        for k in range(1, n + 1):
            op = lab == k
            jj, ii = np.where(op)
            if op.sum() < 300 or jj.max() >= nv - 1 or jj.min() == 0 or ii.min() == 0 or ii.max() >= nu - 1:
                continue
            op0 = op.copy()
            ring = dilate(op, 2) & ~op & near
            if ring.sum() < 30:
                continue
            # the door top: the lower 35 % of the ring, its main part; occluders (the mirror) stick out > 5 cm beyond it
            zl = zs[jj].min() + 0.35 * (zs[jj].max() - zs[jj].min())
            low = ring & (zs[:, None] <= zl)
            cnt0 = {}
            for p_ in PART[low]:
                if p_:
                    cnt0[p_] = cnt0.get(p_, 0) + 1
            door = max(cnt0, key=cnt0.get) if cnt0 else None
            dm = low & (PART == door) if door else low
            door_out = float(np.nanpercentile(sgn * (X[dm] - xc), 95)) if dm.any() else float(np.nanmax(sgn * (X[ring] - xc)))
            Xe = X.copy(); Pe = PART.copy()
            region = dilate(op, 25)
            # occluders: small parts (bbox diagonal < 60 cm, not the door) sticking out > 5 cm beyond the door top (the mirror)
            occl = region & (sgn * (X - xc) > door_out + 5.0) & (PART != door) & np.vectorize(lambda p_: SMALL.get(p_, False))(PART)
            for (j, i) in zip(*np.where(occl)):
                loc = HIT[(j, i)]
                for _ in range(4):                                    # look past the occluder
                    loc2, nrm2, fi2, dist2 = bvh.ray_cast(loc + d * 0.01, d)
                    if loc2 is None:
                        Xe[j, i] = np.nan; Pe[j, i] = ""; break
                    if sgn * (loc2.x - xc) > door_out + 5.0:
                        loc = loc2; continue
                    Xe[j, i] = loc2.x; Pe[j, i] = m.face_part[fids[fi2]]; break
            frame_ok = ~np.isnan(Xe) & (sgn * (Xe - xc) > 0.3 * half)
            # grow the opening over ring rays that hit the cabin BEHIND the frame (12 cm or more behind the outermost frame
            # ray within 6 cm): the window's real edge follows the door top and the pillars
            # (only inside the first opening's column span, at most 8 cm below it and never above it: the dash corner and
            # the pillar notches; the A-pillar / fender / intake around it are body, not window)
            j0, i0 = np.where(op0)
            allowed = (ys[None, :] > ys[i0].min() + 0.5) & (ys[None, :] < ys[i0].max() - 0.5) & \
                      (zs[:, None] >= zs[j0].min() - 8.0) & (zs[:, None] <= zs[j0].max())
            for it in range(10):
                ring = dilate(op, 1) & ~op
                rv = np.where(ring & frame_ok, sgn * (Xe - xc), -1e9)
                lmax = rv.copy()
                for _ in range(6):
                    lmax = np.maximum.reduce([lmax, np.roll(lmax, 1, 0), np.roll(lmax, -1, 0), np.roll(lmax, 1, 1), np.roll(lmax, -1, 1)])
                join = ring & allowed & (~frame_ok | (rv < lmax - 12.0))
                if not join.any():
                    break
                op = op | join
                jj2, ii2 = np.where(op)
                if jj2.max() >= nv - 1 or ii2.min() == 0 or ii2.max() >= nu - 1 or op.sum() > 2.0 * op0.sum():
                    op = op0                                           # leaked: keep the first opening
                    break
            # islands inside the opening (a headrest seen through the window) are window, not frame
            labc, nc = components(~op)
            border = set(labc[0, :]) | set(labc[-1, :]) | set(labc[:, 0]) | set(labc[:, -1])
            for c_ in range(1, nc + 1):
                if c_ not in border:
                    op = op | (labc == c_)
            # the band the panel tucks under the frame: 4 cm around, 7 cm down into the door (no gap above the sill seen
            # from above; the 2 cm node grid needs whole quads)
            band = dilate(op, 4)
            down = op.copy()
            for _ in range(7):
                down = down | np.roll(down, -1, 0)                   # row j-1 = 1 cm lower
            band = band | (down & dilate(op, 4).any(axis=0)[None, :])
            ring = band & ~op & frame_ok
            outer = dilate(band, 1) & ~band
            med = float(np.nanmedian(Xe[ring])) if ring.any() else xc + sgn * 0.6 * half
            start = np.where(ring | (outer & frame_ok), Xe, med)
            free = band & ~ring
            H = harmonic(free, np.where(np.isnan(start), med, start))
            Xp = H - sgn * 0.8                                         # 0.8 cm inside the skin
            if os.environ.get("RJ_PATCH_DEBUG"):
                np.savez_compressed(f"{os.environ['RJ_PATCH_DEBUG']}/side_{side}_{k}.npz", X=X, Xe=Xe, op0=op0, op=op, band=band,
                                    ring=ring, H=H, ys=ys, zs=zs, PART=Pe.astype(str), occl=occl)
            jj, ii = np.where(op)
            zl = zs[jj].min() + 0.35 * (zs[jj].max() - zs[jj].min())
            cnt = {}
            for p_ in Pe[ring & (zs[:, None] <= zl)]:
                if p_:
                    cnt[p_] = cnt.get(p_, 0) + 1
            if not cnt:
                continue
            carrier = max(cnt, key=cnt.get)
            G = 2
            jn = np.arange(0, nv, G); in_ = np.arange(0, nu, G)
            node, Vl = {}, []
            for a_, j in enumerate(jn):
                for b_, i in enumerate(in_):
                    if band[j, i]:
                        node[(a_, b_)] = len(Vl); Vl.append((Xp[j, i], ys[i], zs[j]))
            Fq = []
            for (a_, b_) in list(node):
                qd = [(a_, b_), (a_, b_ + 1), (a_ + 1, b_ + 1), (a_ + 1, b_)]
                if all(x in node for x in qd):
                    Fq.append([node[x] for x in qd])
            Vl = np.array(Vl)
            gy = np.gradient(H, 1.0, axis=1); gz = np.gradient(H, 1.0, axis=0)
            Nn = np.zeros((len(Vl), 3))
            for (a_, b_), idx in node.items():
                j, i = jn[a_], in_[b_]
                Nn[idx] = unit(np.array([1.0, -gy[j, i], -gz[j, i]]) * sgn)
            Pp = np.array(PB[carrier]); Rr = np.array(CB[carrier].matrix_local)
            T = Rr @ np.linalg.inv(Pp)                                 # posed -> bind through the carrier bone
            Vb = Vl @ T[:3, :3].T + T[:3, 3]
            Nb = Nn @ T[:3, :3].T
            Nb /= np.linalg.norm(Nb, axis=1, keepdims=True)
            F_out, N_out, UV_out = [], [], []
            for qd in Fq:
                pq = Vl[qd]
                gn = np.cross(pq[1] - pq[0], pq[3] - pq[0])
                if gn @ Nn[qd[0]] < 0:
                    qd = qd[::-1]
                F_out.append(qd); N_out.append([Nb[x] for x in qd]); UV_out.append([(0.0, 0.0)] * 4)
            nV = len(Vb)
            F_in = [[x + nV for x in qd[::-1]] for qd in F_out]
            N_in = [[-Nb[x - nV] for x in qd] for qd in F_in]
            UV_in = [[(0.0, 0.0)] * 4 for _ in F_in]
            panels.append({"V": np.concatenate([Vb, Vb]), "F": F_out + F_in, "N": N_out + N_in, "UV": UV_out + UV_in,
                           "slot": "MS_CarGlass", "part": carrier, "kind": f"side window {side} #{k}"})
            info.append({"side": side, "component": int(k), "opening_first_cm2": int(op0.sum()), "opening_cm2": int(op.sum()),
                         "band_cm2": int(band.sum()), "iterations": it + 1, "occluder_rays_looked_past": int(occl.sum()),
                         "door_part": door, "door_top_out_cm": round(door_out, 1),
                         "y_cm": [round(float(ys[ii].min()), 1), round(float(ys[ii].max()), 1)],
                         "z_cm": [round(float(zs[jj].min()), 1), round(float(zs[jj].max()), 1)],
                         "carrier_part": carrier, "carrier_group": PI["group_of"].get(carrier), "lower_frame_parts": cnt,
                         "frame_parts": {p_: int((Pe[ring] == p_).sum()) for p_ in sorted(set(Pe[ring])) if p_},
                         "quads": len(F_out), "tris_both_layers": 4 * len(F_out),
                         "x_panel_range_cm": [round(float(Vl[:, 0].min()), 1), round(float(Vl[:, 0].max()), 1)]})
    return panels, info


if GLASS and VEH in MD:
    m = MD[VEH]
    Vp, PB = pose_vehicle()
    tick("vehicle stage posed at A_CarPose")
    gl, (S_, V_, FC_, FN_, FA_) = glass_faces(m, Vp)
    gslot = m.slot("MS_CarGlass")
    REP["glass_faces"] = {}
    for name, g in gl.items():
        if len(g["faces"]):
            m.new_mi[g["faces"]] = gslot
        REP["glass_faces"][name] = {k: v for k, v in g.items() if k != "faces"}
    tick("glass faces " + json.dumps({k: v.get("n_faces", 0) for k, v in gl.items()}))
    panels, pinfo = side_panels(m, Vp, PB)
    m.add.extend(panels)
    REP["side_panels"] = pinfo
    tick(f"side panels {len(panels)}: " + json.dumps([(p['side'], p.get('opening_cm2'), p.get('carrier_part'), p.get('skipped')) for p in pinfo]))


# ------------------------------------------------------------------ 3. write the meshes back
def rebuild(m):
    me_old = m.o.data
    keep = np.where(~m.del_faces)[0]
    used = np.unique(np.concatenate([m.vi[m.ls[f]:m.ls[f] + m.lt[f]] for f in keep]))
    remap = -np.ones(len(m.V), np.int64); remap[used] = np.arange(len(used))
    V = [m.V[used]]
    G = [m.gi[used]]
    faces, cn, uv, mi, sharp = [], [], [], [], []
    for f in keep:
        a, b = m.ls[f], m.ls[f] + m.lt[f]
        faces.append(remap[m.vi[a:b]].tolist()); cn.append(m.cn[a:b]); uv.append(m.uv[a:b])
    mi.append(m.new_mi[keep]); sharp.append(m.sharp[keep])
    nv = len(used)
    gidx = {n: i for i, n in enumerate(m.gnames)}
    for ad in m.add:
        s = m.slot(ad["slot"])
        for q, ns, us in zip(ad["F"], ad["N"], ad["UV"]):
            faces.append([nv + x for x in q]); cn.append(np.array(ns, np.float32)); uv.append(np.array(us, np.float32))
        mi.append(np.full(len(ad["F"]), s)); sharp.append(np.zeros(len(ad["F"]), bool))
        V.append(ad["V"]); G.append(np.full(len(ad["V"]), gidx[ad["part"]]))
        nv += len(ad["V"])
    V = np.concatenate(V); G = np.concatenate(G)
    A2L = np.linalg.inv(m.L2A)
    Vl = V @ A2L[:3, :3].T + A2L[:3, 3]
    me = bpy.data.meshes.new(m.o.data.name + "_patched")
    me.from_pydata(Vl.tolist(), [], faces)
    for mat in m.mats:
        me.materials.append(mat)
    me.polygons.foreach_set("material_index", np.concatenate(mi).astype(np.int32))
    # from_pydata makes every face flat (sharp_face True): set the export's own shading (smooth) on the EXISTING attribute,
    # else the custom normals collapse to face normals (a faceted mesh, every vertex split)
    sf = me.attributes.get("sharp_face") or me.attributes.new("sharp_face", "BOOLEAN", "FACE")
    sf.data.foreach_set("value", np.concatenate(sharp).astype(bool))
    lay = me.uv_layers.new(name=m.uv_name)
    lay.data.foreach_set("uv", np.concatenate(uv).astype(np.float32).reshape(-1))
    me.update()
    # corner normals: the export's own for every kept corner, the analytic ones for the new geometry (armature -> local)
    CN = np.concatenate(cn).astype(np.float64)
    nl = CN @ m.L2A[:3, :3]                  # armature -> local (inverse transpose of local -> armature)
    nl /= np.maximum(np.linalg.norm(nl, axis=1, keepdims=True), 1e-12)
    me.normals_split_custom_set(nl.tolist())
    me.validate(clean_customdata=False)
    old_name = m.o.data.name
    m.o.data = me
    bpy.data.meshes.remove(me_old)
    me.name = old_name
    for g in list(m.o.vertex_groups):
        m.o.vertex_groups.remove(g)
    vgs = [m.o.vertex_groups.new(name=n) for n in m.gnames]
    for gi_ in np.unique(G):
        vgs[gi_].add(np.where(G == gi_)[0].tolist(), 1.0, "REPLACE")
    me.calc_loop_triangles()
    return {"tris_after": len(me.loop_triangles), "verts_after": len(me.vertices), "faces_deleted": int(m.del_faces.sum()),
            "faces_to_glass": int((m.new_mi[keep] != m.mi[keep]).sum()),
            "added": [{"kind": ad["kind"], "part": ad["part"], "group": PI["group_of"].get(ad["part"]), "slot": ad["slot"],
                       "verts": int(len(ad["V"])), "tris": int(sum(len(q) - 2 for q in ad["F"]))} for ad in m.add],
            "slots_after": [x.name for x in m.mats]}


for s, m in MD.items():
    if m.del_faces.any() or m.add or (m.new_mi != m.mi).any():
        REP["stages"][s].update(rebuild(m))
    else:
        REP["stages"][s].update({"tris_after": m.tris0, "unchanged": True, "slots_after": [x.name for x in m.mats]})
tick("meshes rebuilt " + json.dumps({s: (REP["stages"][s]["tris_before"], REP["stages"][s]["tris_after"]) for s in REP["stages"]}))

# ------------------------------------------------------------------ 4. export (the export's own FBX settings)
os.makedirs(OUT, exist_ok=True)
for o in bpy.context.view_layer.objects:
    o.select_set(o is CHAR or o.name in MESH)
bpy.context.view_layer.objects.active = CHAR
sc.frame_start, sc.frame_end = 0, 1
fbx = f"{OUT}/RJ_Character.fbx"
res = bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, bake_anim=False, **rj.FBX_COMMON)
REP["fbx"] = {"result": list(res), "bytes": os.path.getsize(fbx)}
REP["seconds"] = round(time.time() - T0, 1)
json.dump(REP, open(f"{OUT}/patch_report.json", "w"), indent=1)
tick(f"PATCH_DONE {fbx}")
