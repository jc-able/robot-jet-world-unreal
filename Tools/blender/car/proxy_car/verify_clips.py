"""verify_clips.py - re-import RJ_Character.fbx and every clip FBX in a FRESH factory Blender (no master open) and compare
with the master samples stored by export_clips.py (verify/_data/*.npz). Writes SourceArt/character/verify/verify.json and
one sheet per clip (<Clip>_sheet.png, <= 1400 px wide): columns = 6 clip times; rows = master film (source chain, untouched)
| re-imported FBX | overlay (red = master only, cyan = FBX only, white = both). Same camera per clip.
  memgate.py run --need 6 -- Blender -b --factory-startup --python Tools/blender/char/verify_clips.py [-- --nosheets]"""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
import io_scene_fbx.parse_fbx as pf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import char_config                                     # CONFIGURABLE COPY: $RJ_CHAR_CONFIG (default configs/jet.json)

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CFG = char_config.load()
DIRS = char_config.out_dirs(CFG)
VCFG = CFG.get("verify", {})
CH = DIRS["out"]
VD = DIRS["vdata"]
OUTV = DIRS["verify"]
TMP = os.path.join(OUTV, "_render")
os.makedirs(TMP, exist_ok=True)
ROBOT = CFG["robot_stage"]
NOSE = CFG.get("nose")
ROBOT_MESH = CFG["stage_mesh"][ROBOT]
ROBOT_HEIGHT_CM = float(VCFG.get("robot_height_cm", 2.0 * CFG["body_rest_z_cm"]))   # jet 800
RUN_CLIP = CFG["clips"].get("run_clip")
CLIPS = list(CFG["clips"]["order"])
CLIPS = [c for c in CLIPS if os.path.exists(os.path.join(CH, "clips", c + ".fbx"))]
SHEETS = "--nosheets" not in ARGV
T0 = time.time()
REP = {"clips": {}}
FACES = dict(np.load(os.path.join(VD, "faces.npz")))
PINFO = json.load(open(os.path.join(VD, "parts.json")))
STAGE_MESH = dict(CFG["stage_mesh"])


def tick(n):
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


# ------------------------------------------------------------------ FBX header facts
def fbx_facts(path):
    root, ver = pf.parse(path)
    out = {"version": ver}

    def walk(e, fn):
        fn(e)
        for c in e.elems:
            walk(c, fn)
    props = {}
    stacks = []

    def grab(e):
        if e.id == b"GlobalSettings":
            for c in e.elems:
                if c.id == b"Properties70":
                    for p in c.elems:
                        props[p.props[0].decode()] = p.props[4:] if len(p.props) > 4 else None
        if e.id == b"AnimationStack":
            st = {}
            for c in e.elems:
                if c.id == b"Properties70":
                    for p in c.elems:
                        st[p.props[0].decode()] = p.props[4:]
            stacks.append(st)
    walk(root, grab)
    TICKS = 46186158000
    tm = props.get("TimeMode"); cfr = props.get("CustomFrameRate")
    out["TimeMode"] = tm[0] if tm else None
    out["CustomFrameRate"] = cfr[0] if cfr else None
    out["UnitScaleFactor"] = props.get("UnitScaleFactor", [None])[0]
    out["UpAxis"] = props.get("UpAxis", [None])[0]; out["FrontAxisSign"] = props.get("FrontAxisSign", [None])[0]
    if stacks:
        s = stacks[0]
        a = s.get("LocalStart", [0])[0]; b = s.get("LocalStop", [0])[0]
        out["stack_s"] = [a / TICKS, b / TICKS]
    return out


# ------------------------------------------------------------------ fresh scene, character import
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.fps = 120; sc.render.fps_base = 1.0
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=os.path.join(CH, "RJ_Character.fbx"), anim_offset=0.0)
new = [o for o in bpy.data.objects if o not in before]
CHAR_ARM = next(o for o in new if o.type == "ARMATURE")
MESH = {o.name: o for o in new if o.type == "MESH"}
REP["character"] = {"fbx": fbx_facts(os.path.join(CH, "RJ_Character.fbx")), "armature": CHAR_ARM.name,
                    "bones": len(CHAR_ARM.data.bones), "root_bones": [b.name for b in CHAR_ARM.data.bones if not b.parent],
                    "meshes": sorted(MESH), "nosebend": bool(NOSE and MESH[ROBOT_MESH].data.shape_keys and
                                                             NOSE["morph"] in MESH[ROBOT_MESH].data.shape_keys.key_blocks),
                    "slots": {n: [m.name for m in o.data.materials] for n, o in MESH.items()},
                    "ik_deform": [CHAR_ARM.data.bones[b].use_deform for b in ("ik_foot_l", "ik_foot_r")]}
