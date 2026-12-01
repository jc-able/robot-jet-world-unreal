"""p2 verifier: close-up renders of the car clip at given keys (pods vs upper arms, knees), Workbench, groups coloured.
Blender -b --factory-startup <work/rest.blend> --python close_render.py -- <clip> <t_seconds> <side L|R> <focus> <outpng> [textured]
focus = shoulder | knee | body
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, sys, os, json, math
import numpy as np
from mathutils import Matrix, Vector, Quaternion

argv = sys.argv[sys.argv.index("--") + 1:]
clip, tsec, side, focus, outpng = argv[0], float(argv[1]), argv[2], argv[3], argv[4]
textured = len(argv) > 5 and argv[5] == "textured"
RJW = f"{RJ_ROOT}"; P2 = f"{RJW}/SourceArt/car/p2_retarget"; CC = f"{P2}/chain_copy"
CR = json.load(open(f"{CC}/blockout/chain/fitdata/rig.json")); CFG = json.load(open(f"{CC}/configs/car.json"))
ORD = CFG["groups"]["order"]; S = float(CFG["car"]["H_m"])
PIV = {g: Vector(v) for g, v in CR["pivots"].items()}; PAR = CR["parent"]
C = json.load(open(f"{P2}/clips/{clip}.json"))
i = min(int(round(tsec * 120)), C["keys"] - 1)
fr = C["frames"][i]
wloc = Vector(fr[0]); q = {g: Quaternion(fr[1 + k]) for k, g in enumerate(ORD)}
Mw = Matrix.Translation(wloc) @ Matrix.Scale(S, 4)
M = {}
for g in ORD:
    p = PAR[g]
    M[g] = (Mw if p is None else M[p]) @ Matrix.Translation(PIV[g] - (PIV[p] if p else Vector((0, 0, 0)))) @ q[g].to_matrix().to_4x4()
for o in list(bpy.data.objects):
    if o.name.startswith("JET_"):
        o.hide_render = True
COL = {"SHOULDER": (0.85, 0.15, 0.12, 1), "UPPERARM": (0.95, 0.8, 0.1, 1), "FOREARM": (0.2, 0.7, 0.3, 1), "HAND": (0.2, 0.5, 0.9, 1),
       "THIGH": (0.9, 0.55, 0.1, 1), "SHIN": (0.6, 0.3, 0.8, 1), "FOOT": (0.3, 0.8, 0.8, 1), "HOOD": (0.85, 0.3, 0.75, 1), "FWHEEL": (0.25, 0.25, 0.28, 1)}
for g in ORD:
    o = bpy.data.objects.get("CAR_" + g)
    if o is None:
        continue
    o.matrix_world = M[g] @ Matrix.Translation(-PIV[g])
    base = g.rsplit("_", 1)[0] if g.endswith(("_L", "_R")) else g
    o.color = COL.get(base, (0.55, 0.57, 0.6, 1))
sc = bpy.context.scene
if textured:
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng; break
        except TypeError:
            pass
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[1].default_value = 1.2
    ld = bpy.data.lights.new("Sun", "SUN"); ld.energy = 3.5; lo = bpy.data.objects.new("Sun", ld); sc.collection.objects.link(lo)
    lo.rotation_euler = (math.radians(50), 0, math.radians(30))
else:
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.color_type = "OBJECT"; sc.display.shading.light = "STUDIO"
    sc.display.shading.show_cavity = True; sc.display.shading.show_object_outline = True
sc.render.resolution_x, sc.render.resolution_y = 960, 540
sc.render.filepath = outpng
# ground plane
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0)); gp = bpy.context.active_object; gp.color = (0.35, 0.35, 0.35, 1)
if focus == "shoulder":
    tgt = M[f"UPPERARM_{side}"].translation.copy()
    off = Vector((-2.2 if side == "R" else 2.2, -2.0, 0.9)); lens = 50
elif focus == "shoulder_back":
    tgt = M[f"UPPERARM_{side}"].translation.copy()
    off = Vector((-2.0 if side == "R" else 2.0, 2.2, 1.4)); lens = 50
elif focus == "knee":
    tgt = M[f"SHIN_{side}"].translation.copy()
    off = Vector((-3.0 if side == "R" else 3.0, -1.2, 0.3)); lens = 40
elif focus == "chest":
    tgt = (M["HOOD"].translation.copy() + M["UPPERARM_R"].translation + M["UPPERARM_L"].translation) / 3
    off = Vector((-1.2, -4.2, 0.9)); lens = 40
elif focus == "chest_top":
    tgt = (M["HOOD"].translation.copy() + M["UPPERARM_R"].translation + M["UPPERARM_L"].translation) / 3
    off = Vector((-0.6, -1.8, 3.6)); lens = 35
else:
    tgt = M["TORSO"].translation.copy() + Vector((0, 0, 0.6))
    off = Vector((-6.5, -5.0, 1.2)); lens = 40
cd = bpy.data.cameras.new("Cam"); cd.lens = lens; cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = tgt + off
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.render.render(write_still=True)
print("RENDERED", outpng, "key", i)
