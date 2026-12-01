"""Build the locomotion clips as rig poses (no .blend needed) and measure them.
  Blender -b --factory-startup --python loco_build.py -- [A_Idle A_Walk ...]
Writes work/clips/<Clip>.json: per 120 fps frame the RIG_WORLD location (m) + 17 group local quats, the root (carrier) track,
the visible-surface centroid, sole points, contact flags, events, phases, and the verification numbers.
"""
import sys, os, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from mathutils import Vector, Quaternion, Matrix
import loco_lib as LL
from loco_lib import qxyz, qypr, smooth, smoother, lerp, qslerp, qscale, S, D

FPS = 120
OUTD = os.path.join(HERE, "work", "clips")
os.makedirs(OUTD, exist_ok=True)
ARMS = ("UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R", "HAND_R")
STANCE_X = 0.95                              # idle / landing sole centres at x = +-0.95 m (rest ankles +-0.924)
SOLE_Y0 = LL.PIV["FOOT_L"].y * S - (LL.PIV["FOOT_L"].y - LL.MID_Y) * S     # rest sole-centre y (body at y 0)
FOOT_OUT = 4.0                               # toes turned out (deg)


def mean_quat(qs):
    a = np.array([list(q) if q.w >= 0 else list(-q) for q in qs]).mean(0)
    return Quaternion(a / np.linalg.norm(a))


def neutral_arms(fwd=-4.0, out=3.0, elbow=-15.0, hand=-6.0):
    r = {}
    for side, sg in (("L", 1), ("R", -1)):
        r[f"UPPERARM_{side}"] = qxyz(fwd, -out * sg, 0.0)
        r[f"FOREARM_{side}"] = qxyz(elbow, 0.0, 0.0)
        r[f"HAND_{side}"] = qxyz(hand, 0.0, 0.0)
    return r


def idle_soles():
    return {"L": Vector((STANCE_X, SOLE_Y0, 0.0)), "R": Vector((-STANCE_X, SOLE_Y0, 0.0))}


def plant_legs(pose, wloc, soles, pitch=None, yaw=None, poles=None):
    """both feet planted flat at their sole centres (world), knees forward (film's planted-knee pole rule)"""
    err = 0.0
    for side in "LR":
        fy = (FOOT_OUT if side == "L" else -FOOT_OUT) if yaw is None else yaw[side]
        fp = 0.0 if pitch is None else pitch[side]
        ank = LL.ankle_flat(soles[side], fy) if fp == 0.0 else soles[side]
        hip = LL.hip_world(pose, side, wloc)
        pole = poles[side] if poles else LL.knee_pole(side, hip, ank, planted=True)
        err = max(err, LL.solve_leg(pose, side, ank, fp, wloc, foot_yaw=fy, pole=pole))
    return err


# ================================================================================================ A_Idle
IDLE = dict(L=8.0, Z=3.80, LEAN=3.0, SWAY=0.14, T0=4.0, K=2.11, B=1.5)


def idle_upper_fn():
    """the Tripo idle's upper body over a native window, Froude-slowed x2.11, made seamless (loop blend)"""
    p = IDLE; pre = LL.Preset("idle")
    t_end = p["T0"] + (p["L"] + p["B"]) / p["K"]
    m = pre.mean_ypr("CHEST", p["T0"], t_end)
    ts = np.linspace(p["T0"], t_end, 60)
    mq = {g: mean_quat([pre.q("local_split", g, t) for t in ts]) for g in ARMS + ("HEAD",)}

    def raw(tau):
        tn = p["T0"] + tau / p["K"]
        cy, cp, cr = pre.ypr("CHEST", tn)
        r = dict(cy=cy - m[0], cp=cp - m[1], cr=cr - m[2])
        for g in ARMS + ("HEAD",):
            r[g] = pre.q("local_split", g, tn) @ mq[g].inverted()        # delta from the window mean (parent frame)
        return r
    return LL.loop_blend(raw, p["L"], p["B"])


IDLE_UB = None


def idle_pose(t):
    """(wloc, pose, info) of the idle at time t (seconds, periodic in IDLE['L'])"""
    global IDLE_UB
    if IDLE_UB is None:
        IDLE_UB = idle_upper_fn()
    p = IDLE; w = 2 * math.pi * (t % p["L"]) / p["L"]
    u = IDLE_UB(t)
    breath = math.sin(2 * w + 0.6)                                       # two breaths per loop
    yaw_t = u["cy"] * 0.8
    pitch_t = p["LEAN"] + u["cp"] * 0.3 - 0.6 * breath
    roll_t = u["cr"] * 0.5 + 1.1 * math.sin(w)                           # leans over the loaded leg
    rots = {"TORSO": qypr(yaw_t, pitch_t, roll_t)}
    nb = neutral_arms()
    for g in ARMS:
        rots[g] = qscale(u[g], 0.6) @ nb[g]
    rots["HEAD"] = qscale(u["HEAD"], 0.7) @ qypr(-yaw_t * 0.6, -(pitch_t - 2.0) * 0.8, -roll_t * 0.6)
    rots["WING_L"] = qxyz(0.9 * breath, 0, 0); rots["WING_R"] = qxyz(0.9 * breath, 0, 0)
    rots["CANOPY"] = Quaternion()
    pose = LL.pose_from(rots)
    wloc = Vector((p["SWAY"] * math.sin(w), 0.03 * math.sin(w + 0.4), p["Z"] - 0.018 * math.cos(2 * w) + 0.008 * breath))
    plant_legs(pose, wloc, idle_soles())
    return wloc, pose, {"planted": {"L": True, "R": True}}


