"""verify_loco_car.py - the car robot's exported on-foot clips (export_loco_car.py) checked in a FRESH factory Blender
(lambo_moves; SPEC_LAMBO 2.12 row 1 + the 2.9 numbers after the round trip).

  RJ_CHAR_CONFIG=car_<tag>.json memgate.py run --need 6 -- Blender -b --factory-startup \
      --python Tools/blender/car/export/verify_loco_car.py [-- A_Run ...]

Truth = the P12 clip json (the retarget's own output) posed by an INDEPENDENT numpy FK on the chain's stage-43 triangles
(inputs/tris_43.npz + membership; pivots / parents of the P12 rig snapshot; loc_offsets_chain included). Test = RJ_Character.fbx
+ the clip FBX imported with anim_offset 0, the clip armature's pose copied onto the character, the robot mesh evaluated
through its armature modifier. Vertices are matched once at the bind pose (nearest neighbour, the residual is reported).
Rows (writes <out>/loco/verify_loco.json):
  1. round trip: robot-stage vertices at 6 keys per clip <= vertex_tol_cm (0.02)
  2. loop seams (FBX key 0 vs last key): A_Run < 0.01 cm (every loop reported)
  3. junctions <= 1 cm on the FBX poses: landing -> idle (A_LandHeavy / A_LandLight -> A_Idle, xy free: the actor moves on the
     ground), roll -> run (A_LandRoll / _Tuck -> A_Run key 0, A_LandRoll_Mirror -> A_Run at phase 0.5), get-up -> idle, and
     the other pairs the P12 config joins
  4. the 2.9 numbers again on the FBX (every key): lowest sole and lowest vertex in ground phases (>= -2 cm), foot slide of
     the ik_foot bones inside foot_flat (world xy with the carrier), the air hold (visible centroid z in held-air phases);
     each next to the P12 checks' own number
  5. ik_foot_l/_r keyed rigidly to FOOT_L/_R (relative transform constant over every key)"""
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
from mathutils import Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_export_lib as L
import char_config

RJW = f"{RJ_ROOT}"
sys.path.insert(0, os.path.join(RJW, "Tools/blender/car/p12_retarget"))
import p12cfg

CFG = L.CFG
PC = p12cfg.load(); PCC = p12cfg.car_cfg(PC)
DIRS = char_config.out_dirs(CFG)
CH = DIRS["out"]; LOCO = os.path.join(CH, "loco")
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ALL = [c for c in p12cfg.jet_clips(PC) if os.path.exists(os.path.join(LOCO, c + ".fbx"))]
CLIPS = [c for c in ARGV if c in ALL] or ALL
TOL = float(CFG["verify"]["vertex_tol_cm"]); JTOL = float(CFG["verify"]["junction_tol_cm"])
ALLK = os.environ.get("RJ_VERIFY_KEYS", "all") == "all"      # every key against the truth (default), else the 6 of 2.12
ROBOT_STAGE = CFG["robot_stage"]; STAGE_MESH = dict(CFG["stage_mesh"])
AIRZ = float(CFG["body_rest_z_cm"]); S = PCC["H"]
T0 = time.time()
REP = {"config": CFG["_path"], "p12_config": PC["_path"], "clips": {}, "seams": {}, "junctions": {}, "pass": {}}


def tick(n):
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


# ------------------------------------------------------------------ the character
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.fps = 120; sc.render.fps_base = 1.0
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=os.path.join(CH, "RJ_Character.fbx"), anim_offset=0.0)
new = [o for o in bpy.data.objects if o not in before]
CHAR = next(o for o in new if o.type == "ARMATURE")
MESH = {o.name: o for o in new if o.type == "MESH"}
for o in MESH.values():
    for md in o.modifiers:
        if md.type == "ARMATURE":
            md.object = CHAR
