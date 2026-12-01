"""unfold_hop.py (lambo_p10_cont) - A_UnfoldRun_L/_R as the fold's mirror: the rolling car kicks up, unfolds in the air and
lands already running (JC P58 default "rolling car -> robot lands running", made quick and natural like JC's P61 fold).

Why a hop: the car's centroid is 0.58 m over the road, the running robot's 2.45 m. A support that keeps the chain's own part
layout (no re-posed legs, so mid1 / mid2 never come apart) can only be the car itself on its rear tyres: a wheelie, capped at
~18 deg by the tail (the centroid reaches ~1.0 m). The chain needs ~0.9 s at the jet's step limits, so the rest of the rise
and the whole unfold happen in a ballistic flight, like the fold. Keys at 120 fps, t = k / 120, root (0, -v t, 0) on the road:

  0 .. k_hold        A_CarPose (rolling)
  k_hold .. k_lo     KICK: the car stays in its car layout (L 94), pitches nose-up about its rear tyres (rigid, both rear tyres
                     on the road, rolling), the centroid rises on a support law a(u) = -g u^2 + u (1 - u)(c0 + c1 u) from rest to
                     (z_lo, v_lo); the support ends at a = -g (lift-off = the rear tyres leave the road)
  k_lo .. k_td       AIR: ballistic bridged centroid (a_z = -g, horizontal offset constant); the reversed chain (L 94 -> 11)
                     plays on a demand-shaped warp; the kick's pitch unwinds; after the 41>43 swap (robot alone) every group
                     blends into A_Run's pre-strike pose (the strike leg reaching forward)
  k_td               foot strike = A_Run's touchdown of the strike foot (event foot_strike)
  k_td .. k_to       LANDING STANCE: A_Run's stance stretched to n_s keys, the strike sole planted (IK, toe pivot heel raise),
                     the bridged centroid on a ground-reaction law F = u (1 - u)(a + b u) >= 0 from the landing (z_td, vz_land)
                     to A_Run's own toe-off (z, vz); the swap steps (D46, anchored at the car end) are spread over this stance
  k_to ..            A_Run verbatim for one cycle (last key = A_Run's toe-off key = the junction)
"""
import math
import numpy as np
import master_core as mc
import fold_jump as fj
from master_core import DT, G, H

UNFOLD_DEFAULT = dict(p_kick=8.0, p_land=1.0, hold=0.04, L_kick=94.0, T_torso=0.45, z1_drop=0.3, z2_drop=0.3, z2_up=0.0, ik_blend_keys=12, dz_td=0.15, a_sq=0.9, T_squat=0.15, theta=17.5, T_push=0.13, T_f=1.05, n_s=21, c_tail=0.15, swap_wait=3.0, T_pd=0.35,
                      beta=0.0, floor=0.0, boost=None, heel_deg=40.0, heel_from=0.5, tug_ramp=0.5, a_up=6.5 * G)


def support_profile(z0, v0, z1, v1, T, f0=None, p=1.0, n=2001):
    """ground reaction F(u) = (1 - u^p)(f0 + a u + b u^2) (m/s^2, >= 0 wanted) taking the centroid from (z0, v0) to (z1, v1) in
    T with a_z = F - g; F(1) = 0 (the contact leaves); p > 1 keeps the force up until late (a flatter push, lower peak);
    f0 given (g: resting on the tyres) or chosen in [0, 8 g] for the lowest peak with F >= 0.  Returns (u, F, z, vz, f0)"""
    us = np.linspace(0, 1, n); w = 1 - us ** p
    def I(f):
        return float(np.trapezoid(f, us))
    r1 = (v1 - v0) / T + G; r2 = (z1 - z0 - v0 * T) / (T * T) + G / 2
    B = [w * us, w * us * us]
    A = np.array([[I(B[0]), I(B[1])], [I((1 - us) * B[0]), I((1 - us) * B[1])]])
    i0, i1 = I(w), I((1 - us) * w)

    def solve(f):
        a, b = np.linalg.solve(A, [r1 - f * i0, r2 - f * i1])
        return w * (f + a * us + b * us * us)
    if f0 is None:
        best = None
        for f in np.linspace(0, 12 * G, 481):
            F = solve(f); sc = (F.min() < -1e-9, -F.min() if F.min() < -1e-9 else F.max())
            if best is None or sc < best[0]:
                best = (sc, f)
        f0 = best[1]
    F = solve(f0)
    acc = F - G
    vz = v0 + np.concatenate([[0], np.cumsum(0.5 * (acc[1:] + acc[:-1]) * np.diff(us) * T)])
    z = z0 + np.concatenate([[0], np.cumsum(0.5 * (vz[1:] + vz[:-1]) * np.diff(us) * T)])
    return us, F, z, vz, f0


