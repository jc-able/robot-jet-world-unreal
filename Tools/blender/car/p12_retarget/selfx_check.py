#!/usr/bin/env python3
"""selfx_check.py (lambo_p12; copied from p2_retarget, config-driven, + the pod-hinge pairs and the SHOULDER translation keys)
The 2.9 self-intersection row measured on EVERY key, ALL vertices, BOTH directions,
for every group pair the arms can reach (p2_review.json problem 2: the first pass only measured the fender shell).

Pairs: SHOULDER (pod shell) vs UPPERARM / FOREARM / HEAD / HOOD; FWHEEL (the pod's front wheel, parented to SHOULDER) vs
UPPERARM / FOREARM / HAND; HOOD (the chest) vs UPPERARM / FOREARM / HAND; TORSO vs UPPERARM / FOREARM / HAND; ROOF (the back)
vs UPPERARM / FOREARM; RWHEEL_L vs RWHEEL_R (calf wheels). Same side for the arm pairs.
Method: generalized winding number on the group's chain triangles (tris_43 + membership; robust on the open Tripo shells,
|w| > 0.5 = inside); depth = distance of an inside vertex to the other group's surface (exact point-triangle distance);
NEW = the vertex is outside that group at rest (rest overlaps are the model's own and are not counted). An AABB cull in the
target group's rest frame skips vertices that cannot be inside. Pure numpy, own FK (no Blender).
Writes SourceArt/car/p2_retarget/checks/<clip>_selfx.json.   Usage: selfx_check.py [A_Idle ...] [--step N]
"""
import numpy as np, json, os, sys, time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p12cfg
CFG = p12cfg.load(); SN = CFG["snap"]; CC_ = p12cfg.car_cfg(CFG)
OUTC, OUTK = CFG["dirs"]["clips"], CFG["dirs"]["checks"]
args = sys.argv[1:]
TAG = os.environ.get("P12_TAG", "")
STEP = int(args[args.index("--step") + 1]) if "--step" in args else 1
CLIPS = [a for a in args if a.startswith("A_")] or list(p12cfg.jet_clips(CFG))
LIMIT_CM = 3.0


def qmat(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


ORD = CC_["order"]; S = CC_["H"]
PIV = {g: np.array(v, float) for g, v in CC_["pivots"].items()}; PAR = CC_["parent"]
T43 = np.load(SN["tris_43"]); MEM = json.load(open(SN["membership"]))
gof = {p: g for g, ps in MEM.items() for p in ps}
fgrp = np.array([gof[str(T43["part_names"][i])] for i in T43["face_part"]])
GV, GT, BB = {}, {}, {}
for g in ORD:
    F = T43["F"][fgrp == g]
    GV[g] = T43["V"][np.unique(F.ravel())]
    GT[g] = (T43["V"][F[:, 0]], T43["V"][F[:, 1]], T43["V"][F[:, 2]])
    BB[g] = (GV[g].min(0), GV[g].max(0))

PAIRS = []
for s in "LR":
    PAIRS += [(f"SHOULDER_{s}", f"UPPERARM_{s}"), (f"SHOULDER_{s}", f"FOREARM_{s}"), (f"SHOULDER_{s}", "HEAD"),
              (f"SHOULDER_{s}", "HOOD"),
              (f"FWHEEL_{s}", f"UPPERARM_{s}"), (f"FWHEEL_{s}", f"FOREARM_{s}"), (f"FWHEEL_{s}", f"HAND_{s}"),
              ("HOOD", f"UPPERARM_{s}"), ("HOOD", f"FOREARM_{s}"), ("HOOD", f"HAND_{s}"),
              ("TORSO", f"UPPERARM_{s}"), ("TORSO", f"FOREARM_{s}"), ("TORSO", f"HAND_{s}"),
              ("ROOF", f"UPPERARM_{s}"), ("ROOF", f"FOREARM_{s}"), ("ROOF", f"HAND_{s}"),
              # P12: the hinged pod (and its wheel) against the head, chest, back and body
              (f"FWHEEL_{s}", "HEAD"), (f"FWHEEL_{s}", "HOOD"), (f"SHOULDER_{s}", "ROOF"), (f"FWHEEL_{s}", "ROOF"),
              (f"SHOULDER_{s}", "TORSO"), (f"FWHEEL_{s}", "TORSO")]
PAIRS += [("RWHEEL_L", "RWHEEL_R")]


def gwn(tri, P):
    A, B, C = tri; out = np.zeros(len(P))
    for i0 in range(0, len(P), 48):
        p = P[i0:i0 + 48][:, None, :]
        a, b, c = A[None] - p, B[None] - p, C[None] - p
        la, lb, lc = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2), np.linalg.norm(c, axis=2)
        num = np.einsum("ijk,ijk->ij", a, np.cross(b, c))
        den = la * lb * lc + np.einsum("ijk,ijk->ij", a, b) * lc + np.einsum("ijk,ijk->ij", b, c) * la + np.einsum("ijk,ijk->ij", c, a) * lb
        out[i0:i0 + 48] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