def build_idle():
    L = IDLE["L"]; n = int(round(L * FPS))
    frames = [idle_pose(i / FPS) for i in range(n + 1)]                  # n + 1 keys, the last == the first
    return dict(clip="A_Idle", loop=True, carrier_speed=0.0, frames=frames, phases=[[0.0, L, "ground"]], events=[],
                notes=f"Seamless {L:.1f} s idle loop (frame {n} == frame 0). Feet planted flat at x +-{STANCE_X} m (toes out "
                      f"{FOOT_OUT} deg), soft knees (body {IDLE['Z']} m), one slow weight shift L->R ({IDLE['SWAY']} m) with the "
                      f"torso leaning over the loaded leg, two breaths per loop (chest + wings). Upper body = Tripo preset:idle "
                      f"(native {IDLE['T0']}-{IDLE['T0'] + (L + IDLE['B']) / IDLE['K']:.2f} s, Froude time x{IDLE['K']}, chest turn "
                      f"x0.8 / rock x0.5 / pitch x0.3 on TORSO, arm deltas x0.6, head x0.7), loop-blended over {IDLE['B']} s.")


# ================================================================================================ A_Walk
WALK = dict(T=2.35, V=3.5, DUTY=0.60, FOOT_X=0.82, LIFT=0.42, LEAN=3.5, SWAY=0.10, R_MAX=0.985, Z_CAP=3.50,
            HEEL_STRIKE=-15.0, TOE_OFF=30.0, HEEL_RISE=0.62, ROCKER=0.10, YAW_K=1.25, ROLL_K=0.8, PITCH_K=0.3,
            ARM_K=1.6, PRE_TD=0.90, PRE_P=2.3333 / 2)


def walk_foot(side, t):
    """(ankle world, pitch, planted, flat, foot_yaw) of a walking foot; phase 0 = left heel strike at sole y = 0"""
    p = WALK; T = p["T"]; Ls = p["V"] * T; tst = p["DUTY"] * T
    off = 0.0 if side == "L" else T / 2
    x = p["FOOT_X"] if side == "L" else -p["FOOT_X"]
    fy = FOOT_OUT if side == "L" else -FOOT_OUT
    k = math.floor((t - off) / T); tau = (t - off) - k * T                 # time since this foot's last heel strike
    # sole centre of that plant: under the body (rest relation) at mid-stance
    sole = Vector((x, SOLE_Y0 - p["V"] * (off + tst / 2) - k * Ls, 0.0))
    if tau <= tst:                                                         # stance
        u = tau / tst
        if u < p["ROCKER"]:                                                # heel rocker: toe comes down about the heel
            pitch = p["HEEL_STRIKE"] * (1.0 - smooth(u / p["ROCKER"]))
            return LL.ankle_from_heel(LL.heel_of_sole(sole, fy), pitch, fy), pitch, True, False, fy
        if u < p["HEEL_RISE"]:
            return LL.ankle_flat(sole, fy), 0.0, True, True, fy
        pitch = p["TOE_OFF"] * smooth((u - p["HEEL_RISE"]) / (1.0 - p["HEEL_RISE"]))
        return LL.ankle_from_toe(LL.toe_of_sole(sole, fy), pitch, fy), pitch, True, False, fy
    # swing: from this plant's toe-off to the next heel strike
    u = (tau - tst) / (T - tst)
    a0 = LL.ankle_from_toe(LL.toe_of_sole(sole, fy), p["TOE_OFF"], fy)
    nxt = sole - Vector((0, Ls, 0))
    a1 = LL.ankle_from_heel(LL.heel_of_sole(nxt, fy), p["HEEL_STRIKE"], fy)
    s = smoother(u)
    pos = a0.lerp(a1, s)
    pos.z += p["LIFT"] * math.sin(math.pi * min(1.0, u * 1.08)) ** 1.3
    pos.x += (0.06 if side == "L" else -0.06) * math.sin(math.pi * u)      # passes a touch wide of the stance ankle
    pitch = LL.hermite_keys([(0.0, p["TOE_OFF"]), (0.3, 18.0), (0.75, -6.0), (1.0, p["HEEL_STRIKE"])], u)
    return pos, pitch, False, False, fy


