"""car_unfold.py (lambo_p10) - A_UnfoldRun (spec 2.11, unfold_a, D49 below the top carrier): the car rolls level on its tyres
while the chain plays backward (94 -> LS) and the legs drop out of the rear quarters; the RIGHT foot strikes already running
(foot_strike), stances push the body up (<= 1.45 g, flights ballistic) while the chain finishes (LS -> 11) and the body tips up;
the last stride blends into A_Run (upper body to A_Run, feet onto A_Run's footprints), then one exact A_Run cycle (junction 0).
Uses the fold machinery (car_build.FoldSolve) with a reversed lab-time warp."""
import math
import numpy as np
import master_core as mc
import car_build as cb
from master_core import DT, G, H

UDEF = dict(k_S=30, LS=56.0, st=(22, 7, 22, 7, 20), L11_at=0.8, n_runout=92, amax=1.45 * G, h_arc=0.35, fold_keys=10,
            hold_torso=True)


def warp_rev(t0, t1, t2, L0, L1, L2):
    """monotone decreasing cubic through (t0,L0) (t1,L1) (t2,L2), zero slope at both ends"""
    f = cb.warp_fn(t0, t1, t2, -L0, -L1, -L2, 0.0, 0.0, 1.0)
    return lambda t: -f(t)


class UnfoldBuilder:
    def __init__(self, E, P):
        self.E = E; self.P = dict(UDEF); self.P.update(P); P = self.P
        self.k_S = P['k_S']
        d1, f1, d2, f2, d3 = P['st']
        k = self.k_S
        st = [('R', k, k + d1)]; k += d1 + f1
        st.append(('L', k, k + d2)); k += d2 + f2
        st.append(('R', k, k + d3)); k += d3
        self.stances = st
        self.k_apex = k + 6                      # A_Run: R toe-off (key 74) -> apex (key 80) = 6 keys
        self.k_11 = int(round(self.k_S + P['L11_at'] * (self.k_apex - self.k_S)))
        self.n_rise = self.k_apex + 1
        self.n = self.n_rise + P['n_runout']
        self.k_ls = None; self.k_fs = 0; self.k_Rc = -1
        self.Lf = warp_rev(0.0, self.k_S * DT, self.k_11 * DT, 94.0, P['LS'], 11.0)
        self.Tw = self.k_11 * DT

    def L_of(self, k):
        return float(self.Lf(min(k, self.k_11) * DT))

    def meet_times(self):
        if hasattr(self, '_mt'):
            return self._mt
        ts = np.arange(0, self.k_11 + 1) * DT; Ls = np.array([self.Lf(t) for t in ts])
        out = []
        for (a, b, ml) in reversed(self.E.C.MEET):          # 32>34, 34>42, 42>41, 41>43
            i = int(np.searchsorted(-Ls, -ml))
            if i <= 0:
                tm = ts[0]
            elif i >= len(ts):
                tm = ts[-1]
            else:
                u = (ml - Ls[i - 1]) / min(Ls[i] - Ls[i - 1], -1e-12); tm = ts[i - 1] + u * DT
            out.append((b, a, float(tm)))
        self._mt = out
        return out

    def vis_at(self, k):
        t = k * DT; meets = self.meet_times()
        seq = [32] + [b for (_, b, _) in meets]
        bounds = [-1e9] + [tm for (_, _, tm) in meets] + [1e9]
        out = set()
        for i, s in enumerate(seq):
            if bounds[i] - 1 / 48 - 1e-9 <= t < bounds[i + 1] + 1 / 48 - 1e-9:
                out.add(s)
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
        s = 32
        for (a, b, tm), km in zip(self.meet_times(), self.meet_keys()):
            if k >= km:
                s = b
        return s

    def ref(self, k):
        E = self.E
        if k >= self.n_rise:                       # exact A_Run cycle after the apex
            Gt, Gq = E.ref_run(80 + (k - self.k_apex))
            _, _, Pt, Pq, Ps = E.ref_lab(11.0)
            return Gt, Gq, Pt, Pq, Ps, 11.0
        Lk = self.L_of(k)
        Gt, Gq, Pt, Pq, Ps = E.ref_lab(Lk)
        if self.P['hold_torso']:                    # the car body stays level on top until the strike, then tips up
            gT = E.gi['TORSO']
            w = mc.smoother((k - (self.k_S - 8)) / 16.0)
            q94 = E.CG.at(94.0)[1][gT]
            Gq[gT] = mc.q_nlerp(q94, Gq[gT], w)
        if k > self.k_11:                          # last stride: upper body lab 11 -> A_Run (key at the apex = A_Run 80)
            w = mc.smoother((k - self.k_11) / max(self.k_apex - self.k_11, 1))
            Gt_r, Gq_r = E.ref_run(80 - (self.k_apex - k))
            Gq = mc.q_nlerp(Gq, Gq_r, w); Gt = Gt + w * (Gt_r - Gt)
        return Gt, Gq, Pt, Pq, Ps, Lk