# per mesh: vertex indices per part (vertex groups), world scale factor
VIDX = {}
for mn, o in MESH.items():
    me = o.data
    gi = np.full(len(me.vertices), -1, np.int32)
    for v in me.vertices:
        if len(v.groups):
            gi[v.index] = v.groups[0].group
    names = {g.index: g.name for g in o.vertex_groups}
    VIDX[mn] = {names[k]: np.where(gi == k)[0] for k in np.unique(gi) if k >= 0}


def eval_verts(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    M = np.array(o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def set_nose(w):
    if NOSE:
        MESH[ROBOT_MESH].data.shape_keys.key_blocks[NOSE["morph"]].value = float(w)


if NOSE:
    REP["character"]["nosebend_value_as_imported"] = float(MESH[ROBOT_MESH].data.shape_keys.key_blocks[NOSE["morph"]].value)
set_nose(0.0)
for _o in MESH.values():                       # make sure the meshes deform with the character armature
    for _md in _o.modifiers:
        if _md.type == "ARMATURE":
            _md.object = CHAR_ARM
CB = CHAR_ARM.data.bones
CPAR = {b.name: (b.parent.name if b.parent else None) for b in CB}
CREL = {b.name: ((CB[CPAR[b.name]].matrix_local.inverted() @ b.matrix_local) if CPAR[b.name] else b.matrix_local.copy()).inverted()
        for b in CB}
for pb in CHAR_ARM.pose.bones:
    pb.rotation_mode = "QUATERNION"
CLIP_ARM = None


def copy_pose():
    """character basis from the clip armature's evaluated armature-space pose: basis = (Rp^-1 Rb)^-1 Pp^-1 Pb."""
    if CLIP_ARM is None:
        return
    P = {pb.name: pb.matrix.copy() for pb in CLIP_ARM.pose.bones}
    for pb in CHAR_ARM.pose.bones:
        n = pb.name; pn = CPAR[n]
        pb.matrix_basis = CREL[n] @ (P[pn].inverted() @ P[n] if pn else P[n])


rv = eval_verts(MESH[ROBOT_MESH])
FACTOR = ROBOT_HEIGHT_CM / (rv[:, 2].max() - rv[:, 2].min())
REP["character"]["robot_height_imported_units"] = float(rv[:, 2].max() - rv[:, 2].min())
REP["character"]["to_cm_factor"] = FACTOR
REP["character"]["robot_bounds_cm"] = {"min": (rv.min(0) * FACTOR).round(2).tolist(), "max": (rv.max(0) * FACTOR).round(2).tolist()}
tick("character imported")


def part_verts(k_frame, nose_w):
    sc.frame_set(int(k_frame))
    copy_pose()
    set_nose(nose_w)
    out = {}
    for mn, o in MESH.items():
        W = eval_verts(o) * FACTOR
        for p, ix in VIDX[mn].items():
            out[p] = W[ix]
    return out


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
    """[on, off) with 1e-4 s tolerance; an interval that ends at the clip end includes the last key."""
    dur = side["duration"]
    return {s for s, iv in side["stages"].items()
            if any((a - 1e-4 <= t < b - 1e-4) or (abs(t - dur) < 1e-4 and abs(b - dur) < 1e-4 and a <= t) for a, b in iv)}


# ------------------------------------------------------------------ rendering helpers
def setup_render():
    try:
        sc.render.engine = "BLENDER_WORKBENCH"
    except TypeError as ex:
        print(ex)
    sh = sc.display.shading
    sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (0.72, 0.72, 0.72)
    sh.show_shadows = False; sh.show_cavity = False; sh.show_backface_culling = False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 228, 260, 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    cam_d = bpy.data.cameras.new("VCAM"); cam_d.lens = 50.0; cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("VCAM", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    return cam


def render_to(path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px)
    a = px.reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a


def ref_object(verts_by_part, vis_stages):
    vs, fs, off = [], [], 0
    for p, v in verts_by_part.items():
        if PINFO["stage_of"][p] not in vis_stages:
            continue
        vs.append(v / FACTOR); fs.append(FACES[p] + off); off += len(v)
    me = bpy.data.meshes.new("REF")
    if vs:
        V = np.concatenate(vs); F = np.concatenate(fs)
        me.from_pydata(V.tolist(), [], F.tolist())
    ob = bpy.data.objects.new("REF", me); sc.collection.objects.link(ob)
    return ob


if SHEETS:
    CAM = setup_render()

# ------------------------------------------------------------------ per clip
POSES_FOR_JUNCTION = {}
for clip in CLIPS:
    tc = time.time()
    side = json.load(open(os.path.join(CH, "clips", clip + ".json")))
    vd = dict(np.load(os.path.join(VD, clip + ".npz")))
    path = os.path.join(CH, "clips", clip + ".fbx")
    facts = fbx_facts(path)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, anim_offset=0.0)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    act = arm.animation_data.action
    fr = list(act.frame_range)
    rest_dev = max(max(abs(arm.data.bones[b.name].matrix_local[i][j] - b.matrix_local[i][j]) for i in range(4) for j in range(4))
                   for b in CHAR_ARM.data.bones)
    CLIP_ARM = arm
    r = {"fbx": facts, "bones": len(arm.data.bones), "action_frame_range": fr, "keys_expected": side["keys"],
         "frames_ok": abs(fr[0]) < 1e-6 and abs(fr[1] - (side["keys"] - 1)) < 1e-6,
         "stack_frames": [round(x * 120, 3) for x in facts.get("stack_s", [0, 0])], "rest_max_dev": rest_dev,
         "scene_fps_after_import": sc.render.fps, "frames": []}
    idx = vd["idx"].tolist()
    cells = []
    for j, k in enumerate(idx):
        pv = part_verts(k, vd["nose_w"][j])
        vis = {s for s in STAGE_MESH if bool(vd[f"vis|{k}|{s}"])}
        vis_side = vis_at(side, float(vd["t_clip"][j]))
        errs = [float(np.linalg.norm(pv[p] - vd[f"int|{k}|{p}"], axis=1).max()) for p in pv if PINFO["stage_of"][p] in vis]
        errs_src = [float(np.linalg.norm(pv[p] - vd[f"src|{k}|{p}"], axis=1).max()) for p in pv if PINFO["stage_of"][p] in vis]
        fr_rec = {"key": k, "t": round(float(vd["t_clip"][j]), 5), "film_frame": round(float(vd["film_t"][j]), 3),
                  "visible_master": sorted(vis), "visible_sidecar": sorted(vis_side), "vis_match": vis == vis_side,
                  "max_vertex_err_cm_vs_intended": round(max(errs), 4) if errs else None,
                  "max_vertex_dev_cm_vs_film": round(max(errs_src), 3) if errs_src else None}
        c = centroid(pv, vis)
        fr_rec["centroid_rel_cm_fbx"] = [round(float(c[0]), 2), round(float(-c[1]), 2), round(float(c[2]), 2)]
        fr_rec["centroid_rel_cm_sidecar"] = [round(float(vd["rel_all"][k][0] * 100), 2), round(float(-vd["rel_all"][k][1] * 100), 2),
                                             round(float(vd["rel_all"][k][2] * 100), 2)]
        r["frames"].append(fr_rec)
        if SHEETS:
            cells.append((k, pv, vis, {p: vd[f"src|{k}|{p}"] for p in pv}))
    r["max_vertex_err_cm"] = max(f["max_vertex_err_cm_vs_intended"] or 0 for f in r["frames"])
    r["vis_all_match"] = all(f["vis_match"] for f in r["frames"])
    # stage coverage on the 120 fps grid: never no stage; overlaps
    grid = np.arange(side["keys"]) / 120.0 if side["keys"] > 1 else np.array([0.0])
    nst = [len(vis_at(side, float(t))) for t in grid]
    r["min_stages_visible_on_grid"] = int(min(nst)); r["max_stages_visible_on_grid"] = int(max(nst))
    ov = []
    order = list(CFG["stage_ids"])
    for a, b in zip(order, order[1:]):
        for ia in side["stages"].get(a, []):
            for ib in side["stages"].get(b, []):
                lo, hi = max(ia[0], ib[0]), min(ia[1], ib[1])
                if hi > lo and lo > 1e-6 and hi < side["duration"] - 1e-6:
                    ov.append(round(hi - lo, 5))
    r["swap_overlaps_s"] = ov
    # boundaries inside the clip: world centroid continuity (re-imported meshes, world = rel + carrier)
    bres = []
    for bd in side["boundaries"]:
        if bd["t"] <= 0:
            continue
        kb = int(math.floor(bd["t"] * 120 + 1e-9))
        ks = [kk for kk in range(kb - 2, kb + 4) if 0 <= kk < side["keys"]]
        W = []
        for kk in ks:
            pvk = part_verts(kk, vd["nose_all"][kk])
            vis = vis_at(side, kk / 120.0)
            W.append(centroid(pvk, vis) + vd["car_all"][kk] * 100)
        W = np.array(W)
        Wm = np.array([(vd["rel_all"][kk] + vd["car_all"][kk]) * 100 for kk in ks])     # master's own world centroid
        dev = np.linalg.norm(W - Wm, axis=1)
        steps = np.linalg.norm(np.diff(W, axis=0), axis=1)
        d2 = np.linalg.norm(np.diff(W, 2, axis=0), axis=1)
        d2m = np.linalg.norm(np.diff(Wm, 2, axis=0), axis=1)
        relz = [float(centroid(part_verts(kk, vd["nose_all"][kk]), vis_at(side, kk / 120.0))[2]) for kk in (kb, kb + 1)]
        bres.append({"t": bd["t"], "kind": bd["kind"], "world_steps_cm": steps.round(2).tolist(),
                     "max_second_difference_cm": round(float(d2.max()), 3),
                     "master_max_second_difference_cm": round(float(d2m.max()), 3),
                     "max_dev_fbx_vs_master_world_cm": round(float(dev.max()), 3),
                     "rel_z_cm_around": [round(x, 2) for x in relz], "sidecar": bd["centroid_above_root_cm"],
                     "pass_2cm": bool(dev.max() <= 2.0),
                     "note": "world = re-imported visible centroid + carrier; the second difference is the film's own "
                             "take-off kick (same in the master), the deviation from the master is what the export adds"})
    r["boundary_continuity"] = bres
    # loop seam / junction poses (configurable: verify.pose_captures {key: [clip, "start"|"end"]})
    if clip == RUN_CLIP and CFG["clips"]["table"][clip].get("loop"):
        a = part_verts(0, 0.0); b = part_verts(side["keys"] - 1, 0.0)
        r["loop_seam_max_cm"] = round(max(float(np.linalg.norm(a[p] - b[p], axis=1).max()) for p in a if PINFO["stage_of"][p] == ROBOT), 4)
    for key, (cl, which) in VCFG.get("pose_captures", {}).items():
        if cl == clip:
            POSES_FOR_JUNCTION[key] = part_verts(0 if which == "start" else side["keys"] - 1, 0.0)
    # sheet
    if SHEETS and cells:
        allv = np.concatenate([v for (_, pv, vis, src) in cells for p, v in src.items() if PINFO["stage_of"][p] in vis] +
                              [v for (_, pv, vis, src) in cells for p, v in pv.items() if PINFO["stage_of"][p] in vis])
        lo, hi = allv.min(0), allv.max(0)
        ctr = Vector(((lo + hi) / 2) / FACTOR); diag = float(np.linalg.norm(hi - lo)) / FACTOR
        d = Vector((-0.75, -0.62, 0.30)).normalized()                  # front-left (robot faces -Y), slightly above
        CAM.location = ctr + d * diag * 1.25
        CAM.rotation_mode = "QUATERNION"; CAM.rotation_quaternion = (ctr - CAM.location).to_track_quat("-Z", "Y")
        cols = []
        for (k, pv, vis, src) in cells:
            sc.frame_set(int(k)); copy_pose()
            for mn, o in MESH.items():
                o.hide_render = True
            ref = ref_object(src, vis)
            a_ref = render_to(os.path.join(TMP, f"{clip}_{k}_ref.png"))
            bpy.data.objects.remove(ref)
            for s, mn in STAGE_MESH.items():
                MESH[mn].hide_render = s not in vis
            j = idx.index(k)
            set_nose(vd["nose_w"][j])
            a_fbx = render_to(os.path.join(TMP, f"{clip}_{k}_fbx.png"))
            ov_img = np.zeros_like(a_ref)
            ov_img[..., 0] = a_ref[..., 3]; ov_img[..., 1] = a_fbx[..., 3]; ov_img[..., 2] = a_fbx[..., 3]; ov_img[..., 3] = 1.0
            bg = np.zeros_like(a_ref); bg[..., :3] = 0.12; bg[..., 3] = 1
            def comp(a):
                out = bg.copy(); al = a[..., 3:4]
                out[..., :3] = a[..., :3] * al + bg[..., :3] * (1 - al)
                return out
            col = np.concatenate([comp(ov_img * np.array([1, 1, 1, 1])), comp(a_fbx), comp(a_ref)], axis=0)   # bottom-up rows
            col[:, -2:, :3] = 0.3
            cols.append(col)
            for mn, o in MESH.items():
                o.hide_render = False
        sheet = np.concatenate(cols, axis=1)
        H, Wd = sheet.shape[:2]
        im = bpy.data.images.new(f"{clip}_sheet", Wd, H, alpha=True)
        im.pixels.foreach_set(sheet.astype(np.float32).ravel())
        sp = os.path.join(OUTV, f"{clip}_sheet.png")
        im.filepath_raw = sp; im.file_format = "PNG"; im.save()
        bpy.data.images.remove(im)
        r["sheet"] = {"file": os.path.basename(sp), "size": [Wd, H],
                      "layout": "columns = keys " + str(idx) + "; rows top->bottom: master film (source, untouched) | "
                                "re-imported FBX | overlay red=master only, cyan=FBX only, white=both"}
    # cleanup
    for o in new:
        bpy.data.objects.remove(o)
    bpy.data.actions.remove(act)
    r["seconds"] = round(time.time() - tc, 1)
    REP["clips"][clip] = r
    tick(f"{clip}: max err {r['max_vertex_err_cm']:.3f} cm, frames_ok {r['frames_ok']}, vis {r['vis_all_match']}")

def vert_junction(ka, kb, kind="v2"):
    """stage-43 vertex distances between two re-imported poses (both relative to their root), a - b: max/mean, mean dz, and
    the max left once the mean dz is removed. kind "full"/"short" = the game's two older junction records (2-decimal)."""
    a, b = POSES_FOR_JUNCTION[ka], POSES_FOR_JUNCTION[kb]
    dv = np.concatenate([a[p] - b[p] for p in a if PINFO["stage_of"][p] == ROBOT])
    dzm = float(dv[:, 2].mean())
    d = np.linalg.norm(dv, axis=1)
    if kind == "full":
        return {"max_cm": round(float(d.max()), 2), "mean_cm": round(float(d.mean()), 2), "mean_dz_cm": round(dzm, 2),
                "max_after_removing_mean_dz_cm": round(float(np.linalg.norm(dv - np.array([0, 0, dzm]), axis=1).max()), 2)}
    if kind == "short":
        return {"max_cm": round(float(d.max()), 2), "mean_dz_cm": round(dzm, 2)}
    return {"max_cm": round(float(d.max()), 3), "mean_cm": round(float(d.mean()), 3),
            "mean_dz_cm": round(dzm, 3), "max_after_removing_mean_dz_cm": round(float(np.linalg.norm(dv - np.array([0, 0, dzm]), axis=1).max()), 3)}


for jn in VCFG.get("junctions", []):
    if jn["a"] in POSES_FOR_JUNCTION and jn["b"] in POSES_FOR_JUNCTION:
        REP[jn["label"]] = vert_junction(jn["a"], jn["b"], jn.get("kind", "v2"))
# cross-clip centroid continuity from the sidecars (relative to root; z jumps are swept by the game)
def rel_row(clip, which):
    s = json.load(open(os.path.join(CH, "clips", clip + ".json")))
    return s["centroid"][0 if which == "start" else -1][1:]
pairs = [tuple(x) for x in VCFG.get("cross_pairs", [])]
REP["cross_clip_centroid_rel_cm"] = []
for a, wa, b, wb in pairs:
    if a in CLIPS and b in CLIPS:
        ra, rb = np.array(rel_row(a, wa)), np.array(rel_row(b, wb))
        REP["cross_clip_centroid_rel_cm"].append({"from": f"{a}.{wa}", "to": f"{b}.{wb}", "a": ra.tolist(), "b": rb.tolist(),
                                                  "dxy_cm": round(float(np.linalg.norm((rb - ra)[:2])), 2),
                                                  "dz_cm": round(float((rb - ra)[2]), 2)})
REP["total_s"] = round(time.time() - T0, 1)
REP["config"] = CFG["_path"]
json.dump(REP, open(os.path.join(OUTV, "verify.json"), "w"), indent=1, default=str)
print("VERIFY_DONE", REP["total_s"])
