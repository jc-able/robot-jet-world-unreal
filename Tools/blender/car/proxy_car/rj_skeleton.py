"""rj_skeleton - the ONE shared skeleton of Robot Jet World (SPEC v2 1.1). Version below; add to the API, never change it.

Run inside headless Blender with the frozen master open (read only, never saved):
  Tools/memgate_opt.sh run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender -b \
      --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python <your script>
  your script:  sys.path.insert(0, "Tools/blender/char"); import rj_skeleton as rj

Skeleton (691 bones, armature object 'Armature', centimetres, scene scale_length 0.01):
  root (ground carrier, at the origin, keyed identity in every clip)
    body (= RIG_WORLD without its x8; rest (0, 0, 400) cm = the robot's centre, soles at z 0)
      17 group bones TORSO, CANOPY, HEAD, WING_L/R, UPPERARM_L/R, FOREARM_L/R, HAND_L/R, THIGH_L/R, SHIN_L/R, FOOT_L/R
      (the RIG parent chain; rest = rig.json pivots x 8 + (0,0,400) cm, identity rotation)
        one bone per part (670, named after the part object; head at the part's area centroid, identity orientation, at the
        part's place in its own stage's fitted pose)
    ik_foot_l, ik_foot_r (non-deforming; rest = the sole point under each robot FOOT (lowest sole verts), identity rotation;
                          keyed = rigidly following FOOT_L / FOOT_R, so the target is the sole point under the foot)
  Blender armature space: robot faces -Y, up +Z, left +X.  UE: component space = Blender with Y negated; leader yaw -90.

API (v1.0):
  rig = rj.load()                         prune the view layer to the transformer, collect rig/parts/rest/geometry
  rj.film_times(f0, f1, fps=120)          np.array of film frames f0 .. f1 in steps of 24/fps (inclusive)
  S = rj.sample(rig, times)               dict: t, Mw (N,4,4) RIG_WORLD world (m, with x8), Mg{group}, Mp{part}, vis{stage}
                                          (bool per sample: fade >= 0.5 and not hide_render), nose_deg (NoseBend angle)
  rj.sample_one(rig, f)                   same for one (sub)frame, arrays of length 1
  cen = rj.visible_centroid(rig, S)       (N,3) metres world: area-weighted visible-surface centroid (both stages on overlaps)
  rj.stage_fade_edges(rig)                {stage: [(frame, 0|1), ...]} the CONSTANT fade keys (half-frame edges)
  rj.stage_intervals(rig, f0, f1, fps=24) {stage: [[on_s, off_s], ...]} clip seconds (t = (frame - f0)/fps), clamped
  ao, R = rj.build_armature(rig)          the 691-bone armature (object 'Armature') + {bone: rest matrix (armature cm)}
  P = rj.pose_matrices(rig, S, carrier, R)
                                          {bone: list of armature-space pose matrices (cm)}; carrier = (N,3) metres world
                                          position of the root (rotation identity, heading -Y). Exact rigid skinning
  rj.fill_rigid(rig, R, P, n)             for clips authored on group bones only (locomotion): fills part bones (rigid on
                                          their group, robot rest) and ik_foot_* from P['body'] and the 17 groups
  act = rj.write_action(ao, R, P, name, start=0)
                                          one key per sample at frames start, start+1, ... (LINEAR), layered action API
  rj.set_scene_fps(fps=120)               scene fps (export from a 120 fps scene so Interchange samples 120 fps)
  rj.export_clip(ao, act, path, n_keys, fps=120)
                                          animation-only FBX (armature only), frames 0 .. n_keys-1, cm, UE axes
  rj.FBX_COMMON                           the exporter settings shared by the character and clip exports
  rj.body_euler_deg(M)                    Blender Euler YXZ (pitch x, roll y, yaw z) of a world/armature matrix
  rj.ue_rotator_from_blender(Rb)          (pitch, yaw, roll) UE FRotator of a body rotation (actor space, UE signs)
  rj.repivot(S, cen, i, Rdelta)           rotate every RIG/part world matrix of sample i about cen[i] by Rdelta (3x3)
  rj.sole_points(rig, P, R)               {'L','R': (N,3) cm} sole points in armature (root) space from a pose dict
Constants: VERSION, CM (100), S8 (8), BODY_REST_Z_CM (400), STAGES, GROUPS (after load: rig.groups), MASTER.

CONFIGURABLE COPY (MiamiBlueTransformer/07_chain/export_tools): every character constant comes from char_config (the JSON
named by $RJ_CHAR_CONFIG, default configs/jet.json): S8 = cfg scale, BODY_REST_Z_CM, MASTER, the rig.json path, STAGES,
the RIG collection names, the robot stage + foot groups (soles / ik feet) and the optional nose morph (cfg "nose": null ->
no nose object, nose_deg = 0). With configs/jet.json the behaviour is the game's v1.0 exactly.
"""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import char_config

