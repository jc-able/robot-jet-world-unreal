"""loco_lib: shared machinery for the new locomotion clips (char_locomotion, Robot Jet World).

Runs inside Blender's Python (mathutils + numpy); needs no .blend. The rig is the film's hinge rig (master v5_rev5):
RIG_WORLD (metres, scale 8, here translation only) -> 17 group empties (chain units, rest = rig.json pivots, identity).
Pose = {group: (loc chain Vector, Quaternion)} with group locs at rest; the body moves through RIG_WORLD's location.
Clip world: metres, forward -Y, up +Z, robot's left +X, ground z = 0.

Pieces copied from the film code (read only, ~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blender_ultra):
leg_ik / ankle_flat / ankle_from_toe (ultra_motion.py), pole_frame / solve_leg / sagittal_pole (build_ultra.py v5.2-v5.3),
the Tripo upper-body mapping of _run_upper_gait (TORSO <- preset CHEST world turn, arms <- preset locals under the chest).
"""
import json, math, os
import numpy as np
from mathutils import Vector, Quaternion, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
FILM = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch")
S = 8.0
D = math.radians
G_ACC = 9.81
rig = json.load(open(f"{FILM}/blockout/chain/fitdata/rig.json"))
PIV = {g: Vector(v) for g, v in rig["pivots"].items()}
PAR = dict(rig["parent"])
ORDER = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R", "HAND_R",
         "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
DUMP = json.load(open(os.path.join(WORK, "master_dump.json")))
GA, GC = {}, {}
for _n, _p in DUMP["parts"].items():
    g = _p["group"]; a = _p["area_m2"]
    GA[g] = GA.get(g, 0.0) + a
    GC[g] = GC.get(g, Vector((0, 0, 0))) + Vector(_p["c_local"]) * a
for g in GC:
    GC[g] = GC[g] / GA[g]
A_TOT = sum(GA.values())
PTS = {g: np.array(v) for g, v in DUMP["group_pts"].items()}
SOLE_Z, TOE_Y, HEEL_Y = -0.5, -0.1477, 0.0734               # chain rest (ultra_motion)
TOE_TO_ANKLE = Vector((0.0, PIV["FOOT_L"].y - TOE_Y, PIV["FOOT_L"].z - SOLE_Z))
HEEL_TO_ANKLE = Vector((0.0, PIV["FOOT_L"].y - HEEL_Y, PIV["FOOT_L"].z - SOLE_Z))
ANKLE_H = PIV["FOOT_L"].z - SOLE_Z                          # 0.1 chain = 0.8 m
MID_Y = (TOE_Y + HEEL_Y) / 2
LEG = {}
for _s in "LR":
    H, K, A = PIV[f"THIGH_{_s}"], PIV[f"SHIN_{_s}"], PIV[f"FOOT_{_s}"]
    d1 = (K.y - H.y, K.z - H.z); d2 = (A.y - K.y, A.z - K.z)
    LEG[_s] = dict(H=H, K=K, A=A, L1=math.hypot(*d1), L2=math.hypot(*d2), th1=math.atan2(d1[0], -d1[1]), th2=math.atan2(d2[0], -d2[1]))
IK_CLAMPS = []


# ------------------------------------------------------------------------------------------------ small math
def qxyz(x, y, z):
    return (Matrix.Rotation(D(x), 4, "X") @ Matrix.Rotation(D(y), 4, "Y") @ Matrix.Rotation(D(z), 4, "Z")).to_quaternion()


def qypr(yaw, pitch, roll):
    """Rz(yaw) Rx(pitch) Ry(roll) (Blender 'YXZ', like RIG_WORLD); +pitch tips the top forward, +roll to the left"""
    return Euler((D(pitch), D(roll), D(yaw)), "YXZ").to_quaternion()


def ypr(q):
    e = q.to_euler("YXZ"); return math.degrees(e.z), math.degrees(e.x), math.degrees(e.y)


def smooth(u):
    u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def smoother(u):
    u = min(1.0, max(0.0, u)); return u * u * u * (u * (6 * u - 15) + 10)


def lerp(a, b, u):
    return a + (b - a) * u


def qslerp(a, b, u):
    if a.dot(b) < 0:
        b = -b
    return a.slerp(b, u)


