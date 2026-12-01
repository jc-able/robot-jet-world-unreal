"""P1 box-proxy ground fold: pure numpy core shared by car_master.py (Blender) and clip_rules_car.py.

Everything here is in Blender world metres, robot forward = -Y, robot left = +X, z up, ground z = 0.
Data: the COPIES in ./chain_copy (sha256 in docs/status/lambo_p1.md), never the live 07_chain/car folder.

Pieces (p1_fix round, review p1_review.json)
- Geometry: 22 rig groups from the robot stage (tris_43 + rig.json): vertices, area, area centroid, bbox; pivots and
  parents from configs/car.json (x mirrored for _R); wheel discs at the robot hubs with the CAR tyre radius per axle.
- Stage keys: poses.json W (rest -> stage) for 41/42/34/32 with the wheels' fit-residual twist about their own axle
  stripped (F5); robot key = f101 upper body, trailing L leg = f101's with the smallest lift (>= 10 cm), front R leg in
  sprint recovery (knee up, foot under the hip).
- Run stand-in (P2 replaces it): jet A_Run timing x sqrt(s_r), lengths x s_r (spec 2.9), ballistic flights, parabolic
  stances, legs from a 2-bone IK with a pole-vector knee (no flips) onto planted feet. Centroid moves at exactly v_c.
- Window: run from loop index k -> push stance -> lower_start (toe-off, vz 0) -> free fall -> fold_start (robot key) ->
  12 shot frames -> car key -> hold. Descent: free fall to the front contact, then support deceleration easing to 0 at
  the car key (vz ~0 on both grids). Pose: rotation-vector C1 curves (RotCurve); the chain window from fold_start on is
  SHARED by W_L and W_R; the lead-in has its own curve, C1 at both ends. Planned channels: phi (whole-body pitch about
  the centroid: front tyres under a speed envelope, then held on z 0), THIGH (rear tyres: floor, envelope, hold), SHIN
  (sin^2 knee folds), FOOT (sole floor), each solved per key with the root nearest the previous key, rate-limited.
"""
import json, os, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CC = os.path.join(HERE, 'chain_copy')
G = 9.81
FPS = 120
SHOT = 1.0 / 24.0

# ----------------------------------------------------------------------------------------------- math helpers
def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)

def axis_angle(ax, a):
    ax = np.asarray(ax, float); ax = ax / np.linalg.norm(ax)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K

def m4(R, t):
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = t; return M

def about(R, p):
    """rotation R about point p as a 4x4"""
    return m4(R, p - R @ p)

def q_from_R(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1.0) * 2; w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s; y = (R[0, 2] - R[2, 0]) / s; z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s; x = 0.25 * s; y = (R[0, 1] + R[1, 0]) / s; z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s; x = (R[0, 1] + R[1, 0]) / s; y = 0.25 * s; z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s; x = (R[0, 2] + R[2, 0]) / s; y = (R[1, 2] + R[2, 1]) / s; z = 0.25 * s
    q = np.array([w, x, y, z]); return q / np.linalg.norm(q)

def R_from_q(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def slerp(q0, q1, u):
    d = float(np.dot(q0, q1))
    if d < 0: q1 = -q1; d = -d
    if d > 0.9995:
        q = q0 + u * (q1 - q0); return q / np.linalg.norm(q)
    th = math.acos(d); s = math.sin(th)
    return (math.sin((1 - u) * th) * q0 + math.sin(u * th) * q1) / s

def ang_deg(R):
    return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(R) - 1) / 2))))