VERSION = "1.0"
CFG = char_config.load()
CM = 100.0
S8 = float(CFG["scale"])                               # metres per chain unit (jet 8.0); name kept for the v1.0 API
SCALE = S8
BODY_REST_Z_CM = float(CFG["body_rest_z_cm"])          # body rest above root = robot height / 2 (jet 400)
MASTER = CFG["paths"]["master"]
RIG_JSON = CFG["paths"]["rig_json"]
STAGES = [(s["id"], s["collection"], s["mesh"]) for s in CFG["stages"]]
ROBOT_STAGE = CFG["robot_stage"]
FEET = CFG["feet"]                                     # {"L": "FOOT_L", "R": "FOOT_R"}
RIGC = CFG["rig"]
NOSE = CFG.get("nose")                                 # None = no nose morph
STAGE_OF_COL = {c: s for s, c, _ in STAGES}
G_REST = Matrix.Translation((0.0, 0.0, BODY_REST_Z_CM))          # armature rest offset (cm) of the body above root
FBX_COMMON = dict(
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", global_scale=1.0,
    axis_forward="Y", axis_up="Z", bake_space_transform=False,
    use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=False, use_triangles=False,
    add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False,
    armature_nodetype="NULL", path_mode="ABSOLUTE", embed_textures=False, use_custom_props=False)


class Rig:
    pass


def _fcs(idd):
    ad = getattr(idd, "animation_data", None)
    if not ad or not ad.action:
        return []
    out = []
    for layer in ad.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


def rigid(M):
    loc, rot, sca = M.decompose()
    return Matrix.Translation(loc) @ rot.to_matrix().to_4x4(), sca


def to_cm(M):
    R = M.copy()
    R.translation = M.translation * CM
    return R


def _M(a):
    return Matrix(np.asarray(a).tolist())


def load(prune=True):
    """Collect everything from the open master. Never saves."""
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    keep = {c for _, c, _ in STAGES} | {RIGC["collection"]}

    def _prune(lc):
        for ch in lc.children:
            if ch.name in keep:
                ch.exclude = False
            else:
                sub = {c.name for c in ch.collection.children_recursive}
                if sub & keep:
                    _prune(ch)
                else:
                    ch.exclude = True
    if prune:
        _prune(vl.layer_collection)
        for o in sc.collection.objects:
            o.hide_render = True
    r = Rig()
    r.scene = sc
    pre = RIGC["prefix"]; npre = len(pre)
    r.rig = {o.name: o for o in bpy.data.collections[RIGC["collection"]].objects}
    r.W = r.rig[RIGC["world"]]
    groups = [n[npre:] for n in r.rig if n not in RIGC["not_groups"]]
    r.gpar = {g: (None if r.rig[pre + g].parent.name == RIGC["world"] else r.rig[pre + g].parent.name[npre:]) for g in groups}
    order, seen = [], set()
    while len(order) < len(groups):
        for g in groups:
            if g not in seen and (r.gpar[g] is None or r.gpar[g] in seen):
                order.append(g); seen.add(g)
    r.groups = order
    r.parts = {s: sorted([o for o in bpy.data.collections[c].objects if o.type == "MESH"], key=lambda o: o.name)
               for s, c, _ in STAGES}
    r.all = [o for s, _, _ in STAGES for o in r.parts[s]]
    r.stage_of = {o.name: s for s in r.parts for o in r.parts[s]}
    r.group_of = {o.name: o.parent.name[npre:] for o in r.all}
    r.piv = {g: Vector(v) for g, v in json.load(open(RIG_JSON))["pivots"].items()}
    r.M_rest = {}
    for o in r.all:
        g = r.group_of[o.name]
        cmw = Matrix([o["chain_mw"][k * 4:k * 4 + 4] for k in range(4)])
        r.M_rest[o.name] = Matrix.Scale(S8, 4) @ Matrix.Translation(r.piv[g]) @ o.matrix_parent_inverse @ cmw
    # local area + area centroid per part (mesh coordinates)
    r.geo = {}
    for o in r.all:
        me = o.data
        me.calc_loop_triangles()
        n = len(me.vertices); nt = len(me.loop_triangles)
        co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        tri = np.empty(nt * 3, np.int64); me.loop_triangles.foreach_get("vertices", tri); tri = tri.reshape(-1, 3)
        a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
        ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        A = float(ar.sum())
        C = ((a + b + c) / 3.0 * ar[:, None]).sum(0) / A if A > 0 else co.mean(0)
        r.geo[o.name] = (A, C)
    r.nose_obj = bpy.data.objects[NOSE["object"]] if NOSE else None
    r.nose_md = r.nose_obj.modifiers[NOSE["modifier"]] if NOSE else None
    # sole points (armature rest, cm) from the robot's FOOT parts
    r.sole_rest = {}
    for side, g in (("L", FEET["L"]), ("R", FEET["R"])):
        pts = []
        for o in r.parts[ROBOT_STAGE]:
            if r.group_of[o.name] != g:
                continue
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            M = np.array(G_REST @ Matrix.Scale(CM, 4) @ r.M_rest[o.name])
            pts.append(co @ M[:3, :3].T + M[:3, 3])
        pts = np.concatenate(pts)
        zmin = pts[:, 2].min()
        low = pts[pts[:, 2] < zmin + 2.0]
        r.sole_rest[side] = Vector((float(low[:, 0].mean()), float(low[:, 1].mean()), float(zmin)))
    return r


