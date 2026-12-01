"""round 8b (recheck7_b major 3, 'loose-looking parts' in the middle 0.33 s): tidy moves for named mid-stage part clusters while
their stage is the ONLY stage shown, with zero offset on every swap-overlap key (the chain's swap match is untouched, SWAPC /
the hand-over fade see the chain's own poses; one solid overlap key per swap is kept).

Spec (car_master --tidy or env P10_TIDY): entries separated by ';', each  <stage>:<part+part+..>:<mode>[:<amount>[:air]]
(air: the robot stage's air run too, from take-off (fold) and until the foot strike (unfold); airF: the fold's only; airU: the
unfold's only; see windows)
  in    the cluster slides toward its stage's core along world X (lateral, the chase view's left-right) by <amount> (0..1) of
        its centroid's distance outside the core's p10..p90 box (the core = the stage's shown parts minus every tidy cluster)
  inT   as in, the core = the stage's TORSO-group parts only (a limb pulled in against the chest)
  fold  the cluster (a flat blade, e.g. a scissor door on the forearm) turns about the world forward axis (Y) through its hinge
        (its contact patch with the stage at the window start) so the direction from there to its outer edge points UP along the body side (a door against the side),
        x <amount>
  even  the cluster's motion relative to the TORSO group is spread evenly over the window (smoothstep between its relative
        poses at the window ends): no burst, so no motion-blur smear
Weight per key: 0 on the window ends (the last key of the swap into the stage, the first key of the swap out of it), smoothstep
up over `ramp` keys, held, smoothstep down (ramp = min(P10_TIDY_RAMP (4), half the window)). The same spec serves the fold and,
reversed in time, the unfolds (windows come from each clip's own shown stages)."""
import os
import numpy as np
import master_core as mc
from master_core import H

RAMP = float(os.environ.get('P10_TIDY_RAMP', '4'))


def parse(spec):
    out = []
    for e in (spec or '').split(';'):
        e = e.strip()
        if not e:
            continue
        f = e.split(':')
        out.append(dict(stage=int(f[0]), parts=f[1].split('+'), mode=f[2], amount=float(f[3]) if len(f) > 3 else 1.0,
                        air=f[4] if len(f) > 4 else ''))
    return out


def _sstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def windows(clip, C, s, air=False):
    """solo windows of stage s: (k_a, k_b) = the last overlap key before, the first overlap key after (both shown with a neighbour).
    air: also the end stages' air runs, one side bounded by the clip's take-off (fold: info k_to) or foot strike (unfold:
    info k_strike), so the robot's limbs can be tidied in the tug / before the landing"""
    n = clip['n']; shown = [set(int(x) for x in clip['stages'][k]) for k in range(n)]
    info = clip.get('info', {}) or {}
    out = []; k = 0
    while k < n:
        if shown[k] == {s}:
            k0 = k
            while k < n and shown[k] == {s}:
                k += 1
            ka, kb = k0 - 1, k
            ova = ka >= 0 and len(shown[ka]) >= 2; ovb = kb < n and len(shown[kb]) >= 2
            if ova and ovb:
                out.append((ka, kb))
            elif air in ('air', 'airF') and ovb and not ova and info.get('k_to') is not None and ka < int(info['k_to']) < kb - 4:
                out.append((int(info['k_to']), kb))
            elif air in ('air', 'airU') and ova and not ovb and info.get('k_strike') is not None and ka + 4 < int(info['k_strike']) <= n - 1:
                out.append((ka, int(info['k_strike'])))
        else:
            k += 1
    return out


def weight(k, ka, kb, ramp=None):
    r = min(RAMP if ramp is None else ramp, (kb - ka) / 2.0)
    return min(_sstep((k - ka) / r), _sstep((kb - k) / r))


def _world(C, clip, k, idx):
    R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
    Rw, pw = mc.part_world(C, R, p, clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], idx)
    return R, p, Rw, pw


def _pts(C, clip, k, idx, sub=2):
    _, _, Rw, pw = _world(C, clip, k, idx)
    return [v * H + clip['root'][k] for v in mc.verts_of(C, Rw, pw, idx, sub)]


