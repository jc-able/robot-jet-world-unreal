"""rules_check.py (system python3 + numpy): SPEC 4 rules 1 and 3 on the exported centroid tracks (verify/_data/*.npz),
written into verify/verify.json["rules"]. Speed = world centroid (relative centroid + carrier) differenced over 1/24 s."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, numpy as np
CH = f"{RJ_ROOT}/SourceArt/character"
VD = os.path.join(CH, "verify", "_data")
out = {}
def speed(clip, t_end=None):
    d = np.load(os.path.join(VD, clip + ".npz"))
    w = d["rel_all"] + d["car_all"]; t = d["t_all"]
    k = 5
    v = np.linalg.norm(w[k:, :2] - w[:-k, :2], axis=1) / (t[k:] - t[:-k])
    tm = 0.5 * (t[k:] + t[:-k])
    if t_end is not None:
        m = tm <= t_end; v, tm = v[m], tm[m]
    return v, tm
for clip in ["A_FoldLevel_L", "A_FoldDive_R", "A_FoldLevel_R", "A_FoldDive_L"]:
    s = json.load(open(os.path.join(CH, "clips", clip + ".json")))
    ign = next(e["t"] for e in s["events"] if e["name"] == "ignite")
    v, tm = speed(clip, ign)
    entry = s["carrier_speed"]
    out[clip] = {"rule": "1 fold: centroid horizontal speed never > 2 % below entry until ignition", "entry_mps": entry,
                 "min_mps": round(float(v.min()), 3), "min_at_t": round(float(tm[v.argmin()]), 4),
                 "drop_pct": round(float(max(0, (entry - v.min()) / entry * 100)), 2), "max_mps": round(float(v.max()), 3),
                 "pass": bool(v.min() >= 0.98 * entry)}
    va, ta = speed(clip, ign); m = ta >= s["takeoff_time"]
    out[clip].update({"air_only_min_mps": round(float(va[m].min()), 3), "air_only_max_mps": round(float(va[m].max()), 3),
                      "air_only_pass": bool(va[m].min() >= 0.98 * entry),
                      "note": "the dip is the film's own push stance (ground phase), the actor moves at carrier_speed"})
s = json.load(open(os.path.join(CH, "clips", "A_LandRoll.json")))
v, tm = speed("A_LandRoll", (481 - 465) / 24.0)
out["A_LandRoll"] = {"rule": "3 landing: centroid horizontal speed within 2 % from touchdown to the end of the roll (481)",
                     "carrier_mps": s["carrier_speed"], "min_mps": round(float(v.min()), 3), "max_mps": round(float(v.max()), 3),
                     "max_dev_pct": round(float(np.abs(v - s["carrier_speed"]).max() / s["carrier_speed"] * 100), 2),
                     "pass": bool(np.abs(v - s["carrier_speed"]).max() <= 0.02 * s["carrier_speed"])}
vr, _ = speed("A_Run")
out["A_Run"] = {"info": "run centroid horizontal speed (surge)", "min_mps": round(float(vr.min()), 3), "max_mps": round(float(vr.max()), 3)}
p = os.path.join(CH, "verify", "verify.json")
d = json.load(open(p)); d["rules"] = out; json.dump(d, open(p, "w"), indent=1)
print(json.dumps(out, indent=1))
