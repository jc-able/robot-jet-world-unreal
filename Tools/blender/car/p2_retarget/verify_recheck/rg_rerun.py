"""retarget_groups.py (lambo_p2, SPEC_LAMBO 2.9 / 6.1 P2) - retarget the jet's clips onto the Miami Blue car robot at the
GROUP-BONE level and measure the 2.9 risk table.

Inputs (all read-only; the chain files are the copies in SourceArt/car/p2_retarget/chain_copy, sha256 in SHA256SUMS.txt):
  work/jet_<clip>.npz      the jet's shipped clip (jet_extract.py: RIG_WORLD + 17 group local quats per 120 fps key)
  work/rest.npz            rest vertices (chain units) of the car robot's 22 groups (REAL parts.glb) and the jet's 17
  chain_copy/.../rig.json  car pivots + parents (UPPERARM's parent is TORSO); configs/car.json (H = 4.891 m)
  the jet's sidecars (SourceArt/character/{clips,loco}/<clip>.json) and loco_lib (solve_leg, knee_pole; globals patched to
  the car rig in THIS process only, the file is never written)
Mapping (2.9):
  s_r = hip_car / hip_jet (THIGH pivot above the lowest sole vertex, both measured); k = sqrt(s_r)
  times x k (key count rounded, loops exact: k' = dur_car / dur_jet is used for times, carriers and events)
  carrier x s_r / k' (= x sqrt(s_r) up to rounding; keeps planted feet planted), lengths x s_r
  TORSO, HEAD: the jet's world rotation; arms: world rotation = jet world rotation @ A_g, A_g = rest swing of the car's
  segment onto the jet's (per side: UPPERARM shoulder->elbow, FOREARM elbow->wrist, HAND wrist->hand centroid)
  legs: loco_lib.solve_leg + knee_pole on the jet's sole track x s_r (the point under the ankle; height so the car foot's
  lowest vertex follows the jet foot's lowest vertex x s_r), foot = the jet's foot world rotation @ A_FOOT
  HOOD, ROOF, SHOULDER, FWHEEL, RWHEEL held at rest (local identity); CANOPY, WING dropped
  ground: a per-key body lift (+-3-key ease) so no non-limb vertex goes below z 0 and, where the jet's body touches the
  ground, the car's lowest non-limb vertex is on z 0 (p2_fix; legs re-solved, feet stay)
  knee pole: the jet's own knee direction at every key, carried onto the car's hip-ankle line (p2_fix)
  events x k', foot_flat recomputed (car FOOT lowest vertex within 5 cm of z 0)
Writes SourceArt/car/p2_retarget/clips/<clip>.json and checks/<clip>_checks.json (+ checks/summary.json).
  memgate.py run --need 4 -- Blender -b --factory-startup --python retarget_groups.py -- [A_Idle ...]
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, sys, os, json, math, time
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree

RJW = f"{RJ_ROOT}"
P2 = os.path.join(RJW, "SourceArt", "car", "p2_retarget")
CC = os.path.join(P2, "chain_copy")
WORK = os.path.join(P2, "work")
OUTC = os.path.join(RJW, "Tools/blender/car/p2_retarget/verify_recheck/rerun_clips"); OUTK = os.path.join(RJW, "Tools/blender/car/p2_retarget/verify_recheck/rerun_checks")
os.makedirs(OUTC, exist_ok=True); os.makedirs(OUTK, exist_ok=True)
SRC = {"A_Idle": "loco", "A_Walk": "loco", "A_PunchCross_R": "loco", "A_Run": "clips", "A_LandRoll": "clips"}
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CLIPS = [a for a in argv if a in SRC] or ["A_Idle", "A_Walk", "A_Run", "A_PunchCross_R", "A_LandRoll"]
FPS = 120
T0 = time.time()

# ------------------------------------------------------------------------------------------------ rigs
JR = json.load(open(os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata/rig.json")))
CR = json.load(open(os.path.join(CC, "blockout/chain/fitdata/rig.json")))
CFG = json.load(open(os.path.join(CC, "configs/car.json")))
S_J, S_C = 8.0, float(CFG["car"]["H_m"])
PIV_J = {g: Vector(v) for g, v in JR["pivots"].items()}; PAR_J = JR["parent"]
PIV_C = {g: Vector(v) for g, v in CR["pivots"].items()}; PAR_C = CR["parent"]
ORD_J = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R",
         "HAND_R", "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
ORD_C = CFG["groups"]["order"]
REST = np.load(os.path.join(WORK, "rest.npz"))
VJ = {g: REST["jet__" + g] for g in ORD_J}
VC = {g: REST["car__" + g] for g in ORD_C}
POD_FOLLOW = float(os.environ.get("P2_POD_FOLLOW", "0"))
FOOT_LOCK = os.environ.get("P2_FOOT_LOCK", "1") == "1"
JBLEND = 36
REACH_DROP = os.environ.get("P2_REACH_DROP", "1") == "1"   # lower the body where a locked foot is out of the car leg's reach
ABDUCT = float(os.environ.get("P2_ABDUCT", "0"))              # deg: whole arm swung outward in the TORSO frame (0 = literal)      # 0 = spec 2.9 literal (pods held at rest)
TAG = os.environ.get("P2_TAG", "")
# p2_fix (review p2_review.json): ONE continuous knee-pole source = the jet's own knee direction at every key (the jet's legs
# bend >= 17 deg in all five clips, so it is always defined). "mix" = the old knee_pole with a hard switch to the jet's
# direction past 45 deg (it popped the knee in A_LandRoll).
POLE = os.environ.get("P2_POLE", "jet")
# p2_fix: body lift per key with a short ease (+-3 keys) that also KEEPS CONTACT: where the jet's body touches the ground
# (its lowest non-limb vertex x s_r <= 2 cm) the car's lowest non-limb vertex is put on z 0. "max12" = the old +-12-key max
# filter + Gaussian (it held 23 cm through the roll, so the car floated while the jet rolled on its wing).
LIFT_MODE = os.environ.get("P2_LIFT", "contact")
NEW = ["HOOD", "ROOF", "SHOULDER_L", "SHOULDER_R", "FWHEEL_L", "FWHEEL_R", "RWHEEL_L", "RWHEEL_R"]
SOLE_J = float(min(VJ["FOOT_L"][:, 2].min(), VJ["FOOT_R"][:, 2].min()))
SOLE_C = float(min(VC["FOOT_L"][:, 2].min(), VC["FOOT_R"][:, 2].min()))
HIP_J = ((PIV_J["THIGH_L"].z + PIV_J["THIGH_R"].z) / 2 - SOLE_J) * S_J
HIP_C = ((PIV_C["THIGH_L"].z + PIV_C["THIGH_R"].z) / 2 - SOLE_C) * S_C
S_R = HIP_C / HIP_J
S_SPEC = S_C / 8.0
K = math.sqrt(S_R)
MIDHIP_J = (PIV_J["THIGH_L"] + PIV_J["THIGH_R"]) / 2
MIDHIP_C = (PIV_C["THIGH_L"] + PIV_C["THIGH_R"]) / 2
rng = np.random.default_rng(7)


def sub(V, n):
    return V if len(V) <= n else V[rng.choice(len(V), n, replace=False)]


VCs = {g: sub(VC[g], 500) for g in ORD_C}                      # samples for ground / junction measures
VJs = {g: sub(VJ[g], 500) for g in ORD_J}


def centroid(V):
    return Vector(V.mean(0).tolist())


def seg_dirs(PIV, V, s):
    return {f"UPPERARM_{s}": (PIV[f"FOREARM_{s}"] - PIV[f"UPPERARM_{s}"]).normalized(),
            f"FOREARM_{s}": (PIV[f"HAND_{s}"] - PIV[f"FOREARM_{s}"]).normalized(),
            f"HAND_{s}": (centroid(V[f"HAND_{s}"]) - PIV[f"HAND_{s}"]).normalized()}


def foot_fwd(PIV, V, s):
    """heel -> toe direction of a foot's sole (lowest 15 % of its vertices), horizontal"""
    F = V[f"FOOT_{s}"]; z0 = F[:, 2].min(); lo = F[F[:, 2] < z0 + 0.15 * (F[:, 2].max() - z0)]
    a = lo[np.argmin(lo[:, 1])]; b = lo[np.argmax(lo[:, 1])]
    d = Vector((a - b).tolist()); d.z = 0.0
    return d.normalized()


