"""fold_jump.py (lambo_p10, redone for JC P61 = lead decision 18 / D53) - the Miami Blue car's GAME clips as numpy timelines.

JC P61: "a quick running stride, jump and transform and land on the ground ... once that last foot leaves the ground ... the legs
should be tucked in, and then the car should fall on the ground ... like a Lamborghini falling from about 10 feet".

A_FoldDrive_L/_R (push on L / R), all at 120 fps keys, t = k / 120, robot forward = Blender -Y, root = the carrier:
  key 0 .. k_td      A_Run verbatim (F2 junction 0), root (0, -v t, 0)
  k_td .. k_to       the PUSH stance: A_Run's stance phase stretched to n_s keys, the push sole planted (IK, toe pivot heel
                     raise), the bridged visible centroid on z(t) = ballistic before + a smooth push a_z = -g + F(u),
                     F = u(1-u)(a + b u) >= 0, from A_Run's touchdown (z, vz) to the take-off (z_to, vz_to); the horizontal
                     offset to the root eased to 0 (zero relative speed at toe-off)
  k_to               toe-off = take-off (pushoff + takeoff events, takeoff_time); vz_to from the asked apex-to-landing drop
  k_to ..            AIR, ballistic bridged centroid (a_z = -g, horizontal speed v constant); root (0, -v t, cz - AIRZ):
                     quick tug of legs AND arms (run -> tuck pose in T_tuck), legs never running / planted; fold_start
                     d_fs after toe-off; the chain's part motion on a lab time warp L(t) 11 -> 94 shaped by the measured step
                     demand (fast where the chain moves little); the limbs blend tuck -> chain by L_join; the car is complete
                     (L 94, every stage swap done, one 1/24 s overlap each) at switch_t = the clip end, >= margin before the
                     predicted touchdown (car level on its four tyres at z 0)
A_CarPose: L94 car, root on the ground, bridged centroid (0, 0, c_car), tyres at z 0.
A_UnfoldRun_R/_L: rolling car -> reversed chain (L 94 -> 11) -> robot, the body rising on its rear tyres (both legs on IK,
  rolling contact) with a_z in [-g, a_up], then a ballistic flight into A_Run's flight key, first foot strike = A_Run's,
  one A_Run cycle after.
The landing PREVIEW (Blender only, never a clip): after switch_t the car falls on, lands level on all four tyres, the
suspension compresses fully (the underbody scrapes), sparks, rolls on at v.
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os
import numpy as np
import chainlib as cl
import master_core as mc
from master_core import DT, G, H

RJW = f'{RJ_ROOT}'
AIRZ = 0.5 * H                       # AIRZ_CM = 50 x H (SPEC_LAMBO 1.3)
LEGS = ('THIGH', 'SHIN', 'FOOT')
ARMS = ('UPPERARM', 'FOREARM', 'HAND')
LIMBS = LEGS + ARMS
WHEELS = ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R')
JET_MAP = {'TORSO': 'TORSO', 'HEAD': 'HEAD', 'HOOD': 'CANOPY', 'ROOF': 'CANOPY', 'SHOULDER': 'WING', 'FWHEEL': 'WING',
           'UPPERARM': 'UPPERARM', 'FOREARM': 'FOREARM', 'HAND': 'HAND', 'THIGH': 'THIGH', 'SHIN': 'SHIN', 'FOOT': 'FOOT',
           'RWHEEL': 'SHIN'}

FOLD_DEFAULT = dict(
    lead=19, n_s=23, dz_push=0.2, drop=3.0, heel_deg=52.0, heel_from=0.5,       # stride + push stance (0.192 s) + take-off
    d_fs=0.0, margin=0.105, beta=0.0, floor=0.0, swap_wait=3.0, boost=None,      # air: the chain from toe-off, >= 2.5 frames early
    T_tuck=0.2, T_tuck_arm=0.14, T_rel=0.14, T_b=0.3, tug_ramp=0.5,              # the tug (legs 0.2 s, arms / body 0.14 s)
    pre_tug=0.08, pre_tug_leg=0.08,                                              # free leg + arm drive from 0.08 s before toe-off
    chain_legs='LR', chain_arms=True, knee_tuck_L=50.0, knee_tuck_R=0.0, L_knee_end=36.0, knee_hold='',
    knee_bump_L=60.0, knee_bump_R=0.0,                                           # the crossing free leg folds its knee (fold R)
    hip_flex=30.0, knee_flex=105.0, foot_pt=25.0, arm_fwd=20.0, arm_add=10.0, elbow=95.0, L_join_leg=59.0, L_join_arm=52.0,
    sweep_ref=0.0)
UNFOLD_DEFAULT = dict(hold=0.04, z_lo=1.6, t_s=0.5, a_up=2.0 * G, beta=0.5, floor=0.6, L_body_run=24.0, k_j=30)


def bname(g):
    return g[:-2] if g.endswith(('_L', '_R')) else g


def is_limb(g):
    return bname(g) in LIMBS


def smoother(x):
    return mc.smoother(x)


def smoothstep(x):
    return mc.smoothstep(x)


def tug(x, r=0.5):
    """the quick tug's blend 0 -> 1: velocity ramps up over r, constant, ramps down over r (peak speed 1 / (1 - r) of the
    mean; r = 0.5 is a smoothstep-like ease with peak 2, r = 0.2 a sharp tug with peak 1.25)"""
    x = float(np.clip(x, 0.0, 1.0))
    if r >= 0.5:
        return smoothstep(x)
    if x < r:
        return x * x / (2 * r) / (1 - r)
    if x <= 1 - r:
        return (x - r / 2) / (1 - r)
    return 1 - (1 - x) * (1 - x) / (2 * r) / (1 - r)


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def qm(R):
    return cl.quat_from_mat(R)


def slerp(a, b, u):
    return mc.q_slerp(a, b, float(np.clip(u, 0, 1)))


def hermite(p0, m0, p1, m1, u):
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u; h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
    return h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1


# ======================================================================================================================== Env
class Env:
    def __init__(self, chain_npz, jet_json):
        self.CG = mc.ChainGrid(chain_npz); C = self.C = self.CG.C
        self.run = mc.Run(C); self.v = self.run.v_c; self.nrun = self.run.n
        self.gi = C.gi; self.NG = C.NG; self.NP = C.NP
        self.iT = C.gi['TORSO']; self.iW = C.gi['WORLD']
        self.Prob = [a.copy() for a in self.CG.at(11.0)[2:]]          # robot-stage part locals (rest, L <= 11 constant)
        R = self.run
        self.ff = {s: (int(round(R.foot_flat[s][0][0] * 120)), int(round(R.foot_flat[s][0][1] * 120))) for s in 'LR'}
        # wheel axles (group-local), car stage 32 tyre vertices at L 94
        Gt, Gq, Pt, Pq, Ps = self.CG.at(94.0)
        self.axle = {}
        for w in WHEELS:
            g = C.gi[w]; idx = [j for j in C.pidx_stage[32] if C.pg[j] == g]
            pts = []
            for j in idx:
                Rr = mc.m_from_q(Pq[j]) * Ps[j][None, :]
                pts.append(C.V[C.voff[j]:C.voff[j + 1]] @ Rr.T + Pt[j])
            P = np.concatenate(pts); P = P - P.mean(0)
            _, V_ = np.linalg.eigh(P.T @ P); a = V_[:, 0]; self.axle[w] = a * np.sign(a[np.argmax(np.abs(a))])
        # jet limits (rotation deg / key, vertex step m / key relative to the centroid's own step), car scale s = H / 8
        J = json.load(open(jet_json)); s = H / 8.0
        self.jet = J; self.lim_rot = {}; self.lim_vert = {}
        for g in C.gnames:
            if g == 'WORLD':
                continue
            j = JET_MAP[bname(g)]
            if j in ('TORSO', 'HEAD', 'CANOPY'):
                r = J['rot_max_deg'][j]; vv = J['vert_rel_max_m'][j]
            else:
                r = max(J['rot_max_deg'][j + '_L'], J['rot_max_deg'][j + '_R']); vv = max(J['vert_rel_max_m'][j + '_L'], J['vert_rel_max_m'][j + '_R'])
            self.lim_rot[g] = 1.25 * r; self.lim_vert[g] = 1.25 * vv * s
        self.wheel_fix = {}
        self.car = self.measure_car()            # raw chain car: tyre bottoms differ by up to ~2 cm
        self.wheel_fix = {w: -self.car['tyre_low_cm'][w] / 100.0 for w in WHEELS}
        self.car = self.measure_car()            # seated: every tyre bottom at the same height (A_CarPose tyres at z 0)
        self._tabs = {}
        self.effort_tab = self.demand_table(59.0, 52.0)

    def effort(self, Lleg, Larm):
        key = (round(Lleg, 3), round(Larm, 3))
        if key not in self._tabs:
            self._tabs[key] = self.demand_table(Lleg, Larm)
        return self._tabs[key]

    # ------------------------------------------------------------------------------------------------ sources
    def run_pose(self, ta):
        Gt, Gq = self.run.at(ta)
        Gt = Gt.copy(); Gq = Gq.copy(); Gq[self.iW] = [1.0, 0, 0, 0]; Gt[self.iW] = 0
        return Gt, Gq

    def lab_pose(self, L):
        Gt, Gq, Pt, Pq, Ps = self.CG.at(L)
        Gt = Gt.copy(); Gq = Gq.copy(); Gq[self.iW] = [1.0, 0, 0, 0]; Gt[self.iW] = 0
        if self.wheel_fix:
            # seat the four tyres on one plane (<= 2 cm wheel drop in its arch), eased in from lab 59 (mid3 key) to 94
            u = smoothstep((L - 59.0) / 35.0)
            if u > 0:
                R, p = mc.group_world(self.C, Gt, Gq)
                for w, dz in self.wheel_fix.items():
                    g = self.gi[w]; par = self.C.gpar[g]
                    Gt[g] = Gt[g] + R[par].T @ np.array([0, 0, u * dz / H])
        return Gt, Gq, Pt.copy(), Pq.copy(), Ps.copy()

    def strip_spin(self, Gq):
        for w in WHEELS:
            g = self.gi[w]; Gq[g] = mc.q_remove_twist(Gq[g], self.axle[w])
        return Gq

    # ------------------------------------------------------------------------------------------------ geometry
    def world(self, Gt, Gq, Pt, Pq, Ps, idx):
        R, p = mc.group_world(self.C, Gt, Gq)
        Rw, pw = mc.part_world(self.C, R, p, Pt, Pq, Ps, np.asarray(idx))
        return R, p, Rw, pw

    def centroid(self, Gt, Gq, Pt, Pq, Ps, idx):
        _, _, Rw, pw = self.world(Gt, Gq, Pt, Pq, Ps, idx)
        return mc.centroid_of(self.C, Rw, pw, np.asarray(idx))

    def low_by_group(self, Gt, Gq, Pt, Pq, Ps, idx, sub=2):
        """lowest vertex z (chain units, rig frame) per group among parts idx"""
        _, _, Rw, pw = self.world(Gt, Gq, Pt, Pq, Ps, idx)
        out = {}
        for n_, (j, v) in enumerate(zip(idx, mc.verts_of(self.C, Rw, pw, idx, sub))):
            g = self.C.gnames[self.C.pg[j]]; out[g] = min(out.get(g, 9e9), float(v[:, 2].min()))
        return out

    def measure_car(self):
        C = self.C
        Gt, Gq, Pt, Pq, Ps = self.lab_pose(94.0); Gq = self.strip_spin(Gq)
        idx = C.pidx_stage[32]
        R, p, Rw, pw = self.world(Gt, Gq, Pt, Pq, Ps, idx)
        cen = mc.centroid_of(C, Rw, pw, idx)
        V = mc.verts_of(C, Rw, pw, idx)
        tyre_low = {}; body_low = 9e9; body_pts = []
        for j, v in zip(idx, V):
            g = C.gnames[C.pg[j]]
            if g in WHEELS:
                tyre_low[g] = min(tyre_low.get(g, 9e9), float(v[:, 2].min()))
            else:
                body_low = min(body_low, float(v[:, 2].min())); body_pts.append(v)
        z0 = min(tyre_low.values())
        B = np.concatenate(body_pts)
        low = B[B[:, 2] < body_low + 0.03 / H]
        radius = {}
        for w in WHEELS:
            g = self.gi[w]; ii = [j for j in idx if C.pg[j] == g]
            pts = np.concatenate([v for j, v in zip(idx, V) if C.pg[j] == g])
            radius[w] = float((pts[:, 2].max() - pts[:, 2].min()) / 2 * H)
        contact = {w: (p[self.gi[w]] - [0, 0, z0]) * H for w in WHEELS}
        return dict(c_car=float((cen[2] - z0) * H), cen_xy=(cen[:2] * H).tolist(), clearance=float((body_low - z0) * H),
                    tyre_low_cm={w: round((tyre_low[w] - z0) * H * 100, 2) for w in WHEELS}, radius=radius,
                    under_pts=((low - [cen[0], cen[1], z0]) * H)[::max(1, len(low) // 40)].tolist())

    def demand_table(self, Lleg=59.0, Larm=52.0):
        """per lab interval (step 0.25 from L 11 to 94): keys needed at the jet limits (world rotation steps + vertex steps
        relative to the centroid, visible lab parts), wheels without spin; legs counted from Lleg, arms from Larm (before
        their join the limbs follow the tuck blend, not the chain)"""
        C = self.C
        Ls = np.arange(11.0, 94.0 + 1e-9, 0.25)
        prev = None; dem = [0.0]
        for L in Ls:
            Gt, Gq, Pt, Pq, Ps = self.lab_pose(L); Gq = self.strip_spin(Gq)
            i = int(round((L - C.grid[0]) / C.step)); vis = np.where(C.vis_lab[i])[0]
            R, p, Rw, pw = self.world(Gt, Gq, Pt, Pq, Ps, np.arange(C.NP))
            c = mc.centroid_of(C, Rw[vis], pw[vis], vis)
            V = {int(j): C.V[C.voff[j]:C.voff[j + 1]:6] @ Rw[j].T + pw[j] for j in vis}
            if prev is not None:
                Rp, Vp, cp = prev; d = 0.0
                skip = lambda g: (bname(g) in LEGS and L <= Lleg) or (bname(g) in ARMS and L <= Larm)
                for g in C.gnames:
                    if g == 'WORLD' or skip(g):
                        continue
                    gi = C.gi[g]; d = max(d, cl.rot_angle_deg(Rp[gi], R[gi]) / self.lim_rot[g])
                for j, v in V.items():
                    g = C.gnames[C.pg[j]]
                    if j in Vp and not skip(g):
                        m = np.linalg.norm((v - Vp[j]) - (c - cp), axis=1).max() * H
                        d = max(d, m / self.lim_vert[g])
                dem.append(d)
            prev = (R, V, c)
        return Ls, np.array(dem)


# ======================================================================================================================== warp
class Warp:
    """lab time L(t): t0 -> L0, t1 -> L1 (L0 < L1 or reversed), rate ~ 1 / (demand + floor), eased ends"""

    def __init__(self, E, t0, t1, L0, L1, beta=0.5, floor=0.6, joins=(59.0, 52.0), boost=None, first_meet_t=None):
        Ls, dem = E.effort(*joins)
        if boost is not None:            # feedback: the built clip's measured step excess per lab interval (>= 1)
            dem = dem * np.asarray(boost)
        lo, hi = min(L0, L1), max(L0, L1)
        m = (Ls >= lo - 1e-9) & (Ls <= hi + 1e-9)
        Lm = Ls[m]; d = dem[m].copy(); d[0] = 0.0
        w = d + floor * np.r_[0, np.diff(Lm)]
        # the 1/24 s (5-key) swap overlap must stay inside the lab's own overlap (meeting +- 0.5 lab frame): >= 5.5 keys per
        # lab frame there (outside it the hidden stage is no longer kept whole by the chain)
        dL = np.r_[0, np.diff(Lm)]
        for (_, _, Lmt) in E.C.MEET:
            near = np.abs(Lm - Lmt) <= 0.55
            w[near] = np.maximum(w[near], 5.5 * dL[near])
        if first_meet_t is not None and L0 < L1:
            # the first swap's overlap may start only after the tug (every limb at the chain's relation): move effort so
            # that L reaches the first meeting no earlier than first_meet_t (w is time-proportional with beta 0)
            Lm1 = min(Lmt for (_, _, Lmt) in E.C.MEET)
            f = (first_meet_t - t0) / (t1 - t0)
            before = Lm <= Lm1; c = float(w[before].sum()); rest = float(w[~before].sum())
            if 0 < f < 1 and c / (c + rest) < f:
                w[before] *= f * rest / (c * (1 - f))
        cum = np.cumsum(w)
        if L0 > L1:                      # reversed: effort from L0 downwards
            Lm = Lm[::-1]; cum = cum[-1] - cum[::-1]
        self.Lm, self.cum = Lm, cum; self.tot = float(cum[-1])
        self.t0, self.t1, self.L0, self.L1, self.beta = t0, t1, L0, L1, beta
        self.need_keys = float(dem[m].sum())

    def e(self, tau):
        tau = np.clip(tau, 0, 1)
        return (1 - self.beta) * tau + self.beta * tau * tau * (3 - 2 * tau)

    def __call__(self, t):
        if t <= self.t0:
            return self.L0
        if t >= self.t1:
            return self.L1
        x = self.tot * self.e((t - self.t0) / (self.t1 - self.t0))
        return float(np.interp(x, self.cum, self.Lm))

    def t_of(self, L):
        ts = np.linspace(self.t0, self.t1, 4001)
        Ls = np.array([self(t) for t in ts])
        if self.L0 > self.L1:
            Ls = -Ls; L = -L
        i = int(np.searchsorted(Ls, L))
        i = min(max(i, 1), len(ts) - 1)
        u = (L - Ls[i - 1]) / max(Ls[i] - Ls[i - 1], 1e-12)
        return float(ts[i - 1] + np.clip(u, 0, 1) * (ts[i] - ts[i - 1]))


# ======================================================================================================================== clip
def new_clip(E, n, name):
    C = E.C
    c = dict(name=name, n=n, root=np.zeros((n, 3)), Gt=np.zeros((n, C.NG, 3)), Gq=np.zeros((n, C.NG, 4)),
             Pt=np.zeros((n, C.NP, 3)), Pq=np.zeros((n, C.NP, 4)), Ps=np.ones((n, C.NP, 3)), vis=np.zeros((n, C.NP), bool),
             L=np.full(n, np.nan), stages=[None] * n, act=np.zeros(n, int))
    c['Gq'][..., 0] = 1; c['Pq'][..., 0] = 1
    return c


def stage_sets(n, meets_k, first, kind='fold'):
    """visible stages per key from the meeting keys [(a, b, k_m)]: a shown through k_m + 2, b from k_m - 2 (5 keys = 1/24 s),
    active stage (bridged centroid) = a before k_m, b from k_m"""
    sets = []; act = []
    for k in range(n):
        s = {first}; a_ = first
        for (a, b, km) in meets_k:
            if k >= km - 2:
                s.add(b)
            if k > km + 2:
                s.discard(a)
            if k >= km:
                a_ = b
        # keep only stages between the surrounding meetings
        seq = [first] + [b for (_, b, _) in meets_k]
        keep = set()
        for i, st in enumerate(seq):
            lo = meets_k[i - 1][2] - 2 if i > 0 else -10 ** 9
            hi = meets_k[i][2] + 2 if i < len(meets_k) else 10 ** 9
            if lo <= k <= hi:
                keep.add(st)
        sets.append(s & keep); act.append(a_)
    return sets, act


def set_vis(E, clip):
    C = E.C
    for k in range(clip['n']):
        clip['vis'][k] = np.isin(C.stage, list(clip['stages'][k]))


def bridged_rel(E, clip, meets_k, anchor='last'):
    """bridged visible-surface centroid (chain units, rig frame = relative to the root) per key, D46 (anchored at the car end
    of a fold / the robot end of an unfold = the LAST stage), + the swap steps (chain units)"""
    C = E.C; n = clip['n']
    def sc(k, s):
        return E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[s])
    steps = [sc(km, b) - sc(km, a) for (a, b, km) in meets_k]
    out = np.zeros((n, 3))
    for k in range(n):
        out[k] = sc(k, clip['act'][k])
        for (a, b, km), st in zip(meets_k, steps):
            if anchor == 'last' and km > k:
                out[k] += st
            if anchor == 'first' and km <= k:
                out[k] -= st
    return out, steps


def place_torso(E, clip, k, target_world, c_rel):
    """shift TORSO's translation so the bridged centroid (c_rel, chain units, computed at the current TORSO) hits target"""
    clip['Gt'][k, E.iT] += (target_world - clip['root'][k]) / H - c_rel


