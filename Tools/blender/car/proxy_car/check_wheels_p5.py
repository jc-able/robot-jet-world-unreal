"""check_wheels_p5.py - the Blender half of P5 on the C7 proxy car (SPEC_LAMBO 2.7 proof, the method of
07_chain/proofs/wheels): every wheel vertex stays on its circle (hub, axle of wheels_proxy.json) through A_WheelSpinTest.
  memgate.py run --need 4 -- Blender -b --factory-startup --python check_wheels_p5.py
Pass 1 MASTER: the proxy master, 121 samples (film 0..24 step 0.2), wheel part world vertices relative to the A_CarPose
  carrier (root under the hold centroid, z 0) -> Blender cm.
Pass 2 FBX: fresh factory scene, RJ_Character.fbx + A_WheelSpinTest.fbx (anim_offset 0), the character armature driven from
  the clip armature (verify_clips' copy_pose), all 121 keys, deformed vertices x the verify unit factor.
Per wheel and frame: wobble = sqrt(axial shift^2 + radius change^2) of each vertex against its frame-0 position about the
  json hub/axle (pass <= 0.5 cm); spin angle of each vertex about the axle vs the keyed 360 deg x t (sign: + about +X =
  rolling forward); the A_CarPose frame-0 tyre contact z (pass 0 +-1 cm); a negative control (axle tilted 2 deg, hub moved
  1 cm) must FAIL. Fix round: A_WheelSteerTest (master + FBX): per key the Kabsch motion of each wheel keeps its hub
  (<= 0.1 cm) and turns by the keyed angle about the vertical (<= 0.1 deg; rear wheels 0).
  -> SourceArt/car/proxy/verify/p5_wheels.json"""
import bpy, json, math, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import char_config

CFG = char_config.load()
D = char_config.out_dirs(CFG)
OUT = D["out"]
WJ = json.load(open(os.path.join(OUT, "wheels_proxy.json")))
SIDE = json.load(open(os.path.join(D["clips"], "A_WheelSpinTest.json")))
N = SIDE["keys"]
DUR = SIDE["duration"]
REP = {"clip": "A_WheelSpinTest", "keys": N, "limit_cm": 0.5, "wheels": {}}


def circle_errors(V, hub, axle):
    """V (F, n, 3) cm. Returns per-frame max wobble (cm) and per-frame mean signed angle (deg, about axle) vs frame 0."""
    d = V - hub
    ax = d @ axle
    rad_v = d - ax[..., None] * axle
    rr = np.linalg.norm(rad_v, axis=-1)
    wob = np.sqrt((ax - ax[0]) ** 2 + (rr - rr[0]) ** 2)
    ok = rr[0] > 1.0                                              # vertices off the axle carry the angle
    u0 = rad_v[0][ok] / rr[0][ok][:, None]
    ang = []
    for f in range(V.shape[0]):
        u = rad_v[f][ok] / rr[f][ok][:, None]
        s = (np.cross(u0, u) @ axle); c = (u0 * u).sum(-1)
        ang.append(float(np.degrees(np.arctan2(s.mean(), c.mean()))))
    return wob.max(1), np.unwrap(np.radians(ang))


def kabsch(A, B):
    """rigid B ~ R A + t (rows); returns R, t."""
    ca, cb = A.mean(0), B.mean(0)
    U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R_ = Vt.T @ np.diag([1, 1, d]) @ U.T
    return R_, cb - R_ @ ca


STEER = json.load(open(os.path.join(os.path.dirname(CFG["paths"]["rig_json"]), "rig_proxy.json")))["steer_test"]
ST_ROWS = np.array(STEER["rows_film_deg"])
ST_N = len(ST_ROWS)