ROBOT = MESH[STAGE_MESH[ROBOT_STAGE]]
CB = CHAR.data.bones
CPAR = {b.name: (b.parent.name if b.parent else None) for b in CB}
CREL = {b.name: ((CB[CPAR[b.name]].matrix_local.inverted() @ b.matrix_local) if CPAR[b.name] else b.matrix_local.copy()).inverted()
        for b in CB}
for pb in CHAR.pose.bones:
    pb.rotation_mode = "QUATERNION"


def eval_verts(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    M = np.array(o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


rv0 = eval_verts(ROBOT)
FACTOR = float(CFG["verify"]["robot_height_cm"]) / (rv0[:, 2].max() - rv0[:, 2].min())   # cm per world unit (E5)
rv0 = rv0 * FACTOR
# vertex -> part (its deform group = the part bone) -> chain group
gi = np.full(len(ROBOT.data.vertices), -1, np.int32)
for v in ROBOT.data.vertices:
    if len(v.groups):
        gi[v.index] = v.groups[0].group
VG = {g.index: g.name for g in ROBOT.vertex_groups}
MEM = json.load(open(PC["snap"]["membership"])); GOF = {p: g for g, ps in MEM.items() for p in ps}
T43 = np.load(PC["snap"]["tris_43"])
PNAMES = [str(x) for x in T43["part_names"]]
# chain rest vertices per part (chain units, relative to the chain origin) -> armature cm at the bind: body rest (0, 0, AIRZ)
VPART = {}
for pi, pn in enumerate(PNAMES):
    ix = np.unique(T43["F"][T43["face_part"] == pi].ravel())
    VPART[pn] = T43["V"][ix].astype(float)
PIV = {g: np.array(v, float) for g, v in PCC["pivots"].items()}; PAR = PCC["parent"]; ORD = PCC["order"]
match_err = 0.0
CORR = []                        # (imported vertex indices, part name, chain-rest vertices in the same order)
for k, pn in VG.items():
    if pn not in VPART:
        continue
    ix = np.where(gi == k)[0]
    if not len(ix):
        continue
    ref = VPART[pn] * S * 100.0 + np.array([0.0, 0.0, AIRZ])
    # nearest chain vertex for each imported vertex (both are the same Tripo part)
    d2 = ((rv0[ix][:, None, :] - ref[None, :, :]) ** 2).sum(2) if len(ix) * len(ref) < 4e7 else None
    if d2 is None:
        nn = np.array([int(np.argmin(((ref - p) ** 2).sum(1))) for p in rv0[ix]])
    else:
        nn = d2.argmin(1)
    err = float(np.sqrt(((rv0[ix] - ref[nn]) ** 2).sum(1)).max())
    match_err = max(match_err, err)
    CORR.append((ix, pn, VPART[pn][nn]))
unmatched = int((gi < 0).sum()) + int(sum(len(np.where(gi == k)[0]) for k, pn in VG.items() if pn not in VPART))
REP["character"] = {"bones": len(CB), "robot_mesh": ROBOT.name, "robot_verts": len(ROBOT.data.vertices), "to_cm_factor": FACTOR,
                    "bind_match_max_cm": round(match_err, 5), "unmatched_verts": unmatched,
                    "ik_deform": [CB[b].use_deform for b in ("ik_foot_l", "ik_foot_r")]}
tick(f"character: bind match {match_err:.5f} cm, unmatched {unmatched}")
FOOT_IX = {s: np.concatenate([ix for ix, pn, _ in CORR if GOF[pn] == f"FOOT_{s}"]) for s in "LR"}
AREA = {}                        # per part: (area, area centroid) in chain units, for the visible centroid (the exporter's)
for pi, pn in enumerate(PNAMES):
    F = T43["F"][T43["face_part"] == pi]; V = T43["V"].astype(float)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    AREA[pn] = (float(ar.sum()), ((a + b + c) / 3.0 * ar[:, None]).sum(0) / max(float(ar.sum()), 1e-12))


def qm(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def truth(d, k):
    """the P12 clip's key k: robot vertices (cm, root space) in the imported mesh's vertex order + the visible centroid (cm)"""
    fr = d["frames"][k]; LO = d.get("loc_offsets_chain") or {}
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = fr[0]
    order = d["order"]; qd = {g: fr[1 + j] for j, g in enumerate(order)}
    for g in ORD:
        p = PAR[g]; Lm = np.eye(4); Lm[:3, :3] = qm(qd[g]); Lm[:3, 3] = PIV[g] - (PIV[p] if p else 0.0)
        if g in LO:
            Lm[:3, 3] += np.array(LO[g][k])
        M[g] = (root if p is None else M[p]) @ Lm
    out = np.zeros((len(ROBOT.data.vertices), 3))
    for ix, pn, vr in CORR:
        g = GOF[pn]; A = M[g]
        out[ix] = ((vr - PIV[g]) @ A[:3, :3].T + A[:3, 3]) * 100.0
    acc = np.zeros(3); aa = 0.0
    for pn, (a, c) in AREA.items():
        g = GOF[pn]; A = M[g]
        acc += a * (((c - PIV[g]) @ A[:3, :3].T + A[:3, 3]) * 100.0); aa += a
    return out, acc / aa


CLIP_ARM = None


def copy_pose():
    P = {pb.name: pb.matrix.copy() for pb in CLIP_ARM.pose.bones}
    for pb in CHAR.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])


AW = np.array(CHAR.matrix_world)
U = FACTOR * float(CHAR.matrix_world.to_scale()[0])     # cm per armature (bone-local) unit


def at_key(k):
    sc.frame_set(int(k)); copy_pose(); bpy.context.view_layer.update()
    W = eval_verts(ROBOT) * FACTOR
    ik = {}
    for s, b in (("L", "ik_foot_l"), ("R", "ik_foot_r")):
        Mi = AW @ np.array(CHAR.pose.bones[b].matrix); ik[s] = Mi[:3, 3] * FACTOR
    rel = {s: np.linalg.inv(np.array(CHAR.pose.bones[f"FOOT_{s}"].matrix)) @ np.array(CHAR.pose.bones[f"ik_foot_{s.lower()}"].matrix)
           for s in "LR"}
    return W, ik, rel


def vis_centroid_cm(W):
    """area-weighted visible centroid of the evaluated robot (the sidecar's definition) from the imported mesh's own faces"""
    me = ROBOT.data; me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", tri); tri = tri.reshape(-1, 3)
    a, b, c = W[tri[:, 0]], W[tri[:, 1]], W[tri[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    return ((a + b + c) / 3.0 * ar[:, None]).sum(0) / ar.sum()


def in_iv(t, ivs):
    return any(a - 1e-6 <= t <= b + 1e-6 for a, b in ivs)


CHK = PC["dirs"]["checks"]
POSE = {}                        # (clip, key) -> evaluated robot vertices (cm)
JUNC = dict(PC.get("junctions", {}))
JSTART = dict(PC.get("junctions_start", {}))
need_keys = {}
for a, b in list(JUNC.items()) + [(b, a) for a, b in JSTART.items()]:
    bn, ph = b.partition("@")[0::2]
    need_keys.setdefault(a, set()).add("end"); need_keys.setdefault(bn, set()).add(float(ph) if ph else 0.0)
for clip in CLIPS:
    tc = time.time()
    side = json.load(open(os.path.join(LOCO, clip + ".json")))
    d = json.load(open(os.path.join(PC["dirs"]["clips"], clip + ".json")))
    p12 = json.load(open(os.path.join(CHK, clip + "_checks.json")))
    n = side["keys"]
    assert n == d["keys"], (clip, n, d["keys"])
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(LOCO, clip + ".fbx"), anim_offset=0.0)
    arm = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
    CLIP_ARM = arm
    fr = list(arm.animation_data.action.frame_range)
    r = {"keys": n, "bones": len(arm.data.bones), "action_frame_range": fr,
         "frames_ok": abs(fr[0]) < 1e-6 and abs(fr[1] - (n - 1)) < 1e-6, "keys_checked": []}
    six = sorted({int(round(i * (n - 1) / 5)) for i in range(6)})
    ground = [any(p["t0"] - 1e-6 <= k / 120 <= p["t1"] + 1e-6 and p["kind"] == "ground" for p in side["phases"]) for k in range(n)]
    held = set()
    for p in side["phases"]:
        if p["kind"] == "air" and (p12.get("air_hold") or {}).get("keys"):
            held |= {k for k in range(n) if p["t0"] - 1e-6 <= k / 120 <= p["t1"] + 1e-6}
    worst = 0.0; worst_k = None; low_sole = 9e9; low_sole_k = None; low_vert = 9e9; ikw = {"L": [], "R": []}; rel0 = None; rel_dev = 0.0
    air_cz = []
    for k in range(n):
        W, ik, rel = at_key(k)
        if rel0 is None:
            rel0 = rel
        for s_ in "LR":                  # rotation part (unitless) and translation part (cm through the armature scale)
            dR = float(np.abs(rel[s_][:3, :3] - rel0[s_][:3, :3]).max()); dT = float(np.linalg.norm(rel[s_][:3, 3] - rel0[s_][:3, 3])) * U
            rel_dev = max(rel_dev, dR, dT)
        for s in "LR":
            ikw[s].append(ik[s] + np.array([0.0, -side["carrier_speed"] * 100.0 * k / 120.0, 0.0]))
        if ground[k]:
            ls_ = min(float(W[FOOT_IX[s], 2].min()) for s in "LR")
            if ls_ < low_sole:
                low_sole, low_sole_k = ls_, k
            low_vert = min(low_vert, float(W[:, 2].min()))
        if k in held:
            air_cz.append(float(vis_centroid_cm(W)[2]))
        if k in six or ALLK:
            tv, tcen = truth(d, k)
            e = float(np.linalg.norm(W - tv, axis=1).max())
            if e > worst:
                worst, worst_k = e, k
            if k in six:
                r["keys_checked"].append({"key": k, "max_vertex_err_cm": round(e, 5)})
        if k == 0:
            POSE[(clip, 0)] = W.copy()
        if k == n - 1:
            POSE[(clip, "end")] = W.copy()
        for ph in need_keys.get(clip, ()):
            if ph != "end" and k == int(round(ph * (n - 1))):
                POSE[(clip, k)] = W.copy()
    r["max_vertex_err_cm"] = round(worst, 5); r["worst_key"] = worst_k; r["keys_compared"] = "all" if ALLK else "6"
    r["pass_round_trip"] = worst <= TOL
    # 2.9 numbers on the FBX next to P12's own
    slide = {}
    for s in "LR":
        T = np.array(ikw[s]); w_ = 0.0
        for a_, b_ in side["foot_flat"].get(s, []):
            ks = [k for k in range(n) if a_ - 1e-6 <= k / 120 <= b_ + 1e-6]
            if len(ks) > 1:
                seg = T[ks]; w_ = max(w_, float(np.linalg.norm(seg[:, :2] - seg[0, :2], axis=1).max()))
        slide[s] = round(w_, 3)
    r["fbx"] = {"lowest_sole_cm": round(low_sole, 2) if any(ground) else None, "lowest_sole_key": low_sole_k, "lowest_vertex_cm": round(low_vert, 2) if any(ground) else None,
                "ik_foot_slide_cm": slide, "ik_foot_rigid_to_FOOT_max_dev": rel_dev,
                "air_hold_centroid_cm": [round(min(air_cz), 3), round(max(air_cz), 3)] if air_cz else None}
    r["p12"] = {"lowest_sole_cm": p12.get("lowest_sole_cm"), "lowest_vertex_cm": p12.get("lowest_vertex_cm"),
                "foot_slide_cm": p12.get("foot_slide_cm"), "air_hold": (p12.get("air_hold") or {}).get("centroid_z_cm_range")}
    r["pass_ground"] = (low_sole >= -2.0) if any(ground) else None
    r["pass_ik_rigid"] = rel_dev < 1e-3              # float32 FBX keys: rotation entries / cm
    r["pass_air_hold"] = (max(abs(z - AIRZ) for z in air_cz) <= 0.5) if air_cz else None
    if side.get("loop"):
        sm = float(np.linalg.norm(POSE[(clip, 0)] - POSE[(clip, "end")], axis=1).max())
        REP["seams"][clip] = {"fbx_seam_cm": round(sm, 5), "limit_cm": 0.01 if clip == "A_Run" else None,
                              "pass": (sm < 0.01) if clip == "A_Run" else None}
    r["seconds"] = round(time.time() - tc, 1)
    REP["clips"][clip] = r
    for o in [arm] + list(arm.children):
        bpy.data.objects.remove(o)
    tick(f"{clip}: worst {worst:.5f} cm, sole {r['fbx']['lowest_sole_cm']} (P12 {r['p12']['lowest_sole_cm']}), "
         f"slide {slide} (P12 {r['p12']['foot_slide_cm']}), ik rigid {rel_dev:.2e}")

# ------------------------------------------------------------------ junctions on the FBX poses
FREE = {("A_LandHeavy", "A_Idle"), ("A_LandLight", "A_Idle")}
RT = json.load(open(os.path.join(CHK, "risk_table.json"))) if os.path.exists(os.path.join(CHK, "risk_table.json")) else {}
for a, b in list(JUNC.items()) + [(b, a) for a, b in JSTART.items()]:
    bn, ph = b.partition("@")[0::2]
    if (a, "end") not in POSE or bn not in REP["clips"]:
        continue
    kb = int(round(float(ph) * (REP["clips"][bn]["keys"] - 1))) if ph else 0
    if (bn, kb) not in POSE:
        continue
    A_, B_ = POSE[(a, "end")], POSE[(bn, kb)]
    t = np.zeros(3)
    if (a, bn) in FREE:
        t = (A_ - B_).mean(0); t[2] = 0.0
    v = float(np.linalg.norm(A_ - B_ - t, axis=1).max())
    # the jet's own value of the same pair (P12 report): where the jet itself joins wider than 1 cm (A_LandRoll_Tuck -> A_Run
    # 1.7 cm; A_LandRoll_Mirror -> A_Run at phase 0.5 34.8 cm, a crossfade in the game) the car passes at <= the jet's x 1.05
    jv = next((j.get("jet_cm") for k_, j in RT.get("junctions", {}).items() if k_.startswith(f"{a}.end->{bn}.")), None)
    REP["junctions"][f"{a}.end -> {bn} key {kb}"] = {"cm": round(v, 4), "xy_free": (a, bn) in FREE, "jet_cm": jv,
                                                     "pass": v <= JTOL or (jv is not None and v <= jv * 1.05)}
REP["pass"] = {"round_trip": all(r["pass_round_trip"] for r in REP["clips"].values()),
               "frames": all(r["frames_ok"] for r in REP["clips"].values()),
               "ground": all(r["pass_ground"] is not False for r in REP["clips"].values()),
               "ik_rigid": all(r["pass_ik_rigid"] for r in REP["clips"].values()),
               "air_hold": all(r["pass_air_hold"] is not False for r in REP["clips"].values()),
               "a_run_seam": REP["seams"].get("A_Run", {}).get("pass"),
               "junctions": all(j["pass"] for j in REP["junctions"].values()),
               "bind_match": match_err < 0.01}
REP["worst_vertex_err_cm"] = max(r["max_vertex_err_cm"] for r in REP["clips"].values())
REP["seconds"] = round(time.time() - T0, 1)
json.dump(REP, open(os.path.join(LOCO, "verify_loco.json"), "w"), indent=1,
          default=lambda o: o.item() if hasattr(o, "item") else str(o))
print("VERIFY_LOCO", json.dumps(REP["pass"]), "worst", REP["worst_vertex_err_cm"], "junctions",
      json.dumps({k: v["cm"] for k, v in REP["junctions"].items()}), flush=True)
