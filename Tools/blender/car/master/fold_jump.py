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
                     quick tug of legs AND arms (run -> tuck pose in T_tuck), legs never running / planted (fix10: the tuck
                     is HELD, then each limb makes one move: the legs into the chain's pose just before the 41>42 swap, the
                     arms straight into the car's; mid-stage limb plates the chain parks on the body ride with it, `carriers`);
                     fold_start
                     d_fs after toe-off; the chain's part motion on a lab time warp L(t) 11 -> 94 shaped by the measured step
                     demand (fast where the chain moves little); the limbs blend tuck -> chain by L_join; the car is complete
                     (L 94, every stage swap done, one 1/24 s overlap each) at switch_t = the clip end, >= margin before the
                     predicted touchdown (car level on its four tyres at z 0)
A_CarPose: L94 car, root on the ground, bridged centroid (0, 0, c_car), tyres at z 0.
A_UnfoldRun_R/_L: rolling car -> reversed chain (L 94 -> 11) -> robot, the body rising on its rear tyres (both legs on IK,
  rolling contact) with a_z in [-g, a_up], then a ballistic flight into A_Run's flight key, first foot strike = A_Run's,
  one A_Run cycle after.
fix11 (D53 / D55 / D56, p10_recheck): the legs tug into a deep tuck (thighs up, heels to the seat) within ~0.18 s of toe-off and
  stay tucked through the air (the feet never below the body's lowest point once it has pitched over, FEETUP), then ONE move per
  leg joint into the CAR's leg pose (the rear quarters) ending at the last swap: thigh first, the knee opening after it
  (knee_lag), each joint on a hinge-preserving path (hinge_slerp: the knee / elbow angle changes monotonically); the joint
  offsets are the chain's own (the hips move with the chain's body), so the mid stages' leg parts follow the tuck (only arm
  plates parked on the body ride with it). The arms tug, hold, move once into the chain's pose just after the last swap and
  the chain closes the doors from there over >= door_t (DOORS). Any chain dir (4 or 5 stages).
The landing PREVIEW (Blender only, never a clip): after switch_t the car falls on, lands level on all four tyres, the
suspension compresses fully (the underbody touches the road: info underbody_min_z_cm), sparks, rolls on at v.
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

F11_FAC = 2.0                         # D57: F11 limit = 2.0 x the jet fold clip's per-group steps (was 1.25)
FOLD_DEFAULT = dict(
    lead=19, n_s=23, dz_push=0.25, drop=3.2, heel_deg=52.0, heel_from=0.5,      # stride + push stance (0.192 s) + take-off
    d_fs=0.0, margin=0.17, beta=0.0, floor=0.0, swap_wait=3.0, boost=None,      # air: the chain from toe-off; fix10: the car whole
                                                                                 # ~0.17 s (4 frames) before touchdown
    T_tuck=0.2, T_tuck_arm=0.14, T_rel=0.14, T_b=0.3, tug_ramp=0.5,              # the tug (legs 0.2 s, arms / body 0.14 s)
    pre_tug=0.08, pre_tug_leg=0.08,                                              # free leg + arm drive from 0.08 s before toe-off
    # fix10 (p10_check: legs tucked, never running): the limbs no longer replay the chain's (reference's) leg / arm motion
    # through mid1 / mid2. Each limb tugs into a held TUCK (thighs up toward the chest, knees folded, feet under the hips,
    # arms folded in), holds it, then makes ONE monotone move (a single slerp per group) into the chain's pose at L_join_*
    # and follows the chain only from there (legs: lab 59 = the mid3 key, where the chain's legs already lie in the car
    # layout and barely move after; arms: lab 94 = the car itself)
    chain_legs='', chain_arms=False, knee_tuck_L=0.0, knee_tuck_R=0.0, L_knee_end=36.0, knee_hold='',
    knee_bump_L=0.0, knee_bump_R=0.0,
    hip_flex=75.0, knee_flex=165.0, foot_pt=50.0, arm_fwd=20.0, arm_add=10.0, elbow=95.0, L_join_leg=94.0, L_join_arm=94.0,
    T_move_leg=0.55, T_move_arm=0.40, hold_min=0.10, move_ramp=0.3,                                            # the one move tuck -> car layout (s)
    sweep_ref=0.0, carry=1, off_fix=None, off_start=None,
    # fix11 (D56: the legs stay tucked up for the WHOLE air phase, then fold into the car's rear quarters; the doors close
    # progressively): the legs tug into a deep tuck (heels to the seat: the feet stay up while the body pitches over), HOLD it
    # and make ONE move straight into the CAR's leg pose (L_join_leg 94), ending at the last swap (leg_end 'meet') or leg_end s
    # after toe-off; each leg group slerps its own LOCAL rotation (one hinge each: monotone knee); the limb joints keep the
    # chain's own joint offsets (limb_gt 'chain': the hips move with the chain's body); the mid stages' leg plates follow the
    # leg groups (carry_limbs 'arms': only arm plates parked on the body ride with it). The arms join the chain just after
    # the last swap (arm_join 'meet', L = last meet + 1) so the chain's own door close (forearm / hand, L 74 -> 94) plays on
    # the warp at the jet's step limits instead of in the last key
    leg_end='meet', limb_gt='chain', leg_slerp='local', arm_slerp='local', carry_limbs='arms', arm_join='meet', door_t=0.15, knee_lag=0.35,
    # fix6B round 6 (judge6: the 41>34 swap pops and the stage-34 legs hang under the designed tuck): with chain_legs (e.g. 'LR')
    # and chain_tuck_L > 0, the legs follow the chain on their OWN lab time Lleg(t): P10's quick tug (T_tuck after toe-off) goes
    # straight into the chain's tucked mid1 key leg pose (lab chain_tuck_L, the chain's W_key), holds it chain_tuck_hold s, then
    # catches the warp up (Lleg <= W, monotone) by lab chain_catch_L, before the 41>34 meeting, so every swap sees the chain's legs
    chain_tuck_L=0.0, chain_tuck_hold=0.10, chain_catch_L=31.0, leg_pre=4.0,
    # D57 (lead decision 22, JC P61 "it should happen really fast" / "like a Lamborghini falling from about 10 feet"): the tug +
    # fold finish fold_T s after take-off (around the apex); the clip ends there (switch_t: the car is complete, level) and the
    # complete car falls the rest of the airtime (~0.6-0.7 s) in the Drive state and lands with sparks. fold_T 0 = the pre-D57
    # timing (the clip ends `margin` before touchdown). The limb windows are squeezed into the fold (arm_fit: the arms' one
    # move ends when the chain reaches their join, so the doors close on the warp before switch_t)
    fold_T=0.65, arm_fit=1,
    # D57: floors on the 2nd / 3rd chain meeting (s after take-off; 0 = none): with leg_end premeet the legs' one move into
    # the chain's tucked pose has to fit between the held tuck and the 41>34 meeting
    meet2_T=0.39, meet3_T=0.0)