DIR_J, DIR_C, A_G = {}, {}, {}
for s in "LR":
    DIR_J.update(seg_dirs(PIV_J, VJ, s)); DIR_C.update(seg_dirs(PIV_C, VC, s))
    DIR_J[f"FOOT_{s}"] = foot_fwd(PIV_J, VJ, s); DIR_C[f"FOOT_{s}"] = foot_fwd(PIV_C, VC, s)
for g in DIR_C:
    A_G[g] = DIR_C[g].rotation_difference(DIR_J[g])          # car rest dir -> jet rest dir (swing)
if os.environ.get("P2_ARM_AG", "1") == "0":
    # P12 option probe (p2_fix): arms copy the jet's rotation DELTA from rest (A_g = identity), so at the jet's rest pose the
    # car's arm sits at its OWN rest, clear of the pod wheel; the arm-direction row then reads the A_g swing (9-38 deg)
    for g in list(A_G):
        if not g.startswith("FOOT"):
            A_G[g] = Quaternion((1, 0, 0, 0))
A_DEG = {g: round(math.degrees(q.angle), 2) for g, q in A_G.items()}
# point under the ankle on the sole plane, and the ik_foot point (lowest sole verts' centre, rigid on FOOT), chain units
UNDER_J = {s: Vector((PIV_J[f"FOOT_{s}"].x, PIV_J[f"FOOT_{s}"].y, SOLE_J)) for s in "LR"}
UNDER_C = {s: Vector((PIV_C[f"FOOT_{s}"].x, PIV_C[f"FOOT_{s}"].y, SOLE_C)) for s in "LR"}


def ikfoot_rest(V, s, sole, S):
    F = V[f"FOOT_{s}"]; lo = F[F[:, 2] < F[:, 2].min() + 0.02 / S]          # rj: lowest sole verts within 2 cm
    c = lo.mean(0); return Vector((c[0], c[1], sole))


IKF_C = {s: ikfoot_rest(VC, s, SOLE_C, S_C) for s in "LR"}
IKF_J = {s: ikfoot_rest(VJ, s, SOLE_J, S_J) for s in "LR"}
assert (PIV_C["TORSO"] - MIDHIP_C).length < 1e-6

# ------------------------------------------------------------------------------------------------ loco_lib on the car rig
sys.path.insert(0, os.path.join(RJW, "Tools", "blender", "loco"))
import loco_lib as LL                                           # read-only import; module globals patched below
LL.S = S_C
LL.PIV = {g: Vector(v) for g, v in PIV_C.items()}
LL.PAR = dict(PAR_C)
LL.ORDER = list(ORD_C)
LL.LEG = {}
for _s in "LR":
    H_, K_, A_ = PIV_C[f"THIGH_{_s}"], PIV_C[f"SHIN_{_s}"], PIV_C[f"FOOT_{_s}"]
    d1 = (K_.y - H_.y, K_.z - H_.z); d2 = (A_.y - K_.y, A_.z - K_.z)
    LL.LEG[_s] = dict(H=H_, K=K_, A=A_, L1=math.hypot(*d1), L2=math.hypot(*d2), th1=math.atan2(d1[0], -d1[1]),
                      th2=math.atan2(d2[0], -d2[1]))


LL.ARM = {}
for _s in "LR":
    sh, el, wr = PIV_C[f"UPPERARM_{_s}"], PIV_C[f"FOREARM_{_s}"], PIV_C[f"HAND_{_s}"]
    a1, a2 = el - sh, wr - el
    LL.ARM[_s] = dict(a1=a1, a2=a2, L1=a1.length, L2=a2.length, n=a1.cross(a2).normalized())
POD_TL_ARM = {s: PIV_C[f"UPPERARM_{s}"] - PIV_C[f"SHOULDER_{s}"] for s in "LR"}


def fk(PIV, PAR, ORD, S, wloc, ql, tl=None):
    """world matrices (m, with the xS) from RIG_WORLD location + group local quats {g: Quaternion} (+ optional local
    translation offsets {g: Vector chain units}, used only by the shoulder pods when they follow the arm)"""
    Mw = Matrix.Translation(Vector(wloc)) @ Matrix.Scale(S, 4)
    M = {}
    for g in ORD:
        p = PAR[g]
        loc = PIV[g] - (PIV[p] if p else Vector((0, 0, 0)))
        if tl and g in tl:
            loc = loc + tl[g]
        M[g] = (Mw if p is None else M[p]) @ Matrix.Translation(loc) @ ql[g].to_matrix().to_4x4()
    return M


def pts_world(M, PIV, g, V):
    A = np.array(M[g]); return (V - np.array(PIV[g][:])) @ A[:3, :3].T + A[:3, 3]


def wrot(M, g):
    return M[g].to_quaternion().normalized()


def ypr_of(q):
    e = q.to_euler("YXZ")
    return math.degrees(e.z), math.degrees(e.x), math.degrees(e.y)


# ------------------------------------------------------------------------------------------------ jet sampling
def load_jet(clip):
    d = np.load(os.path.join(WORK, f"jet_{clip}.npz"))
    side = json.load(open(os.path.join(RJW, "SourceArt", "character", SRC[clip], clip + ".json")))
    assert np.allclose(d["rw"][:, 0], 1.0, atol=1e-6), "RIG_WORLD rotates: not handled"
    return d, side


def jet_at(d, x):
    """jet pose at fractional key x: (wloc rel root Vector, {g: Quaternion local})"""
    n = len(d["t"]); x = min(max(x, 0.0), n - 1.0); i = int(math.floor(x)); u = x - i; j = min(i + 1, n - 1)
    w = Vector((d["wloc"][i] * (1 - u) + d["wloc"][j] * u).tolist())
    q = {}
    for k, g in enumerate(ORD_J):
        qa, qb = Quaternion(d["q"][i, k]), Quaternion(d["q"][j, k])
        q[g] = qa.slerp(qb, u) if u > 1e-9 else qa
    return w, q