def _apply_rigid(C, clip, k, idx, Rt, c):
    """world rigid move x -> Rt (x - c) + c (metres) of parts idx at key k, written into their locals"""
    R, p, Rw, pw = _world(C, clip, k, idx); root = clip['root'][k]
    for i, j in enumerate(idx):
        g = C.pg[j]
        pw2 = Rt @ pw[i] + (Rt @ (root - c) + c - root) / H
        A = R[g].T @ Rt @ R[g]
        q = mc.q_mul(mc.q_from_m(A), clip['Pq'][k, j])
        if k > 0 and np.dot(q, clip['Pq'][k - 1, j]) < 0:
            q = -q
        clip['Pq'][k, j] = q; clip['Pt'][k, j] = R[g].T @ (pw2 - p[g])


def _rel(C, clip, k, j, iT):
    """part j's world pose relative to the TORSO group at key k: (rotation, translation) in H units"""
    R, p, Rw, pw = _world(C, clip, k, np.array([j]))
    return R[iT].T @ Rw[0], R[iT].T @ (pw[0] - p[iT])


def _contact(C, clip, k, idx, s, link=0.04):
    """the cluster's contact patch with the rest of stage s at key k (its points within `link` m of another part of the stage,
    else its 5 % nearest), as a point in the first part's group frame (H units)"""
    X = np.concatenate(_pts(C, clip, k, idx, sub=1)); oth = np.array([j for j in C.pidx_stage[s] if j not in set(idx.tolist())])
    Y = np.concatenate(_pts(C, clip, k, oth, sub=2))
    d = np.empty(len(X))
    for i in range(0, len(X), 256):
        d[i:i + 256] = np.sqrt(((X[i:i + 256, None] - Y[None]) ** 2).sum(2).min(1))
    sel = d <= link
    if sel.sum() < 5:
        sel = d <= np.percentile(d, 5)
    pw_ = X[sel].mean(0)
    R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k]); g = C.pg[idx[0]]
    return R[g].T @ ((pw_ - clip['root'][k]) / H - p[g])


