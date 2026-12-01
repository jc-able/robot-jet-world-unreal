"""Key the built clips (work/clips/<Clip>.json) on the empties rig of a scratch copy of master.blend and render front + side
contact-sheet tiles (Workbench, left limbs blue, right limbs orange, ground grid).
  Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python loco_apply.py -- \
      [--save work/loco_scratch.blend] [--tiles DIR] [--n 6] Clip [Clip ...]
The master itself is never saved (only --save writes a scratch copy inside Tools/blender/loco/work).
"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector, Quaternion, Matrix
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:]
SAVE = argv[argv.index("--save") + 1] if "--save" in argv else None
TILES = argv[argv.index("--tiles") + 1] if "--tiles" in argv else None
NT = int(argv[argv.index("--n") + 1]) if "--n" in argv else 6
TIMES = json.loads(argv[argv.index("--times") + 1]) if "--times" in argv else {}
skip = set()
for k in ("--save", "--tiles", "--n", "--times"):
    if k in argv:
        skip |= {argv.index(k), argv.index(k) + 1}
CLIPS = [a for i, a in enumerate(argv) if i not in skip]
sc = bpy.context.scene; vl = bpy.context.view_layer
assert not bpy.data.filepath.endswith("v5_rev5/master.blend") or SAVE is None or "loco" in SAVE

# ------------------------------------------------------------------ prune to the robot + rig, freeze the parts
KEEP = {"Robot_Seg", "RIG"}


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
for o in sc.collection.objects:
    o.hide_render = True
sc.frame_set(10)                                            # a run frame: robot visible, parts in their rest relation
rig = {o.name: o for o in bpy.data.collections["RIG"].objects}
robot = [o for o in bpy.data.collections["Robot_Seg"].objects if o.type == "MESH"]
for o in robot:
    mb = o.matrix_basis.copy(); o.animation_data_clear(); o.matrix_basis = mb
    o.hide_render = False; o.hide_viewport = False
    o["fade"] = 1.0
for n, e in rig.items():
    e.animation_data_clear()
W = rig["RIG_WORLD"]; W.rotation_mode = "YXZ"; W.rotation_euler = (0, 0, 0); W.scale = (8, 8, 8)
CH = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain")
rj = json.load(open(f"{CH}/fitdata/rig.json")); PIV = {g: Vector(v) for g, v in rj["pivots"].items()}; PAR = rj["parent"]
for g in PIV:
    e = rig.get("RIG_" + g)
    if e:
        e.rotation_mode = "QUATERNION"
        e.location = PIV[g] - (PIV[PAR[g]] if PAR[g] else Vector((0, 0, 0)))
for o in robot:                                             # group colours for reading left / right in the sheets
    g = o.parent.name[4:]
    o.color = (0.25, 0.45, 0.95, 1) if g.endswith("_L") else (0.95, 0.5, 0.15, 1) if g.endswith("_R") else (0.72, 0.72, 0.72, 1)

# ------------------------------------------------------------------ key every clip on its own frame range (120 fps)
sc.render.fps = 120; sc.render.fps_base = 1.0
act_w = bpy.data.actions.new("LOCO_RIG_WORLD")
ranges = {}
start = 0
data = {}
for nm in CLIPS:
    d = json.load(open(os.path.join(HERE, "work", "clips", f"{nm}.json")))
    data[nm] = d
    n = len(d["frames"]); ranges[nm] = (start, start + n - 1)
    start += n + 60


def key_obj(obj, path, comps):
    """comps: list of (frames array, values array) per index"""
    if obj.animation_data is None:
        obj.animation_data_create()
    if obj.animation_data.action is None:
        obj.animation_data.action = bpy.data.actions.new("LOCO_" + obj.name)
    act = obj.animation_data.action
    for idx, (fr, vals) in enumerate(comps):
        fc = act.fcurve_ensure_for_datablock(obj, path, index=idx, group_name=obj.name)
        k0 = len(fc.keyframe_points)
        fc.keyframe_points.add(len(vals))
        co = np.empty(2 * len(vals)); co[0::2] = fr; co[1::2] = vals
        allco = np.empty(2 * len(fc.keyframe_points)); fc.keyframe_points.foreach_get("co", allco)
        allco[2 * k0:] = co
        fc.keyframe_points.foreach_set("co", allco)
        fc.keyframe_points.foreach_set("interpolation", [1] * len(fc.keyframe_points))
        fc.update()


for nm, d in data.items():
    s0, s1 = ranges[nm]
    fr = np.arange(s0, s1 + 1, dtype=float)
    F = d["frames"]
    wl = np.array([f[0] for f in F])
    key_obj(W, "location", [(fr, wl[:, j]) for j in range(3)])
    for gi, g in enumerate(d["order"]):
        q = np.array([f[1 + gi] for f in F])
        for i in range(1, len(q)):
            if np.dot(q[i], q[i - 1]) < 0:
                q[i] = -q[i]
        key_obj(rig["RIG_" + g], "rotation_quaternion", [(fr, q[:, j]) for j in range(4)])
sc.frame_start, sc.frame_end = 0, max(1, start - 60)

# ------------------------------------------------------------------ stage: ground grid, cameras, Workbench
me = bpy.data.meshes.new("LOCO_GROUND")
gx = np.arange(-30, 31, 1.0)
verts, faces = [], []
for i, x in enumerate(gx[:-1]):
    for j, y in enumerate(gx[:-1]):
        b = len(verts); verts += [(x, y, 0), (x + 1, y, 0), (x + 1, y + 1, 0), (x, y + 1, 0)]; faces.append((b, b + 1, b + 2, b + 3))
me.from_pydata(verts, [], faces)
ground = bpy.data.objects.new("LOCO_GROUND", me)
sc.collection.objects.link(ground)
ground.color = (0.33, 0.35, 0.33, 1); ground.hide_render = False
cams = {}
for nm_c in ("FRONT", "SIDE"):
    cd = bpy.data.cameras.new("LOCO_CAM_" + nm_c); cd.type = "ORTHO"; cd.ortho_scale = 10.0
    co = bpy.data.objects.new("LOCO_CAM_" + nm_c, cd); sc.collection.objects.link(co); cams[nm_c] = co
try:
    sc.render.engine = "BLENDER_WORKBENCH"
except TypeError as e:
    print("engine", e)
sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_shadows = True; sh.show_cavity = True; sh.cavity_type = "BOTH"
sh.show_object_outline = True
sc.display.shadow_focus = 0.6
sc.render.resolution_x, sc.render.resolution_y = 280, 380
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"
if SAVE:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, SAVE) if not os.path.isabs(SAVE) else SAVE, copy=True)
    print("SAVED", SAVE, flush=True)

# ------------------------------------------------------------------ tiles
if TILES:
    os.makedirs(TILES, exist_ok=True)
    manifest = {}
    for nm, d in data.items():
        s0, s1 = ranges[nm]
        n = s1 - s0 + 1
        ts = TIMES.get(nm)
        if not ts:
            last = n - 1 if not d["loop"] else n - 2
            ts = [round(k * last / (NT - 1) / 120.0, 4) for k in range(NT)]
        manifest[nm] = []
        for k, tt in enumerate(ts):
            i = min(n - 1, int(round(tt * 120)))
            sc.frame_set(s0 + i)
            r = Vector(d["root"][i])
            ctr = r + Vector((0, 0, 4.3))
            cams["FRONT"].location = ctr + Vector((0, -40, 0)); cams["FRONT"].rotation_euler = (math.radians(90), 0, 0)
            cams["SIDE"].location = ctr + Vector((40, 0, 0)); cams["SIDE"].rotation_euler = (math.radians(90), 0, math.radians(90))
            for view, cam in cams.items():
                sc.camera = cam
                p = os.path.join(TILES, f"{nm}_{view}_{k}.png")
                sc.render.filepath = p
                bpy.ops.render.render(write_still=True)
            manifest[nm].append({"k": k, "t": round(i / 120.0, 4), "frame": i})
        print("TILES", nm, json.dumps(manifest[nm]), flush=True)
    json.dump(manifest, open(os.path.join(TILES, "manifest.json"), "w"))
print("DONE", flush=True)