def pt_tri_dist(p, tri):
    A, B, C = tri
    ab, ac, ap = B - A, C - A, p - A
    d1 = np.einsum("ij,ij->i", ab, ap); d2 = np.einsum("ij,ij->i", ac, ap)
    bp = p - B; d3 = np.einsum("ij,ij->i", ab, bp); d4 = np.einsum("ij,ij->i", ac, bp)
    cp = p - C; d5 = np.einsum("ij,ij->i", ab, cp); d6 = np.einsum("ij,ij->i", ac, cp)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-18, 1e-18, den)
    v = vb / den; w = vc / den
    Q = A + ab * v[:, None] + ac * w[:, None]
    m = (d1 <= 0) & (d2 <= 0); Q[m] = A[m]
    m = (d3 >= 0) & (d4 <= d3); Q[m] = B[m]
    m = (d6 >= 0) & (d5 <= d6); Q[m] = C[m]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    t = d1 / np.where(np.abs(d1 - d3) < 1e-18, 1e-18, d1 - d3); Q[m] = (A + ab * t[:, None])[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    t = d2 / np.where(np.abs(d2 - d6) < 1e-18, 1e-18, d2 - d6); Q[m] = (A + ac * t[:, None])[m]
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    t = (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-18, 1e-18, (d4 - d3) + (d5 - d6))
    Q[m] = (B + (C - B) * t[:, None])[m]
    return float(np.linalg.norm(Q - p, axis=1).min())


def fk(wloc, qd, tl=None):
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = wloc
    for g in ORD:
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qmat(qd[g]); L[:3, 3] = PIV[g] - (PIV[p] if p else 0.0)
        if tl and g in tl:
            L[:3, 3] += tl[g]
        M[g] = (root if p is None else M[p]) @ L
    return M


def into(M, a, b, V):
    """b's rest vertices -> a's rest (chain) frame"""
    T = np.linalg.inv(M[a]) @ M[b]
    return (V - PIV[b]) @ T[:3, :3].T + T[:3, 3] + PIV[a]


def inside(a, P):
    lo, hi = BB[a]
    cand = np.all((P >= lo) & (P <= hi), axis=1)
    ins = np.zeros(len(P), bool)
    if cand.any():
        ins[cand] = np.abs(gwn(GT[a], P[cand])) > 0.5
    return ins


MREST = fk(np.zeros(3), {g: np.array([1.0, 0, 0, 0]) for g in ORD})
REST_IN = {}
# P12: a vertex counts as "inside at rest" (so its later depth is not NEW) only if it is deeper than REST_EPS_CM at rest.
# The Tripo parts share contact vertices lying exactly ON the other part's surface (depth 0.000 cm): the winding number there
# is numerically arbitrary (P2's flag), and such a contact vertex that later sinks 7 cm in is a real new intersection.
REST_EPS_CM = 0.5
REST_INFO = {}
for a, b in PAIRS:
    for x, y in ((a, b), (b, a)):
        Pr = into(MREST, x, y, GV[y]); ins = inside(x, Pr)
        dep = np.array([pt_tri_dist(Pr[j], GT[x]) * S * 100 if ins[j] else 0.0 for j in range(len(Pr))])
        REST_IN[(x, y)] = ins & (dep > REST_EPS_CM)
        REST_INFO[f"{y} in {x}"] = [int(ins.sum()), int(REST_IN[(x, y)].sum())]


def depth(M, x, y):
    """deepest NEW vertex of y inside x (cm) and how many"""
    P = into(M, x, y, GV[y])
    ins = inside(x, P) & ~REST_IN[(x, y)]
    if not ins.any():
        return 0.0, 0
    return max(pt_tri_dist(p, GT[x]) for p in P[ins]) * S * 100, int(ins.sum())


for clip in CLIPS:
    t0 = time.time()
    C = json.load(open(f"{OUTC}/{clip}{TAG}.json")); nc = C["keys"]
    assert C["order"] == ORD
    LO = {g: np.array(v) for g, v in (C.get("loc_offsets_chain") or {}).items()}
    res = {f"{a}|{b}": {"deep_new_cm": 0.0, "t": None, "dir": None, "n_verts": 0, "keys_over_3cm": 0} for a, b in PAIRS}
    keys = list(range(0, nc, STEP))
    for i in keys:
        fr = C["frames"][i]
        M = fk(np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)}, {g: v[i] for g, v in LO.items()})
        for a, b in PAIRS:
            r = res[f"{a}|{b}"]; worst = 0.0
            for x, y in ((a, b), (b, a)):
                dcm, n_ = depth(M, x, y)
                worst = max(worst, dcm)
                if dcm > r["deep_new_cm"]:
                    r.update(deep_new_cm=round(dcm, 2), t=round(i / 120, 4), dir=f"{y} in {x}", n_verts=n_)
            if worst > LIMIT_CM:
                r["keys_over_3cm"] += 1
    out = {"clip": clip, "keys": nc, "keys_measured": len(keys), "step": STEP, "limit_cm": LIMIT_CM,
           "method": "winding number, all vertices, both directions, NEW only (outside at rest), depth = distance to surface",
           "pairs": res, "worst": max(res.items(), key=lambda kv: kv[1]["deep_new_cm"])[0],
           "pairs_over_limit": sorted([k for k, v in res.items() if v["deep_new_cm"] > LIMIT_CM]),
           "seconds": round(time.time() - t0, 1)}
    out["version"] = CFG["version"]; out["tag"] = TAG; out["rest_eps_cm"] = REST_EPS_CM
    out["rest_inside_counts_gwn_vs_deeper_than_eps"] = {k: v for k, v in REST_INFO.items() if v[0]}
    json.dump(out, open(f"{OUTK}/{clip}{TAG}_selfx.json", "w"), indent=1)
    print("SELFX", clip, out["seconds"], "s", json.dumps({k: v["deep_new_cm"] for k, v in res.items() if v["deep_new_cm"] > 0}), flush=True)
print("SELFX_DONE")