def _rear_ids(E, idx):
    C = E.C
    return [j for j in idx if C.gnames[C.pg[j]] in ('RWHEEL_L', 'RWHEEL_R')]


def pitch_table(E, L=94.0, th_max=24.0):
    """car layout pitched nose-up by th about the world X axis, placed on its rear tyres: centroid height (m) and the lowest
    other vertex above the rear-tyre contact (m), per th (deg) (memoised on E)"""
    key = (round(float(L), 6), float(th_max))
    cache = E.__dict__.setdefault('_pitch_cache', {})
    if key not in cache:
        cache[key] = _pitch_table(E, L, th_max)
    return cache[key]


def _pitch_table(E, L, th_max):
    C = E.C
    Gt, Gq, Pt, Pq, Ps = E.lab_pose(L); Gq = E.strip_spin(Gq)
    idx = C.pidx_stage[32]
    R, p, Rw, pw = E.world(Gt, Gq, Pt, Pq, Ps, idx)
    V = mc.verts_of(C, Rw, pw, idx, 2); cen = mc.centroid_of(C, Rw, pw, idx) * H
    rw = np.concatenate([v for j, v in zip(idx, V) if C.gnames[C.pg[j]] in ('RWHEEL_L', 'RWHEEL_R')]) * H
    ot = np.concatenate([v for j, v in zip(idx, V) if C.gnames[C.pg[j]] not in ('RWHEEL_L', 'RWHEEL_R')]) * H
    ths = np.arange(0.0, th_max + 1e-9, 0.25); zc = []; clr = []
    for th in ths:
        Rm = fj.Rx(-math.radians(th)); zr = (rw @ Rm.T)[:, 2].min()
        zc.append(float((Rm @ cen)[2] - zr)); clr.append(float((ot @ Rm.T)[:, 2].min() - zr))
    return ths, np.array(zc), np.array(clr)


def build_unfold_hop(E, strike='R', **kw):
    """two passes: the swap steps (D46, which set the bridged touchdown height) are measured on the first pass's final air
    poses (the kick's pitch still unwinds at the first swaps) and fixed for the second"""
    c1 = _build(E, strike, **dict(kw, S_fix=None))
    c2 = _build(E, strike, **dict(kw, S_fix=np.array(c1['info']['steps_final_m'])))
    return c2


