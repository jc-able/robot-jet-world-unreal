"""CAR COPY of clipcheck_prep.py (SPEC_LAMBO 2.12) for the C7 PROXY CAR. Offline (system python + numpy): reference data for
clipcheck_ue_car.py from the proxy export's verify npz ('int' = the exported clip). For A_CarPose and A_WheelSpinTest at
their 6 verify samples: each part's area centroid (= its bone head; rigid parts) in UE component axes (Blender x, -y, z), the
stage visibility, and (car addition) every wheel vertex in UE component axes, plus wheels_proxy.json (hub_cm, axle_ue,
radius) and proxy_sockets.json for the hub checks. Fix round: + A_WheelSteerTest and A_CarPoseOffsetY, and the steer rows
of src/rig_proxy.json (steer_test).
-> Tools/ue/content/_out/clipcheck_ref_car.json"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, collections
import numpy as np
P = f"{RJ_ROOT}/SourceArt/car/proxy"
D = f"{P}/verify/_data"
OUT = f"{RJ_ROOT}/Tools/ue/content/_out/clipcheck_ref_car.json"
CLIPS = ("A_CarPose", "A_WheelSpinTest", "A_WheelSteerTest", "A_CarPoseOffsetY")     # fix round: + steer test, centroid-Y
faces = np.load(f"{D}/faces.npz")
wheels = json.load(open(f"{P}/wheels_proxy.json"))
socks = json.load(open(f"{P}/proxy_sockets.json"))
wparts = {p: g for g, w in wheels["wheels"].items() for p in w["parts"]}
ue = lambda a: np.stack([a[..., 0], -a[..., 1], a[..., 2]], -1)
ref = {"clips": {}, "wheels": wheels["wheels"], "sockets": socks["sockets"],
       "steer_test": json.load(open(f"{P}/src/rig_proxy.json"))["steer_test"]}
for clip in CLIPS:
    z = np.load(f"{D}/{clip}.npz", allow_pickle=True)
    samples = []
    for j, k in enumerate(z["idx"]):
        vis = {kk.split("|")[2]: bool(z[kk]) for kk in z.files if kk.startswith(f"vis|{k}|")}
        parts, wv = {}, {}
        for kk in z.files:
            if not kk.startswith(f"int|{k}|"):
                continue
            name = kk.split("|", 2)[2]
            v = z[kk].astype(np.float64); f = faces[name]
            tri = v[f]; a = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
            c = (a[:, None] * tri.mean(axis=1)).sum(0) / a.sum()
            parts[name] = [float(c[0]), float(-c[1]), float(c[2]), float(a.sum())]
            if name in wparts:
                wv[name] = ue(v).round(5).tolist()
        samples.append({"t": float(z["t_clip"][j]), "k": int(k), "vis": vis, "parts": parts, "wheel_verts": wv})
    ref["clips"][clip] = samples
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(ref, open(OUT, "w"))
s = ref["clips"]["A_CarPose"][0]
print(s["vis"], collections.Counter(n.split("_")[0] for n in s["parts"]), {n: len(v) for n, v in s["wheel_verts"].items()})