def smoothstep(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

# ----------------------------------------------------------------------------------------------- geometry
class Rig:
    def __init__(self, cc=CC):
        cfg = json.load(open(os.path.join(cc, 'configs/car.json')))
        self.cfg = cfg
        car = cfg['car']; self.S = float(car['S_m_per_unit']); self.H = float(car['H_m'])
        self.order = cfg['groups']['order']; self.parent = cfg['groups']['parent']
        self.colors = cfg['groups'].get('colors_linear', {})
        piv = cfg['pivots']
        self.pivot = {}
        for g in self.order:
            base, side = (g[:-2], g[-1]) if g[-2:] in ('_L', '_R') else (g, None)
            p = np.array(piv[base], float)
            if side == 'R': p[0] = -p[0]
            self.pivot[g] = p * self.S
        rig = json.load(open(os.path.join(cc, 'blockout/chain/fitdata/rig.json')))
        tr = np.load(os.path.join(cc, 'blockout/chain/fitdata/tris_43.npz'))
        V, F, fp, names = tr['V'] * self.S, tr['F'], tr['face_part'], [str(n) for n in tr['part_names']]
        idx = {n: i for i, n in enumerate(names)}
        A = V[F[:, 1]] - V[F[:, 0]]; B = V[F[:, 2]] - V[F[:, 0]]
        fa = 0.5 * np.linalg.norm(np.cross(A, B), axis=1); fc = V[F].mean(1)
        self.verts, self.area, self.cen, self.bbox, self.nparts = {}, {}, {}, {}, {}
        for g in self.order:
            pids = [idx[n] for n in rig['groups'][g]]
            sel = np.isin(fp, pids)
            vi = np.unique(F[sel].ravel())
            self.verts[g] = V[vi]
            self.area[g] = float(fa[sel].sum())
            self.cen[g] = (fa[sel, None] * fc[sel]).sum(0) / fa[sel].sum()
            self.bbox[g] = (V[vi].min(0), V[vi].max(0))
            self.nparts[g] = len(pids)
        self.atot = sum(self.area.values())
        # wheels: robot hubs/axles; car tyre radius/width per axle (proxy uses ONE wheel per group, spec 2.4 fallback c)
        rg = json.load(open(os.path.join(cc, 'blockout/chain/robot_grouping.json')))['wheels']
        cw = json.load(open(os.path.join(cc, 'fit/car_wheels.json')))
        self.wheel = {}
        for w in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R'):
            ax = w[:6]
            r = 0.5 * (cw[ax + '_L']['radius'] + cw[ax + '_R']['radius'])
            wd = 0.5 * (cw[ax + '_L']['width'] + cw[ax + '_R']['width'])
            a = np.array(rg[w]['axle'], float); a /= np.linalg.norm(a)
            self.wheel[w] = dict(hub=self.pivot[w].copy(), axle=a, r=r * self.S, width=wd * self.S,
                                 r_robot=rg[w]['radius'] * self.S, r_car_LR=[cw[ax + '_L']['radius'] * self.S, cw[ax + '_R']['radius'] * self.S])
        # stage poses (chain units -> metres)
        P = json.load(open(os.path.join(cc, 'blockout/chain/poses.json')))
        self.stageW = {}
        for s in ('43', '41', '42', '34', '32'):
            self.stageW[s] = {g: self._wm(P[s]['W'][g]) for g in self.order}
        rp = json.load(open(os.path.join(cc, 'fit/run_pose_f101.json')))
        self.runW = {g: self._wm(rp['W'][g]) for g in self.order}
        self.run_pose_meta = {k: rp[k] for k in ('frame_1based', 't_sec', 'forward_leg', 'iou_front', 'iou_side', 'params_deg')}
        self.children = {g: [c for c in self.order if self.parent[c] == g] for g in self.order}
        # leg geometry
        self.leg = {}
        for sd in 'LR':
            hip, knee, ank = self.pivot['THIGH_' + sd], self.pivot['SHIN_' + sd], self.pivot['FOOT_' + sd]
            fv = self.verts['FOOT_' + sd]
            sole_z = fv[:, 2].min()
            toe = fv[np.argmin(fv[:, 1] + 0.0 * fv[:, 2])].copy()           # most forward (-Y) vertex
            toe = np.array([ank[0], fv[:, 1].min(), sole_z])               # toe pivot on the sole line
            self.leg[sd] = dict(hip=hip, knee=knee, ank=ank, Lt=np.linalg.norm(knee - hip), Ls=np.linalg.norm(ank - knee),
                                sole_z=sole_z, toe=toe)
        self.sole_rest_z = min(self.leg['L']['sole_z'], self.leg['R']['sole_z'])

    def _wm(self, W):
        W = np.array(W, float); M = W.copy(); M[:3, 3] *= self.S; return M

    # forward kinematics: locals (dict g -> 4x4 rel. to parent world; TORSO rel. to world) -> world
    def fk(self, L):
        M = {}
        for g in self.order:
            p = self.parent[g]
            M[g] = L[g] if p is None else M[p] @ L[g]
        return M

    def locals_from_world(self, M):
        return {g: (M[g] if self.parent[g] is None else np.linalg.inv(M[self.parent[g]]) @ M[g]) for g in self.order}

    def centroid(self, M):
        c = np.zeros(3)
        for g in self.order:
            c += self.area[g] * (M[g][:3, :3] @ self.cen[g] + M[g][:3, 3])
        return c / self.atot

    def lowest(self, M, g):
        v = self.verts[g] @ M[g][:3, :3].T + M[g][:3, 3]
        return float(v[:, 2].min())

    def box_lowest(self, M, g):
        lo, hi = self.bbox[g]
        c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        v = c @ M[g][:3, :3].T + M[g][:3, 3]
        return float(v[:, 2].min())

    def tyre(self, M, w):
        d = self.wheel[w]; R = M[w][:3, :3]
        hub = R @ d['hub'] + M[w][:3, 3]; ax = R @ d['axle']
        low = hub[2] - d['r'] * math.sqrt(max(0.0, 1 - ax[2] ** 2))
        return hub, ax, low

# ----------------------------------------------------------------------------------------------- local interpolation
def decompose(L, p):
    R = L[:3, :3]; d = L[:3, 3] - (p - R @ p)
    return q_from_R(R), d

def interp_local(La, Lb, p, u):
    qa, da = decompose(La, p); qb, db = decompose(Lb, p)
    R = R_from_q(slerp(qa, qb, u)); d = (1 - u) * da + u * db
    return m4(R, p - R @ p + d)

def pose_locals(rig, W):
    """world (chain-origin) matrices -> locals; TORSO keeps only its rotation about its pivot"""
    L = rig.locals_from_world(W)
    R = W['TORSO'][:3, :3]; L['TORSO'] = about(R, rig.pivot['TORSO'])
    return L

def interp_pose(rig, La, Lb, u):
    return {g: interp_local(La[g], Lb[g], rig.pivot[g], u) for g in rig.order}

def place(rig, L, target_c):
    """FK the locals, then translate so the visible centroid sits at target_c"""
    M = rig.fk(L); c = rig.centroid(M); T = np.eye(4); T[:3, 3] = target_c - c
    return {g: T @ M[g] for g in rig.order}

# ----------------------------------------------------------------------------------------------- parameters
def params(rig):
    hip_car = rig.pivot['THIGH_L'][2] - rig.sole_rest_z          # hip pivot above the sole, robot stage
    hip_jet = 0.58 * 8.0                                         # spec 2.9: jet hip pivot 0.58 H, H = 8 m
    s_r = hip_car / hip_jet
    Tc = round(1.0 * math.sqrt(s_r) * FPS) / FPS                 # jet A_Run 1.0 s x sqrt(s_r), on the 120 fps grid
    stride = 18.5 * 1.0 * s_r                                    # jet carrier 18.5 m/s x 1.0 s, lengths x s_r
    v_c = stride / Tc
    t_st = (0.30833 - 0.075) * Tc                                # jet foot_flat 0.075-0.308 s (L) x sqrt(s_r)
    td_L = 0.075 * Tc / 1.0 + 0.0                                # L touchdown phase (jet 0.075 s of a 1.0 s cycle)
    return dict(s_r=s_r, hip_car=hip_car, hip_jet=hip_jet, Tc=Tc, v_c=v_c, stride=stride, t_st=t_st,
                td={'L': td_L, 'R': td_L + Tc / 2}, t_fl=Tc / 2 - t_st)

# ----------------------------------------------------------------------------------------------- run stand-in
ARM_SWING = math.radians(38); ELBOW = math.radians(-75); LEAN = math.radians(9)

def run_upper_locals(rig, phase_L, lean=LEAN):
    """upper-body locals for the run: lean, arms opposite the legs. phase_L = 0 at L touchdown, 1 = next."""
    L = {g: np.eye(4) for g in rig.order}
    L['TORSO'] = about(rot_x(lean), rig.pivot['TORSO'])
    # L leg forward at L touchdown -> L arm back (positive = back for an arm hanging down? +X rot moves -Z toward +Y: back)
    a = ARM_SWING * math.cos(2 * math.pi * phase_L)
    for sd, sg in (('L', 1.0), ('R', -1.0)):
        L['UPPERARM_' + sd] = about(rot_x(sg * a), rig.pivot['UPPERARM_' + sd])
        L['FOREARM_' + sd] = about(rot_x(ELBOW), rig.pivot['FOREARM_' + sd])
    return L

def frame_from(u, n):
    u = u / np.linalg.norm(u); n = n - np.dot(n, u) * u; n /= np.linalg.norm(n)
    return np.stack([u, n, np.cross(u, n)], 1)

def leg_ik(rig, M_torso, sd, ank_w, R_foot_w):
    """2-bone IK: THIGH/SHIN world matrices putting the FOOT pivot at ank_w; FOOT world = rotation R_foot_w at ank_w.
    Knee bends forward (pole = body -Y)."""
    lg = rig.leg[sd]
    Hw = M_torso[:3, :3] @ lg['hip'] + M_torso[:3, 3]
    lat = M_torso[:3, :3] @ np.array([1.0, 0, 0])
    fwd = M_torso[:3, :3] @ np.array([0, -1.0, 0])
    d = ank_w - Hw; dist = np.linalg.norm(d)
    Lt, Ls = lg['Lt'], lg['Ls']; reach = (Lt + Ls) * 0.9995
    clamped = dist > reach
    if clamped: d = d / dist * reach; dist = reach; ank_w = Hw + d
    dist = max(dist, abs(Lt - Ls) + 1e-4)
    a = math.acos(max(-1, min(1, (Lt * Lt + dist * dist - Ls * Ls) / (2 * Lt * dist))))
    du = d / dist
    # p1_fix: pole-vector knee (body forward, made perpendicular to the hip->ankle line). The old cross(du, lat) went to
    # zero when the swing ankle came up beside the hip (du lateral) and flipped the knee 60-115 deg in one key.
    side = fwd - np.dot(fwd, du) * du; side /= np.linalg.norm(side)
    nrm = np.cross(side, du); nrm /= np.linalg.norm(nrm)                # leg-plane normal (= lat for a sagittal leg)
    Kw = Hw + Lt * (math.cos(a) * du + math.sin(a) * side)
    t0 = lg['knee'] - lg['hip']; s0 = lg['ank'] - lg['knee']; x0 = np.array([1.0, 0, 0])
    Rt = frame_from(Kw - Hw, nrm) @ frame_from(t0, x0).T
    Rs = frame_from(ank_w - Kw, nrm) @ frame_from(s0, x0).T
    out = {'THIGH_' + sd: m4(Rt, Hw - Rt @ lg['hip']), 'SHIN_' + sd: m4(Rs, Kw - Rs @ lg['knee']),
           'FOOT_' + sd: m4(R_foot_w, ank_w - R_foot_w @ lg['ank'])}
    return out, clamped

def foot_flat_world(rig, sd, plant_xy, heel=0.0):
    """FOOT world rotation + ankle position for a foot planted at plant_xy (sole on z 0), heel raised by `heel` rad
    about the toe line."""
    lg = rig.leg[sd]
    R = rot_x(heel)                                    # +X rotation lifts the heel (+Y end) about the toe
    toe = lg['toe']
    # rest foot shifted so its sole is on z 0 and its ankle xy at plant_xy, then rotated about the toe line
    T0 = np.array([plant_xy[0] - lg['ank'][0], plant_xy[1] - lg['ank'][1], -lg['sole_z']])
    toe_w = toe + T0
    ank_w = R @ (lg['ank'] + T0 - toe_w) + toe_w
    return R, ank_w


# ----------------------------------------------------------------------------------------------- clip builder
# p1_fix (review p1_review.json): the window is ONE rotation-vector C1 curve per group (no quaternion Catmull-Rom, whose
# un-normalised blend passed near zero and flipped legs 68-116 deg in one key), leg groups on their own path (spec 2.10
# v2.3 leg path: robot key -> mid3 -> car, the fitted mid1/mid2 legs are overridden), and three PLANNED landing
# channels solved per key with the root nearest the previous key (continuous): phi = whole-body pitch about the
# centroid (front tyres), theta_L/R = THIGH hinge (rear tyres, the legs act as the struts), psi_L/R = FOOT hinge (sole
# clearance). No per-sample envelopes, no final sweep.
HEEL_MAX = math.radians(40); SWING_LIFT = 0.6; SOLE_CLEAR = 0.08
KEY_CLEAR = 0.10        # robot key: every leg-part vertex >= 10 cm above z 0 at fold_start (2.1 / F3 ask >= 5 cm)
LEAD_CLEAR = 0.055      # free fall toe-off -> robot key (F3: >= 5 cm from toe-off + 2 samples); lower = slower folds
LEG_CLEAR = 0.07        # leg parts (THIGH/SHIN/FOOT) until the rear-tyre contact (F3 v2.3.1 asks >= 5 cm)
LEG_GROUPS = ('THIGH_L', 'SHIN_L', 'FOOT_L', 'RWHEEL_L', 'THIGH_R', 'SHIN_R', 'FOOT_R', 'RWHEEL_R')
WHEELS = ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R')
# tyre approach law (height above z 0 vs time-to-contact tau): h = V1 tau + K tau^2, so |vz| <= V1 + 2 K tau:
# 1.8 m/s at tau = 2 shot frames (F4: <= 2.0 m/s over the last 2 shot frames before contact), 0.8 m/s at the touch
APP_V1, APP_K, APP_T = 0.8, 5.0, 0.125
APP_T2, APP_VFAST = 2.5 / 24.0, 20.0    # envelope: approach law over the last 2.5 shot frames (the 1 cm touch comes ~0.2 frame early), 20 m/s before
EASE_EPS = 1.25 / 24.0  # support deceleration eases (cosine) to 0 over the last 1.25 shot frames: vz at the car key ~0 on the 1/24 s grid too (-0.09 m/s backward difference; 1.75 -> 1.99 g peak)

def stage_schedule(rig):
    t = rig.cfg['timing']; k = (t['TK']['32'] - t['TK']['43']) / 12.0
    keys = {s: (t['TK'][s] - t['TK']['43']) / k for s in ('43', '41', '42', '34', '32')}
    meet = {m: (v - t['TK']['43']) / k for m, v in t['MEET_LAB'].items()}
    return keys, meet, k

# ---- quaternion / rotation-vector helpers
def qmul(a, b):
    w1, x1, y1, z1 = a; w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])

