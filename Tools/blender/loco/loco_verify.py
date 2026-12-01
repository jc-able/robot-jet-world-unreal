"""End-to-end check of the exported loco clips in a fresh factory Blender: import SourceArt/character/RJ_Character.fbx,
put each clip FBX's action on its armature, compare the re-imported bones with the intended rig poses (work/clips/<Clip>.json),
measure the ik_foot targets inside foot_flat, and render front + side tiles of the re-imported robot mesh (SK_Robot43).
  Blender -b --factory-startup --python loco_verify.py -- <tiles dir> [Clip ...]
Writes <tiles dir>/manifest.json and SourceArt/character/loco/verify/fbx_check.json."""
import bpy, sys, os, json, math
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import loco_lib as LL
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CHAR = os.path.join(ROOT, "SourceArt", "character", "RJ_Character.fbx")
LOCO = os.path.join(ROOT, "SourceArt", "character", "loco")
argv = sys.argv[sys.argv.index("--") + 1:]
TILES = argv[0]; CLIPS = argv[1:] or ["A_Idle", "A_Walk", "A_FallLoop", "A_LandHeavy", "A_LandLight"]
TIMES = {"A_LandHeavy": [0, 0.1, 0.2, 0.32, 0.6, 0.9, 1.15, 1.5], "A_LandLight": [0, 0.08, 0.15, 0.25, 0.38, 0.5]}
os.makedirs(TILES, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sc = bpy.context.scene
sc.render.fps = 120; sc.render.fps_base = 1.0


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=False,
                             use_custom_normals=True, use_image_search=False, anim_offset=0.0)
    return [o for o in bpy.data.objects if o not in before]


new = imp(CHAR)
arm = next(o for o in new if o.type == "ARMATURE")
for o in new:
    if o.type == "MESH":
        o.hide_render = o.name != "SK_Robot43"; o.hide_viewport = o.hide_render
        o.color = (0.75, 0.75, 0.75, 1)