def steer_summarise(tag, Vs):
    """fix round: A_WheelSteerTest. Per key, the rigid motion of each wheel's vertices from key 0 (Kabsch): the hub
    (wheels_proxy.json hub_cm_blender) must stay put (pass 0.1 cm) and the rotation must be Rz(keyed angle) about the hub
    vertical (pass 0.1 deg); rear wheels 0 deg."""
    out = {}
    for g, w in WJ["wheels"].items():
        hub = np.array(w["hub_cm_blender"])
        want = ST_ROWS[:, 1] if g in STEER["groups"] else np.zeros(ST_N)
        hub_err, ang_err, tilt = 0.0, 0.0, 0.0
        for k in range(ST_N):
            R_, t_ = kabsch(Vs[g][0], Vs[g][k])
            hub_err = max(hub_err, float(np.linalg.norm(R_ @ hub + t_ - hub)))
            ang = math.degrees(math.atan2(R_[1, 0], R_[0, 0]))
            ang_err = max(ang_err, abs(ang - want[k]))
            tilt = max(tilt, math.degrees(math.acos(min(1.0, R_[2, 2]))))
        out[g] = {"hub_move_max_cm": round(hub_err, 6), "angle_err_max_deg": round(ang_err, 6), "tilt_max_deg": round(tilt, 6),
                  "keyed_range_deg": [round(float(want.min()), 3), round(float(want.max()), 3)]}
    REP.setdefault("steer", {})[tag] = out


def summarise(tag, Vw):
    t = np.arange(N) / 120.0
    want = 360.0 * t / DUR
    for g, w in WJ["wheels"].items():
        hub = np.array(w["hub_cm_blender"]); axle = np.array(w["axle_blender"]); axle /= np.linalg.norm(axle)
        wob, ang = circle_errors(Vw[g], hub, axle)
        angd = np.degrees(ang)
        # the last key (360 deg) wraps to 0 in atan2; unwrap keeps the run continuous from 0 -> 360
        e = REP["wheels"].setdefault(g, {})
        e[tag] = {"wobble_max_cm": round(float(wob.max()), 6), "angle_err_max_deg": round(float(np.abs(angd - want).max()), 5),
                  "angle_end_deg": round(float(angd[-1]), 4), "lowest_z_cm_frame0": round(float(Vw[g][0][:, 2].min()), 4),
                  "lowest_z_range_cm": [round(float(Vw[g][:, :, 2].min(1).min()), 4), round(float(Vw[g][:, :, 2].min(1).max()), 4)]}
        if tag == "fbx":                                          # negative control on the same data
            a2 = axle + np.array([0.0, 0.0, math.tan(math.radians(2.0))]); a2 /= np.linalg.norm(a2)
            wob2, _ = circle_errors(Vw[g], hub + np.array([0.0, 1.0, 0.0]), a2)
            e["negative_control_cm"] = round(float(wob2.max()), 4)


# ------------------------------------------------------------------ pass 1: the master
import rj_skeleton as rj
bpy.ops.wm.open_mainfile(filepath=rj.MASTER)
rig = rj.load()
S0 = rj.sample(rig, [0.0])
cen0 = rj.visible_centroid(rig, S0)
C = np.array([cen0[0][0], cen0[0][1], 0.0]) * rj.CM                 # A_CarPose / A_WheelSpinTest carrier (v = 0, ground 0)
times = rj.film_times(0, 24, 120)
S = rj.sample(rig, times)
VW = {}
for g, w in WJ["wheels"].items():
    arr = []
    for pn in w["parts"]:
        o = bpy.data.objects[pn]
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        M = S["Mp"][pn]
        arr.append(np.einsum("fij,nj->fni", M[:, :3, :3], co) * rj.CM + M[:, None, :3, 3] * rj.CM - C)
    VW[g] = np.concatenate(arr, 1)
summarise("master", VW)
SS = rj.sample(rig, ST_ROWS[:, 0])
VS = {}
for g, w in WJ["wheels"].items():
    arr = []
    for pn in w["parts"]:
        o = bpy.data.objects[pn]
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        M = SS["Mp"][pn]
        arr.append(np.einsum("fij,nj->fni", M[:, :3, :3], co) * rj.CM + M[:, None, :3, 3] * rj.CM - C)
    VS[g] = np.concatenate(arr, 1)
