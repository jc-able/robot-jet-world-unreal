#!/usr/bin/env python3
"""p2 verifier (Opus): independent re-measure of SPEC_LAMBO 2.9 on the builder's car clips.
Pure numpy, own FK, own geometry (chain_copy tris_43 + membership, not the builder's rest.npz), own winding-number test.
The jet side uses the builder's validated extracts (work/jet_<clip>.npz) and the jet film fitdata tris.
Writes verify/verify_<clip>.json and prints a summary.  Usage: python3 verify_p2.py A_Run A_PunchCross_R ...
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import numpy as np, json, math, os, sys

RJW = f"{RJ_ROOT}"
P2 = f"{RJW}/SourceArt/car/p2_retarget"; CC = f"{P2}/chain_copy"
OUT = f"{RJW}/Tools/blender/car/p2_retarget/verify"
JETFIT = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata")
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
CLIPS = sys.argv[1:] or ["A_Run", "A_PunchCross_R"]
FPS = 120


def qmat(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def slerp(a, b, u):
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = float(np.dot(a, b))
    if d < 0: b = -b; d = -d
    if d > 0.9995:
        r = a + u * (b - a); return r / np.linalg.norm(r)
    th = math.acos(d); return (math.sin((1 - u) * th) * a + math.sin(u * th) * b) / math.sin(th)


def ang(u, v):
    u = u / np.linalg.norm(u); v = v / np.linalg.norm(v)
    return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(u, v))))))


def rotang(Ra, Rb):
    c = (np.trace(Ra.T @ Rb) - 1) / 2
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


# ---------------------------------------------------------------- car rig + geometry (independent of rest.npz)
CR = json.load(open(f"{CC}/blockout/chain/fitdata/rig.json"))
CFG = json.load(open(f"{CC}/configs/car.json"))
ORD = CFG["groups"]["order"]; S = float(CFG["car"]["H_m"])
PIV = {g: np.array(v, float) for g, v in CR["pivots"].items()}; PAR = CR["parent"]
T43 = np.load(f"{CC}/blockout/chain/fitdata/tris_43.npz")
MEM = json.load(open(f"{CC}/blockout/robot_part_membership.json"))
gof = {p: g for g, ps in MEM.items() for p in ps}
fgrp = np.array([gof[str(T43["part_names"][i])] for i in T43["face_part"]])
GV, GT = {}, {}
for g in ORD:
    F = T43["F"][fgrp == g]
    vi = np.unique(F.ravel()); GV[g] = T43["V"][vi]
    GT[g] = (T43["V"][F[:, 0]], T43["V"][F[:, 1]], T43["V"][F[:, 2]])

# ---------------------------------------------------------------- jet rig + geometry
JR = json.load(open(f"{JETFIT}/rig.json"))
ORD_J = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R",
         "HAND_R", "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
PIVJ = {g: np.array(v, float) for g, v in JR["pivots"].items()}; PARJ = JR["parent"]
JT = np.load(f"{JETFIT}/tris_43.npz")
jgof = {p: g for g, ps in JR["groups"].items() for p in ps}
jfg = np.array([jgof.get(str(JT["part_names"][i]), "?") for i in JT["face_part"]])
JV = {g: JT["V"][np.unique(JT["F"][jfg == g].ravel())] for g in ORD_J}
SJ = 8.0


def fk(PIVx, PARx, ORDx, Sx, wloc, qd):
    M = {}
    root = np.eye(4); root[:3, :3] *= Sx; root[:3, 3] = wloc
    for g in ORDx:
        p = PARx[g]
        L = np.eye(4); L[:3, :3] = qmat(qd[g]); L[:3, 3] = PIVx[g] - (PIVx[p] if p else 0.0)
        M[g] = (root if p is None else M[p]) @ L
    return M


def pts(M, PIVx, g, V):
    A = M[g]; return (V - PIVx[g]) @ A[:3, :3].T + A[:3, 3]


def piv(M, g):
    return M[g][:3, 3].copy()


def rotn(M, g):
    R = M[g][:3, :3]; return R / np.cbrt(np.linalg.det(R))


# ---------------------------------------------------------------- global: hips per side, s_r
def hips():
    out = {}
    for nm, P, V, Sx in (("car", PIV, GV, S), ("jet", PIVJ, JV, SJ)):
        for s in "LR":
            sole = float(V[f"FOOT_{s}"][:, 2].min())
            out[f"{nm}_hip_{s}_m"] = (P[f"THIGH_{s}"][2] - sole) * Sx
            out[f"{nm}_sole_{s}"] = sole
            # leg lengths (3D pivot distances) and ankle height
            L1 = np.linalg.norm(P[f"SHIN_{s}"] - P[f"THIGH_{s}"]) * Sx; L2 = np.linalg.norm(P[f"FOOT_{s}"] - P[f"SHIN_{s}"]) * Sx
            out[f"{nm}_leg_{s}_m"] = L1 + L2; out[f"{nm}_ankle_h_{s}_m"] = (P[f"FOOT_{s}"][2] - sole) * Sx
            out[f"{nm}_shoulder_z_{s}_m"] = (P[f"UPPERARM_{s}"][2] - sole) * Sx
            out[f"{nm}_arm_len_{s}_m"] = (np.linalg.norm(P[f"FOREARM_{s}"] - P[f"UPPERARM_{s}"]) + np.linalg.norm(P[f"HAND_{s}"] - P[f"FOREARM_{s}"])) * Sx
    for s in "LR":
        out[f"s_r_{s}"] = out[f"car_hip_{s}_m"] / out[f"jet_hip_{s}_m"]
    out["s_r_mean"] = (out["car_hip_L_m"] + out["car_hip_R_m"]) / (out["jet_hip_L_m"] + out["jet_hip_R_m"])
    out["s_spec"] = S / 8.0
    return out


G = hips()
S_R = G["s_r_mean"]


# ---------------------------------------------------------------- winding number + point-triangle distance
def gwn(tri, P):
    A, B, C = tri; out = np.zeros(len(P))
    for i0 in range(0, len(P), 64):
        p = P[i0:i0 + 64][:, None, :]
        a, b, c = A[None] - p, B[None] - p, C[None] - p
        la, lb, lc = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2), np.linalg.norm(c, axis=2)
        num = np.einsum("ijk,ijk->ij", a, np.cross(b, c))
        den = la * lb * lc + np.einsum("ijk,ijk->ij", a, b) * lc + np.einsum("ijk,ijk->ij", b, c) * la + np.einsum("ijk,ijk->ij", c, a) * lb
        out[i0:i0 + 64] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


def pt_tri_dist(p, tri):
    """min distance from point p to a set of triangles (Ericson closest point, vectorised over triangles)"""
    A, B, C = tri
    ab, ac, ap = B - A, C - A, p - A
    d1 = np.einsum("ij,ij->i", ab, ap); d2 = np.einsum("ij,ij->i", ac, ap)
    bp = p - B; d3 = np.einsum("ij,ij->i", ab, bp); d4 = np.einsum("ij,ij->i", ac, bp)
    cp = p - C; d5 = np.einsum("ij,ij->i", ab, cp); d6 = np.einsum("ij,ij->i", ac, cp)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-18, 1e-18, den)
    v = vb / den; w = vc / den
    Q = A + ab * v[:, None] + ac * w[:, None]
    # regions
    m = (d1 <= 0) & (d2 <= 0); Q[m] = A[m]
    m = (d3 >= 0) & (d4 <= d3); Q[m] = B[m]
    m = (d6 >= 0) & (d5 <= d6); Q[m] = C[m]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    t = d1 / np.where(np.abs(d1 - d3) < 1e-18, 1e-18, d1 - d3); Q[m] = (A + ab * t[:, None])[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    t = d2 / np.where(np.abs(d2 - d6) < 1e-18, 1e-18, d2 - d6); Q[m] = (A + ac * t[:, None])[m]
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    t = (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-18, 1e-18, (d4 - d3) + (d5 - d6))
    Q[m] = (B + (C - B) * t[:, None])[m]
    return float(np.linalg.norm(Q - p, axis=1).min())


def into_frame(Mx, gx, Pw):
    """world points -> group gx's rest (chain) frame"""
    A = Mx[gx]; R = A[:3, :3]
    return (Pw - A[:3, 3]) @ np.linalg.inv(R).T + PIV[gx]