# ======================================================================================================================== tuck
def tuck_pose(E, P):
    """legs tucked up (hip flexion, knee folded back, toes pointed) and arms pulled in (forward, adducted, elbows bent),
    group-local quaternions (rest = identity, parents = rig.json)"""
    q = {}
    for s, sg in (('L', 1.0), ('R', -1.0)):
        q['THIGH_' + s] = qm(Rx(-math.radians(P['hip_flex'])))
        q['SHIN_' + s] = qm(Rx(math.radians(P['knee_flex'])))
        q['FOOT_' + s] = qm(Rx(math.radians(P['foot_pt'])))
        q['UPPERARM_' + s] = qm(Rx(-math.radians(P['arm_fwd'])) @ Ry(sg * math.radians(P['arm_add'])))
        q['FOREARM_' + s] = qm(Rx(-math.radians(P['elbow'])))
        q['HAND_' + s] = np.array([1.0, 0, 0, 0])
    return q


# ======================================================================================================================== fold
def build_fold(E, side='L', **kw):
    P = dict(FOLD_DEFAULT); P.update(kw)
    C = E.C; v = E.v; nr = E.nrun
    td_a, to_a = E.ff[side]
    lead, n_s = int(P['lead']), int(P['n_s'])
    ka0 = td_a - lead
    k_td = lead; k_to = k_td + n_s
    t_td, t_to = k_td * DT, k_to * DT

    def ta(k):
        if k <= k_td:
            return ka0 + k
        if k <= k_to:
            return td_a + (k - k_td) * (to_a - td_a) / n_s
        return to_a + (k - k_to)

    # ---------------------------------------------------------------- A_Run's own centroid around the touchdown
    def run_cen(t_a, t_clip):
        Gt, Gq = E.run_pose(t_a)
        c = E.centroid(Gt, Gq, *E.Prob, C.pidx_stage[43]) * H
        return c + np.array([0, -v * t_clip, 0])
    c_td = run_cen(td_a, t_td)
    v_td = (run_cen(td_a + 0.5, t_td + 0.5 * DT) - run_cen(td_a - 0.5, t_td - 0.5 * DT)) / DT
    z_td, vz_td = float(c_td[2]), float(v_td[2])
    off_td = c_td[:2] - np.array([0, -v * t_td]); doff_td = v_td[:2] - np.array([0, -v])
    # ---------------------------------------------------------------- take-off from the asked drop
    c_land = E.car['c_car']
    z_to = z_td + P['dz_push']
    apex = c_land + P['drop']
    vz_to = math.sqrt(2 * G * (apex - z_to))
    T_s = n_s * DT
    t_up = vz_to / G; t_dn = math.sqrt(2 * P['drop'] / G)
    T_air = t_up + t_dn
    # push profile F(u) = u(1-u)(a + b u):  int F = (dv + g T)/T,  int (1-u) F = (dz - vz_td T + g T^2/2) / T^2
    A = np.array([[1 / 6, 1 / 12], [1 / 12, 1 / 30]])
    rhs = np.array([(vz_to - vz_td + G * T_s) / T_s, (z_to - z_td - vz_td * T_s + 0.5 * G * T_s * T_s) / (T_s * T_s)])
    fa, fb = np.linalg.solve(A, rhs)
    us = np.linspace(0, 1, 2001); F = us * (1 - us) * (fa + fb * us)
    push = dict(a=float(fa), b=float(fb), F_min=float(F.min()), F_peak_g=float(F.max() / G), net_peak_g=float((F.max() - G) / G),
                avg_g=float(F.mean() / G), T_s=T_s, z_td=z_td, vz_td=vz_td, z_to=z_to, vz_to=vz_to)
    # z(u) by integration (fine grid)
    acc = -G + F
    vz_g = vz_td + np.concatenate([[0], np.cumsum(0.5 * (acc[1:] + acc[:-1]) * np.diff(us) * T_s)])
    z_g = z_td + np.concatenate([[0], np.cumsum(0.5 * (vz_g[1:] + vz_g[:-1]) * np.diff(us) * T_s)])
    # ---------------------------------------------------------------- air timing + warp
    t_fs = t_to + P['d_fs']
    t_land = t_to + T_air
    t_end = t_land - P['margin']
    k_end = int(math.floor(t_end / DT + 1e-9)); t_end = k_end * DT
    W = Warp(E, t_fs, t_end, 11.0, 94.0, P['beta'], P['floor'], (11.0 if P['chain_legs'] == 'LR' else P['L_join_leg'], 11.0 if P['chain_arms'] else P['L_join_arm']), P['boost'],
             t_to + max(P['T_tuck'], P['T_tuck_arm'], P['T_rel']) + P['swap_wait'] * DT)
    n = k_end + 1
    clip = new_clip(E, n, f'A_FoldDrive_{side}')
    # stage meetings in game time
    meets_k = [(a, b, int(round(W.t_of(Lm) / DT))) for (a, b, Lm) in C.MEET]
    clip['stages'], clip['act'] = stage_sets(n, meets_k, 43)
    set_vis(E, clip)
    tq = tuck_pose(E, P)
    Jl = E.lab_pose(P['L_join_leg']); Ja = E.lab_pose(P['L_join_arm'])
    t_tk = t_to + P['T_tuck']
    t_jl = W.t_of(P['L_join_leg']); t_ja = W.t_of(P['L_join_arm']); t_ke = W.t_of(P['L_knee_end'])
    hold_D = {}
    for s_ in P['knee_hold']:
        gi = C.gi['SHIN_' + s_]
        Qg = E.lab_pose(W(t_to + P['T_tuck']))[1][gi]; Qto = E.run_pose(ta(k_to))[1][gi]
        hold_D[gi] = mc.q_mul(mc.q_conj(Qg), Qto)
    # ---------------------------------------------------------------- group / part poses (TORSO translation placed later)
    for k in range(n):
        t = k * DT
        Gr, Qr = E.run_pose(ta(k))
        if t < t_to - max(P['pre_tug'], P['pre_tug_leg']) - 1e-9:
            Gt, Gq = Gr, Qr; Pt, Pq, Ps = E.Prob; L = 11.0
        else:
            # from pre_tug before toe-off the free leg and the arms already drive into the tug (a running jump's knee and arm
            # drive); the push leg and the body stay A_Run's until toe-off (tau < 0 -> every other blend is 0)
            L = W(t)
            Gl, Ql, Pt, Pq, Ps = E.lab_pose(L)
            tau = t - t_to
            b = smoother(tau / P['T_b'])
            Gt = Gr + b * (Gl - Gr); Gq = Qr.copy()
            for g in C.gnames:
                gi = C.gi[g]
                if g == 'WORLD':
                    continue
                if is_limb(g) and ((bname(g) in LEGS and g[-1] in P['chain_legs']) or (bname(g) in ARMS and P['chain_arms'])):
                    # this limb tugs straight into the chain's own pose (the chain folds the legs knee-up) and follows the
                    # chain; the arms may finish their tug sooner (T_tuck_arm) so they hold the chain's elbow relation before
                    # the 43>41 swap shows mid1's arm plates
                    Tg = P['T_tuck_arm'] if bname(g) in ARMS else P['T_tuck']; t_g = t_to + Tg
                    t0g = t_to if (bname(g) in LEGS and g[-1] == side) else t_to - (P['pre_tug_leg'] if bname(g) in LEGS else P['pre_tug'])
                    qt = Ql[gi]
                    kt = P['knee_tuck_' + g[-1]]
                    if bname(g) == 'SHIN' and g[-1] in P['knee_hold']:
                        # this knee keeps the bend it had at toe-off (a swing leg is already folded): the tug moves the
                        # thigh / foot to the chain while the shin's relation to the chain's stays the run's toe-off one,
                        # unwound to the chain's by L_knee_end
                        wk = 1.0 if t <= t_g else (1 - smoothstep((t - t_g) / max(t_ke - t_g, 1e-6)))
                        qt = mc.q_mul(Ql[gi], slerp(np.array([1.0, 0, 0, 0]), hold_D[gi], wk))
                    elif bname(g) == 'SHIN' and kt:
                        # knee folded up on top of the chain's leg (tucked) at full angle by the tug's end, unfolded again by
                        # L_knee_end (car layout)
                        wk = 1.0 if t <= t_g else (1 - smoothstep((t - t_g) / max(t_ke - t_g, 1e-6)))
                        # about the knee's own hinge (the axis normal to the chain's thigh and shin bones, thigh frame), so
                        # the knee flexes by exactly kt on top of the chain's bend
                        u_ = Gl[C.gi['SHIN_' + g[-1]]]; u_ = u_ / np.linalg.norm(u_)
                        w_ = mc.m_from_q(Ql[gi]) @ Gl[C.gi['FOOT_' + g[-1]]]; w_ = w_ / np.linalg.norm(w_)
                        ax = np.cross(u_, w_)
                        ax = ax / np.linalg.norm(ax) if np.linalg.norm(ax) > 1e-3 else np.array([1.0, 0, 0])
                        qt = mc.q_mul(mc.q_axis_angle(ax, math.radians(kt) * wk), Ql[gi])
                    if bname(g) == 'SHIN' and g[-1] != side and P['knee_bump_' + g[-1]] and t <= t_g:
                        # a swing leg that has to cross under the body (the chain's legs scissor against the stride) folds
                        # its knee up on the way (heel to the seat), so the foot passes high and never strides
                        xb = (t - t0g) / (t_g - t0g)
                        qt = mc.q_mul(qt, qm(Rx(math.radians(P['knee_bump_' + g[-1]]) * math.sin(math.pi * xb))))
                    if t <= t_g:
                        sg_ = tug((t - t0g) / (t_g - t0g), P['tug_ramp'])
                        Gq[gi] = slerp(Qr[gi], qt, sg_); Gt[gi] = Gr[gi] + sg_ * (Gl[gi] - Gr[gi])
                    else:
                        Gq[gi] = qt; Gt[gi] = Gl[gi]
                elif is_limb(g):
                    tj = t_jl if bname(g) in LEGS else t_ja
                    if t <= t_tk:
                        Gq[gi] = slerp(Qr[gi], tq[g], smoothstep(tau / P['T_tuck'])); Gt[gi] = Gr[gi]
                    elif t < tj:
                        Jt, Jq = (Jl if bname(g) in LEGS else Ja)[:2]
                        w = smoother((t - t_tk) / max(tj - t_tk, 1e-6))
                        Gq[gi] = slerp(tq[g], Jq[gi], w); Gt[gi] = Gr[gi] + w * (Jt[gi] - Gr[gi])
                    else:
                        Gq[gi] = Ql[gi]; Gt[gi] = Gl[gi]
                elif gi == E.iT:
                    Gq[gi] = slerp(Qr[gi], Ql[gi], b)          # the body's own pitch: the slower body blend T_b
                else:
                    # hood, roof, head, shoulders, wheels: their relation to the torso reaches the chain's by T_rel (with the
                    # arms), so mid1's plates meet the chain's body at the 43>41 swap (connected components)
                    # (the joint offset leads the rotation: the chain sinks the head into the collar as it starts, and a head
                    # half-rotated at a half-sunk offset leaves a gap at the neck)
                    xr = (tau + P['pre_tug']) / (P['T_rel'] + P['pre_tug'])
                    br = tug(xr, P['tug_ramp']); bt = tug(xr / 0.7, P['tug_ramp'])
                    Gq[gi] = slerp(Qr[gi], Ql[gi], br); Gt[gi] = Gr[gi] + bt * (Gl[gi] - Gr[gi])
        Gq = E.strip_spin(Gq.copy())
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq; clip['Pt'][k] = Pt; clip['Pq'][k] = Pq; clip['Ps'][k] = Ps; clip['L'][k] = L
    # the push leg leaves the ground from its IK pose: its tuck starts at the toe-off key's leg (filled after the IK below)
    # ---------------------------------------------------------------- targets
    tgt = np.zeros((n, 3)); root = np.zeros((n, 3))
    for k in range(n):
        t = k * DT
        root[k] = [0, -v * t, 0]
        if k <= k_td:
            continue
        if k <= k_to:
            u = (t - t_td) / T_s
            z = float(np.interp(u, us, z_g))
            off = hermite(off_td, doff_td * T_s, np.zeros(2), np.zeros(2), u)
            tgt[k] = [off[0], -v * t + off[1], z]
        else:
            tau = t - t_to
            tgt[k] = [0.0, -v * t, z_to + vz_to * tau - 0.5 * G * tau * tau]
            root[k, 2] = tgt[k, 2] - AIRZ
    clip['root'] = root
    # ---------------------------------------------------------------- stance IK (push leg planted) + centroid placement
    sd = side
    gT, gS, gF = C.gi['THIGH_' + sd], C.gi['SHIN_' + sd], C.gi['FOOT_' + sd]
    feet = [j for j in C.pidx_stage[43] if C.pg[j] == gF]
    k = k_td
    R0, p0 = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
    Rf0 = R0[gF].copy(); a0 = p0[gF] * H + root[k]
    _, _, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], *E.Prob, feet)
    Vf = np.concatenate(mc.verts_of(C, Rw, pw, feet)) * H + root[k]
    zmin = Vf[:, 2].min(); low = Vf[Vf[:, 2] < zmin + 0.03]
    toe = low[np.argmin(low[:, 1])].copy()
    sole_td = dict(zmin=float(zmin), toe=toe.tolist(), ankle=a0.tolist())
    Q_run = {gi: clip['Gq'][:, gi].copy() for gi in (gT, gS, gF)}
    clip['Gq_plan'] = clip['Gq'].copy()
    T_run = clip['Gt'][:, E.iT].copy()
    steps_sum = np.zeros(3)
    for pas in range(2):
        spread_used = steps_sum.copy()
        clip['Gt'][:, E.iT] = T_run
        for gi in (gT, gS, gF):
            clip['Gq'][:, gi] = Q_run[gi]
        d_ref = 0.0; ik_def = []
        for k in range(k_td + 1, k_to + 1):
            u = (k * DT - t_td) / T_s
            th = math.radians(P['heel_deg']) * smoothstep((u - P['heel_from']) / (1 - P['heel_from']))
            Rh = Rx(th)
            a_t = toe + Rh @ (a0 - toe)
            Rf = Rh @ Rf0
            Rth0 = mc.m_from_q(clip['Gq'][k, gT]); Rsh0 = mc.m_from_q(clip['Gq'][k, gS])
            spread = smoothstep(u) * steps_sum          # D46: the robot-end offset spread over the push stance
            for it in range(5):
                cr = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[43])
                place_torso(E, clip, k, tgt[k], cr + spread)
                R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
                target = (a_t - root[k]) / H
                Rth, Rsh, d_ref, dfc = mc.ik_leg(R[E.iT], p[E.iT], clip['Gt'][k, gT], clip['Gt'][k, gS], clip['Gt'][k, gF],
                                                 Rth0, Rsh0, target, d_ref)
                clip['Gq'][k, gT] = qm(Rth); clip['Gq'][k, gS] = qm(Rsh)
                Rsw = R[E.iT] @ Rth @ Rsh
                clip['Gq'][k, gF] = qm(Rsw.T @ Rf)
            cr = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[43])
            place_torso(E, clip, k, tgt[k], cr + spread)
            ik_def.append(float(dfc * H))
        # the push leg's tuck starts from its toe-off pose
        qT0, qS0, qF0 = clip['Gq'][k_to, gT].copy(), clip['Gq'][k_to, gS].copy(), clip['Gq'][k_to, gF].copy()
        for k in range(k_to + 1, n):
            t = k * DT; tau = t - t_to
            if t <= t_tk:
                s_ = tug(tau / P['T_tuck'], P['tug_ramp'])
                for gi, q0, g in ((gT, qT0, 'THIGH_' + sd), (gS, qS0, 'SHIN_' + sd), (gF, qF0, 'FOOT_' + sd)):
                    clip['Gq'][k, gi] = slerp(q0, clip['Gq_plan'][k, gi] if sd in P['chain_legs'] else tq[g], s_)
        # air: bridged centroid placement
        cb, steps = bridged_rel(E, clip, meets_k)
        for k in range(k_to + 1, n):
            place_torso(E, clip, k, tgt[k], cb[k])
        steps_sum = np.sum(steps, axis=0) if steps else np.zeros(3)
    cb, steps = bridged_rel(E, clip, meets_k)
    cw = cb * H + root
    for k in range(k_to + 1):            # D46 lead-in: the robot-end offset spread over the push stance (as placed)
        u = 0.0 if k <= k_td else (k * DT - t_td) / T_s
        cw[k] = (E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[43])
                 + smoothstep(u) * spread_used) * H + root[k]
    info = dict(params=P, side=side, ka0=int(ka0 % nr), k_td=k_td, k_to=k_to, t_to=t_to, t_fs=t_fs, t_end=t_end, t_land=t_land,
                T_air=T_air, t_up=t_up, t_dn=t_dn, drop=P['drop'], apex=apex, c_land=c_land, vz_land=G * t_dn,
                margin_s=t_land - t_end, push=push, sole_td=sole_td, ik_deficit_cm_max=round(max(ik_def) * 100, 2),
                warp=dict(need_keys=W.need_keys, tot=W.tot, keys=(t_end - t_fs) / DT), meets_k=meets_k,
                t_tuck_end=t_tk, t_join_leg=t_jl, t_join_arm=t_ja, swap_steps_cm=[(s * H * 100).round(2).tolist() for s in steps],
                ik_defs=ik_def, k_end=k_end, ta=[float(ta(k)) for k in range(n)])
    clip['bridged'] = cw; clip['target'] = tgt; clip['info'] = info; clip['meets_k'] = meets_k
    return clip


