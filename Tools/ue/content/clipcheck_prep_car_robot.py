"""clipcheck_prep_car_robot.py (lambo_moves; SPEC_LAMBO 2.12 row 2 'UE vs Blender') - offline (system python + numpy): the
reference for clipcheck_ue_car_robot.py from the car robot's on-foot clips. Truth = the P12 clip json (the retarget's
output, the same data export_loco_car.py writes into the FBX) posed by a numpy FK on the chain's stage-43 triangles: for each
sample key, every robot part's area centroid (= its part bone head: rigid parts, one bone per part) and area, in UE component
space (cm, Blender x, -y, z; the loco clips are in place, root = the armature origin).
  python3 Tools/ue/content/clipcheck_prep_car_robot.py [A_Run ...]   -> Tools/ue/content/_out/clipcheck_ref_car_robot.json
Default sample: one clip of each kind (loop, roll, punch, air hold, supine get-up, turn, the shoulder pods at their most)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, sys
import numpy as np
RJW = f"{RJ_ROOT}"
sys.path.insert(0, f"{RJW}/Tools/blender/car/p12_retarget")
import p12cfg

PC = p12cfg.load(); CC = p12cfg.car_cfg(PC)
S = CC["H"]; ORD = CC["order"]; PAR = CC["parent"]; PIV = {g: np.array(v, float) for g, v in CC["pivots"].items()}
OUT = f"{RJW}/Tools/ue/content/_out/clipcheck_ref_car_robot.json"
TAG = os.environ.get("RJ_CAR_TAG", "r8B")
SAMPLE = [a for a in sys.argv[1:] if a.startswith("A_")] or ["A_Run", "A_Walk", "A_LandRoll", "A_PunchHook_R", "A_FallLoop",
                                                               "A_GetUpBack", "A_TurnInPlace_L90", "A_ShootAim_R"]
T43 = np.load(PC["snap"]["tris_43"]); MEM = json.load(open(PC["snap"]["membership"]))
GOF = {p: g for g, ps in MEM.items() for p in ps}
PARTS = {}
V = T43["V"].astype(float)
for pi, pn in enumerate(str(x) for x in T43["part_names"]):
    F = T43["F"][T43["face_part"] == pi]
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    PARTS[pn] = (GOF[pn], float(ar.sum()), ((a + b + c) / 3.0 * ar[:, None]).sum(0) / ar.sum())


def qm(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def pose(d, k):
    fr = d["frames"][k]; LO = d.get("loc_offsets_chain") or {}; qd = {g: fr[1 + j] for j, g in enumerate(d["order"])}
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = fr[0]
    for g in ORD:
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qm(qd[g]); L[:3, 3] = PIV[g] - (PIV[p] if p else 0.0)
        if g in LO:
            L[:3, 3] += np.array(LO[g][k])
        M[g] = (root if p is None else M[p]) @ L
    return M


ref = {"tag": TAG, "p12_version": PC["version"], "space": "UE component space, cm (Blender x, -y, z)", "clips": {}}
for clip in SAMPLE:
    d = json.load(open(os.path.join(PC["dirs"]["clips"], clip + ".json")))
    n = d["keys"]
    out = []
    for k in sorted({int(round(i * (n - 1) / 5)) for i in range(6)}):
        M = pose(d, k)
        parts = {}
        for pn, (g, a, c) in PARTS.items():
            w = ((c - PIV[g]) @ M[g][:3, :3].T + M[g][:3, 3]) * 100.0
            parts[pn] = [round(float(w[0]), 4), round(float(-w[1]), 4), round(float(w[2]), 4), a]
        out.append({"k": k, "t": round(k / 120.0, 6), "parts": parts})
    ref["clips"][clip] = out
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(ref, open(OUT, "w"))
print("CLIPCHECK_REF", OUT, {c: len(v) for c, v in ref["clips"].items()}, "parts", len(PARTS))