def _rotY(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


GUARD = float(os.environ.get('P10_TIDY_GUARD', '0.98')); GUARD_IT = 12


def _ratios(E, clip, idx, ka, kb):
    """F11's visible-vertex step ratio (to the bridged centroid's step, / the group's limit) of parts idx, per step k-1 -> k,
    k = ka .. kb + 1 (max over the parts); {} when the clip has no bridged track"""
    if 'bridged' not in clip:
        return {}
    C = E.C; cb = clip['bridged']; out = {}; prev = None
    for k in range(max(ka - 1, 0), min(kb + 2, clip['n'])):
        V = _pts(C, clip, k, idx, sub=2)
        if prev is not None:
            dc = cb[k] - cb[k - 1]
            out[k] = max(float(np.linalg.norm((v - pv) - dc, axis=1).max()) / E.lim_vert[C.gnames[C.pg[j]]] for j, v, pv in zip(idx, V, prev))
        prev = V
    return out


def tidy(E, clip, spec, rep_only=False):
    C = E.C; items = parse(spec); rep = []
    if not items:
        return rep
    name2j = {n: i for i, n in enumerate(C.pnames)}; iT = C.gi['TORSO']
    allt = {s: set() for s in set(it['stage'] for it in items)}
    for it in items:
        it['idx'] = np.array([name2j[n] for n in it['parts'] if n in name2j and int(C.stage[name2j[n]]) == it['stage']])
        allt[it['stage']] |= set(it['idx'].tolist())
    for it in items:
        s = it['stage']; idx = it['idx']
        if len(idx) == 0:
            continue
        for (ka, kb) in windows(clip, C, s, it.get('air')):
            bakT = clip['Pt'][ka:kb + 1, idx].copy(); bakQ = clip['Pq'][ka:kb + 1, idx].copy()
            base = _ratios(E, clip, idx, ka, kb); ws = {}; n_try = 0
            for attempt in range(GUARD_IT):
                n_try = attempt + 1
                clip['Pt'][ka:kb + 1, idx] = bakT; clip['Pq'][ka:kb + 1, idx] = bakQ
                core = np.array([j for j in C.pidx_stage[s] if j not in allt[s]])
                rel_a = rel_b = None; piv_loc = None; tip_loc = None
                if it['mode'] == 'even':
                    rel_a = {j: _rel(C, clip, ka, j, iT) for j in idx}; rel_b = {j: _rel(C, clip, kb, j, iT) for j in idx}
                mx = 0.0
                for k in range(ka + 1, kb):
                    w = weight(k, ka, kb) * it['amount'] * ws.get(k, 1.0)
                    if w <= 0:
                        continue
                    if it['mode'] == 'even':
                        u = _sstep((k - ka) / float(kb - ka))
                        R, p, Rw, pw = _world(C, clip, k, idx)
                        for i, j in enumerate(idx):
                            Ra, ta = rel_a[j]; Rb, tb = rel_b[j]
                            qa = mc.q_from_m(Ra); qb = mc.q_from_m(Rb)
                            if np.dot(qa, qb) < 0:
                                qb = -qb
                            qr = (1 - u) * qa + u * qb; qr /= np.linalg.norm(qr)
                            Rr = mc.m_from_q(qr); tr = (1 - u) * ta + u * tb
                            Rw2 = R[iT] @ Rr; pw2 = p[iT] + R[iT] @ tr
                            g = C.pg[j]
                            # blend the even pose with the chain's by w (w = 1 inside the ramps)
                            q_new = mc.q_from_m(R[g].T @ Rw2 / clip['Ps'][k, j][None, :])
                            q_old = clip['Pq'][k, j]
                            if np.dot(q_new, q_old) < 0:
                                q_new = -q_new
                            qq = (1 - w) * q_old + w * q_new; qq /= np.linalg.norm(qq)
                            t_new = R[g].T @ (pw2 - p[g])
                            d = float(np.linalg.norm((t_new - clip['Pt'][k, j]) * H))
                            mx = max(mx, w * d)
                            clip['Pq'][k, j] = qq; clip['Pt'][k, j] = (1 - w) * clip['Pt'][k, j] + w * t_new
                        continue
                    X = np.concatenate(_pts(C, clip, k, idx)); Y = np.concatenate(_pts(C, clip, k, core, sub=3))
                    if it['mode'] in ('in', 'inT'):
                        if it['mode'] == 'inT':          # the core = the stage's TORSO parts only (arms in against the chest)
                            Y = np.concatenate(_pts(C, clip, k, np.array([j for j in core if C.pg[j] == iT]), sub=3))
                        lo, hi = np.percentile(Y[:, 0], [10, 90]); cx = X[:, 0].mean()
                        out = cx - min(max(cx, lo), hi)
                        d = -w * out
                        mx = max(mx, abs(d))
                        if d != 0:
                            R, p, Rw, pw = _world(C, clip, k, idx)
                            for i, j in enumerate(idx):
                                g = C.pg[j]; clip['Pt'][k, j] = clip['Pt'][k, j] + R[g].T @ (np.array([d, 0, 0]) / H)
                    elif it['mode'] == 'fold':
                        # pivot = where the cluster touches the rest of its stage at the window start (its hinge, carried in its
                        # group's frame: the blade turns on what holds it, COMP); the blade direction = pivot -> the mean of its
                        # outermost 10 % (lateral) points, its angle smoothed over +-2 keys (precomputed on the chain's pose)
                        Rg, pg_, _, _ = _world(C, clip, k, idx[:1]); g0 = C.pg[idx[0]]
                        if piv_loc is None:
                            piv_loc = _contact(C, clip, ka, idx, s)
                            acur = {}
                            for k2 in range(ka + 1, kb):
                                R2, p2, _, _ = _world(C, clip, k2, idx[:1])
                                pv2 = (p2[g0] + R2[g0] @ piv_loc) * H + clip['root'][k2]
                                X2 = np.concatenate(_pts(C, clip, k2, idx)); Y2 = np.concatenate(_pts(C, clip, k2, core, sub=3))
                                sg2 = np.sign(X2[:, 0].mean() - Y2[:, 0].mean()) or 1.0
                                lat2 = (X2[:, 0] - Y2[:, 0].mean()) * sg2
                                dv2 = X2[lat2 >= np.percentile(lat2, 90)].mean(0) - pv2
                                acur[k2] = np.arctan2(dv2[0], dv2[2])
                            ks_ = sorted(acur); un = np.unwrap([acur[x] for x in ks_])
                            sm = {x: float(np.mean(un[max(0, i - 2):i + 3])) for i, x in enumerate(ks_)}
                        piv = (pg_[g0] + Rg[g0] @ piv_loc) * H + clip['root'][k]
                        a_cur = (sm[k] + np.pi) % (2 * np.pi) - np.pi     # rotY(-a_cur) maps the blade direction onto +Z (up)
                        aa = abs(np.degrees(a_cur))                # a blade already pointing down along the side (> 150 deg) is left
                        fac = 1.0 if aa <= 120 else max(0.0, (150 - aa) / 30.0)
                        ang = -a_cur * w * fac
                        mx = max(mx, abs(np.degrees(ang)))
                        _apply_rigid(C, clip, k, idx, _rotY(ang), piv)
                r = _ratios(E, clip, idx, ka, kb)
                over = [k for k in r if r[k] > max(GUARD, base.get(k, 0.0) + 0.005)]
                if not over:
                    break
                for k in over:
                    for kk in (k - 1, k):
                        ws[kk] = ws.get(kk, 1.0) * 0.8
            rep.append(dict(stage=s, parts=it['parts'], mode=it['mode'], amount=it['amount'], window=[int(ka), int(kb)], tries=n_try,
                            scaled={int(k): round(v, 3) for k, v in sorted(ws.items())},
                            max_move=round(float(mx * (100 if it['mode'] in ('in', 'inT') else 1)), 1),
                            unit='cm' if it['mode'] in ('in', 'inT') else ('deg' if it['mode'] == 'fold' else 'H')))
    return rep


def _nearest_vec(A, B):
    """(distance, vector from A's closest point to B's closest point) between point sets (metres)"""
    best = (np.inf, None)
    for i in range(0, len(A), 256):
        D = ((A[i:i + 256, None] - B[None]) ** 2).sum(2)
        a, b = np.unravel_index(np.argmin(D), D.shape)
        if D[a, b] < best[0]:
            best = (D[a, b], B[b] - A[i + a])
    return float(np.sqrt(best[0])), best[1]


def comp_close(E, clip, k0=0, iters=3, target=0.012, spread=3, rep=None):
    """round 8b (COMP <= 2 cm, literal on the clip as shown): every detached cluster of a shown stage whose gap exceeds its gap at
    the stage's own key by more than `target` (m) slides toward the rest of its stage along the nearest-point vector by the
    excess - target, spread over +-`spread` keys (linear taper) so the move is smooth; iterated. Fixes P10-added and chain-own
    detachments alike (both are judged literally). Returns a report list."""
    import clip_rules_car as cr
    C = E.C; rep = [] if rep is None else rep
    P = cr.Poser(clip, C)
    for it in range(iters):
        P.cache = {}
        g = cr.comp_gate(P, E.CG, list(range(k0, clip['n'])))
        fails = [f for f in g['fails_all'] if f['excess_cm'] > target * 100]
        if not fails:
            break
        need = {}                                   # (k, part index) -> world vector (m)
        name2j = {n: i for i, n in enumerate(C.pnames)}
        for f in g['fails_all']:
            if f['excess_cm'] <= target * 100:
                continue
            k = f['k']; s = f['stage']
            idx_s = [j for j in P.vis_idx(k) if C.stage[j] == s]
            X = {int(j): v[::max(1, len(v) // cr.NPP)] for j, v in zip(idx_s, P.verts(k, np.array(idx_s)))}
            comps = cr.components(X)
            hit = [cpt for cpt in comps[1:] if set(C.pnames[j] for j in cpt[:6]) == set(f['parts']) or
                   set(f['parts']) <= set(C.pnames[j] for j in cpt)]
            if not hit:
                continue
            cpt = hit[0]
            A = np.concatenate([X[j] for j in cpt]); B = np.concatenate([X[j] for j in X if j not in cpt])
            d, v = _nearest_vec(A, B)
            if v is None or d <= 0:
                continue
            mv = v / d * (f['excess_cm'] / 100.0 - target)
            for dk in range(-spread, spread + 1):
                kk = k + dk
                if kk < k0 or kk >= clip['n']:
                    continue
                w = 1.0 - abs(dk) / (spread + 1.0)
                for j in cpt:
                    cur = need.get((kk, j))
                    cand = w * mv
                    if cur is None or np.linalg.norm(cand) > np.linalg.norm(cur):
                        need[(kk, j)] = cand
            rep.append(dict(iter=it, k=int(k), stage=int(s), parts=f['parts'], excess_cm=f['excess_cm'], move_cm=round(float(np.linalg.norm(mv)) * 100, 1)))
        bykey = {}
        for (k, j), v in need.items():
            bykey.setdefault(k, []).append((j, v))
        for k, lst in bykey.items():
            R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
            for j, v in lst:
                clip['Pt'][k, j] = clip['Pt'][k, j] + R[C.pg[j]].T @ (v / H)
    return rep