def build_fold_tuned(E, side='L', iters=4, target=0.97, **kw):
    """build_fold + a feedback warp: the built clip's F11 ratio per key (the chain's own steps plus the tug, body blend and knee
    tuck on top of them) is fed back into the warp's demand on the lab interval each over-limit key covers, so the warp slows
    there and speeds up where there is slack; the best (lowest worst ratio) of iters builds is kept"""
    import clip_rules_car as cr
    Ls = E.effort(11.0, 11.0)[0]
    boost = np.ones(len(Ls)); best = None; hist = []
    for it in range(iters + 1):
        clip = build_fold(E, side, **dict(kw, boost=boost.copy()))
        i = clip['info']; k_fs = int(math.floor(i['t_fs'] / DT))
        r = cr.step_series(E, clip, max(i['k_td'], 1), clip['n'] - 1)
        worst = float(r.max()); hist.append(round(worst, 3))
        if best is None or worst < best[0]:
            best = (worst, clip)
        if worst <= target or it == iters:
            break
        for k in range(max(k_fs + 1, 1), clip['n']):
            if r[k] > target:
                La, Lb = clip['L'][k - 1], clip['L'][k]
                if np.isnan(La) or np.isnan(Lb):
                    continue
                m = (Ls > min(La, Lb) - 0.25) & (Ls <= max(La, Lb) + 0.25)
                boost[m] *= min((r[k] / target) ** 0.7, 1.3)
    best[1]['info']['f11_feedback'] = dict(worst_per_iter=hist, kept=round(best[0], 3))
    best[1]['info']['params'] = dict(best[1]['info']['params'], boost='F11 feedback warp (f11_feedback)', S_fix=None)
    return best[1]