def film_times(f0, f1, fps=120):
    step = 24.0 / fps
    n = int(round((f1 - f0) / step))
    return f0 + step * np.arange(n + 1)


def _frame_set(sc, f):
    fi = math.floor(f + 1e-9)
    sc.frame_set(int(fi), subframe=float(f - fi))


def sample(rig, times):
    sc = rig.scene
    N = len(times)
    S = {"t": np.asarray(times, dtype=np.float64), "Mw": np.zeros((N, 4, 4)),
         "Mg": {g: np.zeros((N, 4, 4)) for g in rig.groups}, "Mp": {o.name: np.zeros((N, 4, 4)) for o in rig.all},
         "vis": {s: np.zeros(N, dtype=bool) for s in rig.parts}, "nose_deg": np.zeros(N)}
    for i, f in enumerate(times):
        _frame_set(sc, f)
        S["Mw"][i] = np.array(rig.W.matrix_world)
        for g in rig.groups:
            S["Mg"][g][i] = np.array(rig.rig[RIGC["prefix"] + g].matrix_world)
        for s in rig.parts:
            vs = set()
            for o in rig.parts[s]:
                S["Mp"][o.name][i] = np.array(o.matrix_world)
                vs.add(float(o.get("fade", 0.0)) >= 0.5 and not o.hide_render)
            assert len(vs) == 1, f"stage {s} parts disagree on visibility at {f}"
            S["vis"][s][i] = vs.pop()
        S["nose_deg"][i] = math.degrees(rig.nose_md.angle) if rig.nose_md is not None else 0.0
    return S


def sample_one(rig, f):
    return sample(rig, [f])


def visible_centroid(rig, S, stages=None):
    N = len(S["t"])
    acc = np.zeros((N, 3)); accA = np.zeros(N)
    for o in rig.all:
        s = rig.stage_of[o.name]
        if stages is not None and s not in stages:
            continue
        A, C = rig.geo[o.name]
        M = S["Mp"][o.name]
        sc = np.linalg.norm(M[:, :3, :3], axis=1).mean(1)
        Aw = A * sc * sc * S["vis"][s]
        Cw = np.einsum("nij,j->ni", M[:, :3, :3], C) + M[:, :3, 3]
        acc += Aw[:, None] * Cw; accA += Aw
    return acc / np.maximum(accA, 1e-12)[:, None]


def stage_fade_edges(rig):
    out = {}
    for s in rig.parts:
        o = rig.parts[s][0]
        fc = next((fc for fc in _fcs(o) if fc.data_path == '["fade"]'), None)
        out[s] = [(round(kp.co.x, 4), int(round(kp.co.y))) for kp in fc.keyframe_points] if fc else []
    return out


