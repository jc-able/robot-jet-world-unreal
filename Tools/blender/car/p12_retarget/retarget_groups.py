"""retarget_groups.py (lambo_p12, SPEC_LAMBO 2.9 / 6.1 P12) - retarget every non-transform jet clip onto the car robot at the
GROUP-BONE level, with P2's mapping (copied from Tools/blender/car/p2_retarget/retarget_groups.py, which stays as P2's record)
plus the P12 shoulder-pod rule (pods.py). Config-driven (p12cfg.py; P12_CONFIG=config/<version>.json).

Inputs (all from the snapshot OUT/inputs, made by snapshot_inputs.py, and OUT/work):
  work/jet_<clip>.npz   the jet's shipped clip (jet_extract.py)        work/rest.npz   rest vertices of the car's 22 / the jet's 17 groups
  work/sdf.npz          rest signed-distance grids (sdf_build.py; the pod solver only)
  inputs/rig.json, plan_config.json (H, order, parents, pivots of the ROBOT rest of the chain round), jet_sidecars/<clip>.json
Mapping (2.9, as P2): s_r = hip_car / hip_jet; times x k' (key counts rounded, loops exact); carrier x s_r / k'; lengths x s_r;
  TORSO, HEAD = the jet's world rotation; arm segments = jet world rotation @ A_g (rest swing car -> jet per segment and side);
  legs = loco_lib.solve_leg on the jet's sole track x s_r, the jet's own knee direction carried onto the car's hip-ankle line;
  foot locks inside the car's foot_flat; reach drop; ground lift that keeps contact; hand-ground / hand-plant arm IK;
  junction ramps (the end of a clip ramps its body tracks to the next clip's key 0). HOOD, ROOF, FWHEEL, RWHEEL held at rest.
P12 additions:
  pods (P12_PODS=hinge, default from the config): SHOULDER + FWHEEL hinge up and out about the pod's rear-top edge, solved per key
  against the arm (pods.PodSolver), smoothed; a small whole-arm correction only where the hinge is not enough (never inside a
  hand-ground window, never on the blaster arm of the shoot clips). The SHOULDER bone then has a rotation AND a translation
  offset per key (written as loc_offsets_chain; chain units, local to TORSO, added to the rest offset).
  supine clips (sidecar supine / supine_end): the contact uses the trunk groups (ROOF on z 0, flailing legs may dip in air).
  new rows: blaster (A_ShootAim_R / A_ShootRecoil_R), supine ROOF on z 0, turn yaw, junctions for every pair the jet joins.
Writes OUT/clips/<clip>.json (loco work-clip layout, car order) and OUT/checks/<clip>_checks.json (+ summary.json).
  memgate.py run --need 4 -- Blender -b --factory-startup --python retarget_groups.py -- [A_Idle ...]
Env: P12_PODS=hinge|rest, P12_AXIS_MIX=<deg>, P12_TAG=_x (variant outputs), P2's P2_FOOT_LOCK / P2_REACH_DROP / P2_POLE / P2_LIFT.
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p12cfg
import pods as PODS

RJW = f"{RJ_ROOT}"
CFG = p12cfg.load(); SN = CFG["snap"]; CARC = p12cfg.car_cfg(CFG)
WORK, OUTC, OUTK = CFG["dirs"]["work"], CFG["dirs"]["clips"], CFG["dirs"]["checks"]
SRC = p12cfg.jet_clips(CFG)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CLIPS = [a for a in argv if a in SRC] or list(SRC)
FPS = 120
T0 = time.time()
PODCFG = CFG.get("pods", {})
POD_MODE = os.environ.get("P12_PODS", PODCFG.get("mode", "hinge"))
TAG = os.environ.get("P12_TAG", "")
JUNC = CFG.get("junctions", {})                       # {clip: next clip whose key 0 this clip's end ramps to}
JUNC_START = CFG.get("junctions_start", {})           # {clip: previous clip whose last key this clip's start ramps from}
ARM_FIX_OFF = CFG.get("arm_fix_off", {"A_ShootAim_R": "R", "A_ShootRecoil_R": "R"})

# ------------------------------------------------------------------------------------------------ rigs
JR = json.load(open(CFG["jet"]["rig_json"]))
CR = json.load(open(SN["rig_json"]))
S_J, S_C = 8.0, CARC["H"]
PIV_J = {g: Vector(v) for g, v in JR["pivots"].items()}; PAR_J = JR["parent"]
PIV_C = {g: Vector(v) for g, v in CR["pivots"].items()}; PAR_C = CR["parent"]
ORD_J = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R",
         "HAND_R", "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
ORD_C = CARC["order"]
REST = np.load(os.path.join(WORK, "rest.npz"))
VJ = {g: REST["jet__" + g] for g in ORD_J}
VC = {g: REST["car__" + g] for g in ORD_C}
FOOT_LOCK = os.environ.get("P2_FOOT_LOCK", "1") == "1"
JBLEND = 36
REACH_DROP = os.environ.get("P2_REACH_DROP", "1") == "1"
POLE = os.environ.get("P2_POLE", "jet")
LIFT_MODE = os.environ.get("P2_LIFT", "contact")
LIFT_FEET = os.environ.get("P12_LIFT_FEET", "1") == "1"      # moves: airborne feet follow the contact lift (solve_frame)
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


VCs = {g: sub(VC[g], 500) for g in ORD_C}
VJs = {g: sub(VJ[g], 500) for g in ORD_J}


def centroid(V):
    return Vector(V.mean(0).tolist())


def seg_dirs(PIV, V, s):
    return {f"UPPERARM_{s}": (PIV[f"FOREARM_{s}"] - PIV[f"UPPERARM_{s}"]).normalized(),
            f"FOREARM_{s}": (PIV[f"HAND_{s}"] - PIV[f"FOREARM_{s}"]).normalized(),
            f"HAND_{s}": (centroid(V[f"HAND_{s}"]) - PIV[f"HAND_{s}"]).normalized()}


def foot_fwd(PIV, V, s):
    F = V[f"FOOT_{s}"]; z0 = F[:, 2].min(); lo = F[F[:, 2] < z0 + 0.15 * (F[:, 2].max() - z0)]
    a = lo[np.argmin(lo[:, 1])]; b = lo[np.argmax(lo[:, 1])]
    d = Vector((a - b).tolist()); d.z = 0.0
    return d.normalized()


DIR_J, DIR_C, A_G = {}, {}, {}
for s in "LR":
    DIR_J.update(seg_dirs(PIV_J, VJ, s)); DIR_C.update(seg_dirs(PIV_C, VC, s))
    DIR_J[f"FOOT_{s}"] = foot_fwd(PIV_J, VJ, s); DIR_C[f"FOOT_{s}"] = foot_fwd(PIV_C, VC, s)
for g in DIR_C:
    A_G[g] = DIR_C[g].rotation_difference(DIR_J[g])
A_DEG = {g: round(math.degrees(q.angle), 2) for g, q in A_G.items()}
UNDER_J = {s: Vector((PIV_J[f"FOOT_{s}"].x, PIV_J[f"FOOT_{s}"].y, SOLE_J)) for s in "LR"}
UNDER_C = {s: Vector((PIV_C[f"FOOT_{s}"].x, PIV_C[f"FOOT_{s}"].y, SOLE_C)) for s in "LR"}


def ikfoot_rest(V, s, sole, S):
    F = V[f"FOOT_{s}"]; lo = F[F[:, 2] < F[:, 2].min() + 0.02 / S]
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
# moves: air keys place each ankle at the car hip + the jet's hip->ankle vector x this ratio (3D leg lengths, metres)
LEG_RATIO = {_s: (((PIV_C[f"SHIN_{_s}"] - PIV_C[f"THIGH_{_s}"]).length + (PIV_C[f"FOOT_{_s}"] - PIV_C[f"SHIN_{_s}"]).length) * S_C) /
                 (((PIV_J[f"SHIN_{_s}"] - PIV_J[f"THIGH_{_s}"]).length + (PIV_J[f"FOOT_{_s}"] - PIV_J[f"SHIN_{_s}"]).length) * S_J)
             for _s in "LR"}
AIRZ_M = float(CFG.get("air_centroid_cm", S_C * 50.0)) / 100.0      # DA_Car.AirCentroidZ (export config body_rest_z_cm)
# area-weighted visible centroid of stage 43 per group (chain rest units): the exporter's sidecar centroid (rj_skeleton.geo)
_T43 = np.load(SN["tris_43"]); _M43 = json.load(open(SN["membership"])); _g43 = {p_: g_ for g_, ps_ in _M43.items() for p_ in ps_}
_fg43 = np.array([_g43[str(_T43["part_names"][i])] for i in _T43["face_part"]])
_A, _B, _C = (_T43["V"][_T43["F"][:, k]].astype(float) for k in range(3))
_ar = 0.5 * np.linalg.norm(np.cross(_B - _A, _C - _A), axis=1); _ce = (_A + _B + _C) / 3.0
AREA = {g: (float(_ar[_fg43 == g].sum()), (_ce[_fg43 == g] * _ar[_fg43 == g][:, None]).sum(0) / max(float(_ar[_fg43 == g].sum()), 1e-12))
        for g in ORD_C if (_fg43 == g).any()}


def vis_centroid(MC):
    """the exporter's visible centroid (area-weighted, stage 43), world metres"""
    acc = np.zeros(3); aa = 0.0
    for g, (a, c) in AREA.items():
        acc += a * pts_world(MC, PIV_C, g, c[None])[0]; aa += a
    return acc / aa


