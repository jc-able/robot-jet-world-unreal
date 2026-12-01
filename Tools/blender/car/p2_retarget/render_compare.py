"""render_compare.py (lambo_p2) - review renders of the retarget: the jet clip and the car robot clip with the SAME camera
(relative to each character's root) over the SAME world-fixed 1 m ground grid, each clip at its own real-time speed.
  frames:  Blender -b --factory-startup <work/rest.blend> --python render_compare.py -- <clip> frames <outdir> [seconds] [loops]
           writes <outdir>/jet_####.png and car_####.png (480x540, 24 fps)
  stills:  ... -- <clip> stills <outdir> <t1,t2,...>  (car clip seconds; the jet at t / k')  writes jet_t<i>.png, car_t<i>.png
Jet: grey stage 43 from its chain tris; car: the REAL robot parts.glb (Tripo textures) grouped per the chain membership.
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
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Matrix, Vector, Quaternion

RJW = f"{RJ_ROOT}"
P2 = os.path.join(RJW, "SourceArt", "car", "p2_retarget")
CC = os.path.join(P2, "chain_copy")
argv = sys.argv[sys.argv.index("--") + 1:]
CLIP, MODE, OUTD = argv[0], argv[1], argv[2]
os.makedirs(OUTD, exist_ok=True)
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
JR = json.load(open(os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata/rig.json")))
CR = json.load(open(os.path.join(CC, "blockout/chain/fitdata/rig.json")))
S_C = json.load(open(os.path.join(CC, "configs/car.json")))["car"]["H_m"]
ORD_J = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R",
         "HAND_R", "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
car = json.load(open(os.path.join(P2, "clips", CLIP + ".json")))
ORD_C = car["order"]
jet = np.load(os.path.join(P2, "work", f"jet_{CLIP}.npz"))
jside = json.load(open(os.path.join(RJW, "SourceArt", "character", SRC[CLIP], CLIP + ".json")))
FPS = 120


def fk(PIV, PAR, ORD, S, wloc, ql, tl=None):
    Mw = Matrix.Translation(Vector(wloc)) @ Matrix.Scale(S, 4)
    M = {}
    for g in ORD:
        p = PAR[g]
        loc = Vector(PIV[g]) - (Vector(PIV[p]) if p else Vector((0, 0, 0)))
        if tl and g in tl:
            loc = loc + tl[g]
        M[g] = (Mw if p is None else M[p]) @ Matrix.Translation(loc) @ ql[g].to_matrix().to_4x4()
    return M


def jet_pose(x):
    n = len(jet["t"]); x = min(max(x, 0.0), n - 1.0); i = int(math.floor(x)); u = x - i; j = min(i + 1, n - 1)
    w = jet["wloc"][i] * (1 - u) + jet["wloc"][j] * u
    q = {g: Quaternion(jet["q"][i, k]).slerp(Quaternion(jet["q"][j, k]), u) for k, g in enumerate(ORD_J)}
    return fk(JR["pivots"], JR["parent"], ORD_J, 8.0, w, q)


def car_pose(x):
    F = car["frames"]; n = len(F); x = min(max(x, 0.0), n - 1.0); i = int(math.floor(x)); u = x - i; j = min(i + 1, n - 1)
    w = np.array(F[i][0]) * (1 - u) + np.array(F[j][0]) * u
    q = {g: Quaternion(F[i][1 + k]).slerp(Quaternion(F[j][1 + k]), u) for k, g in enumerate(ORD_C)}
    tl = {g: Vector(np.array(v[i]) * (1 - u) + np.array(v[j]) * u) for g, v in OFFS.items()}
    return fk(CR["pivots"], CR["parent"], ORD_C, S_C, w, q, tl)


sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 480, 540
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"
try:
    sc.eevee.taa_render_samples = 16
except Exception:
    pass
sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
# world + lights
wd = bpy.data.worlds.new("W"); sc.world = wd; wd.use_nodes = True
bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.55, 0.6, 0.68, 1); bg.inputs[1].default_value = 0.45
for nm, rot, en in (("Key", (math.radians(50), 0, math.radians(35)), 2.2), ("Fill", (math.radians(60), 0, math.radians(-120)), 0.6)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
    lo.rotation_euler = rot
# ground + 1 m grid (world fixed)
mg = bpy.data.materials.new("Ground"); mg.use_nodes = True
b = next(n for n in mg.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (0.30, 0.30, 0.29, 1)
b.inputs["Roughness"].default_value = 0.9
ml = bpy.data.materials.new("GridLine"); ml.use_nodes = True
b = next(n for n in ml.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (0.08, 0.08, 0.09, 1)
me = bpy.data.meshes.new("Ground"); me.from_pydata([(-60, -260, 0), (60, -260, 0), (60, 80, 0), (-60, 80, 0)], [], [(0, 1, 2, 3)])
go = bpy.data.objects.new("Ground", me); sc.collection.objects.link(go); me.materials.append(mg)
verts, faces = [], []
W_ = 0.03
def strip(a, b):
    a = Vector(a); b = Vector(b); d = (b - a).normalized(); n = Vector((-d.y, d.x, 0)) * W_
    k = len(verts); verts.extend([tuple(a - n), tuple(b - n), tuple(b + n), tuple(a + n)]); faces.append((k, k + 1, k + 2, k + 3))
for x in range(-60, 61):
    strip((x, -260, 0.004), (x, 80, 0.004))
for y in range(-260, 81):
    strip((-60, y, 0.004), (60, y, 0.004))
gm = bpy.data.meshes.new("Grid"); gm.from_pydata(verts, [], faces); gr = bpy.data.objects.new("Grid", gm)
sc.collection.objects.link(gr); gm.materials.append(ml)
# camera (relative to the root): left-front three-quarter, both characters framed the same
cd = bpy.data.cameras.new("Cam"); cd.lens = 32; cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
sc.camera = cam
CAM_OFF = Vector((11.5, -7.0, 3.6)); AIM_OFF = Vector((0.0, -0.3, 3.3))
if len(argv) > 4 and argv[4] == "close":
    CAM_OFF = Vector((5.0, -4.2, 4.0)); AIM_OFF = Vector((0.0, 0.0, 3.6))
SHEET = len(argv) > 4 and argv[4] == "sheet"
if SHEET:
    sc.render.resolution_x, sc.render.resolution_y = 640, 760
    cd.lens = 40
    CAM_OFF = Vector((13.0, -10.0, 4.6)); AIM_OFF = Vector((0.0, -0.4, 3.5))
if len(argv) > 4 and argv[4] == "closeR":
    CAM_OFF = Vector((-4.6, -3.0, 4.2)); AIM_OFF = Vector((-0.3, 0.0, 3.6))
JETO = [bpy.data.objects["JET_" + g] for g in JR["groups"]]
CARO = [bpy.data.objects["CAR_" + g] for g in ORD_C]
for o in JETO + CARO:
    o.rotation_mode = "QUATERNION"


OFFS = car.get("loc_offsets_chain") or {}


def place(objs, M, PIV, root, offs=None, x=None):
    for o in objs:
        g = o.name.split("_", 1)[1]
        o.matrix_world = Matrix.Translation(root) @ M[g] @ Matrix.Translation(-Vector(PIV[g]))


def aim(root, k=1.0):
    cam.location = root + CAM_OFF * k
    d = (root + AIM_OFF * k) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def show(which):
    for o in JETO:
        o.hide_render = which != "jet"
    for o in CARO:
        o.hide_render = which != "car"


def render(path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


nj, nc = len(jet["t"]), len(car["frames"])
vj, vc = float(jside["carrier_speed"]), float(car["carrier_speed"])
loop = bool(car["loop"])
kk = car["mapping"]["k_eff"]


def key_at(t, n):
    x = t * FPS
    if loop:
        return x % (n - 1)
    return min(x, n - 1.0)


def frame_pair(tj, tc, tag):
    """tj, tc: seconds on each clip's own timeline (unwrapped for the carrier)"""
    rj = Vector((0, -vj * (tj if loop else min(tj, (nj - 1) / FPS)), 0))
    rc = Vector((0, -vc * (tc if loop else min(tc, (nc - 1) / FPS)), 0))
    show("jet"); place(JETO, jet_pose(key_at(tj, nj)), JR["pivots"], rj); aim(rj); render(os.path.join(OUTD, f"jet_{tag}.png"))
    show("car"); place(CARO, car_pose(key_at(tc, nc)), CR["pivots"], rc, OFFS, key_at(tc, nc))
    aim(rc, car["mapping"]["s_r"] if SHEET else 1.0); render(os.path.join(OUTD, f"car_{tag}.png"))


if MODE == "frames":
    secs = float(argv[3]) if len(argv) > 3 else max((nj - 1) / FPS, (nc - 1) / FPS) + 0.5
    nfr = int(round(secs * 24))
    period = float(argv[4]) if len(argv) > 4 else 1e9
    for f in range(nfr):
        t = (f / 24.0) % period
        frame_pair(t, t, f"{f:04d}")
    print("FRAMES_DONE", nfr)
elif MODE == "stills":
    ts = [float(x) for x in argv[3].split(",")]
    for i, t in enumerate(ts):
        frame_pair(t / kk, t, f"t{i}")
    print("STILLS_DONE", len(ts))
