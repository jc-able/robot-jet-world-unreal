"""verify_clips_car.py - the car export checked in a FRESH factory Blender (no master open), SPEC_LAMBO 2.12 row 1 + 2.7 / P5.

  RJ_CHAR_CONFIG=car_<tag>.json memgate.py run --need 6 -- Blender -b --factory-startup \
      --python Tools/blender/car/export/verify_clips_car.py

Imports RJ_Character.fbx and every clip FBX (anim_offset 0) and writes verify/verify.json:
1. round trip: visible-part vertices vs the master (verify/_data, 6 keys per clip) <= vertex_tol_cm (0.02); frames; the
   sidecar stage intervals vs the master's visibility at those keys
2. junctions <= junction_tol_cm (1 cm): clip end vs next clip start (config verify.junctions) and the A_Run junctions
   (P2's retargeted A_Run posed on this skeleton: fold start = A_Run key ka0, unfold end = the anchor's A_Run key);
   measured on the visible vertices after removing the carrier difference (centroid aligned; the raw root-space numbers
   are reported too: the fold ends in the air, A_CarPose is a ground clip)
3. wheels (the P5 rerun on the real rig): every stage's wheel PART bones spun 0..360 deg about their stage_hubs
   part_hub_cm / part_axle (the runtime formula); every wheel vertex stays on its circle (<= wheel_tol_cm) about the
   wheels.json axis; plus the bone-space unit test (part_hub_cm / hub_bone_cm through the posed bones = hub_cm), an
   independent axle check (tread points rotated about the axle stay on the tyre surface) and contact_cm.z in A_CarPose
4. sockets: CarGun +X / +Z in A_CarPose vs component +Y / +Z (0.1 deg), location vs component_cm
5. the centroid sign (D46, SPEC 2.12 centroid row, E1): on the config's centroid clip the sidecar centroid y against the
   re-imported visible centroid in Blender and UE axes, with numbers."""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_export_lib as L
import char_config

CFG = L.CFG
VC = CFG["verify"]
DIRS = char_config.out_dirs(CFG)
CH, VD, OUTV = DIRS["out"], DIRS["vdata"], DIRS["verify"]
CLIPS = [c for c in CFG["clips"]["order"] if os.path.exists(os.path.join(CH, "clips", c + ".fbx"))]
FACES = dict(np.load(os.path.join(VD, "faces.npz")))
PINFO = json.load(open(os.path.join(VD, "parts.json")))
STAGE_MESH = dict(CFG["stage_mesh"])
T0 = time.time()
REP = {"config": CFG["_path"], "tag": CFG["tag"], "clips": {}, "junctions": {}, "pass": {}}


def tick(n):
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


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
VIDX = {}
for mn, o in MESH.items():
    me = o.data
    gi = np.full(len(me.vertices), -1, np.int32)
    for v in me.vertices:
        if len(v.groups):
            gi[v.index] = v.groups[0].group
    names = {g.index: g.name for g in o.vertex_groups}
    VIDX[mn] = {names[k]: np.where(gi == k)[0] for k in np.unique(gi) if k >= 0}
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


robot = MESH[STAGE_MESH[CFG["robot_stage"]]]
rv = eval_verts(robot)
FACTOR = float(VC["robot_height_cm"]) / (rv[:, 2].max() - rv[:, 2].min())          # E5: robot height = H x 100
AW = np.array(CHAR.matrix_world)                                                     # armature object -> world (import)
REP["character"] = {"bones": len(CB), "meshes": sorted(MESH), "to_cm_factor": FACTOR,
                    "slots": {n: [m.name for m in o.data.materials] for n, o in MESH.items()},
                    "verts": {n: len(o.data.vertices) for n, o in MESH.items()},
                    "ik_deform": [CB[b].use_deform for b in ("ik_foot_l", "ik_foot_r")],
                    "armature_world_scale": [round(float(x), 6) for x in CHAR.matrix_world.to_scale()]}
tick("character imported")
CLIP_ARM = None


def copy_pose():
    P = {pb.name: pb.matrix.copy() for pb in CLIP_ARM.pose.bones}
    for pb in CHAR.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])


