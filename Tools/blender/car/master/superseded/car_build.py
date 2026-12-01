"""car_build.py (lambo_p10) - builds the fold (A_FoldDrive_L/_R), the car hold (A_CarPose) and the unfold (A_UnfoldRun) as
Clip objects (master_core.Clip) from the chain dump + P2's A_Run. Pure numpy; car_master.py drives it and writes the blend.

FOLD (W_L; W_R = A_Run's half stride + the same keys, D41):
  key 0 = A_Run loop key 80 = the flight apex before the LEFT touchdown = lower_start (F2: at or before it)
  lowering stride: A_Run's left push stance (keys 19..40), upper body blended A_Run -> the f101 key (lab 11), the body on the
  physics profile (D42), the left sole locked flat
  fold_start = the left toe-off (key 40) = lab 11 (f101, D45: full height)
  window: stances [R1, flight, L1, flight] (n_mid 2) or none, then the stance window SW on the RIGHT leg (D40), planted
  through the front-tyre first touch + 1 key; front tyres touch at lab LF on a level-ish chassis (D48), the right leg lifts
  and folds into the rear quarter, rear tyres set down (designed on IK) at rear_lag after; the rolling half carries the chain
  to the car key (lab 94); lab time warp: monotone cubic through (fold_start, 11), (t_F, LF), (car key, 94) (D45, non-uniform)
  vertical: the bridged visible centroid (D46) follows a QP profile (flights -g, stances in [-g, A_MAX]) to the front
  contact, then the front tyres hold it on z 0 (kinematic) to the car key (vz 0 there)
"""
import math
import numpy as np
import master_core as mc
from master_core import DT, G, H

LEG_G = ('THIGH', 'SHIN', 'FOOT', 'RWHEEL')
SIDES = ('L', 'R')


