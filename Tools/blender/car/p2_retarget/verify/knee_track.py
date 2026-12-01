import numpy as np, json, math, os, sys
clip = os.environ.get("CLIP", "A_LandRoll"); s = os.environ.get("SIDE", "L"); i0, i1 = int(os.environ["I0"]), int(os.environ["I1"])
sys.argv = [sys.argv[0], "__none__"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_p2.py")).read().split("# ---------------------------------------------------------------- per clip")[0])
C = json.load(open(f"{P2}/clips/{clip}.json"))
prev = None; prevk = None
print("key  t     flex   swivel  offset_cm  knee_step_cm  ext")
L = (np.linalg.norm(PIV[f"SHIN_{s}"] - PIV[f"THIGH_{s}"]) + np.linalg.norm(PIV[f"FOOT_{s}"] - PIV[f"SHIN_{s}"])) * S
for i in range(i0, i1):
    fr = C["frames"][i]; M = fk(PIV, PAR, ORD, S, np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
    h, k, a = piv(M, f"THIGH_{s}"), piv(M, f"SHIN_{s}"), piv(M, f"FOOT_{s}")
    ax = (a - h) / np.linalg.norm(a - h); off = (k - h) - ax * np.dot(k - h, ax)
    fwd = rotn(M, "TORSO") @ np.array([0, -1.0, 0]); ref = fwd - ax * np.dot(fwd, ax)
    sw = math.degrees(math.atan2(np.dot(np.cross(ref, off), ax), np.dot(ref, off)))
    # knee position relative to the hip (root-relative, so includes body motion); also shin-local rotation step
    ks = 0.0 if prevk is None else np.linalg.norm((k - h) - prevk) * 100
    print(f"{i:3d} {i/120:.3f} {ang(k - h, a - k):6.1f} {sw:7.1f} {np.linalg.norm(off)*100:7.1f} {ks:7.2f} {np.linalg.norm(a-h)/L:.3f}")
    prevk = k - h
