"""close_renders.py (lambo_p2, p2_fix) - car-framed close-ups of the worst keys for JC's G1 look (p2_review.json minor 7:
the side-by-side MP4s show the car only ~120-200 px tall and drift out of phase).
One Blender session renders every shot of a shot list: the car at that key, textured (EEVEE) and group-coloured (Workbench,
same camera), and the jet at the SAME phase (car time / k') framed to its own size for the inset.
  Blender -b --factory-startup <work/rest.blend> --python close_renders.py -- <shots.json> <outdir>
shots.json: [{"name", "clip", "t" (car seconds), "focus": shoulder|chest|knee|foot|body|roll, "side": L|R}, ...]
Writes <outdir>/<name>_tex.png, <name>_grp.png, <name>_jet.png (480x540).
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
SHOTS = json.load(open(argv[0])); OUTD = argv[1]; os.makedirs(OUTD, exist_ok=True)
RJW = f"{RJ_ROOT}"; P2 = f"{RJW}/SourceArt/car/p2_retarget"; CC = f"{P2}/chain_copy"
JR = json.load(open(os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata/rig.json")))
CR = json.load(open(f"{CC}/blockout/chain/fitdata/rig.json")); CFG = json.load(open(f"{CC}/configs/car.json"))
ORD = CFG["groups"]["order"]; S = float(CFG["car"]["H_m"])
ORD_J = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R",
         "HAND_R", "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
FPS = 120


def fk(PIV, PAR, ORDx, Sx, wloc, q):
    Mw = Matrix.Translation(Vector(wloc)) @ Matrix.Scale(Sx, 4); M = {}
    for g in ORDx:
        p = PAR[g]
        M[g] = (Mw if p is None else M[p]) @ Matrix.Translation(Vector(PIV[g]) - (Vector(PIV[p]) if p else Vector((0, 0, 0)))) @ q[g].to_matrix().to_4x4()
    return M


sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 480, 540
sc.render.image_settings.file_format = "PNG"
try:
    sc.eevee.taa_render_samples = 16
except Exception:
    pass
wd = bpy.data.worlds.new("W"); sc.world = wd; wd.use_nodes = True
bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.55, 0.6, 0.68, 1); bg.inputs[1].default_value = 0.5
for nm, rot, en in (("Key", (math.radians(50), 0, math.radians(35)), 2.4), ("Fill", (math.radians(60), 0, math.radians(-120)), 0.8)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
    lo.rotation_euler = rot
# ground with a 0.25 m grid (so ground contact and foot travel read)
mg = bpy.data.materials.new("Ground"); mg.use_nodes = True
b = next(n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (0.32, 0.32, 0.31, 1)
me = bpy.data.meshes.new("Ground"); me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
go = bpy.data.objects.new("Ground", me); sc.collection.objects.link(go); me.materials.append(mg); go.color = (0.42, 0.42, 0.42, 1)
ml = bpy.data.materials.new("GridLine"); ml.use_nodes = True
b = next(n for n in ml.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (0.08, 0.08, 0.09, 1)
verts, faces = [], []
for k in range(-40, 41):
    x = k * 0.25
    for a, c in (((x - 0.008, -10, 0.002), (x + 0.008, 10, 0.002)), ((-10, x - 0.008, 0.002), (10, x + 0.008, 0.002))):
        n0 = len(verts); verts += [(a[0], a[1], a[2]), (c[0], a[1], a[2]), (c[0], c[1], a[2]), (a[0], c[1], a[2])]; faces.append((n0, n0 + 1, n0 + 2, n0 + 3))
gm = bpy.data.meshes.new("Grid"); gm.from_pydata(verts, [], faces); gr = bpy.data.objects.new("Grid", gm); sc.collection.objects.link(gr)
gm.materials.append(ml); gr.color = (0.1, 0.1, 0.1, 1)
cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam
JETO = {g: bpy.data.objects["JET_" + g] for g in JR["groups"]}
CARO = {g: bpy.data.objects["CAR_" + g] for g in ORD}
COL = {"SHOULDER": (0.85, 0.15, 0.12, 1), "UPPERARM": (0.95, 0.8, 0.1, 1), "FOREARM": (0.2, 0.7, 0.3, 1), "HAND": (0.2, 0.5, 0.9, 1),
       "THIGH": (0.9, 0.55, 0.1, 1), "SHIN": (0.6, 0.3, 0.8, 1), "FOOT": (0.3, 0.8, 0.8, 1), "HOOD": (0.85, 0.3, 0.75, 1),
       "FWHEEL": (0.18, 0.18, 0.2, 1), "TORSO": (0.6, 0.62, 0.66, 1)}
for g, o in CARO.items():
    base = g.rsplit("_", 1)[0] if g.endswith(("_L", "_R")) else g
    o.color = COL.get(base, (0.75, 0.77, 0.8, 1))
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
CAM = {  # focus -> (target fn, offset (side L; x flips for R), lens)
    "shoulder": (lambda M, s: M[f"UPPERARM_{s}"].translation, (2.2, -2.0, 0.9), 50),
    "chest": (lambda M, s: (M["HOOD"].translation + M["UPPERARM_R"].translation + M["UPPERARM_L"].translation) / 3, (1.2, -4.2, 0.9), 40),
    "knee": (lambda M, s: M[f"SHIN_{s}"].translation, (4.2, -2.4, 0.8), 35),
    "foot": (lambda M, s: M[f"FOOT_{s}"].translation * Vector((1, 1, 0)) + Vector((0, 0, 0.5)), (2.6, -2.6, 1.3), 35),
    "body": (lambda M, s: M["TORSO"].translation + Vector((0, 0, 0.4)), (6.5, -5.0, 1.2), 40),
    "roll": (lambda M, s: M["TORSO"].translation * Vector((1, 1, 0)) + Vector((0, 0, 0.9)), (7.0, -0.8, 0.25), 35),  # side-on, low: contact reads
}


def aim(tgt, off, lens):
    cd.lens = lens; cam.location = tgt + off
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()


def render(path, engine):
    if engine == "WB":
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.display.shading.color_type = "OBJECT"; sc.display.shading.light = "STUDIO"
        sc.display.shading.show_cavity = True; sc.display.shading.show_object_outline = True
    else:
        sc.render.engine = "BLENDER_EEVEE"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


cache = {}
for sh in SHOTS:
    clip = sh["clip"]
    if clip not in cache:
        cache[clip] = (json.load(open(f"{P2}/clips/{clip}.json")), np.load(f"{P2}/work/jet_{clip}.npz"))
    C, J = cache[clip]
    i = min(int(round(sh["t"] * FPS)), C["keys"] - 1)
    fr = C["frames"][i]
    M = fk(CR["pivots"], CR["parent"], ORD, S, fr[0], {g: Quaternion(fr[1 + k]) for k, g in enumerate(ORD)})
    for g, o in CARO.items():
        o.matrix_world = M[g] @ Matrix.Translation(-Vector(CR["pivots"][g])); o.hide_render = False
    for o in JETO.values():
        o.hide_render = True
    s = sh.get("side", "R"); tf, off, lens = CAM[sh["focus"]]
    off = Vector(off); off.x *= (1 if s == "L" else -1)
    aim(tf(M, s).copy(), off, lens)
    render(os.path.join(OUTD, sh["name"] + "_tex.png"), "EEVEE")
    render(os.path.join(OUTD, sh["name"] + "_grp.png"), "WB")
    # the jet at the same phase: jet key = car key / k' (fractional), framed to its own size around the same body part
    nj = len(J["t"]); x = i / (C["keys"] - 1) * (nj - 1); a = int(math.floor(x)); u = x - a; bb = min(a + 1, nj - 1)
    w = J["wloc"][a] * (1 - u) + J["wloc"][bb] * u
    q = {g: Quaternion(J["q"][a, k]).slerp(Quaternion(J["q"][bb, k]), u) for k, g in enumerate(ORD_J)}
    MJ = fk(JR["pivots"], JR["parent"], ORD_J, 8.0, w, q)
    for o in CARO.values():
        o.hide_render = True
    for g, o in JETO.items():
        o.matrix_world = MJ[g] @ Matrix.Translation(-Vector(JR["pivots"][g])); o.hide_render = False
    kj = 1.0 / C["mapping"]["s_r"]
    aim(MJ["TORSO"].translation + Vector((0, 0, 0.4)) * kj, Vector((6.5 if s == "L" else -6.5, -5.0, 1.2)) * kj, 40)
    render(os.path.join(OUTD, sh["name"] + "_jet.png"), "EEVEE")
    print("SHOT", sh["name"], "key", i, flush=True)
print("CLOSE_DONE", len(SHOTS))
