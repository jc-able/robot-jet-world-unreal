"""sdf_build.py (lambo_p12) - signed-distance grids of the car robot's upper-body groups in their REST (chain) frame, used only
by the pod / arm clearance SOLVER in retarget_groups.py (the reported numbers always come from selfx_check.py's exact test).

Sign = generalized winding number on the group's triangles (tris_43 + membership snapshot; |w| > 0.5 inside, robust on the open
Tripo shells, as P2's selfx_check); distance = BVHTree.find_nearest. Grid step 1.5 cm (pods, arms, head) / 2.5 cm (TORSO, HOOD,
ROOF), margin 8 cm. Writes OUT/work/sdf.npz: for each group g: g__o (origin, chain units), g__h (step), g__d (unsigned
distance, metres), g__w (|winding number|); a point is inside where the interpolated |w| > 0.5.
  memgate.py run --need 4 -- Blender -b --factory-startup --python sdf_build.py
"""
import bpy, sys, os, json, time
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p12cfg

CFG = p12cfg.load(); SN = CFG["snap"]; CC = p12cfg.car_cfg(CFG); S = CC["H"]
T = np.load(SN["tris_43"]); MEM = json.load(open(SN["membership"]))
gof = {p: g for g, ps in MEM.items() for p in ps}
fg = np.array([gof[str(T["part_names"][i])] for i in T["face_part"]])
GROUPS = {g: 0.015 for g in ("SHOULDER_L", "SHOULDER_R", "FWHEEL_L", "FWHEEL_R", "UPPERARM_L", "UPPERARM_R", "FOREARM_L",
                             "FOREARM_R", "HAND_L", "HAND_R", "HEAD")}
GROUPS.update({g: 0.025 for g in ("TORSO", "HOOD", "ROOF")})
MARGIN = 0.08


def gwn(A, B, C, P):
    out = np.zeros(len(P), np.float32)
    for i0 in range(0, len(P), 192):
        p = P[i0:i0 + 192][:, None, :]
        a, b, c = A[None] - p, B[None] - p, C[None] - p
        la, lb, lc = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2), np.linalg.norm(c, axis=2)
        num = np.einsum("ijk,ijk->ij", a, np.cross(b, c))
        den = la * lb * lc + np.einsum("ijk,ijk->ij", a, b) * lc + np.einsum("ijk,ijk->ij", b, c) * la + np.einsum("ijk,ijk->ij", c, a) * lb
        out[i0:i0 + 192] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


res = {}; rep = {}
for g, hm in GROUPS.items():
    t0 = time.time()
    F = T["F"][fg == g]; V = T["V"].astype(np.float64)
    vi, inv = np.unique(F.ravel(), return_inverse=True); Vg = V[vi]; Fg = inv.reshape(-1, 3)
    bvh = BVHTree.FromPolygons([tuple(v) for v in Vg.tolist()], [tuple(f) for f in Fg.tolist()])
    h = hm / S; m = MARGIN / S
    lo = Vg.min(0) - m; hi = Vg.max(0) + m
    dims = np.ceil((hi - lo) / h).astype(int) + 1
    ax = [lo[i] + h * np.arange(dims[i]) for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    d = np.empty(len(G), np.float32)
    for i, p in enumerate(G.tolist()):
        d[i] = bvh.find_nearest(Vector(p))[3]
    A, B, Cc = (Vg[Fg[:, k]].astype(np.float32) for k in range(3))
    w = gwn(A, B, Cc, G.astype(np.float32))
    d = d * S
    # the UNSIGNED distance and the winding number are stored (and interpolated) separately: a signed grid mixes +d / -d
    # where the open Tripo shells give |w| near 0.5 inside, and read ~0 for a vertex 7 cm deep (found on A_Walk)
    res[g + "__o"] = lo; res[g + "__h"] = np.array(h); res[g + "__d"] = d.reshape(tuple(dims)).astype(np.float32)
    res[g + "__w"] = np.abs(w).reshape(tuple(dims)).astype(np.float32)
    d = np.where(np.abs(w) > 0.5, -d, d)
    rep[g] = {"dims": dims.tolist(), "h_cm": hm * 100, "tris": len(Fg), "inside_cells": int((d < 0).sum()), "s": round(time.time() - t0, 1)}
    print("SDF", g, json.dumps(rep[g]), flush=True)
np.savez_compressed(os.path.join(CFG["dirs"]["work"], "sdf.npz"), **res)
json.dump(rep, open(os.path.join(CFG["dirs"]["work"], "sdf_report.json"), "w"), indent=1)
print("SDF_DONE")