# D57 timing (fix6B, P10 2026-11-29): a quicker tug (legs 0.13 s, arms 0.12 s), the whole robot held tucked 0.09 s, the arms'
# one move on a sharper ramp, the doors closing over the last 0.10 s, the thigh leading the knee by 0.2 of the move
FOLD_DEFAULT.update(T_tuck=0.13, T_tuck_arm=0.12, hold_min=0.09, move_ramp=0.2, door_t=0.10, knee_lag=0.2)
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


LIMB_CHILD = {'THIGH': 'SHIN', 'SHIN': 'FOOT', 'UPPERARM': 'FOREARM', 'FOREARM': 'HAND'}


def swing_twist_slerp(E, g, q0, q1, u):
    """fix11: a limb group's local rotation q0 -> q1 as swing (its bone direction, along one great circle) and twist (about
    the bone) slerped separately: the bone swings in ONE plane (the knee / elbow opens without overshooting and turning back,
    even where the car's leg layout twists the limb about its own bone). Groups without a child bone: plain slerp."""
    b = bname(g); ch = LIMB_CHILD.get(b)
    if ch is None:
        return slerp(q0, q1, u)
    if '_bone' not in E.__dict__:
        E._bone = {}
    if g not in E._bone:
        v = E.lab_pose(11.0)[0][E.C.gi[ch + g[len(b):]]]; E._bone[g] = v / np.linalg.norm(v)
    a = E._bone[g]
    def split(q):
        p = float(np.dot(q[1:], a)); tw = np.concatenate([[q[0]], p * a]); n_ = np.linalg.norm(tw)
        tw = tw / n_ if n_ > 1e-12 else np.array([1.0, 0, 0, 0])
        return mc.q_mul(q, mc.q_conj(tw)), tw
    s0, t0 = split(q0); s1, t1 = split(q1)
    return mc.q_mul(slerp(s0, s1, u), slerp(t0, t1, u))


LIMB_PARENT = {'SHIN': 'THIGH', 'FOREARM': 'UPPERARM'}


def _rest_dir(E, g):
    if '_bone' not in E.__dict__:
        E._bone = {}
    if g not in E._bone:
        b = bname(g); ch = LIMB_CHILD.get(b)
        v = E.lab_pose(11.0)[0][E.C.gi[ch + g[len(b):]]]; E._bone[g] = v / np.linalg.norm(v)
    return E._bone[g]


def hinge_slerp(E, g, q0, q1, u):
    """fix11: the knee / elbow (a group whose parent is a limb bone): its bone direction in the parent's frame moves on the
    sphere around the parent's bone with the joint angle (polar) and the azimuth each interpolated linearly, the twist about
    its own bone slerped: the joint angle changes MONOTONICALLY from q0's to q1's whatever twist the car layout has.
    Other groups: swing_twist_slerp."""
    b = bname(g); par = LIMB_PARENT.get(b)
    if par is None:
        return swing_twist_slerp(E, g, q0, q1, u)
    a = _rest_dir(E, g); pb = _rest_dir(E, par + g[len(b):])
    d0 = mc.m_from_q(q0) @ a; d1 = mc.m_from_q(q1) @ a
    th0 = math.acos(np.clip(d0 @ pb, -1, 1)); th1 = math.acos(np.clip(d1 @ pb, -1, 1))
    e1 = d0 - (d0 @ pb) * pb
    if np.linalg.norm(e1) < 1e-6:
        e1 = d1 - (d1 @ pb) * pb
    if np.linalg.norm(e1) < 1e-6:
        return swing_twist_slerp(E, g, q0, q1, u)
    e1 = e1 / np.linalg.norm(e1); e2 = np.cross(pb, e1)
    ph0 = math.atan2(d0 @ e2, d0 @ e1); ph1 = math.atan2(d1 @ e2, d1 @ e1)
    dph = (ph1 - ph0 + math.pi) % (2 * math.pi) - math.pi
    th = th0 + u * (th1 - th0); ph = ph0 + u * dph
    d = math.cos(th) * pb + math.sin(th) * (math.cos(ph) * e1 + math.sin(ph) * e2)
    def split(q):
        p = float(np.dot(q[1:], a)); tw = np.concatenate([[q[0]], p * a]); n_ = np.linalg.norm(tw)
        return tw / n_ if n_ > 1e-12 else np.array([1.0, 0, 0, 0])
    t = slerp(split(q0), split(q1), u)
    return mc.q_mul(qm(mc.rot_between(a, d)), t)


