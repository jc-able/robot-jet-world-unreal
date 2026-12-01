#!/usr/bin/env python3
"""jet_junctions.py (lambo_p12) - which clip ends join which clip starts in the JET (max vertex distance, root-relative, the
end clip's last key vs the start clip's key 0, the start clip turned by the end's body yaw for the turns). The pairs the jet
joins within JOIN_CM are the junctions the car must keep within 1 cm (spec 2.9 row 'junction pops'); the others are AnimBP
blends and are only reported. Writes OUT/checks/jet_junctions.json.     Run: jet_junctions.py
"""
import json, math, os, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p12cfg

C = p12cfg.load(); W = C["dirs"]["work"]
JR = json.load(open(C["jet"]["rig_json"])); PIV = {g: np.array(v) for g, v in JR["pivots"].items()}; PAR = JR["parent"]
REST = np.load(os.path.join(W, "rest.npz"))
ORD = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R", "HAND_R",
       "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
rng = np.random.default_rng(3)
V = {g: REST["jet__" + g][rng.choice(len(REST["jet__" + g]), min(400, len(REST["jet__" + g])), replace=False)] for g in ORD}
JOIN_CM = 2.0


def qm(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def pts(clip, k):
    d = np.load(os.path.join(W, f"jet_{clip}.npz")); k = k if k >= 0 else len(d["t"]) + k
    M = {}; root = np.eye(4); root[:3, :3] *= 8.0; root[:3, 3] = d["wloc"][k]
    out = []
    for j, g in enumerate(ORD):
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qm(d["q"][k, j]); L[:3, 3] = PIV[g] - (PIV[p] if p else 0)
        M[g] = (root if p is None else M[p]) @ L
        out.append((V[g] - PIV[g]) @ M[g][:3, :3].T + M[g][:3, 3])
    return np.concatenate(out)


def yawz(deg):
    t = math.radians(deg); c, s = math.cos(t), math.sin(t)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


clips = p12cfg.jet_clips(C)
side = {n: json.load(open(os.path.join(C["snap"]["jet_sidecars"], n + ".json"))) for n in clips}
ENDS = {}
for a in clips:
    for b in clips:
        if a == b and not side[a]["loop"]:
            continue
        e = pts(a, -1); s0 = pts(b, 0)
        yaw = (side[a].get("end_body") or {}).get("yaw_deg", 0.0) or 0.0
        if abs(yaw) > 1e-6:
            # UE yaw + = clockwise from above = a right turn; Blender: rotate the start clip about z by +yaw (UE -> Blender sign flip)
            s0 = s0 @ yawz(yaw).T
        ENDS[(a, b)] = float(np.linalg.norm(e - s0, axis=1).max()) * 100
pairs = sorted([(v, a, b) for (a, b), v in ENDS.items()])
joins = [{"end": a, "start": b, "jet_cm": round(v, 3)} for v, a, b in pairs if v <= JOIN_CM]
best_next = {a: min(((v, b) for (x, b), v in ENDS.items() if x == a), default=(None, None)) for a in clips}
out = {"join_cm": JOIN_CM, "joins": joins, "best_next": {a: {"start": b, "jet_cm": round(v, 3)} for a, (v, b) in best_next.items()}}
json.dump(out, open(os.path.join(C["dirs"]["checks"], "jet_junctions.json"), "w"), indent=1)
for j in joins:
    print("JOIN", j)
for a, v in out["best_next"].items():
    print("BEST", a, v)