def log_R(R):
    q = q_from_R(R)
    if q[0] < 0: q = -q
    s = np.linalg.norm(q[1:])
    if s < 1e-12: return np.zeros(3)
    return 2 * math.atan2(s, q[0]) * q[1:] / s

def exp_v(v):
    a = float(np.linalg.norm(v))
    return np.eye(3) if a < 1e-12 else axis_angle(v / a, a)

def near_branch(v, ref):
    """the rotation vector equivalent to v closest to ref (v and v - 2 pi v/|v| describe the same rotation)"""
    a = np.linalg.norm(v)
    if a < 1e-9: return v
    alt = v - 2 * math.pi * v / a
    return alt if np.linalg.norm(alt - ref) < np.linalg.norm(v - ref) else v

def strip_twist(L, p, axle):
    """remove the rotation about the wheel's own rest axle (swing-twist), keep the hub where L puts it (F5: zero spin)"""
    R = L[:3, :3]; hub = R @ p + L[:3, 3]
    q = q_from_R(R); pr = np.dot(q[1:], axle) * axle; tw = np.array([q[0], *pr])
    if np.linalg.norm(tw) < 1e-12: return L
    tw /= np.linalg.norm(tw); sw = qmul(q, np.array([tw[0], -tw[1], -tw[2], -tw[3]]))
    R2 = R_from_q(sw); return m4(R2, hub - R2 @ p)

def no_twist(rig, L):
    L = dict(L)
    for w in WHEELS: L[w] = strip_twist(L[w], rig.pivot[w], rig.wheel[w]['axle'])
    return L

def stage_locals(rig, s):
    return no_twist(rig, pose_locals(rig, rig.stageW[s]))