def build_unfold(U, passes=3, verbose=False):
    E = U.E; C = E.C; P = U.P; S = cb.FoldSolve(U)
    n = U.n; v = E.v; kS = U.k_S; kA = U.k_apex
    t = np.arange(n) * DT
    root = np.stack([np.zeros(n), -v * t, np.zeros(n)], 1)
    gT = E.gi['TORSO']
    refs = [U.ref(k) for k in range(n)]
    vis_idx = [np.concatenate([C.pidx_stage[s] for s in sorted(U.vis_at(k))]) if k < U.n_rise else C.pidx_stage[43] for k in range(n)]
    ft = {s: E.gi['FOOT_' + s] for s in 'LR'}; th_ = {s: E.gi['THIGH_' + s] for s in 'LR'}
    # A_Run world feet for the last stride + run-out (A_Run key 80 at the apex key kA)
    runW = {}
    for k in range(max(0, kA - 140), n):
        Rr, pr = cb.run_world(E, 80 + (k - kA), (k - kA) * DT)
        runW[k] = (Rr, pr + np.array([0, -v * kA * DT, 0]))
    Delta = np.zeros((len(C.MEET), 3))
    hip_track = {s: np.zeros((n, 3)) + root for s in 'LR'}
    G_t = np.zeros((n, C.NG, 3)); G_q = np.zeros((n, C.NG, 4)); pTs = np.zeros((n, 3)); infos = [None] * n
    cbz = np.zeros(n); zprof = None; out = None
    for ps in range(passes):
        mt = U.meet_times(); mk = U.meet_keys()
        Dsum = np.array([sum((Delta[i] for i in range(len(mt)) if mk[i] > k), np.zeros(3)) for k in range(n)])
        # end state: A_Run's bridged centroid at key 80 (run root at the apex key), offset from the root
        ia = C.pidx_stage[43]; _, _, Pt0, Pq0, Ps0 = E.ref_lab(11.0)

        def cb_run(rk):
            Gt_, Gq_ = E.ref_run(rk); Rg_, pg_ = mc.group_world(C, Gt_, Gq_)
            Rw_, pw_ = mc.part_world(C, Rg_, pg_, Pt0, Pq0, Ps0, ia)
            return mc.centroid_of(C, Rw_, pw_, ia) * H
        cA = cb_run(80); zA = cA[2] + Dsum[kA][2]; vA = (cb_run(81)[2] - cb_run(79)[2]) / (2 * DT)
        e_end = cA[:2]
        # locks (plants) under the hip track; the last R stance is A_Run's own R footprint (stance 53..74 -> keys kA-27..kA-6)
        locks = []
        for (side, k0, k1) in U.stances:
            hx = 0.5 * (hip_track[side][k0] + hip_track[side][k1])
            Rf = np.eye(3)
            pf = np.array([hx[0] + (0.08 if side == 'L' else -0.18), hx[1], 0.0])
            if (side, k1) == U.stances[-1][::2] or k1 == U.stances[-1][2]:
                km = (k0 + k1) // 2; Rr, pr = runW[km]
                Rf = Rr[ft[side]]; pf = pr[ft[side]].copy()
            so = None
            Gt_, Gq_, Pt_, Pq_, Ps_, _ = refs[k0]
            idx = [j for j in vis_idx[k0] if C.pg[j] in (ft[side], E.gi['SHIN_' + side])]
            if idx:
                lows = []
                for j in idx:
                    Rp = mc.m_from_q(Pq_[j]) * Ps_[j][None, :]
                    lows.append((C.V[C.voff[j]:C.voff[j + 1]] @ (Rf @ Rp).T + Rf @ Pt_[j])[:, 2].min())
                so = -min(lows) * H
            pf[2] = so if so is not None else 0.68
            locks.append(dict(side=side, k0=k0, k1=k1, Rf=Rf, pf=pf))

        def plan_at(k, lo_locals):
            pl = {}
            for side in 'LR':
                if k >= U.n_rise - 1:
                    Rr, pr = runW[k]; pl[side] = ('ik_F', pr[ft[side]], Rr[ft[side]], False, 0.0); continue
                my = [l for l in locks if l['side'] == side]
                cur = next((l for l in my if l['k0'] <= k <= l['k1']), None)
                if cur is not None:
                    pl[side] = ('ik_F', cur['pf'].copy(), cur['Rf'], True); continue
                nxt = next((l for l in my if l['k0'] > k), None)
                prv = [l for l in my if l['k1'] < k]; prv = prv[-1] if prv else None
                if prv is None:
                    # rolling phase: legs in the chain pose; rear tyres held on z 0 until 8 keys before the strike
                    bottom = 0.0 if k < kS - 8 else None
                    clear = 0.0 if k < kS - 8 else 0.02
                    if nxt is not None and k >= nxt['k0'] - 8:          # the striking leg reaches for its plant
                        u = mc.smoother((k - (nxt['k0'] - 8)) / 8.0)
                        pl[side] = ('ik_F', nxt['pf'] + np.array([0, 0, 0.25 * (1 - u)]), nxt['Rf'], False, 0.0)
                    else:
                        pl[side] = ('fold', 1.0, None, clear, bottom)
                    continue
                if nxt is not None:
                    span = nxt['k0'] - prv['k1']; u = (k - prv['k1']) / span; us = mc.smoother(u)
                    pos = (1 - us) * prv['pf'] + us * nxt['pf']; pos[2] += P['h_arc'] * math.sin(math.pi * u) ** 0.6
                    Rf = mc.m_from_q(mc.q_nlerp(mc.q_from_m(prv['Rf']), mc.q_from_m(nxt['Rf']), us))
                    pl[side] = ('ik_F', pos, Rf, False, S.clear * min(1.0, min(k - prv['k1'], nxt['k0'] - k) / 8.0)); continue
                # after its last stance in the rise: swing onto A_Run's footprint trajectory
                Rr, pr = runW[k]
                u = mc.smoother((k - prv['k1']) / max(kA - prv['k1'], 1))
                pos = (1 - u) * prv['pf'] + u * pr[ft[side]]
                pos[2] += P['h_arc'] * math.sin(math.pi * min(u, 1.0)) ** 0.6 * (1 - u)
                pl[side] = ('ik_F', pos, Rr[ft[side]], False, 0.0)
            return pl
        S.dref = {'L': 0.0, 'R': 0.0}; lo = {}

        def run_keys(zt):
            for k in range(n):
                pT = pTs[k - 1].copy() if k > 0 else refs[0][0][gT].copy()
                if k > 0:
                    pT[1] -= v * DT / H
                pl = plan_at(k, lo)
                if k >= U.n_rise:                     # exact A_Run
                    Gt_, Gq_ = refs[k][0].copy(), refs[k][1].copy()
                    G_t[k] = Gt_; G_q[k] = Gq_; pTs[k] = Gt_[gT]; infos[k] = {'cb': np.zeros(3), 'act': 43}
                    continue
                w = mc.smoother(k / kA)
                cxy = root[k][:2] + e_end * w
                mode = 'front' if k < kS else 'cen'
                Gt_, Gq_, pT, info = S.place(k, refs[k], root[k], pl, mode, None if mode == 'front' else zt[k], cxy, Dsum[k], pT, vis_idx[k])
                G_t[k] = Gt_; G_q[k] = Gq_; pTs[k] = pT; infos[k] = info; cbz[k] = info['cb'][2]
        if zprof is None:
            zprof = np.interp(np.arange(n), [0, kS, kA, n - 1], [0.6, 0.6, zA, zA])
        run_keys(zprof)
        zS = cbz[kS - 1]; vS = (cbz[kS - 1] - cbz[kS - 2]) / DT
        nk = kA - (kS - 1)
        kind = np.array(['F'] * nk)
        for (side, k0, k1) in U.stances:
            kind[max(k0 - (kS - 1), 0):min(k1 - (kS - 1), nk)] = 'S'
        a, zz, vv, res = mc.solve_profile(nk, zS, vS, kind, P['amax'], {nk: zA}, {nk: vA})
        zprof = np.zeros(n); zprof[kS - 1:kA + 1] = zz
        S.dref = {'L': 0.0, 'R': 0.0}
        run_keys(zprof)
        for k in range(n):
            Rg_, pg_ = mc.group_world(C, G_t[k], G_q[k])
            for s_ in 'LR':
                hip_track[s_][k] = pg_[th_[s_]] * H + root[k]
        Dn = np.zeros_like(Delta)
        for i, (a_, b_, tm) in enumerate(mt):
            k = min(max(mk[i], 0), n - 1)
            Rg_, pg_ = mc.group_world(C, G_t[k], G_q[k]); Pt_, Pq_, Ps_ = refs[k][2], refs[k][3], refs[k][4]
            cs = []
            for s_ in (a_, b_):
                ii = C.pidx_stage[s_]; Rw_, pw_ = mc.part_world(C, Rg_, pg_, Pt_, Pq_, Ps_, ii)
                cs.append(mc.centroid_of(C, Rw_, pw_, ii) * H)
            Dn[i] = cs[1] - cs[0]
        out = dict(zprof=zprof, a=a, res=res, zS=zS, vS=vS, zA=zA, vA=vA, Delta=Dn.copy(), locks=locks, infos=infos)
        if verbose:
            dm = {s_: max(abs(infos[k].get('deficit_' + s_, 0)) for k in range(U.n_rise)) for s_ in 'LR'}
            print('unfold pass', ps, 'res', round(res, 5), 'zS', round(zS, 3), 'vS', round(vS, 2), 'zA', round(zA, 3), 'a max g', round(a.max() / G, 3),
                  'deficit', {k_: round(v_, 3) for k_, v_ in dm.items()}, 'Delta cm', np.round(Dn * 100, 1).tolist())
        Delta = Dn
    clip = mc.Clip('A_UnfoldRun', n, C)
    clip.root = root; clip.Gt = G_t.copy(); clip.Gq = G_q.copy()
    for k in range(n):
        clip.Pt[k], clip.Pq[k], clip.Ps[k] = refs[k][2], refs[k][3], refs[k][4]
        clip.vis[k, vis_idx[k]] = True; clip.L[k] = refs[k][5]
    clip.info = out; clip.builder = U
    return clip