def part_verts():
    out = {}
    for mn, o in MESH.items():
        W = eval_verts(o) * FACTOR
        for p, ix in VIDX[mn].items():
            out[p] = W[ix]
    return out


def at_key(k):
    sc.frame_set(int(k)); copy_pose(); bpy.context.view_layer.update()
    return part_verts()


def centroid(pv, vis_stages):
    acc = np.zeros(3); A = 0.0
    for p, v in pv.items():
        if PINFO["stage_of"][p] not in vis_stages:
            continue
        f = FACES[p]
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
        ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        acc += ((a + b + c) / 3.0 * ar[:, None]).sum(0); A += ar.sum()
    return acc / max(A, 1e-12)


def vis_at(side, t):
    dur = side["duration"]
    return {s for s, iv in side["stages"].items()
            if any((a - 1e-4 <= t < b - 1e-4) or (abs(t - dur) < 1e-4 and abs(b - dur) < 1e-4 and a <= t) for a, b in iv)}


S_ARM = float(CHAR.matrix_world.to_scale()[0])
U = FACTOR * S_ARM                       # cm per armature (bone-local) unit


def armpose(name):
    """the CHARACTER bone's pose in root space, cm, rotation orthonormal (world pose of the imported armature x FACTOR)"""
    M = AW @ np.array(CHAR.pose.bones[name].matrix)
    M[:3, :3] /= np.linalg.norm(M[:3, :3], axis=0)
    M[:3, 3] *= FACTOR
    return M


WJ_CLIP = next(s for s in CFG["sockets"] if s["kind"] == "wheels_car")["clip"]
# ------------------------------------------------------------------ 1. round trip per clip (+ keep junction poses)
POSES = {}
SIDES = {}
KEEP = {}                                  # clip -> its imported armature (kept: A_CarPose and the centroid clip)
for clip in CLIPS:
    tc = time.time()
    side = json.load(open(os.path.join(CH, "clips", clip + ".json")))
    SIDES[clip] = side
    vd = dict(np.load(os.path.join(VD, clip + ".npz")))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(CH, "clips", clip + ".fbx"), anim_offset=0.0)
    arm = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
    CLIP_ARM = arm
    fr = list(arm.animation_data.action.frame_range)
    r = {"bones": len(arm.data.bones), "keys": side["keys"], "action_frame_range": fr,
         "frames_ok": abs(fr[0]) < 1e-6 and abs(fr[1] - (side["keys"] - 1)) < 1e-6, "frames": []}
    for j, k in enumerate(vd["idx"].tolist()):
        pv = at_key(k)
        vis = {s for s in STAGE_MESH if bool(vd[f"vis|{k}|{s}"])}
        vis_side = vis_at(side, k / 120.0)
        errs = [float(np.linalg.norm(pv[p] - vd[f"int|{k}|{p}"], axis=1).max()) for p in pv if PINFO["stage_of"][p] in vis]
        c = centroid(pv, vis)
        r["frames"].append({"key": k, "visible_master": sorted(vis), "visible_sidecar": sorted(vis_side),
                            "vis_match": vis == vis_side, "max_vertex_err_cm": round(max(errs), 5) if errs else None,
                            "visible_centroid_ue_cm": L.ue(c, 2)})
        if k == 0:
            POSES[(clip, "start")] = (pv, vis)
        if k == side["keys"] - 1:
            POSES[(clip, "end")] = (pv, vis)
    r["max_vertex_err_cm"] = max(f["max_vertex_err_cm"] or 0 for f in r["frames"])
    r["vis_all_match"] = all(f["vis_match"] for f in r["frames"])
    # visibility on every key: the master (fade >= 0.5) vs the sidecar intervals
    mism = [k for k in range(side["keys"]) if {s for s in STAGE_MESH if bool(vd[f"visall|{s}"][k])} != vis_at(side, k / 120.0)]
    r["vis_mismatch_keys_all"] = len(mism)
    r["vis_mismatch_examples"] = mism[:8]
    r["seconds"] = round(time.time() - tc, 1)
    REP["clips"][clip] = r
    if clip in (VC.get("centroid_clip"), WJ_CLIP):
        KEEP[clip] = arm
    else:
        for o in [arm] + list(arm.children):
            bpy.data.objects.remove(o)
    tick(f"{clip}: worst {r['max_vertex_err_cm']} cm, frames_ok {r['frames_ok']}, vis {r['vis_all_match']}, "
         f"all-key vis mismatches {len(mism)}")


