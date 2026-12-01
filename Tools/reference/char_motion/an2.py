"""analysis 2: run-loop search. Pose = every group's matrix relative to RIG_WORLD (metres); compares frame a with frame b."""
import json, math, sys
import numpy as np

r = json.load(open(sys.argv[1]))
F = r["frames"]
G = [g for g in F["1"]["g"]]


def M(lst):
    return np.array(lst).reshape(4, 4)


def rel_pose(f):
    W = M(F[str(f)]["world_mw"])
    Wi = np.linalg.inv(W)
    out = {}
    for g in G:
        Mg = Wi @ M(F[str(f)]["g"][g]["mw"])          # chain units, in RIG_WORLD's frame
        out[g] = Mg
    return out


def ang(Ra, Rb):
    R = Ra[:3, :3].T @ Rb[:3, :3]
    c = max(-1.0, min(1.0, (np.trace(R) - 1) / 2))
    return math.degrees(math.acos(c))


# a probe point cloud per group: the group origin plus 6 points 0.1 chain (0.8 m) out along each local axis
OFF = [np.array(v) for v in ([0, 0, 0], [0.1, 0, 0], [-0.1, 0, 0], [0, 0.1, 0], [0, -0.1, 0], [0, 0, 0.1], [0, 0, -0.1])]


def compare(a, b, dy_expect=None):
    Pa, Pb = rel_pose(a), rel_pose(b)
    worst_ang = (0, None); worst_pos = (0, None)
    for g in G:
        an = ang(Pa[g], Pb[g])
        if an > worst_ang[0]:
            worst_ang = (an, g)
        for o in OFF:
            pa = (Pa[g] @ np.append(o, 1))[:3]; pb = (Pb[g] @ np.append(o, 1))[:3]
            d = np.linalg.norm(pa - pb) * 8.0
            if d > worst_pos[0]:
                worst_pos = (d, g)
    wa, wb = np.array(F[str(a)]["world_loc"]), np.array(F[str(b)]["world_loc"])
    ea, eb = np.array(F[str(a)]["world_eul_deg"]), np.array(F[str(b)]["world_eul_deg"])
    ba, bb = np.array(F[str(a)]["body_ref"]), np.array(F[str(b)]["body_ref"])
    return dict(a=a, b=b, ang=round(worst_ang[0], 3), ang_g=worst_ang[1], pos_m=round(worst_pos[0], 4), pos_g=worst_pos[1],
                world_d=[round(float(c), 4) for c in (wb - wa)], eul_d=[round(float(c), 3) for c in (eb - ea)],
                body_d=[round(float(c), 4) for c in (bb - ba)])


mode = sys.argv[2] if len(sys.argv) > 2 else "roof"
if mode == "roof":
    print("ROOF: frame a vs a+24 (one cycle = two steps)")
    for a in range(1, 39):
        c = compare(a, a + 24)
        print(c)
    print("ROOF: a vs a+12 (one step; mirror not compared, just to see it is NOT a loop)")
    for a in (3, 15, 27):
        print(compare(a, a + 12))
elif mode == "street":
    print("STREET vs ROOF at the same phase (R touchdown street 512 ~ roof 15/39; L touchdown street 524 ~ roof 27/51)")
    for k in range(0, 13):
        print(compare(15 + k, 512 + k), "| vs 39+k:", compare(39 + k, 512 + k)["ang"])
    print("STREET a vs a+24 inside the street run (not steady: get-up)")
    for a in (482, 488, 490, 494, 500):
        if a + 24 <= 530:
            print(compare(a, a + 24))
    print("STREET: 500 (L td) vs 524 (L td)", compare(500, 524))
elif mode == "pair":
    print(compare(int(sys.argv[3]), int(sys.argv[4])))