def walk_upper(t):
    """Tripo preset:walk upper body on the walk phase (film mapping: TORSO <- chest world turn/rock/pitch; arms <- preset
    locals under the chest, as deltas from their cycle mean in the parent frame)"""
    p = WALK
    if "pre" not in WALK:
        pre = LL.Preset("walk"); WALK["pre"] = pre
        ts = np.linspace(0, pre.dur, 71)
        WALK["mean"] = pre.mean_ypr("CHEST")
        WALK["mq"] = {g: mean_quat([pre.q("local_split", g, x) for x in ts]) for g in ARMS + ("HEAD",)}
    pre = WALK["pre"]; m = WALK["mean"]; mq = WALK["mq"]
    ph = (t / p["T"]) % 1.0
    tn = (p["PRE_TD"] + ph * p["PRE_P"]) % (2 * p["PRE_P"])
    tn2 = (tn + p["PRE_P"]) % (2 * p["PRE_P"])                            # the same phase in the other preset cycle
    cy, cp, cr = [0.5 * (a + b) for a, b in zip(pre.ypr("CHEST", tn), pre.ypr("CHEST", tn2))]
    pq = lambda g: qslerp(pre.q("local_split", g, tn), pre.q("local_split", g, tn2), 0.5)   # two-cycle average: periodic
    w = 2 * math.pi * ph
    yaw_t = (cy - m[0]) * p["YAW_K"]
    roll_t = (cr - m[2]) * p["ROLL_K"] + 1.4 * math.cos(w - 2 * math.pi * 0.3)   # over the stance leg
    pitch_t = p["LEAN"] + (cp - m[1]) * p["PITCH_K"]
    rots = {"TORSO": qypr(yaw_t, pitch_t, roll_t), "CANOPY": Quaternion()}
    nb = neutral_arms(fwd=-2.0, out=3.0, elbow=-18.0, hand=-6.0)
    for g in ARMS:
        d = pq(g) @ mq[g].inverted()
        k = p["ARM_K"] if g.startswith("UPPER") else 0.8
        rots[g] = qscale(d, k) @ nb[g]
    rots["HEAD"] = qscale(pq("HEAD") @ mq["HEAD"].inverted(), 0.5) @ \
        qypr(-yaw_t * 0.7, -(pitch_t - 2.0) * 0.8, -roll_t * 0.6)
    wb = 1.2 * math.sin(2 * math.pi * (2 * ph - 0.15))
    rots["WING_L"] = qxyz(wb, 0, 0); rots["WING_R"] = qxyz(wb, 0, 0)
    return rots, dict(yaw=yaw_t, roll=roll_t, pitch=pitch_t)


def reach_ratio(side, ank_w, wloc, torso_q):
    L = LL.LEG[side]; Tp = LL.PIV["TORSO"]; RT = torso_q.to_matrix()
    hip = Tp + RT @ (L["H"] - Tp)
    dvec = (ank_w - Vector(wloc)) / S - hip
    ex, ez = L["A"].x - L["H"].x, L["A"].z - L["H"].z
    gam = math.atan2(ex, -ez) - math.atan2(dvec.x, -dvec.z)
    d2 = Matrix.Rotation(-gam, 3, "Y") @ dvec
    return math.hypot(d2.y, d2.z) / (L["L1"] + L["L2"])


def walk_xy(t):
    p = WALK; ph = (t / p["T"]) % 1.0
    return Vector((p["SWAY"] * math.cos(2 * math.pi * (ph - 0.3)), -p["V"] * t + 0.03 * math.sin(4 * math.pi * ph), 0.0))


WALK_Z = None


def walk_z_table():
    """pendulum root: per frame the highest body z that keeps every planted foot within R_MAX of full leg reach, smoothed
    (periodic low-pass, 6 harmonics) and lowered uniformly until every frame is feasible"""
    p = WALK; n = int(round(p["T"] * FPS))
    zmax = np.zeros(n)
    for i in range(n):
        t = i / FPS; rots, _ = walk_upper(t); tq = rots["TORSO"]; xy = walk_xy(t)
        lim = p["Z_CAP"]
        for side in "LR":
            ank, pitch, planted, flat, fy = walk_foot(side, t)
            r_max = p["R_MAX"] if planted else 0.99
            lo, hi = 1.5, p["Z_CAP"]
            if reach_ratio(side, ank, (xy.x, xy.y, hi), tq) <= r_max:
                continue
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                if reach_ratio(side, ank, (xy.x, xy.y, mid), tq) <= r_max:
                    lo = mid
                else:
                    hi = mid
            lim = min(lim, lo)
        zmax[i] = lim
    z = zmax.copy()
    for _ in range(4):
        F = np.fft.rfft(z); F[7:] = 0; zs = np.fft.irfft(F, n)
        z = np.minimum(zs, zmax)
    F = np.fft.rfft(z); F[7:] = 0; zs = np.fft.irfft(F, n)
    zs -= max(0.0, float((zs - zmax).max()))
    print("WALKZ", round(float(zs.min()), 3), round(float(zs.max()), 3), "zmax", round(float(zmax.min()), 3), round(float(zmax.max()), 3))
    return zs, zmax


def walk_pose(t):
    global WALK_Z
    if WALK_Z is None:
        WALK_Z = walk_z_table()
    n = len(WALK_Z[0]); x = (t * FPS) % n; i = int(math.floor(x)); u = x - i
    z = WALK_Z[0][i] * (1 - u) + WALK_Z[0][(i + 1) % n] * u
    rots, info = walk_upper(t)
    pose = LL.pose_from(rots)
    xy = walk_xy(t); wloc = Vector((xy.x, xy.y, z))
    planted, flat = {}, {}
    for side in "LR":
        ank, pitch, pl, fl, fy = walk_foot(side, t)
        hip = LL.hip_world(pose, side, wloc)
        pole = LL.knee_pole(side, hip, ank, planted=pl)
        LL.solve_leg(pose, side, ank, pitch, wloc, foot_yaw=fy, pole=pole)
        planted[side] = pl; flat[side] = fl
    return wloc, pose, {"planted": planted, "flat": flat}