def clip_arm(clip):
    return KEEP.get(clip)


# ------------------------------------------------------------------ 2. junctions
def run_pose(k):
    """P2's A_Run key k on this skeleton: body = RIG_WORLD location (root relative), group local quaternions, parts rigid"""
    R_ = json.load(open(VC["run_json"]))
    f = R_["frames"][k]
    for pb in CHAR.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    rest_body = CB["body"].matrix_local.translation
    w = Vector(f[0]) * 100.0 / U
    CHAR.pose.bones["body"].location = (w - rest_body)
    for j, g in enumerate(R_["order"]):
        CHAR.pose.bones[g].rotation_quaternion = Quaternion(f[1 + j])
    bpy.context.view_layer.update()
    return part_verts(), {CFG["robot_stage"]}


def junction(a, b, label):
    pa, va = a
    pb_, vb = b
    common = [p for p in pa if PINFO["stage_of"][p] in (va & vb)]
    if not common:
        return {"label": label, "error": f"no common visible stage {sorted(va)} vs {sorted(vb)}"}
    ca, cb = centroid(pa, va & vb), centroid(pb_, va & vb)
    raw = max(float(np.linalg.norm(pa[p] - pb_[p], axis=1).max()) for p in common)
    al = max(float(np.linalg.norm((pa[p] - ca) - (pb_[p] - cb), axis=1).max()) for p in common)
    return {"label": label, "stages": sorted(va & vb), "max_vertex_cm_aligned": round(al, 4), "max_vertex_cm_root_space": round(raw, 3),
            "centroid_diff_ue_cm": L.ue(cb - ca, 3), "pass": al <= VC["junction_tol_cm"]}


for a, ea, b, eb in VC["junctions"]:
    if (a, ea) in POSES and (b, eb) in POSES:
        REP["junctions"][f"{a}_{ea}_vs_{b}_{eb}"] = junction(POSES[(a, ea)], POSES[(b, eb)], f"{a} {ea} vs {b} {eb}")
for a, ea, b, eb in VC.get("run_junctions", []):
    if a == "A_Run":
        pr = run_pose(int(ea)); other = POSES.get((b, eb))
        if other:
            REP["junctions"][f"A_Run_{ea}_vs_{b}_{eb}"] = junction(pr, other, f"A_Run key {ea} vs {b} {eb}")
    else:
        pr = run_pose(int(eb)); other = POSES.get((a, ea))
        if other:
            REP["junctions"][f"{a}_{ea}_vs_A_Run_{eb}"] = junction(other, pr, f"{a} {ea} vs A_Run key {eb}")
tick("junctions")

# ------------------------------------------------------------------ 3. wheels: P5 on the real rig (part bones spun)
WJ = json.load(open(os.path.join(CH, next(s for s in CFG["sockets"] if s["kind"] == "wheels_car")["file"])))
b_of_ue = lambda v: np.array([v[0], -v[1], v[2]], float)        # UE bone / component -> Blender


def set_base_carpose():
    global CLIP_ARM
    arm = clip_arm(WJ["clip"])
    CLIP_ARM = arm
    sc.frame_set(int(WJ["key"])); copy_pose(); bpy.context.view_layer.update()


def set_base_rest():
    for pb in CHAR.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def spin_parts(parts, theta, sgn):
    """runtime formula on the part bones: delta = T(part_hub) Q(part_axle, sgn theta) T(-part_hub) (bone space)"""
    base = {p: CHAR.pose.bones[p].matrix_basis.copy() for p in parts}
    for p, e in parts.items():
        h = Vector(b_of_ue(e["part_hub_cm"]) / U); a = Vector(b_of_ue(e["part_axle"])).normalized()
        # UE right-handed quaternion math on left-handed axes = Blender rotation about the Y-negated axis by -angle
        D = Matrix.Translation(h) @ Quaternion(a, -sgn * theta).to_matrix().to_4x4() @ Matrix.Translation(-h)
        CHAR.pose.bones[p].matrix_basis = base[p] @ D
    return base