# ------------------------------------------------------------------------------------------------ the retarget
def foot_low_offset(qf, s):
    """z of the car foot's lowest vertex relative to its under-ankle sole point, for foot world rotation qf (m)"""
    R = qf.to_matrix()
    V = (VC[f"FOOT_{s}"] - np.array(UNDER_C[s][:])) * S_C
    return float((V @ np.array(R).T)[:, 2].min())


def jet_foot_low(MJ, s):
    return float(pts_world(MJ, PIV_J, f"FOOT_{s}", VJ[f"FOOT_{s}"])[:, 2].min())


def hand_low(MC, s):
    return float(pts_world(MC, PIV_C, f"HAND_{s}", VC[f"HAND_{s}"])[:, 2].min())


def jet_hand_low(MJ, s):
    return float(pts_world(MJ, PIV_J, f"HAND_{s}", VJ[f"HAND_{s}"])[:, 2].min())


def solve_frame(wj, qj, lift, flat, pole_stats, lock=None, arm_fix=True, drop=0.0):
    """one car pose from one jet pose. lock = {side: (x, y, w)} root-relative sole-point XY override with weight.
    Returns (wloc_car, {g: local quat}, MJ, MC, info, tl)"""
    MJ = fk(PIV_J, PAR_J, ORD_J, S_J, wj, qj)
    QJ = {g: wrot(MJ, g) for g in ORD_J}
    # body: car mid-hip = jet mid-hip x s_r (+ lift)
    hipj = MJ["TORSO"] @ (MIDHIP_J - PIV_J["TORSO"])
    hipc = hipj * S_R + Vector((0, 0, lift - drop))
    QC = {"TORSO": QJ["TORSO"], "HEAD": QJ["HEAD"]}
    for s in "LR":
        ab = QJ["TORSO"] @ Quaternion((0, 1, 0), math.radians(-ABDUCT if s == "L" else ABDUCT)) @ QJ["TORSO"].inverted()
        for g in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}"):
            QC[g] = (ab @ QJ[g] @ A_G[g]).normalized()
    ql = {}
    for g in ORD_C:
        p = PAR_C[g]
        if g in QC:
            Qp = Quaternion((1, 0, 0, 0)) if p is None else QC[p]
            ql[g] = (Qp.inverted() @ QC[g]).normalized()
        else:
            ql[g] = Quaternion((1, 0, 0, 0))
    wloc = hipc - S_C * MIDHIP_C                                  # car TORSO pivot == mid-hip (asserted), no RIG_WORLD rotation
    pose = {g: (PIV_C[g] - (PIV_C[PAR_C[g]] if PAR_C[g] else Vector((0, 0, 0))), ql[g]) for g in ORD_C}
    info = {"ik_err": 0.0, "arm_fix_cm": {"L": 0.0, "R": 0.0}}
    # arms: hands never below the ground; where the jet's hand is near the ground the car's hand follows its height x s_r
    if arm_fix:
        M0 = LL.fk(pose, wloc)
        for s in "LR":
            hj = max(jet_hand_low(MJ, s) * S_R, 0.0)
            hc = hand_low(M0, s)
            w = 1.0 if hj < 0.05 else (0.0 if hj > 0.30 else 1.0 - LL.smooth((hj - 0.05) / 0.25))
            dz = w * (hj - hc)
            if hc + dz < 0.0:
                dz = -hc
            if abs(dz) > 0.002:
                sh = M0[f"UPPERARM_{s}"].translation; el = M0[f"FOREARM_{s}"].translation; wr = M0[f"HAND_{s}"].translation
                ax = (wr - sh).normalized(); pole = (el - sh) - ax * (el - sh).dot(ax)
                pole = pole.normalized() if pole.length > 1e-6 else Vector((0, -1, 0))
                LL.arm_ik(pose, s, wr + Vector((0, 0, dz)), pole, wrot(M0, f"HAND_{s}"), wloc)
                info["arm_fix_cm"][s] = round(dz * 100, 2)
                M0 = LL.fk(pose, wloc)
    for s in "LR":
        qf = (QJ[f"FOOT_{s}"] @ A_G[f"FOOT_{s}"]).normalized()
        under_j = MJ[f"FOOT_{s}"] @ (UNDER_J[s] - PIV_J[f"FOOT_{s}"])
        tgt = under_j * S_R
        if lock and s in lock:
            # the lock holds the ik_foot point (lowest sole verts' centre, rigid on FOOT); convert to the under-ankle point
            x_, y_, w_ = lock[s]
            off = qf.to_matrix() @ ((IKF_C[s] - UNDER_C[s]) * S_C)
            tgt.x = tgt.x * (1 - w_) + (x_ - off.x) * w_; tgt.y = tgt.y * (1 - w_) + (y_ - off.y) * w_
        # height: car foot's lowest vertex follows the jet foot's lowest vertex x s_r, never below the ground
        zl_target = max(jet_foot_low(MJ, s) * S_R, 0.0)
        tgt.z = zl_target - foot_low_offset(qf, s)
        ank = tgt + qf.to_matrix() @ ((PIV_C[f"FOOT_{s}"] - UNDER_C[s]) * S_C)
        e = qf.to_euler("YXZ")
        hipw = LL.hip_world(pose, s, wloc)
        v = ank - hipw; Rm = 0.995 * (LL.LEG[s]["L1"] + LL.LEG[s]["L2"]) * S_C; vh2 = v.x * v.x + v.y * v.y
        info.setdefault("drop", 0.0)
        if v.length > Rm and vh2 < Rm * Rm:
            info["drop"] = max(info["drop"], abs(v.z) - math.sqrt(Rm * Rm - vh2))
        pole = LL.knee_pole(s, hipw, ank, planted=flat[s])
        hj = MJ[f"THIGH_{s}"].translation; kj = MJ[f"SHIN_{s}"].translation; aj = MJ[f"FOOT_{s}"].translation
        ax = (aj - hj).normalized(); kd = (kj - hj) - ax * (kj - hj).dot(ax)
        bend = math.degrees((kj - hj).angle(aj - kj)) if (kj - hj).length > 1e-9 and (aj - kj).length > 1e-9 else 0.0
        if POLE == "jet":
            assert kd.length > 1e-4 and bend > 8.0, f"jet knee straight (bend {bend:.1f}): no jet pole"
            # carried onto the car's own hip-ankle line by the minimal rotation (jet line -> car line), so the pole stays
            # perpendicular to the car's leg even where the car's shorter leg folds more than the jet's
            axc = (ank - hipw).normalized()
            pole = (ax.rotation_difference(axc) @ kd).normalized(); pole_stats["jet_pole"] += 1
        elif kd.length > 1e-4 and bend > 8.0:
            kd.normalize()
            if math.degrees(pole.angle(kd)) > 45.0:
                pole = kd; pole_stats["jet_pole"] += 1
        pole_stats["n"] += 1
        err = LL.solve_leg(pose, s, ank, math.degrees(e.x), wloc, foot_yaw=math.degrees(e.z), pole=pole)
        info["ik_err"] = max(info["ik_err"], err)
        Mtmp = LL.fk(pose, wloc)
        Qshin = wrot(Mtmp, f"SHIN_{s}")
        pose[f"FOOT_{s}"] = (pose[f"FOOT_{s}"][0], (Qshin.inverted() @ qf).normalized())
    for g in ORD_C:
        ql[g] = pose[g][1]
    # shoulder pods: follow the upper arm's swing by POD_FOLLOW about the ARM's pivot (rotation + the matching offset)
    tl = {}
    if POD_FOLLOW > 0:
        for s in "LR":
            qw = Quaternion((1, 0, 0, 0)).slerp(ql[f"UPPERARM_{s}"], POD_FOLLOW)
            ql[f"SHOULDER_{s}"] = qw
            tl[f"SHOULDER_{s}"] = POD_TL_ARM[s] - qw.to_matrix() @ POD_TL_ARM[s]
    MC = fk(PIV_C, PAR_C, ORD_C, S_C, wloc, ql, tl)
    return wloc, ql, MJ, MC, info, tl