def car_key_numbers(rig):
    Lc = stage_locals(rig, '32'); M = place(rig, Lc, np.zeros(3))
    lows = {w: rig.tyre(M, w)[2] for w in rig.wheel}
    c_car = -float(np.mean(list(lows.values())))
    resid = {w: lows[w] + c_car for w in lows}
    soles = {sd: rig.lowest(M, 'FOOT_' + sd) + c_car for sd in 'LR'}
    lowest_any = min(rig.lowest(M, g) for g in rig.order) + c_car
    return dict(c_car=c_car, tyre_resid=resid, soles=soles, lowest_any=lowest_any)

# ---- robot key: f101 fitted push-off pose; legs = the f101 legs with the SMALLEST hinge changes that lift every
# leg-part vertex >= KEY_CLEAR at the fold_start centroid height (a running stride in flight, not a tuck jump)
_KEY_CACHE = {}
KEY_R = {'THIGH_R': -60.0, 'SHIN_R': 150.0, 'FOOT_R': 20.0}
def key_locals(rig, c_fs=None):
    L0 = no_twist(rig, pose_locals(rig, rig.runW))
    # the front (R) leg in sprint recovery: knee up, foot folded under the hip (P1 key, as the builder had it), so it can
    # pass under the diving body folded; the trailing (L) leg = f101's with the smallest lift (below)
    for g, a in KEY_R.items(): L0[g] = about(rot_x(math.radians(a)), rig.pivot[g])
    L0['RWHEEL_R'] = np.eye(4)
    if c_fs is None: return L0
    ck = round(float(c_fs), 6)
    if ck in _KEY_CACHE: return dict(_KEY_CACHE[ck][0])
    off = {g: 0.0 for g in ('THIGH_L', 'SHIN_L', 'FOOT_L', 'THIGH_R', 'SHIN_R', 'FOOT_R')}
    def build(o):
        L = dict(L0)
        for g, a in o.items():
            if a: L[g] = about(rot_x(math.radians(a)), rig.pivot[g]) @ L0[g]
        return L
    def low(o, sd):
        M = place(rig, build(o), np.array([0, 0, c_fs]))
        return min(rig.lowest(M, g + '_' + sd) for g in ('THIGH', 'SHIN', 'FOOT', 'RWHEEL'))
    for _ in range(3):
        for sd in 'LR':
            if low(off, sd) >= KEY_CLEAR: continue
            best = None
            for dt in range(-40, 41, 4):
                for ds in range(0, 151, 4):
                    for df in (-20, -10, 0, 10, 20):
                        cost = 4 * dt * dt + ds * ds + 0.25 * df * df     # prefer folding the knee to moving the thigh
                        if best is not None and cost >= best[0]: continue
                        o = dict(off); o['THIGH_' + sd] = float(dt); o['SHIN_' + sd] = float(ds); o['FOOT_' + sd] = float(df)
                        if low(o, sd) >= KEY_CLEAR: best = (cost, o)
            if best: off = best[1]
    L = build(off); _KEY_CACHE[ck] = (L, off)
    return dict(L)

def key_leg_offsets(c_fs):
    return _KEY_CACHE.get(round(float(c_fs), 6), (None, {}))[1]

# ---- descent: free fall from lower_start to the front contact, then support deceleration a0 easing (cosine) to 0 over
# the last EASE_EPS before the car key: vz = 0 AND a = 0 at the car key (jerk-limited end)
def _ease_shape(u, tau2, eps):
    if eps <= 0 or u <= tau2 - eps: return 1.0
    x = min(1.0, (u - (tau2 - eps)) / eps); return 0.5 * (1 + math.cos(math.pi * x))

def descent_plan(D, n_front, eps=EASE_EPS, a_max=1.5 * G):
    tau2 = (12 - n_front) / 24.0; eps = min(eps, tau2)
    us = np.linspace(0, tau2, 4001); sh = np.array([_ease_shape(u, tau2, eps) for u in us])
    I1 = float(np.trapezoid(sh, us)); J = float(np.trapezoid((tau2 - us) * sh, us))     # int a/a0, int int a/a0
    # D = g t1^2/2 + v_f tau2 - a0 J, v_f = g t1, a0 = v_f / I1
    b = G * (tau2 - J / I1); tau1 = (-b + math.sqrt(b * b + 2 * G * D)) / G
    v_f = G * tau1; a0 = v_f / I1
    return dict(D=D, tau1=tau1, tau2=tau2, n_front=n_front, eps=eps, a_dec=a0, a_dec_g=a0 / G, v_contact=v_f,
                I1=I1, J=J, total=tau1 + tau2, uniform_a_g=(G * tau1 / tau2) / G)

def descent_z(plan, z0, u):
    """centroid height u s after lower_start"""
    t1 = plan['tau1']
    if u <= t1: return z0 - 0.5 * G * u * u
    w = u - t1; tau2, eps, a0, vf = plan['tau2'], plan['eps'], plan['a_dec'], plan['v_contact']
    w = min(w, tau2)
    # closed form: z = z_f - vf w + a0 * int_0^w (w - s) shape(s) ds
    zf = z0 - 0.5 * G * t1 * t1
    k = tau2 - eps
    if w <= k: inner = 0.5 * w * w
    else:
        inner = 0.5 * k * k + k * (w - k)                     # the constant part, integrated twice (as seen from w)
        # taper part: int_k^w (w - s) * 0.5 (1 + cos(pi (s - k)/eps)) ds
        x = w - k; A = math.pi / eps
        inner += 0.5 * (0.5 * x * x) + 0.5 * ((1 - math.cos(A * x)) / (A * A))
    return zf - vf * w + a0 * inner

def hermite(p0, v0, p1, v1, T, t):
    s = t / T; h00 = 2 * s**3 - 3 * s**2 + 1; h10 = s**3 - 2 * s**2 + s; h01 = -2 * s**3 + 3 * s**2; h11 = s**3 - s**2
    return h00 * p0 + h10 * T * v0 + h01 * p1 + h11 * T * v1

def torso_pitch(L):
    up = L['TORSO'][:3, :3] @ np.array([0, 0, 1.0]); return math.atan2(-up[1], up[2])

def envelope(tau, vfast=None):
    """highest a tyre may be tau s before its contact: the approach law over the last 2 shot frames (<= 1.8 m/s), a
    straight 20 m/s descent before that (the natural dive brings the front tyres down at 10-19 m/s). A tyre above it is brought down early (min), so it never arrives fast."""
    if tau <= 0: return 0.0
    return approach(min(tau, APP_T2)) + max(0.0, tau - APP_T2) * (APP_VFAST if vfast is None else vfast)

def approach(tau):
    return APP_V1 * tau + APP_K * tau * tau if tau > 0 else 0.0