LL.ARM = {}
for _s in "LR":
    sh, el, wr = PIV_C[f"UPPERARM_{_s}"], PIV_C[f"FOREARM_{_s}"], PIV_C[f"HAND_{_s}"]
    a1, a2 = el - sh, wr - el
    LL.ARM[_s] = dict(a1=a1, a2=a2, L1=a1.length, L2=a2.length, n=a1.cross(a2).normalized())

# ------------------------------------------------------------------------------------------------ the pod solver
SOLVER = None
if POD_MODE == "hinge":
    opts = {k: PODCFG[k] for k in ("max_deg", "step_deg", "clear_cm", "n_samp", "arm_cost", "slide_cost", "slide_max_cm", "slide_step_cm",
                                   "rot_grid_abd", "rot_grid_flex") if k in PODCFG}
    opts["S"] = S_C
    if "P12_AXIS_MIX" in os.environ:
        opts["axis_mix_deg"] = float(os.environ["P12_AXIS_MIX"])
    elif "axis_mix_deg" in PODCFG:
        opts["axis_mix_deg"] = float(PODCFG["axis_mix_deg"])
    _T = np.load(SN["tris_43"]); _M = json.load(open(SN["membership"])); _gof = {p: g for g, ps in _M.items() for p in ps}
    _fg = np.array([_gof[str(_T["part_names"][i])] for i in _T["face_part"]])
    TRIS = {g: tuple(_T["V"][_T["F"][_fg == g][:, k]].astype(float) for k in range(3)) for g in _M}
    SOLVER = PODS.PodSolver(np.load(os.path.join(WORK, "sdf.npz")), VC, {g: list(v) for g, v in PIV_C.items()}, opts, tris=TRIS,
                            rest_cache=os.path.join(WORK, "rest_inside.npz"))
HINGE_INFO = ({s: {"point_chain": SOLVER.hinge[s]["point"].round(5).tolist(), "axis": SOLVER.hinge[s]["axis"].round(5).tolist()}
               for s in "LR"} if SOLVER else None)


def fk(PIV, PAR, ORD, S, wloc, ql, tl=None, rw=None):
    """world matrices (m, with the xS) from RIG_WORLD location (+ rotation rw) + group local quats (+ local translation offsets
    {g: Vector chain units}: the pods' hinge)"""
    Mw = Matrix.Translation(Vector(wloc)) @ (rw.to_matrix().to_4x4() if rw is not None else Matrix.Identity(4)) @ Matrix.Scale(S, 4)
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


# ------------------------------------------------------------------------------------------------ jet sampling
def load_jet(clip):
    d = np.load(os.path.join(WORK, f"jet_{clip}.npz"))
    side = json.load(open(os.path.join(SN["jet_sidecars"], clip + ".json")))
    assert np.allclose(np.abs(d["rw"][:, 0]), 1.0, atol=1e-6), "RIG_WORLD rotates: not handled"
    return d, side


def jet_at(d, x):
    n = len(d["t"]); x = min(max(x, 0.0), n - 1.0); i = int(math.floor(x)); u = x - i; j = min(i + 1, n - 1)
    w = Vector((d["wloc"][i] * (1 - u) + d["wloc"][j] * u).tolist())
    q = {}
    for k, g in enumerate(ORD_J):
        qa, qb = Quaternion(d["q"][i, k]), Quaternion(d["q"][j, k])
        q[g] = qa.slerp(qb, u) if u > 1e-9 else qa
    return w, q


# ------------------------------------------------------------------------------------------------ the retarget
def foot_low_offset(qf, s):
    R = qf.to_matrix()
    V = (VC[f"FOOT_{s}"] - np.array(UNDER_C[s][:])) * S_C
    return float((V @ np.array(R).T)[:, 2].min())


def jet_foot_low(MJ, s):
    return float(pts_world(MJ, PIV_J, f"FOOT_{s}", VJ[f"FOOT_{s}"])[:, 2].min())


def hand_low(MC, s):
    return float(pts_world(MC, PIV_C, f"HAND_{s}", VC[f"HAND_{s}"])[:, 2].min())


def jet_hand_low(MJ, s):
    return float(pts_world(MJ, PIV_J, f"HAND_{s}", VJ[f"HAND_{s}"])[:, 2].min())


ZERO_POD = {"L": (0.0, 0.0, 0.0, 0.0), "R": (0.0, 0.0, 0.0, 0.0)}
SEAM_RAMP = 8                                                       # moves: keys over which a seam_end_ramp clip closes its seam


def solve_frame(wj, qj, lift, flat, pole_stats, lock=None, arm_fix=True, drop=0.0, pod=None, air=False, fq=None):
    """one car pose from one jet pose. pod = {side: (hinge deg, abduction deg, flexion deg, shoulder slide cm)}.
    fq (clips, config foot_roll): {side: the car foot's world rotation for this key} in place of the jet's foot rotation @ A_g
    (foot_roll_track: the roll into / out of a foot_flat window re-timed over ramp_keys).
    air (moves lambo_moves): a key of a jet AIR phase (non-supine clips: A_FallPose, A_FallLoop): no ground anywhere (no hand
    ground fix, no foot clamp at z 0, no reach drop); each car ankle = the car hip + the jet's hip->ankle vector x the car / jet
    leg-length ratio, so the knee bends as the jet's does (the jet's air root plane is not a floor).
    Returns (wloc_car, {g: local quat}, MJ, MC, info, tl)"""
    pod = pod or ZERO_POD
    if air:
        arm_fix = False
    MJ = fk(PIV_J, PAR_J, ORD_J, S_J, wj, qj)
    QJ = {g: wrot(MJ, g) for g in ORD_J}
    hipj = MJ["TORSO"] @ (MIDHIP_J - PIV_J["TORSO"])
    hipc = hipj * S_R + Vector((0, 0, lift - drop))
    QC = {"TORSO": QJ["TORSO"], "HEAD": QJ["HEAD"]}
    for s in "LR":
        _, be, ga, _sl = pod[s]
        Rc = Quaternion((1, 0, 0, 0))
        if be or ga:
            Rl = Matrix(PODS_armR(be, ga, s)).to_quaternion()
            Rc = QJ["TORSO"] @ Rl @ QJ["TORSO"].inverted()          # whole-arm correction about the shoulder (world)
        for g in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}"):
            QC[g] = (Rc @ QJ[g] @ A_G[g]).normalized()
    ql = {}
    for g in ORD_C:
        p = PAR_C[g]
        if g in QC:
            Qp = Quaternion((1, 0, 0, 0)) if p is None else QC[p]
            ql[g] = (Qp.inverted() @ QC[g]).normalized()
        else:
            ql[g] = Quaternion((1, 0, 0, 0))
    wloc = hipc - S_C * MIDHIP_C
    pose = {g: (PIV_C[g] - (PIV_C[PAR_C[g]] if PAR_C[g] else Vector((0, 0, 0))), ql[g]) for g in ORD_C}
    if SOLVER is not None:                                          # the shoulder slide is part of the arm chain from here on
        for s in "LR":
            if pod[s][3]:
                g_ = f"UPPERARM_{s}"
                pose[g_] = (pose[g_][0] + Vector(SOLVER.slide_vec(s, pod[s][3]).tolist()), pose[g_][1])
    info = {"ik_err": 0.0, "arm_fix_cm": {"L": 0.0, "R": 0.0}}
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
        qf = fq[s] if (fq and s in fq) else (QJ[f"FOOT_{s}"] @ A_G[f"FOOT_{s}"]).normalized()   # clips: config foot_roll
        under_j = MJ[f"FOOT_{s}"] @ (UNDER_J[s] - PIV_J[f"FOOT_{s}"])
        tgt = under_j * S_R
        if lock and s in lock:
            x_, y_, w_ = lock[s]
            off = qf.to_matrix() @ ((IKF_C[s] - UNDER_C[s]) * S_C)
            tgt.x = tgt.x * (1 - w_) + (x_ - off.x) * w_; tgt.y = tgt.y * (1 - w_) + (y_ - off.y) * w_
        if fq and (s + "_xy") in fq:
            # clips (foot_roll): inside a re-timed roll the foot's planted point moves with the same smoothstep as its rotation
            # (the jet's under-ankle point follows the jet's own fast roll: A_PunchJab_L's lift swung it 15-20 cm in 2 keys)
            tgt.x, tgt.y = fq[s + "_xy"]
        zl_target = max(jet_foot_low(MJ, s) * S_R, 0.0)
        tgt.z = zl_target - foot_low_offset(qf, s)
        if LIFT_FEET and lift:
            # moves: a foot in the AIR follows the body's contact lift (A_LandRoll_Tuck: the body lowered 34 cm put the tucked
            # feet's ground-anchored targets onto the hips: 173 mm IK error, a 92 cm knee flip; A_LandBack: 456 IK clamps).
            # Planted / near-ground feet stay on their ground targets (weight 0 below 5 cm, 1 above 30 cm, jet height x s_r)
            wa = LL.smooth(min(max((zl_target - 0.05) / 0.25, 0.0), 1.0))
            tgt.z = max(tgt.z + lift * wa, -foot_low_offset(qf, s))   # ... never below the ground (A_LandRoll_Tuck: -8.9 cm)
        ank = tgt + qf.to_matrix() @ ((PIV_C[f"FOOT_{s}"] - UNDER_C[s]) * S_C)
        e = qf.to_euler("YXZ")
        hipw = LL.hip_world(pose, s, wloc)
        info.setdefault("drop", 0.0)
        if air:
            ank = hipw + (MJ[f"FOOT_{s}"].translation - MJ[f"THIGH_{s}"].translation) * LEG_RATIO[s]
        v = ank - hipw; Rm = 0.995 * (LL.LEG[s]["L1"] + LL.LEG[s]["L2"]) * S_C; vh2 = v.x * v.x + v.y * v.y
        if not air and v.length > Rm and vh2 < Rm * Rm:
            info["drop"] = max(info["drop"], abs(v.z) - math.sqrt(Rm * Rm - vh2))
        pole = LL.knee_pole(s, hipw, ank, planted=flat[s])
        hj = MJ[f"THIGH_{s}"].translation; kj = MJ[f"SHIN_{s}"].translation; aj = MJ[f"FOOT_{s}"].translation
        ax = (aj - hj).normalized(); kd = (kj - hj) - ax * (kj - hj).dot(ax)
        bend = math.degrees((kj - hj).angle(aj - kj)) if (kj - hj).length > 1e-9 and (aj - kj).length > 1e-9 else 0.0
        if POLE == "jet" and kd.length > 1e-4 and bend > 2.0:
            axc = (ank - hipw).normalized()
            pole = (ax.rotation_difference(axc) @ kd).normalized(); pole_stats["jet_pole"] += 1
        elif POLE == "jet":
            pole_stats["fallback_straight"] = pole_stats.get("fallback_straight", 0) + 1   # jet knee straight: knee_pole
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
    tl = {}
    if SOLVER is not None:
        for s in "LR":
            th = pod[s][0]
            R, off = SOLVER.pod_local(s, th)
            ql[f"SHOULDER_{s}"] = Matrix(R.tolist()).to_quaternion().normalized()
            tl[f"SHOULDER_{s}"] = Vector(off.tolist())
            tl[f"UPPERARM_{s}"] = Vector(SOLVER.slide_vec(s, pod[s][3]).tolist())   # = what pose[UPPERARM] carried above
    MC = fk(PIV_C, PAR_C, ORD_C, S_C, wloc, ql, tl)
    return wloc, ql, MJ, MC, info, tl