GROUPS = LL.ORDER
rep = {"armature_scale": list(arm.scale), "clips": {}}
# ground + cameras + workbench
me = bpy.data.meshes.new("G"); me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
gr = bpy.data.objects.new("G", me); sc.collection.objects.link(gr); gr.color = (0.33, 0.35, 0.33, 1)
cams = {}
for nm, loc, rot in (("FRONT", (0, -40, 4.3), (90, 0, 0)), ("SIDE", (40, 0, 4.3), (90, 0, 90))):
    cd = bpy.data.cameras.new(nm); cd.type = "ORTHO"; cd.ortho_scale = 10.0
    co = bpy.data.objects.new(nm, cd); sc.collection.objects.link(co); co.location = loc
    co.rotation_euler = tuple(math.radians(a) for a in rot); cams[nm] = co
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_shadows = True; sh.show_cavity = True; sh.cavity_type = "BOTH"
sc.render.resolution_x, sc.render.resolution_y = 280, 380
sc.render.image_settings.file_format = "PNG"
manifest = {}
for name in CLIPS:
    d = json.load(open(os.path.join(HERE, "work", "clips", f"{name}.json")))
    side = json.load(open(os.path.join(LOCO, f"{name}.json")))
    cl = imp(os.path.join(LOCO, f"{name}.fbx"))
    carm = next(o for o in cl if o.type == "ARMATURE")
    act = carm.animation_data.action
    for o in cl:
        if o is not carm:
            bpy.data.objects.remove(o, do_unlink=True)
    # the clip FBX has no bind pose (its importer rest = its first frame), so the character armature copies every clip bone's
    # world matrix (what Unreal does with the local tracks on the shared skeleton)
    for pb in arm.pose.bones:
        for c_ in list(pb.constraints):
            pb.constraints.remove(c_)
        if pb.name in carm.pose.bones:
            c_ = pb.constraints.new("COPY_TRANSFORMS"); c_.target = carm; c_.subtarget = pb.name
            c_.target_space = "WORLD"; c_.owner_space = "WORLD"
    A = arm
    fr0, fr1 = act.frame_range
    n = len(d["frames"]); car = np.array(d["root"])
    errs = []; ik = {"L": [], "R": []}
    idx = list(range(0, n, 3)) + [n - 1]
    for i in idx:
        sc.frame_set(int(fr0) + i)
        wl = d["frames"][i][0]
        pose = {g: (LL.rest_local()[g][0], __import__("mathutils").Quaternion(d["frames"][i][1 + k])) for k, g in enumerate(d["order"])}
        M = LL.fk(pose, wl)
        for g in GROUPS:
            got = (A.matrix_world @ A.pose.bones[g].matrix).translation
            exp = M[g].translation - Vector(car[i])
            errs.append((got - exp).length)
            if i == 0 and os.environ.get("LOCO_DBG"):
                print("DBG", g, [round(x, 3) for x in got], [round(x, 3) for x in exp])
        for s, b in (("L", "ik_foot_l"), ("R", "ik_foot_r")):
            p = (A.matrix_world @ A.pose.bones[b].matrix).translation + Vector(car[i])
            ik[s].append((i, p.x, p.y, p.z))
    slide = {}
    for s in "LR":
        arr = {r[0]: r[1:] for r in ik[s]}
        worst, zmax = 0.0, 0.0
        for a_, b_ in side["foot_flat"][s]:
            ks = [k for k in arr if a_ * 120 - 1e-6 <= k <= b_ * 120 + 1e-6]
            if not ks:
                continue
            ref = arr[ks[0]]
            for k in ks:
                worst = max(worst, math.hypot(arr[k][0] - ref[0], arr[k][1] - ref[1]))
                zmax = max(zmax, abs(arr[k][2]))
        slide[s] = {"slide_cm": round(worst * 100, 3), "max_abs_z_cm": round(zmax * 100, 3)}
    rep["clips"][name] = {"action_frames": [fr0, fr1], "keys": n, "bone_pos_err_cm_max": round(max(errs) * 100, 4),
                          "ik_foot_in_foot_flat": slide}
    print("CHECK", name, json.dumps(rep["clips"][name]), flush=True)
    ts = TIMES.get(name)
    if not ts:
        last = (n - 2) if d["loop"] else (n - 1)
        ts = [round(k * last / 5 / 120.0, 4) for k in range(6)]
    manifest[name] = []
    for k, tt in enumerate(ts):
        i = min(n - 1, int(round(tt * 120)))
        sc.frame_set(int(fr0) + i)
        for view, cam in cams.items():
            sc.camera = cam
            sc.render.filepath = os.path.join(TILES, f"{name}_{view}_{k}.png")
            bpy.ops.render.render(write_still=True)
        manifest[name].append({"k": k, "t": round(i / 120.0, 4), "frame": i})
    for pb in arm.pose.bones:
        for c_ in list(pb.constraints):
            pb.constraints.remove(c_)
    bpy.data.objects.remove(carm, do_unlink=True)
    bpy.data.actions.remove(act)
json.dump(manifest, open(os.path.join(TILES, "manifest.json"), "w"))
_P44 = any(c not in ("A_Idle", "A_Walk", "A_FallLoop", "A_LandHeavy", "A_LandLight") for c in CLIPS)   # P44 runs: own file
_pp = os.path.join(LOCO, "verify", "fbx_check_p44.json")
if _P44 and os.path.exists(_pp):                                   # merge earlier P44 runs (clips not re-checked now)
    _old = json.load(open(_pp)).get("clips", {})
    rep["clips"] = dict(_old, **rep["clips"])
json.dump(rep, open(os.path.join(LOCO, "verify", "fbx_check_p44.json" if _P44 else "fbx_check.json"), "w"), indent=1)
print("DONE", flush=True)
