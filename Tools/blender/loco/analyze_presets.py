"""Tripo presets (work/presets.npz from extract_tripo.py) -> chain-frame tables per preset (numpy only):
  work/preset_<name>.json: fps, t, per-group world-delta quats + locals in OUR hierarchy (TORSO <- Pelvis) and with the
  chest split (CHEST <- Spine02; arms relative to the chest, as the film's _run_upper_gait used them), hip / TORSO-pivot
  translation (chain units), ankle + toe joint positions (contacts), pelvis / chest world Euler YXZ (deg).
Chain frame: robot 1.0 tall, soles z -0.5, front -Y, left +X, up +Z; metres = chain x 8.
Usage: /opt/homebrew/bin/python3 analyze_presets.py [<presets.npz> [--prefix v10_] [--bmap v25|v10] [--summary <out.json>]]
(default: work/presets.npz, v2.5 bone names, work/preset_<name>.json, work/preset_summary.json). P44: the v1.0 rig
(task 3493ffda) has its own bone names (BMAP_V10, filled from its GLB); its tables are written as preset_<prefix><name>.json."""
import sys
import json, math, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
RIGJ = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata/rig.json")
rig = json.load(open(RIGJ)); PIV = {g: np.array(v) for g, v in rig["pivots"].items()}; PAR = rig["parent"]
C = np.array([[0., 1., 0.], [-1., 0., 0.], [0., 0., 1.]])
to_p = lambda p: np.asarray(p, float) @ C.T - np.array([0, 0, 0.5])
to_R = lambda R: C @ R @ C.T


def mat2quat(R):
    R = np.asarray(R, float); sh = R.shape[:-2]; R = R.reshape(-1, 3, 3); q = np.empty((len(R), 4))
    for i, m in enumerate(R):
        t = np.trace(m)
        if t > 0:
            s = math.sqrt(t + 1) * 2; qq = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = math.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2]) * 2; qq = [(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
        elif m[1, 1] > m[2, 2]:
            s = math.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2]) * 2; qq = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s]
        else:
            s = math.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1]) * 2; qq = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s]
        qq = np.array(qq); q[i] = qq / np.linalg.norm(qq)
    q = q.reshape(*sh, 4)
    return q


def continuous(q):
    q = np.array(q, float)
    for i in range(1, len(q)):
        if np.dot(q[i], q[i - 1]) < 0:
            q[i] = -q[i]
    if q[0][0] < 0:
        q = -q
    return q


def eul_yxz(R):
    """R = Rz(yaw) Rx(pitch) Ry(roll) -> (yaw, pitch, roll) deg"""
    pitch = np.degrees(np.arcsin(np.clip(R[..., 2, 1], -1, 1)))
    roll = np.degrees(np.arctan2(-R[..., 2, 0], R[..., 2, 2]))
    yaw = np.degrees(np.arctan2(-R[..., 0, 1], R[..., 1, 1]))
    return yaw, pitch, roll


BMAP = {"TORSO": "Pelvis", "CHEST": "Spine02", "HEAD": "Head", "UPPERARM_L": "L_Upperarm", "FOREARM_L": "L_Forearm",
        "HAND_L": "L_Hand", "UPPERARM_R": "R_Upperarm", "FOREARM_R": "R_Forearm", "HAND_R": "R_Hand", "THIGH_L": "L_Thigh",
        "SHIN_L": "L_Calf", "FOOT_L": "L_Foot", "THIGH_R": "R_Thigh", "SHIN_R": "R_Calf", "FOOT_R": "R_Foot"}
BMAP_V25 = BMAP
BMAP_V10 = dict(BMAP_V25)                                       # P44 v1.0 rig 3493ffda: the same bone names (Root, no fingers)
ARGS = sys.argv[1:]
NPZ = ARGS[0] if ARGS and not ARGS[0].startswith("--") else os.path.join(HERE, "work/presets.npz")
_opt = lambda k, dflt: ARGS[ARGS.index(k) + 1] if k in ARGS else dflt
PREFIX = _opt("--prefix", ""); BM = _opt("--bmap", "v25"); SUMMARY = _opt("--summary", os.path.join(HERE, "work/preset_summary.json"))
OURS = {g: PAR[g] for g in PAR}                                  # our rig (no CHEST)
SPLIT = dict(OURS); SPLIT.update({"CHEST": "TORSO", "HEAD": "CHEST", "CANOPY": "CHEST", "WING_L": "CHEST", "WING_R": "CHEST",
                                   "UPPERARM_L": "CHEST", "UPPERARM_R": "CHEST"})
d = np.load(NPZ)
bones = [str(b) for b in d["bones"]]; bi = {b: i for i, b in enumerate(bones)}; rest = d["rest"]; FPS = float(d["fps"])
if BM == "v10":
    BMAP = BMAP_V10