# ======================================================================================================================== car pose
def build_carpose(E, n=61):
    C = E.C
    clip = new_clip(E, n, 'A_CarPose')
    Gt, Gq, Pt, Pq, Ps = E.lab_pose(94.0); Gq = E.strip_spin(Gq)
    idx = C.pidx_stage[32]
    for k in range(n):
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq; clip['Pt'][k] = Pt; clip['Pq'][k] = Pq; clip['Ps'][k] = Ps; clip['L'][k] = 94.0
        clip['root'][k] = [0, -E.v * k * DT, 0]; clip['stages'][k] = {32}; clip['act'][k] = 32
    set_vis(E, clip)
    c = E.centroid(Gt, Gq, Pt, Pq, Ps, idx)
    for k in range(n):
        place_torso(E, clip, k, clip['root'][k] + [0, 0, E.car['c_car']], c)
    clip['meets_k'] = []
    clip['info'] = dict(c_car=E.car['c_car'])
    return clip


# ======================================================================================================================== landing preview
def landing_preview(E, fold, T_after=1.6, seed=7):
    """the car (L94 pose) from the fold's last key: falls on (ballistic), lands level on its four tyres, the suspension
    compresses fully (underbody scrape), rebounds once (small), rolls on at v.  Returns (clip, sparks, info).  Preview only."""
    C = E.C; v = E.v
    inf = fold['info']; t_end = inf['t_end']; t_to = inf['t_to']
    vz_to = inf['push']['vz_to']; z_to = inf['push']['z_to']
    car = build_carpose(E, 1)
    Gt0, Gq0, Pt, Pq, Ps = car['Gt'][0].copy(), car['Gq'][0].copy(), car['Pt'][0], car['Pq'][0], car['Ps'][0]
    c_car = E.car['c_car']; clr = E.car['clearance']
    d_max = max(clr - 0.012, 0.03)          # body bottom to ~1 cm over the road: scrape
    n = int(round(T_after / DT)) + 1
    clip = new_clip(E, n, 'LANDING_PREVIEW')
    y_end = fold['root'][-1, 1]; cxy = fold['bridged'][-1, :2] - fold['root'][-1, :2]
    t_land = inf['t_land']
    wheel_g = [C.gi[w] for w in WHEELS]
    dip = np.zeros(n); kl = None
    vz_land = G * (t_land - t_to) - vz_to
    t_c = 2 * d_max / vz_land                    # constant-deceleration compression
    for k in range(n):
        tg = t_end + (k + 1) * DT               # global clip time (continues the fold)
        tau = tg - t_to
        y = -v * tg
        cz = z_to + vz_to * tau - 0.5 * G * tau * tau
        if tg >= t_land:
            if kl is None:
                kl = k
            s = tg - t_land
            if s <= t_c:
                d = vz_land * s - 0.5 * (vz_land / t_c) * s * s
            else:
                s2 = s - t_c                     # rebound: damped, one small overshoot
                w = 2 * math.pi / 0.42; zeta = 0.55
                d = d_max * math.exp(-zeta * w * s2) * (math.cos(w * math.sqrt(1 - zeta * zeta) * s2) +
                                                     zeta / math.sqrt(1 - zeta * zeta) * math.sin(w * math.sqrt(1 - zeta * zeta) * s2))
            dip[k] = d
            cz = c_car - d
        clip['root'][k] = [0, y, (cz - AIRZ) if tg < t_land else 0.0]
        Gt = Gt0.copy(); Gq = Gq0.copy()
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq; clip['Pt'][k] = Pt; clip['Pq'][k] = Pq; clip['Ps'][k] = Ps; clip['L'][k] = 94.0
        clip['stages'][k] = {32}; clip['act'][k] = 32
        c = E.centroid(Gt, Gq, Pt, Pq, Ps, C.pidx_stage[32])
        place_torso(E, clip, k, np.array([cxy[0], y + cxy[1], cz]), c)
        # wheels stay on the road while the body dips: counter-offset every wheel group (in its parent's frame)
        if dip[k] != 0:
            R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
            for gi in wheel_g:
                par = C.gpar[gi]
                clip['Gt'][k, gi] += R[par].T @ np.array([0, 0, dip[k] / H])
    set_vis(E, clip)
    # wheel spin (preview only): omega = v / r from the fold's start of the air ramping to full at switch_t
    r = np.mean(list(E.car['radius'].values()))
    spin = np.zeros(n)
    ang = 0.0
    for k in range(n):
        ang += v / r * DT; spin[k] = ang
    # sparks: underbody contact points at the bottom of the compression + the tyre contacts; burst + a short trail
    rng = np.random.default_rng(seed)
    t_hit = t_land + (t_c if t_c > 0 else 0)
    under = np.array(E.car['under_pts'])
    sparks = []
    for i in range(280):
        burst = i < 180
        tb = t_hit + (rng.uniform(-0.01, 0.03) if burst else rng.uniform(0.03, 0.32))
        p_rel = under[rng.integers(len(under))].copy()
        p0 = np.array([cxy[0] + p_rel[0], cxy[1] + p_rel[1], 0.01])          # relative to the root at birth
        sp = rng.uniform(0.35, 0.85) * v if burst else rng.uniform(0.6, 0.95) * v
        lat = rng.normal(0, 3.2 if burst else 1.5)
        up = rng.uniform(1.5, 6.5) if burst else rng.uniform(0.8, 3.0)
        vel = np.array([lat, -sp, up])
        life = rng.uniform(0.25, 0.65) if burst else rng.uniform(0.15, 0.4)
        sparks.append(dict(t0=float(tb), kb=float((tb - (t_end + DT)) / DT), p0_rel=p0.tolist(), v0=vel.tolist(), life=float(life), size=float(rng.uniform(0.6, 1.4))))
    info = dict(t0=t_end + DT, k_land=kl, t_land=t_land, vz_land=vz_land, d_max=d_max, clearance=clr, t_compress=t_c,
                dip_max_cm=round(float(dip.max()) * 100, 1), rebound_over_cm=round(float(-dip[dip < 0].min()) * 100, 1) if (dip < 0).any() else 0.0,
                n_sparks=len(sparks), wheel_radius=r)
    clip['info'] = info; clip['meets_k'] = []; clip['spin'] = spin; clip['dip'] = dip
    return clip, sparks, info