REST_IN = {}


def pen_pair(M, a, b):
    """deepest vertex of b inside a's shell (cm), NEW only (outside at rest), and count; chain-unit distance x S"""
    key = (a, b)
    if key not in REST_IN:
        REST_IN[key] = np.abs(gwn(GT[a], GV[b])) > 0.5
    Pw = pts(M, PIV, b, GV[b]); P = into_frame(M, a, Pw)
    inside = (np.abs(gwn(GT[a], P)) > 0.5) & ~REST_IN[key]
    if not inside.any():
        return 0.0, 0
    deep = max(pt_tri_dist(p, GT[a]) for p in P[inside])
    return deep * S * 100, int(inside.sum())


# ---------------------------------------------------------------- per clip
def run_clip(clip):
    C = json.load(open(f"{P2}/clips/{clip}.json"))
    assert C["order"] == ORD
    nc = C["keys"]; tc = np.arange(nc) / FPS
    fr = C["frames"]
    QC = [{g: np.array(fr[i][1 + k]) for k, g in enumerate(ORD)} for i in range(nc)]
    WC = [np.array(fr[i][0]) for i in range(nc)]
    if C.get("loc_offsets_chain"):
        raise SystemExit("loc offsets present: not handled")
    MC = [fk(PIV, PAR, ORD, S, WC[i], QC[i]) for i in range(nc)]
    vC = float(C["carrier_speed"])
    carC = np.stack([np.zeros(nc), -vC * tc, np.zeros(nc)], 1)
    # jet
    d = np.load(f"{P2}/work/jet_{clip}.npz"); side = json.load(open(f"{RJW}/SourceArt/character/{SRC[clip]}/{clip}.json"))
    nj = len(d["t"]); vJ = float(side["carrier_speed"])
    xs = np.arange(nc) / (nc - 1) * (nj - 1)

    def jet_pose(x):
        i = int(math.floor(x)); u = x - i; j = min(i + 1, nj - 1)
        w = d["wloc"][i] * (1 - u) + d["wloc"][j] * u
        q = {g: (slerp(d["q"][i, k], d["q"][j, k], u) if u > 1e-9 else d["q"][i, k]) for k, g in enumerate(ORD_J)}
        return fk(PIVJ, PARJ, ORD_J, SJ, w, q)
    MJ = [jet_pose(x) for x in xs]
    MJk = [fk(PIVJ, PARJ, ORD_J, SJ, d["wloc"][i], {g: d["q"][i, k] for k, g in enumerate(ORD_J)}) for i in range(nj)]
    R = {"clip": clip, "keys_car": nc, "keys_jet": nj}
    kk = (nc - 1) / (nj - 1)
    R["timing"] = {"k_eff": round(kk, 5), "sqrt_s_r": round(math.sqrt(S_R), 5), "dur_car": round((nc - 1) / FPS, 4),
                   "carrier_car": vC, "carrier_jet": vJ, "carrier_jet_x_sqrt_sr": round(vJ * math.sqrt(S_R), 4),
                   "carrier_jet_x_sr_over_k": round(vJ * S_R / kk, 4) if kk else None}
    # events / phases scaled?
    evj = side["events"] if isinstance(side["events"], list) else json.loads(side["events"])
    R["events_check_max_err_s"] = round(max([abs(a["t"] * kk - b["t"]) for a, b in zip(evj, C["events"])], default=0.0), 5)
    phases = C["phases"]
    ground = np.array([any(p["t0"] - 1e-9 <= t <= p["t1"] + 1e-9 and p["kind"] == "ground" for p in phases) for t in tc])

    # ---- feet / ground
    low = {s: np.array([pts(MC[i], PIV, f"FOOT_{s}", GV[f"FOOT_{s}"])[:, 2].min() for i in range(nc)]) for s in "LR"}
    allz = np.array([min(pts(MC[i], PIV, g, GV[g])[:, 2].min() for g in ORD) for i in range(nc)])
    armz = np.array([min(pts(MC[i], PIV, g, GV[g])[:, 2].min() for g in ORD if g.startswith(("UPPERARM", "FOREARM", "HAND"))) for i in range(nc)])
    bodyz = np.array([min(pts(MC[i], PIV, g, GV[g])[:, 2].min() for g in ORD if not g.startswith(("UPPERARM", "FOREARM", "HAND", "FOOT"))) for i in range(nc)])
    jallz = np.array([min(pts(MJ[i], PIVJ, g, JV[g])[:, 2].min() for g in ORD_J) for i in range(nc)])
    R["ground"] = {"lowest_sole_ground_cm": round(float(min(low["L"][ground].min(), low["R"][ground].min())) * 100, 2),
                   "lowest_vertex_all_keys_cm": round(float(allz.min()) * 100, 2), "lowest_arm_vertex_cm": round(float(armz.min()) * 100, 2),
                   "lowest_body_nonlimb_cm": round(float(bodyz.min()) * 100, 2)}
    # floating: car whole-body lowest vs jet lowest x s_r where the jet touches (< 5 cm)
    touch = jallz < 0.05
    if touch.any():
        fl = allz[touch] - np.maximum(jallz[touch], 0) * S_R
        i_ = int(np.argmax(fl)); idx = np.where(touch)[0][i_]
        R["ground"]["float_max_cm_while_jet_touches"] = round(float(fl.max()) * 100, 2)
        R["ground"]["float_max_t"] = round(float(tc[idx]), 4)
        # keys where nothing of the car touches (< 2 cm) while the jet touches
        R["ground"]["keys_car_airborne_while_jet_touches"] = int(((allz > 0.05) & touch).sum())
        R["ground"]["keys_jet_touch"] = int(touch.sum())
    # ik_foot: mean of foot verts within 2 cm of the rest sole (rigid on FOOT)
    ikf = {}
    for s in "LR":
        Fv = GV[f"FOOT_{s}"]; lo = Fv[Fv[:, 2] < Fv[:, 2].min() + 0.02 / S]
        ikf[s] = np.array([pts(MC[i], PIV, f"FOOT_{s}", lo).mean(0) for i in range(nc)]) + carC

    def ivs(flags):
        out, i = [], 0
        while i < len(flags):
            if flags[i]:
                j = i
                while j + 1 < len(flags) and flags[j + 1]: j += 1
                out.append((i, j)); i = j + 1
            else: i += 1
        return out

    def drift(track, iv):
        w = 0.0
        for a, b in iv:
            seg = track[a:b + 1, :2]
            if len(seg) > 1: w = max(w, float(np.linalg.norm(seg - seg[0], axis=1).max()))
        return round(w * 100, 3)
    ffc = {s: [(int(round(a * FPS)), int(round(b * FPS))) for a, b in C["foot_flat"][s]] for s in "LR"}
    R["feet"] = {}
    for s in "LR":
        r5 = ivs(((low[s] < 0.05) & ground).tolist())
        r1 = ivs(((low[s] < 0.01) & ground).tolist())
        sp = np.linalg.norm(np.diff(ikf[s][:, :2], axis=0), axis=1) * FPS
        c1 = (low[s][:-1] < 0.01) & (low[s][1:] < 0.01)
        R["feet"][s] = {"slide_in_clip_foot_flat_cm": drift(ikf[s], ffc[s]), "clip_foot_flat": C["foot_flat"][s],
                        "slide_5cm_rule_cm": drift(ikf[s], r5), "iv_5cm_s": [[round(a / FPS, 3), round(b / FPS, 3)] for a, b in r5],
                        "slide_1cm_contact_cm": drift(ikf[s], r1), "iv_1cm_s": [[round(a / FPS, 3), round(b / FPS, 3)] for a, b in r1],
                        "max_speed_while_touching_1cm_mps": round(float(sp[c1].max()), 3) if c1.any() else None,
                        "foot_low_max_cm": round(float(low[s].max()) * 100, 1)}
    # ---- knees: flexion and swivel; per-key jumps vs the jet (jet per-key delta scaled by 1/k')
    R["knees"] = {}
    for s in "LR":
        def kn(Ms, P_):
            fx, sw, back = [], [], []
            for M in Ms:
                h, k, a = piv(M, f"THIGH_{s}"), piv(M, f"SHIN_{s}"), piv(M, f"FOOT_{s}")
                fx.append(ang(k - h, a - k))
                ax = (a - h) / np.linalg.norm(a - h); off = (k - h) - ax * np.dot(k - h, ax)
                fwd = rotn(M, "TORSO") @ np.array([0, -1.0, 0])
                back.append(float(np.dot(off, fwd)))
                # swivel: angle of the knee offset about the hip-ankle axis, ref = torso fwd projected
                ref = fwd - ax * np.dot(fwd, ax)
                if np.linalg.norm(off) > 1e-6 and np.linalg.norm(ref) > 1e-6:
                    sw.append(math.degrees(math.atan2(np.dot(np.cross(ref, off), ax), np.dot(ref, off))))
                else: sw.append(float("nan"))
            return np.array(fx), np.array(sw), np.array(back)
        fxc, swc, bkc = kn(MC, PIV); fxj, swj, bkj = kn(MJk, PIVJ)
        dfc = np.abs(np.diff(fxc)) * FPS; dfj = np.abs(np.diff(fxj)) * FPS / kk     # deg/s in car time
        dswc = np.abs((np.diff(swc) + 180) % 360 - 180) * FPS
        dswj = np.abs((np.diff(swj) + 180) % 360 - 180) * FPS / kk
        bent_c = (fxc[:-1] > 12) & (fxc[1:] > 12); bent_j = (fxj[:-1] > 12) & (fxj[1:] > 12)
        # second difference (acceleration spikes = pops)
        acc_c = np.abs(np.diff(fxc, 2)) * FPS * FPS; acc_j = np.abs(np.diff(fxj, 2)) * FPS * FPS / (kk * kk)
        R["knees"][s] = {"flex_rest_car_deg": round(ang(PIV[f"SHIN_{s}"] - PIV[f"THIGH_{s}"], PIV[f"FOOT_{s}"] - PIV[f"SHIN_{s}"]), 2),
                         "flex_rest_jet_deg": round(ang(PIVJ[f"SHIN_{s}"] - PIVJ[f"THIGH_{s}"], PIVJ[f"FOOT_{s}"] - PIVJ[f"SHIN_{s}"]), 2),
                         "flex_car_min_max": [round(float(fxc.min()), 1), round(float(fxc.max()), 1)],
                         "flex_jet_min_max": [round(float(fxj.min()), 1), round(float(fxj.max()), 1)],
                         "flex_rate_max_dps_car": round(float(dfc.max()), 1), "flex_rate_max_dps_jet_scaled": round(float(dfj.max()), 1),
                         "flex_rate_max_t_car": round(float(tc[int(np.argmax(dfc))]), 4),
                         "flex_acc_max_car": round(float(acc_c.max()), 0), "flex_acc_max_jet_scaled": round(float(acc_j.max()), 0),
                         "flex_acc_max_t_car": round(float(tc[int(np.argmax(acc_c)) + 1]), 4),
                         "swivel_rate_max_dps_car_bent": round(float(np.nanmax(np.where(bent_c, dswc, 0))), 1),
                         "swivel_rate_max_dps_jet_bent_scaled": round(float(np.nanmax(np.where(bent_j, dswj, 0))), 1),
                         "swivel_rate_max_t_car": round(float(tc[int(np.nanargmax(np.where(bent_c, dswc, 0)))]), 4),
                         "knee_backward_keys_car": int((bkc < -0.01).sum()), "knee_backward_keys_jet": int((bkj < -0.01 * 8 / S * 0 - 0.01).sum())}
    # ---- arm directions vs the jet
    R["arms"] = {}
    for s in "LR":
        dv = {}
        for a_, b_ in (("UPPERARM", "FOREARM"), ("FOREARM", "HAND")):
            dv[a_] = round(max(ang(piv(MC[i], f"{b_}_{s}") - piv(MC[i], f"{a_}_{s}"), piv(MJ[i], f"{b_}_{s}") - piv(MJ[i], f"{a_}_{s}")) for i in range(nc)), 3)
        R["arms"][s] = dv
    # ---- pods vs upper arms (every key; all vertices; both directions; NEW only), + forearm/hand vs torso/hood
    R["pen"] = {}
    step = 4 if nc > 400 else 1
    pairs = [("SHOULDER_L", "UPPERARM_L"), ("UPPERARM_L", "SHOULDER_L"), ("SHOULDER_R", "UPPERARM_R"), ("UPPERARM_R", "SHOULDER_R"),
             ("RWHEEL_L", "RWHEEL_R"), ("RWHEEL_R", "RWHEEL_L")]
    if True:
        pairs += [("HOOD", "FOREARM_R"), ("HOOD", "HAND_R"), ("TORSO", "FOREARM_R"), ("TORSO", "HAND_R"), ("HOOD", "UPPERARM_R"),
                  ("HOOD", "FOREARM_L"), ("HOOD", "HAND_L"), ("TORSO", "UPPERARM_R"), ("TORSO", "UPPERARM_L"), ("HEAD", "HAND_R"),
                  ("THIGH_L", "THIGH_R"), ("THIGH_R", "THIGH_L"), ("SHIN_L", "SHIN_R"), ("SHIN_R", "SHIN_L")]
    for a_, b_ in pairs:
        best, bt, cnt = 0.0, None, 0
        for i in range(0, nc, step):
            dcm, n_ = pen_pair(MC[i], a_, b_)
            if dcm > best: best, bt, cnt = dcm, round(float(tc[i]), 4), n_
        R["pen"][f"{b_} in {a_}"] = {"deep_cm": round(best, 2), "t": bt, "n_verts": cnt, "of": len(GV[b_])}
    # ---- seams
    allV = lambda Ms, P_, V_, O_, i: np.concatenate([pts(Ms[i], P_, g, V_[g]) for g in O_])
    if C["loop"]:
        R["loop_seam_cm"] = round(float(np.linalg.norm(allV(MC, PIV, GV, ORD, 0) - allV(MC, PIV, GV, ORD, nc - 1), axis=1).max()) * 100, 3)
    R["_end"] = allV(MC, PIV, GV, ORD, nc - 1); R["_start"] = allV(MC, PIV, GV, ORD, 0)
    # ---- punch
    if clip.startswith("A_Punch"):
        sd = "R"
        reach = []; reachj = []
        for i in range(nc):
            W = pts(MC[i], PIV, f"HAND_{sd}", GV[f"HAND_{sd}"]); reach.append(float(((W - piv(MC[i], "TORSO")) @ np.array([0, -1.0, 0])).max()))
            Wj = pts(MJ[i], PIVJ, f"HAND_{sd}", JV[f"HAND_{sd}"]); reachj.append(float(((Wj - piv(MJ[i], "TORSO")) @ np.array([0, -1.0, 0])).max()))
        ic = int(np.argmax(reach)); ij = int(np.argmax(reachj))
        Wc = pts(MC[ic], PIV, f"HAND_{sd}", GV[f"HAND_{sd}"]); Wj = pts(MJ[ij], PIVJ, f"HAND_{sd}", JV[f"HAND_{sd}"])
        headc = pts(MC[ic], PIV, "HEAD", GV["HEAD"]); headj = pts(MJ[ij], PIVJ, "HEAD", JV["HEAD"])
        hc = float(np.concatenate([pts(MC[ic], PIV, g, GV[g]) for g in ORD])[:, 2].max())
        hj = float(np.concatenate([pts(MJ[ij], PIVJ, g, JV[g]) for g in ORD_J])[:, 2].max())
        # the reach point (fist front) position
        fc = Wc[np.argmax(Wc @ np.array([0, -1.0, 0]))]; fj = Wj[np.argmax(Wj @ np.array([0, -1.0, 0]))]
        R["punch"] = {"hit_t_car": round(float(tc[ic]), 4), "hit_t_jet_scaled": round(float(xs[ij] / FPS * kk), 4),
                      "reach_car_m": round(reach[ic], 3), "reach_jet_m": round(reachj[ij], 3), "reach_jet_x_sr": round(reachj[ij] * S_R, 3),
                      "fist_z_car_m": round(float(fc[2]), 3), "fist_z_jet_m": round(float(fj[2]), 3), "fist_z_jet_x_sr": round(float(fj[2]) * S_R, 3),
                      "hand_centroid_z_car": round(float(Wc[:, 2].mean()), 3), "hand_centroid_z_jet_x_sr": round(float(Wj[:, 2].mean()) * S_R, 3),
                      "head_centroid_z_car": round(float(headc[:, 2].mean()), 3), "head_centroid_z_jet_x_sr": round(float(headj[:, 2].mean()) * S_R, 3),
                      "fist_z_over_own_height_car": round(float(fc[2]) / hc, 3), "fist_z_over_own_height_jet": round(float(fj[2]) / hj, 3),
                      "fist_z_over_head_z_car": round(float(fc[2]) / float(headc[:, 2].mean()), 3),
                      "fist_z_over_head_z_jet": round(float(fj[2]) / float(headj[:, 2].mean()), 3),
                      "fist_x_car": round(float(fc[0]), 3), "fist_x_jet_x_sr": round(float(fj[0]) * S_R, 3),
                      "sidecar_hit_t": C.get("hit_t"), "sidecar_hit_reach_m": C.get("hit_reach_m")}
    # ---- hand plants
    hp = []
    for e in C["events"]:
        if e["name"] == "hand_plant":
            i = min(int(round(e["t"] * FPS)), nc - 1); g = f"HAND_{e.get('side') or 'R'}"
            hp.append({"t": e["t"], "hand_low_cm": round(float(pts(MC[i], PIV, g, GV[g])[:, 2].min()) * 100, 2)})
    R["hand_plants"] = hp
    return R


res = {"global": {k: (round(v, 5) if isinstance(v, float) else v) for k, v in G.items()}}
ends = {}
for clip in CLIPS:
    r = run_clip(clip)
    ends[clip] = (r.pop("_start"), r.pop("_end"))
    res[clip] = r
    json.dump(r, open(f"{OUT}/verify_{clip}.json", "w"), indent=1)
    print(json.dumps(r, indent=None)[:6000], flush=True)
if "A_LandRoll" in ends and "A_Run" in ends:
    res["junction_LandRoll_end_Run_start_cm"] = round(float(np.linalg.norm(ends["A_LandRoll"][1] - ends["A_Run"][0], axis=1).max()) * 100, 3)
json.dump(res, open(f"{OUT}/verify_summary_{'_'.join(CLIPS)}.json", "w"), indent=1)
print("GLOBAL", json.dumps(res["global"]))
print("JUNCTION", res.get("junction_LandRoll_end_Run_start_cm"))
