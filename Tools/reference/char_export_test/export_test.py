"""FEASIBILITY TEST (char_export_test) - run headless on the frozen v5.3 master, never saved:
  Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python export_test.py -- [--eps 0]

1. samples frames F0..F1 of the master (RIG empties, 670 parts, per-stage fade/hide_render, NoseBend angle)
2. renders the master at RENDER_FRAMES with Workbench (only the transformer, visibility = the fade the film used) and stores
   every part's evaluated world vertices for an exact comparison after the FBX round trip
3. builds ONE armature in CENTIMETRES: root (= RIG_WORLD without its x8 scale) -> 17 group bones (= RIG_* empties, same
   parent chain) -> one bone per part (670, head at the part's centroid) parented to its group's bone
   rest/bind pose = the chain rest: group bones at the rig pivots (robot rest), every part at matrix_parent_inverse @ chain_mw,
   i.e. where it sits in its own stage when its group is in that stage's fitted pose; scale (8 x stage scale) baked into the
   vertices, so every bone has unit scale and part bones are IDENTITY outside the transformation windows
4. rigid skin (weight 1.0, one vertex group per part), parts joined into one skinned mesh per stage (SK_<stage>)
5. NoseBend (SIMPLE_DEFORM on R_001, 0..-40 deg) -> shape key 'NoseBend' (value = angle / -40)
6. bakes F0..F1 into one action: loc/quat from the evaluated world matrices, hidden parts = bone scale EPS (0 by default)
7. exports FBX for Unreal: cm units (scene unit scale 0.01 -> no x100 on any node), axis_forward='Y', axis_up='Z'
   (= Blender's own frame = Unreal's FBX import frame Z-up/-Y-front/right-handed, so neither side converts), no leaf bones,
   all bones, no key simplification, armature object named 'Armature' (UE drops that dummy node)
Writes into this script's folder: master_f<frame>.png, master_verts_f<frame>.npz, cams.json, export_report.json, *.fbx
"""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
EPS = float(ARGV[ARGV.index("--eps") + 1]) if "--eps" in ARGV else 0.0
TAG = ARGV[ARGV.index("--tag") + 1] if "--tag" in ARGV else ("scale0" if EPS == 0 else f"eps{EPS:g}")
DO_RENDER = "--norender" not in ARGV
F0, F1 = 440, 500
RENDER_FRAMES = [445, 452, 455, 470]
CM = 100.0
S8 = 8.0
STAGES = [("43", "Robot_Seg", "SK_Robot43"), ("41", "Stage41_Seg", "SK_Stage41"), ("42", "Stage42_Seg", "SK_Stage42"),
          ("34", "Stage34_Seg", "SK_Stage34"), ("32", "Jet_Seg", "SK_Jet32")]
STAGE_COLS = [c for _, c, _ in STAGES]
REP = {"tag": TAG, "eps": EPS, "frames": [F0, F1]}
T0 = time.time()
sc = bpy.context.scene
vl = bpy.context.view_layer
CH = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain")
PIV = {g: Vector(v) for g, v in json.load(open(f"{CH}/fitdata/rig.json"))["pivots"].items()}


def tick(name):
    REP.setdefault("timing_s", {})[name] = round(time.time() - T0, 2)
    print(f"[{time.time() - T0:7.1f}s] {name}", flush=True)


def fcs(idd):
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
    """rigid metres matrix -> same rotation, translation in cm"""
    R = M.copy()
    R.translation = M.translation * CM
    return R


# ------------------------------------------------------------------ keep only the transformer in the view layer
KEEP = set(STAGE_COLS) | {"RIG"}


def prune(lc):
    for ch in lc.children:
        if ch.name in KEEP:
            ch.exclude = False
        else:
            sub = {c.name for c in ch.collection.children_recursive}
            if sub & KEEP:
                prune(ch)
            else:
                ch.exclude = True


prune(vl.layer_collection)
for o in sc.collection.objects:          # loose objects in the scene root
    o.hide_render = True
rig = {o.name: o for o in bpy.data.collections["RIG"].objects}
W = rig["RIG_WORLD"]
GROUPS = [n[4:] for n in rig if n not in ("RIG_WORLD", "RIG_NOSE_BEND")]
GPAR = {g: (None if rig["RIG_" + g].parent.name == "RIG_WORLD" else rig["RIG_" + g].parent.name[4:]) for g in GROUPS}
order, seen = [], set()
while len(order) < len(GROUPS):
    for g in GROUPS:
        if g not in seen and (GPAR[g] is None or GPAR[g] in seen):
            order.append(g); seen.add(g)
