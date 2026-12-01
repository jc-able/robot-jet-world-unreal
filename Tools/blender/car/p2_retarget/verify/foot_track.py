import numpy as np, json, math, os, sys
sys.argv = [sys.argv[0]]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wheel_check.py")).read().split("WH = {}")[0])
clip = os.environ.get("CLIP", "A_PunchCross_R"); s = os.environ.get("SIDE", "L")
C = json.load(open(f"{P2}/clips/{clip}.json")); nc = C["keys"]
Fv = GV[f"FOOT_{s}"]; lo = Fv[Fv[:, 2] < Fv[:, 2].min() + 0.02 / S]
d = np.load(f"{P2}/work/jet_{clip}.npz"); nj = len(d["t"])
prev = None
print("key  t     ikf_x   ikf_y   low_cm  step_cm  speed_mps")
for i in range(nc):
    fr = C["frames"][i]; M = fk(np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
    A = M[f"FOOT_{s}"]; P = (lo - PIV[f"FOOT_{s}"]) @ A[:3, :3].T + A[:3, 3]; c = P.mean(0)
    lowz = ((Fv - PIV[f"FOOT_{s}"]) @ A[:3, :3].T + A[:3, 3])[:, 2].min()
    st = 0.0 if prev is None else float(np.linalg.norm(c[:2] - prev[:2]))
    print(f"{i:3d} {i/120:.3f} {c[0]:7.3f} {c[1]:7.3f} {lowz*100:6.2f} {st*100:7.2f} {st*120:7.2f}")
    prev = c
