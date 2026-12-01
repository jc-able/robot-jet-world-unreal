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
sys.path.insert(0, f"{RJ_ROOT}/Tools/blender/char")
import rj_skeleton as rj
rig = rj.load()
t = rj.film_times(500, 530, 120)
S = rj.sample(rig, t)
LOCAL = {}
for o in rig.parts["43"]:
    co = np.empty(len(o.data.vertices)*3); o.data.vertices.foreach_get("co", co); LOCAL[o.name] = co.reshape(-1,3)[::3]
def foot_h(side):
    h = np.full(len(t), 1e9)
    for o in rig.parts["43"]:
        if rig.group_of[o.name] != f"FOOT_{side}": continue
        M = S["Mp"][o.name]
        z = np.einsum("nj,kj->nk", M[:, 2, :3], LOCAL[o.name]) + M[:, 2, 3][:, None]
        h = np.minimum(h, z.min(1)*100)
    return h
hL, hR = foot_h("L"), foot_h("R")
cen = rj.visible_centroid(rig, S)
out = [[round(float(t[i]),2), round(float(hL[i]),2), round(float(hR[i]),2), round(float(cen[i][2]*100),2), bool(S["vis"]["43"][i])] for i in range(len(t))]
json.dump(out, open(f"{RJ_ROOT}/Tools/blender/char/_run/lift_probe.json", "w"))
print("PROBE_DONE")