HIPB = "Hip" if "Hip" in bi else BMAP.get("HIP", "Hip")
TOEB = BMAP.get("TOE", "{}ToeBase")
acts = [str(a) for a in d["actions"]]
summary = {}
for ai, name in enumerate(acts):
    P = d[f"A{ai}_pose"]; NF = len(P); t = np.arange(NF) / FPS
    G = {g: to_R(P[:, bi[b], :3, :3] @ np.linalg.inv(rest[bi[b], :3, :3])) for g, b in BMAP.items() if not g.startswith(("HIP", "TOE"))}
    for g in ("CANOPY", "WING_L", "WING_R"):
        G[g] = G["CHEST"].copy()
    out = {"preset": name, "fps": FPS, "n": NF, "duration": round((NF - 1) / FPS, 4), "world_quat": {}, "local_ours": {},
           "local_split": {}}
    for g, Rw in G.items():
        out["world_quat"][g] = np.round(continuous(mat2quat(Rw)), 6).tolist()
    Gn = dict(G); Gn_ours = dict(G)
    for g in ("CANOPY", "WING_L", "WING_R", "HEAD", "UPPERARM_L", "UPPERARM_R"):
        pass
    for hier, key in ((OURS, "local_ours"), (SPLIT, "local_split")):
        for g, p in hier.items():
            if g not in G:
                continue
            Wg = G[g]
            if g in ("CANOPY", "WING_L", "WING_R") and key == "local_ours":
                Wg = G["TORSO"]                                     # rigid on TORSO when there is no chest
            L = Wg if p is None else np.transpose(G[p] if not (key == "local_ours" and p in ("CANOPY",)) else G[p], (0, 2, 1)) @ Wg
            out[key][g] = np.round(continuous(mat2quat(L)), 6).tolist()
    hip = to_p(P[:, bi[HIPB], :3, 3])
    M0 = rest[bi[BMAP["TORSO"]]]
    piv = []
    for f in range(NF):
        Mt = P[f, bi[BMAP["TORSO"]]] @ np.linalg.inv(M0)
        p_tr = C.T @ (PIV["TORSO"] + np.array([0, 0, 0.5]))
        piv.append(to_p(Mt[:3, :3] @ p_tr + Mt[:3, 3]))
    piv = np.array(piv)
    out["hip_chain"] = np.round(hip, 5).tolist(); out["torso_pivot_chain"] = np.round(piv, 5).tolist()
    for s in "LR":
        out[f"ankle_{s}"] = np.round(to_p(P[:, bi[BMAP[f"FOOT_{s}"]], :3, 3]), 5).tolist()
        out[f"toe_{s}"] = np.round(to_p(P[:, bi[TOEB.format(s + "_") if "{}" in TOEB else BMAP[f"TOE_{s}"]], :3, 3]), 5).tolist()
    for g in ("TORSO", "CHEST", "HEAD"):
        y, p_, r = eul_yxz(G[g]); out[f"{g}_world_ypr_deg"] = {"yaw": np.round(y, 3).tolist(), "pitch": np.round(p_, 3).tolist(), "roll": np.round(r, 3).tolist()}
    json.dump(out, open(os.path.join(HERE, f"work/preset_{PREFIX}{name}.json"), "w"))
    # summary
    sm = {"n": NF, "dur_s": out["duration"]}
    for g in ("TORSO", "CHEST"):
        e = out[f"{g}_world_ypr_deg"]
        sm[g] = {k: [round(min(v), 1), round(max(v), 1)] for k, v in e.items()}
    sm["hip_m_min"] = np.round(hip.min(0) * 8, 2).tolist(); sm["hip_m_max"] = np.round(hip.max(0) * 8, 2).tolist()
    sm["hip_start_end_m"] = [np.round(hip[0] * 8, 2).tolist(), np.round(hip[-1] * 8, 2).tolist()]
    for s in "LR":
        a = np.array(out[f"ankle_{s}"]) * 8; to = np.array(out[f"toe_{s}"]) * 8
        sm[f"ankle_{s}_z_m"] = [round(a[:, 2].min() + 4, 2), round(a[:, 2].max() + 4, 2)]
        sm[f"toe_{s}_z_m"] = [round(to[:, 2].min() + 4, 2), round(to[:, 2].max() + 4, 2)]
    # loop seam: first vs last frame
    sm["seam_deg"] = {g: round(float(np.degrees(2 * np.arccos(min(1, abs(np.dot(out["world_quat"][g][0], out["world_quat"][g][-1])))))), 2)
                      for g in ("TORSO", "CHEST", "UPPERARM_L", "THIGH_L")}
    summary[name] = sm
json.dump(summary, open(SUMMARY, "w"), indent=1)
print(json.dumps(summary, indent=1))