GROUPS = order
parts = {c: sorted([o for o in bpy.data.collections[c].objects if o.type == "MESH"], key=lambda o: o.name) for c in STAGE_COLS}
ALL = [o for c in STAGE_COLS for o in parts[c]]
GROUP_OF = {o.name: o.parent.name[4:] for o in ALL}
REP["bones"] = {"root": 1, "groups": len(GROUPS), "parts": len(ALL), "total": 1 + len(GROUPS) + len(ALL)}
REP["group_parent"] = GPAR
REP["part_name_samples"] = {c: [o.name for o in parts[c][:3]] for c in STAGE_COLS}
REP["custom_normals"] = {c: sum(1 for o in parts[c] if o.data.has_custom_normals) for c in STAGE_COLS}
REP["negative_det_parts"] = [o.name for o in ALL if o.matrix_world.determinant() < 0]
r001 = bpy.data.objects["R_001"]
nb_md = r001.modifiers["NoseBend"]
tick("loaded")

# ------------------------------------------------------------------ 1. sample the master
NF = F1 - F0 + 1
Mw = np.zeros((NF, 4, 4))
Mg = {g: np.zeros((NF, 4, 4)) for g in GROUPS}
Mp = {o.name: np.zeros((NF, 4, 4)) for o in ALL}
VIS = {c: np.zeros(NF, dtype=bool) for c in STAGE_COLS}
HR_IMPLIES = 0
NOSE = np.zeros(NF)
for i, f in enumerate(range(F0, F1 + 1)):
    sc.frame_set(f)
    Mw[i] = np.array(W.matrix_world)
    for g in GROUPS:
        Mg[g][i] = np.array(rig["RIG_" + g].matrix_world)
    for c in STAGE_COLS:
        vs = set()
        for o in parts[c]:
            Mp[o.name][i] = np.array(o.matrix_world)
            fade_on = float(o.get("fade", 0.0)) >= 0.5
            if fade_on and o.hide_render:
                HR_IMPLIES += 1
            vs.add(fade_on and not o.hide_render)
        assert len(vs) == 1, f"stage {c} parts disagree on visibility at {f}"
        VIS[c][i] = vs.pop()
    NOSE[i] = math.degrees(nb_md.angle)
REP["fade_on_but_hide_render"] = HR_IMPLIES
REP["visibility"] = {c: [F0 + i for i in range(NF) if VIS[c][i]] for c in STAGE_COLS}
REP["nose_angle_deg"] = {F0 + i: round(NOSE[i], 3) for i in range(NF) if abs(NOSE[i] + 40) > 1e-6 and abs(NOSE[i]) > 1e-6}
tick("sampled")

# rest (bind) matrices in metres (with scale) and the part checks
M_rest = {}
k_dev, loc_dev = 0.0, 0.0
outside = [i for i in range(NF) if not (444 <= F0 + i <= 458)]    # W2 = 445..457 (+-1)
for o in ALL:
    g = GROUP_OF[o.name]
    M_rest[o.name] = Matrix.Scale(S8, 4) @ Matrix.Translation(PIV[g]) @ o.matrix_parent_inverse @ Matrix([o["chain_mw"][r * 4:r * 4 + 4] for r in range(4)])
    k0 = M_rest[o.name].to_scale()
    for i in range(NF):
        k = Matrix(Mp[o.name][i].tolist()).to_scale()
        k_dev = max(k_dev, max(abs(k[j] - k0[j]) for j in range(3)) / k0[0])
    # outside the window the part sits at mpi @ chain_mw relative to its group
    for i in outside[::10]:
        Eg = Matrix(Mg[g][i].tolist())
        rel = Eg.inverted() @ Matrix(Mp[o.name][i].tolist())
        ref = o.matrix_parent_inverse @ Matrix([o["chain_mw"][r * 4:r * 4 + 4] for r in range(4)])
        loc_dev = max(loc_dev, max(abs(rel[r][c] - ref[r][c]) for r in range(4) for c in range(4)))
REP["part_scale_constancy_max_rel_dev"] = k_dev
REP["part_local_vs_chain_rest_outside_window_max_dev"] = loc_dev
REP["stage_scale_k"] = {c: round(M_rest[parts[c][0].name].to_scale()[0], 5) for c in STAGE_COLS}
# group rest check: identity rotation at the pivots (x8 m)
tick("rest computed")