def restore(base):
    for p, M in base.items():
        CHAR.pose.bones[p].matrix_basis = M


def wheel_p5(stage, parts, hub_b, axle_b, sgn, n=121):
    """vertices of the given part bones spun; max distance from each vertex's ideal circle about (hub_b, axle_b) (Blender
    armature cm); also the spin angle error of the first vertex"""
    pv0 = part_verts()
    V0 = np.concatenate([pv0[p] for p in parts])
    a = axle_b / np.linalg.norm(axle_b)
    d0 = V0 - hub_b; ax0 = d0 @ a; r0 = np.linalg.norm(d0 - np.outer(ax0, a), axis=1)
    worst, ang_err = 0.0, 0.0
    for i in range(n):
        th = 2 * math.pi * i / (n - 1)
        base = spin_parts(parts, th, sgn)
        bpy.context.view_layer.update()
        pv = part_verts()
        V = np.concatenate([pv[p] for p in parts])
        d = V - hub_b; ax = d @ a; r = np.linalg.norm(d - np.outer(ax, a), axis=1)
        worst = max(worst, float(np.sqrt((ax - ax0) ** 2 + (r - r0) ** 2).max()))
        # the expected UE spin: Q(axle_ue, sgn th) on UE vectors == Blender rotation by -sgn th about axle_b
        exp = np.array([L.qrot(v, a, -sgn * th) for v in d0[:50]]) + hub_b
        ang_err = max(ang_err, float(np.linalg.norm(V[:50] - exp, axis=1).max()))
        restore(base)
    bpy.context.view_layer.update()
    return {"vertices": int(len(V0)), "max_off_circle_cm": round(worst, 6), "max_vs_runtime_formula_cm": round(ang_err, 6)}


W5 = {"rule": f"every wheel vertex on its circle within {VC['wheel_tol_cm']} cm while the wheel PART bones spin 0..360 deg "
              "about stage_hubs part_hub_cm / part_axle (runtime formula), 121 samples", "car_hold": {}, "stages": {}}
set_base_carpose()
pv_hold = part_verts()
sgn = None
for wn, w in WJ["wheels"].items():
    if "stage_hubs" not in w:
        continue
    sgn = int(w["spin_sign_ue"])
    sh = w["stage_hubs"][WJ["stage"]]
    hub_b = b_of_ue(w["hub_cm"]); axle_b = b_of_ue(w["axle_ue"])
    rec = wheel_p5(WJ["stage"], sh["parts"], hub_b, axle_b, sgn)
    # bone-space unit test on posed bones (A_CarPose): part_hub_cm / hub_bone_cm -> component hub
    ut = []
    for p, e in sh["parts"].items():
        Pp = armpose(p)
        hp = Pp[:3, :3] @ b_of_ue(e["part_hub_cm"]) + Pp[:3, 3]
        ap = Pp[:3, :3] @ b_of_ue(e["part_axle"])
        ut.append((float(np.linalg.norm(hp - hub_b)), math.degrees(math.acos(max(-1, min(1, float(ap @ axle_b)))))))
    Pg = armpose(w["group"])
    hg = Pg[:3, :3] @ b_of_ue(w["hub_bone_cm"]) + Pg[:3, 3]
    ag = Pg[:3, :3] @ b_of_ue(w["axle_bone"])
    rec["unit_test_part_hub_cm"] = round(max(u[0] for u in ut), 6)
    rec["unit_test_part_axle_deg"] = round(max(u[1] for u in ut), 6)
    rec["unit_test_group_hub_cm"] = round(float(np.linalg.norm(hg - hub_b)), 6)
    rec["unit_test_group_axle_deg"] = round(math.degrees(math.acos(max(-1, min(1, float(ag @ axle_b))))), 6)
    # contact: the tread circle's bottom through the re-imported pose + the lowest tyre vertex
    Vt = np.concatenate([pv_hold[p] for p in w["seed_parts"]])
    up = np.array([0.0, 0, 1.0]) - axle_b * axle_b[2]; up /= np.linalg.norm(up)
    rec["contact_z_cm_wheels_json"] = w["contact_cm"][2]
    rec["contact_z_cm_fbx"] = round(float((hub_b - up * w["radius_cm"])[2]), 4)
    rec["lowest_tyre_vertex_z_cm_fbx"] = round(float(Vt[:, 2].min()), 4)
    rec["contact_pass"] = abs(w["contact_cm"][2]) <= VC["contact_tol_cm"]
    # independent axle check: tread points rotated about the axle stay on the tyre surface (BVH of the tyre triangles)
    vs, fs, off = [], [], 0
    for p in w["seed_parts"]:
        vs.append(pv_hold[p]); fs.append(FACES[p] + off); off += len(pv_hold[p])
    VV = np.concatenate(vs); FF = np.concatenate(fs)
    bvh = BVHTree.FromPolygons([Vector(v) for v in VV], FF.tolist())
    d = VV - hub_b; axv = d @ axle_b; rr = np.linalg.norm(d - np.outer(axv, axle_b), axis=1)
    tread = VV[(rr >= 0.95 * w["radius_cm"]) & (np.abs(axv) <= 0.3 * w["width_cm"])]
    ind = {}
    for deg in (5, 30, 90, 180):
        Q = np.array([L.qrot(v - hub_b, axle_b, math.radians(deg)) + hub_b for v in tread])
        dist = np.array([bvh.find_nearest(Vector(q))[3] for q in Q])
        ind[str(deg)] = [round(float(np.percentile(dist, 95)), 3), round(float(dist.max()), 3)]
    rec["independent_axle_tread_to_surface_cm_p95_max"] = ind
    rec["tread_points"] = int(len(tread))
    W5["car_hold"][wn] = rec