def unfold_meta(clip, E, name='A_UnfoldRun'):
    U = clip.builder; n = clip.n
    ff = {'L': [], 'R': []}
    for (s, k0, k1) in U.stances:
        ff[s].append([k0, k1])
    # A_Run run-out stances (exact A_Run after the apex key)
    for c in range(0, U.P['n_runout'] // 92 + 1):
        for s, a, b in (('L', E.k_run_tdL, E.k_run_loL), ('R', E.k_run_tdR, E.k_run_loR)):
            k0 = U.k_apex + (a + 92 - 80) % 92 + 92 * c; k1 = k0 + (b - a)
            if k1 < n:
                ff[s].append([k0, k1])
    sw = next((k for k in range(n) if set(E.C.stage[clip.vis[k]].tolist()) == {43}), n - 1)
    ev = [dict(t=0.0, name='unfold_start'), dict(t=0.0, name='tuck'), dict(t=round(U.k_S * DT, 5), name='foot_strike'),
          dict(t=round(sw * DT, 5), name='switch_t')]
    ev += [dict(t=round(k0 * DT, 5), name='footstep', side=s) for s in ff for (k0, k1) in ff[s]]
    return dict(name=name, kind='unfold', v_c=E.v, events=sorted(ev, key=lambda e: e['t']), foot_flat=ff, k_fold_start=0,
                k_lower_start=None, k_car=None, run_k0=None, end_run_k=(80 + (n - 1 - U.k_apex)) % 92,
                axle={w: a.tolist() for w, a in E.axle.items()}, window_s=round(U.k_11 * DT, 4),
                slide_carriers=[], params={k: (list(v) if isinstance(v, tuple) else v) for k, v in U.P.items()})