def build_walk():
    p = WALK; T = p["T"]; n = int(round(T * FPS))
    frames = [walk_pose(i / FPS) for i in range(n + 1)]
    ev = [{"t": 0.0, "name": "footstep", "side": "L"}, {"t": round(T / 2, 5), "name": "footstep", "side": "R"}]
    zs = WALK_Z[0]
    return dict(clip="A_Walk", loop=True, carrier_speed=p["V"], frames=frames, phases=[[0.0, T, "ground"]], events=ev,
                notes=f"Seamless walk loop: one stride cycle {T} s ({2 / T:.3f} steps/s), {p['V']} m/s, stride {p['V'] * T:.3f} m, "
                      f"duty {p['DUTY']} (double support {(p['DUTY'] - 0.5) * T:.3f} s x2), heel strike {p['HEEL_STRIKE']} deg -> "
                      f"flat -> heel rise from {p['HEEL_RISE']} of stance to {p['TOE_OFF']} deg toe-off about the toe; feet at x "
                      f"+-{p['FOOT_X']} m. Pendulum root: body z {zs.min():.3f}-{zs.max():.3f} m from the stance legs' reach "
                      f"(<= {p['R_MAX']}), sway {p['SWAY']} m over the stance foot. Upper body = Tripo preset:walk on the walk phase "
                      f"(chest turn x{p['YAW_K']} / rock x{p['ROLL_K']} / pitch x{p['PITCH_K']} on TORSO, arm swing x{p['ARM_K']}, "
                      f"preset period {p['PRE_P']:.4f} s native -> {T} s). Legs = film IK (planted-knee pole rule). "
                      f"Play rate = speed / {p['V']}. Frame {n} == frame 0 shifted by one stride.")


# ================================================================================================ A_FallLoop
FALL = dict(L=2.4, BLEND=0.5, B=0.5, K=2.11, T0=0.0, ARM_K=0.35, Z=4.2)


def film_pose(f):
    fr = LL.DUMP["frames"][str(f)]
    return {g: (Vector(fr[g][0]), Quaternion(fr[g][1])) for g in LL.ORDER}


def brace_rots():
    r = {"TORSO": qxyz(5, 0, 0), "HEAD": qxyz(-4, 0, 0), "CANOPY": Quaternion(), "WING_L": qxyz(-3, 0, 0),
         "WING_R": qxyz(-3, 0, 0)}
    for side, sg in (("L", 1), ("R", -1)):
        r[f"UPPERARM_{side}"] = qxyz(-18, -38 * sg, 0); r[f"FOREARM_{side}"] = qxyz(-40, 0, 0); r[f"HAND_{side}"] = qxyz(-8, 0, 0)
        r[f"THIGH_{side}"] = qxyz(-22, 0, 4 * sg); r[f"SHIN_{side}"] = qxyz(38, 0, 0); r[f"FOOT_{side}"] = qxyz(-8, 0, 0)
    return r


def fall_base():
    f464 = film_pose(464); br = brace_rots()
    return {g: qslerp(f464[g][1], br[g], FALL["BLEND"]) for g in LL.ORDER}


FALL_UB = None


def fall_arm_fn():
    p = FALL; pre = LL.Preset("fall")
    t_end = p["T0"] + (p["L"] + p["B"]) / p["K"]
    ts = np.linspace(p["T0"], t_end, 40)
    mq = {g: mean_quat([pre.q("local_split", g, t) for t in ts]) for g in ARMS}

    def raw(tau):
        tn = p["T0"] + tau / p["K"]
        return {g: pre.q("local_split", g, tn) @ mq[g].inverted() for g in ARMS}
    return LL.loop_blend(raw, p["L"], p["B"])


def fall_rots(t, base=None):
    global FALL_UB
    if FALL_UB is None:
        FALL_UB = fall_arm_fn()
    p = FALL; w = 2 * math.pi * (t % p["L"]) / p["L"]
    b = base or fall_base(); u = FALL_UB(t)
    r = {}
    r["TORSO"] = qypr(1.5 * math.sin(2 * w + 0.5), 2.0 * math.sin(w + 0.3), 2.5 * math.sin(w + 1.7)) @ b["TORSO"]
    ty = 1.5 * math.sin(2 * w + 0.5); tp = 2.0 * math.sin(w + 0.3); tr = 2.5 * math.sin(w + 1.7)
    r["HEAD"] = qypr(-0.6 * ty, -0.6 * tp, -0.5 * tr) @ b["HEAD"]
    r["CANOPY"] = b["CANOPY"]
    fl = 2.5 * math.sin(3 * w)
    r["WING_L"] = qxyz(fl, 0, 0) @ b["WING_L"]; r["WING_R"] = qxyz(2.5 * math.sin(3 * w + 0.7), 0, 0) @ b["WING_R"]
    for side, ph in (("L", 0.0), ("R", math.pi)):
        r[f"UPPERARM_{side}"] = qscale(u[f"UPPERARM_{side}"], p["ARM_K"]) @ qxyz(5 * math.sin(w + ph + 0.4), 3 * math.sin(2 * w + ph), 0) @ b[f"UPPERARM_{side}"]
        r[f"FOREARM_{side}"] = qscale(u[f"FOREARM_{side}"], p["ARM_K"]) @ qxyz(7 * math.sin(w + ph + 1.2), 0, 0) @ b[f"FOREARM_{side}"]
        r[f"HAND_{side}"] = qxyz(5 * math.sin(2 * w + ph), 0, 0) @ b[f"HAND_{side}"]
        r[f"THIGH_{side}"] = qxyz(6 * math.sin(w + ph), 0, 0) @ b[f"THIGH_{side}"]
        r[f"SHIN_{side}"] = qxyz(8 * math.sin(w + ph + 0.8), 0, 0) @ b[f"SHIN_{side}"]
        r[f"FOOT_{side}"] = qxyz(6 * math.sin(w + ph + 1.4), 0, 0) @ b[f"FOOT_{side}"]
    return r


