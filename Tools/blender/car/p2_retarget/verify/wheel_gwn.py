import numpy as np, json, math, os, sys
clips = sys.argv[1:]
sys.argv = [sys.argv[0], "__none__"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_p2.py")).read().split("# ---------------------------------------------------------------- per clip")[0])
out = {}
for clip in clips:
    C = json.load(open(f"{P2}/clips/{clip}.json")); nc = C["keys"]; r = {}
    for s in "LR":
        for a_, b_ in ((f"FWHEEL_{s}", f"UPPERARM_{s}"), (f"UPPERARM_{s}", f"FWHEEL_{s}")):
            best, bt, bn = 0.0, None, 0
            for i in range(0, nc, 2 if nc < 300 else 8):
                fr = C["frames"][i]; M = fk(PIV, PAR, ORD, S, np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORD)})
                dcm, n_ = pen_pair(M, a_, b_)
                if dcm > best: best, bt, bn = dcm, round(i / 120, 4), n_
            r[f"{b_} in {a_}"] = {"deep_cm": round(best, 2), "t": bt, "n": bn}
    out[clip] = r; print(clip, json.dumps(r), flush=True)
json.dump(out, open(os.path.join(OUT, "wheel_gwn_" + "_".join(clips) + ".json"), "w"), indent=1)
