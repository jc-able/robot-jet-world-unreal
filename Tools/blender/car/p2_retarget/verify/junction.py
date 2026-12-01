import numpy as np, json, math, os, sys
sys.argv = [sys.argv[0], "__none__"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_p2.py")).read().split("# ---------------------------------------------------------------- per clip")[0])
def allv(clip, i):
    C = json.load(open(f"{P2}/clips/{clip}.json")); i = i % C["keys"]; fr = C["frames"][i]
    M = fk(PIV, PAR, ORD, S, np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
    return np.concatenate([pts(M, PIV, g, GV[g]) for g in ORD])
a = allv("A_LandRoll", -1); b = allv("A_Run", 0)
d = np.linalg.norm(a - b, axis=1); print("LandRoll end -> Run start: max", round(float(d.max()) * 100, 3), "cm, mean", round(float(d.mean()) * 100, 3))
# velocity continuity across the junction: per-key vertex step at the end of LandRoll vs the start of Run
a2 = allv("A_LandRoll", -2); b1 = allv("A_Run", 1)
print("step last LandRoll key (max cm)", round(float(np.linalg.norm(a - a2, axis=1).max()) * 100, 2), " step first Run key", round(float(np.linalg.norm(b1 - b, axis=1).max()) * 100, 2))