def _build(E, strike='R', **kw):
    P = dict(UNFOLD_DEFAULT); P.update(kw)
    C = E.C; v = E.v; nr = E.nrun
    td_a, to_a = E.ff[strike]
    other = 'L' if strike == 'R' else 'R'
    td2 = E.ff[other][0]; td2 = td2 + nr if td2 < to_a else td2       # the second foot's strike after the landing stance
    to2 = E.ff[other][1]; to2 = to2 + nr if to2 < td2 else to2
    k_hold = int(round(P['hold'] / DT)); k_sq = k_hold + int(round(P['T_squat'] / DT)); k_lo = k_sq + int(round(P['T_push'] / DT))
    k_td = k_lo + int(round(P['T_f'] / DT))
    # from the strike on, A_Run's own timing: stance 1 (strike foot), A_Run's flight, stance 2 (other foot); the robot body
    # settles from the landing to A_Run's own height over both stances (each absorbs part of the drop)
    k_to1 = k_td + (to_a - td_a); k_td2 = k_td + (td2 - td_a); k_to = k_td + (to2 - td_a); n = k_to + nr + 1
    t_us, t_sq, t_lo, t_td, t_to = k_hold * DT, k_sq * DT, k_lo * DT, k_td * DT, k_to * DT
    t_to1, t_td2 = k_to1 * DT, k_td2 * DT
    T_sq, T_push, T_f, T_s = t_sq - t_us, t_lo - t_sq, t_td - t_lo, t_to1 - t_td
    T_s2, T_fl2 = t_to - t_td2, t_td2 - t_to1

    def ta(k):                                   # A_Run time of key k (A_Run's own timing from the strike)
        return td_a + (k - k_td)

    # ---------------------------------------------------------------- A_Run's own states (actual visible centroid)
    def run_cen(t_a, t_clip):
        Gt, Gq = E.run_pose(t_a)
        return E.centroid(Gt, Gq, *E.Prob, C.pidx_stage[43]) * H + np.array([0, -v * t_clip, 0])
    def run_state(k):                            # A_Run's own centroid (world at the clip's root) and velocity at key k
        c = run_cen(ta(k), k * DT)
        return c, (run_cen(ta(k) + 0.5, (k + 0.5) * DT) - run_cen(ta(k) - 0.5, (k - 0.5) * DT)) / DT
    c_td, _ = run_state(k_td); c_to, v_to = run_state(k_to); c_to1, v_to1 = run_state(k_to1); c_td2, _ = run_state(k_td2)
    off_td = c_td[:2] - [0, -v * t_td]
    # ---------------------------------------------------------------- the kick (pitch about the rear tyres, car layout)
    ths, zc_tab, clr_tab = pitch_table(E, P['L_kick'])        # the car layout at the lift-off lab frame
    th_lo = float(P['theta'])
    assert np.interp(th_lo, ths, clr_tab) >= 0.0, 'the tail would touch the road at this pitch'
    c_car = float(pitch_table(E, 94.0, 0.0)[1][0]); z_lo = float(np.interp(th_lo, ths, zc_tab))
    # bridged (car end anchor) centroid at the touchdown: A_Run's actual minus the swap steps (spread over the stance)
    meets = [(b_, a_, L) for (a_, b_, L) in C.MEET][::-1]
    v_lo = (c_td[2] - 0.0 - z_lo + 0.5 * G * T_f * T_f) / T_f     # z_td (bridged) fixed below once the steps are known
    # ---------------------------------------------------------------- flight warp (reversed chain)
    t_c = t_td - P['c_tail']
    W = fj.Warp(E, t_lo, t_c, P['L_kick'], 11.0, P['beta'], P['floor'], (11.0, 11.0), P['boost'])
    meets_k = [(a_, b_, int(round(W.t_of(Lm) / DT))) for (a_, b_, Lm) in meets]
    k43 = meets_k[-1][2]
    k_b0 = k43 + 2 + int(P['swap_wait']); t_b0 = k_b0 * DT
    clip = fj.new_clip(E, n, f'A_UnfoldRun_{strike}')
    clip['stages'], clip['act'] = fj.stage_sets(n, meets_k, 32)
    fj.set_vis(E, clip)
    # ---------------------------------------------------------------- poses (TORSO translation placed later)
    def L_kick_of(t):                            # the chain already starts on the tyres: 94 -> L_kick, easing in
        if t <= t_us:
            return 94.0
        return 94.0 - (94.0 - P['L_kick']) * min((t - t_us) / (t_lo - t_us), 1.0) ** 2
    iT = E.iT
    th_k = np.zeros(n)
    for k in range(n):
        t = k * DT
        if k >= k_td:
            Gt, Gq = E.run_pose(ta(k)); Pt, Pq, Ps = E.Prob; L = 11.0
            Gq = E.strip_spin(Gq.copy())
        elif k <= k_lo:
            L = L_kick_of(t)
            Gt, Gq, Pt, Pq, Ps = E.lab_pose(L); Gq = E.strip_spin(Gq.copy())
        else:
            L = W(t)
            Gt, Gq, Pt, Pq, Ps = E.lab_pose(L); Gq = E.strip_spin(Gq.copy())
            # the kick's pitch unwinds in the air (the chain's own body turn takes over)
            th_k[k] = th_lo * (1 - mc.smoothstep((t - t_lo) / P['T_pd']))
            if k >= k_td - int(round(P['T_torso'] / DT)):
                # the body's own turn into A_Run's lean (a rigid turn of everything: no part relation changes, so it may
                # start before the last swap)
                Gr, Qr = E.run_pose(ta(k)); Qr = E.strip_spin(Qr.copy())
                xt = (t - (t_td - P['T_torso'])) / P['T_torso']
                Gq[iT] = fj.slerp(Gq[iT], Qr[iT], fj.tug(xt, P['tug_ramp']))
            if k >= k_b0:
                Gr, Qr = E.run_pose(ta(k)); Qr = E.strip_spin(Qr.copy())
                xb = (t - t_b0) / max(t_td - t_b0, 1e-6)
                wb = fj.tug(xb, P['tug_ramp']); wt = fj.tug(xb / 0.7, P['tug_ramp'])
                for gi in range(C.NG):
                    if gi == E.iW or gi == iT:
                        continue
                    Gq[gi] = fj.slerp(Gq[gi], Qr[gi], wb); Gt[gi] = Gt[gi] + (wt if gi != iT else wb) * (Gr[gi] - Gt[gi])
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq; clip['Pt'][k] = Pt; clip['Pq'][k] = Pq; clip['Ps'][k] = Ps; clip['L'][k] = L
        clip['root'][k] = [0, -v * t, 0]
    # kick pitch (solved per key from the support law below) and the air residual: a world pre-rotation of the TORSO
    # ---------------------------------------------------------------- swap steps (bridged, car-end anchor) -> touchdown target
    cb0, steps = fj.bridged_rel(E, clip, meets_k, anchor='first')
    S = (np.sum(steps, axis=0) * H) if steps else np.zeros(3)       # robot actual = bridged + S
    if P.get('S_fix') is not None:                                   # second pass: the steps of the final (pitched) air poses
        S = np.asarray(P['S_fix'])
    z_td_b = c_td[2] - S[2] - P['dz_td']           # the strike can land lower than A_Run's (knee bent, a softer landing)
    v_lo = (z_td_b - z_lo + 0.5 * G * T_f * T_f) / T_f
    vz_land = v_lo - G * T_f
    # the kick: ground reaction from resting on the tyres (F(0) = g) to lift-off (F(1) = 0), (c_car, 0) -> (z_lo, v_lo)
    # (after a squat: the body sinks `squat` on its suspension, rest to rest, the wheels stay on the road)
    # squat = a countermovement: the body sinks on its suspension with a = -a_sq sin^2(pi t / 2 T_sq) (never faster than g)
    # and the kick starts while it is still sinking (the suspension then bottoms and throws the car up)
    tq = np.linspace(0, T_sq, 401); aq = -P['a_sq'] * G * np.sin(np.pi * tq / (2 * T_sq)) ** 2
    vq = np.concatenate([[0], np.cumsum(0.5 * (aq[1:] + aq[:-1]) * np.diff(tq))])
    zq = c_car + np.concatenate([[0], np.cumsum(0.5 * (vq[1:] + vq[:-1]) * np.diff(tq))])
    uk, Fk, zk, vk, f_kick = support_profile(float(zq[-1]), float(vq[-1]), z_lo, v_lo, T_push, p=P['p_kick'])
    sq_acc = P['a_sq'] * G
    squat_depth = float(c_car - min(zq.min(), zk.min()))

    def z_kick(u):
        return float(np.interp(u, uk, zk))
    # landing: stance 1 from (z_td_b, vz_land) to (z1, vz1), ballistic over A_Run's flight, stance 2 to A_Run's toe-off (z, vz);
    # (z1, vz1) chosen for the lowest peak ground reaction of the two stances (both >= 0), the second strike no lower than
    # A_Run's own by 2 cm (its swing foot then clears the road)
    z_to_b = c_to[2]; vz_to = float(v_to[2])
    best = None
    for z1 in np.arange(c_to1[2] - P['z1_drop'], c_to1[2] + 0.101, 0.01):
        for vz1 in np.arange(-1.0, 3.01, 0.1):
            z2 = z1 + vz1 * T_fl2 - 0.5 * G * T_fl2 * T_fl2; vz2 = vz1 - G * T_fl2
            if z2 < c_td2[2] - P['z2_drop'] or z2 > c_td2[2] + P['z2_up']:
                continue                     # (higher than A_Run's own and the reaching leg runs out of length)
            r1 = support_profile(z_td_b, vz_land, z1, vz1, T_s, p=P['p_land'], n=401)
            r2 = support_profile(z2, vz2, z_to_b, vz_to, T_s2, p=P['p_land'], n=401)
            bad = max(-r1[1].min(), -r2[1].min(), 0.0)
            sc = (bad > 1e-6, bad if bad > 1e-6 else max(r1[1].max(), r2[1].max()))
            if best is None or sc < best[0]:
                best = (sc, float(z1), float(vz1), float(z2), float(vz2))
    _, z1, vz1, z2, vz2 = best
    us, Fu, z_g, vz_g, f_imp = support_profile(z_td_b, vz_land, z1, vz1, T_s, p=P['p_land'])
    us2, Fu2, z_g2, vz_g2, f_imp2 = support_profile(z2, vz2, z_to_b, vz_to, T_s2, p=P['p_land'])
    # ---------------------------------------------------------------- targets (bridged centroid, world)
    car_off = np.zeros(2)                     # A_CarPose: centroid (0, 0, c_car) over the root
    off_f = off_td - S[:2]                    # the flight's constant (bridged) offset: A_Run's touchdown minus the swap steps
    tgt = np.zeros((n, 3))
    for k in range(k_to + 1):
        t = k * DT
        if k <= k_hold:
            tgt[k] = [car_off[0], -v * t + car_off[1], c_car]
        elif k <= k_sq:
            u = (t - t_us) / T_sq
            tgt[k] = [car_off[0], -v * t + car_off[1], float(np.interp(t - t_us, tq, zq))]
        elif k <= k_lo:
            u = (t - t_sq) / T_push
            off = fj.hermite(car_off, np.zeros(2), off_f, np.zeros(2), u)
            tgt[k] = [off[0], -v * t + off[1], z_kick(u)]
        elif k <= k_td:
            tau = t - t_lo
            tgt[k] = [off_f[0], -v * t + off_f[1], z_lo + v_lo * tau - 0.5 * G * tau * tau]
        else:
            # xy: A_Run's own path, the swap steps' xy spread out over stance 1 (D46); z: the two stances + A_Run's flight
            c_r, _ = run_state(k)
            w1 = mc.smoothstep((t - t_td) / T_s)
            xy = c_r[:2] - (1 - w1) * S[:2]
            if k <= k_to1:
                z = float(np.interp((t - t_td) / T_s, us, z_g))
            elif k < k_td2:
                tau = t - t_to1; z = z1 + vz1 * tau - 0.5 * G * tau * tau
            else:
                z = float(np.interp((t - t_td2) / T_s2, us2, z_g2))
            tgt[k] = [xy[0], xy[1], z]
    # ---------------------------------------------------------------- kick: the car layout on its tyres, centroid exactly on z_kick
    # (rigid pitch th about the rear tyres; before that the squat: the body down `dip` on its suspension, every wheel group
    # back up so the four tyres stay on the road); Newton on th / dip against the real centroid
    rear = _rear_ids(E, C.pidx_stage[32])
    slope = np.gradient(zc_tab, ths)
    dip = np.zeros(n)

    def pose_kick(k, th, dp):
        Gt, Gq, Pt_, Pq_, Ps_ = E.lab_pose(float(clip['L'][k])); Gq = E.strip_spin(Gq.copy()); Rm = fj.Rx(-math.radians(th))
        Gq[iT] = mc.q_mul(fj.qm(Rm), Gq[iT]); Gt[iT] = Rm @ Gt[iT]
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq
        c = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[32])
        fj.place_torso(E, clip, k, tgt[k], c)
        _, _, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], rear)
        zr = min(float(vv[:, 2].min()) for vv in mc.verts_of(C, Rw, pw, rear))
        clip['Gt'][k, iT, 2] -= zr
        if dp > 0:
            clip['Gt'][k, iT, 2] -= dp / H
            R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
            for w in fj.WHEELS:
                gi = C.gi[w]; clip['Gt'][k, gi] += R[C.gpar[gi]].T @ np.array([0, 0, dp / H])
        c = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[32])
        return float(c[2] * H + clip['root'][k, 2])
    kick_err = 0.0
    for k in range(0, k_lo + 1):
        zt = float(tgt[k, 2])
        thL, zcL, _ = pitch_table(E, float(clip['L'][k]), 20.0)
        z0L = float(zcL[0])
        dp = float(max(z0L - zt, 0.0)); th = float(np.interp(max(zt, z0L), zcL, thL))
        for it in range(8):
            z = pose_kick(k, th, dp); err = zt - z
            if abs(err) < 2e-6:
                break
            if dp > 0 or (th <= 0 and err < 0):
                dp = max(dp - err / 0.85, 0.0)
            else:
                th = max(th + err / max(float(np.interp(th, thL, np.gradient(zcL, thL))), 1e-3), 0.0)
        th_k[k] = th; dip[k] = dp; kick_err = max(kick_err, abs(zt - pose_kick(k, th, dp)))
    for k in range(k_lo + 1, k_td):
        if th_k[k]:
            clip['Gq'][k, iT] = mc.q_mul(fj.qm(fj.Rx(-math.radians(th_k[k]))), clip['Gq'][k, iT])
            clip['Gt'][k, iT] = fj.Rx(-math.radians(th_k[k])) @ clip['Gt'][k, iT]
    cb, _ = fj.bridged_rel(E, clip, meets_k, anchor='first')
    for k in range(k_lo + 1, k_td + 1):
        fj.place_torso(E, clip, k, tgt[k], cb[k])
    # ---------------------------------------------------------------- landing stance: strike sole planted (IK), D46 spread
    # The strike foot replays A_Run's own stance foot (its world path: heel strike, flat, toe-off) on A_Run's stretched stance
    # time, shifted so that it coincides with A_Run's at the toe-off key: the stance ends exactly in A_Run's toe-off pose
    # (junction 0) whatever its length; a stance longer than A_Run's (n_s > 21 keys) reaches forward at the strike by
    # (n_s - 21) v / 120.
    shift = clip['root'][k_td] - np.array([0, -v * td_a * DT, 0])
    ik_def = []
    legs = {sd: (C.gi['THIGH_' + sd], C.gi['SHIN_' + sd], C.gi['FOOT_' + sd]) for sd in 'LR'}

    def run_foot(ta_, gF):
        Gr_, Qr_ = E.run_pose(ta_); Qr_ = E.strip_spin(Qr_.copy())
        R_, p_ = mc.group_world(C, Gr_, Qr_)
        return R_[gF], p_[gF] * H + np.array([0, -v * ta_ * DT, 0]) + shift
    nb = int(P['ik_blend_keys'])

    def w_ik(sd, k):                             # 1 on the planted stance, eased in / out over nb keys around it
        a, b = (k_td, k_to1) if sd == strike else (k_td2, k_to)
        if a <= k <= b:
            return 1.0
        if k < a:
            return float(mc.smoothstep(1 - (a - k) / nb)) if sd == other else 0.0
        return float(mc.smoothstep(1 - (k - b) / nb)) if sd == strike else 0.0
    d_prev = {'L': 0.0, 'R': 0.0}
    # from the strike to the junction the planted foot of each stance follows A_Run's own WORLD foot path by leg IK (the
    # body settles lower than A_Run's, the knee takes it, the sole stays A_Run's); the swing leg keeps A_Run's own swing
    for k in range(k_td, k_to + 1):
        t = k * DT
        spread = (1 - mc.smoothstep((t - t_td) / T_s)) * S / H if k <= k_to1 else np.zeros(3)
        tg_ = {sd: run_foot(ta(k), legs[sd][2]) for sd in 'LR'}
        R0 = {sd: (mc.m_from_q(clip['Gq'][k, legs[sd][0]]), mc.m_from_q(clip['Gq'][k, legs[sd][1]])) for sd in 'LR'}
        Q0 = {sd: tuple(clip['Gq'][k, g].copy() for g in legs[sd]) for sd in 'LR'}
        d_cur = dict(d_prev)
        dmax = 0.0
        for it in range(5):
            cr_ = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[43])
            fj.place_torso(E, clip, k, tgt[k], cr_ - spread)
            R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
            dmax = 0.0
            for sd in 'LR':
                gT, gS, gF = legs[sd]; Rf, a_t = tg_[sd]
                target = (a_t - clip['root'][k]) / H
                w = w_ik(sd, k)
                if w <= 0:
                    continue                       # the swing leg keeps A_Run's own swing (relative to the body)
                Rth, Rsh, d_new, dfc = mc.ik_leg(R[iT], p[iT], clip['Gt'][k, gT], clip['Gt'][k, gS], clip['Gt'][k, gF],
                                                 R0[sd][0], R0[sd][1], target, d_prev[sd])
                d_cur[sd] = d_new
                qT, qS, qF = fj.qm(Rth), fj.qm(Rsh), fj.qm((R[iT] @ Rth @ Rsh).T @ Rf)
                clip['Gq'][k, gT] = fj.slerp(Q0[sd][0], qT, w); clip['Gq'][k, gS] = fj.slerp(Q0[sd][1], qS, w)
                clip['Gq'][k, gF] = fj.slerp(Q0[sd][2], qF, w)
                if w >= 1:
                    dmax = max(dmax, float(dfc * H))
        cr_ = E.centroid(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], C.pidx_stage[43])
        fj.place_torso(E, clip, k, tgt[k], cr_ - spread)
        ik_def.append(dmax)
        d_prev = {sd: (d_cur[sd] if w_ik(sd, k) > 0 else 0.0) for sd in 'LR'}   # knee continuity (no flip between keys)
    gT, gS, gF = C.gi['THIGH_' + strike], C.gi['SHIN_' + strike], C.gi['FOOT_' + strike]
    feet = np.array([j for j in C.pidx_stage[43] if C.pg[j] == gF])
    _, _, Rw, pw = E.world(clip['Gt'][k_td], clip['Gq'][k_td], *E.Prob, feet)
    p_toe = np.array([0, 0, min(float(vv[:, 2].min()) for vv in mc.verts_of(C, Rw, pw, feet)) * H])
    sole_td = float(p_toe[2])
    # the strike leg reaches its (IK) touchdown pose in the air: blended in over the run blend window
    for k in range(k_b0, k_td):
        w2 = mc.smoothstep((k - k_b0) / max(k_td - k_b0, 1))
        for gi in (gT, gS, gF):
            clip['Gq'][k, gi] = fj.slerp(clip['Gq'][k, gi], clip['Gq'][k_td, gi], w2)
    cb, _ = fj.bridged_rel(E, clip, meets_k, anchor='first')
    for k in range(k_lo + 1, k_td):
        fj.place_torso(E, clip, k, tgt[k], cb[k])
    # A_Run verbatim after toe-off (its own centroid; the junction continuity is by design: z, vz, offset at k_to)
    # ---------------------------------------------------------------- bridged track (reported: car-end anchor, spread to 0)
    cbr, steps = fj.bridged_rel(E, clip, meets_k, anchor='first')
    cw = cbr * H + clip['root']
    for k in range(k_td, n):
        u = min(max((k * DT - t_td) / T_s, 0.0), 1.0)       # (stance 1)
        cw[k] = cw[k] + S * mc.smoothstep(u)                # bridged -> actual over the stance (D46 spread)
    clip['bridged'] = cw; clip['target'] = tgt; clip['meets_k'] = meets_k; clip['theta'] = th_k
    a_push_max = float(Fk.max()) - G; F_land = np.concatenate([Fu, Fu2])
    clip['info'] = dict(params=P, strike=strike, k_hold=k_hold, k_sq=k_sq, k_lo=k_lo, squat_m=squat_depth, squat_peak_g=sq_acc / G, kick_impact_g=float(f_kick / G), k_td=k_td, k_to=k_to, k_r=k_td, t_us=t_us, t_lo=t_lo,
                        t_td=t_td, t_to=t_to, t_r=t_td, t_strike=t_td, k_strike=k_td, k_j_run=int(to2 % nr), ta0=int(td_a), theta_lo=th_lo,
                        z_lo=z_lo, v_lo=v_lo, c_car=c_car, apex=z_lo + v_lo * v_lo / (2 * G), z_td=float(z_td_b), vz_land=float(vz_land),
                        T_push=T_push, T_f=T_f, T_s=T_s, push_peak_g=a_push_max / G, push_peak_ground_g=a_push_max / G + 1, push_F_min_g=float(Fk.min() / G), land_impact_g=float(f_imp / G), land2_peak_ground_g=float(Fu2.max() / G), land1_peak_ground_g=float(Fu.max() / G), z1=z1, vz1=vz1, z2=z2, vz2=vz2, k_to1=k_to1, k_td2=k_td2, k_j_run_note='second stance toe-off',
                        land_peak_ground_g=float(F_land.max() / G), land_F_min_g=float(F_land.min() / G),
                        meets_k=meets_k, k_b0=k_b0, swap_steps_cm=[(s_ * H * 100).round(2).tolist() for s_ in steps],
                        robot_offset_cm=(S * 100).round(2).tolist(), steps_final_m=((np.sum(steps, axis=0) * H) if steps else np.zeros(3)).tolist(), kick_z_err_mm=round(kick_err * 1000, 3), theta_max_deg=float(th_k.max()), ik_deficit_cm_max=round(max(ik_def) * 100, 2) if ik_def else 0.0, sole_td_cm=round(sole_td * 100, 2),
                        support_deficit_cm_max=0.0, warp=dict(need_keys=W.need_keys, keys=(t_c - t_lo) / DT),
                        a_max_g=a_push_max / G, a_min_g=-1.0)
    return clip