def qscale(q, k):
    """rotation q scaled by k about its own axis (k may exceed 1)"""
    if q.w < 0:
        q = -q
    ang = 2 * math.acos(max(-1.0, min(1.0, q.w)))
    if ang < 1e-9:
        return Quaternion()
    ax = Vector((q.x, q.y, q.z)).normalized()
    return Quaternion(ax, ang * k)


def qangle(a, b):
    return math.degrees(a.rotation_difference(b).angle) if True else 0.0


def catmull(knots, u):
    """Catmull-Rom through (u_k, Vector) knots with non-uniform knot times (ultra_motion)"""
    ks = knots
    for i in range(len(ks) - 1):
        if ks[i][0] <= u <= ks[i + 1][0] or i == len(ks) - 2:
            t0, p0 = ks[i]; t1, p1 = ks[i + 1]
            pm = ks[i - 1] if i > 0 else (t0 - (t1 - t0), p0 - (p1 - p0))
            pn = ks[i + 2] if i + 2 < len(ks) else (t1 + (t1 - t0), p1 + (p1 - p0))
            h = max(1e-6, t1 - t0); s_ = min(1.0, max(0.0, (u - t0) / h))
            m0 = (p1 - pm[1]) / (t1 - pm[0]) * h; m1 = (pn[1] - p0) / (pn[0] - t0) * h
            s2, s3 = s_ * s_, s_ * s_ * s_
            return p0 * (2 * s3 - 3 * s2 + 1) + m0 * (s3 - 2 * s2 + s_) + p1 * (-2 * s3 + 3 * s2) + m1 * (s3 - s2)
    return ks[-1][1]


def hermite_keys(keys, t):
    """keys: [(t, value)] (float or Vector), Catmull-Rom style tangents with flat ends: smooth value at t"""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        t0, p0 = keys[i]; t1, p1 = keys[i + 1]
        if t0 <= t <= t1:
            break
    h = t1 - t0; u = (t - t0) / h
    m0 = 0 * p0 if i == 0 else (p1 - keys[i - 1][1]) / (t1 - keys[i - 1][0]) * h
    m1 = 0 * p1 if i + 2 >= len(keys) else (keys[i + 2][1] - p0) / (keys[i + 2][0] - t0) * h
    u2, u3 = u * u, u * u * u
    return p0 * (2 * u3 - 3 * u2 + 1) + m0 * (u3 - 2 * u2 + u) + p1 * (-2 * u3 + 3 * u2) + m1 * (u3 - u2)


# ------------------------------------------------------------------------------------------------ rig / FK / centroid
def rest_local():
    return {g: (PIV[g] - (PIV[PAR[g]] if PAR[g] else Vector((0, 0, 0))), Quaternion((1, 0, 0, 0))) for g in ORDER}


def pose_from(rots, base=None):
    p = dict(base or rest_local())
    for g, q in rots.items():
        p[g] = (p[g][0], q.normalized())
    return p


def world_matrix(wloc):
    return Matrix.Translation(Vector(wloc)) @ Matrix.Scale(S, 4)


def fk(pose, wloc):
    """world matrices (metres, incl. the x8) of every group"""
    M = {}
    Mw = world_matrix(wloc)
    for g in ORDER:
        loc, q = pose[g]
        Mp = Mw if PAR[g] is None else M[PAR[g]]
        M[g] = Mp @ Matrix.Translation(loc) @ q.to_matrix().to_4x4()
    return M


def centroid(M):
    num = Vector((0, 0, 0))
    for g, a in GA.items():
        num += (M[g] @ GC[g]) * a
    return num / A_TOT


def group_pts_world(M, g):
    A = np.array(M[g]); return PTS[g] @ A[:3, :3].T + A[:3, 3]


def min_z(M, groups=None):
    best, arg = 1e9, None
    for g in (groups or PTS.keys()):
        W = group_pts_world(M, g); i = int(np.argmin(W[:, 2]))
        if W[i, 2] < best:
            best, arg = float(W[i, 2]), g
    return best, arg


def rot_world(M, g):
    """world rotation (no scale) of a group"""
    return M[g].to_quaternion()