def build_fall():
    p = FALL; n = int(round(p["L"] * FPS)); base = fall_base()
    frames = []
    for i in range(n + 1):
        pose = LL.pose_from(fall_rots(i / FPS, base))
        frames.append((Vector((0.0, 0.0, p["Z"])), pose, {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}))
    return dict(clip="A_FallLoop", loop=True, carrier_speed=0.0, frames=frames, phases=[[0.0, p["L"], "air"]], events=[],
                air_hold=True,
                notes=f"Seamless {p['L']} s free-fall loop for falls > 1 s (frame {n} == frame 0). Base = the film's fall/reach pose "
                      f"(frame 464, = A_FallPose) eased {int(p['BLEND'] * 100)} % toward a two-legged brace (legs less split, arms out "
                      f"for balance) so the landings can start from it. Subtle motion: torso wobble (pitch +-2, roll +-2.5, yaw +-1.5 "
                      f"deg), legs pedal +-6-8 deg, wing flutter +-2.5 deg, arms = Tripo preset:fall's balance flail (native "
                      f"0-{(p['L'] + p['B']) / p['K']:.2f} s, x{p['K']} slower, x{p['ARM_K']}) + slow sines; loop-blended. "
                      f"Air phase: the visible centroid is held exactly 400 cm above root every frame. Note: Tripo's preset:fall is a "
                      f"knock-down (the character topples onto the ground), so only its first second of arm flail is used.")


# ================================================================================================ landings
def idle0():
    return idle_pose(0.0)


def blend_rots(a, b, w):
    return {g: qslerp(a[g], b[g], w) for g in a}


def _rots(pose):
    return {g: pose[g][1] for g in LL.ORDER}


def hand_plant(pose, wloc, side, contact, hand_q, iters=4):
    """arm IK putting the hand's lowest point on the ground at `contact` (x, y) with the hand at world rotation hand_q"""
    far = Vector(LL.DUMP["group_bbox"][f"HAND_{side}"]["far"]) * S
    wrist = Vector((contact[0], contact[1], 0.0)) - hand_q.to_matrix() @ far
    pole = Vector((-1.0 if side == "R" else 1.0, 0.6, 0.2))
    err = 0.0
    for _ in range(iters):
        err = LL.arm_ik(pose, side, wrist, pole, hand_q, wloc)
        M = LL.fk(pose, wloc)
        mz, _ = LL.min_z(M, [f"HAND_{side}"])
        if abs(mz) < 0.003:
            break
        wrist.z -= mz
    return err, wrist


HEAVY = dict(T=1.5, Z0=None, V0=9.0, Z_LOW=1.55, T_LOW=0.24, T_PLANT=0.17, T_LIFT=0.74, T_BLEND=1.02,
             HAND=(-2.05, -1.55))


def heavy_upper(t):
    """torso (yaw, pitch, roll) keys and body offsets for the heavy landing (before the blend into the idle)"""
    k = lambda keys: LL.hermite_keys(keys, t)
    pitch = k([(0.0, 14.0), (0.24, 60.0), (0.42, 56.0), (0.74, 52.0), (1.28, 3.0), (1.5, 3.0)])
    roll = k([(0.0, 0.0), (0.24, -15.0), (0.42, -13.0), (0.74, -11.0), (1.28, 0.0), (1.5, 0.0)])
    yaw = k([(0.0, 0.0), (0.24, 9.0), (0.74, 7.0), (1.28, 0.0), (1.5, 0.0)])
    by = k([(0.0, 0.0), (0.24, 0.45), (0.74, 0.40), (1.28, 0.0), (1.5, 0.0)])
    bx = k([(0.0, 0.0), (0.24, -0.20), (0.74, -0.15), (1.28, 0.0), (1.5, 0.0)])
    return yaw, pitch, roll, bx, by


def heavy_z(t, z0):
    p = HEAVY
    if t <= p["T_LOW"]:
        h = p["T_LOW"]; u = t / h; m0 = -p["V0"] * h
        return z0 * (2 * u ** 3 - 3 * u ** 2 + 1) + m0 * (u ** 3 - 2 * u ** 2 + u) + p["Z_LOW"] * (-2 * u ** 3 + 3 * u ** 2)
    return LL.hermite_keys([(p["T_LOW"], p["Z_LOW"]), (0.40, p["Z_LOW"] + 0.14), (0.56, p["Z_LOW"] + 0.05),
                            (0.74, p["Z_LOW"] + 0.08), (1.30, IDLE["Z"] - 0.018), (1.5, IDLE["Z"] - 0.018)], t)