tick("wheels car hold")
set_base_rest()
for wn, w in WJ["wheels"].items():
    for s, e in w.get("stage_hubs", {}).items():
        if "parts" not in e or not e["parts"]:
            W5["stages"].setdefault(s, {})[wn] = {"error": e.get("error", "no parts")}
            continue
        Pg = armpose(w["group"])
        hub_b = Pg[:3, :3] @ b_of_ue(e["hub_bone_cm"]) + Pg[:3, 3]
        axle_b = Pg[:3, :3] @ b_of_ue(e["axle_bone"])
        W5["stages"].setdefault(s, {})[wn] = wheel_p5(s, e["parts"], hub_b, axle_b, int(w["spin_sign_ue"]), n=61)
        W5["stages"][s][wn]["parts"] = sorted(e["parts"])
tick("wheels stage hubs")
allw = [r["max_off_circle_cm"] for r in W5["car_hold"].values()] + \
       [r["max_off_circle_cm"] for st in W5["stages"].values() for r in st.values() if "max_off_circle_cm" in r]
W5["worst_off_circle_cm"] = max(allw) if allw else None
W5["contact_z_cm"] = {k: v["contact_z_cm_wheels_json"] for k, v in W5["car_hold"].items()}
REP["wheels_p5"] = W5

# ------------------------------------------------------------------ 4. sockets in A_CarPose
SO = json.load(open(os.path.join(CH, "sockets.json")))
set_base_carpose()
sres = {}
for n_, s_ in SO["sockets"].items():
    if not n_.startswith("CarGun"):
        continue
    Pb = armpose(s_["bone"])
    X = Pb[:3, :3] @ b_of_ue(s_["forward_ue_bone"]); Z = Pb[:3, :3] @ b_of_ue(s_["up_ue_bone"])
    # the rotator itself -> axes (UE FRotationMatrix), then Blender
    p, y, r = (math.radians(s_["rotation_deg"][k]) for k in ("pitch", "yaw", "roll"))
    Xr = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
    Zr = np.array([-(math.cos(r) * math.sin(p) * math.cos(y) + math.sin(r) * math.sin(y)),
                   math.cos(y) * math.sin(r) - math.cos(r) * math.sin(p) * math.sin(y), math.cos(r) * math.cos(p)])
    Xw = Pb[:3, :3] @ b_of_ue(Xr); Zw = Pb[:3, :3] @ b_of_ue(Zr)
    loc = Pb[:3, :3] @ b_of_ue(s_["location_cm"]) + Pb[:3, 3]
    ang = lambda u, v: math.degrees(math.acos(max(-1, min(1, float(u @ v) / np.linalg.norm(u) / np.linalg.norm(v)))))
    sres[n_] = {"forward_vs_car_forward_deg": round(ang(Xw, np.array([0, -1.0, 0])), 5),
                "up_vs_up_deg": round(ang(Zw, np.array([0, 0, 1.0])), 5),
                "axes_field_vs_rotator_deg": round(max(ang(X, Xw), ang(Z, Zw)), 5),
                "location_vs_component_cm": round(float(np.linalg.norm(loc - b_of_ue(s_["component_cm"]))), 5)}
