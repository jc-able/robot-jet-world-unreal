import numpy as np, json, math, os, sys
clip = os.environ.get("CLIP", "A_PunchCross_R"); s = os.environ.get("SIDE", "L")
sys.argv = [sys.argv[0], "__none__"]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_p2.py")).read().split("# ---------------------------------------------------------------- per clip")[0]
exec(src)
d = np.load(f"{P2}/work/jet_{clip}.npz"); nj = len(d["t"])
Fv = JV[f"FOOT_{s}"]; lo = Fv[Fv[:, 2] < Fv[:, 2].min() + 0.02 / SJ]
side = json.load(open(f"{RJW}/SourceArt/character/{SRC[clip]}/{clip}.json"))
print("jet foot_flat", side["foot_flat"][s], "S_R", S_R)
prev = None
print("key  t_jet  t_car  x*sr   y*sr   low*sr_cm  step*sr_cm  speed_car_mps")
kk = None
for i in range(nj):
    M = fk(PIVJ, PARJ, ORD_J, SJ, d["wloc"][i], {g: d["q"][i, k] for k, g in enumerate(ORD_J)})
    A = M[f"FOOT_{s}"]; P = (lo - PIVJ[f"FOOT_{s}"]) @ A[:3, :3].T + A[:3, 3]; c = P.mean(0) * S_R
    lowz = ((Fv - PIVJ[f"FOOT_{s}"]) @ A[:3, :3].T + A[:3, 3])[:, 2].min() * S_R
    st = 0.0 if prev is None else float(np.linalg.norm(c[:2] - prev[:2]))
    print(f"{i:3d} {i/120:.3f} {i/120*0.76712:.3f} {c[0]:6.3f} {c[1]:7.3f} {lowz*100:6.2f} {st*100:7.2f} {st*120/0.76712:7.2f}")
    prev = c