def touch_z(rots, soles, ratio=0.965):
    """body z at which both planted legs are at `ratio` of full reach (the touchdown frame)"""
    tq = rots["TORSO"]; lo, hi = 2.0, 4.6
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        ok = all(reach_ratio(s, LL.ankle_flat(soles[s], FOOT_OUT if s == "L" else -FOOT_OUT), (0, 0, mid), tq) <= ratio for s in "LR")
        lo, hi = (mid, hi) if ok else (lo, mid)
    return lo


def heavy_pose(t, ctx):
    p = HEAVY
    w0, p0, i0 = ctx["idle0"]
    start = ctx["start"]                                  # upper body at touchdown (the fall loop's base)
    yaw, pitch, roll, bx, by = heavy_upper(t)
    rots = dict(start)
    rots["TORSO"] = qypr(yaw, pitch, roll)
    rots["HEAD"] = qypr(-yaw * 0.5, -(pitch - 5.0) * 0.75, -roll * 0.6)          # eyes forward
    rots["WING_L"] = qxyz(-6 * smooth(t / 0.3) * (1 - smooth((t - 0.8) / 0.4)), 0, 0); rots["WING_R"] = rots["WING_L"]
    # free (left) arm: out and back for balance, then home
    a_bal = {"UPPERARM_L": qxyz(28, -42, 0), "FOREARM_L": qxyz(-38, 0, 0), "HAND_L": qxyz(-10, 0, 0)}
    w_in = smooth(t / 0.24); w_out = smooth((t - 0.80) / 0.45)
    for g, q in a_bal.items():
        rots[g] = qslerp(qslerp(start[g], q, w_in), p0[g][1], w_out)
    # planting (right) arm: from the start pose toward the plant (FK blend), IK while planted, then home
    z = heavy_z(t, ctx["z0"])
    wloc = Vector((bx, by, z))
    pose = LL.pose_from(rots)
    planted_hand = p["T_PLANT"] <= t <= p["T_LIFT"]
    if t < p["T_PLANT"]:
        ik_pose = LL.pose_from(rots); _, wr = hand_plant(ik_pose, wloc, "R", p["HAND"], ctx["hand_q"](t))
        u = smooth(t / p["T_PLANT"])
        for g in ("UPPERARM_R", "FOREARM_R", "HAND_R"):
            pose[g] = (pose[g][0], qslerp(start[g], ik_pose[g][1], u))
        # lift the hand above the ground on the way down (the plant lands at T_PLANT)
    elif planted_hand:
        hand_plant(pose, wloc, "R", p["HAND"], ctx["hand_q"](t))
    else:
        if "lift" not in ctx:
            tmp = LL.pose_from(rots); hand_plant(tmp, Vector((bx, by, heavy_z(p["T_LIFT"], ctx["z0"]))), "R", p["HAND"],
                                                  ctx["hand_q"](p["T_LIFT"]))
            ctx["lift"] = {g: tmp[g][1] for g in ("UPPERARM_R", "FOREARM_R", "HAND_R")}
        u = smooth((t - p["T_LIFT"]) / 0.5)
        for g in ("UPPERARM_R", "FOREARM_R", "HAND_R"):
            pose[g] = (pose[g][0], qslerp(ctx["lift"][g], p0[g][1], u))
    # blend everything above the legs into the idle's first frame, then plant the legs on the idle soles
    wb = smoother((t - p["T_BLEND"]) / (p["T"] - p["T_BLEND"]))
    if wb > 0:
        for g in LL.ORDER:
            if not g.startswith(("THIGH", "SHIN", "FOOT")):
                pose[g] = (pose[g][0], qslerp(pose[g][1], p0[g][1], wb))
        wloc = wloc.lerp(w0, wb)
    plant_legs(pose, wloc, idle_soles())
    return wloc, pose, {"planted": {"L": True, "R": True}, "flat": {"L": True, "R": True}, "hand": planted_hand}


def build_heavy():
    p = HEAVY; n = int(round(p["T"] * FPS))
    ctx = {"idle0": idle0(), "start": fall_base()}
    ctx["start"]["TORSO"] = qxyz(14, 0, 0)
    ctx["hand_q"] = lambda t: qypr(heavy_upper(t)[0], -12.0, 0.0)
    rots0 = dict(ctx["start"]); rots0["TORSO"] = qypr(*heavy_upper(0.0)[:3])
    ctx["z0"] = touch_z(rots0, idle_soles())
    frames = [heavy_pose(i / FPS, ctx) for i in range(n + 1)]
    ev = [{"t": 0.0, "name": "touchdown"}, {"t": p["T_PLANT"], "name": "hand_plant", "side": "R"},
          {"t": p["T_LIFT"] + 0.02, "name": "getup"}]
    return dict(clip="A_LandHeavy", loop=False, carrier_speed=0.0, frames=frames, phases=[[0.0, p["T"], "ground"]], events=ev,
                touchdown=True,
                notes=f"Heavy landing (impact > 12 m/s down), t 0 = touchdown on both feet (flat, idle stance), body falling at "
                      f"{p['V0']} m/s at t 0 and stopped {ctx['z0'] - p['Z_LOW']:.2f} m lower at {p['T_LOW']} s (deep crouch, torso "
                      f"pitched 60 deg, rolled 15 deg to the right); the right hand plants at {p['T_PLANT']} s (fist on the ground "
                      f"ahead-right, held by arm IK) while the left arm swings out for balance; small rebound; hand lifts at "
                      f"{p['T_LIFT']} s, rises to standing and blends into A_Idle frame 0 from {p['T_BLEND']} s; the last frame IS "
                      f"A_Idle's first (same soles, same pose). In place (carrier 0): the game removes horizontal speed on a heavy "
                      f"landing. Ends standing; to run, crossfade into A_Run.")