def PODS_armR(be, ga, s):
    if SOLVER is not None:
        return SOLVER.arm_R(be, ga, s).tolist()
    return np.eye(3).tolist()


def car_min_z(MC, groups, full=False):
    """lowest vertex of the groups; full=True on ALL rest vertices (moves: the 500-vertex sample missed foot edges and read a
    7 cm float in A_TurnInPlace_L90 where the full foot is <= 2.3 cm)"""
    return min(float(pts_world(MC, PIV_C, g, (VC if full else VCs)[g])[:, 2].min()) for g in groups)


def smooth_lift(d, loop, w=12, sig=5.0):
    if loop is True and len(d) > 2:                   # moves: periodic over keys - 1 (the last key repeats key 0)
        y = smooth_lift(d[:-1], "periodic", w, sig)
        return np.append(y, y[0])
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
    if loop is True and len(tgt) > 2:                 # moves: periodic over keys - 1 (the last key repeats key 0)
        y = ease_lift(tgt[:-1], bound[:-1], contact[:-1], "periodic", w, sig)
        return np.append(y, y[0])
    n = len(tgt)
    mode = "wrap" if loop else "edge"
    nc_t = np.where(contact, -np.inf, tgt)
    x = np.pad(nc_t, w, mode=mode)
    mx = np.array([tgt[i] if contact[i] else x[i:i + 2 * w + 1].max() for i in range(n)])
    mx = np.where(np.isfinite(mx), mx, tgt)
    r = int(4 * sig) + 1
    ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); ker /= ker.sum()
    g = np.convolve(np.pad(mx, r, mode=mode), ker, mode="valid")
    return np.maximum(g, bound)


LIMBS = ("FOOT", "HAND", "FOREARM", "UPPERARM")
JET_BODY = [g for g in ORD_J if not g.startswith(LIMBS)]
CAR_BODY = [g for g in ORD_C if not g.startswith(LIMBS)]
# supine clips: the trunk is what rests on the ground (ROOF = the car robot's back); flailing legs may dip in the air
JET_TRUNK = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R"]
CAR_TRUNK = ["TORSO", "HEAD", "HOOD", "ROOF", "SHOULDER_L", "SHOULDER_R", "FWHEEL_L", "FWHEEL_R"]


def body_low(M, PIV, groups, Vs):
    return min(float(pts_world(M, PIV, g, Vs[g])[:, 2].min()) for g in groups)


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


def K_of(MC):
    """TORSO-frame (chain units) transforms of the groups the pod solver needs"""
    IT = np.linalg.inv(np.array(MC["TORSO"]))
    return {g: IT @ np.array(MC[g]) for g in ("TORSO", "HEAD", "HOOD", "ROOF", "UPPERARM_L", "FOREARM_L", "HAND_L",
                                               "UPPERARM_R", "FOREARM_R", "HAND_R")}


def mtimes(seq, kk):
    return [[round(a * kk, 5), round(b * kk, 5)] for a, b in seq]


FOOT_ROLL = {k: v for k, v in (CFG.get("foot_roll") or {}).items() if k != "note"}
FOOT_LEN = {s: float((VC[f"FOOT_{s}"][:, 1].max() - VC[f"FOOT_{s}"][:, 1].min()) * S_C) for s in "LR"}   # the car foot's length (m, rest y extent)


def ankle_rel(q, s):
    """the car ankle relative to the foot's planted point (m) for a foot world rotation q, as solve_frame places the foot: xy =
    the rotated under-ankle offset, z = the height over the lowest sole point (tgt.z = sole - foot_low_offset)"""
    r = q.to_matrix() @ ((PIV_C[f"FOOT_{s}"] - UNDER_C[s]) * S_C)
    return np.array([r.x, r.y, r.z - foot_low_offset(q, s)])