REP["sockets"] = sres
tick("sockets")

# ------------------------------------------------------------------ 5. centroid sign on the centroid clip (D46 / E1)
cc = VC.get("centroid_clip")
if cc in SIDES and clip_arm(cc):
    side = SIDES[cc]
    CLIP_ARM = clip_arm(cc)
    rows = []
    for row in side["centroid"]:
        t, x, y, z = row
        k = int(round(t * 120))
        if k >= side["keys"]:
            continue
        pv = at_key(k)
        c = centroid(pv, vis_at(side, k / 120.0))
        rows.append({"t": t, "key": k, "sidecar_y": y, "fbx_visible_blender_y": round(float(c[1]), 3),
                     "fbx_visible_ue_y": round(float(-c[1]), 3), "sidecar_x": x, "fbx_visible_x": round(float(c[0]), 3)})
    big = max(rows, key=lambda r: abs(r["sidecar_y"]))
    same_ue = sum(1 for r in rows if abs(r["sidecar_y"]) > 2 and np.sign(r["sidecar_y"]) == np.sign(r["fbx_visible_ue_y"]))
    same_bl = sum(1 for r in rows if abs(r["sidecar_y"]) > 2 and np.sign(r["sidecar_y"]) == np.sign(r["fbx_visible_blender_y"]))
    nbig = sum(1 for r in rows if abs(r["sidecar_y"]) > 2)
    REP["centroid_sign"] = {
        "clip": cc, "centroid_space": side.get("centroid_space"),
        "rows_abs_y_gt_2cm": nbig, "sign_agrees_with_ue_y": same_ue, "sign_agrees_with_blender_y": same_bl,
        "largest_abs_y_row": big,
        "max_abs_diff_sidecar_vs_fbx_ue_y_cm": round(max(abs(r["sidecar_y"] - r["fbx_visible_ue_y"]) for r in rows), 3),
        "note": "the sidecar y is UE component space (+Y = forward = Blender -Y) already; the D46 bridged centroid differs "
                "from the plain visible centroid by the bridging, so compare signs and size. The car's def must read it as "
                "it is: DA_Car.bSidecarYIsUE = true (RJCharacter.cpp SidecarY); the jet's false (the double flip E1) must "
                "not be used for the car.",
        "rows": rows}
    tick("centroid sign")

# ------------------------------------------------------------------ verdict
REP["pass"]["round_trip"] = all(r["max_vertex_err_cm"] <= VC["vertex_tol_cm"] and r["frames_ok"] for r in REP["clips"].values())
REP["pass"]["visibility_6keys"] = all(r["vis_all_match"] for r in REP["clips"].values())
REP["pass"]["junctions"] = all(j.get("pass") for j in REP["junctions"].values())
REP["pass"]["wheels_on_circle"] = W5["worst_off_circle_cm"] is not None and W5["worst_off_circle_cm"] <= VC["wheel_tol_cm"]
REP["pass"]["contact_z"] = all(v["contact_pass"] for v in W5["car_hold"].values())
REP["pass"]["sockets"] = all(v["forward_vs_car_forward_deg"] <= 0.1 and v["up_vs_up_deg"] <= 0.1 and v["location_vs_component_cm"] <= 0.1
                             for v in sres.values())
REP["worst_vertex_err_cm"] = max(r["max_vertex_err_cm"] for r in REP["clips"].values())
REP["total_s"] = round(time.time() - T0, 1)
json.dump(REP, open(os.path.join(OUTV, "verify.json"), "w"), indent=1, default=str)
print("VERIFY_DONE", json.dumps(REP["pass"]), "worst", REP["worst_vertex_err_cm"])