steer_summarise("master", VS)
REP["carpose_contact_z_cm_master"] = {g: round(float(VW[g][0][:, 2].min()), 4) for g in VW}

# ------------------------------------------------------------------ pass 2: FBX round trip in a fresh factory scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 120; sc.render.fps_base = 1.0
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "RJ_Character.fbx"), anim_offset=0.0)
new = [o for o in bpy.data.objects if o not in before]
CHAR = next(o for o in new if o.type == "ARMATURE")
MESH = next(o for o in new if o.type == "MESH")
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=os.path.join(D["clips"], "A_WheelSpinTest.fbx"), anim_offset=0.0)
CLIP = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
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


rv = eval_verts(MESH)
FACTOR = float(CFG["verify"]["robot_height_cm"]) / (rv[:, 2].max() - rv[:, 2].min())
REP["fbx_unit_factor"] = FACTOR
gi = np.full(len(MESH.data.vertices), -1, np.int32)
for v in MESH.data.vertices:
    if len(v.groups):
        gi[v.index] = v.groups[0].group
gname = {g.index: g.name for g in MESH.vertex_groups}
VIX = {gname[k]: np.where(gi == k)[0] for k in np.unique(gi) if k >= 0}
VF = {g: [] for g in WJ["wheels"]}
for f in range(N):
    sc.frame_set(f)
    P = {pb.name: pb.matrix.copy() for pb in CLIP.pose.bones}
    for pb in CHAR.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])
    Wv = eval_verts(MESH) * FACTOR
    for g, w in WJ["wheels"].items():
        VF[g].append(np.concatenate([Wv[VIX[pn]] for pn in w["parts"]]))
VF = {g: np.array(v) for g, v in VF.items()}
summarise("fbx", VF)
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=os.path.join(D["clips"], STEER["clip"] + ".fbx"), anim_offset=0.0)
CLIP2 = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")
VSF = {g: [] for g in WJ["wheels"]}
for f in range(ST_N):
    sc.frame_set(f)
    P = {pb.name: pb.matrix.copy() for pb in CLIP2.pose.bones}
    for pb in CHAR.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])
    Wv = eval_verts(MESH) * FACTOR
    for g, w in WJ["wheels"].items():
        VSF[g].append(np.concatenate([Wv[VIX[pn]] for pn in w["parts"]]))
steer_summarise("fbx", {g: np.array(v) for g, v in VSF.items()})
REP["vertex_order_master_vs_fbx_cm"] = {g: round(float(np.abs(np.sort(VW[g][0], 0) - np.sort(VF[g][0], 0)).max()), 5) for g in VF}
W_all = [e[k]["wobble_max_cm"] for e in REP["wheels"].values() for k in ("master", "fbx")]
A_all = [e[k]["angle_err_max_deg"] for e in REP["wheels"].values() for k in ("master", "fbx")]
Z_all = [e[k]["lowest_z_cm_frame0"] for e in REP["wheels"].values() for k in ("master", "fbx")]
NC = [e["negative_control_cm"] for e in REP["wheels"].values()]
REP["worst"] = {"wobble_cm": max(W_all), "angle_err_deg": max(A_all), "contact_z_abs_cm": max(abs(z) for z in Z_all),
                "negative_control_min_cm": min(NC)}
ST_all = [e for t_ in REP["steer"].values() for e in t_.values()]
REP["worst"]["steer_hub_move_cm"] = max(e["hub_move_max_cm"] for e in ST_all)
REP["worst"]["steer_angle_err_deg"] = max(e["angle_err_max_deg"] for e in ST_all)
REP["pass"] = bool(max(W_all) <= 0.5 and max(abs(z) for z in Z_all) <= 1.0 and min(NC) > 0.5 and max(A_all) < 0.1
                   and REP["worst"]["steer_hub_move_cm"] <= 0.1 and REP["worst"]["steer_angle_err_deg"] <= 0.1)
json.dump(REP, open(os.path.join(D["verify"], "p5_wheels.json"), "w"), indent=1)
print("P5_DONE", json.dumps(REP["worst"]), "PASS" if REP["pass"] else "FAIL")