def build_unfold_tuned(E, strike='R', iters=20, target=0.95, **kw):
    """the flight warp tuned on the built clip's F11 ratios (as build_fold_tuned)"""
    import clip_rules_car as cr
    Ls = E.effort(11.0, 11.0)[0]
    boost = np.ones(len(Ls)); best = None; hist = []
    for it in range(iters + 1):
        clip = build_unfold_hop(E, strike, **dict(kw, boost=boost.copy()))
        i = clip['info']
        r = cr.step_series(E, clip, 1, i['k_to'] + 2)
        worst = float(r[i['k_lo'] + 1:i['k_td'] + 1].max()); hist.append(round(worst, 3))   # the warp's own range (the air)
        if best is None or worst < best[0]:
            best = (worst, clip)
        if worst <= target or it == iters:
            break
        for k in range(i['k_lo'] + 1, i['k_td']):
            if r[k] > target:
                La, Lb = clip['L'][k - 1], clip['L'][k]
                m = (Ls > min(La, Lb) - 0.25) & (Ls <= max(La, Lb) + 0.25)
                boost[m] *= min((r[k] / target) ** 0.7, 1.3)
    best[1]['info']['f11_feedback'] = dict(worst_per_iter=hist, kept=round(best[0], 3))
    best[1]['info']['params'] = dict(best[1]['info']['params'], boost='F11 feedback warp (f11_feedback)', S_fix=None)
    return best[1]
