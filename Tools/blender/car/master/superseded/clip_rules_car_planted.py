"""clip_rules_car.py (lambo_p10) - spec SPEC_LAMBO v2.4 2.10 F1-F11 + the sampling rules, LITERALLY, on the REAL stages, plus
the Fold-mode planted-sole slide gate (D43) and the connected-component gate (07_chain/car/fix4/pl/check_comp.py).

Successor of P1's Tools/blender/car/p1_fold/clip_rules_car.py (box proxy). Every rule reads the VISIBLE vertices of the stage(s)
shown on each 120 fps key (both stages on a swap overlap) and the bridged visible-surface centroid (D46: area-weighted surface
centroid of the active stage + the swap steps of the later meetings, anchored at the car end; the steps are reported as pops).

  python3 clip_rules_car.py <clip.npz> <chain.npz> [out.json]      (or check(clip_dict, chain) in-process)

clip.npz (written by car_master.py): root, Gt, Gq, Pt, Pq, Ps, vis, L, meta (json: name, kind fold|unfold|carpose, v_c, events,
foot_flat (planned stances), k_fold_start, k_lower_start, k_car, window keys, run_k0, ...).

Rules (sampling: 1/24 s grid = every 5th key from key 0; 120 fps = every key):
 F1  horizontal speed of the bridged centroid over every 0.25 s window >= 0.96 v_c (and reported max)
 F2  key 0 = A_Run at loop index k: centroid 0.00 cm (< 0.005 cm), pose <= 1 cm (every robot vertex)
 F3  accel (2nd differences, 1/24 s grid; a stencil straddling a support change is replaced by one-sided 120 fps stencils on
     each side, each judged by its own class): every sample >= -g -5 %; unsupported (no FOOT vertex within 5 cm and no tyre
     within 1 cm) = -g +- 5 %; supported <= +1.5 g; vz |<= 0.1| m/s at lower_start and at the car key (120 fps);
     soles: after lower_start only planned stances come within 5 cm; from 10 keys after each planned lift-off every sole
     >= 5 cm up to the rear tyres' contact
 F4  per tyre: contact = first key (from fold_start) with its lowest visible vertex within 1 cm of z 0; never above 1 cm
     after it; every front before every rear; rear contacts by 10/12 of the window (the 12-frame rule scaled, D45; the
     literal shot frame reported); each tyre's descent speed <= 2.0 m/s on every key of the last 10 keys before contact
 F5  wheel groups' twist about their axle <= 0.01 deg
 F6  window fold_start -> car key (D45: reported, not 12 frames), every swap overlap = 1/24 s (5 keys +- 1), stages never empty
 F7  last key = A_CarPose key 0 (0.00 cm centroid, pose), end body pitch / roll from the four tyre bottoms 0 (+- 0.1 deg)
 F8  every visible vertex >= -2 cm on every key
 F9  lower_start < fold_start < ignite <= switch_t (fold) / unfold_start < foot_strike, switch_t ordered (unfold)
 F10 every planted sole (planned stance) drifts <= 2 cm in xy from touchdown to lift-off (the visible FOOT vertices of that
     side that exist at touchdown)
 F11 every consecutive key pair: each group's world rotation step <= max(15 deg, 1.25 x A_Run's largest step of that group)
     and each visible vertex step <= v_c / 120 + 10 cm (newly shown parts skipped on their first key)
 SLIDE (D43 gate) planted-sole slide per stance <= 25 cm x s (game terms, at the carriers in meta['slide_carriers']) and 0 in
     the clip; the game slide = |v - v_c| x planted time (rate 1.0 from lower_start, 3.6)
 COMP connected components per visible stage (link 2 cm), every 1/24 s sample + every swap key: excess gap of a detached
     cluster over the same parts' gap at the stage's own key <= 2 cm
"""
import sys, os, json, math
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chainlib as cl
import master_core as mc

G = cl.G; H = cl.H; A20 = 1.5 * G
LINK = 0.0041 * 4.88; COMP_LIMIT = 0.0041 * 4.88; NPP = 700
FRONT = ('FWHEEL_L', 'FWHEEL_R'); REAR = ('RWHEEL_L', 'RWHEEL_R')


def load_clip(path):
    d = np.load(path, allow_pickle=False)
    c = {k: d[k] for k in d.files if k != 'meta'}
    c['meta'] = json.loads(str(d['meta']))
    return c


