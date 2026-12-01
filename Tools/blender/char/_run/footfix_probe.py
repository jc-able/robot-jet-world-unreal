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
from mathutils import Matrix
sys.path.insert(0, f"{RJ_ROOT}/Tools/blender/char")
import rj_skeleton as rj
rig = rj.load()
t = rj.film_times(476, 487, 120)
S0 = rj.sample(rig, t)
LOCAL = {}
for o in rig.parts["43"]:
    co = np.empty(len(o.data.vertices)*3); o.data.vertices.foreach_get("co", co); LOCAL[o.name] = co.reshape(-1,3)[::3]
def foot_h(S, side):
    h = np.full(len(t), 1e9)
    for o in rig.parts["43"]:
        if rig.group_of[o.name] != f"FOOT_{side}": continue
        M = S["Mp"][o.name]
        z = np.einsum("nj,kj->nk", M[:, 2, :3], LOCAL[o.name]) + M[:, 2, 3][:, None]
        h = np.minimum(h, z.min(1)*100)
    return h
def rel(S, g, i):
    pg = rig.gpar[g]
    return np.linalg.inv(S["Mg"][pg][i]) @ S["Mg"][g][i]
def step_deg(S, g):
    out=[]
    for f in range(476, 487):
        i0=int(np.argmin(abs(t-f))); i1=int(np.argmin(abs(t-f-1)))
        q0=rj._M(rel(S,g,i0)).to_quaternion(); q1=rj._M(rel(S,g,i1)).to_quaternion()
        out.append(round(math.degrees(q0.rotation_difference(q1).angle),1))
    return out
def fix(S, feet, f0, f1):
    S = {"t": S["t"], "Mw": S["Mw"], "Mg": {k: v.copy() for k,v in S["Mg"].items()}, "Mp": {k: v.copy() for k,v in S["Mp"].items()}, "vis": S["vis"]}
    m = np.where((t > f0+1e-6) & (t < f1-1e-6))[0]
    i0=int(np.argmin(abs(t-f0))); i1=int(np.argmin(abs(t-f1)))
    for g in feet:
        pg = rig.gpar[g]
        l0,q0,s0 = rj._M(rel(S,g,i0)).decompose(); l1,q1,s1 = rj._M(rel(S,g,i1)).decompose()
        for i in m:
            u=(t[i]-f0)/(f1-f0); w=u*u*(3-2*u)
            new = S["Mg"][pg][i] @ np.array(Matrix.LocRotScale(l0.lerp(l1,w), q0.slerp(q1,w), s0.lerp(s1,w)))
            X = new @ np.linalg.inv(S["Mg"][g][i]); S["Mg"][g][i] = new
            for o in rig.all:
                if rig.group_of[o.name]==g: S["Mp"][o.name][i] = X @ S["Mp"][o.name][i]
    return S
out = {"gpar_FOOT": [rig.gpar["FOOT_L"], rig.gpar["FOOT_R"]], "film": {}}
for side in "LR":
    out["film"][side] = {"h_per_frame": [round(float(x),1) for x in foot_h(S0, side)[::5]], "step_deg": step_deg(S0, f"FOOT_{side}"),
                         "shin_step": step_deg(S0, f"SHIN_{side}"), "thigh_step": step_deg(S0, f"THIGH_{side}")}
for name, feet, f0, f1 in [("R480_482", ["FOOT_R"], 480, 482), ("R481_483", ["FOOT_R"], 481, 483), ("R479_482", ["FOOT_R"], 479, 482),
                           ("L480_482", ["FOOT_L"], 480, 482), ("L481_483", ["FOOT_L"], 481, 483), ("R481_484", ["FOOT_R"], 481, 484)]:
    S = fix(S0, feet, f0, f1)
    side = feet[0][-1]
    out[name] = {"h_per_frame": [round(float(x),1) for x in foot_h(S, side)[::5]], "min_h": round(float(foot_h(S, side).min()),1), "step_deg": step_deg(S, feet[0])}
json.dump(out, open(f"{RJ_ROOT}/Tools/blender/char/_run/footfix_probe.json", "w"), indent=1)
print("PROBE_DONE")
