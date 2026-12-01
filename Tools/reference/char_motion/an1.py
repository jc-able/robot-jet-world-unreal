"""analysis 1: body track vs recomputed centroid, root attitude, torso attitude, centroid speed per frame"""
import json, math, sys
import numpy as np

r = json.load(open(sys.argv[1]))
F = r["frames"]
fr = sorted(int(k) for k in F)


def M(lst):
    return np.array(lst).reshape(4, 4)


def ypr_from_R(R):
    """inverse of R = Rz(yaw) Rx(pitch) Ry(roll) (Blender YXZ); returns degrees (pitch, roll, yaw)"""
    # R = Rz Rx Ry. R[2,1] = sin(pitch)
    p = math.asin(max(-1, min(1, R[2, 1])))
    if abs(math.cos(p)) > 1e-6:
        roll = math.atan2(-R[2, 0], R[2, 2])
        yaw = math.atan2(-R[0, 1], R[1, 1])
    else:
        roll = 0.0; yaw = math.atan2(R[1, 0], R[0, 0])
    return math.degrees(p), math.degrees(roll), math.degrees(yaw)


def norm_R(Mx):
    R = Mx[:3, :3].copy()
    for i in range(3):
        R[:, i] /= np.linalg.norm(R[:, i])
    return R


rows = []
dmax = (0, None)
for f in fr:
    d = F[str(f)]
    c = np.array(d["centroid"]) if d["centroid"] else None
    b = np.array(d["body_ref"])
    dd = float(np.linalg.norm(c - b)) if c is not None else None
    if dd is not None and dd > dmax[0]:
        dmax = (dd, f)
    W = M(d["world_mw"])
    T = M(d["g"]["RIG_TORSO"]["mw"])
    tp, tr, ty = ypr_from_R(norm_R(T))
    rows.append((f, d["world_loc"], d["world_eul_deg"], (tp, tr, ty), b, c, dd, d["vis"], d["zmin"], d["feet_zmin"]))
print("body_ref vs recomputed centroid: max |diff| %.3f m at frame %s" % dmax)
diffs = [x[6] for x in rows if x[6] is not None]
print("mean diff %.4f m, frames > 0.05 m: %s" % (np.mean(diffs), [x[0] for x in rows if x[6] and x[6] > 0.05][:40]))
# centroid velocity (body_ref) per frame
B = np.array([x[4] for x in rows])
V = np.diff(B, axis=0) * 24.0
print("\nframe | world loc | world eul(p,r,y) deg | torso world (p,r,y) | body | vy vz (body, m/s) | vis | zmin")
for i, x in enumerate(rows):
    f = x[0]
    v = V[i - 1] if i > 0 else [0, 0, 0]
    show = (f <= 4 or f % 6 == 0 or 60 <= f <= 100 or 440 <= f <= 545 or f >= 618)
    if show:
        vis = "".join(f"{s}" if n else "" for s, n in x[7].items() if n)
        vs = ",".join(s for s, n in x[7].items() if n)
        print(f"{f:4d} | {x[1][0]:7.2f} {x[1][1]:9.2f} {x[1][2]:7.2f} | {x[2][0]:7.2f} {x[2][1]:7.2f} {x[2][2]:6.2f} | "
              f"{x[3][0]:7.2f} {x[3][1]:7.2f} {x[3][2]:7.2f} | {x[4][0]:6.2f} {x[4][1]:9.2f} {x[4][2]:7.2f} | {-v[1]:6.2f} {v[2]:6.2f} | {vs:12s} | {x[8][0]:7.2f} {x[8][1][1] if x[8][1] else ''}")
