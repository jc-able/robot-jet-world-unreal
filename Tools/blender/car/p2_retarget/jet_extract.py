"""jet_extract.py (lambo_p2, spec 2.9 step P2) - read the jet's SHIPPED clips back into group-bone data.

For each clip: import SourceArt/character/{clips,loco}/<clip>.fbx (animation-only, 691 bones) in a FRESH factory Blender,
and per key rebuild the RIG_WORLD transform + the 17 group LOCAL quaternions (group rests have identity rotation, rj_skeleton
docstring) relative to the root (= the ground carrier, keyed identity). Writes
SourceArt/car/p2_retarget/work/jet_<clip>.npz:
  wloc (n,3) m   RIG_WORLD location relative to the root      rw (n,4)  RIG_WORLD rotation (w,x,y,z)
  q (n,17,4)     group local quaternions in ORDER              t (n,)    key times (s)
For the loco clips the result is checked against the builder's own data (Tools/blender/loco/work/clips/<clip>.json).
Read-only on every jet file.
  memgate.py run --need 4 -- Blender -b --factory-startup --python jet_extract.py -- A_Idle A_Walk ...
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
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
OUT = os.path.join(RJW, "SourceArt", "car", "p2_retarget", "work")
os.makedirs(OUT, exist_ok=True)
ORDER = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R",
         "HAND_R", "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
PAR = json.load(open(os.path.expanduser(
    "~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata/rig.json")))["parent"]
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CLIPS = argv or list(SRC)
REP = {}
for clip in CLIPS:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    side = json.load(open(os.path.join(RJW, "SourceArt", "character", SRC[clip], clip + ".json")))
    bpy.ops.import_scene.fbx(filepath=os.path.join(RJW, "SourceArt", "character", SRC[clip], clip + ".fbx"), anim_offset=0.0)
    ao = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    sc = bpy.context.scene
    n = int(side["keys"])
    act = ao.animation_data.action
    fr = act.frame_range
    W = ao.matrix_world.copy()
    pb = ao.pose.bones
    names = ["root", "body"] + ORDER
    Rest = {b: W @ ao.data.bones[b].matrix_local for b in names}
    wloc = np.zeros((n, 3)); rw = np.zeros((n, 4)); q = np.zeros((n, len(ORDER), 4)); rootpos = np.zeros((n, 3))
    f0 = int(round(fr[0]))
    for i in range(n):
        sc.frame_set(f0 + i)
        # the imported bone rests are the clip's FIRST pose (animation-only FBX), so use the posed armature-space bone
        # matrices directly: rj's true rests have identity rotation, so a group bone's posed rotation IS its world rotation
        Pm = {b: pb[b].matrix for b in names}                     # armature space, cm, root keyed identity
        rootpos[i] = Pm["root"].translation
        wloc[i] = (Pm["body"].translation - Pm["root"].translation) / 100.0
        Qb = Pm["body"].to_quaternion().normalized()
        rw[i] = Qb[:]
        Qw = {g: Pm[g].to_quaternion().normalized() for g in ORDER}
        for k, g in enumerate(ORDER):
            p = PAR[g]
            Qp = Qb if p is None else Qw[p]
            ql = (Qp.inverted() @ Qw[g]).normalized()
            if ql.w < 0:
                ql = -ql
            q[i, k] = ql[:]
    t = np.arange(n) / 120.0
    rep = {"keys": n, "frame_range": [fr[0], fr[1]], "arm_scale": list(ao.matrix_world.to_scale()),
           "root_move_max_m": float(np.abs(rootpos - rootpos[0]).max()), "body_rot_max_deg":
           float(max(math.degrees(Quaternion(r).angle) for r in rw)), "wloc0": wloc[0].round(4).tolist()}
    # check against the builder's data (loco clips)
    wj = os.path.join(RJW, "Tools", "blender", "loco", "work", "clips", clip + ".json")
    if os.path.exists(wj):
        d = json.load(open(wj))
        F = d["frames"]; order = d["order"]; car = np.array(d["root"])
        m = min(n, len(F))
        dl = max(float(np.linalg.norm(np.array(F[i][0]) - car[i] - wloc[i])) for i in range(m))
        da = 0.0
        for i in range(m):
            for k, g in enumerate(ORDER):
                qa = Quaternion(F[i][1 + order.index(g)]); qb = Quaternion(q[i, k])
                da = max(da, math.degrees(qa.rotation_difference(qb).angle))
        rep["check_vs_builder"] = {"wloc_max_cm": round(dl * 100, 4), "quat_max_deg": round(da, 4), "frames": m}
    np.savez(os.path.join(OUT, f"jet_{clip}.npz"), wloc=wloc, rw=rw, q=q, t=t, order=np.array(ORDER))
    REP[clip] = rep
    print("EXTRACT", clip, json.dumps(rep), flush=True)
prev = {}
pj = os.path.join(OUT, "jet_extract_report.json")
if os.path.exists(pj):
    prev = json.load(open(pj))
prev.update(REP)
json.dump(prev, open(pj, "w"), indent=1)
print("JET_EXTRACT_DONE")