def stage_intervals(rig, f0, f1, fps=24.0):
    """[on, off) intervals in clip seconds from the fade edges, clamped to [0, (f1-f0)/fps]."""
    dur = (f1 - f0) / fps
    out = {}
    for s, keys in stage_fade_edges(rig).items():
        iv, on = [], None
        state = 0
        # value before the first key = the first key's value (CONSTANT extrapolation)
        if keys:
            state = keys[0][1]
            on = -1e9 if state else None
        for fr, v in keys:
            if v and not state:
                on = fr
            elif not v and state:
                iv.append((on, fr))
            state = v
        if state:
            iv.append((on, 1e9))
        clip = []
        for a, b in iv:
            ta, tb = max(0.0, (a - f0) / fps), min(dur, (b - f0) / fps)
            if tb > ta + 1e-9:
                clip.append([round(ta, 5), round(tb, 5)])
        out[s] = clip
    return out


def build_armature(rig, name="Armature", collection=None):
    sc = rig.scene
    vl = bpy.context.view_layer
    if collection is None:
        collection = bpy.data.collections.new("RJ_EXPORT"); sc.collection.children.link(collection)
    arm = bpy.data.armatures.new(name)
    ao = bpy.data.objects.new(name, arm)
    collection.objects.link(ao)
    for o in vl.objects:
        o.select_set(False)
    ao.select_set(True); vl.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")
    R = {}
    EB = {}

    def mk(n, M, parent, tail=20.0):
        eb = arm.edit_bones.new(n); eb.head = (0, 0, 0); eb.tail = (0, tail, 0)
        eb.matrix = M
        if parent:
            eb.parent = EB[parent]
        eb.use_connect = False
        EB[n] = eb; R[n] = M.copy()
    mk("root", Matrix.Identity(4), None, 100.0)
    mk("body", G_REST.copy(), "root", 60.0)
    for g in rig.groups:
        mk(g, G_REST @ Matrix.Translation(rig.piv[g] * S8 * CM), rig.gpar[g] or "body", 30.0)
    for o in rig.all:
        A, C = rig.geo[o.name]
        N0, k0 = rigid(rig.M_rest[o.name])
        mk(o.name, G_REST @ to_cm(N0) @ Matrix.Translation(Vector(C) * k0[0] * CM), rig.group_of[o.name], 8.0)
    for side in ("l", "r"):
        mk(f"ik_foot_{side}", Matrix.Translation(rig.sole_rest[side.upper()]), "root", 25.0)
    for side in ("l", "r"):
        EB[f"ik_foot_{side}"].use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    R_act = {b.name: b.matrix_local.copy() for b in arm.bones}
    rig.rest_roundoff = max(max(abs(R_act[n][a][b] - R[n][a][b]) for a in range(4) for b in range(4)) for n in R)
    rig.parent_of = {b.name: (b.parent.name if b.parent else None) for b in arm.bones}
    return ao, R_act


def pose_matrices(rig, S, carrier, R):
    """Armature-space (root-relative, cm) pose matrices per bone; carrier (N,3) metres world, identity rotation."""
    N = len(S["t"])
    P = {"root": [Matrix.Identity(4) for _ in range(N)]}
    Cinv = [Matrix.Translation(-Vector(carrier[i]) * CM) for i in range(N)]
    P["body"] = [Cinv[i] @ to_cm(rigid(_M(S["Mw"][i]))[0]) for i in range(N)]
    for g in rig.groups:
        P[g] = [Cinv[i] @ to_cm(rigid(_M(S["Mg"][g][i]))[0]) for i in range(N)]
    # rest re-base onto the actual (round-off) rests for body/groups: P_world = Pint @ Rint^-1 @ Ract with Rint=intended
    for n in ["body"] + rig.groups:
        Rint = G_REST if n == "body" else G_REST @ Matrix.Translation(rig.piv[n] * S8 * CM)
        corr = Rint.inverted() @ R[n]
        P[n] = [p @ corr for p in P[n]]
    Ginv = G_REST.inverted()
    for o in rig.all:
        Rinv = (Matrix.Scale(CM, 4) @ rig.M_rest[o.name]).inverted()
        tail = Rinv @ Ginv @ R[o.name]
        P[o.name] = [Cinv[i] @ Matrix.Scale(CM, 4) @ _M(S["Mp"][o.name][i]) @ tail for i in range(N)]
    _fill_ik(R, P, N)
    return P


def _fill_ik(R, P, N):
    for side, g in (("l", FEET["L"]), ("r", FEET["R"])):
        off = R[g].inverted() @ R[f"ik_foot_{side}"]
        P[f"ik_foot_{side}"] = [P[g][i] @ off for i in range(N)]


def fill_rigid(rig, R, P, n):
    for o in rig.all:
        g = rig.group_of[o.name]
        off = R[g].inverted() @ R[o.name]
        P[o.name] = [P[g][i] @ off for i in range(n)]
    if "root" not in P:
        P["root"] = [Matrix.Identity(4) for _ in range(n)]
    _fill_ik(R, P, n)
    return P