def hermite(p0, m0, p1, m1, u):
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u; h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
    return h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1


# ======================================================================================================================== Env
class Env:
    def __init__(self, chain_npz, jet_json, f11_fac=None):
        # D57 (lead decision 22): F11's step allowance = F11_FAC x the jet fold clip's per-group steps (2.0 for the fast fold;
        # 1.25 before D57)
        self.f11_fac = float(F11_FAC if f11_fac is None else f11_fac)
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
            self.lim_rot[g] = self.f11_fac * r; self.lim_vert[g] = self.f11_fac * vv * s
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

    def __init__(self, E, t0, t1, L0, L1, beta=0.5, floor=0.6, joins=(59.0, 52.0), boost=None, first_meet_t=None, tail=None):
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
        # meeting time floors: [(lab L, t)] = L reaches the meeting no earlier than t (w is time-proportional with beta 0).
        # first_meet_t (float): the first swap's overlap may start only after the tug (every limb at the chain's relation);
        # D57 adds later floors (meet_ts), e.g. the 41>34 meeting after the legs' one move into the chain's tucked pose
        floors = []
        if first_meet_t is not None and L0 < L1:
            if np.ndim(first_meet_t) == 0:
                floors = [(min(Lmt for (_, _, Lmt) in E.C.MEET), float(first_meet_t))]
            else:
                floors = sorted((float(a), float(b)) for (a, b) in first_meet_t)
        for _ in range(4 if floors else 1):
            for (Lf, tf) in floors:
                f = (tf - t0) / (t1 - t0)
                before = Lm <= Lf; c = float(w[before].sum()); rest = float(w[~before].sum())
                if 0 < f < 1 and c > 0 and c / (c + rest) < f:
                    w[before] *= f * rest / (c * (1 - f))
            if tail is not None and L0 < L1 and tail[1] > 0:
                # fix11 (doors close progressively): the lab span from tail[0] to L1 (the chain's own door close after the arms
                # join it) takes at least tail[1] s of the warp
                f = tail[1] / (t1 - t0); aft = Lm > tail[0]; c = float(w[aft].sum()); rest = float(w[~aft].sum())
                if 0 < f < 1 and c > 0 and c / (c + rest) < f:
                    w[aft] *= f * rest / (c * (1 - f))
                elif c <= 0 and aft.any():
                    w[aft] = f * rest / (1 - f) / aft.sum()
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
        # round 8b (recheck7_b minor 6, 'from behind the forearm door blades flare out sideways'): fa_roll (deg) rolls the
        # forearm about its own long axis (rest: down, local Z) in the tuck, so the blade turns flat against the upper arm
        FA = Rx(-math.radians(P['elbow']))
        if P.get('fa_roll'):
            a_ = sg * math.radians(float(P['fa_roll'])); ca, sa = math.cos(a_), math.sin(a_)
            FA = FA @ np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]])
        q['FOREARM_' + s] = qm(FA)
        q['HAND_' + s] = np.array([1.0, 0, 0, 0])
    return q


# ======================================================================================================================== carriers
LIMB_CHAINS = {'LEG_L': (('THIGH_L', 'SHIN_L', 'FOOT_L', 'RWHEEL_L'), 'THIGH_L'), 'LEG_R': (('THIGH_R', 'SHIN_R', 'FOOT_R', 'RWHEEL_R'), 'THIGH_R'),
               'ARM_L': (('UPPERARM_L', 'FOREARM_L', 'HAND_L'), 'UPPERARM_L'), 'ARM_R': (('UPPERARM_R', 'FOREARM_R', 'HAND_R'), 'UPPERARM_R')}


