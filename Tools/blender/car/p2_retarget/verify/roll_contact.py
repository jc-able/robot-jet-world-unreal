import numpy as np, json, math, os, sys
clip = os.environ.get("CLIP", "A_LandRoll")
sys.argv = [sys.argv[0], "__none__"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_p2.py")).read().split("# ---------------------------------------------------------------- per clip")[0])
C = json.load(open(f"{P2}/clips/{clip}.json")); nc = C["keys"]; lift = C["lift_cm"]; drop = C["reach_drop_cm"]
d = np.load(f"{P2}/work/jet_{clip}.npz"); nj = len(d["t"])
print("key t_car  car_min_cm (group)          jet_min*sr_cm (group)      diff  lift  drop")
rows = []
for i in range(int(os.environ.get("I0", 0)), int(os.environ.get("I1", nc)), int(os.environ.get("STEP", 4))):
    fr = C["frames"][i]; M = fk(PIV, PAR, ORD, S, np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
    zc = {g: pts(M, PIV, g, GV[g])[:, 2].min() for g in ORD}; gc = min(zc, key=zc.get)
    x = i / (nc - 1) * (nj - 1); j = int(round(x))
    MJ = fk(PIVJ, PARJ, ORD_J, SJ, d["wloc"][j], {g: d["q"][j, k] for k, g in enumerate(ORD_J)})
    zj = {g: pts(MJ, PIVJ, g, JV[g])[:, 2].min() for g in ORD_J}; gj = min(zj, key=zj.get)
    print(f"{i:3d} {i/120:.3f} {zc[gc]*100:7.1f} {gc:12s}  {zj[gj]*S_R*100:7.1f} {gj:12s} {(zc[gc]-zj[gj]*S_R)*100:6.1f} {lift[i]:5.1f} {drop[i]:5.1f}")