def car_min_z(MC, groups):
    return min(float(pts_world(MC, PIV_C, g, VCs[g])[:, 2].min()) for g in groups)


def smooth_lift(d, loop, w=12, sig=5.0):
    n = len(d)
    if d.max() <= 0:
        return d
    mode = "wrap" if loop else "edge"
    pad = w + int(4 * sig)
    x = np.pad(d, pad, mode=mode)
    mx = np.array([x[i - w:i + w + 1].max() for i in range(pad, pad + n)])
    x2 = np.pad(mx, int(4 * sig), mode=mode)
    ker = np.exp(-0.5 * (np.arange(-int(4 * sig), int(4 * sig) + 1) / sig) ** 2); ker /= ker.sum()
    g = np.convolve(x2, ker, mode="valid")
    return np.maximum(g, d)


def ease_lift(tgt, bound, contact, loop, w=3, sig=float(os.environ.get("P2_LIFT_SIG", "1.5"))):
    """p2_fix: per-key body lift. tgt = the wanted lift: on contact keys the one that puts the lowest non-limb vertex on z 0,
    elsewhere max(0, the one that keeps it above z 0). Non-contact keys take a +-w-key max over the NON-contact targets (no
    sinking next to a peak, and no pre-lift from a contact window), contact keys their own value, then a short Gaussian.
    bound = the lift that puts the lowest non-limb vertex exactly on z 0: the result never goes below it (nothing sinks), so
    a float can only come from the short ease, and a lowered body (negative lift in a contact window) eases back to 0."""
    n = len(tgt)
    mode = "wrap" if loop else "edge"
    nc_t = np.where(contact, -np.inf, tgt)
    x = np.pad(nc_t, w, mode=mode)
    mx = np.array([tgt[i] if contact[i] else x[i:i + 2 * w + 1].max() for i in range(n)])
    r = int(4 * sig) + 1
    ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); ker /= ker.sum()
    g = np.convolve(np.pad(mx, r, mode=mode), ker, mode="valid")
    return np.maximum(g, bound)


JET_BODY = [g for g in ORD_J if not g.startswith(("FOOT", "HAND", "FOREARM", "UPPERARM"))]
CAR_BODY = [g for g in ORD_C if not g.startswith(("FOOT", "HAND", "FOREARM", "UPPERARM"))]


def jet_body_low(MJ):
    return min(float(pts_world(MJ, PIV_J, g, VJs[g])[:, 2].min()) for g in JET_BODY)


def intervals(flags, t):
    iv, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and flags[j + 1]:
                j += 1
            iv.append([round(float(t[i]), 5), round(float(t[j]), 5)]); i = j + 1
        else:
            i += 1
    return iv


def in_iv(t, ivs):
    return any(a - 1e-9 <= t <= b + 1e-9 for a, b in ivs)


# ------------------------------------------------------------------------------------------------ self-intersection (signed)
TR = np.load(os.path.join(CC, "blockout/chain/fitdata/tris_43.npz"))
MEM = json.load(open(os.path.join(CC, "blockout/robot_part_membership.json")))
_gof = {p: g for g, ps in MEM.items() for p in ps}
_fg = np.array([_gof[str(TR["part_names"][i])] for i in TR["face_part"]])
BVH, GV = {}, {}
for g in ["SHOULDER_L", "SHOULDER_R", "UPPERARM_L", "UPPERARM_R", "RWHEEL_L", "RWHEEL_R", "FOREARM_L", "FOREARM_R", "HEAD", "HOOD"]:
    F = TR["F"][_fg == g]; vi, inv = np.unique(F.ravel(), return_inverse=True)
    V = TR["V"][vi]; GV[g] = V
    BVH[g] = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(f) for f in inv.reshape(-1, 3).tolist()])
GVS = {g: sub(GV[g], 400) for g in GV}
PAIRS = [("SHOULDER_L", "UPPERARM_L"), ("SHOULDER_R", "UPPERARM_R"), ("RWHEEL_L", "RWHEEL_R"),
         ("SHOULDER_L", "FOREARM_L"), ("SHOULDER_R", "FOREARM_R"), ("SHOULDER_L", "HEAD"), ("SHOULDER_R", "HEAD"),
         ("SHOULDER_L", "HOOD"), ("SHOULDER_R", "HOOD")]


TRI = {}
for g in GV:
    F = TR["F"][_fg == g]
    TRI[g] = (TR["V"][F[:, 0]], TR["V"][F[:, 1]], TR["V"][F[:, 2]])


def gwn(g, P):
    """generalized winding number of points P (chain units, g's rest frame) w.r.t. group g's triangles (robust for the
    imperfect Tripo shells; |w| > 0.5 = inside)"""
    A, B, C = TRI[g]
    out = np.zeros(len(P))
    for i0 in range(0, len(P), 100):
        p = P[i0:i0 + 100][:, None, :]
        a, b, c = A[None] - p, B[None] - p, C[None] - p
        la, lb, lc = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2), np.linalg.norm(c, axis=2)
        num = np.einsum("ijk,ijk->ij", a, np.cross(b, c))
        den = la * lb * lc + np.einsum("ijk,ijk->ij", a, b) * lc + np.einsum("ijk,ijk->ij", b, c) * la + np.einsum("ijk,ijk->ij", c, a) * lb
        out[i0:i0 + 100] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


def _sd(MC, x, y):
    """signed distance (chain units; < 0 inside x by the winding number) of y's fixed vertex samples to x's surface"""
    T = MC[x].inverted() @ MC[y]
    A = np.array(T)
    P = (GVS[y] - np.array(PIV_C[y][:])) @ A[:3, :3].T + A[:3, 3] + np.array(PIV_C[x][:])
    inside = np.abs(gwn(x, P)) > 0.5
    out = np.zeros(len(P))
    for i, p in enumerate(P):
        loc, nrm, idx, dist = BVH[x].find_nearest(Vector(p.tolist()))
        out[i] = -dist if inside[i] else dist
    return out


