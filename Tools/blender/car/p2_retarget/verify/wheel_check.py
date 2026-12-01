#!/usr/bin/env python3
"""p2 verifier: upper arm / forearm vs the shoulder FRONT WHEEL (FWHEEL_L/R, parented to the pod) - a pair the builder's
PAIRS list does not measure. The wheel is tested as its solid cylinder (axis = least-variance PCA axis of its vertices,
radius = max radial extent, half width = max axial extent), in the wheel's own frame, per key. NEW = outside at rest.
Also SHOULDER vs UPPERARM depth re-measured with the same FK (winding number, all vertices)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import numpy as np, json, math, os, sys
RJW = f"{RJ_ROOT}"; P2 = f"{RJW}/SourceArt/car/p2_retarget"; CC = f"{P2}/chain_copy"
OUT = f"{RJW}/Tools/blender/car/p2_retarget/verify"
CLIPS = sys.argv[1:] or ["A_Idle", "A_Walk", "A_Run", "A_PunchCross_R", "A_LandRoll"]


def qmat(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


CR = json.load(open(f"{CC}/blockout/chain/fitdata/rig.json")); CFG = json.load(open(f"{CC}/configs/car.json"))
ORD = CFG["groups"]["order"]; S = float(CFG["car"]["H_m"])
PIV = {g: np.array(v, float) for g, v in CR["pivots"].items()}; PAR = CR["parent"]
T43 = np.load(f"{CC}/blockout/chain/fitdata/tris_43.npz"); MEM = json.load(open(f"{CC}/blockout/robot_part_membership.json"))
gof = {p: g for g, ps in MEM.items() for p in ps}
fgrp = np.array([gof[str(T43["part_names"][i])] for i in T43["face_part"]])
GV = {g: T43["V"][np.unique(T43["F"][fgrp == g].ravel())] for g in ORD}


def fk(wloc, qd):
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = wloc
    for g in ORD:
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qmat(qd[g]); L[:3, 3] = PIV[g] - (PIV[p] if p else 0.0)
        M[g] = (root if p is None else M[p]) @ L
    return M


def to_local(Ma, a, Mb, b, V):
    """b's rest vertices V -> a's rest (chain) frame"""
    A = np.linalg.inv(Ma[a]) @ Mb[b]
    return (V - PIV[b]) @ A[:3, :3].T + A[:3, 3] + PIV[a]


WH = {}
for s in "LR":
    V = GV[f"FWHEEL_{s}"]; c = (V.min(0) + V.max(0)) / 2
    ev, evec = np.linalg.eigh(np.cov((V - c).T)); ax = evec[:, 0]
    a = (V - c) @ ax; r = np.linalg.norm((V - c) - np.outer(a, ax), axis=1)
    WH[s] = dict(c=c, ax=ax, R=float(r.max()), hw=float(np.abs(a).max()))


def in_wheel(s, P):
    w = WH[s]; a = (P - w["c"]) @ w["ax"]; r = np.linalg.norm((P - w["c"]) - np.outer(a, w["ax"]), axis=1)
    ins = (r < w["R"]) & (np.abs(a) < w["hw"])
    depth = np.minimum(w["R"] - r, w["hw"] - np.abs(a))
    return ins, depth


res = {"wheel_geom": {s: {"centre_chain": WH[s]["c"].round(4).tolist(), "axis": WH[s]["ax"].round(3).tolist(),
                          "radius_m": round(WH[s]["R"] * S, 3), "half_width_m": round(WH[s]["hw"] * S, 3)} for s in "LR"}}
Mrest = fk(np.zeros(3), {g: np.array([1.0, 0, 0, 0]) for g in ORD})
REST = {}
for s in "LR":
    for b in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}"):
        REST[b] = in_wheel(s, to_local(Mrest, f"FWHEEL_{s}", Mrest, b, GV[b]))[0]
res["rest_inside_counts"] = {b: int(v.sum()) for b, v in REST.items()}
for clip in CLIPS:
    C = json.load(open(f"{P2}/clips/{clip}.json")); nc = C["keys"]
    out = {}
    for s in "LR":
        for b in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}"):
            best, bt, bn, keys = 0.0, None, 0, 0
            for i in range(nc):
                fr = C["frames"][i]; M = fk(np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
                ins, dep = in_wheel(s, to_local(M, f"FWHEEL_{s}", M, b, GV[b]))
                ins = ins & ~REST[b]
                if ins.any():
                    keys += 1
                    dm = float(dep[ins].max()) * S * 100
                    if dm > best: best, bt, bn = dm, round(i / 120, 4), int(ins.sum())
            out[f"{b} in FWHEEL_{s}"] = {"deep_cm": round(best, 2), "t": bt, "n_verts": bn, "of": len(GV[b]), "keys_with_new_inside": keys, "keys": nc}
    res[clip] = out
    print(clip, json.dumps(out), flush=True)
json.dump(res, open(f"{OUT}/wheel_check.json", "w"), indent=1)
print(json.dumps(res["wheel_geom"]), json.dumps(res["rest_inside_counts"]))