def solve_near(f, target, prev, lim=1.7, step=math.radians(0.5), rmax=math.radians(8.0)):
    """root of f(x) = target nearest to prev within prev +- rmax (one key's change; |x| <= lim), found by a bracket
    growing outward from prev, then bisection. No root: the best value in that range, ok False (the rules report it)."""
    g = lambda x: f(x) - target
    lo, hi = max(-lim, prev - rmax), min(lim, prev + rmax)
    g0 = g(prev)
    if abs(g0) < 1e-7: return prev, True
    best = (abs(g0), prev)
    for k in range(1, int(rmax / step) + 2):
        for sgn in (1, -1):
            a = prev + sgn * (k - 1) * step; b = min(hi, max(lo, prev + sgn * k * step))
            if a == b: continue
            ga, gb = g(a), g(b)
            if abs(gb) < best[0]: best = (abs(gb), b)
            if ga == 0: return a, True
            if ga * gb < 0:
                for _ in range(40):
                    m = 0.5 * (a + b); gm = g(m)
                    if ga * gm <= 0: b, gb = m, gm
                    else: a, ga = m, gm
                return 0.5 * (a + b), True
    return best[1], False

class RotCurve:
    """C1 curve per group: rotation vectors relative to a base rotation R0 (default: the first key; branch kept
    continuous) + slides, non-uniform Catmull-Rom tangents. Start tangent: from the pose dt before the first key
    (start_pre, C1 with the run), or given (start_tan), or the one-sided secant. End tangent: given (end_tan) or zero."""
    def __init__(self, rig, per_group, start_pre=None, R0s=None, start_tan=None, end_tan=None):
        self.rig = rig; self.g = {}
        for g, (keys, times) in per_group.items():
            p = rig.pivot[g]; R0 = keys[0][:3, :3] if not R0s else R0s[g]
            rs, ds = [], []
            for L in keys:
                R = L[:3, :3]; d = L[:3, 3] - (p - R @ p)
                r = log_R(R0.T @ R); r = near_branch(r, rs[-1] if rs else np.zeros(3)); rs.append(r); ds.append(d)
            rs, ds, t = np.array(rs), np.array(ds), np.array(times, float)
            n = len(t); mr = np.zeros_like(rs); md = np.zeros_like(ds)
            for i in range(1, n - 1):
                mr[i] = (rs[i + 1] - rs[i - 1]) / (t[i + 1] - t[i - 1]); md[i] = (ds[i + 1] - ds[i - 1]) / (t[i + 1] - t[i - 1])
            if start_pre is not None:
                Lp, dt = start_pre[0][g], start_pre[1]; Rp = Lp[:3, :3]; dp = Lp[:3, 3] - (p - Rp @ p)
                rp = near_branch(log_R(R0.T @ Rp), rs[0]); mr[0] = (rs[0] - rp) / dt; md[0] = (ds[0] - dp) / dt
            elif start_tan is not None: mr[0], md[0] = start_tan[g]
            else:
                mr[0] = (rs[1] - rs[0]) / (t[1] - t[0]); md[0] = (ds[1] - ds[0]) / (t[1] - t[0])
            if end_tan is not None: mr[-1], md[-1] = end_tan[g]
            self.g[g] = (R0, rs, ds, mr, md, t)

    def start_tangent(self):
        return {g: (v[3][0].copy(), v[4][0].copy()) for g, v in self.g.items()}

    def base_rot(self):
        return {g: v[0] for g, v in self.g.items()}

    def __call__(self, tt):
        out = {}
        for g, (R0, rs, ds, mr, md, t) in self.g.items():
            x = min(max(tt, t[0]), t[-1])
            i = int(np.clip(np.searchsorted(t, x, side='right') - 1, 0, len(t) - 2))
            T = t[i + 1] - t[i]; s = (x - t[i]) / T
            h00 = 2 * s**3 - 3 * s**2 + 1; h10 = s**3 - 2 * s**2 + s; h01 = -2 * s**3 + 3 * s**2; h11 = s**3 - s**2
            r = h00 * rs[i] + h10 * T * mr[i] + h01 * rs[i + 1] + h11 * T * mr[i + 1]
            d = h00 * ds[i] + h10 * T * md[i] + h01 * ds[i + 1] + h11 * T * md[i + 1]
            R = R0 @ exp_v(r); p = self.rig.pivot[g]
            out[g] = m4(R, p - R @ p + d)
        return out