class Env:
    def __init__(self, chain_npz):
        self.CG = mc.ChainGrid(chain_npz); self.C = self.CG.C
        self.run = mc.Run(self.C)
        self.v = self.run.v_c
        C = self.C
        self.gi = C.gi
        self.legs = {s: [C.gi[g + '_' + s] for g in LEG_G] for s in SIDES}
        self.leg_set = set(sum(self.legs.values(), []))
        self.wheel_g = {w: C.gi[w] for w in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R')}
        # axle of every wheel group (group-local frame): smallest-variance axis of its car-stage (32) tyre vertices
        Gt, Gq, Pt, Pq, Ps = self.CG.at(94.0)
        self.axle = {}
        for w, g in self.wheel_g.items():
            idx = [j for j in C.pidx_stage[32] if C.pg[j] == g]
            pts = []
            for j in idx:
                R = mc.m_from_q(Pq[j]) * Ps[j][None, :]
                pts.append(C.V[C.voff[j]:C.voff[j + 1]] @ R.T + Pt[j])
            P = np.concatenate(pts); P = P - P.mean(0)
            w_, V_ = np.linalg.eigh(P.T @ P); self.axle[w] = V_[:, 0] * np.sign(V_[np.argmax(np.abs(V_[:, 0])), 0])
        # stage parts per group (for fast per-group vertex lookups)
        self.sub_idx = {}
        # A_Run event keys
        R = self.run
        self.k_run_apex_L = 80; self.k_run_apex_R = 34
        self.k_run_tdL = int(round(R.foot_flat['L'][0][0] * 120)); self.k_run_loL = int(round(R.foot_flat['L'][0][1] * 120))
        self.k_run_tdR = int(round(R.foot_flat['R'][0][0] * 120)); self.k_run_loR = int(round(R.foot_flat['R'][0][1] * 120))

    # ---------------------------------------------------------------------------------------------------------- poses
    def strip_wheel_spin(self, Gq):
        for w, g in self.wheel_g.items():
            Gq[g] = mc.q_remove_twist(Gq[g], self.axle[w])
        return Gq

    def ref_run(self, run_key):
        Gt, Gq = self.run.at(run_key)
        Gt = Gt.copy(); Gq = Gq.copy()
        # A_Run has no WORLD group pose: identity
        Gq[self.gi['WORLD']] = np.array([1.0, 0, 0, 0]); Gt[self.gi['WORLD']] = 0
        return Gt, Gq

    def ref_lab(self, L):
        Gt, Gq, Pt, Pq, Ps = self.CG.at(L)
        return Gt.copy(), Gq.copy(), Pt.copy(), Pq.copy(), Ps.copy()


def warp_fn(t0, t1, t2, L0, L1, L2, s0f=1.0, s2f=0.15, m1f=1.0):
    """monotone cubic (Fritsch-Carlson) lab time through (t0,L0), (t1,L1), (t2,L2); end slopes s0f / s2f x the half's
    average rate. Returns L(t) and dL/dt(t)."""
    x = np.array([t0, t1, t2]); y = np.array([L0, L1, L2])
    h = np.diff(x); dlt = np.diff(y) / h
    m = np.array([s0f * dlt[0], 0.0, s2f * dlt[1]])
    m[1] = 0.0 if dlt[0] * dlt[1] <= 0 else m1f * (2 * dlt[0] * dlt[1]) / (dlt[0] + dlt[1])   # x harmonic mean
    for i in range(2):
        if dlt[i] == 0:
            m[i] = m[i + 1] = 0
        else:
            a, b = m[i] / dlt[i], m[i + 1] / dlt[i]
            r = a * a + b * b
            if r > 9:
                tau = 3 / math.sqrt(r); m[i] = tau * a * dlt[i]; m[i + 1] = tau * b * dlt[i]

    def f(t):
        t = min(max(t, t0), t2); i = 0 if t <= t1 else 1
        hh = h[i]; u = (t - x[i]) / hh
        h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u; h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
        return h00 * y[i] + h10 * hh * m[i] + h01 * y[i + 1] + h11 * hh * m[i + 1]
    return f


# ---------------------------------------------------------------------------------------------------------------- fold
DEFAULT = dict(z_drop=0.0, m1f=0.5, LF=58.0, d_td=2, st=(22, 8, 26, 6), d_sw=26, n_roll=36, rear_lag=0.06, s0f=1.0, s2f=0.2,
               fold_keys=14, vmax_rear=1.2, h_arc=0.35, amax=1.45 * G)


class FoldBuilder:
    """one fold window W_L (key 0 = A_Run key 80 apex); W_R is assembled from it.
    Params: d_td keys fold_start -> first window touchdown (R); st = (R1 stance, flight, L1 stance, flight) keys, or () for no
    intermediate stride; d_sw = SW touchdown -> front-tyre contact keys; n_roll = front contact -> car key keys; LF = lab
    frame at the front contact; rear_lag = rear contact after the front (s)."""

    def __init__(self, env, P):
        self.E = env; self.P = dict(DEFAULT); self.P.update(P)
        E = env; C = E.C; P = self.P
        self.k_ls = 0
        self.k_tdL = (E.k_run_tdL + E.run.n) - 80           # 19
        self.k_fs = (E.k_run_loL + E.run.n) - 80            # 40
        st = [('L', self.k_tdL, self.k_fs)]
        k = self.k_fs + P['d_td']
        if P['st']:
            d1, f1, d2, f2 = P['st']
            st.append(('R', k, k + d1)); k = k + d1 + f1
            st.append(('L', k, k + d2)); k = k + d2 + f2
        self.k_F = k + P['d_sw']
        st.append(('R', k, self.k_F + 1))
        self.stances = st
        self.k_end = self.k_F + P['n_roll']
        self.k_Rc = self.k_F + max(1, int(round(P['rear_lag'] * 120)))
        self.n = self.k_end + 1
        self.Tw = (self.k_end - self.k_fs) * DT
        t_fs, t_F, t_end = self.k_fs * DT, self.k_F * DT, self.k_end * DT
        self.Lf = warp_fn(t_fs, t_F, t_end, 11.0, P['LF'], 94.0, P['s0f'], P['s2f'], P['m1f'])
        self.Delta = None          # swap steps (bridged centroid), metres, per meeting

    # -------------------------------------------------------------------------------------------- reference pose per key
    def L_of(self, k):
        if k <= self.k_fs:
            return 11.0
        return float(self.Lf(k * DT))

    def ref(self, k):
        E = self.E; C = E.C
        if k < self.k_fs:
            w = mc.smoother(k / self.k_fs)
            Gt_r, Gq_r = E.ref_run(80 + k)
            Gt_l, Gq_l, Pt, Pq, Ps = E.ref_lab(11.0)
            Gq = mc.q_nlerp(Gq_r, Gq_l, w); Gt = Gt_r + w * (Gt_l - Gt_r)
            Lk = 11.0
        else:
            Lk = self.L_of(k)
            Gt, Gq, Pt, Pq, Ps = E.ref_lab(Lk)
        return Gt, Gq, Pt, Pq, Ps, Lk

    def vis_at(self, k):
        """stage visibility in GAME time: lab meetings mapped through the warp, 1/24 s overlap (F6)"""
        C = self.E.C; t = k * DT
        vis_st = set()
        if k < self.k_fs:
            return {43}
        meets = self.meet_times()
        cur = 43
        for (a, b, tm) in meets:
            if t >= tm - 1 / 48 - 1e-9:
                vis_st.add(b)
            if t < tm + 1 / 48 - 1e-9:
                vis_st.add(a)
        # only stages between consecutive meetings
        out = set()
        seq = [43] + [b for (_, b, _) in meets]
        bounds = [-1e9] + [tm for (_, _, tm) in meets] + [1e9]
        for i, s in enumerate(seq):
            if bounds[i] - 1 / 48 - 1e-9 <= t < bounds[i + 1] + 1 / 48 - 1e-9:
                out.add(s)
        return out

    def meet_times(self):
        if hasattr(self, '_mt'):
            return self._mt
        out = []
        ts = np.arange(self.k_fs, self.k_end + 1) * DT
        Ls = np.array([self.Lf(t) for t in ts])
        for (a, b, ml) in self.E.C.MEET:
            i = int(np.searchsorted(Ls, ml))
            if i <= 0:
                tm = ts[0]
            elif i >= len(ts):
                tm = ts[-1]
            else:
                u = (ml - Ls[i - 1]) / max(Ls[i] - Ls[i - 1], 1e-12); tm = ts[i - 1] + u * DT
            out.append((a, b, float(tm)))
        self._mt = out
        return out

    def meet_keys(self):
        if hasattr(self, '_mk'):
            return self._mk
        out = []
        for (a, b, tm) in self.meet_times():
            ks = [kk for kk in range(max(0, int(tm / DT) - 6), int(tm / DT) + 7) if {a, b} <= self.vis_at(kk)]
            out.append((ks[0] + ks[-1]) // 2 + ((ks[0] + ks[-1]) % 2) if ks else int(round(tm / DT)))
        self._mk = out
        return out

    def active_stage(self, k):
        """old stage before the middle key of each swap overlap, new from it (same rule as clip_rules_car.bridged)"""
        s = 43
        for (a, b, tm) in self.meet_times():
            ks = [kk for kk in range(max(0, int(tm / DT) - 6), int(tm / DT) + 7) if {a, b} <= self.vis_at(kk)]
            km = (ks[0] + ks[-1]) // 2 + ((ks[0] + ks[-1]) % 2) if ks else int(round(tm / DT))
            if k >= km:
                s = b
        return s


# ---------------------------------------------------------------------------------------------------------------- solver
def run_world(E, run_key, t):
    """A_Run FK in world (metres) with A_Run's root at y = -v t: group rotations (3x3) and positions"""
    Gt, Gq = E.ref_run(run_key)
    R, p = mc.group_world(E.C, Gt, Gq)
    root = np.array([0.0, -E.v * t, 0.0])
    return R, p * H + root


def leg_low(C, Rg, pg, Pt, Pq, Ps, vis_idx, groups, root, sub=2):
    idx = np.array([j for j in vis_idx if C.gnames[C.pg[j]] in groups], int)
    if len(idx) == 0:
        return np.inf
    Rw, pw = mc.part_world(C, Rg, pg, Pt, Pq, Ps, idx)
    return min(v[:, 2].min() for v in mc.verts_of(C, Rw, pw, idx, sub=sub)) * H + root[2]


class FoldSolve:
    def __init__(self, B):
        self.B = B; self.E = B.E; self.C = B.E.C; P = B.P
        self.clear = 0.06        # trailing / lifted leg clearance (F3: >= 5 cm)

    def foot_lock(self, Rf, pf, sole_off):
        """flat lock: keep yaw only? -> keep the given rotation, put the ankle so the sole is on z 0"""
        p = pf.copy(); p[2] = sole_off; return Rf, p

    def solve_legs(self, k, Gt, Gq, Pt, Pq, Ps, vis_idx, root, pT, plan):
        """plan[side] = ('ik_F', ankle_w, Rfoot_w) | ('fold', w_blend, ref_locals_lo, clear_min, bottom_mode)"""
        E = self.E; C = self.C; B = self.B
        gT = E.gi['TORSO']; Gt = Gt.copy(); Gq = Gq.copy(); Gt[gT] = pT
        RT = mc.m_from_q(Gq[gT]); info = {}
        for side in SIDES:
            pl = plan[side]
            th, sh, ft, wh = E.legs[side]
            dref = self.dref[side]
            if pl[0] == 'keep':
                continue
            if pl[0] == 'ik_F':
                ank_w, Rf_w = pl[1], pl[2]
                stance = len(pl) > 3 and pl[3]
                tgt = (np.asarray(ank_w) - root) / H
                Gq0 = (Gq[th].copy(), Gq[sh].copy(), Gq[ft].copy())
                for rep in range(3):
                    Gq[th], Gq[sh], Gq[ft] = Gq0
                    hip = pT + RT @ Gt[th]
                    Rth, Rsh, d, deficit = mc.ik_leg(RT, pT, Gt[th], Gt[sh], Gt[ft], mc.m_from_q(Gq[th]), mc.m_from_q(Gq[sh]), tgt, dref)
                    if deficit > 1e-4 and not stance:      # out of reach: pull the target toward the hip, keep its height
                        dvec = tgt - hip; hz = dvec[2]; hxy = dvec[:2]; Lm = np.linalg.norm(dvec) - deficit
                        r2 = max(Lm * Lm * 0.998 - hz * hz, 1e-6)
                        if np.linalg.norm(hxy) > 1e-6:
                            tgt = np.array([hip[0], hip[1], tgt[2]]) + np.append(hxy / np.linalg.norm(hxy) * math.sqrt(r2), 0)
                        Rth, Rsh, d, deficit = mc.ik_leg(RT, pT, Gt[th], Gt[sh], Gt[ft], mc.m_from_q(Gq[th]), mc.m_from_q(Gq[sh]), tgt, dref)
                    Gq[th] = mc.q_from_m(Rth); Gq[sh] = mc.q_from_m(Rsh)
                    if Rf_w is not None:
                        Gq[ft] = mc.q_from_m((RT @ Rth @ Rsh).T @ Rf_w)
                    Rg, pg = mc.group_world(C, Gt, Gq)
                    low = leg_low(C, Rg, pg, Pt, Pq, Ps, vis_idx, (['FOOT_' + side, 'SHIN_' + side] if stance else [g_ + '_' + side for g_ in LEG_G]), root)
                    if not np.isfinite(low):
                        break
                    if stance:
                        dz = -low
                    else:
                        dz = max(pl[4] - low, 0.0) if len(pl) > 4 else 0.0
                    if abs(dz) < 2e-4:
                        break
                    tgt = tgt + np.array([0, 0, dz / H])
                self.dref[side] = d; info['deficit_' + side] = float(deficit * H)
            elif pl[0] == 'fold':
                _, w, lo_loc, clear_min, bottom = pl
                if lo_loc is not None:
                    for gg in (th, sh, ft):
                        Gq[gg] = mc.q_nlerp(lo_loc[gg], Gq[gg], w)
                # hub correction (two passes)
                for rep in range(2):
                    Rg, pg = mc.group_world(C, Gt, Gq)
                    groups = [g_ + '_' + side for g_ in LEG_G]
                    low_all = leg_low(C, Rg, pg, Pt, Pq, Ps, vis_idx, groups, root)
                    low_tyre = leg_low(C, Rg, pg, Pt, Pq, Ps, vis_idx, ['RWHEEL_' + side], root)
                    dz = 0.0
                    if bottom is not None and np.isfinite(low_tyre):
                        dz = bottom - low_tyre
                        if np.isfinite(low_all) and low_all - low_tyre < -0.0:   # another leg part lower than the tyre
                            dz = max(dz, bottom - low_all)
                    elif np.isfinite(low_all) and low_all < clear_min:
                        dz = clear_min - low_all
                    if abs(dz) < 2e-4:
                        break
                    hub = pg[wh] + Rg[sh] @ np.zeros(3)  # placeholder (pivot = group origin)
                    hub = pg[wh]
                    tgt = hub + np.array([0, 0, dz / H])
                    Rth, Rsh, d, deficit = mc.ik_leg(RT, pT, Gt[th], Gt[sh], Gt[wh], mc.m_from_q(Gq[th]), mc.m_from_q(Gq[sh]), tgt, 0.0)
                    Gq[th] = mc.q_from_m(Rth); Gq[sh] = mc.q_from_m(Rsh)
                    info['deficit_' + side] = float(deficit * H)
        return Gt, Gq, info

    def place(self, k, ref, root, plan, z_mode, z_t, cxy_t, Dsum, pT0, vis_idx, pTxy=None):
        E = self.E; C = self.C; B = self.B
        Gt, Gq, Pt, Pq, Ps, Lk = ref
        gT = E.gi['TORSO']; pT = pT0.copy()
        act = B.active_stage(k); ia = C.pidx_stage[act]
        if pTxy is not None:
            pT[:2] = pTxy
        for it in range(14):
            saved = dict(self.dref)
            Gt2, Gq2, info = self.solve_legs(k, Gt, Gq, Pt, Pq, Ps, vis_idx, root, pT, plan)
            Rg, pg = mc.group_world(C, Gt2, Gq2)
            Rw, pw = mc.part_world(C, Rg, pg, Pt, Pq, Ps, ia)
            cb = mc.centroid_of(C, Rw, pw, ia) * H + root + Dsum
            if z_mode == 'cen':
                dz = z_t - cb[2]
            else:
                dz = -leg_low(C, Rg, pg, Pt, Pq, Ps, vis_idx, ['FWHEEL_L', 'FWHEEL_R'], root, sub=1)
            dxy = cxy_t - cb[:2] if pTxy is None else np.zeros(2)
            if abs(dz) < 1e-6 and np.abs(dxy).max() < 1e-6:
                break
            self.dref = saved
            pT = pT + np.array([dxy[0], dxy[1], dz]) / H
        info['cb'] = cb; info['act'] = act
        return Gt2, Gq2, pT, info


def build_fold(B, passes=3, verbose=False):
    E = B.E; C = E.C; P = B.P; S = FoldSolve(B)
    n = B.n; v = E.v; kfs = B.k_fs; kF = B.k_F
    t = np.arange(n) * DT
    root = np.stack([np.zeros(n), -v * t, np.zeros(n)], 1)
    gT = E.gi['TORSO']
    refs = [B.ref(k) for k in range(n)]
    vis_st = [B.vis_at(k) for k in range(n)]
    vis_idx = [np.concatenate([C.pidx_stage[s] for s in sorted(vs)]) for vs in vis_st]
    runW = [run_world(E, 80 + k, k * DT) for k in range(kfs + 1)]
    ft = {s: E.gi['FOOT_' + s] for s in SIDES}; th_ = {s: E.gi['THIGH_' + s] for s in SIDES}
    lat_off = {}
    kmid = (B.k_tdL + kfs) // 2
    for s_ in SIDES:
        lat_off[s_] = runW[kmid][1][ft['L']][0] - runW[kmid][1][th_['L']][0] if s_ == 'L' else -(runW[kmid][1][ft['L']][0] - runW[kmid][1][th_['L']][0])
    pTxy_run = [E.ref_run(80 + k)[0][gT][:2] for k in range(kfs + 1)]
    Delta = np.zeros((len(C.MEET), 3))
    hip_track = {s_: np.array([runW[min(k, kfs)][1][th_[s_]] + np.array([0, -v * max(k - kfs, 0) * DT, 0]) for k in range(n)]) for s_ in SIDES}
    out = None; zprof = None
    G_t = np.zeros((n, C.NG, 3)); G_q = np.zeros((n, C.NG, 4)); pTs = np.zeros((n, 3)); infos = [None] * n
    cbz = np.zeros(n); cbxy = np.zeros((n, 2))
    for ps in range(passes):
        mt = B.meet_times()
        mk = B.meet_keys()
        Dsum = np.array([sum((Delta[i] for i in range(len(mt)) if mk[i] > k), np.zeros(3)) for k in range(n)])
        ia = C.pidx_stage[43]; Pt0, Pq0, Ps0 = refs[0][2], refs[0][3], refs[0][4]

        def cb_run(rk, tt):
            Gt_, Gq_ = E.ref_run(rk); Rg_, pg_ = mc.group_world(C, Gt_, Gq_)
            Rw_, pw_ = mc.part_world(C, Rg_, pg_, Pt0, Pq0, Ps0, ia)
            return mc.centroid_of(C, Rw_, pw_, ia) * H + np.array([0, -v * tt, 0])
        cb0 = cb_run(80, 0.0) + Dsum[0]
        z0 = cb0[2]; v0 = (cb_run(81, DT)[2] - cb_run(79, -DT)[2]) / (2 * DT)
        # key-f101 height: lab 11 pose, left sole on z 0 (bridged)
        Gt11, Gq11, Pt11, Pq11, Ps11 = E.ref_lab(11.0)
        Rg11, pg11 = mc.group_world(C, Gt11, Gq11)
        Rw11, pw11 = mc.part_world(C, Rg11, pg11, Pt11, Pq11, Ps11, ia)
        c11 = mc.centroid_of(C, Rw11, pw11, ia) * H
        lowL = leg_low(C, Rg11, pg11, Pt11, Pq11, Ps11, ia, ['FOOT_L'], np.zeros(3), sub=1)
        z_key = c11[2] - lowL + Dsum[kfs][2] - P['z_drop']

        def sole_off(k, side, Rf_w):
            Gt_, Gq_, Pt_, Pq_, Ps_, _ = refs[k]
            idx = [j for j in vis_idx[k] if C.pg[j] == ft[side]]
            if not idx:
                return None
            lows = []
            for j in idx:
                Rp = mc.m_from_q(Pq_[j]) * Ps_[j][None, :]
                vv = C.V[C.voff[j]:C.voff[j + 1]] @ (Rf_w @ Rp).T + Rf_w @ Pt_[j]
                lows.append(vv[:, 2].min())
            return -min(lows) * H
        locks = []
        for (side, k0, k1) in B.stances:
            km = min((k0 + k1) // 2, n - 1)
            if (side, k0) == ('L', B.k_tdL):
                Rf = runW[km][0][ft['L']]
            else:
                Rf = np.eye(3)
            hx = 0.5 * (hip_track[side][min(k0, n - 1)] + hip_track[side][min(k1, n - 1)])
            pf = np.array([hx[0] + lat_off[side], hx[1], 0.0])
            so = sole_off(min(k0, n - 1), side, Rf)
            pf[2] = so if so is not None else 0.68
            locks.append(dict(side=side, k0=k0, k1=k1, Rf=Rf, pf=pf))

        def plan_at(k, lo_locals):
            pl = {}
            for side in SIDES:
                my = [l for l in locks if l['side'] == side]
                cur = next((l for l in my if l['k0'] <= k <= l['k1']), None)
                if cur is not None:
                    pl[side] = ('ik_F', cur['pf'].copy(), cur['Rf'], True); continue
                nxt = next((l for l in my if l['k0'] > k), None)
                prv = [l for l in my if l['k1'] < k]; prv = prv[-1] if prv else None
                if nxt is not None:
                    if prv is None:          # first swing: from the A_Run trajectory to the lock
                        kk = min(k, kfs)
                        a_p = runW[kk][1][ft[side]] + np.array([0, -v * (k - kk) * DT, 0]); a_R = runW[kk][0][ft[side]]
                        u = mc.smoother(k / max(nxt['k0'], 1))
                        pos = (1 - u) * a_p + u * nxt['pf']
                        Rf = mc.m_from_q(mc.q_nlerp(mc.q_from_m(a_R), mc.q_from_m(nxt['Rf']), u))
                    else:
                        span = nxt['k0'] - prv['k1']; u = (k - prv['k1']) / span; us = mc.smoother(u)
                        pos = (1 - us) * prv['pf'] + us * nxt['pf']
                        pos[2] += P['h_arc'] * math.sin(math.pi * u) ** 0.6
                        Rf = mc.m_from_q(mc.q_nlerp(mc.q_from_m(prv['Rf']), mc.q_from_m(nxt['Rf']), us))
                    clr = 0.0 if prv is None and k < B.k_tdL else S.clear * min(1.0, min(k - (prv['k1'] if prv else -99), nxt['k0'] - k) / 8.0)
                    pl[side] = ('ik_F', pos, Rf, False, max(clr, 0.0)); continue
                if prv is None:
                    pl[side] = ('keep',); continue
                kl = prv['k1']; w = mc.smoother((k - kl) / P['fold_keys'])
                clear_min = S.clear * min(1.0, (k - kl) / 8.0)
                bottom = None
                if k >= B.k_Rc:
                    bottom = 0.0
                elif k >= B.k_Rc - 12:
                    bottom = max(P['vmax_rear'] * (B.k_Rc - k) * DT, 0.0)
                pl[side] = ('fold', w, lo_locals.get(side), clear_min, bottom)
            return pl
        S.dref = {'L': 0.0, 'R': 0.0}
        lo_locals = {}
        e_fs = None

        def run_keys(ks, zt):
            nonlocal e_fs
            for k in ks:
                pT = pTs[k - 1].copy() if k > 0 else refs[0][0][gT].copy()
                if k > 0:
                    pT[1] -= v * DT / H
                for side in SIDES:
                    last = [l for l in locks if l['side'] == side][-1]
                    if k == last['k1'] + 1:
                        lo_locals[side] = G_q[k - 1].copy()
                pl = plan_at(k, lo_locals)
                if True:
                    if e_fs is None:
                        e_fs = (cb_run(80, 0.0) + Dsum[0])[:2] - root[0][:2]
                    w = mc.smoother(k / B.k_end)
                    cxy = root[k][:2] + e_fs * (1 - w)
                    mode = 'cen' if k < kF else 'front'
                    Gt_, Gq_, pT, info = S.place(k, refs[k], root[k], pl, mode, zt[k] if mode == 'cen' else None, cxy, Dsum[k], pT, vis_idx[k])
                G_t[k] = Gt_; G_q[k] = Gq_; pTs[k] = pT; infos[k] = info; cbz[k] = info['cb'][2]; cbxy[k] = info['cb'][:2]
        if zprof is None:
            zprof = np.interp(np.arange(n), [0, kfs, kF, n - 1], [z0, z_key, 0.72, 0.6])
        run_keys(range(n), zprof)
        zF = cbz[kF]; vF = (cbz[kF + 1] - cbz[kF - 1]) / (2 * DT) if False else (cbz[kF + 1] - cbz[kF]) / DT
        kind = np.array(['F'] * kF)
        for (side, k0, k1) in B.stances:
            kind[k0:min(k1, kF)] = 'S'
        a, zz, vv, res = mc.solve_profile(kF, z0, v0, kind, P['amax'], {kfs: z_key, kF: zF}, {kF: vF})
        zprof = np.zeros(n); zprof[:kF + 1] = zz
        S.dref = {'L': 0.0, 'R': 0.0}; lo_locals.clear()
        run_keys(range(n), zprof)
        # hip track for the next pass's plants
        for k in range(n):
            Rg_, pg_ = mc.group_world(C, G_t[k], G_q[k])
            for s_ in SIDES:
                hip_track[s_][k] = pg_[th_[s_]] * H + root[k]
        Dn = np.zeros_like(Delta)
        for i, (a_, b_, tm) in enumerate(mt):
            k = min(max(mk[i], 0), n - 1)
            Rg_, pg_ = mc.group_world(C, G_t[k], G_q[k])
            Pt_, Pq_, Ps_ = refs[k][2], refs[k][3], refs[k][4]
            cs = []
            for s_ in (a_, b_):
                ii = C.pidx_stage[s_]; Rw_, pw_ = mc.part_world(C, Rg_, pg_, Pt_, Pq_, Ps_, ii)
                cs.append(mc.centroid_of(C, Rw_, pw_, ii) * H)
            Dn[i] = cs[1] - cs[0]
        out = dict(zprof=zprof, a=a, res=res, z_key=z_key, z0=z0, v0=v0, zF=zF, vF=vF, Delta=Dn.copy(), Dsum=Dsum,
                   locks=locks, infos=infos, cbz=cbz.copy(), cbxy=cbxy.copy())
        if verbose:
            dm = {s_: max((infos[k].get('deficit_' + s_, 0) for k in range(n)), default=0) for s_ in SIDES}
            print('pass', ps, 'res', round(res, 5), 'z0', round(z0, 3), 'z_key', round(z_key, 3), 'zF', round(zF, 3), 'vF', round(vF, 2),
                  'a max/min g', round(a.max() / G, 3), round(a.min() / G, 3), 'deficit max', {k_: round(v_, 3) for k_, v_ in dm.items()},
                  'Delta cm', np.round(Dn * 100, 1).tolist())
        Delta = Dn
    # final pass placed with the final profile
    clip = mc.Clip('A_FoldDrive_L', n, C)
    clip.root = root; clip.Gt = G_t.copy(); clip.Gq = G_q.copy()
    for k in range(n):
        clip.Pt[k], clip.Pq[k], clip.Ps[k] = refs[k][2], refs[k][3], refs[k][4]
        clip.vis[k, vis_idx[k]] = True
        clip.L[k] = refs[k][5]
    clip.info = out; clip.builder = B
    return clip


# ---------------------------------------------------------------------------------------------------------------- export
def tyre_contacts(clip, E, k_from):
    """first key (from k_from) with each wheel group's lowest visible vertex within 1 cm of z 0"""
    C = E.C; out = {}
    for w in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R'):
        out[w] = None
        for k in range(k_from, clip.n):
            idx = np.array([j for j in np.where(clip.vis[k])[0] if C.gnames[C.pg[j]] == w], int)
            if len(idx) == 0:
                continue
            Rg, pg = mc.group_world(C, clip.Gt[k], clip.Gq[k])
            Rw, pw = mc.part_world(C, Rg, pg, clip.Pt[k], clip.Pq[k], clip.Ps[k], idx)
            z = min(v[:, 2].min() for v in mc.verts_of(C, Rw, pw, idx, sub=2)) * H + clip.root[k][2]
            if z <= 0.01:
                out[w] = k; break
    return out


def fold_meta(clip, E, name='A_FoldDrive_L', run_k0=80, shift=0):
    B = clip.builder; n = clip.n
    st = B.stances
    ff = {'L': [], 'R': []}
    for (s, k0, k1) in st:
        ff[s].append([k0 + shift, k1 + shift])
    con = tyre_contacts(clip, E, B.k_fs + shift)
    ign = max(v for v in con.values() if v is not None) if all(v is not None for v in con.values()) else n - 1
    # switch_t: first key with the car (32) alone
    sw = next((k for k in range(n) if set(E.C.stage[clip.vis[k]].tolist()) == {32}), n - 1)
    ev = [dict(t=round(k0 * DT, 5), name='footstep', side=s) for (s, k0, k1) in st if k0 + 0 >= 0]
    ev = [dict(t=round((k0 + shift) * DT, 5), name='footstep', side=s) for (s, k0, k1) in st]
    ev += [dict(t=round((k1 + shift) * DT, 5), name='pushoff', side=s) for (s, k0, k1) in st[:1]]
    ev += [dict(t=round((B.k_ls + shift) * DT, 5), name='lower_start'), dict(t=round((B.k_fs + shift) * DT, 5), name='fold_start'),
           dict(t=round((B.k_fs + shift) * DT, 5), name='lock'), dict(t=round(ign * DT, 5), name='ignite'),
           dict(t=round(sw * DT, 5), name='switch_t')]
    return dict(name=name, kind='fold', v_c=E.v, events=sorted(ev, key=lambda e: e['t']), foot_flat=ff,
                k_fold_start=B.k_fs + shift, k_lower_start=B.k_ls + shift, k_car=n - 1, run_k0=run_k0,
                wheel_contact={w: (None if k is None else round(k * DT, 5)) for w, k in con.items()},
                axle={w: a.tolist() for w, a in E.axle.items()}, slide_carriers=[round(14.8 * 0.782, 2), round(20.5 * 0.782, 2), round(1.3 * 20.5 * 0.782, 2)],
                window_s=round(B.Tw, 4), params={k: (list(v) if isinstance(v, tuple) else v) for k, v in B.P.items()})


def clip_dict(clip, meta):
    return dict(root=clip.root, Gt=clip.Gt, Gq=clip.Gq, Pt=clip.Pt, Pq=clip.Pq, Ps=clip.Ps, vis=clip.vis, L=clip.L, meta=meta)


# ---------------------------------------------------------------------------------------------------------------- timeline pieces
def run_clip(E, k0, k1, name='RUN'):
    """A_Run keys k0 .. k1 (loop indices, k1 exclusive, may exceed one cycle), robot stage at rest parts, root -v t"""
    C = E.C; n = k1 - k0
    clip = mc.Clip(name, n, C)
    _, _, Pt, Pq, Ps = E.ref_lab(11.0)
    for i in range(n):
        Gt, Gq = E.ref_run(k0 + i)
        clip.Gt[i] = Gt; clip.Gq[i] = Gq; clip.Pt[i] = Pt; clip.Pq[i] = Pq; clip.Ps[i] = Ps
        clip.vis[i, C.pidx_stage[43]] = True
        clip.root[i] = [0, -E.v * i * DT, 0]
    return clip


def hold_clip(src, k, n, v, name='A_CarPose'):
    """src key k held for n keys, root advancing at v (rolling car; the runtime spins the wheels)"""
    C = src.Gt.shape[1]
    clip = mc.Clip.__new__(mc.Clip); clip.name = name; clip.n = n
    clip.root = np.array([src.root[k] + np.array([0, -v * i * DT, 0]) for i in range(n)]) - src.root[k]
    for a in ('Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis'):
        setattr(clip, a, np.repeat(getattr(src, a)[k:k + 1], n, axis=0))
    clip.L = np.repeat(src.L[k:k + 1], n); clip.info = {}
    return clip


def concat(pieces):
    """[(clip, label)] -> one timeline (root continued along -Y) + markers"""
    out = {a: [] for a in ('root', 'Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis', 'L')}
    markers = []; k = 0; y = 0.0
    for clip, label in pieces:
        r = clip.root.copy(); r[:, 1] += y - r[0, 1]
        out['root'].append(r)
        for a in ('Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis', 'L'):
            out[a].append(getattr(clip, a))
        markers.append(dict(name=label, frame=k, n=clip.n))
        k += clip.n; y = r[-1, 1] - (r[-1, 1] - r[-2, 1] if clip.n > 1 else 0)
    return {a: np.concatenate(v) for a, v in out.items()}, markers