def carriers(E, stages=None, which='all'):
    """fix10: mid-stage limb plates that the chain parks ON the body. Per stage, at the stage's own key pose: the parts of each
    limb chain split into limb-internal connected clusters; a cluster that holds no part of the limb's root group (thigh /
    upper arm) and touches a non-limb part is carried by that part's group (it keeps the chain's relation to it), so a limb
    re-posed into the tuck does not tear it off the body (COMP). Returns {stage: {part: carrier group index}} + a report."""
    import clip_rules_car as cr
    cache = E.__dict__.setdefault('_carriers', {})
    if which in cache:
        return cache[which]
    C = E.C; out = {}; rep = []
    stages = C.mids if stages is None else stages            # every mid stage the chain has (fix11: 4- or 5-stage chains)
    chains = {nm: v for nm, v in LIMB_CHAINS.items() if which == 'all' or (which == 'arms' and nm.startswith('ARM'))
              or (which == 'legs' and nm.startswith('LEG'))}
    for s in stages:
        Gt, Gq, Pt, Pq, Ps = E.lab_pose(C.TK[s]); Gq = E.strip_spin(Gq)
        R, p = mc.group_world(C, Gt, Gq); idx = C.pidx_stage[s]
        Rw, pw = mc.part_world(C, R, p, Pt, Pq, Ps, idx)
        X = {}
        for j, v in zip(idx, mc.verts_of(C, Rw, pw, idx)):
            X[int(j)] = (v * H)[::max(1, len(v) // cr.NPP)]
        gn = lambda j: C.gnames[C.pg[j]]
        out[s] = {}
        for nm, (groups, root) in chains.items():
            lim = [j for j in X if gn(j) in groups]
            if not lim:
                continue
            others = [j for j in X if gn(j) not in groups]
            for cpt in cr.components({j: X[j] for j in lim}):
                if any(gn(j) == root for j in cpt):
                    continue
                A = np.concatenate([X[j] for j in cpt]); cnt = {}
                for j2 in others:
                    if cr.touching(A, X[j2], cr.LINK):
                        cnt[C.pg[j2]] = cnt.get(C.pg[j2], 0) + len(X[j2])
                if cnt:
                    cg = max(cnt, key=cnt.get)
                    for j in cpt:
                        out[s][j] = int(cg)
                    rep.append(dict(stage=s, limb=nm, parts=[C.pnames[j] for j in cpt], carrier=C.gnames[cg]))
    if ORPHANS and which != 'none':
        # round 7 (recheck7 major 3, the black slab at the lower left, fold k84-91): the reverse case. A cluster of BODY parts
        # (non-limb groups) that the chain hangs on a re-posed limb only (mid1 SHOULDER_L + FWHEEL_L C1_000 / C1_015 on the
        # upper arm C1_026 around the 41>34 meeting) is torn off when P10 tucks that limb (COMP 7.1 cm). Judged at the stage's
        # key and at each of its meetings: a non-main component of the stage's body parts that touches no other body part but
        # touches a limb part rides with that limb group (it keeps the chain's relation to it; a no-op where the limb follows
        # the chain). Judged at the stage's OUTGOING meeting only (the stage past its own meeting is where the chain hangs it
        # on the limb) and carried from that meeting - 1.5 lab frames on, eased in over one lab frame (ORPH_WIN[s][j])
        limbg = {g for nm, (groups, root) in chains.items() for g in groups}
        win = E.__dict__.setdefault('_orph_win', {})
        for s in stages:
            Lss = [Lm for (a, b, Lm) in C.MEET if s == a]
            for Ls_ in Lss:
                Gt, Gq, Pt, Pq, Ps = E.lab_pose(Ls_); Gq = E.strip_spin(Gq)
                R, p = mc.group_world(C, Gt, Gq); idx = C.pidx_stage[s]
                Rw, pw = mc.part_world(C, R, p, Pt, Pq, Ps, idx)
                X = {int(j): (v * H)[::max(1, len(v) // cr.NPP)] for j, v in zip(idx, mc.verts_of(C, Rw, pw, idx))}
                gn = lambda j: C.gnames[C.pg[j]]
                body = [j for j in X if gn(j) not in limbg and not gn(j).startswith(('THIGH', 'SHIN', 'FOOT', 'RWHEEL', 'UPPERARM', 'FOREARM', 'HAND'))]
                lim = [j for j in X if gn(j) in limbg]
                comps = cr.components({j: X[j] for j in body})
                for cpt in comps[1:]:
                    if any(j in out[s] for j in cpt) or sum(len(X[j]) for j in cpt) > 0.2 * sum(len(X[j]) for j in body):
                        continue
                    A = np.concatenate([X[j] for j in cpt]); cnt = {}
                    for j2 in lim:
                        if cr.touching(A, X[j2], cr.LINK):
                            cnt[C.pg[j2]] = cnt.get(C.pg[j2], 0) + len(X[j2])
                    if cnt:
                        cg = max(cnt, key=cnt.get)
                        for j in cpt:
                            out[s][j] = int(cg); win.setdefault(s, {})[j] = (Ls_ - 1.5, Ls_ - 0.5)
                        rep.append(dict(stage=s, limb='orphan@L%.2f' % Ls_, parts=[C.pnames[j] for j in cpt], carrier=C.gnames[cg],
                                        ease_L=[Ls_ - 1.5, Ls_ - 0.5]))
    cache[which] = (out, rep)
    return cache[which]


ORPHANS = True      # round 7: body clusters the chain hangs on a limb only ride with that limb (carriers)


def apply_carriers(E, clip, k0, which='all'):
    """re-express the carried parts' locals (keys >= k0) so each keeps the chain's relation to its carrier group"""
    if which == 'none':
        return
    C = E.C; car, _ = carriers(E, which=which); win = E.__dict__.get('_orph_win', {})
    for k in range(k0, clip['n']):
        L = clip['L'][k]
        if np.isnan(L):
            continue
        Gt, Gq, Pt, Pq, Ps = E.lab_pose(float(L)); Gq = E.strip_spin(Gq)
        Rc, pc = mc.group_world(C, Gt, Gq); Rk, pk = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
        for s in clip['stages'][k]:
            for j, cg in car.get(s, {}).items():
                own = C.pg[j]
                wj = win.get(s, {}).get(j)
                ww = 1.0 if wj is None else smoothstep((float(L) - wj[0]) / (wj[1] - wj[0]))
                if ww <= 0.0:
                    continue
                Rpj = mc.m_from_q(Pq[j]) * Ps[j][None, :]
                Rw = Rc[own] @ Rpj; pw = pc[own] + Rc[own] @ Pt[j]
                Rrel = Rc[cg].T @ Rw; prel = Rc[cg].T @ (pw - pc[cg])
                Rw2 = Rk[cg] @ Rrel; pw2 = pk[cg] + Rk[cg] @ prel
                A = Rk[own].T @ Rw2
                q = mc.q_from_m(A / Ps[j][None, :])
                t_ = Rk[own].T @ (pw2 - pk[own])
                if ww < 1.0:            # round 7 orphans: eased in from the clip's own local
                    q = slerp(clip['Pq'][k, j], q, ww); t_ = (1 - ww) * clip['Pt'][k, j] + ww * t_
                if k > 0 and np.dot(q, clip['Pq'][k - 1, j]) < 0:
                    q = -q
                clip['Pq'][k, j] = q; clip['Pt'][k, j] = t_
                clip['Ps'][k, j] = Ps[j]


# ======================================================================================================================== fold
def build_fold(E, side='L', **kw):
    P = dict(FOLD_DEFAULT); P.update(kw)
    if P.get('off_fix') is None:
        # fix10 (D46, p10_check medium): the robot-end offset (the sum of the later swap steps, car-end anchor) is spread over
        # the A_Run LEAD-IN (bookkeeping on A_Run-verbatim keys), so the push stance and the air are designed on the body's
        # own motion: stored = visible + offset (constant) from the push foot's touchdown on. The offset comes from a probe
        # build, iterated until the built steps match it (< 0.5 cm)
        off = np.asarray(P.get('off_start') if P.get('off_start') is not None else np.zeros(3), float)
        for _ in range(8):
            c = build_fold(E, side, **dict(kw, off_fix=tuple(off)))
            new = np.asarray(c['info']['steps_sum_m'])
            if np.linalg.norm(new - off) < 0.0001:      # 0.1 mm: no step at toe-off in the stored track
                break
            off = new
        c['info']['off_iter'] = round(float(np.linalg.norm(new - off) * 100), 3)
        return c
    off_m = np.asarray(P['off_fix'], float)
    if P.get('arm_join') == 'meet' and E.C.MEET:
        P['L_join_arm'] = min(max(Lm for (_, _, Lm) in E.C.MEET) + 1.0, 94.0)
    elif str(P.get('arm_join', '')).startswith('meet') and E.C.MEET:
        # round 8 (recheck7_b major 3b, 'a black door blade hangs below the right side' k98-104 = mid3's FOREARM door blades on
        # P10's tucked arm through stage 34; and 3a, mid1's front-wheel cluster C1_000 / C1_015 jumping onto P10's arm at the
        # 41>34 meeting): arm_join 'meet<i>' joins the arms to the chain at the i-th meeting (1-based; 'meet2' = 41>34 on a
        # 4-stage chain) + arm_join_off lab frames, so stage 34's door blades ride the chain's own arms / doors
        i_ = int(str(P['arm_join'])[4:]) - 1
        srt_ = sorted(Lm for (_, _, Lm) in E.C.MEET)
        P['L_join_arm'] = min(srt_[min(i_, len(srt_) - 1)] + float(P.get('arm_join_off', 0.0)), 94.0)
    if P['L_join_leg'] < 0:
        # fix10 (superseded by fix11's L_join_leg 94): the legs leave their held tuck for the chain's own leg pose just before the 41>42 swap's overlap
        # (the chain parks mid2's lower-leg plates on the body / hood, apart from the thighs: a tucked leg there would pop
        # them at the swap or tear them off the body; until the chain refits mid2 / mid3 legs from a tucked pose)
        P['L_join_leg'] = min(Lm for (a_, b_, Lm) in E.C.MEET if (a_, b_) == (41, 42)) + P['L_join_leg'] + 1.0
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
    z_td_v = z_td; z_td = z_td + off_m[2]          # stored (car-end anchored) = visible + offset from the touchdown on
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
    if P.get('fold_T'):
        # D57: the fold (tug + chain) is complete fold_T after take-off; the car falls the rest of the airtime
        t_end = min(t_to + float(P['fold_T']), t_land - 2.0 / 24)
    k_end = int(math.floor(t_end / DT + 1e-9)); t_end = k_end * DT
    t_m1 = t_to + max(P['T_tuck'], P['T_tuck_arm'], P['T_rel']) + P['swap_wait'] * DT
    mts = [(min(Lmt for (_, _, Lmt) in C.MEET), t_m1)]
    srt = sorted(Lmt for (_, _, Lmt) in C.MEET)
    # fix9D: on a 3-stage chain (43 > 34 > 32) meet2_T floors the meeting INTO stage 34 (the first), meet3_T the last
    _mi = ((0, 'meet2_T'), (1, 'meet3_T')) if len(srt) == 2 else ((1, 'meet2_T'), (2, 'meet3_T'))
    if P.get('vf1_L'):
        # fix9D (strategy D): the 3-stage chain's robot follows round 8's rig path (43>41 + 41>34 as whole-rig keys); its warp
        # keeps round 8's pace there with VIRTUAL floors at the old meeting labs: vf1_L (old 43>41) no earlier than the tug's
        # end (t_m1), vf2_L (old 41>34) no earlier than meet2_T after take-off; the real meetings follow on their own
        mts = [(float(P['vf1_L']), t_m1)] + ([(float(P['vf2_L']), t_to + float(P['meet2_T']))] if P.get('vf2_L') else [])
        _mi = ((2, 'meet3_T'),) if len(srt) > 2 else ()
    for i_, nm_ in _mi:                                            # D57: later meeting floors (s after take-off)
        if P.get(nm_) and len(srt) > i_:
            mts.append((srt[i_], t_to + float(P[nm_])))
    W = Warp(E, t_fs, t_end, 11.0, 94.0, P['beta'], P['floor'], (11.0 if P['chain_legs'] == 'LR' else P['L_join_leg'], 11.0 if P['chain_arms'] else P['L_join_arm']), P['boost'],
             mts,
             tail=(P['L_join_arm'], P.get('door_t', 0.0)) if not P['chain_arms'] and P['L_join_arm'] < 94.0 else None)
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
    Ltk = float(P.get('chain_tuck_L') or 0.0)
    Lleg = None
    if Ltk > 0:
        t_h0 = t_to + P['T_tuck'] + float(P['chain_tuck_hold'])                    # the held chain tuck ends
        t_c1 = max(W.t_of(float(P['chain_catch_L'])), t_h0 + 4 * DT)               # the legs are back on the warp

        def Lleg(t):
            Lw = W(t)
            if t <= t_h0:
                return Ltk
            if t >= t_c1:
                return max(Lw, Ltk)
            # Ltk + ease(x) (W - Ltk): monotone (W rises, the ease rises), equal to W from t_c1 on
            return Ltk + smoothstep((t - t_h0) / (t_c1 - t_h0)) * max(Lw - Ltk, 0.0)
    # limb windows (s): tug start / tuck reached / one move start / end
    LW = {}
    for nm in ('leg', 'arm'):
        leg_ = nm == 'leg'
        Tt = P['T_tuck'] if leg_ else P['T_tuck_arm']; Tm = P['T_move_leg'] if leg_ else P['T_move_arm']
        tj_ = t_jl if leg_ else t_ja
        if leg_ and P.get('leg_end') == 'meet' and meets_k:
            tj_ = (max(km for (_, _, km) in meets_k) + 2) * DT          # the legs are in the car layout when the car stage shows
        elif leg_ and P.get('leg_end') == 'premeet' and len(meets_k) >= 2:
            # fix6B round 6: the one move (designed tuck -> the chain's legs) ends leg_pre keys before the meeting into the stage
            # after mid1 (41>34 on a 4-stage chain), so that stage shows its legs on the chain's own (tucked, refit) pose and the
            # legs follow the chain from there; the move is squeezed into the time left after the held tuck
            # fix9D (strategy D, 3 stages 43 > 34 > 32): the meeting INTO stage 34 (the first one on a 3-stage chain)
            km2 = sorted(km for (_, _, km) in meets_k)[1 if len(meets_k) >= 3 else 0]
            if P.get('vf2_L') and not P.get('leg_real_meet'):   # fix9D: the old 41>34 meeting lab (round 8's leg timing)
                km2 = int(round(W.t_of(float(P['vf2_L'])) / DT))
            # fold9 (round-9 finisher, FEETUP on D): leg_real_meet 1 = the legs' one move (held tuck -> the chain's pose at
            # L_join_leg) ends leg_pre keys before the REAL meeting into stage 34, so the robot's long legs never ride the
            # chain's mid1 -> mid3 leg path (round 8's, made for mid1's short legs: they hung under the pitching body)
            tj_ = (km2 - float(P.get('leg_pre', 4))) * DT
            Tm = max(tj_ - (t_to + Tt + P['hold_min']), 6 * DT)
        elif leg_ and P.get('leg_end') not in (None, '', 'join'):
            tj_ = t_to + float(P['leg_end'])
        if not leg_ and str(P.get('arm_end', '')).startswith('meet') and meets_k:
            # round 8 (recheck7_b major 3b: mid3's FOREARM door blades hung below the right side while stage 34 showed, on
            # the arms' one move into the chain's L_join_arm pose that ran through the whole of stage 34): the arms' one move
            # ENDS at the i-th meeting ('meet2' = 41>34) + arm_end_off keys and the arms then HOLD the chain's L_join_arm pose
            # (the doors where the car's doors go) until the chain reaches it, so stage 34 shows its door blades on the body
            km_i = sorted(km for (_, _, km) in meets_k)[min(int(str(P['arm_end'])[4:]) - 1, len(meets_k) - 1)]
            tj_ = (km_i + float(P.get('arm_end_off', 0.0))) * DT
        Th = Tt
        if not leg_ and P.get('fold_T') and P.get('arm_fit'):
            # D57: the arms hold the tuck together with the legs (the whole robot is tucked for hold_min: TUCK), then their one
            # move fits between that hold and their join (the chain then closes the doors before the end)
            Th = max(Tt, P['T_tuck']) + float(P.get('arm_delay', 0.0))
            Tm = max(min(Tm, tj_ - (t_to + Th + P['hold_min'])), 6 * DT)
        te_ = max(tj_, t_to + Th + P['hold_min'] + Tm)
        LW[nm] = dict(tug0=t_to - (P['pre_tug_leg'] if leg_ else P['pre_tug']), tug1=t_to + Tt, move0=te_ - Tm, move1=te_)
    hold_D = {}
    for s_ in P['knee_hold']:
        gi = C.gi['SHIN_' + s_]
        Qg = E.lab_pose(W(t_to + P['T_tuck']))[1][gi]; Qto = E.run_pose(ta(k_to))[1][gi]
        hold_D[gi] = mc.q_mul(mc.q_conj(Qg), Qto)
    TQ = E.lab_pose(11.0)[1].copy()      # the tuck as a full local set (limb groups = tq)
    for g_, q_ in tq.items():
        TQ[C.gi[g_]] = q_

    def rel_q(Q, gi):                    # a group's rotation relative to TORSO from a local set
        q = Q[gi]; p_ = C.gpar[gi]
        while p_ != E.iT:
            q = mc.q_mul(Q[p_], q); p_ = C.gpar[p_]
        return q
    tug_from = {}                        # the run pose at each key a limb's tug may start from (frozen there)
    for k_ in range(max(0, int(round((t_to - max(P['pre_tug'], P['pre_tug_leg'])) / DT)) - 1), k_to + 2):
        tug_from[k_] = E.run_pose(ta(k_))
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
            GlL, QlL = (E.lab_pose(Lleg(t))[:2]) if Lleg is not None else (Gl, Ql)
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
                    Gl_, Ql_ = (GlL, QlL) if bname(g) in LEGS else (Gl, Ql)
                    qt = Ql_[gi]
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
                        Gq[gi] = slerp(Qr[gi], qt, sg_); Gt[gi] = Gr[gi] + sg_ * (Gl_[gi] - Gr[gi])
                    else:
                        Gq[gi] = qt; Gt[gi] = Gl_[gi]
                elif is_limb(g):
                    # fix10: tug (from the pose the limb has when its tug starts, frozen: the run's swing never carries on
                    # into the air) -> held tuck -> one monotone move into the chain's pose at L_join -> the chain
                    leg = bname(g) in LEGS
                    wd = LW['leg' if leg else 'arm']
                    t0g = t_to if (leg and g[-1] == side) else wd['tug0']
                    t_tg = wd['tug1']; tm0 = wd['move0']; te = wd['move1']; Tm = te - tm0
                    # the move ends at the join (the chain reaching L_join) but never sooner than T_move after a held
                    # tuck of hold_min; its target is the chain at max(L, L_join) (the chain's limbs are near-static there)
                    G0, Q0 = tug_from[int(t0g / DT + 0.5)]
                    gtc = Gl[gi] if P.get('limb_gt') == 'chain' else G0[gi]     # fix11: the chain's own joint offset
                    if t < t0g:
                        Gq[gi] = Qr[gi]; Gt[gi] = Gr[gi]
                    elif t <= t_tg:
                        s_t = tug((t - t0g) / (t_tg - t0g), P['tug_ramp'])
                        Gq[gi] = slerp(Q0[gi], tq[g], s_t); Gt[gi] = G0[gi] + s_t * (gtc - G0[gi])
                    elif t < tm0:
                        Gq[gi] = tq[g]; Gt[gi] = gtc
                    elif t < te and ((leg and P.get('leg_slerp') == 'local') or (not leg and P.get('arm_slerp') == 'local')):
                        # fix11: one move, each leg group's own hinge (local slerp tuck -> car): the knee opens monotonically
                        Jt, Jq = E.lab_pose(max(L, P['L_join_leg'] if leg else P['L_join_arm']))[:2]
                        x_ = (t - tm0) / Tm
                        if leg and P.get('knee_lag', 0) > 0:
                            # the thigh swings back first, the knee opens after it (heels stay up while the thighs pass
                            # under the body): each group still ONE monotone move, staggered
                            lg = P['knee_lag']
                            x_ = x_ / (1 - lg) if bname(g) == 'THIGH' else (x_ - lg) / (1 - lg)
                        w = tug(x_, P['move_ramp'])
                        Gq[gi] = hinge_slerp(E, g, tq[g], Jq[gi], w); Gt[gi] = gtc + w * (Jt[gi] - gtc)
                    elif t < te:
                        # one move, each group slerped in the TORSO frame (its angle to the target falls monotonically;
                        # slerping the locals of a chain of groups lets the hand / foot swing past and back)
                        Jt, Jq = E.lab_pose(max(L, P['L_join_leg'] if leg else P['L_join_arm']))[:2]
                        w = tug((t - tm0) / Tm, P['move_ramp'])
                        qg = slerp(rel_q(TQ, gi), rel_q(Jq, gi), w); par = C.gpar[gi]
                        if par == E.iT:
                            Gq[gi] = qg
                        else:
                            Gq[gi] = mc.q_mul(mc.q_conj(slerp(rel_q(TQ, par), rel_q(Jq, par), w)), qg)
                        Gt[gi] = gtc + w * (Jt[gi] - gtc)
                    elif L < (P['L_join_leg'] if leg else P['L_join_arm']):
                        Jt, Jq = (Jl if leg else Ja)[:2]
                        Gq[gi] = Jq[gi]; Gt[gi] = Jt[gi]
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
            off = hermite(off_td + off_m[:2], doff_td * T_s, np.zeros(2), np.zeros(2), u)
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
            spread = off_m / H                          # D46 (fix10): the full robot-end offset from the touchdown on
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
        if P.get('carry', 1):
            apply_carriers(E, clip, k_to + 1, P.get('carry_limbs', 'all'))
        # air: bridged centroid placement
        cb, steps = bridged_rel(E, clip, meets_k)
        for k in range(k_to + 1, n):
            place_torso(E, clip, k, tgt[k], cb[k])
        steps_sum = np.sum(steps, axis=0) if steps else np.zeros(3)
    cb, steps = bridged_rel(E, clip, meets_k)
    cw = cb * H + root
    for k in range(k_to + 1):            # D46 lead-in: the robot-end offset spread over A_Run's lead-in (keys 0 .. k_td)
        u = min(k / max(k_td, 1), 1.0)
        cw[k] = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[43]) * H \
            + smoothstep(u) * off_m + root[k]
    info = dict(params=P, side=side, ka0=int(ka0 % nr), k_td=k_td, k_to=k_to, t_to=t_to, t_fs=t_fs, t_end=t_end, t_land=t_land,
                T_air=T_air, t_up=t_up, t_dn=t_dn, drop=P['drop'], apex=apex, c_land=c_land, vz_land=G * t_dn,
                margin_s=t_land - t_end, push=push, sole_td=sole_td, ik_deficit_cm_max=round(max(ik_def) * 100, 2),
                warp=dict(need_keys=W.need_keys, tot=W.tot, keys=(t_end - t_fs) / DT), meets_k=meets_k,
                t_tuck_end=t_tk, t_join_leg=t_jl, t_join_arm=t_ja, swap_steps_cm=[(s * H * 100).round(2).tolist() for s in steps],
                ik_defs=ik_def, k_end=k_end, ta=[float(ta(k)) for k in range(n)],
                robot_end_off_m=off_m.tolist(), steps_sum_m=(np.sum(steps, axis=0) * H if steps else np.zeros(3)).tolist(),
                z_td_visible=z_td_v, visible_rise_push_m=P['dz_push'],
                limb_windows=LW)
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
        clip = build_fold(E, side, **dict(kw, boost=boost.copy(), off_start=(best[1]['info']['robot_end_off_m'] if best else None)))
        i = clip['info']; k_fs = int(math.floor(i['t_fs'] / DT))
        r = cr.step_series(E, clip, max(i['k_td'], 1), clip['n'] - 1)
        worst = float(r.max()); hist.append(round(worst, 3))
        # the feedback slows the CHAIN; a limb's tug / tuck -> car move is timed in seconds (not on the warp), so its steps
        # are left out of the feedback (they are set by T_tuck / T_move and judged by F11 all the same)
        lw = i['limb_windows']
        carried = {j for d in carriers(E, which=kw.get('carry_limbs', FOLD_DEFAULT['carry_limbs']))[0].values() for j in d}
        def skip(k, g, j=None, lw=lw):
            if not is_limb(g) or j in carried:          # carried plates follow the chain (warp-timed): kept
                return False
            w = lw['leg' if bname(g) in LEGS else 'arm']; t = k * DT
            return w['tug0'] <= t <= w['tug1'] + DT or w['move0'] <= t <= w['move1'] + DT
        r = cr.step_series(E, clip, max(i['k_td'], 1), clip['n'] - 1, skip=skip)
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
    # fix11 (p10_recheck N5): the underbody really touches at the deepest compression (body bottom 2 mm into the road = contact,
    # GROUND's -1 cm tolerance), measured on the real vertices below (info underbody_min_z_cm)
    d_max = max(clr + 0.002, 0.03)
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
    k_deep = int(np.argmax(dip))
    idx_b = np.array([j for j in C.pidx_stage[32] if C.gnames[C.pg[j]] not in WHEELS])
    _, _, Rw_, pw_ = E.world(clip['Gt'][k_deep], clip['Gq'][k_deep], clip['Pt'][k_deep], clip['Pq'][k_deep], clip['Ps'][k_deep], idx_b)
    z_under = min(float(v_[:, 2].min()) for v_ in mc.verts_of(C, Rw_, pw_, idx_b)) * H + clip['root'][k_deep, 2]
    info = dict(t0=t_end + DT, k_land=kl, t_land=t_land, vz_land=vz_land, d_max=d_max, clearance=clr, t_compress=t_c,
                underbody_min_z_cm=round(z_under * 100, 2), k_deepest=k_deep, scrape=bool(z_under <= 0.002),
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