def sole_point(M, side):
    """the point under the ankle on the sole plane (foot's own frame), world metres + the foot's world rotation"""
    p = Vector((PIV[f"FOOT_{side}"].x, PIV[f"FOOT_{side}"].y, SOLE_Z)) - PIV[f"FOOT_{side}"]
    return M[f"FOOT_{side}"] @ p, M[f"FOOT_{side}"].to_quaternion()


def foot_corners_world(M, side):
    """toe and heel points (sole plane) of a foot, world metres"""
    P = PIV[f"FOOT_{side}"]
    x = 0.0
    toe = M[f"FOOT_{side}"] @ (Vector((P.x, TOE_Y, SOLE_Z)) - P)
    heel = M[f"FOOT_{side}"] @ (Vector((P.x, HEEL_Y, SOLE_Z)) - P)
    return toe, heel


# ------------------------------------------------------------------------------------------------ feet
def ankle_flat(sole_center_world, wyaw=0.0):
    v = Vector((0.0, (PIV["FOOT_L"].y - MID_Y) * S, ANKLE_H * S))
    return Vector(sole_center_world) + Matrix.Rotation(D(wyaw), 3, "Z") @ v


def ankle_from_toe(toe_world, pitch_deg, wyaw=0.0):
    v = Matrix.Rotation(D(pitch_deg), 3, "X") @ (TOE_TO_ANKLE * S)
    return Vector(toe_world) + Matrix.Rotation(D(wyaw), 3, "Z") @ v


def ankle_from_heel(heel_world, pitch_deg, wyaw=0.0):
    """ankle for a foot pivoting on its heel (pitch < 0 = toe up)"""
    v = Matrix.Rotation(D(pitch_deg), 3, "X") @ (HEEL_TO_ANKLE * S)
    return Vector(heel_world) + Matrix.Rotation(D(wyaw), 3, "Z") @ v


def toe_of_sole(sole_center, wyaw=0.0):
    return Vector(sole_center) + Matrix.Rotation(D(wyaw), 3, "Z") @ Vector((0, (TOE_Y - MID_Y) * S, 0))


def heel_of_sole(sole_center, wyaw=0.0):
    return Vector(sole_center) + Matrix.Rotation(D(wyaw), 3, "Z") @ Vector((0, (HEEL_Y - MID_Y) * S, 0))


# ------------------------------------------------------------------------------------------------ legs (film IK)
def leg_ik(side, ankle, foot_pitch_deg, torso_q, twist=0.0, foot_yaw=0.0, frame=None):
    """ultra_motion.leg_ik v2/v5.2: THIGH, SHIN, FOOT local rotations putting the ankle pivot at `ankle` (RIG_WORLD-local
    chain units); the foot gets the exact world sole orientation Rz(foot_yaw) Rx(foot_pitch)"""
    L = LEG[side]; Tp = PIV["TORSO"]
    RT = torso_q.to_matrix()
    hip = Tp + RT @ (L["H"] - Tp)
    RF = RT @ Matrix.Rotation(-D(twist), 3, "Z") if frame is None else frame
    dvec = RF.inverted() @ (ankle - hip)
    ex, ez = L["A"].x - L["H"].x, L["A"].z - L["H"].z
    gam = math.atan2(ex, -ez) - math.atan2(dvec.x, -dvec.z)
    d2 = Matrix.Rotation(-gam, 3, "Y") @ dvec
    ty, tz = d2.y, d2.z
    d = math.hypot(ty, tz)
    lo, hi = abs(L["L1"] - L["L2"]) * 1.02, (L["L1"] + L["L2"]) * 0.997
    if d > hi or d < lo:
        IK_CLAMPS.append((side, round(d / (L["L1"] + L["L2"]), 3)))
    d = min(max(d, lo), hi)
    gmm = math.atan2(ty, -tz)
    alpha = math.acos(max(-1.0, min(1.0, (L["L1"] ** 2 + d * d - L["L2"] ** 2) / (2 * L["L1"] * d))))
    beta = math.acos(max(-1.0, min(1.0, (L["L1"] ** 2 + L["L2"] ** 2 - d * d) / (2 * L["L1"] * L["L2"]))))
    phi1 = gmm - alpha
    phi2 = phi1 + (math.pi - beta)
    a1 = phi1 - L["th1"]
    a2 = phi2 - L["th2"] - a1
    if frame is None:
        R1 = Matrix.Rotation(-D(twist), 3, "Z") @ Matrix.Rotation(gam, 3, "Y") @ Matrix.Rotation(a1, 3, "X")
    else:
        R1 = RT.inverted() @ frame @ Matrix.Rotation(gam, 3, "Y") @ Matrix.Rotation(a1, 3, "X")
    R2 = Matrix.Rotation(a2, 3, "X")
    Rf = Matrix.Rotation(D(foot_yaw), 3, "Z") @ Matrix.Rotation(D(foot_pitch_deg), 3, "X")
    R3 = (RT @ R1 @ R2).inverted() @ Rf
    return R1.to_quaternion(), R2.to_quaternion(), R3.to_quaternion()


