#!/usr/bin/env python3
"""p2 RE-CHECK verifier (Opus): independent re-measure of SPEC_LAMBO 2.9 on the builder's p2_fix clips (99309ee).
Own numpy FK + own geometry (car: chain_copy tris_43 + membership; jet: work/rest.npz jet verts + jet film rig.json).
Writes verify_recheck/recheck_<clip>.json.  Usage: recheck.py A_Run A_PunchCross_R A_LandRoll
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import numpy as np, json, math, os, sys, time

RJW = f"{RJ_ROOT}"
P2 = f"{RJW}/SourceArt/car/p2_retarget"; CC = f"{P2}/chain_copy"
OUT = f"{RJW}/Tools/blender/car/p2_retarget/verify_recheck"
JETRIG = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata/rig.json")
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
args = sys.argv[1:]
SELFX = "--noselfx" not in args
STEP = int(args[args.index("--step") + 1]) if "--step" in args else 1
CLIPS = [a for a in args if a.startswith("A_")] or ["A_Run", "A_PunchCross_R"]
FPS = 120


def qmat(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def slerp(a, b, u):
    a = np.asarray(a, float); b = np.asarray(b, float); d = float(a @ b)
    if d < 0: b = -b; d = -d
    if d > 0.9995:
        r = a + u * (b - a); return r / np.linalg.norm(r)
    th = math.acos(d); return (math.sin((1 - u) * th) * a + math.sin(u * th) * b) / math.sin(th)


def ang(u, v):
    u = u / np.linalg.norm(u); v = v / np.linalg.norm(v)
    return math.degrees(math.acos(max(-1.0, min(1.0, float(u @ v)))))


def rot_ang(Ra, Rb):
    return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(Ra.T @ Rb) - 1) / 2))))


# ---------------------------------------------------------------- rigs + geometry
CR = json.load(open(f"{CC}/blockout/chain/fitdata/rig.json")); CFG = json.load(open(f"{CC}/configs/car.json"))
ORDC = CFG["groups"]["order"]; SC = float(CFG["car"]["H_m"])
PIVC = {g: np.array(v, float) for g, v in CR["pivots"].items()}; PARC = CR["parent"]
JR = json.load(open(JETRIG)); PIVJ = {g: np.array(v, float) for g, v in JR["pivots"].items()}; PARJ = JR["parent"]
SJ = 8.0
T43 = np.load(f"{CC}/blockout/chain/fitdata/tris_43.npz"); MEM = json.load(open(f"{CC}/blockout/robot_part_membership.json"))
gof = {p: g for g, ps in MEM.items() for p in ps}
fgrp = np.array([gof[str(T43["part_names"][i])] for i in T43["face_part"]])
GV, GT, BB = {}, {}, {}
for g in ORDC:
    F = T43["F"][fgrp == g]
    GV[g] = T43["V"][np.unique(F.ravel())]
    GT[g] = (T43["V"][F[:, 0]], T43["V"][F[:, 1]], T43["V"][F[:, 2]])
    BB[g] = (GV[g].min(0), GV[g].max(0))
REST = np.load(f"{P2}/work/rest.npz")
ORDJ = [str(x) for x in np.load(f"{P2}/work/jet_A_Run.npz")["order"]]
VJ = {g: REST["jet__" + g] for g in ORDJ}

SOLEC = min(GV["FOOT_L"][:, 2].min(), GV["FOOT_R"][:, 2].min())
SOLEJ = min(VJ["FOOT_L"][:, 2].min(), VJ["FOOT_R"][:, 2].min())
HIPC = {s: (PIVC[f"THIGH_{s}"][2] - SOLEC) * SC for s in "LR"}
HIPJ = {s: (PIVJ[f"THIGH_{s}"][2] - SOLEJ) * SJ for s in "LR"}
SR_SIDE = {s: HIPC[s] / HIPJ[s] for s in "LR"}
SR = (SR_SIDE["L"] + SR_SIDE["R"]) / 2


def fk(PIV, PAR, ORD, S, wloc, qd):
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = wloc
    for g in ORD:
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qmat(qd[g]); L[:3, 3] = PIV[g] - (PIV[p] if p else 0.0)
        M[g] = (root if p is None else M[p]) @ L
    return M


def wpts(M, PIV, g, V):
    A = M[g]; return (V - PIV[g]) @ A[:3, :3].T + A[:3, 3]


def wpt(M, PIV, g, p):
    return wpts(M, PIV, g, np.asarray(p, float)[None])[0]


def wrot(M, g):
    R = M[g][:3, :3]; return R / np.cbrt(np.linalg.det(R))


# ik_foot point (lowest sole verts within 2 cm, centre, at sole z), rigid on FOOT
def ikf(V, sole, S):
    lo = V[V[:, 2] < V[:, 2].min() + 0.02 / S]; c = lo.mean(0); return np.array([c[0], c[1], sole])


IKFC = {s: ikf(GV[f"FOOT_{s}"], SOLEC, SC) for s in "LR"}
IKFJ = {s: ikf(VJ[f"FOOT_{s}"], SOLEJ, SJ) for s in "LR"}


# ---------------------------------------------------------------- self-intersection (own GWN + exact distance)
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


def dist_tri(P, tri):
    """min distance of each point to the triangle set (Ericson closest point, vectorised over triangles)"""
    A, B, C = tri; out = np.empty(len(P))
    ab, ac = B - A, C - A
    for k, p in enumerate(P):
        ap = p - A; bp = p - B; cp = p - C
        d1 = np.einsum("ij,ij->i", ab, ap); d2 = np.einsum("ij,ij->i", ac, ap)
        d3 = np.einsum("ij,ij->i", ab, bp); d4 = np.einsum("ij,ij->i", ac, bp)
        d5 = np.einsum("ij,ij->i", ab, cp); d6 = np.einsum("ij,ij->i", ac, cp)
        va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
        den = va + vb + vc; den = np.where(np.abs(den) < 1e-20, 1e-20, den)
        Q = A + ab * (vb / den)[:, None] + ac * (vc / den)[:, None]
        for m, val in (((d1 <= 0) & (d2 <= 0), A), ((d3 >= 0) & (d4 <= d3), B), ((d6 >= 0) & (d5 <= d6), C)):
            Q[m] = val[m]
        m = (vc <= 0) & (d1 >= 0) & (d3 <= 0) & ~((d1 <= 0) & (d2 <= 0)) & ~((d3 >= 0) & (d4 <= d3))
        t = d1 / np.where(np.abs(d1 - d3) < 1e-20, 1e-20, d1 - d3); Q[m] = (A + ab * t[:, None])[m]
        m = (vb <= 0) & (d2 >= 0) & (d6 <= 0) & ~((d1 <= 0) & (d2 <= 0)) & ~((d6 >= 0) & (d5 <= d6))
        t = d2 / np.where(np.abs(d2 - d6) < 1e-20, 1e-20, d2 - d6); Q[m] = (A + ac * t[:, None])[m]
        m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0) & ~((d3 >= 0) & (d4 <= d3)) & ~((d6 >= 0) & (d5 <= d6))
        t = (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-20, 1e-20, (d4 - d3) + (d5 - d6))
        Q[m] = (B + (C - B) * t[:, None])[m]
        out[k] = np.sqrt(((Q - p) ** 2).sum(1).min())
    return out


def into(M, a, b, V):
    T = np.linalg.inv(M[a]) @ M[b]
    return (V - PIVC[b]) @ T[:3, :3].T + T[:3, 3] + PIVC[a]


def inside(a, P):
    lo, hi = BB[a]; cand = np.all((P >= lo) & (P <= hi), axis=1); ins = np.zeros(len(P), bool)
    if cand.any():
        ins[cand] = np.abs(gwn(GT[a], P[cand])) > 0.5
    return ins


PAIRS = []
for s in "LR":
    for arm in ("UPPERARM", "FOREARM", "HAND"):
        for body in ("SHOULDER", "FWHEEL"):
            PAIRS.append((f"{body}_{s}", f"{arm}_{s}"))
        for body in ("HOOD", "TORSO", "ROOF"):
            PAIRS.append((body, f"{arm}_{s}"))
    PAIRS += [(f"SHOULDER_{s}", "HEAD"), (f"SHOULDER_{s}", "HOOD")]
PAIRS += [("RWHEEL_L", "RWHEEL_R")]
MREST = fk(PIVC, PARC, ORDC, SC, np.zeros(3), {g: np.array([1.0, 0, 0, 0]) for g in ORDC})
REST_IN, REST_D = {}, {}
for a, b in PAIRS:
    for x, y in ((a, b), (b, a)):
        P = into(MREST, x, y, GV[y]); ins = inside(x, P)
        REST_IN[(x, y)] = ins
        REST_D[(x, y)] = np.zeros(len(P))
        if ins.any():
            REST_D[(x, y)][ins] = dist_tri(P[ins], GT[x])


def selfx(M):
    """per pair: deepest NEW (outside at rest) vertex depth (cm) + deepest GROWTH of a rest-inside vertex (cm)"""
    r = {}
    for a, b in PAIRS:
        new, grow, dirn = 0.0, 0.0, None
        for x, y in ((a, b), (b, a)):
            P = into(M, x, y, GV[y]); ins = inside(x, P)
            m = ins & ~REST_IN[(x, y)]
            if m.any():
                d = dist_tri(P[m], GT[x]).max() * SC * 100
                if d > new:
                    new, dirn = d, f"{y} in {x}"
            m2 = ins & REST_IN[(x, y)]
            if m2.any():
                d2 = ((dist_tri(P[m2], GT[x]) - REST_D[(x, y)][m2]) * SC * 100).max()
                grow = max(grow, d2)
        r[f"{a}|{b}"] = (new, grow, dirn)
    return r


# ---------------------------------------------------------------- per clip
def intervals(flags, t):
    iv, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and flags[j + 1]:
                j += 1
            iv.append((float(t[i]), float(t[j]))); i = j + 1
        else:
            i += 1
    return iv


def drift(track, ivs, tt):
    w = 0.0
    for a, b in ivs:
        m = (tt >= a - 1e-6) & (tt <= b + 1e-6); seg = track[m]
        if len(seg) > 1:
            w = max(w, float(np.linalg.norm(seg[:, :2] - seg[0, :2], axis=1).max()))
    return w


RES = {"s_r_side": SR_SIDE, "s_r_mean": SR, "hip_car_m": HIPC, "hip_jet_m": HIPJ, "sqrt_s_r": math.sqrt(SR),
       "sole_car_chain": float(SOLEC), "sole_jet_chain": float(SOLEJ)}
for clip in CLIPS:
    t0 = time.time()
    C = json.load(open(f"{P2}/clips/{clip}.json")); assert C["order"] == ORDC
    side = json.load(open(f"{RJW}/SourceArt/character/{SRC[clip]}/{clip}.json"))
    d = np.load(f"{P2}/work/jet_{clip}.npz")
    nj = len(d["t"]); nc = C["keys"]; dur_j = (nj - 1) / FPS; dur_c = (nc - 1) / FPS; kk = dur_c / dur_j
    xs = np.arange(nc) / (nc - 1) * (nj - 1); tc = np.arange(nc) / FPS
    vj = float(side["carrier_speed"]); vc = float(C["carrier_speed"])
    MC, MJ = [], []
    for i in range(nc):
        fr = C["frames"][i]
        MC.append(fk(PIVC, PARC, ORDC, SC, np.array(fr[0]), {g: np.array(fr[1 + k]) for k, g in enumerate(ORDC)}))
        x = xs[i]; a = int(math.floor(x)); u = x - a; b = min(a + 1, nj - 1)
        wl = d["wloc"][a] * (1 - u) + d["wloc"][b] * u
        q = {g: slerp(d["q"][a, k], d["q"][b, k], u) for k, g in enumerate(ORDJ)}
        MJ.append(fk(PIVJ, PARJ, ORDJ, SJ, wl, q))
    r = {"keys_car": nc, "keys_jet": nj, "k_eff": kk, "k_eff_over_sqrt_sr": kk / math.sqrt(SR),
         "carrier_car": vc, "carrier_expected_v_sr_over_k": vj * SR / kk if kk else None}
    ev = side["events"] if isinstance(side["events"], list) else json.loads(side["events"].replace("'", '"').replace("None", "null"))
    r["event_time_err_s"] = max([abs(e2["t"] - e["t"] * kk) for e, e2 in zip(ev, C["events"])] or [0])
    # ---- mapping: TORSO/HEAD world rotation, arm segment directions, mid-hip track
    tor = max(rot_ang(wrot(mc, "TORSO"), wrot(mj, "TORSO")) for mc, mj in zip(MC, MJ))
    hed = max(rot_ang(wrot(mc, "HEAD"), wrot(mj, "HEAD")) for mc, mj in zip(MC, MJ))
    r["torso_rot_err_deg"] = tor; r["head_rot_err_deg"] = hed
    seg = {"UPPERARM": ("UPPERARM", "FOREARM"), "FOREARM": ("FOREARM", "HAND")}
    armdev = {}
    for s in "LR":
        for nm, (g0, g1) in seg.items():
            dc0 = PIVC[f"{g1}_{s}"] - PIVC[f"{g0}_{s}"]; dj0 = PIVJ[f"{g1}_{s}"] - PIVJ[f"{g0}_{s}"]
            dev = [ang(wrot(mc, f"{g0}_{s}") @ dc0, wrot(mj, f"{g0}_{s}") @ dj0) for mc, mj in zip(MC, MJ)]
            armdev[f"{nm}_{s}"] = [round(max(dev), 3), int(np.argmax(dev))]
        armdev[f"A_g_{s}_deg"] = [round(ang(PIVC[f"FOREARM_{s}"] - PIVC[f"UPPERARM_{s}"], PIVJ[f"FOREARM_{s}"] - PIVJ[f"UPPERARM_{s}"]), 2),
                                  round(ang(PIVC[f"HAND_{s}"] - PIVC[f"FOREARM_{s}"], PIVJ[f"HAND_{s}"] - PIVJ[f"FOREARM_{s}"]), 2)]
    r["arm_dir_dev_deg_maxkey"] = armdev
    mhc = np.array([wpt(mc, PIVC, "TORSO", (PIVC["THIGH_L"] + PIVC["THIGH_R"]) / 2) for mc in MC])
    mhj = np.array([wpt(mj, PIVJ, "TORSO", (PIVJ["THIGH_L"] + PIVJ["THIGH_R"]) / 2) for mj in MJ]) * SR
    lift = np.array(C["lift_cm"]) / 100; drop = np.array(C["reach_drop_cm"]) / 100
    e = mhc - mhj; e[:, 2] -= (lift - drop)
    r["midhip_err_cm_after_lift_drop"] = float(np.abs(e).max() * 100)
    r["lift_cm_range"] = [float(lift.min() * 100), float(lift.max() * 100)]; r["drop_cm_max"] = float(drop.max() * 100)
    # ---- legs: ik_foot world track (carrier added), car vs jet x s_r
    ground = np.array([any(p["t0"] - 1e-9 <= t <= p["t1"] + 1e-9 and p["kind"] == "ground" for p in C["phases"]) for t in tc])
    carc = np.stack([np.zeros(nc), -vc * tc, np.zeros(nc)], 1)
    carj = np.stack([np.zeros(nc), -vj * xs / FPS, np.zeros(nc)], 1)
    feet = {}
    for s in "LR":
        trc = np.array([wpt(mc, PIVC, f"FOOT_{s}", IKFC[s]) for mc in MC]) + carc
        trj = (np.array([wpt(mj, PIVJ, f"FOOT_{s}", IKFJ[s]) for mj in MJ]) + carj) * SR
        trj_rel = np.array([wpt(mj, PIVJ, f"FOOT_{s}", IKFJ[s]) for mj in MJ]) * SR
        trc_rel = np.array([wpt(mc, PIVC, f"FOOT_{s}", IKFC[s]) for mc in MC])
        lowc = np.array([wpts(mc, PIVC, f"FOOT_{s}", GV[f"FOOT_{s}"])[:, 2].min() for mc in MC])
        lowj = np.array([wpts(mj, PIVJ, f"FOOT_{s}", VJ[f"FOOT_{s}"])[:, 2].min() for mj in MJ]) * SR
        ff = C["foot_flat"][s]
        lit = intervals(((lowc < 0.05) & ground).tolist(), tc)
        jlit = intervals(((lowj < 0.05) & ground).tolist(), tc)
        jff = [(a * kk, b * kk) for a, b in side["foot_flat"][s]]
        inff = np.array([any(a - 1e-6 <= t <= b + 1e-6 for a, b in ff) for t in tc])
        feet[s] = {"col1_lock_windows_cm": drift(trc, ff, tc) * 100,
                   "col2_literal_5cm_cm": drift(trc, lit, tc) * 100, "col2_intervals": lit,
                   "jet_x_sr_on_own_5cm_cm": drift(trj, jlit, tc) * 100,
                   "jet_x_sr_on_its_shipped_flat_x_k_cm": drift(trj, jff, tc) * 100,
                   "car_on_jet_shipped_flat_x_k_cm": drift(trc, jff, tc) * 100,
                   "lowest_sole_ground_cm": float(lowc[ground].min() * 100),
                   "rel_track_dev_outside_flat_cm": float(np.linalg.norm((trc_rel - trj_rel)[~inff][:, :2], axis=1).max() * 100) if (~inff).any() else None,
                   "sole_height_dev_cm": float(np.abs(lowc - np.maximum(lowj, 0)).max() * 100)}
    r["feet"] = feet
    allc = np.array([min(wpts(mc, PIVC, g, GV[g])[:, 2].min() for g in ORDC) for mc in MC])
    r["lowest_body_ground_cm"] = float(allc[ground].min() * 100)
    # ---- contact kept: (a) builder form: any vertex; (b) spec form: non-foot, where the jet's non-foot lowest x s_r <= 2 cm
    jall = np.array([min(wpts(mj, PIVJ, g, VJ[g])[:, 2].min() for g in ORDJ) for mj in MJ]) * SR
    jnf = np.array([min(wpts(mj, PIVJ, g, VJ[g])[:, 2].min() for g in ORDJ if not g.startswith("FOOT")) for mj in MJ]) * SR
    cnf = np.array([min(wpts(mc, PIVC, g, GV[g])[:, 2].min() for g in ORDC if not g.startswith("FOOT")) for mc in MC])
    ta = jall <= 0.02; tb = jnf <= 0.02
    r["contact_any_vertex"] = {"jet_touch_keys": int(ta.sum()), "car_over_2cm_keys": int((ta & (allc > 0.02)).sum()),
                               "car_max_cm": float(np.where(ta, allc, -1).max() * 100)}
    r["contact_nonfoot"] = {"jet_touch_keys": int(tb.sum()), "car_over_2cm_keys": int((tb & (cnf > 0.02)).sum()),
                            "car_max_cm": float(np.where(tb, cnf, -1).max() * 100),
                            "keys": [[round(tc[i], 4), round(float(jnf[i] * 100), 2), round(float(cnf[i] * 100), 2)] for i in np.nonzero(tb & (cnf > 0.02))[0]]}
    # body vertical jump per key (lift artefacts)
    tz = np.array([mc["TORSO"][2, 3] for mc in MC]); tzj = np.array([mj["TORSO"][2, 3] for mj in MJ]) * SR
    r["torso_z_step_max_cm"] = [float(np.abs(np.diff(tz)).max() * 100), float(tc[int(np.argmax(np.abs(np.diff(tz))))])]
    r["jet_torso_z_step_max_cm_xsr"] = float(np.abs(np.diff(tzj)).max() * 100)
    r["torso_z_accel_max_cm_per_key2"] = float(np.abs(np.diff(tz, 2)).max() * 100)
    r["jet_torso_z_accel_max_xsr"] = float(np.abs(np.diff(tzj, 2)).max() * 100)
    # ---- knees: flex angle rate, knee-plane normal turn, local kink vs jet local
    knees = {}
    for s in "LR":
        def legpts(M, PIV):
            return M[f"THIGH_{s}"][:3, 3], M[f"SHIN_{s}"][:3, 3], M[f"FOOT_{s}"][:3, 3]
        Lc = [legpts(mc, PIVC) for mc in MC]; Lj = [legpts(mj, PIVJ) for mj in MJ]
        flex_c = np.array([ang(k - h, a - k) for h, k, a in Lc]); flex_j = np.array([ang(k - h, a - k) for h, k, a in Lj])
        nrm_c = np.array([np.cross(k - h, a - k) / (np.linalg.norm(np.cross(k - h, a - k)) + 1e-12) for h, k, a in Lc])
        nrm_j = np.array([np.cross(k - h, a - k) / (np.linalg.norm(np.cross(k - h, a - k)) + 1e-12) for h, k, a in Lj])
        tn_c = np.degrees(np.arccos(np.clip((nrm_c[1:] * nrm_c[:-1]).sum(1), -1, 1)))
        tn_j = np.degrees(np.arccos(np.clip((nrm_j[1:] * nrm_j[:-1]).sum(1), -1, 1)))
        okc = (flex_c[1:] > 10) & (flex_c[:-1] > 10)
        kc = np.array([k - h for h, k, a in Lc]); kj = np.array([k - h for h, k, a in Lj]) * SR
        ac = np.linalg.norm(np.diff(kc, 2, axis=0), axis=1) * 100; aj = np.linalg.norm(np.diff(kj, 2, axis=0), axis=1) * 100
        ajl = np.array([aj[max(0, i - 2):i + 3].max() for i in range(len(aj))])
        exc = ac - ajl
        bad = np.nonzero(exc > 3.0)[0]
        knees[s] = {"flex_rate_max_dps": float(np.abs(np.diff(flex_c)).max() * FPS), "jet_flex_rate_max_dps": float(np.abs(np.diff(flex_j)).max() * FPS),
                    "flex_min_max_deg": [float(flex_c.min()), float(flex_c.max())],
                    "plane_turn_max_deg_per_key_bent": float(tn_c[okc].max()) if okc.any() else 0.0,
                    "plane_turn_key": int(np.argmax(np.where(okc, tn_c, 0))) + 1,
                    "jet_plane_turn_max_deg_per_key": float(tn_j[(np.array([ang(k - h, a - k) for h, k, a in Lj])[1:] > 10)].max()) if len(tn_j) else 0.0,
                    "kink_max_cm": float(ac.max()), "jet_kink_max_cm": float(aj.max()),
                    "kink_excess_over_jet_local_max_cm": float(exc.max()), "kink_excess_key": int(np.argmax(exc)) + 1,
                    "keys_excess_over_3cm": [int(i) + 1 for i in bad],
                    "knee_step_max_cm": float(np.linalg.norm(np.diff(kc, axis=0), axis=1).max() * 100),
                    "jet_knee_step_max_cm": float(np.linalg.norm(np.diff(kj, axis=0), axis=1).max() * 100)}
    r["knees"] = knees
    # ---- punch: reach, timing, height
    if clip.startswith("A_Punch"):
        def reach(M, PIV, V, g):
            W = wpts(M, PIV, g, V); return float(((W - M["TORSO"][:3, 3]) @ np.array([0, -1, 0])).max())
        rc = np.array([reach(mc, PIVC, GV["HAND_R"], "HAND_R") for mc in MC]); rj = np.array([reach(mj, PIVJ, VJ["HAND_R"], "HAND_R") for mj in MJ])
        ic = int(np.argmax(rc)); ij = int(np.argmax(rj))
        hc = wpts(MC[ic], PIVC, "HAND_R", GV["HAND_R"]).mean(0); hj = wpts(MJ[ij], PIVJ, "HAND_R", VJ["HAND_R"]).mean(0)
        headc = wpts(MC[ic], PIVC, "HEAD", GV["HEAD"])[:, 2].max(); headj = wpts(MJ[ij], PIVJ, "HEAD", VJ["HEAD"])[:, 2].max()
        r["punch"] = {"reach_car_m": float(rc.max()), "reach_jet_x_sr_m": float(rj.max() * SR), "ratio": float(rc.max() / (rj.max() * SR)),
                      "t_car": float(tc[ic]), "t_jet_mapped": float(tc[ij]), "t_sidecar_x_k": float(side.get("hit_t", 0) * kk),
                      "fist_z_car_m": float(hc[2]), "fist_z_jet_x_sr_m": float(hj[2] * SR),
                      "fist_over_H_car": float(hc[2] / SC), "fist_over_H_jet": float(hj[2] / SJ),
                      "fist_over_head_top_car": float(hc[2] / headc), "fist_over_head_top_jet": float(hj[2] / headj),
                      "fist_lateral_x_car_m": float(hc[0] - MC[ic]["TORSO"][0, 3]), "fist_lateral_x_jet_x_sr_m": float((hj[0] - MJ[ij]["TORSO"][0, 3]) * SR)}
    # ---- seam
    if C["loop"]:
        P0 = np.concatenate([wpts(MC[0], PIVC, g, GV[g]) for g in ORDC]); P1 = np.concatenate([wpts(MC[-1], PIVC, g, GV[g]) for g in ORDC])
        r["loop_seam_cm"] = float(np.linalg.norm(P0 - P1, axis=1).max() * 100)
    r["_end_pose"] = None
    # ---- self-intersection, every key (or STEP), all vertices, both ways
    if SELFX:
        sx = {f"{a}|{b}": {"new_cm": 0.0, "t": None, "dir": None, "grow_cm": 0.0, "keys_over_3": 0} for a, b in PAIRS}
        for i in range(0, nc, STEP):
            res = selfx(MC[i])
            for k, (nw, gr, dr) in res.items():
                o = sx[k]
                if nw > o["new_cm"]:
                    o.update(new_cm=round(nw, 2), t=round(tc[i], 4), dir=dr)
                o["grow_cm"] = round(max(o["grow_cm"], gr), 2)
                if nw > 3.0:
                    o["keys_over_3"] += 1
        r["selfx"] = {k: v for k, v in sx.items() if v["new_cm"] > 0 or v["grow_cm"] > 0.5}
        r["selfx_keys_measured"] = len(range(0, nc, STEP))
    if clip in ("A_LandRoll", "A_Run"):
        np.save(f"{OUT}/endpose_{clip}.npy", np.stack([np.concatenate([wpts(MC[0], PIVC, g, GV[g]) for g in ORDC]),
                                                       np.concatenate([wpts(MC[-1], PIVC, g, GV[g]) for g in ORDC])]))
    r["seconds"] = round(time.time() - t0, 1)
    RES[clip] = r
    json.dump({**{k: v for k, v in RES.items() if not k.startswith("A_")}, clip: r}, open(f"{OUT}/recheck_{clip}.json", "w"), indent=1, default=float)
    print("DONE", clip, r["seconds"], flush=True)
if os.path.exists(f"{OUT}/endpose_A_LandRoll.npy") and os.path.exists(f"{OUT}/endpose_A_Run.npy"):
    a = np.load(f"{OUT}/endpose_A_LandRoll.npy")[1]; b = np.load(f"{OUT}/endpose_A_Run.npy")[0]
    print("JUNCTION LandRoll.end->Run.start cm", float(np.linalg.norm(a - b, axis=1).max() * 100))