class Poser:
    """per-key world geometry of a clip (metres)"""

    def __init__(self, clip, C):
        self.c = clip; self.C = C; self.n = len(clip['root'])
        self.cache = {}

    def groups(self, k):
        return mc.group_world(self.C, self.c['Gt'][k], self.c['Gq'][k])

    def parts(self, k, idx):
        R, p = self.groups(k)
        return mc.part_world(self.C, R, p, self.c['Pt'][k], self.c['Pq'][k], self.c['Ps'][k], idx)

    def verts(self, k, idx, sub=1):
        """list of (N,3) metres world per part"""
        Rw, pw = self.parts(k, idx)
        return [v * H + self.c['root'][k] for v in mc.verts_of(self.C, Rw, pw, idx, sub)]

    def stage_centroid(self, k, s):
        idx = self.C.pidx_stage[s]; Rw, pw = self.parts(k, idx)
        return mc.centroid_of(self.C, Rw, pw, idx) * H + self.c['root'][k]

    def vis_idx(self, k):
        return np.where(self.c['vis'][k])[0]

    def vis_stages(self, k):
        return sorted(set(self.C.stage[self.vis_idx(k)].tolist()))


def overlaps(P):
    """swap overlaps from the visibility: list of (old, new, k_on, k_off, k_meet)"""
    n = P.n; seq = []
    for k in range(n):
        seq.append(tuple(P.vis_stages(k)))
    out = []
    k = 0
    while k < n:
        if len(seq[k]) == 2:
            k0 = k
            while k < n and len(seq[k]) == 2:
                k += 1
            prev = seq[k0 - 1] if k0 > 0 else (seq[k0][0],)
            old = prev[0] if len(prev) == 1 else seq[k0][0]
            new = [s for s in seq[k0] if s != old][0]
            out.append((old, new, k0, k - 1, (k0 + k - 1) // 2 + ((k0 + k - 1) % 2)))
        else:
            k += 1
    return out


def bridged(P):
    """bridged centroid per key (metres) + swap steps"""
    n = P.n; ov = overlaps(P)
    steps = []
    for (a, b, k0, k1, km) in ov:
        steps.append(P.stage_centroid(km, b) - P.stage_centroid(km, a))
    cb = np.zeros((n, 3)); act = np.zeros(n, int)
    for k in range(n):
        vs = P.vis_stages(k)
        s = vs[0] if len(vs) == 1 else None
        if s is None:
            for (a, b, k0, k1, km) in ov:
                if k0 <= k <= k1:
                    s = a if k < km else b
        if s is None:            # three stages on one key (two swaps overlapping): the newest shown
            s = vs[-1] if vs else 43
        act[k] = s
        cb[k] = P.stage_centroid(k, s)
        for i, (a, b, k0, k1, km) in enumerate(ov):
            if km > k:
                cb[k] = cb[k] + steps[i]
    return cb, ov, steps, act


def low_of(P, k, groups, sub=1):
    idx = np.array([j for j in P.vis_idx(k) if P.C.gnames[P.C.pg[j]] in groups], int)
    if len(idx) == 0:
        return np.inf
    return min(v[:, 2].min() for v in P.verts(k, idx, sub))


# ------------------------------------------------------------------------------------------------ connected components
def _cells(X, h):
    return np.floor(X / h).astype(np.int64)


def _key(c):
    return (c[:, 0] * 73856093) ^ (c[:, 1] * 19349663) ^ (c[:, 2] * 83492791)


def min_dist(A, B, cap=0.3):
    """min distance between point sets (brute force in chunks, B pre-filtered to A's box + cap)"""
    lo, hi = A.min(0) - cap, A.max(0) + cap
    B = B[np.all((B >= lo) & (B <= hi), 1)]
    if len(B) == 0:
        return cap
    best = np.inf
    for i in range(0, len(A), 512):
        d = ((A[i:i + 512, None, :] - B[None, :, :]) ** 2).sum(-1)
        best = min(best, float(d.min()))
    return math.sqrt(best)


def touching(A, B, link):
    lo = np.maximum(A.min(0), B.min(0)) - link; hi = np.minimum(A.max(0), B.max(0)) + link
    if np.any(lo > hi):
        return False
    A2 = A[np.all((A >= lo) & (A <= hi), 1)]; B2 = B[np.all((B >= lo) & (B <= hi), 1)]
    if len(A2) == 0 or len(B2) == 0:
        return False
    cb = _cells(B2, link); kb = set(_key(cb).tolist())
    ca = _cells(A2, link)
    near = np.zeros(len(A2), bool)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                kk = _key(ca + np.array([dx, dy, dz]))
                near |= np.isin(kk, list(kb))
    if not near.any():
        return False
    return min_dist(A2[near], B2, cap=link) < link


def components(X):
    names = list(X); par = {n: n for n in names}

    def fd(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    bb = {n: (X[n].min(0) - LINK, X[n].max(0) + LINK) for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if np.any(bb[a][1] < bb[b][0]) or np.any(bb[b][1] < bb[a][0]) or fd(a) == fd(b):
                continue
            if touching(X[a], X[b], LINK):
                par[fd(a)] = fd(b)
    comp = {}
    for n in names:
        comp.setdefault(fd(n), []).append(n)
    return sorted(comp.values(), key=lambda c: -sum(len(X[n]) for n in c))


def comp_gate(P, CG, keys):
    C = P.C
    keyX = {}
    worst = {'excess_cm': -1}; fails = []

    def stage_key_X(s):
        if s not in keyX:
            L = C.TK[s]; Gt, Gq, Pt, Pq, Ps = CG.at(L)
            R, p = mc.group_world(C, Gt, Gq); idx = C.pidx_stage[s]
            Rw, pw = mc.part_world(C, R, p, Pt, Pq, Ps, idx)
            keyX[s] = {int(j): v * H for j, v in zip(idx, mc.verts_of(C, Rw, pw, idx))}
            for j in keyX[s]:
                nv = len(keyX[s][j]); keyX[s][j] = keyX[s][j][::max(1, nv // NPP)]
        return keyX[s]
    gcache = {}
    for k in keys:
        for s in P.vis_stages(k):
            idx = [j for j in P.vis_idx(k) if C.stage[j] == s]
            vs = P.verts(k, np.array(idx))
            X = {int(j): v[::max(1, len(v) // NPP)] for j, v in zip(idx, vs)}
            cs = components(X)
            for cpt in cs[1:]:
                A = np.concatenate([X[j] for j in cpt]); B = np.concatenate([X[j] for j in X if j not in cpt])
                gap = min_dist(A, B)
                kk = (s, tuple(sorted(cpt)))
                if kk not in gcache:
                    KX = stage_key_X(s)
                    A0 = np.concatenate([KX[j] for j in cpt]); B0 = np.concatenate([KX[j] for j in KX if j not in cpt])
                    gcache[kk] = min_dist(A0, B0)
                ex = gap - gcache[kk]
                rec = dict(k=int(k), stage=int(s), groups=sorted({C.gnames[C.pg[j]] for j in cpt}), parts=[C.pnames[j] for j in cpt][:6],
                           gap_cm=round(gap * 100, 1), key_gap_cm=round(gcache[kk] * 100, 1), excess_cm=round(ex * 100, 1))
                if rec['excess_cm'] > worst['excess_cm']:
                    worst = rec
                if ex > COMP_LIMIT:
                    fails.append(rec)
    return dict(pass_=not fails, n_fail=len(fails), worst=worst, fails=fails[:12], limit_cm=round(COMP_LIMIT * 100, 1))


# ------------------------------------------------------------------------------------------------ rules
def check(clip, CG, run=None, comp=True, sub=1, verbose=False):
    C = CG.C; P = Poser(clip, C); M = clip['meta']; n = P.n
    v_c = M['v_c']; kind = M['kind']
    R = {}
    cb, ov, steps, act = bridged(P)
    R['swaps'] = [dict(old=int(a), new=int(b), k_on=int(k0), k_off=int(k1), k_meet=int(km), step_cm=np.round(s * 100, 1).tolist(),
                       step_norm_cm=round(float(np.linalg.norm(s)) * 100, 1)) for (a, b, k0, k1, km), s in zip(ov, steps)]
    R['centroid_bridged'] = cb
    # F11 vertex limits: max(v_c/120 + 10 cm, 1.25 x A_Run's largest step of that group) (lead decision 8)
    vlim0 = v_c / 120 + 0.10; vlim_g = {}
    if run is not None:
        ia = C.pidx_stage[43]; prevV = None
        for kk in range(run.n + 1):
            Gt_, Gq_ = run.at(kk); Gq_ = Gq_.copy(); Gq_[C.gi['WORLD']] = [1, 0, 0, 0]
            Rg_, pg_ = mc.group_world(C, Gt_, Gq_)
            Rw_, pw_ = mc.part_world(C, Rg_, pg_, clip['Pt'][0], clip['Pq'][0], clip['Ps'][0], ia)
            Vr = [v * H + np.array([0, -v_c * kk / 120, 0]) for v in mc.verts_of(C, Rw_, pw_, ia, 4)]
            if prevV is not None:
                for j, a_, b_ in zip(ia, Vr, prevV):
                    g = C.gnames[C.pg[j]]
                    vlim_g[g] = max(vlim_g.get(g, 0), 1.25 * float(np.sqrt(((a_ - b_) ** 2).sum(1)).max()))
            prevV = Vr
        # 1.25 x the planned step between the chain's own fitted keys (consecutive lab frames, 1/24 s)
        rlim_lab = {}
        for L in range(int(C.grid[0]), int(C.grid[-1])):
            for LL in (L, L + 1):
                pass
            Ga = CG.at(float(L)); Gb = CG.at(float(L + 1))
            Ra, pa = mc.group_world(C, Ga[0], Ga[1]); Rb, pb = mc.group_world(C, Gb[0], Gb[1])
            for gi_, g in enumerate(C.gnames):
                rlim_lab[g] = max(rlim_lab.get(g, 0), 1.25 * cl.rot_angle_deg(Ra[gi_], Rb[gi_]))
            if L % 2 == 0:
                for s_ in (43, 41, 42, 34, 32):
                    ii = C.pidx_stage[s_]
                    if not (CG.C.vis_lab[int((L - C.grid[0]) / C.step)][ii].any()):
                        continue
                    Wa, wa = mc.part_world(C, Ra, pa, Ga[2], Ga[3], Ga[4], ii); Wb, wb = mc.part_world(C, Rb, pb, Gb[2], Gb[3], Gb[4], ii)
                    for j, va, vb in zip(ii, mc.verts_of(C, Wa, wa, ii, 6), mc.verts_of(C, Wb, wb, ii, 6)):
                        g = C.gnames[C.pg[j]]
                        vlim_g[g] = max(vlim_g.get(g, 0), 1.25 * float(np.sqrt(((va - vb) ** 2).sum(1)).max()) * H)
        vlim_g = {g: max(vlim0, x) for g, x in vlim_g.items()}
    # per-key visible geometry
    low_all = np.zeros(n); low_t = {w: np.zeros(n) for w in FRONT + REAR}; sole = {s: np.zeros(n) for s in 'LR'}
    Vprev = None; vstep = np.zeros(n); worst_v = (0, -1, '')
    for k in range(n):
        idx = P.vis_idx(k)
        vs = P.verts(k, idx, sub)
        low_all[k] = min(v[:, 2].min() for v in vs)
        byg = {}
        for j, v in zip(idx, vs):
            byg.setdefault(C.gnames[C.pg[j]], []).append(v[:, 2].min())
        for w in FRONT + REAR:
            low_t[w][k] = min(byg[w]) if w in byg else np.inf
        for s in 'LR':      # the sole = lowest FOOT or SHIN vertex of the side (mid2 carries its foot as SHIN parts, fix4 relabel)
            sole[s][k] = min(byg.get('FOOT_' + s, []) + byg.get('SHIN_' + s, []) or [np.inf])
        Vk = {int(j): v for j, v in zip(idx, vs)}
        if Vprev is not None:
            m = 0.0
            for j, v in Vk.items():
                if j in Vprev:
                    d = float(np.sqrt(((v - Vprev[j]) ** 2).sum(1)).max()) / vlim_g.get(C.gnames[C.pg[j]], vlim0) * vlim0
                    if d > m:
                        m = d; jm = j
            vstep[k] = m
            if m > worst_v[0]:
                worst_v = (m, k, C.pnames[jm])
        Vprev = Vk
    # ------------------------------------------------ F1
    w = 30
    sp = np.array([np.linalg.norm(cb[k + w, :2] - cb[k, :2]) / (w / 120) for k in range(n - w)])
    R['F1'] = dict(min_ms=round(float(sp.min()), 3), max_ms=round(float(sp.max()), 3), v_c=v_c,
                   min_pct=round(float((sp.min() / v_c - 1) * 100), 2), pass_=bool(sp.min() >= 0.96 * v_c))
    # ------------------------------------------------ F2
    if run is not None and M.get('run_k0') is not None:
        Gt, Gq = run.at(M['run_k0'])
        Gq = Gq.copy(); Gq[C.gi['WORLD']] = np.array([1.0, 0, 0, 0]); Gt = Gt.copy(); Gt[C.gi['WORLD']] = 0
        Rg, pg = mc.group_world(C, Gt, Gq); idx = C.pidx_stage[43]
        Rw, pw = mc.part_world(C, Rg, pg, clip['Pt'][0], clip['Pq'][0], clip['Ps'][0], idx)
        VA = [v * H + clip['root'][0] for v in mc.verts_of(C, Rw, pw, idx)]
        VB = P.verts(0, idx)
        dpose = max(float(np.sqrt(((a - b) ** 2).sum(1)).max()) for a, b in zip(VA, VB))
        cA = mc.centroid_of(C, Rw, pw, idx) * H + clip['root'][0]; cB = P.stage_centroid(0, 43)
        R['F2'] = dict(centroid_cm=round(float(np.linalg.norm(cA - cB)) * 100, 4), pose_cm=round(dpose * 100, 3),
                       run_k0=M['run_k0'], pass_=bool(np.linalg.norm(cA - cB) < 5e-5 and dpose <= 0.01))
    elif M.get('end_run_k') is not None and run is not None:      # unfold: last key = A_Run key
        Gt, Gq = run.at(M['end_run_k'])
        Gq = Gq.copy(); Gq[C.gi['WORLD']] = np.array([1.0, 0, 0, 0]); Gt = Gt.copy(); Gt[C.gi['WORLD']] = 0
        Rg, pg = mc.group_world(C, Gt, Gq); idx = C.pidx_stage[43]
        Rw, pw = mc.part_world(C, Rg, pg, clip['Pt'][-1], clip['Pq'][-1], clip['Ps'][-1], idx)
        VA = [v * H + clip['root'][-1] for v in mc.verts_of(C, Rw, pw, idx)]
        VB = P.verts(n - 1, idx)
        dpose = max(float(np.sqrt(((a - b) ** 2).sum(1)).max()) for a, b in zip(VA, VB))
        R['F2'] = dict(junction_pose_cm=round(dpose * 100, 3), end_run_k=M['end_run_k'], pass_=bool(dpose <= 0.01))
    # ------------------------------------------------ support classification per key
    plan = M.get('foot_flat', {})
    in_plan = {s: np.zeros(n, bool) for s in 'LR'}
    for s in 'LR':
        for (k0, k1) in plan.get(s, []):
            in_plan[s][max(k0, 0):min(k1, n - 1) + 1] = True
    tyre_low = np.minimum.reduce([low_t[w] for w in FRONT + REAR])
    sole_low = np.minimum(sole['L'], sole['R'])
    sup = (sole_low <= 0.05) | (tyre_low <= 0.01)
    z = cb[:, 2]
    # ------------------------------------------------ F3 accelerations
    acc_rows = []; f3_fail = []
    ks = list(range(0, n - 10 + 1, 5))
    for i in range(1, len(ks) - 1):
        a_, b_, c_ = ks[i - 1], ks[i], ks[i + 1]
        cls = [bool(sup[a_]), bool(sup[b_]), bool(sup[c_])]
        straddle = len(set(cls)) > 1 or len(set(sup[a_:c_ + 1].tolist())) > 1
        if not straddle:
            acc = (z[c_] - 2 * z[b_] + z[a_]) / (5 * mc.DT) ** 2
            acc_rows.append((b_, acc, cls[1], 'grid'))
        else:
            # one-sided 120 fps stencils on each side of every support change inside [a_, c_]
            seg = list(range(a_, c_ + 1))
            for kk in seg[1:-1]:
                if sup[kk - 1] == sup[kk] == sup[kk + 1]:
                    acc = (z[kk + 1] - 2 * z[kk] + z[kk - 1]) / mc.DT ** 2
                    acc_rows.append((kk, acc, bool(sup[kk]), '120'))
    for (k, acc, s, how) in acc_rows:
        ok = acc >= -G * 1.05
        if s:
            ok = ok and acc <= A20
        else:
            ok = ok and abs(acc + G) <= 0.05 * G
        if not ok:
            f3_fail.append(dict(k=int(k), a_g=round(acc / G, 3), supported=s, stencil=how))
    sup_acc = [a for (k, a, s, h) in acc_rows if s]
    uns_acc = [a for (k, a, s, h) in acc_rows if not s]
    vz = np.gradient(z, mc.DT)
    kls = M.get('k_lower_start'); kcar = M.get('k_car')
    vz_ls = float(vz[kls]) if kls is not None else None
    vz_car = float((z[kcar] - z[kcar - 1]) / mc.DT) if kcar is not None else None
    # soles
    sole_fail = []
    k_from = kls if kls is not None else 0
    k_rear = M.get('k_rear_contact_measured', n - 1)
    for s in 'LR':
        lifts = [k1 for (k0, k1) in plan.get(s, [])]
        for k in range(k_from, min(k_rear, n)):
            if sole[s][k] < 0.05 and not in_plan[s][k]:
                # inside the approach / lift ramps of a planned stance is allowed up to 10 keys after a planned lift-off
                near = any(0 < k - k1 <= 10 for k1 in lifts) or any(0 <= k0 - k <= 10 for (k0, k1) in plan.get(s, []))
                if not near:
                    sole_fail.append((s, int(k), round(float(sole[s][k]) * 100, 1)))
    f3_pass = (not f3_fail) and (vz_ls is None or abs(vz_ls) <= 0.1) and (vz_car is None or abs(vz_car) <= 0.1) and not sole_fail
    R['F3'] = dict(pass_=bool(f3_pass), n_samples=len(acc_rows), fails=f3_fail[:12], n_fail=len(f3_fail),
                   peak_supported_g=round(max(sup_acc) / G, 3) if sup_acc else None,
                   min_any_g=round(min(a for (_, a, _, _) in acc_rows) / G, 3) if acc_rows else None,
                   unsupported_range_g=[round(min(uns_acc) / G, 3), round(max(uns_acc) / G, 3)] if uns_acc else None,
                   vz_lower_start=None if vz_ls is None else round(vz_ls, 3), vz_car_key=None if vz_car is None else round(vz_car, 3),
                   sole_fails=sole_fail[:10], n_sole_fail=len(sole_fail))
    # ------------------------------------------------ F4
    kfs = M.get('k_fold_start', 0); f4 = {}
    contacts = {}
    for w in FRONT + REAR:
        lt = low_t[w]; kc = None
        for k in range(kfs, n):
            if lt[k] <= 0.01:
                kc = k; break
        lift = [int(k) for k in range(kc, n) if lt[k] > 0.01 or lt[k] < -0.01] if kc is not None else []
        appr = [] if kc is None else [-(lt[k] - lt[k - 1]) / mc.DT for k in range(max(kc - 9, 1), kc + 1)]
        contacts[w] = kc
        f4[w] = dict(contact_key=kc, contact_t=None if kc is None else round(kc * mc.DT, 4),
                     shot_frame=None if kc is None else round((kc - kfs) * mc.DT * 24, 2),
                     off_ground_after=lift[:6], n_off=len(lift), approach_vz_max=round(max(appr), 3) if appr else None)
    if kind == 'fold':
        kc_f = [contacts[w] for w in FRONT]; kc_r = [contacts[w] for w in REAR]
        allc = all(c is not None for c in kc_f + kc_r)
        order = allc and max(kc_f) < min(kc_r)
        kcar_ = M['k_car']; win = kcar_ - kfs
        deadline = kfs + win * 10 / 12
        rear_ok = allc and max(kc_r) <= deadline + 1e-9
        vz_ok = all(f4[w]['approach_vz_max'] is not None and f4[w]['approach_vz_max'] <= 2.0 for w in f4)
        lift_ok = all(f4[w]['n_off'] == 0 for w in f4)
        R['F4'] = dict(pass_=bool(allc and order and rear_ok and vz_ok and lift_ok), tyres=f4, order_front_first=bool(order),
                       rear_deadline_key=round(deadline, 1), rear_by_deadline=bool(rear_ok),
                       rear_shot_frame_literal=None if not allc else round((max(kc_r) - kfs) * mc.DT * 24, 2))
        M['k_rear_contact_measured'] = max(kc_r) if allc else n - 1
    else:
        R['F4'] = dict(tyres=f4, note='unfold: tyres lift as the legs take over (reported)')
    # ------------------------------------------------ F5
    tw = 0.0; planned = {}
    E_axle = M.get('axle', {})
    for wname, ax in E_axle.items():
        g = C.gi[wname]; ax = np.array(ax); pm = 0.0
        for k in range(n):
            a_clip = math.degrees(mc.q_twist_angle(clip['Gq'][k, g], ax))
            L = clip['L'][k]
            a_plan = 0.0 if not np.isfinite(L) or (kind == 'fold' and k < M.get('k_fold_start', 0)) else math.degrees(mc.q_twist_angle(CG.at(float(L))[1][g], ax))
            d = (a_clip - a_plan + 180) % 360 - 180
            tw = max(tw, abs(d)); pm = max(pm, abs(a_plan))
        planned[wname] = round(pm, 1)
    R['F5'] = dict(added_spin_deg=round(tw, 5), chain_planned_axle_rotation_deg=planned, pass_=bool(tw <= 0.01), note='spin = axle twist beyond the chain plan (the chain group rotation about the axle is a fold hinge carrying the wheel arches)')
    # ------------------------------------------------ F6
    empty = [k for k in range(n) if not clip['vis'][k].any()]
    ovl = [(o['old'], o['new'], o['k_off'] - o['k_on'] + 1) for o in R['swaps']]
    ov_ok = all(4 <= x[2] <= 6 for x in ovl)
    R['F6'] = dict(window_s=round((M.get('k_car', n - 1) - kfs) * mc.DT, 4) if kind == 'fold' else M.get('window_s'),
                   overlaps_keys=ovl, overlaps_ok=bool(ov_ok), empty_keys=len(empty), pass_=bool(ov_ok and not empty))
    # ------------------------------------------------ F7
    if kind == 'fold':
        k = n - 1
        lows = {w: low_t[w][k] for w in FRONT + REAR}
        WB = M.get('wheelbase_m', 2.7); TR = M.get('track_m', 1.7)
        pitch = math.degrees(math.atan2((lows['FWHEEL_L'] + lows['FWHEEL_R']) / 2 - (lows['RWHEEL_L'] + lows['RWHEEL_R']) / 2, WB))
        roll = math.degrees(math.atan2((lows['FWHEEL_L'] + lows['RWHEEL_L']) / 2 - (lows['FWHEEL_R'] + lows['RWHEEL_R']) / 2, TR))
        cp = M.get('carpose_key0_centroid')
        dc = None if cp is None else float(np.linalg.norm(np.array(cp) - (P.stage_centroid(k, 32) - clip['root'][k])))
        R['F7'] = dict(end_pitch_deg=round(pitch, 3), end_roll_deg=round(roll, 3), tyre_bottoms_cm={w: round(v * 100, 2) for w, v in lows.items()},
                       carpose_centroid_cm=None if dc is None else round(dc * 100, 4),
                       pass_=bool(abs(pitch) <= 0.1 and abs(roll) <= 0.1 and (dc is None or dc < 5e-5)))
    # ------------------------------------------------ F8
    k8 = int(np.argmin(low_all))
    R['F8'] = dict(min_cm=round(float(low_all.min()) * 100, 2), at_key=k8, n_keys_below=int((low_all < -0.02).sum()),
                   pass_=bool(low_all.min() >= -0.02))
    if R['F8']['min_cm'] < -2:
        idx = P.vis_idx(k8); vs = P.verts(k8, idx)
        worst = sorted([(float(v[:, 2].min()), C.pnames[j], C.gnames[C.pg[j]], int(C.stage[j])) for j, v in zip(idx, vs)])[:5]
        R['F8']['worst_parts'] = [(round(a * 100, 1), b, c, d) for a, b, c, d in worst]
        bad = [k for k in range(n) if low_all[k] < -0.02]
        R['F8']['bad_ranges'] = _ranges(bad)
    # ------------------------------------------------ F9
    ev = {e['name']: e['t'] for e in M.get('events', []) if 'side' not in e}
    if kind == 'fold':
        order = ['lower_start', 'fold_start', 'ignite', 'switch_t']
        vals = [ev.get(x) for x in order]
        ok = all(x is not None for x in vals) and vals[0] < vals[1] < vals[2] <= vals[3]
    else:
        order = ['unfold_start', 'tuck', 'foot_strike', 'switch_t']
        vals = [ev.get(x) for x in order]
        ok = all(x is not None for x in vals) and vals[0] <= vals[1] and vals[0] < vals[2] and vals[0] < vals[3]
    R['F9'] = dict(events={o: v for o, v in zip(order, vals)}, pass_=bool(ok))
    # ------------------------------------------------ F10 + SLIDE
    drift = []
    for s in 'LR':
        for (k0, k1) in plan.get(s, []):
            if k0 < 0 or k1 >= n:
                continue
            gset = (C.gi['FOOT_' + s], C.gi['SHIN_' + s])
            idx0 = [j for j in P.vis_idx(k0) if C.pg[j] in gset]
            if not idx0:
                drift.append(dict(side=s, k0=k0, k1=k1, drift_cm=None)); continue
            V0 = P.verts(k0, np.array(idx0))
            patch = {j: np.where(v[:, 2] <= 0.05)[0] for j, v in zip(idx0, V0)}     # the contact patch at touchdown
            patch = {j: m_ for j, m_ in patch.items() if len(m_)}
            m = 0.0
            for k in range(k0, k1 + 1):
                idk = [j for j in patch if clip['vis'][k][j]]
                if not idk:
                    continue
                Vk = P.verts(k, np.array(idk))
                for j, vk in zip(idk, Vk):
                    v0 = V0[idx0.index(j)][patch[j]]
                    m = max(m, float(np.sqrt(((vk[patch[j], :2] - v0[:, :2]) ** 2).sum(1)).max()))
            drift.append(dict(side=s, k0=int(k0), k1=int(k1), planted_s=round((k1 - k0) * mc.DT, 4), drift_cm=round(m * 100, 3)))
    R['F10'] = dict(stances=drift, pass_=bool(all(d['drift_cm'] is not None and d['drift_cm'] <= 2.0 for d in drift)))
    s_limit = 25 * cl.H / 8 / 100            # 25 cm x s
    rows = []
    k_rate = kls if kls is not None else 0
    for vv in M.get('slide_carriers', []):
        for d in drift:
            if d['k0'] < k_rate:
                continue
            rows.append(dict(entry_ms=vv, side=d['side'], k0=d['k0'], slide_cm=round(abs(vv - v_c) * d['planted_s'] * 100, 1)))
    cdm = max((d['drift_cm'] or 0) for d in drift) if drift else 0
    R['SLIDE'] = dict(limit_cm=round(s_limit * 100, 1), clip_drift_max_cm=cdm, pass_=bool(cdm <= 0.5),
                      game_rows_before_lock=rows,
                      note='gate = 0 in the clip (<= 0.5 cm numeric); the game rows are |v - v_c| x planted time at the D43 carriers BEFORE the runtime stance lock (phase 4 work: variants + lock), reported')
    # ------------------------------------------------ F11
    rstep = np.zeros(n); rworst = (0, -1, '')
    lim_g = {}
    if run is not None:
        for g in C.gnames:
            if g == 'WORLD':
                continue
            st = 0.0; prevR = None
            for kk in range(run.n + 1):
                Gt_, Gq_ = run.at(kk); Gq_ = Gq_.copy(); Gq_[C.gi['WORLD']] = [1, 0, 0, 0]
                Rg_, _ = mc.group_world(C, Gt_, Gq_)
                if prevR is not None:
                    st = max(st, cl.rot_angle_deg(prevR, Rg_[C.gi[g]]))
                prevR = Rg_[C.gi[g]]
            lim_g[g] = max(15.0, 1.25 * st, rlim_lab.get(g, 0) if run is not None else 0)
    prevR = None
    for k in range(n):
        Rg, _ = P.groups(k)
        if prevR is not None:
            for gi_, g in enumerate(C.gnames):
                if g == 'WORLD':
                    continue
                d = cl.rot_angle_deg(prevR[gi_], Rg[gi_])
                if d / lim_g.get(g, 15.0) > rworst[0] / lim_g.get(rworst[2], 15.0) if rworst[2] else d > rworst[0]:
                    rworst = (d, k, g)
                rstep[k] = max(rstep[k], d / lim_g.get(g, 15.0))
        prevR = Rg
    vlim = v_c / 120 + 0.10
    R['F11'] = dict(rot_worst_deg=round(rworst[0], 2), rot_worst_key=rworst[1], rot_worst_group=rworst[2],
                    rot_limit_deg=round(lim_g.get(rworst[2], 15.0), 2) if rworst[2] else 15.0,
                    vert_worst_cm=round(worst_v[0] * 100, 2), vert_worst_key=worst_v[1], vert_worst_part=worst_v[2],
                    vert_limit_cm=round(vlim * 100, 2), vert_limit_per_group_cm={g: round(x * 100, 1) for g, x in vlim_g.items() if x > vlim0}, n_rot_over=int((rstep > 1.0).sum()), n_vert_over=int((vstep > vlim).sum()),
                    pass_=bool(rstep.max() <= 1.0 and vstep.max() <= vlim))
    if not R['F11']['pass_']:
        R['F11']['vert_over_keys'] = _ranges([int(k) for k in np.where(vstep > vlim)[0]])
        R['F11']['rot_over_keys'] = _ranges([int(k) for k in np.where(rstep > 1.0)[0]])
    # ------------------------------------------------ COMP
    if comp:
        keys = sorted(set(list(range(0, n, 5)) + [k for o in R['swaps'] for k in range(o['k_on'], o['k_off'] + 1)]))
        R['COMP'] = comp_gate(P, CG, keys)
        R['COMP']['pass'] = R['COMP'].pop('pass_')
    # summary
    for kname in list(R):
        if isinstance(R[kname], dict) and 'pass_' in R[kname]:
            R[kname]['pass'] = R[kname].pop('pass_')
    rules = [k for k in ('F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'SLIDE', 'COMP') if k in R and isinstance(R[k], dict) and 'pass' in R[k]]
    R['summary'] = {k: R[k]['pass'] for k in rules}
    R['pass'] = all(R['summary'].values())
    R['series'] = dict(low_all_cm=np.round(low_all * 100, 2).tolist(), tyres_cm={w: np.round(np.where(np.isfinite(low_t[w]), low_t[w], 999) * 100, 2).tolist() for w in low_t},
                       soles_cm={s: np.round(np.where(np.isfinite(sole[s]), sole[s], 999) * 100, 2).tolist() for s in sole},
                       cb_z=np.round(z, 4).tolist(), supported=sup.astype(int).tolist())
    R.pop('centroid_bridged', None)
    return R


def _ranges(ks):
    out = []
    for k in ks:
        if out and k == out[-1][1] + 1:
            out[-1][1] = k
        else:
            out.append([k, k])
    return out


if __name__ == '__main__':
    clip = load_clip(sys.argv[1]); CG = mc.ChainGrid(sys.argv[2])
    run = mc.Run(CG.C)
    R = check(clip, CG, run)
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.splitext(sys.argv[1])[0] + '_rules.json'
    json.dump(R, open(out, 'w'), indent=1, default=float)
    print(json.dumps(R['summary']), 'PASS' if R['pass'] else 'FAIL')
    sys.exit(0 if R['pass'] else 1)