def pole_frame(pose, side, ank_world, wloc, pole):
    """build_ultra v5.2: the leg plane through the hip, the ankle target and a world pole (the knee bends toward it)"""
    RT = pose["TORSO"][1].to_matrix(); Tp = PIV["TORSO"]
    hip = Tp + RT @ (LEG[side]["H"] - Tp)
    v = (Vector(ank_world) - Vector(wloc)) / S - hip
    Z = -v.normalized()
    Y = -(Vector(pole) - Z * Vector(pole).dot(Z))
    Y = Y.normalized() if Y.length > 1e-6 else Vector((0, 1, 0))
    X = Y.cross(Z)
    return Matrix((X, Y, Z)).transposed()


def knee_pole(side, hip_w, ank_w, planted=True, out=0.15, down_max_deg=30.0):
    """build_ultra.sagittal_pole v5.3: the knee's forward perpendicular to the hip-ankle line (a touch outward); a planted
    knee never aims more than ~30 deg below horizontal"""
    v = Vector(ank_w) - Vector(hip_w)
    y, z = v.z, -v.y
    if y > 0.0:
        y, z = -y, -z
    pz = Vector((out if side == "L" else -out, y, z))
    if planted:
        h = math.hypot(pz.x, pz.y)
        pz.z = max(pz.z, -math.tan(D(down_max_deg)) * h)
    return pz.normalized() if pz.length > 1e-6 else Vector((0, -1, 0))


def solve_leg(pose, side, ank_w, foot_pitch, wloc, twist=0.0, foot_yaw=0.0, pole=None, iters=8):
    """leg_ik closed on the FK (re-aim by the residual until the ankle pivot lands within 1 mm); returns error (m)"""
    tgt = Vector(ank_w); err = Vector((0, 0, 0))
    for _ in range(iters):
        fr = pole_frame(pose, side, tgt, wloc, pole) if pole is not None else None
        q1, q2, q3 = leg_ik(side, (tgt - Vector(wloc)) / S, foot_pitch, pose["TORSO"][1], twist=twist, foot_yaw=foot_yaw, frame=fr)
        for g, q in ((f"THIGH_{side}", q1), (f"SHIN_{side}", q2), (f"FOOT_{side}", q3)):
            pose[g] = (pose[g][0], q)
        M = fk(pose, wloc)
        err = Vector(ank_w) - M[f"FOOT_{side}"].translation
        if err.length < 0.001:
            break
        tgt = tgt + err
    return err.length


def hip_world(pose, side, wloc):
    RT = pose["TORSO"][1].to_matrix(); Tp = PIV["TORSO"]
    return Vector(wloc) + S * (Tp + RT @ (LEG[side]["H"] - Tp))


# ------------------------------------------------------------------------------------------------ arms (two-bone, pole)
def _frame(a, n):
    a = a.normalized(); n = (n - a * n.dot(a)).normalized(); b = n.cross(a)
    return Matrix((a, n, b)).transposed()


ARM = {}
for _s in "LR":
    sh, el, wr = PIV[f"UPPERARM_{_s}"], PIV[f"FOREARM_{_s}"], PIV[f"HAND_{_s}"]
    a1, a2 = el - sh, wr - el
    ARM[_s] = dict(a1=a1, a2=a2, L1=a1.length, L2=a2.length, n=a1.cross(a2).normalized())