# ------------------------------------------------------------------ 2. master renders + exact per-vertex world positions
cams = {}
if DO_RENDER:
    for fc in [fc for o in ALL for fc in fcs(o) if fc.data_path == "hide_render"]:
        fc.mute = True
    cam_d = bpy.data.cameras.new("CAM_TEST"); cam_d.lens = 50.0; cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("CAM_TEST", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    try:
        sc.render.engine = "BLENDER_WORKBENCH"
    except TypeError as ex:
        print("engine", ex)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 520, 390, 100
    sh = sc.display.shading
    sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (0.72, 0.72, 0.72)
    sh.show_shadows = False; sh.show_cavity = False; sh.show_object_outline = False; sh.show_backface_culling = False
    try:
        sh.studio_light = "Default"
    except Exception as ex:
        print("studio_light", ex)
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.use_motion_blur = False
    sc.render.use_compositing = False; sc.render.use_sequencer = False
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0; sc.view_settings.gamma = 1.0
    sc.render.use_border = False
    for f in RENDER_FRAMES:
        sc.frame_set(f)
        i = f - F0
        dg = bpy.context.evaluated_depsgraph_get()
        verts, vis = {}, {}
        lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
        for c in STAGE_COLS:
            for o in parts[c]:
                ev = o.evaluated_get(dg)
                me = ev.to_mesh()
                co = np.empty(len(me.vertices) * 3, dtype=np.float64)
                me.vertices.foreach_get("co", co)
                co = co.reshape(-1, 3)
                M = np.array(ev.matrix_world)
                wco = co @ M[:3, :3].T + M[:3, 3]
                ev.to_mesh_clear()
                verts[o.name] = wco.astype(np.float64)
                vis[o.name] = bool(VIS[c][i])
                o.hide_render = not VIS[c][i]
                if VIS[c][i]:
                    lo = Vector(np.minimum(lo, wco.min(0))); hi = Vector(np.maximum(hi, wco.max(0)))
        np.savez_compressed(os.path.join(HERE, f"master_verts_f{f}.npz"), **verts)
        json.dump(vis, open(os.path.join(HERE, f"master_vis_f{f}.json"), "w"))
        ctr = (lo + hi) / 2; diag = (hi - lo).length
        d = Vector((0.85, -0.55, 0.38)).normalized()
        cam.location = ctr + d * diag * 1.55
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = (ctr - cam.location).to_track_quat("-Z", "Y")
        cams[f] = {"loc": list(cam.location), "quat": list(cam.rotation_quaternion), "lens": 50.0, "ctr": list(ctr), "diag": diag}
        sc.render.filepath = os.path.join(HERE, f"master_f{f}.png")
        bpy.ops.render.render(write_still=True)
        tick(f"master render {f}")
    for fc in [fc for o in ALL for fc in fcs(o) if fc.data_path == "hide_render"]:
        fc.mute = False
    json.dump(cams, open(os.path.join(HERE, "cams.json"), "w"), indent=1)

# ------------------------------------------------------------------ 3. NoseBend at -40 deg in the base pose (frame 300)
afc = [fc for fc in fcs(r001) if "NoseBend" in fc.data_path]
for fc in afc:
    fc.mute = True
nb_md.angle = math.radians(-40.0)
sc.frame_set(300)
dg = bpy.context.evaluated_depsgraph_get()
ev = r001.evaluated_get(dg); me = ev.to_mesh()
BENT = [v.co.copy() for v in me.vertices]
ev.to_mesh_clear()
for fc in afc:
    fc.mute = False
REP["nosebend_shape"] = {"verts": len(BENT), "max_disp_cm": round(max((BENT[j] - r001.data.vertices[j].co).length for j in range(len(BENT))) * M_rest["R_001"].to_scale()[0] * CM, 2)}
tick("nose bend shape")

# ------------------------------------------------------------------ 4. armature (cm)
sc.frame_set(F0)
EXP = bpy.data.collections.new("EXPORT"); sc.collection.children.link(EXP)
arm = bpy.data.armatures.new("Armature")
ao = bpy.data.objects.new("Armature", arm)
EXP.objects.link(ao)
for o in vl.objects:
    o.select_set(False)
ao.select_set(True); vl.objects.active = ao
bpy.ops.object.mode_set(mode="EDIT")
R_int = {}                                        # intended rest matrices (armature space, cm)
CENT = {}
eb_root = arm.edit_bones.new("root"); eb_root.head = (0, 0, 0); eb_root.tail = (0, 100.0, 0)
R_int["root"] = Matrix.Identity(4)
EB = {"root": eb_root}
for g in GROUPS:
    eb = arm.edit_bones.new(g); eb.head = (0, 0, 0); eb.tail = (0, 30.0, 0)
    R_int[g] = Matrix.Translation(PIV[g] * S8 * CM)
    eb.matrix = R_int[g]
    eb.parent = EB[GPAR[g]] if GPAR[g] else eb_root
    eb.use_connect = False
    EB[g] = eb
for o in ALL:
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co)
    c_loc = Vector(co.reshape(-1, 3).mean(0))
    N0, k0 = rigid(M_rest[o.name])
    CENT[o.name] = c_loc
    R_int[o.name] = to_cm(N0) @ Matrix.Translation(c_loc * k0[0] * CM)
    eb = arm.edit_bones.new(o.name); eb.head = (0, 0, 0); eb.tail = (0, 8.0, 0)
    eb.matrix = R_int[o.name]
    eb.parent = EB[GROUP_OF[o.name]]
    eb.use_connect = False
    EB[o.name] = eb
