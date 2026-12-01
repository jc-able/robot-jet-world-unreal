import numpy as np, json, math, os, sys
sys.argv = [sys.argv[0]]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wheel_check.py")).read().split("WH = {}")[0])
for clip in ("A_Walk", "A_Run", "A_LandRoll"):
    C = json.load(open(f"{P2}/clips/{clip}.json")); nc = C["keys"]; drop = np.array(C["reach_drop_cm"])
    out = {}
    for s in "LR":
        L1 = np.linalg.norm(PIV[f"SHIN_{s}"] - PIV[f"THIGH_{s}"]) * S; L2 = np.linalg.norm(PIV[f"FOOT_{s}"] - PIV[f"SHIN_{s}"]) * S
        ext, flex = [], []
        for i in range(nc):
            fr = C["frames"][i]; M = fk(np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
            h, k_, a = M[f"THIGH_{s}"][:3, 3], M[f"SHIN_{s}"][:3, 3], M[f"FOOT_{s}"][:3, 3]
            ext.append(np.linalg.norm(a - h) / (L1 + L2))
            u, v = k_ - h, a - k_; flex.append(math.degrees(math.acos(np.dot(u, v) / np.linalg.norm(u) / np.linalg.norm(v))))
        ext = np.array(ext); flex = np.array(flex)
        im = int(np.argmax(drop))
        out[s] = {"ext_max": round(float(ext.max()), 4), "flex_min_deg": round(float(flex.min()), 1), "at_max_drop_key": im, "drop_cm": drop[im],
                  "ext_at_max_drop": round(float(ext[im]), 4), "flex_at_max_drop": round(float(flex[im]), 1),
                  "slack_cm_at_max_drop": round(float((1 - ext[im]) * (L1 + L2) * 100), 1)}
    print(clip, json.dumps(out))