def penetration(MC, a, b, rest=None):
    """(deepest vertex inside the other group's surface, deepest NEW one = outside at rest), metres, both directions"""
    tot, new = 0.0, 0.0
    for x, y in ((a, b), (b, a)):
        sd = _sd(MC, x, y)
        if (sd < 0).any():
            tot = max(tot, float(-sd.min()) * S_C)
        if rest is not None:
            r = rest[(x, y)]
            m = (sd < 0) & (r > -0.002)
            if m.any():
                new = max(new, float(-sd[m].min()) * S_C)
    return tot, new


# ------------------------------------------------------------------------------------------------ per clip
SUMMARY = {"s_r": S_R, "s_spec": S_SPEC, "k": K, "hip_jet_m": HIP_J, "hip_car_m": HIP_C, "sole_z": [SOLE_J, SOLE_C],
           "A_g_deg": A_DEG, "clips": {}}
POSES_END = {}
for clip in CLIPS:
    tc = time.time()
    d, side = load_jet(clip)
    nj = len(d["t"]); dur_j = (nj - 1) / FPS
    nc = int(round(dur_j * K * FPS)) + 1
    dur_c = (nc - 1) / FPS
    kk = dur_c / dur_j
    xs = np.arange(nc) / (nc - 1) * (nj - 1)                    # jet key per car key
    tcar = np.arange(nc) / FPS
    v_j = float(side["carrier_speed"]); v_c = v_j * S_R / kk
    loop = bool(side["loop"])
    phases = side["phases"]
    jet_ff = side["foot_flat"]
    # planted flags for knee_pole from the jet's foot_flat
    flat = [{s: in_iv(x / FPS, jet_ff[s]) for s in "LR"} for x in xs]
    pole_stats = {"n": 0, "jet_pole": 0}
    lift = np.zeros(nc); drop = np.zeros(nc)
    ff_map0 = {s: [[a * kk, b * kk] for a, b in jet_ff[s]] for s in "LR"}
    carrier_c0 = np.stack([np.zeros(nc), -v_c * tcar, np.zeros(nc)], 1)
    locks = [dict() for _ in range(nc)]
    stale = False
    jcontact = None
    for it in range(int(os.environ.get("P2_ITERS", "10"))):
        LL.IK_CLAMPS.clear()
        F = [solve_frame(*jet_at(d, xs[i]), lift[i], flat[i], pole_stats, locks[i], drop=drop[i]) for i in range(nc)]
        stale = False
        if it == 0 and FOOT_LOCK:
            # foot locks: inside the car's foot_flat (jet lock windows x k' AND the 5 cm rule) the sole point under the ankle
            # is held at its mean world XY; 6-key smoothstep blends outside each interval
            for s in "LR":
                low = np.array([float(pts_world(f[3], PIV_C, f"FOOT_{s}", VC[f"FOOT_{s}"])[:, 2].min()) for f in F])
                fl = (low < 0.05) & np.array([in_iv(t_, ff_map0[s]) for t_ in tcar])
                und = np.array([list(f[3][f"FOOT_{s}"] @ (IKF_C[s] - PIV_C[f"FOOT_{s}"])) for f in F])
                wxy = und[:, :2] + carrier_c0[:, :2]
                for a_, b_ in intervals(fl.tolist(), tcar):
                    i0, i1 = int(round(a_ * FPS)), int(round(b_ * FPS))
                    m = wxy[i0:i1 + 1].mean(0)
                    for i in range(max(0, i0 - 6), min(nc, i1 + 7)):
                        w_ = 1.0 if i0 <= i <= i1 else LL.smooth(1.0 - (i0 - i if i < i0 else i - i1) / 7.0)
                        prev = locks[i].get(s)
                        if prev is None or prev[2] < w_:
                            locks[i][s] = (float(m[0] - carrier_c0[i, 0]), float(m[1] - carrier_c0[i, 1]), w_)
            continue
        nonfoot = CAR_BODY
        mz = np.array([car_min_z(f[3], nonfoot) for f in F])
        deficit = np.maximum(0.0, -mz)
        need = np.array([f[4].get("drop", 0.0) for f in F]) if REACH_DROP else np.zeros(nc)
        if LIFT_MODE == "contact":
            if jcontact is None:
                jcontact = np.array([jet_body_low(f[2]) * S_R <= 0.02 for f in F])
            bound = lift - mz
            req = np.where(jcontact, bound, np.maximum(bound, 0.0))
            # a body that never needs lifting and never touches keeps lift 0 (Idle/Walk/Run/Punch)
            new_lift = ease_lift(req, bound, jcontact, loop) if (deficit.max() >= 0.003 or np.abs(lift).max() > 0 or
                                                          (jcontact & (mz > 0.02)).any()) else lift
            lift_ok = float(np.abs(new_lift - lift).max()) < 0.003
            if lift_ok and need.max() < 0.003:
                print("LIFT_CONVERGED", clip, "iteration", it, flush=True)
                break
            lift = new_lift
        else:
            if deficit.max() < 0.003 and need.max() < 0.003:
                break
            if deficit.max() >= 0.003:
                lift = smooth_lift(lift + deficit, loop)
        if need.max() >= 0.003:
            drop = smooth_lift(drop + need, loop)
        stale = True
    if stale:
        LL.IK_CLAMPS.clear()
        F = [solve_frame(*jet_at(d, xs[i]), lift[i], flat[i], pole_stats, locks[i], drop=drop[i]) for i in range(nc)]
    clamps = list(LL.IK_CLAMPS)
    # junction: the jet's LandRoll ends exactly on A_Run's first key (anchor 'both' + lift). The car's per-clip body
    # tracks differ at that key (A_Run's reach drop wraps around its loop), so the LandRoll's reach drop is ramped over its
    # last JBLEND keys to A_Run's key-0 value and the legs are re-solved (feet targets unchanged, so no new slide)
    jblend = None
    run_json = os.path.join(OUTC, "A_Run" + TAG + ".json")
    if clip == "A_LandRoll" and os.path.exists(run_json):
        rr = json.load(open(run_json))
        d_run0 = rr["reach_drop_cm"][0] / 100.0; l_run0 = rr["lift_cm"][0] / 100.0
        for i in range(nc - JBLEND, nc):
            w_ = LL.smooth((i - (nc - 1 - JBLEND)) / JBLEND)
            drop[i] = drop[i] * (1 - w_) + d_run0 * w_; lift[i] = lift[i] * (1 - w_) + l_run0 * w_
        LL.IK_CLAMPS.clear()
        F = [solve_frame(*jet_at(d, xs[i]), lift[i], flat[i], pole_stats, locks[i], drop=drop[i]) for i in range(nc)]
        clamps = list(LL.IK_CLAMPS)
        jblend = {"keys": JBLEND, "reach_drop_ramped_to_cm": round(d_run0 * 100, 3), "into": "A_Run" + TAG + " key 0"}
    # ------------------------------------------------------------------ measures
    ground = np.array([any(p["t0"] - 1e-9 <= x / FPS <= p["t1"] + 1e-9 and p["kind"] == "ground" for p in phases) for x in xs])
    MJs = [f[2] for f in F]; MCs = [f[3] for f in F]
    carrier_c = np.stack([np.zeros(nc), -v_c * tcar, np.zeros(nc)], 1)
    carrier_j = np.stack([np.zeros(nc), -v_j * xs / FPS, np.zeros(nc)], 1)
    # arm directions
    arm_dev, arm_dev_free = {}, {}
    fixed = {s: np.array([abs(f[4]["arm_fix_cm"][s]) > 0 for f in F]) for s in "LR"}
    for g in [f"{a}_{s}" for s in "LR" for a in ("UPPERARM", "FOREARM", "HAND")]:
        dev = np.array([math.degrees((wrot(mc, g) @ DIR_C[g]).angle(wrot(mj, g) @ DIR_J[g])) for mc, mj in zip(MCs, MJs)])
        arm_dev[g] = round(float(dev.max()), 3)
        fr_ = ~fixed[g[-1]]
        arm_dev_free[g] = round(float(dev[fr_].max()), 3) if fr_.any() else None
    arm_fix = {s: {"keys": int(fixed[s].sum()), "max_dz_cm": round(max(abs(f[4]["arm_fix_cm"][s]) for f in F), 2)} for s in "LR"}
    # feet: lowest vertex, foot_flat (5 cm rule), ik_foot drift
    foot_low = {s: np.array([float(pts_world(mc, PIV_C, f"FOOT_{s}", VC[f"FOOT_{s}"])[:, 2].min()) for mc in MCs]) for s in "LR"}
    jfoot_low = {s: np.array([jet_foot_low(mj, s) for mj in MJs]) for s in "LR"}
    ff_map = {s: [[a * kk, b * kk] for a, b in jet_ff[s]] for s in "LR"}
    ff5_c = {s: intervals(((foot_low[s] < 0.05) & ground).tolist(), tcar) for s in "LR"}
    ff_c = {s: intervals(((foot_low[s] < 0.05) & ground & np.array([in_iv(t_, ff_map[s]) for t_ in tcar])).tolist(), tcar)
            for s in "LR"}
    jff5 = {s: intervals(((jfoot_low[s] < 0.05) & ground).tolist(), xs / FPS) for s in "LR"}
    ikf_c = {s: np.array([list(mc[f"FOOT_{s}"] @ (IKF_C[s] - PIV_C[f"FOOT_{s}"])) for mc in MCs]) + carrier_c for s in "LR"}
    ikf_j = {s: np.array([list(mj[f"FOOT_{s}"] @ (IKF_J[s] - PIV_J[f"FOOT_{s}"])) for mj in MJs]) + carrier_j for s in "LR"}

    def drift(track, ivs, tt):
        worst = 0.0
        for a, b in ivs:
            m = (tt >= a - 1e-9) & (tt <= b + 1e-9)
            seg = track[m]
            if len(seg) > 1:
                worst = max(worst, float(np.linalg.norm(seg[:, :2] - seg[0, :2], axis=1).max()))
        return worst
    slide_c = {s: round(drift(ikf_c[s], ff_c[s], tcar) * 100, 3) for s in "LR"}
    # the same rule on the jet (its own 5 cm intervals and its shipped foot_flat), for reference
    slide_j5 = {s: round(drift(ikf_j[s], jff5[s], xs / FPS) * 100, 3) for s in "LR"}
    slide_j = {s: round(drift(ikf_j[s], jet_ff[s], xs / FPS) * 100, 3) for s in "LR"}
    # the car measured on the jet's shipped foot_flat mapped x k'
    slide_c_5 = {s: round(drift(ikf_c[s], ff5_c[s], tcar) * 100, 3) for s in "LR"}
    slide_c_map = {s: round(drift(ikf_c[s], ff_map[s], tcar) * 100, 3) for s in "LR"}
    # p2_fix: knee continuity. Hip-relative knee position step per key (car) vs 2 x the jet's step x s_r over the same key
    # (floor 2 cm), and the knee swivel rate about the hip-ankle line (deg/s, car time) vs the jet's
    def _swivel(M, s):
        h, k_, a = M[f"THIGH_{s}"].translation, M[f"SHIN_{s}"].translation, M[f"FOOT_{s}"].translation
        ax = (a - h).normalized(); off = (k_ - h) - ax * (k_ - h).dot(ax)
        fwd = wrot(M, "TORSO") @ Vector((0, -1, 0)); ref = fwd - ax * fwd.dot(ax)
        return math.degrees(math.atan2(ref.cross(off).dot(ax), ref.dot(off)))

    def _offv(M, s):
        h, k_, a = M[f"THIGH_{s}"].translation, M[f"SHIN_{s}"].translation, M[f"FOOT_{s}"].translation
        ax = (a - h).normalized(); return list((k_ - h) - ax * (k_ - h).dot(ax))

    def _turn(O):
        n_ = np.linalg.norm(O, axis=1); ok = (n_[1:] >= 0.10) & (n_[:-1] >= 0.10)
        c = np.einsum("ij,ij->i", O[1:], O[:-1]) / np.maximum(n_[1:] * n_[:-1], 1e-12)
        return np.where(ok, np.degrees(np.arccos(np.clip(c, -1, 1))), 0.0)
    knee = {}
    for s in "LR":
        kc = np.array([list(mc[f"SHIN_{s}"].translation - mc[f"THIGH_{s}"].translation) for mc in MCs])
        kj = np.array([list(mj[f"SHIN_{s}"].translation - mj[f"THIGH_{s}"].translation) for mj in MJs]) * S_R
        sc_ = np.linalg.norm(np.diff(kc, axis=0), axis=1) * 100; sj_ = np.linalg.norm(np.diff(kj, axis=0), axis=1) * 100
        ratio = sc_ / np.maximum(2.0 * sj_, 2.0)
        # knee-plane turn rate: the angle between consecutive knee offsets from the hip-ankle line (deg/s, car time),
        # counted where both offsets are >= 10 cm (x s_r for the jet); a torso-referenced swivel is degenerate in the roll
        oc = np.array([_offv(mc, s) for mc in MCs]); oj = np.array([_offv(mj, s) for mj in MJs]) * S_R
        rc = _turn(oc) * FPS; rj = _turn(oj) * FPS
        im = int(np.argmax(sc_)); ir = int(np.argmax(ratio))
        # a pop = a one-key kink: the knee's second difference (cm per key^2) against the jet's over the same +-1 keys
        ac = np.linalg.norm(kc[2:] - 2 * kc[1:-1] + kc[:-2], axis=1) * 100
        aj = np.linalg.norm(kj[2:] - 2 * kj[1:-1] + kj[:-2], axis=1) * 100
        ajw = np.maximum(np.maximum(aj, np.r_[aj[1:], aj[-1]]), np.r_[aj[0], aj[:-1]])
        pop = ac > 2.0 * ajw + 3.0
        knee[s] = {"step_max_cm": round(float(sc_.max()), 2), "step_max_key": im, "jet_step_there_cm": round(float(sj_[im]), 2),
                   "jet_step_max_cm": round(float(sj_.max()), 2), "ratio_max": round(float(ratio.max()), 3), "ratio_max_key": ir,
                   "keys_over": int((ratio > 1.0).sum()),
                   "kink_max_cm": round(float(ac.max()), 2), "kink_max_key": int(np.argmax(ac)) + 1,
                   "jet_kink_max_cm": round(float(aj.max()), 2), "pop_keys": [int(i) + 1 for i in np.nonzero(pop)[0]],
                   "turn_rate_max_dps": round(float(rc.max()), 0), "jet_turn_rate_max_dps": round(float(rj.max()), 0),
                   "turn_rate_max_key": int(np.argmax(rc)) + 1}
    # p2_fix: ground contact kept. Wherever the jet touches the ground (its lowest vertex x s_r <= 2 cm) the car's lowest
    # vertex must be within 2 cm of z 0 (a float the old ">= -2 cm" row could not see)
    jlow = np.array([min(float(pts_world(mj, PIV_J, g, VJs[g])[:, 2].min()) for g in ORD_J) for mj in MJs]) * S_R
    clow = np.array([car_min_z(mc, ORD_C) for mc in MCs])
    tch = jlow <= 0.02
    gap = np.where(tch, clow, -np.inf)
    contact = {"jet_touch_keys": int(tch.sum()), "car_float_max_cm": round(float(gap.max()) * 100, 2) if tch.any() else None,
               "car_float_max_t": round(float(tcar[int(np.argmax(gap))]), 4) if tch.any() else None,
               "keys_car_airborne_while_jet_touches": int((tch & (clow > 0.02)).sum()),
               # the same with a +-1 key (8 ms) tolerance at the contact hand-offs: the car touches at that key or a neighbour
               "keys_airborne_pm1key": int((tch & (np.minimum(np.minimum(clow, np.r_[clow[1:], clow[-1]]), np.r_[clow[0], clow[:-1]]) > 0.02)).sum()),
               "jet_body_contact_keys": int(jcontact.sum()) if jcontact is not None else None}
    low_sole = min(float(foot_low[s][ground].min()) for s in "LR")
    low_all = min(car_min_z(mc, ORD_C) for mc, g_ in zip(MCs, ground) if g_)
    # self-intersection (24 fps samples + the rest pose)
    rest_q = {g: Quaternion((1, 0, 0, 0)) for g in ORD_C}
    MRest = fk(PIV_C, PAR_C, ORD_C, S_C, Vector((0, 0, 0)), rest_q)
    REST_SD = {}
    for a, b in PAIRS:
        REST_SD[(a, b)] = _sd(MRest, a, b); REST_SD[(b, a)] = _sd(MRest, b, a)
    pen_rest = {f"{a}|{b}": round(penetration(MRest, a, b)[0] * 100, 2) for a, b in PAIRS}
    pen = {f"{a}|{b}": 0.0 for a, b in PAIRS}; pen_new = dict(pen)
    pen_t = {}
    for i in range(0, nc, 5):
        for a, b in PAIRS:
            v, vn = penetration(MCs[i], a, b, REST_SD)
            if v * 100 > pen[f"{a}|{b}"]:
                pen[f"{a}|{b}"] = round(v * 100, 2)
            if vn * 100 > max(pen_new[f"{a}|{b}"], 0.005):
                pen_new[f"{a}|{b}"] = round(vn * 100, 2); pen_t[f"{a}|{b}"] = round(tcar[i], 3)
    # lift stats
    chk = {"clip": clip, "pod_follow": POD_FOLLOW, "arm_abduct_deg": ABDUCT, "keys_jet": nj, "keys_car": nc, "dur_jet": dur_j, "dur_car": round(dur_c, 5), "k_eff": round(kk, 5),
           "k_sqrt_sr": round(K, 5), "carrier_jet": v_j, "carrier_car": round(v_c, 4), "carrier_x_sqrt_sr": round(v_j * K, 4),
           "loop": loop, "ik_clamps": len(clamps), "ik_clamp_worst_ratio": (max(c[1] for c in clamps) if clamps else None),
           "ik_err_max_mm": round(max(f[4]["ik_err"] for f in F) * 1000, 3), "knee_pole": pole_stats,
           "junction_blend": jblend, "lift_max_cm": round(float(lift.max()) * 100, 2), "reach_drop_max_cm": round(float(drop.max()) * 100, 2),
           "reach_drop_keys_nonzero": int((drop > 1e-4).sum()), "lift_keys_nonzero": int((lift > 1e-4).sum()),
           "arm_dir_dev_deg": arm_dev, "arm_dir_max_deg": max(arm_dev.values()),
           "arm_dir_dev_deg_outside_hand_ground_fix": arm_dev_free, "hand_ground_fix": arm_fix,
           "arm_dir_max_deg_outside_fix": max([v for v in arm_dev_free.values() if v is not None] or [0.0]),
           "foot_flat_car": ff_c, "foot_slide_cm": slide_c, "foot_slide_cm_on_jet_flat_xk": slide_c_map,
           "foot_flat_car_5cm_only": ff5_c, "foot_slide_cm_5cm_only": slide_c_5,
           "jet_foot_slide_cm_5cm_rule": slide_j5, "jet_foot_slide_cm_shipped_flat": slide_j,
           "lowest_sole_cm": round(low_sole * 100, 2), "lowest_vertex_cm": round(low_all * 100, 2),
           "penetration_cm": pen, "penetration_new_cm": pen_new, "penetration_new_t": pen_t, "penetration_rest_cm": pen_rest,
           "knee_pole_mode": POLE, "lift_mode": LIFT_MODE, "knee_continuity": knee, "ground_contact": contact}
    # events x k'
    ev = side["events"] if isinstance(side["events"], list) else json.loads(side["events"])
    ev_c = [dict(e, t=round(e["t"] * kk, 5)) for e in ev]
    # punch reach (loco_build_p44.reach_peak: hand points along -Y relative to the TORSO pivot)
    if clip.startswith("A_Punch"):
        sd = "R" if clip.endswith("_R") else "L"
        best, bt = -1e9, 0.0
        for i, mc in enumerate(MCs):
            W = pts_world(mc, PIV_C, f"HAND_{sd}", VC[f"HAND_{sd}"])
            dd = float(((W - np.array(list(mc["TORSO"].translation))) @ np.array([0, -1, 0])).max())
            if dd > best:
                best, bt = dd, tcar[i]
        jbest, jbt = -1e9, 0.0
        for i, mj in enumerate(MJs):
            W = pts_world(mj, PIV_J, f"HAND_{sd}", VJ[f"HAND_{sd}"])
            dd = float(((W - np.array(list(mj["TORSO"].translation))) @ np.array([0, -1, 0])).max())
            if dd > jbest:
                jbest, jbt = dd, xs[i] / FPS
        chk["punch"] = {"hit_reach_m_car": round(best, 3), "hit_t_car": round(float(bt), 4), "hit_reach_m_jet_sidecar":
                        side.get("hit_reach_m"), "hit_reach_m_jet_remeasured": round(jbest, 3), "hit_t_jet": round(float(jbt), 4),
                        "expected_car_reach_m": round(jbest * S_R, 3), "ratio_vs_expected": round(best / (jbest * S_R), 3),
                        "hit_t_expected": round(float(side.get("hit_t", jbt)) * kk, 4)}
    # hand plants: hand lowest vertex at the hand_plant events
    hp = []
    for e in ev_c:
        if e["name"] == "hand_plant":
            i = int(round(e["t"] * FPS)); i = min(i, nc - 1)
            g = f"HAND_{e.get('side') or 'R'}"
            zc = float(pts_world(MCs[i], PIV_C, g, VC[g])[:, 2].min())
            zj = float(pts_world(MJs[i], PIV_J, g, VJ[g])[:, 2].min())
            # closest approach within +-0.1 s
            w_ = range(max(0, i - 12), min(nc, i + 13))
            zmin = min(float(pts_world(MCs[j], PIV_C, g, VC[g])[:, 2].min()) for j in w_)
            hp.append({"t": e["t"], "side": e.get("side"), "hand_low_cm_car": round(zc * 100, 2), "hand_low_cm_jet": round(zj * 100, 2),
                       "hand_low_cm_car_min_pm0.1s": round(zmin * 100, 2)})
    chk["hand_plants"] = hp
    # poses for junctions (root-relative car vertex samples)
    def pose_pts(MC):
        return np.concatenate([pts_world(MC, PIV_C, g, VCs[g]) for g in ORD_C if g != "HEAD" or True])

    def pose_pts_j(MJ):
        return np.concatenate([pts_world(MJ, PIV_J, g, VJs[g]) for g in ORD_J])
    POSES_END[clip] = {"c0": pose_pts(MCs[0]), "c1": pose_pts(MCs[-1]), "j0": pose_pts_j(MJs[0]), "j1": pose_pts_j(MJs[-1])}
    if loop:
        chk["loop_seam_cm"] = {"car": round(float(np.linalg.norm(POSES_END[clip]["c0"] - POSES_END[clip]["c1"], axis=1).max()) * 100, 3),
                               "jet": round(float(np.linalg.norm(POSES_END[clip]["j0"] - POSES_END[clip]["j1"], axis=1).max()) * 100, 3)}
    # ------------------------------------------------------------------ write the clip (loco work-clip layout, car order)
    frames = [[list(map(lambda v: round(v, 6), f[0]))] + [[round(c, 7) for c in f[1][g]] for g in ORD_C] for f in F]
    cen = []
    for i in range(0, nc, 5):
        P = np.concatenate([pts_world(MCs[i], PIV_C, g, VCs[g]) for g in ORD_C]); c = P.mean(0)
        cen.append([round(tcar[i], 5), round(float(c[0]) * 100, 2), round(float(-c[1]) * 100, 2), round(float(c[2]) * 100, 2)])
    out = {"clip": clip, "char": "car", "fps": FPS, "loop": loop, "duration": round(dur_c, 5), "keys": nc,
           "carrier_speed": round(v_c, 4), "phases": [{"t0": round(p["t0"] * kk, 5), "t1": round(p["t1"] * kk, 5), "kind": p["kind"]}
                                                      for p in phases],
           "events": ev_c, "foot_flat": ff_c, "order": ORD_C, "frames_layout": "[RIG_WORLD location m (root-relative, no rotation)] + 22 local quats (w,x,y,z) in order",
           "frames": frames, "lift_cm": [round(float(x) * 100, 3) for x in lift], "reach_drop_cm": [round(float(x) * 100, 3) for x in drop], "centroid_sample_mean_cm": cen,
           "derived_from": f"jet {clip} (SourceArt/character/{SRC[clip]}/{clip}.fbx) via retarget_groups.py, s_r {S_R:.5f}, k' {kk:.5f}",
           "loc_offsets_chain": ({g: [[round(c, 6) for c in f[5][g]] for f in F] for g in F[0][5]} if F[0][5] else {}),
           "mapping": {"s_r": S_R, "k_eff": kk, "A_g_deg": A_DEG, "new_groups_at_rest": NEW, "pod_follow": POD_FOLLOW, "arm_abduct_deg": ABDUCT, "dropped": ["CANOPY", "WING_L", "WING_R"]}}
    if "punch" in chk:
        out.update({"hit_limb": "HAND_R", "hit_t": chk["punch"]["hit_t_car"], "hit_reach_m": chk["punch"]["hit_reach_m_car"]})
    json.dump(out, open(os.path.join(OUTC, clip + TAG + ".json"), "w"))
    chk["seconds"] = round(time.time() - tc, 1)
    json.dump(chk, open(os.path.join(OUTK, clip + TAG + "_checks.json"), "w"), indent=1)
    SUMMARY["clips"][clip] = chk
    print("CLIP", clip, json.dumps({k: chk[k] for k in ("keys_car", "ik_clamps", "lift_max_cm", "reach_drop_max_cm", "arm_dir_max_deg", "foot_slide_cm",
                                                       "lowest_sole_cm", "lowest_vertex_cm", "arm_dir_max_deg_outside_fix", "hand_ground_fix", "penetration_new_cm",
                                                       "knee_continuity", "ground_contact", "knee_pole", "seconds")}), flush=True)