class Build:
    """one master segment. kind 'run' (n_cycles loops from run time 0) or 'fold' (push foot L/R)."""
    def __init__(self, rig, P, kind, push=None, n_front=None, gap_shot=0.29, z0_drop=0.08, ps_nominal=1.10,
                 hold=0.5, n_cycles=2, z_td=None, eps=EASE_EPS):
        self.rig, self.P, self.kind, self.push = rig, P, kind, push
        self.Tc, self.v, self.t_st, self.t_fl = P['Tc'], P['v_c'], P['t_st'], P['t_fl']
        self.v0 = G * self.t_fl / 2
        self.z_td = z_td
        self.keys_shot, self.meet_shot, self.lab_per_shot = stage_schedule(rig)
        self.ev = {}; self.gap_shot = gap_shot
        if kind == 'run':
            self.t_run0 = 0.0; self.T = n_cycles * self.Tc
            return
        self.t_run0 = math.floor(P['td'][push] * FPS) / FPS            # loop index k: frame before the push touchdown
        self.k_index = int(round(self.t_run0 * FPS))
        self.t_td = P['td'][push] - self.t_run0
        self.z0 = self.z_td - z0_drop
        ck = car_key_numbers(rig); self.c_car = ck['c_car']; self.car_key = ck
        self.D = self.z0 - self.c_car
        self.plan = descent_plan(self.D, n_front, eps)
        # the car key on the clip's 1/24 s grid, nearest to a nominal push stance; toe-off (lower_start) follows from it
        tk = self.t_td + ps_nominal * self.t_st + self.plan['total']
        self.t_k = round(tk * 24) / 24
        self.t_ls = self.t_k - self.plan['total']
        self.ps_scale = (self.t_ls - self.t_td) / self.t_st
        self.t_f = self.t_ls + self.plan['tau1']
        self.t_fs = self.t_k - 0.5
        self.t_r_plan = self.t_f + gap_shot * SHOT
        self.T = self.t_k + hold
        self.meet_t = {m: self.t_fs + v * SHOT for m, v in self.meet_shot.items()}
        self.key_t = {s: self.t_fs + v * SHOT for s, v in self.keys_shot.items()}
        self.switch_t = self.meet_t['34>32'] + 0.5 * SHOT
        self.ev = dict(footstep=self.t_td, pushoff=self.t_ls, lower_start=self.t_ls, fold_start=self.t_fs, lock=self.t_fs,
                       front_contact=self.t_f, rear_contact=self.t_r_plan, ignite=self.t_r_plan, car_key=self.t_k)

    # ---- run laws (run time tr)
    def z_run(self, tr):
        ph = (tr - self.P['td']['L']) % (self.Tc / 2)
        if ph < self.t_st:
            a = 2 * self.v0 / self.t_st
            return self.z_td - self.v0 * ph + 0.5 * a * ph * ph
        u = ph - self.t_st
        return self.z_td + self.v0 * u - 0.5 * G * u * u

    def z_target(self, t):
        if self.kind == 'run' or t < self.t_td: return self.z_run(t + self.t_run0)
        if t < self.t_ls: return hermite(self.z_td, -self.v0, self.z0, 0.0, self.t_ls - self.t_td, t - self.t_td)
        if t < self.t_k: return descent_z(self.plan, self.z0, t - self.t_ls)
        return self.c_car

    def y_target(self, t):
        return -self.v * (t + self.t_run0)

    # ---- stances (clip time)
    def stances(self):
        out = {'L': [], 'R': []}
        for sd in 'LR':
            td0 = self.P['td'][sd] - self.t_run0
            for k in range(-2, int(self.T / self.Tc) + 3):
                a = td0 + k * self.Tc; b = a + self.t_st
                if self.kind == 'fold':
                    if sd == self.push and abs(a - self.t_td) < 1e-6: b = self.t_ls
                    elif a > self.t_td - 1e-6: continue
                out[sd].append([a, b])
        return out

    def plant(self, sd, a, b):
        """ankle plant xy: ankle under the centroid at mid-stance, shifted forward by the hip-centroid offset"""
        mid = a + 0.5 * self.t_st          # the run's own stance mid: the longer push stance keeps the run's plant (F2 junction)
        return (self.rig.leg[sd]['ank'][0], self.y_target(mid) + self.plant_dy)

    # ---- per-sample pose
    def foot_world(self, sd, t, st):
        """(R_foot, ankle_w, phase) for a foot at clip time t; None when the leg is not driven by the gait"""
        for (a, b) in st[sd]:
            if a - 1e-9 <= t <= b + 1e-9:
                ph = (t - a) / (b - a)
                heel = HEEL_MAX * smoothstep((ph - 0.55) / 0.45)
                R, ank = foot_flat_world(self.rig, sd, self.plant(sd, a, b), heel)
                return R, ank, 'stance'
        prev = [s for s in st[sd] if s[1] <= t]; nxt = [s for s in st[sd] if s[0] >= t]
        if not prev: return None
        a0, b0 = prev[-1]
        if nxt: a1, b1 = nxt[0]
        else:                                         # virtual next touchdown (run rhythm)
            a1 = a0 + self.Tc; b1 = a1 + self.t_st
        lg = self.rig.leg[sd]
        Ra, A = foot_flat_world(self.rig, sd, self.plant(sd, a0, b0), HEEL_MAX)
        Rb, B = foot_flat_world(self.rig, sd, self.plant(sd, a1, b1), 0.0)
        toeA = Ra @ (lg['toe'] - lg['ank']) + A; toeB = Rb @ (lg['toe'] - lg['ank']) + B
        u = (t - b0) / (a1 - b0); s = smoothstep(u)
        toe = (1 - s) * toeA + s * toeB; toe[2] += SWING_LIFT * math.sin(math.pi * u)
        heel = HEEL_MAX * (1 - s) + math.radians(20) * math.sin(math.pi * u)
        R = rot_x(heel); ank = toe + R @ (lg['ank'] - lg['toe'])
        return R, ank, 'swing'

    def run_locals_world(self, t, Ttr, st):
        rig = self.rig
        tr = t + self.t_run0
        phase = ((tr - self.P['td']['L']) % self.Tc) / self.Tc
        L = run_upper_locals(rig, phase)
        L['TORSO'] = m4(L['TORSO'][:3, :3], L['TORSO'][:3, 3] + Ttr)
        M = rig.fk(L)
        clamp = False
        for sd in 'LR':
            fw = self.foot_world(sd, t, st)
            if fw is None: continue
            out, c = leg_ik(rig, M['TORSO'], sd, fw[1], fw[0]); clamp |= (c and fw[2] == 'stance')
            M.update(out)
            M['RWHEEL_' + sd] = M['SHIN_' + sd].copy()
        return M, clamp

    def solve_run(self, t, st, Ttr0):
        Ttr = Ttr0.copy(); tgt = np.array([0.0, self.y_target(t), self.z_target(t)])
        for _ in range(40):
            M, clamp = self.run_locals_world(t, Ttr, st)
            c = self.rig.centroid(M); Ttr = Ttr + (tgt - c)
            if np.linalg.norm(tgt - c) < 1e-6: break
        M, clamp = self.run_locals_world(t, Ttr, st)
        return M, Ttr, clamp

    def calibrate(self):
        self.plant_dy = 0.0
        rig = self.rig
        L = run_upper_locals(rig, 0.25); M = rig.fk(L)
        c = rig.centroid(M); hip = M['TORSO'][:3, :3] @ rig.leg['L']['hip'] + M['TORSO'][:3, 3]
        self.plant_dy = float(hip[1] - c[1])

    def _locals_of(self, M):
        L = self.rig.locals_from_world(M); L['TORSO'] = about(M['TORSO'][:3, :3], self.rig.pivot['TORSO']); return L

    def build(self, shared=None):
        """sample at 120 fps -> self.times, self.Ms (list of world dicts). The chain window from fold_start on is SHARED by
        W_L and W_R (spec 2.10): pass the W_L build as `shared` to reuse its window (same clip times, y shifted)."""
        rig = self.rig
        if not hasattr(self, 'plant_dy'): self.calibrate()
        n = int(round(self.T * FPS)) + 1
        self.times = np.arange(n) / FPS
        st = self.stances()
        Ms, clamps = [], []
        Ttr = np.array([0, self.y_target(0.0), 0]) + np.array([0, 0, -rig.sole_rest_z])
        if self.kind == 'run':
            for t in self.times:
                M, Ttr, c = self.solve_run(t, st, Ttr); Ms.append(M); clamps.append(c)
            self.Ms, self.clamp = Ms, clamps; self.corr = {}
            return self
        for t in self.times:
            if t <= self.t_ls + 1e-9:
                M, Ttr, c = self.solve_run(t, st, Ttr); Ms.append(M); clamps.append(c)
            else:
                Ms.append(None); clamps.append(False)
        M_ls, _, _ = self.solve_run(self.t_ls, st, Ttr)
        M_pre, _, _ = self.solve_run(self.t_ls - 1.0 / FPS, st, Ttr)
        L_ls, L_pre = self._locals_of(M_ls), self._locals_of(M_pre)
        for w in ('RWHEEL_L', 'RWHEEL_R'): L_ls[w] = np.eye(4); L_pre[w] = np.eye(4)
        self.c_fs = self.z_target(self.t_fs)
        if shared is None:
            KL = {'43': key_locals(rig, self.c_fs)}
            for s in ('41', '42', '34', '32'): KL[s] = stage_locals(rig, s)
            T = {'43': self.t_fs}; T.update({s: self.key_t[s] for s in ('41', '42', '34', '32')})
            per = {}
            for g in rig.order:
                seq = ['43', '34', '32'] if g in LEG_GROUPS else ['43', '41', '42', '34', '32']
                per[g] = ([KL[s][g] for s in seq], [T[s] for s in seq])
            self.shared_curve = RotCurve(rig, per)
            self.key43 = KL['43']
        else:
            assert abs(shared.t_fs - self.t_fs) < 1e-9 and abs(shared.t_k - self.t_k) < 1e-9 and abs(shared.t_ls - self.t_ls) < 1e-9
            self.shared_curve, self.key43 = shared.shared_curve, shared.key43
        # lead-in (toe-off -> robot key): own curve in the shared curve's representation, C1 at both ends
        per = {g: ([L_ls[g], self.key43[g]], [self.t_ls, self.t_fs]) for g in rig.order}
        self.lead_curve = RotCurve(rig, per, start_pre=(L_pre, 1.0 / FPS), R0s=self.shared_curve.base_rot(),
                                   end_tan=self.shared_curve.start_tangent())
        self.p_fs = torso_pitch(self.key43)
        self.base = {}
        for i, t in enumerate(self.times):
            if t <= self.t_ls + 1e-9: continue
            if t < self.t_fs - 1e-9: self.base[i] = no_twist(rig, self.lead_curve(t)); continue
            L = no_twist(rig, self.shared_curve(t))
            # legs trail BEHIND and BELOW: the trailing thigh keeps its world angle while the torso dives (the chain's
            # torso pitch is taken out of its hinge), fading to the car pose's own legs at the car key
            w = (1 - smoothstep((t - self.t_fs) / (self.t_k - self.t_fs))) ** 2
            a = -(torso_pitch(L) - self.p_fs) * w
            L['THIGH_L'] = about(rot_x(a), rig.pivot['THIGH_L']) @ L['THIGH_L']
            self.base[i] = L
        self.solve_channels(Ms, shared)
        self.Ms, self.clamp = Ms, clamps
        return self

    # ---- planned channels
    def pose(self, i, ch):
        """world matrices of window sample i for channel values ch = {phi, THIGH_L, THIGH_R, FOOT_L, FOOT_R} (rad)"""
        rig = self.rig; L = dict(self.base[i])
        for g in ('THIGH_L', 'THIGH_R', 'SHIN_L', 'SHIN_R', 'FOOT_L', 'FOOT_R'):
            a = ch.get(g, 0.0)
            if abs(a) > 1e-12: L[g] = about(rot_x(a), rig.pivot[g]) @ L[g]
        M = rig.fk(L); c = rig.centroid(M)
        if abs(ch.get('phi', 0.0)) > 1e-12:
            A = about(rot_x(ch['phi']), c); M = {g: A @ M[g] for g in rig.order}
        t = self.times[i]; Tm = np.eye(4); Tm[:3, 3] = np.array([0.0, self.y_target(t), self.z_target(t)]) - c
        return {g: Tm @ M[g] for g in rig.order}

    def knee_bumps(self, names, ch=None):
        """planned knee folds (smooth sin^2 bumps of the SHIN hinge, one amplitude per leg, the smallest on a 2 deg grid)
        that keep the shin, foot and calf wheel >= LEG_CLEAR from the robot key to the front contact, so the leg
        that swings back under the body folds instead of crossing the ground"""
        rig = self.rig; idx = sorted(self.base)
        a0, a1 = self.t_fs, self.key_t['34']
        chk = [i for i in idx if a0 <= self.times[i] <= self.t_f]
        def bump(t): u = (t - a0) / (a1 - a0); return math.sin(math.pi * min(max(u, 0.0), 1.0)) ** 2
        self.kbump = {'L': 0.0, 'R': 0.0}
        for _ in range(2):
            for sd in 'LR':
                best = None
                for K in [0.0] + [math.radians(s * k) for k in range(5, 161, 5) for s in (1, -1)]:
                    kb = dict(self.kbump); kb[sd] = K; worst = 1e9
                    for i in chk:
                        cc = {k: 0.0 for k in names}
                        if ch is not None: cc['phi'] = ch[i]['phi']
                        cc['SHIN_L'] = kb['L'] * bump(self.times[i]); cc['SHIN_R'] = kb['R'] * bump(self.times[i])
                        M = self.pose(i, cc)
                        worst = min(worst, min(rig.lowest(M, g + '_' + sd) for g in ('SHIN', 'FOOT', 'RWHEEL')))
                    if worst >= LEG_CLEAR: best = (K, worst); break
                    if best is None or worst > best[1] + 0.01: best = (K, worst)
                self.kbump[sd] = best[0]
        return lambda sd, t: self.kbump[sd] * bump(t)

    def solve_channels(self, Ms, shared=None, n_pass=2):
        rig = self.rig
        idx = sorted(self.base)
        lead = [i for i in idx if self.times[i] < self.t_fs - 1e-9]
        win = [i for i in idx if self.t_fs - 1e-9 <= self.times[i] < self.t_k - 1e-9]
        live = lead + win
        names = ('phi', 'THIGH_L', 'THIGH_R', 'SHIN_L', 'SHIN_R', 'FOOT_L', 'FOOT_R')
        ch = {i: {k: 0.0 for k in names} for i in idx}
        ok = {k: {} for k in names}
        self.hdes = {k: {} for k in ('front', 'RWHEEL_L', 'RWHEEL_R')}
        front = ('FWHEEL_L', 'FWHEEL_R')
        def h_front(M): return min(rig.tyre(M, w)[2] for w in front)
        def blend_app(h_pre, t, tc):
            """h_pre until APP_T before the planned contact tc, then a smooth blend onto the approach law (z 0 at tc)"""
            tau = tc - t
            if tau <= 1e-9: return 0.0
            if tau >= APP_T: return h_pre
            w = smoothstep((1 - tau / APP_T) / 0.5)
            return max((1 - w) * h_pre + w * approach(tau), 0.0)
        def low(M, sd, grp): return min(rig.lowest(M, g + '_' + sd) for g in grp)
        def floor_solve(i, c, g, sd, grp, tgt, prev):
            c0 = dict(c); c0[g] = 0.0
            if low(self.pose(i, c0), sd, grp) >= tgt: return 0.0, True
            def f(x):
                cc = dict(c); cc[g] = x; return low(self.pose(i, cc), sd, grp)
            return solve_near(f, tgt, prev)
        # ---- lead-in (toe-off -> robot key): planned sin^2 bumps of the knee (SHIN) and ankle (FOOT) per leg, 0 with
        # zero slope at toe-off and at the robot key (C1 with the run and with the shared window), amplitudes = the
        # smallest that keep every leg part >= LEG_CLEAR from toe-off + 2 samples (F3) to the key (else the best)
        chk = [i for i in lead if self.times[i] >= self.t_ls + 2 * SHOT - 1e-9]
        def lb(t): u = (t - self.t_ls) / (self.t_fs - self.t_ls); return math.sin(math.pi * min(max(u, 0.0), 1.0)) ** 2
        self.lead_bump = {'SHIN_L': 0.0, 'FOOT_L': 0.0, 'SHIN_R': 0.0, 'FOOT_R': 0.0}
        grid = sorted({(s1 * a, s2 * b) for a in range(0, 161, 20) for b in range(0, 61, 20) for s1 in (1, -1) for s2 in (1, -1)},
                      key=lambda p: abs(p[0]) + abs(p[1]))
        for _ in range(2):
            for sd in 'LR':
                best = None
                for ks, kf in grid:
                    lbm = dict(self.lead_bump); lbm['SHIN_' + sd] = math.radians(ks); lbm['FOOT_' + sd] = math.radians(kf)
                    worst = 1e9
                    for i in chk:
                        cc = {k: 0.0 for k in names}; cc.update({k: v * lb(self.times[i]) for k, v in lbm.items()})
                        worst = min(worst, low(self.pose(i, cc), sd, ('THIGH', 'SHIN', 'FOOT', 'RWHEEL')))
                    if worst >= LEAD_CLEAR: best = (lbm, worst); break
                    if best is None or worst > best[1] + 0.01: best = (lbm, worst)
                self.lead_bump = best[0]
        for i in lead:
            for k, v in self.lead_bump.items(): ch[i][k] = v * lb(self.times[i])
            for k in names: ok[k][i] = True
        if shared is not None:
            # the window from fold_start is W_L's: copy it, shifted along y by the two clips' track offset
            for i in idx:
                if i in lead: Ms[i] = self.pose(i, ch[i]); continue
                dy = self.y_target(self.times[i]) - shared.y_target(self.times[i]); Tm = np.eye(4); Tm[1, 3] = dy
                Ms[i] = {g: Tm @ shared.Ms[i][g] for g in rig.order}
                ch[i] = dict(shared.ch[i])
            for k in names:
                for i in win: ok[k][i] = shared.corr_ok[k][i]
            self.kbump = dict(shared.kbump); self.hdes = shared.hdes
            self._finish(Ms, ch, ok, names, idx, live, front)
            return
        # ---- shared window (robot key -> car key)
        kfold = lambda sd, t: 0.0
        touched = {}; tc_rear = {}
        for p in range(n_pass + 2):
            if p >= 2: tc_rear = {sd: touched.get(sd, self.t_k) for sd in 'LR'}   # slow the emergent rear contact
            if p == 1:                          # knee folds planned on the first pass's body pitch, then re-solved
                kfold = self.knee_bumps(names, ch)
                for i in win:
                    for sd in 'LR': ch[i]['SHIN_' + sd] = kfold(sd, self.times[i])
            prev = {k: 0.0 for k in names}; touched = {}
            for i in win:
                t = self.times[i]; c = ch[i]
                # front tyres: whole-body pitch phi (natural, kept >= 2 cm, then the approach law onto z 0 at t_f, then held)
                c0 = dict(c); c0['phi'] = 0.0; h0 = h_front(self.pose(i, c0))
                hd = min(max(h0, 0.02), envelope(self.t_f - t)) if t < self.t_f else 0.0; self.hdes['front'][i] = hd
                if abs(hd - h0) < 1e-9: c['phi'] = 0.0; ok['phi'][i] = True
                else:
                    def f(x, c=c):
                        cc = dict(c); cc['phi'] = x; return h_front(self.pose(i, cc))
                    c['phi'], ok['phi'][i] = solve_near(f, hd, prev['phi'], lim=1.2)
                # rear tyres: THIGH hinge only to stop a tyre below LEG_CLEAR before the front contact, and to hold it on
                # z 0 from its own first touch (emergent: it lands where the descent and the leg path put it)
                for sd in 'LR':
                    g, w = 'THIGH_' + sd, 'RWHEEL_' + sd
                    c0 = dict(c); c0[g] = 0.0; h0 = rig.tyre(self.pose(i, c0), w)[2]
                    if sd not in touched and h0 <= 0.0 and t >= self.t_f: touched[sd] = t
                    if sd in touched: hd = 0.0
                    elif t < self.t_f: hd = max(h0, LEG_CLEAR)
                    else: hd = max(h0, 0.0)
                    if sd not in touched and sd in tc_rear and t < tc_rear[sd]:
                        env = envelope(tc_rear[sd] - t)
                        hd = min(hd, max(env, 0.0) if t >= self.t_f else max(env, LEG_CLEAR))
                    self.hdes[w][i] = hd
                    if abs(hd - h0) < 1e-9: c[g] = 0.0; ok[g][i] = True
                    else:
                        def f(x, c=c, g=g, w=w):
                            cc = dict(c); cc[g] = x; return rig.tyre(self.pose(i, cc), w)[2]
                        c[g], ok[g][i] = solve_near(f, hd, prev[g])
                # feet: FOOT hinge, the smallest lift that keeps the foot >= LEG_CLEAR until the front contact (>= 0 after)
                for sd in 'LR':
                    tgt = LEG_CLEAR if t < self.t_f else 0.0
                    c['FOOT_' + sd], ok['FOOT_' + sd][i] = floor_solve(i, c, 'FOOT_' + sd, sd, ('FOOT',), tgt, prev['FOOT_' + sd])
                prev = dict(c)
        self._finish(Ms, ch, ok, names, idx, live, front)

    def _finish(self, Ms, ch, ok, names, idx, live, front):
        rig = self.rig
        for i in idx: Ms[i] = self.pose(i, ch[i]) if i in live else self.pose(i, {k: 0.0 for k in names})
        self.ch = ch; self.ch_ok = {k: all(v.values()) for k, v in ok.items()}
        self.corr = {k: np.array([ch[i][k] if i in ch else 0.0 for i in range(len(self.times))]) for k in names}
        self.corr_ok = {k: np.array([ok[k].get(i, True) for i in range(len(self.times))]) for k in names}
        self.final_leg_fixes = 0
        # contacts read back from the solved keys: first key a tyre is within 1 cm of z 0
        self.contact = {}
        for w in WHEELS:
            tc = None
            for i in idx:
                if rig.tyre(Ms[i], w)[2] <= 0.01: tc = float(self.times[i]); break
            self.contact[w] = tc if tc is not None else self.t_k
        self.rear_contact_emergent = {sd: self.contact['RWHEEL_' + sd] for sd in 'LR'}
        self.ev['front_contact'] = min(self.contact[w] for w in front)
        self.ev['rear_contact'] = max(self.contact[w] for w in ('RWHEEL_L', 'RWHEEL_R'))
        self.ev['ignite'] = max(self.contact.values())                  # all four tyres down (2.10 sidecar)
        self.wheel_contact = dict(self.contact)
        self.ev['wheel_contact'] = dict(self.contact)                    # sidecar (2.10): per-tyre contact times