# ======================================================================================================================== unfold
def build_unfold(E, strike='R', **kw):
    """A_UnfoldRun_<strike>: rolling car -> robot whose first foot strike (side `strike`) is A_Run's, one A_Run cycle after.
    The rise: both legs on IK keep the rear tyres (rolling) on the road while the reversed chain tips the body up (a_z <= a_up),
    lift-off when the legs run out of reach, a short ballistic flight that lands in A_Run's stride (A_Run's own flight)."""
    P = dict(UNFOLD_DEFAULT); P.update(kw)
    C = E.C; v = E.v; nr = E.nrun
    td_a = E.ff[strike][0]                       # A_Run key of the first strike (7 L / 53 R)
    other = 'L' if strike == 'R' else 'R'
    k_fl = E.ff[other][1]                        # the other foot's toe-off = start of the flight before the strike
    k_j_run = int(P['k_j']) if strike == 'R' else (int(P['k_j']) + 46) % nr     # junction (A_Run flight key)
    if k_j_run < k_fl and strike == 'R':
        k_j_run = k_fl
    k_hold = int(round(P['hold'] / DT))
    # A_Run's centroid at the junction (z, vz) -> the flight from lift-off (z_lo) is ballistic into it
    def run_cen0(t_a):
        Gt, Gq = E.run_pose(t_a)
        return E.centroid(Gt, Gq, *E.Prob, C.pidx_stage[43]) * H
    z_j = float(run_cen0(k_j_run)[2])
    vz_j = float((run_cen0(k_j_run + 0.5)[2] - run_cen0(k_j_run - 0.5)[2]) / DT)
    T_f = (-vz_j + math.sqrt(vz_j * vz_j + 2 * G * (z_j - P['z_lo']))) / G
    k_lo = k_hold + int(round(P['t_s'] / DT))
    k_r = k_lo + max(int(round(T_f / DT)), 1)
    n = k_r + nr + 1                             # one A_Run cycle after the junction (last key = A_Run key k_j_run)
    t_us = k_hold * DT; t_r = k_r * DT
    W = Warp(E, t_us, t_r, 94.0, 11.0, P['beta'], P['floor'], (11.0, 11.0))
    clip = new_clip(E, n, f'A_UnfoldRun_{strike}')
    meets = [(b_, a_, L) for (a_, b_, L) in C.MEET][::-1]
    meets_k = [(a_, b_, int(round(W.t_of(Lm) / DT))) for (a_, b_, Lm) in meets]
    clip['stages'], clip['act'] = stage_sets(n, meets_k, 32)
    set_vis(E, clip)
    t_bl = W.t_of(P['L_body_run'])
    m = k_r - k_hold
    gap = (k_fl - k_j_run) if strike == 'R' else ((k_fl - k_j_run + nr) % nr - nr if (k_fl - k_j_run) % nr > nr // 2 else (k_fl - k_j_run) % nr)

    def ta(k):                                   # A_Run time: reaches k_j_run at k_r
        return k_j_run + (k - k_r)

    def ta_c(k):                                 # never before the flight start (the target legs are A_Run's flight legs)
        return max(ta(k), k_j_run + gap) if gap <= 0 else ta(k)
    legs_g = [C.gi[b_ + '_' + s_] for b_ in LEGS for s_ in 'LR']
    for k in range(n):
        t = k * DT
        if k >= k_r:
            Gt, Gq = E.run_pose(ta(k)); Pt, Pq, Ps = E.Prob; L = 11.0
        else:
            L = W(t)
            Gl, Ql, Pt, Pq, Ps = E.lab_pose(L)
            Gr, Qr = E.run_pose(ta_c(k))
            Gt = Gl.copy(); Gq = Ql.copy()
            wb = smoother((t - t_bl) / max(t_r - t_bl, 1e-6))
            for g in C.gnames:
                gi = C.gi[g]
                if g == 'WORLD' or gi in legs_g:
                    continue
                Gq[gi] = slerp(Ql[gi], Qr[gi], wb); Gt[gi] = Gl[gi] + wb * (Gr[gi] - Gl[gi])
        Gq = E.strip_spin(Gq.copy())
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq; clip['Pt'][k] = Pt; clip['Pq'][k] = Pq; clip['Ps'][k] = Ps; clip['L'][k] = L
        clip['root'][k] = [0, -v * t, 0]
    # ---------------------------------------------------------------- vertical profile: car -> A_Run's junction (z, vz)
    def run_cen(t_a, t_clip):
        Gt, Gq = E.run_pose(t_a)
        c = E.centroid(Gt, Gq, *E.Prob, C.pidx_stage[43]) * H
        return c + np.array([0, -v * t_clip, 0])
    c_car = E.car['c_car']
    t_s = (k_lo - k_hold) * DT; T_fq = (k_r - k_lo) * DT
    v_lo = vz_j + G * T_fq; z_lo = z_j - vz_j * T_fq - 0.5 * G * T_fq * T_fq
    # support: a(u) = -g u^2 + u (1-u)(c0 + c1 u): a(0) = 0 (car at rest on its tyres), a(1) = -g (support ends at lift-off)
    A_ = np.array([[1 / 6, 1 / 12], [1 / 12, 1 / 30]])
    c0, c1 = np.linalg.solve(A_, [v_lo / t_s + G / 3, (z_lo - c_car) / (t_s * t_s) + G / 12])
    z = np.zeros(m + 1); vz = np.zeros(m + 1); a = np.zeros(m + 1)
    for i_ in range(m + 1):
        t_ = i_ * DT
        if t_ <= t_s + 1e-12:
            u = t_ / t_s
            a[i_] = -G * u * u + u * (1 - u) * (c0 + c1 * u)
            # closed-form integrals of the polynomial
            I1 = -G * u ** 3 / 3 + c0 * (u ** 2 / 2 - u ** 3 / 3) + c1 * (u ** 3 / 3 - u ** 4 / 4)
            I2 = -G * u ** 4 / 12 + c0 * (u ** 3 / 6 - u ** 4 / 12) + c1 * (u ** 4 / 12 - u ** 5 / 20)
            vz[i_] = t_s * I1; z[i_] = c_car + t_s * t_s * I2
        else:
            tf = t_ - t_s
            a[i_] = -G; vz[i_] = v_lo - G * tf; z[i_] = z_lo + v_lo * tf - 0.5 * G * tf * tf
    res = float(abs(z[-1] - z_j) + abs(vz[-1] - vz_j) * DT)
    c_j = run_cen(k_j_run, t_r)
    v_j = (run_cen(k_j_run + 0.5, t_r + 0.5 * DT) - run_cen(k_j_run - 0.5, t_r - 0.5 * DT)) / DT
    off_j = c_j[:2] - np.array([0, -v * t_r]); doff_j = v_j[:2] - np.array([0, -v])
    tgt = np.zeros((n, 3))
    for k in range(k_r + 1):
        t = k * DT
        if k <= k_hold:
            tgt[k] = [0, -v * t, c_car]
        else:
            i = k - k_hold; u = i / m
            off = hermite(np.zeros(2), np.zeros(2), off_j, doff_j * (m * DT), u)
            tgt[k] = [off[0], -v * t + off[1], z[i]]

    def place_all(steps):
        """D46: bridged anchored at the CAR end; the robot-end offset -sum(steps) spread over the rise"""
        tot = np.sum(steps, axis=0) if steps else np.zeros(3)
        cb, _ = bridged_rel(E, clip, meets_k, anchor='first')
        for k in range(k_r):
            ramp = smoothstep(k / k_r)
            place_torso(E, clip, k, tgt[k] - ramp * tot * H, cb[k])
    cb, steps = bridged_rel(E, clip, meets_k, anchor='first')
    place_all(steps)
    # ---------------------------------------------------------------- legs: support IK (rear tyres on the road) to lift-off
    Q0 = {gi: clip['Gq'][:, gi].copy() for gi in legs_g}
    sup_def = [0.0]
    for it in range(3):
        for gi in legs_g:
            clip['Gq'][:k_lo + 1, gi] = Q0[gi][:k_lo + 1]
        sup_def = [0.0]
        dref = {'L': 0.0, 'R': 0.0}
        for k in range(k_hold, k_lo + 1):
            for s in 'LR':
                gT, gS, gW = C.gi['THIGH_' + s], C.gi['SHIN_' + s], C.gi['RWHEEL_' + s]
                ids = [j for j in np.where(clip['vis'][k])[0] if C.pg[j] in (gW, gS, C.gi['FOOT_' + s], gT)]
                if not ids:
                    continue
                dfc = 0.0
                for rep in range(4):         # the lowest point of the whole leg may change after each solve
                    R, p, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], ids)
                    V = np.concatenate([vv for j, vv in zip(ids, mc.verts_of(C, Rw, pw, ids)) if C.pg[j] != gT])
                    lowp = V[np.argmin(V[:, 2])]
                    zw = lowp[2] * H + clip['root'][k, 2]
                    if rep > 0 and abs(zw) < 0.003:
                        break
                    oE = R[gS].T @ (lowp - p[gS])
                    # rolling contact: the tyre may move along the road under the hip; the target is the road point nearest
                    # the current contact that the straight leg can reach
                    hip = p[E.iT] + R[E.iT] @ clip['Gt'][k, gT]
                    reach = 0.985 * (np.linalg.norm(clip['Gt'][k, gS]) + np.linalg.norm(oE))
                    hz = hip[2] + clip['root'][k, 2] / H
                    dh = lowp[:2] - hip[:2]
                    rh = math.sqrt(max(reach * reach - hz * hz, 0.0))
                    if np.linalg.norm(dh) > rh:
                        dh = dh * (rh / max(np.linalg.norm(dh), 1e-9))
                    target = np.array([hip[0] + dh[0], hip[1] + dh[1], -clip['root'][k, 2] / H])
                    Rth, Rsh, dd, dfc = mc.ik_leg(R[E.iT], p[E.iT], clip['Gt'][k, gT], clip['Gt'][k, gS], oE,
                                                  mc.m_from_q(clip['Gq'][k, gT]), mc.m_from_q(clip['Gq'][k, gS]), target, 0.0)
                    clip['Gq'][k, gT] = qm(Rth); clip['Gq'][k, gS] = qm(Rsh)
                sup_def.append(float(dfc * H))
        # flight legs: from the lift-off pose to A_Run's legs at the junction; the knee folds up on the way (a swing, never
        # through the road): an extra knee / hip flexion bump sin(pi u), raised until every leg vertex clears the road
        for k in range(k_lo + 1, k_r):
            u = (k - k_lo) / (k_r - k_lo); w = smoother(u)
            Gr, Qr = E.run_pose(ta_c(k))
            for gi in legs_g:
                clip['Gq'][k, gi] = slerp(clip['Gq'][k_lo, gi], Qr[gi], w)
                clip['Gt'][k, gi] = clip['Gt'][k_lo, gi] + w * (Gr[gi] - clip['Gt'][k_lo, gi])
        for k in range(k_lo + 1, k_r):
            u = (k - k_lo) / (k_r - k_lo)
            for s in 'LR':
                gT, gS = C.gi['THIGH_' + s], C.gi['SHIN_' + s]
                ids = [j for j in np.where(clip['vis'][k])[0] if C.gnames[C.pg[j]] in ('SHIN_' + s, 'FOOT_' + s, 'RWHEEL_' + s, 'THIGH_' + s)]
                q0T, q0S = clip['Gq'][k, gT].copy(), clip['Gq'][k, gS].copy()
                for bump in np.radians([0, 15, 30, 45, 60, 75, 90]):
                    b = bump * math.sin(math.pi * u)
                    clip['Gq'][k, gS] = mc.q_mul(q0S, qm(Rx(b))); clip['Gq'][k, gT] = mc.q_mul(q0T, qm(Rx(-0.4 * b)))
                    if not ids:
                        break
                    _, _, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], ids)
                    zl = min(float(vv[:, 2].min()) for vv in mc.verts_of(C, Rw, pw, ids, 3)) * H + clip['root'][k, 2]
                    if zl >= 0.03:
                        break
        cb, steps = bridged_rel(E, clip, meets_k, anchor='first')
        place_all(steps)
    # smooth the solved legs in time (the contact point hops between parts; a 7-key Gaussian removes the flips)
    ker = np.exp(-0.5 * (np.arange(-6, 7) / 2.5) ** 2); ker /= ker.sum()
    for gi in legs_g:
        Q = clip['Gq'][:, gi].copy()
        for k in range(1, n):
            if np.dot(Q[k], Q[k - 1]) < 0:
                Q[k] *= -1
        Qs = Q.copy()
        for k in range(k_hold + 1, k_r):
            acc = np.zeros(4)
            for o_, w_ in zip(range(-6, 7), ker):
                acc += w_ * Q[min(max(k + o_, k_hold), k_r)]
            Qs[k] = acc / np.linalg.norm(acc)
        clip['Gq'][:, gi] = Qs
    cb, steps = bridged_rel(E, clip, meets_k, anchor='first')
    place_all(steps)
    cb, steps = bridged_rel(E, clip, meets_k, anchor='first')
    clip['bridged'] = cb * H + clip['root']; clip['target'] = tgt; clip['meets_k'] = meets_k
    clip['info'] = dict(params=P, strike=strike, k_hold=k_hold, k_r=k_r, k_lo=k_lo, k_j_run=int(k_j_run % nr), t_us=t_us,
                        t_r=t_r, k_strike=k_r + ((td_a - k_j_run) % nr), t_strike=(k_r + ((td_a - k_j_run) % nr)) * DT,
                        profile_res=res, a_max_g=float(a.max() / G), a_min_g=float(a.min() / G), z_j=float(c_j[2]), vz_j=float(v_j[2]),
                        z_lo=float(z_lo), v_lo=float(v_lo), t_support=t_s, t_flight=T_fq,
                        meets_k=meets_k, support_deficit_cm_max=round(max(sup_def) * 100, 2),
                        swap_steps_cm=[(s_ * H * 100).round(2).tolist() for s_ in steps], warp=dict(need_keys=W.need_keys, keys=(t_r - t_us) / DT))
    return clip