def foot_roll_track(d, xs, flat, opt):
    """clips (lambo_clips, rule 23): the car foot's world rotation per key for a clip in config foot_roll, else None.
    The P12 foot takes the jet's foot rotation @ A_g; the car's foot is longer and its ankle higher over the sole than the jet's x s_r,
    so the jet's 5-key toe -> flat roll at a foot_flat window (the boxing clips: the front foot slaps down for the hit and rolls back
    onto its toe) moves the car ankle 35-39 cm in 4 keys = up to 32 cm in one 60 fps frame (A_PunchCross_R: foot_l 24 cm in one
    frame in the game, car_enemies t 2.83). Here: (1) optional, off in the config (sigma_keys 0): a gaussian over the whole rotation
    track (sigma 1 raised A_PunchCross_R's right knee kink over its 2.9 row); (2) every foot_flat window keeps the jet's flat
    rotation exactly; (3) the roll into
    and out of each window is re-timed: a smoothstep slerp over ramp_keys from the (smoothed) rotation ramp_keys before the window
    to the window's first key, and from its last key to the rotation ramp_keys after it (at most half the gap to a neighbouring
    window of the same foot). The sole height (the jet's x s_r) and the planted xy are untouched: the toe stays on the ground and
    only the heel rises / falls more slowly. Returns ([{side: Quaternion}] per key, info)."""
    nc = len(xs)
    N = int(opt.get("ramp_keys", 8)); sig = float(opt.get("sigma_keys", 0.0))
    Q = {s: np.zeros((nc, 4)) for s in "LR"}
    for i in range(nc):
        MJ = fk(PIV_J, PAR_J, ORD_J, S_J, *jet_at(d, xs[i]))
        for s in "LR":
            q = (wrot(MJ, f"FOOT_{s}") @ A_G[f"FOOT_{s}"]).normalized()
            Q[s][i] = (q.w, q.x, q.y, q.z)
    out = [dict() for _ in range(nc)]
    info = {"ramp_keys": N, "sigma_keys": sig, "windows": {}}
    for s in "LR":
        R = Q[s]
        for i in range(1, nc):
            if float(np.dot(R[i], R[i - 1])) < 0.0:
                R[i] = -R[i]
        Sm = R.copy()
        if sig > 0.0:
            w = int(math.ceil(3 * sig)); ker = np.exp(-0.5 * (np.arange(-w, w + 1) / sig) ** 2)
            for i in range(nc):
                lo, hi = max(0, i - w), min(nc, i + w + 1)
                v = (R[lo:hi] * ker[lo - i + w:hi - i + w, None]).sum(0); Sm[i] = v / np.linalg.norm(v)
        fl = np.array([bool(flat[i][s]) for i in range(nc)])
        Sm[fl] = R[fl]
        wins = []
        i = 0
        while i < nc:
            if fl[i]:
                j = i
                while j + 1 < nc and fl[j + 1]:
                    j += 1
                wins.append((i, j)); i = j + 1
            else:
                i += 1
        done = []
        for wi, (i0, i1) in enumerate(wins):
            pe = wins[wi - 1][1] if wi > 0 else None
            ns = wins[wi + 1][0] if wi + 1 < len(wins) else None
            a = max(i0 - N, 0 if pe is None else (pe + i0 + 1) // 2)
            b = min(i1 + N, nc - 1 if ns is None else (i1 + ns) // 2)
            for (k0, k1, qa, qb) in ((a, i0, Sm[a].copy(), R[i0].copy()), (i1, b, R[i1].copy(), Sm[b].copy())):
                if k1 <= k0:
                    continue
                A_, B_ = Quaternion(qa.tolist()), Quaternion(qb.tolist())
                # the slerp parameter is re-timed so the ANKLE (relative to the planted point, its height over the sole on the
                # ground) moves along a smoothstep in time: a slerp between flat and a toe stance can lift the ankle above both
                # ends and swing it sideways on the way (A_PunchJab_L's lift: 68 -> 111 -> 96 cm), which a smoothstep in the
                # parameter turns into a burst. Progress = the ankle's own 3D path length + 10 % of the foot length x the turn
                # angle (a turn that hardly moves the ankle still moves on)
                us = np.linspace(0.0, 1.0, 241)
                P_ = np.array([ankle_rel(A_.slerp(B_, u_), s) for u_ in us])
                prog = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P_, axis=0), axis=1) + 0.1 * FOOT_LEN[s] * A_.rotation_difference(B_).angle / (len(us) - 1))])
                for k in range(k0, k1 + 1):
                    u_ = float(np.interp(LL.smooth((k - k0) / (k1 - k0)) * prog[-1], prog, us)) if opt.get("uniform", True) else LL.smooth((k - k0) / (k1 - k0))
                    q = A_.slerp(B_, u_)
                    Sm[k] = (q.w, q.x, q.y, q.z)
            done.append([int(a), int(i0), int(i1), int(b)])
        info["windows"][s] = done
        for i in range(nc):
            out[i][s] = Quaternion(Sm[i].tolist()).normalized()
    return out, info


# ------------------------------------------------------------------------------------------------ per clip
SUMMARY = {"version": CFG["version"], "config": CFG["_path"], "s_r": S_R, "s_spec": S_SPEC, "k": K, "hip_jet_m": HIP_J,
           "hip_car_m": HIP_C, "sole_z": [SOLE_J, SOLE_C], "A_g_deg": A_DEG, "pod_mode": POD_MODE, "hinge": HINGE_INFO,
           "pod_opts": SOLVER.opt if SOLVER else None, "clips": {}}