LIGHT = dict(T=0.5, V0=4.0, DIP=0.42, T_LOW=0.15, T_BLEND=0.30)


def build_light():
    p = LIGHT; n = int(round(p["T"] * FPS))
    w0, p0, _ = idle0()
    fb = fall_base()
    start = {g: qslerp(fb[g], p0[g][1], 0.5) for g in LL.ORDER}
    start["TORSO"] = qxyz(8, 0, 0)
    z0 = touch_z(start, idle_soles(), 0.97)
    zl = IDLE["Z"] - p["DIP"]
    frames = []
    for i in range(n + 1):
        t = i / FPS
        if t <= p["T_LOW"]:
            h = p["T_LOW"]; u = t / h; m0 = -p["V0"] * h
            z = z0 * (2 * u ** 3 - 3 * u ** 2 + 1) + m0 * (u ** 3 - 2 * u ** 2 + u) + zl * (-2 * u ** 3 + 3 * u ** 2)
        else:
            z = LL.hermite_keys([(p["T_LOW"], zl), (p["T"], w0.z)], t)
        pitch = LL.hermite_keys([(0.0, 8.0), (p["T_LOW"], 15.0), (p["T"], IDLE["LEAN"])], t)
        rots = dict(start)
        rots["TORSO"] = qxyz(pitch, 0, 0)
        rots["HEAD"] = qxyz(-(pitch - 4.0) * 0.7, 0, 0)
        # arms: dip with the impact (swing down/back a little), then settle to the idle
        dip = math.sin(math.pi * min(1.0, t / 0.3))
        for side, sg in (("L", 1), ("R", -1)):
            rots[f"UPPERARM_{side}"] = qxyz(6 * dip, 4 * dip * sg, 0) @ qslerp(start[f"UPPERARM_{side}"], p0[f"UPPERARM_{side}"][1], smooth(t / 0.32))
            for g in (f"FOREARM_{side}", f"HAND_{side}"):
                rots[g] = qslerp(start[g], p0[g][1], smooth(t / 0.32))
        for g in ("WING_L", "WING_R"):
            rots[g] = qxyz(-4 * dip, 0, 0)
        pose = LL.pose_from(rots)
        wloc = Vector((0.0, 0.0, z))
        wb = smoother((t - p["T_BLEND"]) / (p["T"] - p["T_BLEND"]))
        if wb > 0:
            for g in LL.ORDER:
                if not g.startswith(("THIGH", "SHIN", "FOOT")):
                    pose[g] = (pose[g][0], qslerp(pose[g][1], p0[g][1], wb))
            wloc = wloc.lerp(w0, wb)
        plant_legs(pose, wloc, idle_soles())
        frames.append((wloc, pose, {"planted": {"L": True, "R": True}, "flat": {"L": True, "R": True}}))
    return dict(clip="A_LandLight", loop=False, carrier_speed=0.0, frames=frames, phases=[[0.0, p["T"], "ground"]],
                events=[{"t": 0.0, "name": "touchdown"}], touchdown=True,
                notes=f"Light landing (small drops, < 6 m/s down): t 0 = touchdown on both feet (flat, idle stance), body "
                      f"falling at {p['V0']} m/s at t 0, knees absorb {z0 - zl:.2f} m by {p['T_LOW']} s, arms dip, back up and "
                      f"blended into A_Idle frame 0 from {p['T_BLEND']} s; the last frame ({p['T']} s) IS A_Idle's first. "
                      f"Into the run: crossfade to A_Run from ~0.2 s. In place (carrier 0).")


