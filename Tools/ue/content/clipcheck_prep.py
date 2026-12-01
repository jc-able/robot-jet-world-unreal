"""Offline (system python + numpy): reference data for clipcheck_ue.py from char_export's verify npz ('int' = the exported
chain with the game fixes). For a few clips at their verify samples: each part's area centroid (= its bone head; rigid parts)
(the npz verts are cm relative to the carrier) in UE component axes (Blender x, -y, z), the stage visibility, and the visible-surface centroid.
-> _out/clipcheck_ref.json"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, collections, numpy as np
D = f"{RJ_ROOT}/SourceArt/character/verify/_data"
OUT = f"{RJ_ROOT}/Tools/ue/content/_out/clipcheck_ref.json"
faces = np.load(f"{D}/faces.npz")
ref = {}
for clip in ("A_Run", "A_FoldLevel_L", "A_UnfoldFall", "A_LandRoll"):
    z = np.load(f"{D}/{clip}.npz", allow_pickle=True)
    samples = []
    for j, k in enumerate(z["idx"]):
        vis = {kk.split("|")[2]: bool(z[kk]) for kk in z.files if kk.startswith(f"vis|{k}|")}
        parts, A, C = {}, 0.0, np.zeros(3)
        for kk in z.files:
            if not kk.startswith(f"int|{k}|"):
                continue
            name = kk.split("|", 2)[2]
            v = z[kk].astype(np.float64); f = faces[name]   # cm, relative to the carrier (Blender axes)
            tri = v[f]; a = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
            c = (a[:, None] * tri.mean(axis=1)).sum(0) / a.sum()
            rel = c
            parts[name] = [float(rel[0]), float(-rel[1]), float(rel[2]), float(a.sum())]
        samples.append({"t": float(z["t_clip"][j]), "k": int(k), "vis": vis, "parts": parts})
    ref[clip] = samples
json.dump(ref, open(OUT, "w"))
s = ref["A_Run"][0]
print(s["vis"], collections.Counter(n.split("_")[0] for n in s["parts"]))