for clip in CLIPS:
    tc = time.time()
    d, side = load_jet(clip)
    nj = len(d["t"]); dur_j = (nj - 1) / FPS
    nc = int(round(dur_j * K * FPS)) + 1
    dur_c = (nc - 1) / FPS
    kk = dur_c / dur_j
    xs = np.arange(nc) / (nc - 1) * (nj - 1)
    tcar = np.arange(nc) / FPS
    v_j = float(side["carrier_speed"]); v_c = v_j * S_R / kk
    loop = bool(side["loop"])
    # moves: loops smooth periodically over keys - 1 (lp True); a clip in seam_end_ramp keeps P2's smoothing over all n keys
    # ("n": A_Run, whose keys the r8B fold / unfold were built on) and closes its seam over the last SEAM_RAMP keys instead
    lp = ("n" if clip in CFG.get("seam_end_ramp", {}) else True) if loop else False
    phases = side["phases"]
    jet_ff = side["foot_flat"]
    supine = bool(side.get("supine") or side.get("supine_end"))
    # moves: the jet's sidecar rounds phase ends to 5 decimals (A_PunchHook_R t1 0.80833 < its last key 0.808333 s), which made
    # the LAST key fall outside every phase (= "air": its legs flew 15 cm into the ground, A_LandRoll_Tuck's end missed A_Run
    # by 47 cm): key times are clamped into [first t0, last t1] before the phase test
    _pt0 = min(p["t0"] for p in phases); _pt1 = max(p["t1"] for p in phases)
    _pt = lambda x: min(max(x / FPS, _pt0), _pt1)
    ground = np.array([any(p["t0"] - 1e-9 <= _pt(x) <= p["t1"] + 1e-9 and p["kind"] == "ground" for p in phases) for x in xs])
    # moves: AIR keys of non-supine clips (A_FallPose, A_FallLoop): no ground logic at all (the supine clips' "air" phases lie
    # on the ground plane and keep the trunk logic); where the jet holds its centroid at its AirZ (400 cm), the car's
    # visible centroid is held at AIRZ_M (DA_Car.AirCentroidZ), as ARJCharacter::CentroidAboveRoot() assumes in the air
    airk = (~ground) & (not supine)
    jcen = np.array(side["centroid"]) if isinstance(side.get("centroid"), list) and side["centroid"] else None
    airhold = np.zeros(nc, bool)
    if jcen is not None and airk.any():
        for p in phases:
            if p["kind"] != "air":
                continue
            m_ = (jcen[:, 0] >= p["t0"] - 1e-6) & (jcen[:, 0] <= p["t1"] + 1e-6)
            if m_.any() and np.abs(jcen[m_, 3] - 400.0).max() < 1.0:
                airhold |= np.array([p["t0"] - 1e-9 <= _pt(x) <= p["t1"] + 1e-9 for x in xs]) & airk
    flat = [{s: in_iv(x / FPS, jet_ff[s]) for s in "LR"} for x in xs]
    # clips (lambo_clips, rule 23): the foot roll into / out of the foot_flat windows re-timed (config foot_roll)
    fqk, foot_roll_info = (foot_roll_track(d, xs, flat, FOOT_ROLL[clip]) if clip in FOOT_ROLL and not loop else (None, None))
    pole_stats = {"n": 0, "jet_pole": 0}
    lift = np.zeros(nc); drop = np.zeros(nc)
    ff_map0 = {s: [[a * kk, b * kk] for a, b in jet_ff[s]] for s in "LR"}
    carrier_c0 = np.stack([np.zeros(nc), -v_c * tcar, np.zeros(nc)], 1)
    locks = [dict() for _ in range(nc)]
    jcontact = None
    podk = [dict(ZERO_POD) for _ in range(nc)]
    pod_raw = None
    jgroups = JET_TRUNK if supine else JET_BODY

    def frames():
        return [solve_frame(*jet_at(d, xs[i]), lift[i], flat[i], pole_stats, locks[i], drop=drop[i], pod=podk[i], air=bool(airk[i]),
                            fq=fqk[i] if fqk else None)
                for i in range(nc)]

    def lift_loop(F, iters):
        """P2's body lift / reach drop iteration (ground contact kept); supine clips lift on the trunk in the air phases"""
        global lift, drop
        nonlocal_state = {"stale": False}
        for it in range(iters):
            cb = np.array([car_min_z(f[3], CAR_BODY) for f in F])
            ct = np.array([car_min_z(f[3], CAR_TRUNK) for f in F])
            mz = np.where(ground | (not supine), cb, ct) if supine else cb
            mz = np.where(airk, 10.0, mz)                           # moves: no ground in the air keys
            deficit = np.maximum(0.0, -mz)
            need = np.array([f[4].get("drop", 0.0) for f in F]) if REACH_DROP else np.zeros(nc)
            # P12: the body is lowered for a foot's reach only down to the ground (A_GetUpBack: the drop and the ground lift
            # fought each other up to 112 cm); past that the leg stretches (an IK clamp, reported) instead
            need = np.minimum(need, np.maximum(0.0, mz))
            if LIFT_MODE == "contact":
                req_c = contact_mask
                bound = lift - mz
                req = np.where(req_c, lift - (ct if supine else mz), np.maximum(bound, 0.0))
                new_lift = ease_lift(req, bound, req_c, lp) if (deficit.max() >= 0.003 or np.abs(lift).max() > 0 or
                                                               (req_c & ((ct if supine else mz) > 0.02)).any()) else lift
                lift_ok = float(np.abs(new_lift - lift).max()) < 0.003
                if lift_ok and need.max() < 0.003:
                    return F, it
                lift[:] = new_lift
            else:
                if deficit.max() < 0.003 and need.max() < 0.003:
                    return F, it
                if deficit.max() >= 0.003:
                    lift[:] = smooth_lift(lift + deficit, lp)
            if need.max() >= 0.003:
                drop[:] = smooth_lift(drop + need, lp)
            LL.IK_CLAMPS.clear()
            F = frames()
        return F, iters

    # pass 0: plain mapping, foot locks
    LL.IK_CLAMPS.clear()
    F = frames()
    if FOOT_LOCK:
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
        LL.IK_CLAMPS.clear()
        F = frames()
    if fqk is not None:
        # clips (foot_roll): the under-ankle point's xy over each re-timed ramp = a smoothstep between the solved ramp ends (the
        # window end keeps its lock; the far end is the jet's point x s_r), in step with the rotation
        for s_ in "LR":
            und = [F[i][3][f"FOOT_{s_}"] @ (UNDER_C[s_] - PIV_C[f"FOOT_{s_}"]) for i in range(nc)]
            for (a_, i0_, i1_, b_) in foot_roll_info["windows"][s_]:
                for (k0, k1) in ((a_, i0_), (i1_, b_)):
                    for k in range(k0 + 1, k1):
                        u_ = LL.smooth((k - k0) / (k1 - k0))
                        fqk[k][s_ + "_xy"] = (und[k0].x * (1 - u_) + und[k1].x * u_, und[k0].y * (1 - u_) + und[k1].y * u_)
        foot_roll_info["xy_retimed"] = True
        LL.IK_CLAMPS.clear()
        F = frames()
    contact_mask = np.array([body_low(f[2], PIV_J, jgroups, VJs) * S_R <= 0.02 for f in F]) & ~airk
    F, it1 = lift_loop(F, int(os.environ.get("P2_ITERS", "10")))
    # pods: per-key raw solve on the converged pose (hinge first, whole-arm correction only where needed), then smoothed
    pod_stats = None
    pods_off = CFG.get("pods_off", {}).get(clip)
    pod_over = {k: v for k, v in (CFG.get("pods_clip", {}).get(clip) or {}).items() if k != "note"}
    opt_keep = dict(SOLVER.opt) if SOLVER is not None else None
    if SOLVER is not None and pod_over:
        SOLVER.opt.update(pod_over)                     # moves: per-clip solver ranges (config pods_clip), restored below
    if SOLVER is not None and not pods_off:
        tp = time.time()
        raw = {s: np.zeros((nc, 4)) for s in "LR"}; rdepth = {s: np.zeros(nc) for s in "LR"}; rarm = {s: np.zeros(nc, bool) for s in "LR"}
        which = {s: [None] * nc for s in "LR"}; honly = {s: np.zeros(nc) for s in "LR"}; rok = {s: np.zeros(nc, bool) for s in "LR"}
        for i, f in enumerate(F):
            Kc = K_of(f[3]); Kb = {g: Kc[g] for g in ("TORSO", "HEAD", "HOOD", "ROOF")}
            for s in "LR":
                free = abs(f[4]["arm_fix_cm"][s]) == 0
                # moves: the shoulder slide is allowed on hand-ground keys too (the arm IK then puts the hand back on its
                # ground target, solve_frame); a whole-arm rotation stays off there
                r = SOLVER.solve(Kb, {g: Kc[g] for g in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}")}, s,
                                 rot_ok=free and ARM_FIX_OFF.get(clip) not in (s, "LR"), slide_ok=True)
                raw[s][i] = (r["theta"], r["beta"], r["gamma"], r["slide"]); rdepth[s][i] = r["depth_cm"]; rarm[s][i] = r["arm"]
                rok[s][i] = r["ok"]
                which[s][i] = r["which"]; honly[s][i] = r.get("hinge_only_best_cm", r["depth_cm"])
        sm = {}
        for s in "LR":
            th = PODS.smooth(raw[s][:, 0], lp); be = PODS.smooth(raw[s][:, 1], lp)
            ga = PODS.smooth(raw[s][:, 2], lp, floor=False); sl = PODS.smooth(raw[s][:, 3], lp)
            sm[s] = np.stack([th, be, ga, sl], 1)
        # repair: where the smoothed values do not clear (smoothing mixes neighbours' solutions), raise hinge / slide; re-smooth
        KK = [K_of(f[3]) for f in F]
        rep_keys = {s: 0 for s in "LR"}
        NR = 4
        for rnd in range(NR):
            changed = 0
            for s in "LR":
                fixd = sm[s].copy(); n_ = 0
                for i in range(nc):
                    if not rok[s][i]:
                        continue                                    # the solver found no clearing pose here: keep the smoothed one
                    Kb = {g: KK[i][g] for g in ("TORSO", "HEAD", "HOOD", "ROOF")}
                    Ka = {g: KK[i][g] for g in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}")}
                    v, dd = SOLVER.repair(Kb, Ka, s, *[float(x) for x in sm[s][i]])
                    if tuple(v) != tuple(float(x) for x in sm[s][i]):
                        fixd[i] = v; n_ += 1
                    rdepth[s][i] = dd
                rep_keys[s] += n_; changed += n_
                if n_:
                    # re-smooth (never below the repaired values); the LAST round keeps the repaired values as they are, so every
                    # key the solver could clear is cleared in the clip
                    sm[s] = (np.stack([PODS.smooth(fixd[:, 0], lp, w=2, sig=1.5), fixd[:, 1], fixd[:, 2],
                                       PODS.smooth(fixd[:, 3], lp, w=2, sig=1.5)], 1) if rnd < NR - 1 else fixd)
            if not changed:
                break
        if loop:                                                    # moves: the seam key repeats key 0 exactly
            for s in "LR":
                sm[s][nc - 1] = sm[s][0]
        for i in range(nc):
            podk[i] = {s: tuple(float(v) for v in sm[s][i]) for s in "LR"}
        pod_raw = raw
        pod_stats = {s: {"hinge_max_deg": round(float(sm[s][:, 0].max()), 1), "hinge_keys_nonzero": int((sm[s][:, 0] > 0.05).sum()),
                         "abduct_max_deg": round(float(sm[s][:, 1].max()), 1), "flex_max_abs_deg": round(float(np.abs(sm[s][:, 2]).max()), 1),
                         "arm_correction_keys": int(((sm[s][:, 1] > 0.05) | (np.abs(sm[s][:, 2]) > 0.05)).sum()),
                         "slide_max_cm": round(float(sm[s][:, 3].max()), 1), "slide_keys_nonzero": int((sm[s][:, 3] > 0.05).sum()),
                         "solver_residual_max_cm": round(float(rdepth[s].max()), 2),
                         "solver_residual_worst": which[s][int(np.argmax(rdepth[s]))] if rdepth[s].max() > 0 else None,
                         "hinge_only_residual_max_cm": round(float(honly[s].max()), 2),
                         "keys_unsolved_over_clear": int((rdepth[s] > SOLVER.opt["clear_cm"]).sum()),
                         "keys_no_solution": int((~rok[s]).sum()),
                         "repaired_key_sides": rep_keys[s]} for s in "LR"}
        pod_stats["seconds"] = round(time.time() - tp, 1)
        pod_stats["clip_options"] = pod_over or None
    if opt_keep is not None:
        SOLVER.opt.clear(); SOLVER.opt.update(opt_keep)
        LL.IK_CLAMPS.clear()
        F = frames()
        F, it2 = lift_loop(F, 6)
    ramp_rep = {"keys": 0, "raised": 0}

    def ramp_repair(idx, wts):
        """moves: inside a junction ramp the pods are a blend of this clip's solve and the next / previous clip's value, which
        no longer clears the arm where the poses differ (A_KnockBack's first 36 keys: 8.9 cm). Per key the least raise of
        hinge / slide that clears (PodSolver.repair, on the arm WITHOUT this key's slide / correction), smoothed, x (1 - w)."""
        if SOLVER is None or pods_off or not idx:
            return
        FF = [F[i] for i in idx]
        for s in "LR":
            base = np.array([podk[i][s] for i in idx], float)
            dl = np.zeros(len(idx))
            ds = np.zeros(len(idx))
            for j, f in enumerate(FF):
                Kc = K_of(f[3]); Kb = {g: Kc[g] for g in ("TORSO", "HEAD", "HOOD", "ROOF")}
                th, be, ga, sl = (float(x) for x in base[j])
                u = SOLVER.PIV[f"UPPERARM_{s}"] - SOLVER.PIV["TORSO"]
                Cm = PODS.tr(t=u + SOLVER.slide_vec(s, sl)) @ PODS.tr(SOLVER.arm_R(be, ga, s)) @ PODS.tr(t=-u)
                Ka = {g: np.linalg.solve(Cm, Kc[g]) for g in (f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}")}
                v, dd = SOLVER.repair(Kb, Ka, s, th, be, ga, sl)
                dl[j] = max(0.0, v[0] - th); ds[j] = max(0.0, v[3] - sl)
            if dl.max() <= 0 and ds.max() <= 0:
                continue
            dl = PODS.smooth(dl, False, w=2, sig=1.5); ds = PODS.smooth(ds, False, w=2, sig=1.5)
            for j, i in enumerate(idx):
                k_ = 1.0 - float(wts[j])
                v = list(podk[i][s]); v[0] += dl[j] * k_; v[3] += ds[j] * k_
                podk[i] = dict(podk[i]); podk[i][s] = tuple(v)
            ramp_rep["keys"] += len(idx); ramp_rep["raised"] += int(((dl > 0) | (ds > 0)).sum())

    # junction: the end of this clip ramps its body tracks (lift, reach drop, pods) to the next clip's key 0 (moves: or to the
    # key at a phase, "A_Run@0.5": A_LandRoll_Mirror enters the run on the other foot, its sidecar end_run_phase)
    jblend = None
    nxt, nph = (JUNC.get(clip) or "").partition("@")[0::2]
    if nxt and os.path.exists(os.path.join(OUTC, nxt + TAG + ".json")):
        rr = json.load(open(os.path.join(OUTC, nxt + TAG + ".json")))
        k0 = int(round(float(nph) * (rr["keys"] - 1))) if nph else 0
        d0 = rr["reach_drop_cm"][k0] / 100.0; l0 = rr["lift_cm"][k0] / 100.0
        p0 = {s: tuple(rr.get("pods", {}).get(s, {}).get("track", [[0.0, 0.0, 0.0, 0.0]] * (k0 + 1))[k0]) for s in "LR"}
        nb = min(JBLEND, nc - 1)
        for i in range(nc - nb, nc):
            w_ = LL.smooth((i - (nc - 1 - nb)) / nb)
            drop[i] = drop[i] * (1 - w_) + d0 * w_; lift[i] = lift[i] * (1 - w_) + l0 * w_
            podk[i] = {s: tuple(a * (1 - w_) + b * w_ for a, b in zip(podk[i][s], p0[s])) for s in "LR"}
        LL.IK_CLAMPS.clear()
        F = frames()
        ri = list(range(nc - nb, nc)); ramp_repair(ri, [LL.smooth((i - (nc - 1 - nb)) / nb) for i in ri])
        LL.IK_CLAMPS.clear()
        F = frames()
        jblend = {"keys": nb, "into": nxt + TAG + f" key {k0}", "reach_drop_to_cm": round(d0 * 100, 3), "lift_to_cm": round(l0 * 100, 3),
                  "pods_to": p0}
    # the same at the start: the first keys ramp from the previous clip's LAST key (e.g. A_Idle -> A_KnockBack)
    prv = JUNC_START.get(clip)
    if prv and os.path.exists(os.path.join(OUTC, prv + TAG + ".json")):
        rr = json.load(open(os.path.join(OUTC, prv + TAG + ".json")))
        d1 = rr["reach_drop_cm"][-1] / 100.0; l1 = rr["lift_cm"][-1] / 100.0
        p1 = {s: tuple(rr.get("pods", {}).get(s, {}).get("track", [[0.0, 0.0, 0.0, 0.0]])[-1]) for s in "LR"}
        nb = min(JBLEND, nc - 1)
        for i in range(0, nb + 1):
            w_ = 1.0 - LL.smooth(i / nb)
            drop[i] = drop[i] * (1 - w_) + d1 * w_; lift[i] = lift[i] * (1 - w_) + l1 * w_
            podk[i] = {s: tuple(a * (1 - w_) + b * w_ for a, b in zip(podk[i][s], p1[s])) for s in "LR"}
        LL.IK_CLAMPS.clear()
        F = frames()
        ri = list(range(0, nb + 1)); ramp_repair(ri, [1.0 - LL.smooth(i / nb) for i in ri])
        LL.IK_CLAMPS.clear()
        F = frames()
        jblend = dict(jblend or {}, start={"keys": nb, "from": prv + TAG + " last key", "reach_drop_from_cm": round(d1 * 100, 3),
                                           "lift_from_cm": round(l1 * 100, 3), "pods_from": p1})
    # moves: the air hold - where the jet holds its centroid at its AirZ, the car's visible (exporter) centroid sits at AIRZ_M
    # above the root (the vertical offset goes into the lift track, so the whole pose moves rigidly)
    air_hold_info = None
    if airhold.any():
        for it_ in range(3):
            cz = np.array([vis_centroid(f[3])[2] for f in F])
            dz = np.where(airhold, AIRZ_M - cz, 0.0)
            if np.abs(dz).max() < 1e-5:
                break
            lift[:] = lift + dz
            LL.IK_CLAMPS.clear()
            F = frames()
        cz = np.array([vis_centroid(f[3])[2] for f in F])
        air_hold_info = {"keys": int(airhold.sum()), "air_centroid_cm": round(AIRZ_M * 100, 3),
                         "centroid_z_cm_range": [round(float(cz[airhold].min()) * 100, 4), round(float(cz[airhold].max()) * 100, 4)]}
    if lp == "n":
        for arr in (lift, drop):
            dd_ = arr[0] - arr[nc - 1]
            for j_ in range(SEAM_RAMP):
                arr[nc - 1 - j_] += dd_ * LL.smooth((SEAM_RAMP - j_) / SEAM_RAMP)
        for j_ in range(SEAM_RAMP):
            w_ = LL.smooth((SEAM_RAMP - j_) / SEAM_RAMP)
            podk[nc - 1 - j_] = {s_: tuple(a * (1 - w_) + b * w_ for a, b in zip(podk[nc - 1 - j_][s_], podk[0][s_])) for s_ in "LR"}
        LL.IK_CLAMPS.clear()
        F = frames()
    if loop:
        # moves: the last key repeats key 0 (keys - 1 = one cycle, as the jet's loops): every per-key input of the seam key
        # equals key 0's, so the two poses are the same to the float (spec 2.12: A_Run seam < 0.01 cm)
        lift[nc - 1] = lift[0]; drop[nc - 1] = drop[0]; locks[nc - 1] = dict(locks[0]); podk[nc - 1] = dict(podk[0])
        F[nc - 1] = solve_frame(*jet_at(d, xs[nc - 1]), lift[nc - 1], flat[nc - 1], pole_stats, locks[nc - 1], drop=drop[nc - 1],
                                pod=podk[nc - 1], air=bool(airk[nc - 1]), fq=fqk[nc - 1] if fqk else None)
    clamps = list(LL.IK_CLAMPS)
    # ------------------------------------------------------------------ measures
    MJs = [f[2] for f in F]; MCs = [f[3] for f in F]
    carrier_c = np.stack([np.zeros(nc), -v_c * tcar, np.zeros(nc)], 1)
    carrier_j = np.stack([np.zeros(nc), -v_j * xs / FPS, np.zeros(nc)], 1)
    arm_dev, arm_dev_free = {}, {}
    fixed = {s: np.array([abs(f[4]["arm_fix_cm"][s]) > 0 for f in F]) for s in "LR"}
    corr = {s: np.array([max(abs(podk[i][s][1]), abs(podk[i][s][2])) > 0.05 for i in range(nc)]) for s in "LR"}
    arm_dev_nocorr = {}
    for g in [f"{a}_{s}" for s in "LR" for a in ("UPPERARM", "FOREARM", "HAND")]:
        dev = np.array([math.degrees((wrot(mc, g) @ DIR_C[g]).angle(wrot(mj, g) @ DIR_J[g])) for mc, mj in zip(MCs, MJs)])
        arm_dev[g] = round(float(dev.max()), 3)
        fr_ = ~fixed[g[-1]]
        arm_dev_free[g] = round(float(dev[fr_].max()), 3) if fr_.any() else None
        fr2 = fr_ & ~corr[g[-1]]
        arm_dev_nocorr[g] = round(float(dev[fr2].max()), 3) if fr2.any() else None
    arm_fix = {s: {"keys": int(fixed[s].sum()), "max_dz_cm": round(max(abs(f[4]["arm_fix_cm"][s]) for f in F), 2)} for s in "LR"}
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
    slide_j5 = {s: round(drift(ikf_j[s], jff5[s], xs / FPS) * 100, 3) for s in "LR"}
    slide_j = {s: round(drift(ikf_j[s], jet_ff[s], xs / FPS) * 100, 3) for s in "LR"}
    slide_c_5 = {s: round(drift(ikf_c[s], ff5_c[s], tcar) * 100, 3) for s in "LR"}
    slide_c_map = {s: round(drift(ikf_c[s], ff_map[s], tcar) * 100, 3) for s in "LR"}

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
        oc = np.array([_offv(mc, s) for mc in MCs]); oj = np.array([_offv(mj, s) for mj in MJs]) * S_R
        rc = _turn(oc) * FPS; rj = _turn(oj) * FPS
        ac = np.linalg.norm(kc[2:] - 2 * kc[1:-1] + kc[:-2], axis=1) * 100 if nc > 2 else np.zeros(1)
        aj = np.linalg.norm(kj[2:] - 2 * kj[1:-1] + kj[:-2], axis=1) * 100 if nc > 2 else np.zeros(1)
        knee[s] = {"kink_max_cm": round(float(ac.max()), 2), "kink_max_key": int(np.argmax(ac)) + 1,
                   "jet_kink_max_cm": round(float(aj.max()), 2),
                   "turn_rate_max_dps": round(float(rc.max()), 0), "jet_turn_rate_max_dps": round(float(rj.max()), 0),
                   "turn_rate_max_key": int(np.argmax(rc)) + 1}
    # ground contact kept: wherever the jet touches (lowest vertex x s_r <= 2 cm) the car's lowest vertex within 2 cm of z 0
    jlow = np.array([body_low(mj, PIV_J, ORD_J, VJs) for mj in MJs]) * S_R
    clow = np.array([car_min_z(mc, ORD_C, True) for mc in MCs])
    tch = (jlow <= 0.02) & ~airk                                   # moves: the jet's air root plane is not a floor
    gap = np.where(tch, clow, -np.inf)
    contact = {"jet_touch_keys": int(tch.sum()), "car_float_max_cm": round(float(gap.max()) * 100, 2) if tch.any() else None,
               "car_float_max_t": round(float(tcar[int(np.argmax(gap))]), 4) if tch.any() else None,
               "keys_car_airborne_while_jet_touches": int((tch & (clow > 0.02)).sum()),
               "keys_airborne_pm1key": int((tch & (np.minimum(np.minimum(clow, np.r_[clow[1:], clow[-1]]), np.r_[clow[0], clow[:-1]]) > 0.02)).sum()),
               "jet_body_contact_keys": int(contact_mask.sum())}
    low_sole = min(float(foot_low[s][ground].min()) for s in "LR") if ground.any() else None
    low_all_t = None
    if ground.any():
        zz = np.array([clow[i] if g_ else 9 for i, g_ in enumerate(ground)]); low_all_t = round(float(tcar[int(np.argmin(zz))]), 4)
    low_all = float(clow[ground].min()) if ground.any() else None
    chk = {"clip": clip, "version": CFG["version"], "pod_mode": POD_MODE, "keys_jet": nj, "keys_car": nc, "dur_jet": dur_j,
           "dur_car": round(dur_c, 5), "k_eff": round(kk, 5), "k_sqrt_sr": round(K, 5), "carrier_jet": v_j, "carrier_car": round(v_c, 4),
           "loop": loop, "supine": supine, "ik_clamps": len(clamps), "ik_clamp_worst_ratio": (max(c[1] for c in clamps) if clamps else None),
           "ik_err_max_mm": round(max(f[4]["ik_err"] for f in F) * 1000, 3), "knee_pole": pole_stats,
           "junction_blend": jblend, "lift_max_cm": round(float(lift.max()) * 100, 2), "lift_min_cm": round(float(lift.min()) * 100, 2),
           "reach_drop_max_cm": round(float(drop.max()) * 100, 2),
           "arm_dir_dev_deg": arm_dev, "arm_dir_max_deg": max(arm_dev.values()),
           "arm_dir_dev_deg_outside_hand_ground_fix": arm_dev_free, "hand_ground_fix": arm_fix,
           "arm_dir_max_deg_outside_fix": max([v for v in arm_dev_free.values() if v is not None] or [0.0]),
           "arm_dir_max_deg_outside_fix_and_pod_correction": max([v for v in arm_dev_nocorr.values() if v is not None] or [0.0]),
           "pods": pod_stats,
           "foot_flat_car": ff_c, "foot_slide_cm": slide_c, "foot_slide_cm_on_jet_flat_xk": slide_c_map,
           "foot_flat_car_5cm_only": ff5_c, "foot_slide_cm_5cm_only": slide_c_5,
           "jet_foot_slide_cm_5cm_rule": slide_j5, "jet_foot_slide_cm_shipped_flat": slide_j,
           "lowest_sole_cm": round(low_sole * 100, 2) if low_sole is not None else None,
           "lowest_vertex_cm": round(low_all * 100, 2) if low_all is not None else None, "lowest_vertex_t": low_all_t,
           "ground_keys": int(ground.sum()),
           "knee_continuity": knee, "ground_contact": contact, "air_keys": int(airk.sum()), "air_hold": air_hold_info,
           "pods_off": pods_off, "ramp_repair": ramp_rep}
    # supine: the car's back (ROOF) on z 0 where the jet's back rests on the ground (or the root plane)
    if supine:
        jt = np.array([body_low(mj, PIV_J, JET_TRUNK, VJs) for mj in MJs]) * S_R
        roof = np.array([float(pts_world(mc, PIV_C, "ROOF", VCs["ROOF"])[:, 2].min()) for mc in MCs])
        trunk = np.array([car_min_z(mc, CAR_TRUNK) for mc in MCs])
        lowest_g = [min(CAR_TRUNK, key=lambda g: float(pts_world(mc, PIV_C, g, VCs[g])[:, 2].min())) for mc in MCs]
        rest_k = jt <= 0.02
        pitch = np.array([math.degrees((wrot(mj, "TORSO") @ Vector((0, 0, 1))).angle(Vector((0, 0, 1)))) for mj in MJs])
        chk["supine_rows"] = {"jet_trunk_on_plane_keys": int(rest_k.sum()),
                         "roof_low_cm_where_jet_trunk_rests": [round(float(roof[rest_k].min()) * 100, 2), round(float(roof[rest_k].max()) * 100, 2)] if rest_k.any() else None,
                         "trunk_low_cm_where_jet_trunk_rests_max": round(float(trunk[rest_k].max()) * 100, 2) if rest_k.any() else None,
                         "roof_is_lowest_trunk_group_keys": int(sum(1 for i in np.nonzero(rest_k)[0] if lowest_g[i] == "ROOF")),
                         "lowest_trunk_groups": sorted({lowest_g[i] for i in np.nonzero(rest_k)[0]}),
                         "jet_torso_pitch_deg_range": [round(float(pitch.min()), 1), round(float(pitch.max()), 1)]}
    ev = side["events"] if isinstance(side["events"], list) else json.loads(side["events"])
    ev_c = [dict(e, t=round(e["t"] * kk, 5)) for e in ev]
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
    hp = []
    for e in ev_c:
        if e["name"] == "hand_plant":
            i = min(int(round(e["t"] * FPS)), nc - 1)
            for sd in (["L", "R"] if e.get("side") in (None, "B") else [e["side"]]):
                g = f"HAND_{sd}"
                zc = float(pts_world(MCs[i], PIV_C, g, VC[g])[:, 2].min()); zj = float(pts_world(MJs[i], PIV_J, g, VJ[g])[:, 2].min())
                w_ = range(max(0, i - 12), min(nc, i + 13))
                zmin = min(float(pts_world(MCs[j], PIV_C, g, VC[g])[:, 2].min()) for j in w_)
                hp.append({"t": e["t"], "side": sd, "hand_low_cm_car": round(zc * 100, 2), "hand_low_cm_jet": round(zj * 100, 2),
                           "hand_low_cm_jet_x_sr": round(zj * S_R * 100, 2), "hand_low_cm_car_min_pm0.1s": round(zmin * 100, 2)})
    chk["hand_plants"] = hp
    # turns: the body yaw track (TORSO forward projected on the ground) vs the jet's, and the end yaw
    if "yaw_track_deg" in side or clip.startswith("A_TurnInPlace"):
        def yaw(M):
            f_ = wrot(M, "TORSO") @ Vector((0, -1, 0)); return math.degrees(math.atan2(-f_.x, -f_.y))
        yc = np.unwrap(np.radians([yaw(m) for m in MCs])); yj = np.unwrap(np.radians([yaw(m) for m in MJs]))
        chk["turn"] = {"car_end_yaw_deg": round(math.degrees(yc[-1] - yc[0]), 2), "jet_end_yaw_deg": round(math.degrees(yj[-1] - yj[0]), 2),
                       "max_yaw_diff_deg": round(float(np.degrees(np.abs((yc - yc[0]) - (yj - yj[0]))).max()), 3)}
    # the blaster (spec 2.9): Muzzle_R on FOREARM_R, its axis vs the actor forward at frame 0 (and over the clip)
    if clip in ("A_ShootAim_R", "A_ShootRecoil_R"):
        sock = json.load(open(SN["jet_sockets"]))["sockets"]["Muzzle_R"]
        axJ_b = Vector((sock["firing_axis_ue_bone"][0], -sock["firing_axis_ue_bone"][1], sock["firing_axis_ue_bone"][2])).normalized()
        locJ_b = Vector((sock["location_cm"][0], -sock["location_cm"][1], sock["location_cm"][2])) / 100.0      # m, jet bone space
        Ag = A_G["FOREARM_R"].to_matrix()
        axC_b = (Ag.inverted() @ axJ_b).normalized()
        # car muzzle: the car fist end along its own axis + 25 cm x s_r, the jet's barrel offset off the axis x s_r (turned by A_g^-1)
        Pf = np.concatenate([(VC["FOREARM_R"] - np.array(PIV_C["FOREARM_R"][:])), (VC["HAND_R"] - np.array(PIV_C["FOREARM_R"][:]))]) * S_C
        fist_c = float((Pf @ np.array(axC_b[:])).max())
        along_j = locJ_b.dot(axJ_b); perp_j = locJ_b - axJ_b * along_j
        locC_b = axC_b * (fist_c + 0.25 * S_R) + (Ag.inverted() @ perp_j) * S_R
        fwd = Vector((0, -1, 0))
        devs = [math.degrees((wrot(mc, "FOREARM_R") @ axC_b).angle(fwd)) for mc in MCs]
        devj = [math.degrees((wrot(mj, "FOREARM_R") @ axJ_b).angle(fwd)) for mj in MJs]
        ue_ax = (axC_b.x, -axC_b.y, axC_b.z)
        rot_ = {"pitch": round(math.degrees(math.atan2(ue_ax[2], math.hypot(ue_ax[0], ue_ax[1]))), 3),
                "yaw": round(math.degrees(math.atan2(ue_ax[1], ue_ax[0])), 3), "roll": 0.0}
        chk["blaster"] = {"axis_dev_deg_frame0_car": round(devs[0], 3), "axis_dev_deg_frame0_jet": round(devj[0], 3),
                          "axis_dev_deg_max_car": round(max(devs), 3), "axis_dev_deg_max_jet": round(max(devj), 3),
                          "BlasterScale": round(S_SPEC, 4), "blaster_len_cm_scaled": round(216.0 * S_SPEC, 1),
                          "socket_proposal": {"bone": "FOREARM_R", "location_cm": [round(locC_b.x * 100, 2), round(-locC_b.y * 100, 2), round(locC_b.z * 100, 2)],
                                              "rotation_deg": rot_, "firing_axis_ue_bone": [round(v, 4) for v in ue_ax],
                                              "space": "UE bone space of FOREARM_R (Blender bone space, Y negated), cm; +X = firing",
                                              "fist_end_m": round(fist_c, 3)}}
        if clip == "A_ShootAim_R":
            json.dump({"space": chk["blaster"]["socket_proposal"]["space"], "BlasterScale": round(S_SPEC, 4),
                       "sockets": {"Muzzle_R": chk["blaster"]["socket_proposal"]},
                       "notes": "car Muzzle_R proposal (P12): the jet's firing axis turned by A_g(FOREARM_R)^-1 so it points where the jet's does; "
                                "muzzle 25 cm x s_r past the car's own fist end, the jet's barrel offset x s_r. Attach SM_ArmBlaster at BlasterScale."},
                      open(os.path.join(OUTC, "sockets_car" + TAG + ".json"), "w"), indent=1)
    # ------------------------------------------------------------------ write the clip (loco work-clip layout, car order)
    frames_out = [[list(map(lambda v: round(v, 6), f[0]))] + [[round(c, 7) for c in f[1][g]] for g in ORD_C] for f in F]
    cen = []
    for i in range(0, nc, 5):
        P = np.concatenate([pts_world(MCs[i], PIV_C, g, VCs[g]) for g in ORD_C]); c = P.mean(0)
        cen.append([round(tcar[i], 5), round(float(c[0]) * 100, 2), round(float(-c[1]) * 100, 2), round(float(c[2]) * 100, 2)])
    keep = {k: side[k] for k in ("layer", "additive_ref", "hit_from", "supine", "supine_end", "roll_type", "chain", "end_run_phase",
                                 "aim_axis", "push_foot", "end_body") if k in side}
    for k in ("can_move_t", "hit_t"):
        if k in side and isinstance(side[k], (int, float)):
            keep[k] = round(side[k] * kk, 5)
    if "yaw_track_deg" in side:
        keep["yaw_track_deg"] = [[round(t * kk, 5), y] for t, y in side["yaw_track_deg"]]
    if "foot_contact" in side:
        keep["foot_contact"] = {s: mtimes(side["foot_contact"][s], kk) for s in side["foot_contact"]}
    out = {"clip": clip, "char": "car", "version": CFG["version"], "fps": FPS, "loop": loop, "duration": round(dur_c, 5), "keys": nc,
           "carrier_speed": round(v_c, 4), "phases": [{"t0": round(p["t0"] * kk, 5), "t1": round(p["t1"] * kk, 5), "kind": p["kind"]}
                                                      for p in phases],
           "events": ev_c, "foot_flat": ff_c, "order": ORD_C,
           "frames_layout": "[RIG_WORLD location m (root-relative, no rotation)] + 22 local quats (w,x,y,z) in order",
           "frames": frames_out, "lift_cm": [round(float(x) * 100, 3) for x in lift], "reach_drop_cm": [round(float(x) * 100, 3) for x in drop],
           "centroid_sample_mean_cm": cen,
           "derived_from": f"jet {clip} (SourceArt/character/{SRC[clip]}/{clip}.fbx) via p12_retarget/retarget_groups.py ({CFG['version']}), s_r {S_R:.5f}, k' {kk:.5f}",
           "loc_offsets_chain": ({g: [[round(c, 6) for c in f[5][g]] for f in F] for g in F[0][5]} if F[0][5] else {}),
           "loc_offsets_note": "per key, chain units, LOCAL to the parent (TORSO), ADDED to the bone's rest offset (pivot - parent pivot); "
                               "x S_m_per_unit x 100 = cm in Blender bone space (UE: Y negated). Used by the pod hinge (SHOULDER_L/R) and the "
                               "shoulder slide (UPPERARM_L/R) only.",
           "pods": ({s: {"track": [[round(v, 3) for v in podk[i][s]] for i in range(nc)], "fields": "hinge deg, arm abduction deg, arm flexion deg, shoulder slide cm (outward)"}
                     for s in "LR"} if SOLVER else {}),
           "mapping": {"s_r": S_R, "k_eff": kk, "A_g_deg": A_DEG, "new_groups_at_rest": [g for g in NEW if not g.startswith("SHOULDER") or SOLVER is None],
                       "pod_mode": POD_MODE, "hinge": HINGE_INFO, "dropped": ["CANOPY", "WING_L", "WING_R"], "S_m_per_unit": S_C}}
    out.update(keep)
    if "punch" in chk:
        sd = "R" if clip.endswith("_R") else "L"
        out.update({"hit_limb": f"HAND_{sd}", "hit_t": chk["punch"]["hit_t_car"], "hit_reach_m": chk["punch"]["hit_reach_m_car"]})
    json.dump(out, open(os.path.join(OUTC, clip + TAG + ".json"), "w"))
    if loop:
        P0 = np.concatenate([pts_world(MCs[0], PIV_C, g, VCs[g]) for g in ORD_C]); P1 = np.concatenate([pts_world(MCs[-1], PIV_C, g, VCs[g]) for g in ORD_C])
        Q0 = np.concatenate([pts_world(MJs[0], PIV_J, g, VJs[g]) for g in ORD_J]); Q1 = np.concatenate([pts_world(MJs[-1], PIV_J, g, VJs[g]) for g in ORD_J])
        chk["loop_seam_cm"] = {"car": round(float(np.linalg.norm(P0 - P1, axis=1).max()) * 100, 3),
                               "jet": round(float(np.linalg.norm(Q0 - Q1, axis=1).max()) * 100, 3)}
    # clips (lambo_clips, rule 23): the ankle (FOOT pivot) travel per key, and the foot_roll re-timing when the clip has one
    ank_step = {s: np.linalg.norm(np.diff(np.array([list(mc[f"FOOT_{s}"].translation) for mc in MCs]), axis=0), axis=1) * 100
                for s in "LR"}
    chk["ankle_step_cm_per_key_max"] = {s: round(float(ank_step[s].max()), 2) if len(ank_step[s]) else 0.0 for s in "LR"}
    if foot_roll_info is not None:
        chk["foot_roll"] = foot_roll_info
    chk["seconds"] = round(time.time() - tc, 1)
    json.dump(chk, open(os.path.join(OUTK, clip + TAG + "_checks.json"), "w"), indent=1)
    SUMMARY["clips"][clip] = chk
    print("CLIP", clip, json.dumps({k: chk.get(k) for k in ("keys_car", "ik_clamps", "lift_max_cm", "reach_drop_max_cm", "arm_dir_max_deg_outside_fix",
                                                           "foot_slide_cm", "lowest_sole_cm", "lowest_vertex_cm", "pods", "ground_contact", "seconds")}), flush=True)

pj = os.path.join(OUTK, f"summary{TAG}.json")
if os.path.exists(pj):
    prev = json.load(open(pj)); prev["clips"].update(SUMMARY["clips"])
    for k in SUMMARY:
        if k != "clips":
            prev[k] = SUMMARY[k]
    SUMMARY = prev
json.dump(SUMMARY, open(pj, "w"), indent=1)
print("RETARGET_DONE", round(time.time() - T0, 1), "s_r", S_R, "s", S_SPEC, "A_g", A_DEG, "hinge", HINGE_INFO)