def arm_ik(pose, side, wrist_w, pole_w, hand_rot_w, wloc):
    """UPPERARM / FOREARM / HAND locals putting the wrist pivot at wrist_w (world metres), the elbow bent toward the world pole
    direction and the hand at the world rotation hand_rot_w. Returns the wrist error (m) after FK."""
    M = fk(pose, wloc)
    Rp = M["TORSO"].to_quaternion().to_matrix()                       # parent (TORSO) world rotation
    sh = M[f"UPPERARM_{side}"].translation
    A = ARM[side]; L1, L2 = A["L1"] * S, A["L2"] * S
    v = Vector(wrist_w) - sh; d = min(max(v.length, abs(L1 - L2) * 1.02), (L1 + L2) * 0.999)
    ax = v.normalized()
    cos1 = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d); ang1 = math.acos(max(-1, min(1, cos1)))
    p = Vector(pole_w); p = (p - ax * p.dot(ax)).normalized()
    elbow = sh + (ax * math.cos(ang1) + p * math.sin(ang1)) * L1
    a1w = elbow - sh; a2w = (sh + ax * d) - elbow
    n_w = a1w.cross(a2w)
    if n_w.length < 1e-9:
        n_w = Rp @ A["n"]
    # rest frames (in the parent frame at rest = RIG_WORLD frame, identity rotations)
    F1r = _frame(A["a1"], A["n"]); F1w = _frame(a1w, n_w.normalized())
    F2r = _frame(A["a2"], A["n"]); F2w = _frame(a2w, n_w.normalized())
    R1 = F1w @ F1r.inverted(); R2 = F2w @ F2r.inverted()
    q1 = (Rp.inverted() @ R1).to_quaternion(); q2 = (R1.inverted() @ R2).to_quaternion()
    q3 = (R2.inverted() @ hand_rot_w.to_matrix()).to_quaternion()
    for g, q in ((f"UPPERARM_{side}", q1), (f"FOREARM_{side}", q2), (f"HAND_{side}", q3)):
        pose[g] = (pose[g][0], q)
    M = fk(pose, wloc)
    return (M[f"HAND_{side}"].translation - Vector(wrist_w)).length


# ------------------------------------------------------------------------------------------------ Tripo preset tables
class Preset:
    """a preset table (work/preset_<name>.json) sampled at native seconds (linear / slerp between 30 fps keys)"""

    def __init__(self, name):
        self.d = json.load(open(os.path.join(WORK, f"preset_{name}.json")))
        self.fps = self.d["fps"]; self.n = self.d["n"]; self.dur = (self.n - 1) / self.fps

    def _ix(self, t):
        x = min(max(t * self.fps, 0.0), self.n - 1 - 1e-9); i = int(math.floor(x)); return i, x - i

    def q(self, table, g, t):
        qs = self.d[table][g]; i, u = self._ix(t)
        return qslerp(Quaternion(qs[i]), Quaternion(qs[min(i + 1, self.n - 1)]), u)

    def v(self, key, t):
        a = self.d[key]; i, u = self._ix(t)
        return Vector(a[i]).lerp(Vector(a[min(i + 1, self.n - 1)]), u)

    def ypr(self, g, t):
        e = self.d[f"{g}_world_ypr_deg"]; i, u = self._ix(t); j = min(i + 1, self.n - 1)
        return tuple(lerp(e[k][i], e[k][j], u) for k in ("yaw", "pitch", "roll"))

    def mean_ypr(self, g, t0=0.0, t1=None):
        e = self.d[f"{g}_world_ypr_deg"]; i0 = int(t0 * self.fps); i1 = int((t1 if t1 is not None else self.dur) * self.fps) + 1
        return tuple(float(np.mean(e[k][i0:i1])) for k in ("yaw", "pitch", "roll"))


def loop_blend(fn, L, B):
    """seamless loop of a time function fn(t) defined on [0, L + B]: out(t) = fn(t) for t >= B, and for t < B a smooth blend
    from fn(t + L) into fn(t), so out(L) == out(0). fn returns a dict of Quaternions / Vectors / floats."""
    def out(t):
        t = t % L
        if t >= B:
            return fn(t)
        a, b = fn(t + L), fn(t); w = smoother(t / B)
        r = {}
        for k in a:
            if isinstance(a[k], Quaternion):
                r[k] = qslerp(a[k], b[k], w)
            else:
                r[k] = a[k] * (1 - w) + b[k] * w
        return r
    return out