bpy.ops.object.mode_set(mode="OBJECT")
R_act = {b.name: b.matrix_local.copy() for b in arm.bones}
REP["edit_bone_rest_roundoff_max"] = max(max(abs(R_act[n][r][c] - R_int[n][r][c]) for r in range(4) for c in range(4)) for n in R_int)
tick("armature built")

# ------------------------------------------------------------------ 5. meshes: rigid skin, one per stage
STAGE_OBJS = {}
mat_usage = {}
for s, c, skname in STAGES:
    objs = []
    for o in parts[c]:
        me = o.data.copy(); me.name = "EXP_" + o.name
        me.transform(Matrix.Scale(CM, 4) @ M_rest[o.name])
        ob = bpy.data.objects.new("EXP_" + o.name, me); EXP.objects.link(ob)
        vg = ob.vertex_groups.new(name=o.name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        if o.name == "R_001":
            ob.shape_key_add(name="Basis", from_mix=False)
            sk = ob.shape_key_add(name="NoseBend", from_mix=False)
            Mr = Matrix.Scale(CM, 4) @ M_rest["R_001"]
            for j, p in enumerate(BENT):
                sk.data[j].co = Mr @ p
            act_obj = ob
        objs.append(ob)
    act_obj = next((ob for ob in objs if ob.data.shape_keys), objs[0])
    for o in vl.objects:
        o.select_set(False)
    for ob in objs:
        ob.select_set(True)
    vl.objects.active = act_obj
    with bpy.context.temp_override(active_object=act_obj, object=act_obj, selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    act_obj.name = skname; act_obj.data.name = skname
    act_obj.parent = ao
    md = act_obj.modifiers.new("Armature", "ARMATURE"); md.object = ao
    STAGE_OBJS[s] = act_obj
    me = act_obj.data
    mi = np.empty(len(me.polygons), dtype=np.int32); me.polygons.foreach_get("material_index", mi)
    cnt = np.bincount(mi, minlength=len(me.materials))
    mat_usage[skname] = {(me.materials[j].name if me.materials[j] else "None"): int(cnt[j]) for j in range(len(me.materials))}
    REP.setdefault("meshes", {})[skname] = {"verts": len(me.vertices), "tris": int(sum(len(p.vertices) - 2 for p in me.polygons)),
                                           "vertex_groups": len(act_obj.vertex_groups), "materials": len(me.materials),
                                           "shape_keys": [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else [],
                                           "custom_normals": me.has_custom_normals}
REP["material_face_usage"] = mat_usage
tick("meshes built")

# ------------------------------------------------------------------ 6. bake the action
P_int = {}                                   # per bone list of armature-space pose matrices (cm), visible-equivalent
for i in range(NF):
    P_int.setdefault("root", []).append(to_cm(rigid(Matrix(Mw[i].tolist()))[0]))
    for g in GROUPS:
        P_int.setdefault(g, []).append(to_cm(rigid(Matrix(Mg[g][i].tolist()))[0]))
Mrest_cm_inv = {o.name: (Matrix.Scale(CM, 4) @ M_rest[o.name]).inverted() for o in ALL}
for o in ALL:
    lst = []
    for i in range(NF):
        Mf = Matrix.Scale(CM, 4) @ Matrix(Mp[o.name][i].tolist())
        lst.append(Mf @ Mrest_cm_inv[o.name] @ R_act[o.name])     # exact: skin(v) = Mf @ v_local
    P_int[o.name] = lst
# root / groups: re-base onto the actual (round-off) rest
for n in ["root"] + GROUPS:
    P_int[n] = [P @ R_int[n].inverted() @ R_act[n] for P in P_int[n]]
PAR = {"root": None}
PAR.update({g: (GPAR[g] or "root") for g in GROUPS})
PAR.update({o.name: GROUP_OF[o.name] for o in ALL})
VIS_OF = {o.name: VIS[c] for c in STAGE_COLS for o in parts[c]}
act = bpy.data.actions.new("clip_unfold_land_440_500")
ao.animation_data_create(); ao.animation_data.action = act
frames = np.arange(F0, F1 + 1, dtype=np.float64)
nonrigid = 0.0
KEYS = 0
def put(path, idx, vals, grp):
    global KEYS
    fc = act.fcurve_ensure_for_datablock(ao, path, index=idx, group_name=grp)
    fc.keyframe_points.add(len(vals))
    co = np.empty(2 * len(vals)); co[0::2] = frames; co[1::2] = vals
    fc.keyframe_points.foreach_set("co", co)
    fc.keyframe_points.foreach_set("interpolation", [1] * len(vals))   # LINEAR
    fc.update(); KEYS += len(vals)
for b in arm.bones:
    n = b.name
    Rb = R_act[n]
    Rp = R_act[PAR[n]] if PAR[n] else None
    off_inv = (Rp.inverted() @ Rb).inverted() if Rp else Rb.inverted()
    L = np.zeros((NF, 3)); Q = np.zeros((NF, 4)); Sc = np.ones((NF, 3))
    lastq = None
    for i in range(NF):
        Pb = P_int[n][i]
        loc_m = off_inv @ (P_int[PAR[n]][i].inverted() @ Pb) if PAR[n] else off_inv @ Pb
        l, q, s = loc_m.decompose()
        nonrigid = max(nonrigid, max(abs(s[j] - 1.0) for j in range(3)))
        if lastq is not None and lastq.dot(q) < 0:
            q = -q
        lastq = q
        L[i] = l; Q[i] = q
        if n in VIS_OF and not VIS_OF[n][i]:
            Sc[i] = EPS
    base = f'pose.bones["{n}"]'
    for j in range(3):
        put(base + ".location", j, L[:, j], n)
    for j in range(4):
        put(base + ".rotation_quaternion", j, Q[:, j], n)
    for j in range(3):
        put(base + ".scale", j, Sc[:, j], n)
REP["pose_nonrigid_max_scale_dev"] = nonrigid
REP["bone_keys"] = KEYS
# NoseBend shape key value (0..1) on the robot mesh's Key
kb = STAGE_OBJS["43"].data.shape_keys.key_blocks["NoseBend"]
for i in range(NF):
    kb.value = max(0.0, min(1.0, NOSE[i] / -40.0))
    kb.keyframe_insert("value", frame=F0 + i)
tick("baked")

# ------------------------------------------------------------------ 7. export FBX (cm, UE frame)
sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = 0.01
sc.frame_start, sc.frame_end = F0, F1
sc.name = "clip_unfold_land_440_500"
for o in vl.objects:
    o.select_set(False)
ao.select_set(True)
for ob in STAGE_OBJS.values():
    ob.select_set(True)
vl.objects.active = ao
fbx = os.path.join(HERE, f"robot_{TAG}.fbx")
t_exp = time.time()
res = bpy.ops.export_scene.fbx(
    filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"},
    apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", global_scale=1.0,
    axis_forward="Y", axis_up="Z", bake_space_transform=False,
    use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=False, use_triangles=False,
    add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False,
    armature_nodetype="NULL",
    bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
    bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
    path_mode="ABSOLUTE", embed_textures=False, use_custom_props=False)
REP["export"] = {"result": list(res), "seconds": round(time.time() - t_exp, 2), "fbx": fbx,
                 "bytes": os.path.getsize(fbx) if os.path.exists(fbx) else None}
tick("exported")
REP["total_s"] = round(time.time() - T0, 1)
json.dump(REP, open(os.path.join(HERE, f"export_report_{TAG}.json"), "w"), indent=1, default=str)
print("EXPORT_DONE", json.dumps(REP["export"]))