def search_unfold(E, strike='R', z_list=(1.7, 1.6, 1.5, 1.4), ts_list=(0.40, 0.45, 0.50, 0.55, 0.60), **kw):
    """the quickest unfold (shortest total) whose support law stays in [-g, a_up], whose rise is supported (lower-leg IK
    deficit <= 1 cm) and whose parts stay above the road (>= -1 cm)"""
    P = dict(UNFOLD_DEFAULT); P.update(kw)
    cands = []
    for zl in z_list:
        for ts in ts_list:
            cands.append((zl, ts))
    tried = []; best = None
    built = []
    for zl, ts in cands:
        c = build_unfold(E, strike, **dict(kw, z_lo=zl, t_s=ts))
        i = c['info']
        if i['a_max_g'] > P['a_up'] / G + 1e-6 or i['a_min_g'] < -1.0 - 1e-6:
            tried.append(dict(z_lo=zl, t_s=ts, a_max_g=round(i['a_max_g'], 2), a_min_g=round(i['a_min_g'], 2), ok=False)); continue
        gmin = min_ground(E, c, range(i['k_hold'], i['k_r'] + 1, 1))
        ok = i['support_deficit_cm_max'] <= 1.0 and gmin >= -0.01
        tried.append(dict(z_lo=zl, t_s=ts, T_u=round(i['t_r'] - i['t_us'], 3), deficit_cm=i['support_deficit_cm_max'],
                          ground_cm=round(gmin * 100, 1), a_max_g=round(i['a_max_g'], 2), ok=ok))
        score = (0 if ok else 1, i['t_r'] if ok else max(i['support_deficit_cm_max'], 0) + max(-gmin * 100, 0))
        if best is None or score < best[0]:
            best = (score, c)
    best[1]['info']['search'] = tried
    best[1]['info']['search_ok'] = best[0][0] == 0
    return best[1]