def sole_points(rig, P, R):
    return {side.upper(): np.array([list(m.translation) for m in P[f"ik_foot_{side}"]]) for side in ("l", "r")}


def write_action(ao, R, P, name, start=0):
    arm = ao.data
    act = bpy.data.actions.new(name)
    ao.animation_data_create(); ao.animation_data.action = act
    N = len(P["root"])
    frames = start + np.arange(N, dtype=np.float64)
    par = {b.name: (b.parent.name if b.parent else None) for b in arm.bones}

    def put(path, idx, vals, grp):
        fc = act.fcurve_ensure_for_datablock(ao, path, index=idx, group_name=grp)
        fc.keyframe_points.add(len(vals))
        co = np.empty(2 * len(vals)); co[0::2] = frames; co[1::2] = vals
        fc.keyframe_points.foreach_set("co", co)
        fc.keyframe_points.foreach_set("interpolation", [1] * len(vals))
        fc.update()
    nonrigid = 0.0
    for b in arm.bones:
        n = b.name
        pn = par[n]
        off_inv = (R[pn].inverted() @ R[n]).inverted() if pn else R[n].inverted()
        L = np.zeros((N, 3)); Q = np.zeros((N, 4)); Sc = np.ones((N, 3))
        lastq = None
        for i in range(N):
            m = off_inv @ (P[pn][i].inverted() @ P[n][i]) if pn else off_inv @ P[n][i]
            l, q, s = m.decompose()
            nonrigid = max(nonrigid, max(abs(s[j] - 1.0) for j in range(3)))
            if lastq is not None and lastq.dot(q) < 0:
                q = -q
            lastq = q
            L[i] = l; Q[i] = q
        base = f'pose.bones["{n}"]'
        for j in range(3):
            put(base + ".location", j, L[:, j], n)
        for j in range(4):
            put(base + ".rotation_quaternion", j, Q[:, j], n)
        for j in range(3):
            put(base + ".scale", j, Sc[:, j], n)
    act["rj_nonrigid"] = nonrigid
    return act


def set_scene_fps(fps=120):
    sc = bpy.context.scene
    sc.render.fps = int(fps); sc.render.fps_base = 1.0
    sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = 0.01


def export_clip(ao, act, path, n_keys, fps=120):
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    set_scene_fps(fps)
    ao.animation_data.action = act
    sc.frame_start, sc.frame_end = 0, n_keys - 1
    sc.frame_set(0)
    for o in vl.objects:
        o.select_set(False)
    ao.select_set(True); vl.objects.active = ao
    t = time.time()
    res = bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"ARMATURE"},
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0, **FBX_COMMON)
    return {"result": list(res), "seconds": round(time.time() - t, 2), "bytes": os.path.getsize(path) if os.path.exists(path) else None}


def body_euler_deg(M):
    e = _M(M).to_3x3().normalized().to_euler("YXZ")
    return (math.degrees(e.x), math.degrees(e.y), math.degrees(e.z))


def ue_rotator_from_blender(Rb):
    """Body rotation (Blender armature space, 3x3) -> UE FRotator (pitch, yaw, roll) deg of the actor (forward +X)."""
    Rb = _M(Rb).to_3x3().normalized()
    conv = lambda v: Vector((-v.y, -v.x, v.z))
    F = conv(Rb @ Vector((0, -1, 0))); Rt = conv(Rb @ Vector((-1, 0, 0))); U = conv(Rb @ Vector((0, 0, 1)))
    pitch = math.degrees(math.atan2(F.z, math.hypot(F.x, F.y)))
    yaw = math.degrees(math.atan2(F.y, F.x))
    sy = Vector((-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0.0))
    roll = math.degrees(math.atan2(U.dot(sy), Rt.dot(sy)))
    return pitch, yaw, roll


def repivot(rig, S, cen, i, Rdelta):
    """Rotate the whole posed robot of sample i about the point cen[i] (m, world) by Rdelta (3x3, world axes)."""
    c = np.asarray(cen[i])
    X = np.eye(4); X[:3, :3] = np.asarray(Rdelta); X[:3, 3] = c - np.asarray(Rdelta) @ c
    S["Mw"][i] = X @ S["Mw"][i]
    for g in rig.groups:
        S["Mg"][g][i] = X @ S["Mg"][g][i]
    for o in rig.all:
        S["Mp"][o.name][i] = X @ S["Mp"][o.name][i]