# ================================================================================================ finalize + measure
def finalize(c):
    fr = c["frames"]; n = len(fr)
    t = np.arange(n) / FPS
    Ms = [LL.fk(pose, wloc) for wloc, pose, _ in fr]
    cen = np.array([list(LL.centroid(M)) for M in Ms])
    air = any(ph[2] == "air" for ph in c["phases"])
    v = c["carrier_speed"]
    # carrier: under the centroid, constant speed along -Y (x = mean centroid x; y through the mean residual)
    cx = float(cen[:, 0].mean())
    y_line = cen[:, 1] + v * t
    cy0 = float(y_line.mean())
    root = np.stack([np.full(n, cx), cy0 - v * t, np.zeros(n)], 1)
    if c.get("root") is not None:                                        # P44: an explicit carrier (film-derived rolls)
        root = np.array(c["root"], dtype=float)
    if c.get("air_hold"):
        root[:, 2] = cen[:, 2] - 4.0                                     # air: the centroid exactly 400 cm above root
    rel = cen - root
    soles = {s: np.array([list(LL.sole_point(M, s)[0]) for M in Ms]) for s in "LR"}
    toes = {s: np.array([[list(x) for x in LL.foot_corners_world(M, s)] for M in Ms]) for s in "LR"}   # (n,2,3) toe, heel
    lowest = np.array([LL.min_z(M)[0] for M in Ms])
    planted = {s: np.array([f[2]["planted"][s] for f in fr]) for s in "LR"}
    flat = {s: np.array([f[2].get("flat", f[2]["planted"])[s] for f in fr]) for s in "LR"}
    # stance slide: displacement of the lowest of toe/heel/sole points while planted, per contact interval (cm)
    slide = {}
    for s in "LR":
        worst = 0.0; i = 0
        while i < n:
            if planted[s][i]:
                j = i
                while j + 1 < n and planted[s][j + 1]:
                    j += 1
                P = toes[s][i:j + 1]                                      # toe + heel
                lowp = np.where((P[:, 0, 2] < P[:, 1, 2])[:, None], P[:, 0], P[:, 1])
                # pivot point = whichever end is on the ground; measure its horizontal drift and its height
                for k in range(len(P)):
                    for e in (0, 1):
                        if P[k, e, 2] < 0.03:
                            ref = P[np.argmax(P[:, e, 2] < 0.03), e]
                            worst = max(worst, float(np.linalg.norm(P[k, e, :2] - ref[:2])) * 100)
                i = j + 1
            else:
                i += 1
        slide[s] = round(worst, 2)
    # torso world yaw / roll per frame
    tq = [M["TORSO"].to_quaternion() for M in Ms]
    typr = np.array([LL.ypr(q) for q in tq])
    rep = {"frames": n, "duration": round((n - 1) / FPS, 5), "ik_clamps": len(LL.IK_CLAMPS),
           "stance_slide_cm": slide, "lowest_point_m": round(float(lowest.min()), 3),
           "torso_yaw_deg": [round(float(typr[:, 0].min()), 2), round(float(typr[:, 0].max()), 2)],
           "torso_pitch_deg": [round(float(typr[:, 1].min()), 2), round(float(typr[:, 1].max()), 2)],
           "torso_roll_deg": [round(float(typr[:, 2].min()), 2), round(float(typr[:, 2].max()), 2)],
           "centroid_above_root_cm": [round(float(rel[:, 2].min() * 100), 1), round(float(rel[:, 2].max() * 100), 1)],
           "centroid_xy_residual_cm": round(float(np.abs(rel[:, :2]).max() * 100), 1)}
    if c["loop"]:
        a, b = fr[0], fr[-1]
        dq = max(LL.qangle(a[1][g][1], b[1][g][1]) for g in LL.ORDER)
        dl = (Vector(b[0]) - Vector(a[0]) + Vector((0, v * (n - 1) / FPS, 0))).length
        rep["loop_seam"] = {"max_group_deg": round(dq, 4), "body_m": round(dl, 5)}
        # largest frame-to-frame step anywhere vs across the seam
        steps = [max((LL.qangle(fr[i][1][g][1], fr[i + 1][1][g][1]), g) for g in LL.ORDER) for i in range(n - 1)]
        im = int(np.argmax([s_[0] for s_ in steps]))
        rep["max_step_deg_per_frame"] = [round(steps[im][0], 3), steps[im][1], im]
        seam_step = max(LL.qangle(fr[-2][1][g][1], fr[0][1][g][1]) for g in LL.ORDER)  # frame n-2 -> (n-1 == 0) -> 1
        rep["seam_step_deg"] = round(max(seam_step, max(LL.qangle(fr[0][1][g][1], fr[1][1][g][1]) for g in LL.ORDER)), 3)
    # sidecar-ready tracks
    k24 = [i for i in range(n) if abs((i / FPS * 24) - round(i / FPS * 24)) < 1e-6]
    c_track = [[round(t[i], 5)] + [round(float(x) * 100, 2) for x in rel[i]] for i in k24]
    foot_flat = {}
    for s in "LR":
        iv, i = [], 0
        while i < n:
            if flat[s][i]:
                j = i
                while j + 1 < n and flat[s][j + 1]:
                    j += 1
                iv.append([round(t[i], 5), round(t[j], 5)]); i = j + 1
            else:
                i += 1
        foot_flat[s] = iv
    out = {"clip": c["clip"], "fps": FPS, "loop": c["loop"], "carrier_speed": v, "duration": rep["duration"],
           "phases": c["phases"], "events": c["events"], "notes": c["notes"], "boundaries": c.get("boundaries", []),
           "frames": [[[round(x, 6) for x in wloc]] + [[round(x, 7) for x in pose[g][1].normalized()] for g in LL.ORDER] for wloc, pose, _ in fr],
           "order": LL.ORDER, "root": root.round(6).tolist(), "centroid_world": cen.round(5).tolist(),
           "centroid_track": c_track, "foot_flat": foot_flat,
           "soles": {s: soles[s].round(5).tolist() for s in "LR"},
           "planted": {s: planted[s].astype(int).tolist() for s in "LR"}, "report": rep,
           "sidecar": c.get("sidecar", {})}                              # P44: extra / overriding sidecar fields
    json.dump(out, open(os.path.join(OUTD, f"{c['clip']}.json"), "w"))
    print("CLIP", c["clip"], json.dumps(rep), flush=True)
    LL.IK_CLAMPS.clear()
    return out


BUILDERS = {"A_Idle": build_idle, "A_Walk": build_walk, "A_FallLoop": build_fall, "A_LandHeavy": build_heavy,
            "A_LandLight": build_light}

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv or list(BUILDERS)
    for nm in names:
        finalize(BUILDERS[nm]())
    print("DONE", flush=True)