def min_ground(E, clip, keys):
    C = E.C; z = 9.0
    for k in keys:
        idx = np.where(clip['vis'][k])[0]
        _, _, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], idx)
        z = min(z, min(float(vv[:, 2].min()) for vv in mc.verts_of(C, Rw, pw, idx, 4)) * H + clip['root'][k, 2])
    return z


# ======================================================================================================================== run pieces
def build_run(E, k0, n, name='RUN'):
    C = E.C
    clip = new_clip(E, n, name)
    for i in range(n):
        Gt, Gq = E.run_pose(k0 + i)
        clip['Gt'][i] = Gt; clip['Gq'][i] = E.strip_spin(Gq); clip['Pt'][i], clip['Pq'][i], clip['Ps'][i] = E.Prob
        clip['root'][i] = [0, -E.v * i * DT, 0]; clip['stages'][i] = {43}; clip['act'][i] = 43; clip['L'][i] = np.nan
    set_vis(E, clip); clip['meets_k'] = []; clip['info'] = dict(k0=k0)
    return clip


def concat(pieces):
    """[(clip, label)] -> one timeline; each piece's root continued along -Y by one key of its own speed"""
    keys = ('root', 'Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis', 'L')
    out = {a: [] for a in keys}; markers = []; k = 0; y = 0.0; spin = []; dip = []
    for clip, label in pieces:
        r = clip['root'].copy(); r[:, 1] += y - r[0, 1]
        out['root'].append(r)
        for a in keys[1:]:
            out[a].append(clip[a])
        spin.append(clip.get('spin', np.zeros(clip['n']))); dip.append(clip.get('dip', np.zeros(clip['n'])))
        markers.append(dict(name=label, frame=k, n=clip['n']))
        k += clip['n']
        step = (r[-1, 1] - r[-2, 1]) if clip['n'] > 1 else 0.0
        y = r[-1, 1] + step
    tl = {a: np.concatenate(vv) for a, vv in out.items()}
    tl['spin'] = np.concatenate(spin); tl['dip'] = np.concatenate(dip)
    return tl, markers