# ------------------------------------------------------------------------------------------------ junctions
def jdist(a, b):
    return round(float(np.linalg.norm(a - b, axis=1).max()) * 100, 3)


J = {}
for a, wa, b, wb in (("A_LandRoll", "1", "A_Run", "0"), ("A_Idle", "1", "A_Walk", "0"), ("A_Walk", "1", "A_Idle", "0"),
                     ("A_Walk", "1", "A_Run", "0"), ("A_Run", "1", "A_Walk", "0")):
    if a in POSES_END and b in POSES_END:
        J[f"{a}.end->{b}.start"] = {"car_cm": jdist(POSES_END[a]["c" + wa], POSES_END[b]["c" + wb]),
                                    "jet_cm": jdist(POSES_END[a]["j" + wa], POSES_END[b]["j" + wb]),
                                    "jet_x_s_r_cm": round(jdist(POSES_END[a]["j" + wa], POSES_END[b]["j" + wb]) * S_R, 3)}
SUMMARY["junctions"] = J
pj = os.path.join(OUTK, f"summary{TAG}.json")
if os.path.exists(pj) and argv:
    prev = json.load(open(pj)); prev["clips"].update(SUMMARY["clips"]); prev["junctions"].update(J)
    for k in SUMMARY:
        if k not in ("clips", "junctions"):
            prev[k] = SUMMARY[k]
    SUMMARY = prev
json.dump(SUMMARY, open(pj, "w"), indent=1)
print("JUNCTIONS", json.dumps(J))
print("RETARGET_DONE", round(time.time() - T0, 1), "s_r", S_R, "s", S_SPEC, "A_g", A_DEG)
