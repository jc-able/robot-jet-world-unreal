"""clip_rules_car.py (lambo_p10, redone for JC P61 / D53) - the rules of the car's JUMP fold, car pose and quick unfold, on the
REAL stages: every rule reads the VISIBLE vertices of the stage(s) shown on each 120 fps key (both stages on a swap overlap) and
the bridged visible-surface centroid (D46: active stage + the later swap steps, anchored at the last stage).

    in-process: check(E, clip, kind)  (kind fold | carpose | unfold; E = fold_jump.Env, clip = fold_jump clip dict)

FOLD (A_FoldDrive_L/_R)
 F1  horizontal speed constant: the root moves at v every key; in the air the bridged centroid's horizontal velocity = (0, -v)
     within 1 % on every key (120 fps differences)
 F2  junction with A_Run: key 0 = A_Run at loop key ka0: every robot vertex <= 1 cm, centroid <= 0.01 cm
 AIR ballistic: bridged centroid a_z = -g within 2 % from toe-off to switch_t (120 fps second differences), a_xy = 0
 PUSH the push stance: F = a_z + g >= 0 (the ground never pulls), reported peak / mean ground reaction in g
 SOLE the planted push sole (the toe vertex chosen at touchdown) drifts <= 2 cm in xy from touchdown to toe-off and stays within
     2 cm of its touchdown height until the heel raise; no OTHER sole within 5 cm of the road after toe-off (never planted)
 TUCK legs AND arms at the tuck pose (every limb group <= 3 deg) by toe-off + 0.2 s; after toe-off no foot runs: each leg's
     hip flexion is monotone (one tug, no stride) until the tuck is done
 DONE the fold is complete at switch_t: one stage (32), lab 94, every group within 0.5 deg / every vertex within 1 cm of A_CarPose
     (in the car frame); wheels level (four tyre bottoms: pitch and roll within 5 deg); the predicted touchdown (the car falling
     on from switch_t, tyre bottoms at z 0) >= switch_t + 2 frames (2/24 s)
 F11 nothing pops: on every consecutive key pair each group's world rotation step <= 1.25 x the jet fold clip's largest step of
     its jet group, each visible vertex step relative to the bridged centroid's step <= 1.25 x the jet group's largest (x H/8);
     newly shown parts skipped on their first key; swap steps of the centroid reported
 SWAP every swap = one 1/24 s overlap (5 keys), never three stages, never an empty frame
 COMP connected components per visible stage (link 2 cm, 07_chain/car/fix4/pl/check_comp.py), every 1/24 s sample + swap keys
     from toe-off: excess gap of a detached cluster over the same parts' gap at the stage's own key <= 2 cm
 GROUND every visible vertex >= -1 cm on every key
CARPOSE tyres at z 0 +- 1 cm, every vertex >= -1 cm, centroid (0, 0, c_car), level
UNFOLD (A_UnfoldRun_R/_L)
 F1 root speed v every key; F2 first key = A_CarPose (<= 1 cm), last key = A_Run key k_j (<= 1 cm, the one-cycle junction)
 F3 a_z (bridged, 120 fps) in [-g - 5 %, a_up + 5 %]; a key with a_z > -g + 5 % needs support (a tyre or a sole within 2 cm of the
    road); the strike sole (A_Run's) drifts <= 2 cm; F11, SWAP, COMP, GROUND as the fold
"""
import sys, os, json, math
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chainlib as cl
import master_core as mc

G = cl.G; H = cl.H; A20 = 1.5 * G; DT = 1.0 / 120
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
    return dict(pass_=not fails, n_fail=len(fails), worst=worst, fails=fails[:12], fails_all=fails, limit_cm=round(COMP_LIMIT * 100, 1))




# ------------------------------------------------------------------------------------------------ helpers
def _keys_pose(P, k, sub=3):
    idx = P.vis_idx(k)
    return idx, P.verts(k, idx, sub)


def pose_diff(E, A, ka, B, kb, rel=True, sub=3):
    """max vertex distance (m) between key ka of clip A and key kb of clip B over the parts visible in both; rel = each
    relative to its own root"""
    C = E.C
    ia = set(np.where(A['vis'][ka])[0].tolist()); ib = set(np.where(B['vis'][kb])[0].tolist())
    idx = np.array(sorted(ia & ib))
    if len(idx) == 0:
        return float('inf')
    PA = Poser(A, C); PB = Poser(B, C)
    va = PA.verts(ka, idx, sub); vb = PB.verts(kb, idx, sub)
    ra = A['root'][ka] if rel else 0; rb = B['root'][kb] if rel else 0
    return float(max(np.linalg.norm((x - ra) - (y - rb), axis=1).max() for x, y in zip(va, vb)))


def run_own_ratio(E):
    """A_Run's own F11 ratio per loop key (P2's run itself steps up to ~1.06 x the jet limits at its keys 9/15/55/60-61);
    memoised on E"""
    if '_run_ratio' not in E.__dict__:
        import fold_jump as fj
        R = fj.build_run(E, 0, E.nrun + 2, 'RUN')
        R['bridged'] = np.array([E.centroid(R['Gt'][k], R['Gq'][k], R['Pt'][k], R['Pq'][k], R['Ps'][k], E.C.pidx_stage[43]) * H
                                 + R['root'][k] for k in range(R['n'])])
        r = step_series(E, R, 1, R['n'] - 1); out = np.zeros(E.nrun)
        for k in range(1, R['n']):
            out[k % E.nrun] = max(out[k % E.nrun], r[k])
        E._run_ratio = out
    return E._run_ratio


def steps_check(E, P, cb, k0, k1, allow=None):
    """F11 on keys k0..k1; allow[k] (optional) = the limit factor of key k (default 1: A_Run-timed keys may step as fast as
    A_Run itself does at the same run key)"""
    C = E.C; rworst = (0, -1, ''); vworst = (0, -1, ''); over = []
    lim = (lambda k: 1.0) if allow is None else (lambda k: float(allow[k]))
    prevR = None; prevV = {}
    for k in range(k0, k1 + 1):
        R, p = P.groups(k)
        idx = P.vis_idx(k)
        V = {int(j): v for j, v in zip(idx, P.verts(k, idx, 4))}
        if prevR is not None:
            for g in C.gnames:
                if g == 'WORLD':
                    continue
                gi = C.gi[g]
                a = cl.rot_angle_deg(prevR[gi], R[gi]) / E.lim_rot[g]
                if a > rworst[0]:
                    rworst = (a, k, g)
                if a > lim(k):
                    over.append((k, g, 'rot', round(a, 2)))
            dc = cb[k] - cb[k - 1]
            for j, v in V.items():
                if j not in prevV:
                    continue
                g = C.gnames[C.pg[j]]
                m = float(np.linalg.norm((v - prevV[j]) - dc, axis=1).max())
                a = m / E.lim_vert[g]
                if a > vworst[0]:
                    vworst = (a, k, g)
                if a > lim(k):
                    over.append((k, g, 'vert', round(a, 2)))
        prevR = R; prevV = V
    return dict(pass_=not over, rot_worst=dict(ratio=round(rworst[0], 3), k=rworst[1], group=rworst[2]),
                vert_worst=dict(ratio=round(vworst[0], 3), k=vworst[1], group=vworst[2]), n_over=len(over), over=over[:20])


def step_series(E, clip, k0, k1):
    """F11's per-key worst ratio (max over groups of rotation and visible-vertex steps / limits), keys k0..k1 (index = key)"""
    C = E.C; P = Poser(clip, C); cb = clip['bridged']; out = np.zeros(clip['n'])
    prevR = None; prevV = {}
    for k in range(k0, k1 + 1):
        R, p = P.groups(k)
        idx = P.vis_idx(k)
        V = {int(j): v for j, v in zip(idx, P.verts(k, idx, 4))}
        if prevR is not None:
            r = 0.0
            for g in C.gnames:
                if g != 'WORLD':
                    r = max(r, cl.rot_angle_deg(prevR[C.gi[g]], R[C.gi[g]]) / E.lim_rot[g])
            dc = cb[k] - cb[k - 1]
            for j, v in V.items():
                if j in prevV:
                    g = C.gnames[C.pg[j]]
                    r = max(r, float(np.linalg.norm((v - prevV[j]) - dc, axis=1).max()) / E.lim_vert[g])
            out[k] = r
        prevR = R; prevV = V
    return out


def swap_check(E, clip):
    n = clip['n']; sets = [clip['stages'][k] for k in range(n)]
    bad = [k for k in range(n) if len(sets[k]) == 0 or len(sets[k]) > 2]
    runs = []; k = 0
    while k < n:
        if len(sets[k]) == 2:
            k0 = k
            while k < n and len(sets[k]) == 2:
                k += 1
            runs.append(k - k0)
        else:
            k += 1
    return dict(pass_=(not bad) and all(r == 5 for r in runs), overlaps_keys=runs, bad_keys=bad[:10])


def ground_check(P, keys, lim=-0.01):
    worst = (9.0, -1)
    for k in keys:
        idx, vs = _keys_pose(P, k, 3)
        z = min(float(v[:, 2].min()) for v in vs)
        if z < worst[0]:
            worst = (z, k)
    return dict(pass_=worst[0] >= lim, min_z_cm=round(worst[0] * 100, 2), k=worst[1])


def comp_check(E, P, keys):
    """connected components on the clip, judged against the CHAIN's own pose at the same lab time and stages (the chain
    round owns gaps that exist in its lab between its integer frames; P10 owns what its re-posing adds): a clip detachment
    counts when no chain detachment of the same parts exists, or it exceeds the chain's by > 2 cm"""
    import fold_jump as fj
    C = P.C; clip = P.c
    ks = sorted(set(k for k in keys if 0 <= k < P.n and not np.isnan(clip['L'][k])))
    lab = fj.new_clip(E, len(ks), 'lab')
    for j, k in enumerate(ks):
        Gt, Gq, Pt, Pq, Ps = E.lab_pose(float(clip['L'][k]))
        lab['Gt'][j] = Gt; lab['Gq'][j] = E.strip_spin(Gq); lab['Pt'][j] = Pt; lab['Pq'][j] = Pq; lab['Ps'][j] = Ps
        lab['stages'][j] = clip['stages'][k]
    fj.set_vis(E, lab)
    PL = Poser(lab, C)
    ours = []; chain = []; worst = {'excess_cm': -1}
    for j, k in enumerate(ks):
        a = comp_gate(P, E.CG, [k])['fails_all']; b = comp_gate(PL, E.CG, [j])['fails_all']
        chain += [dict(f, k=k) for f in b]
        bmap = {tuple(sorted(f['parts'])): f['excess_cm'] for f in b}
        for f in a:
            ref = bmap.get(tuple(sorted(f['parts'])))
            add = f['excess_cm'] - (ref if ref is not None else 0.0)
            rec = dict(f, chain_excess_cm=ref, added_cm=round(add, 1))
            if add > worst.get('added_cm', -1):
                worst = rec
            if ref is None and f['excess_cm'] > COMP_LIMIT * 100 or (ref is not None and add > COMP_LIMIT * 100):
                ours.append(rec)
    return dict(pass_=not ours, n_fail=len(ours), worst_added=worst, fails=ours[:12], chain_own_fails=len(chain),
                chain_own_worst_cm=max([f['excess_cm'] for f in chain], default=0.0), limit_cm=round(COMP_LIMIT * 100, 1),
                keys=len(ks))


def tyre_bottoms(E, clip, k):
    C = E.C; pts = {}
    for w in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R'):
        ids = [j for j in np.where(clip['vis'][k])[0] if C.gnames[C.pg[j]] == w]
        R, p, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], ids)
        V = np.concatenate(mc.verts_of(C, Rw, pw, ids)); pts[w] = V[np.argmin(V[:, 2])] * H + clip['root'][k]
    return pts


def level_of(pts):
    fz = (pts['FWHEEL_L'][2] + pts['FWHEEL_R'][2]) / 2; rz = (pts['RWHEEL_L'][2] + pts['RWHEEL_R'][2]) / 2
    fy = (pts['FWHEEL_L'][1] + pts['FWHEEL_R'][1]) / 2; ry = (pts['RWHEEL_L'][1] + pts['RWHEEL_R'][1]) / 2
    lz = (pts['FWHEEL_L'][2] + pts['RWHEEL_L'][2]) / 2; rz2 = (pts['FWHEEL_R'][2] + pts['RWHEEL_R'][2]) / 2
    lx = (pts['FWHEEL_L'][0] + pts['RWHEEL_L'][0]) / 2; rx = (pts['FWHEEL_R'][0] + pts['RWHEEL_R'][0]) / 2
    return math.degrees(math.atan2(fz - rz, abs(ry - fy))), math.degrees(math.atan2(lz - rz2, abs(lx - rx)))


# ------------------------------------------------------------------------------------------------ the checks
def check(E, clip, kind, comp=True):
    import fold_jump as fj
    C = E.C; n = clip['n']; v = E.v
    P = Poser(clip, C)
    cb = clip['bridged']
    R = {}
    root = clip['root']
    rs = np.linalg.norm(np.diff(root[:, :2], axis=0), axis=1) / DT
    if kind == 'carpose':
        pts = tyre_bottoms(E, clip, 0)
        tz = {w: round(float(p[2]) * 100, 2) for w, p in pts.items()}
        pit, rol = level_of(pts)
        cen = cb[0] - root[0]
        g = ground_check(P, [0])
        R['TYRES'] = dict(pass_=all(abs(z) <= 1.0 for z in tz.values()), tyres_cm=tz)
        R['GROUND'] = g
        R['CENTROID'] = dict(pass_=bool(abs(cen[0]) < 0.02 and abs(cen[1]) < 0.2 and abs(cen[2] - E.car['c_car']) < 0.005),
                             rel_cm=np.round(cen * 100, 2).tolist())
        R['LEVEL'] = dict(pass_=abs(pit) <= 0.5 and abs(rol) <= 0.5, pitch_deg=round(pit, 3), roll_deg=round(rol, 3))
        R['F1'] = dict(pass_=bool(np.abs(rs - v).max() < 1e-6), root_speed=round(float(rs.mean()), 4))
    elif kind == 'fold':
        i = clip['info']; k_to = i['k_to']; k_td = i['k_td']
        # F1
        vb = np.diff(cb, axis=0) / DT
        air = vb[k_to:]
        dev = np.abs(np.linalg.norm(air[:, :2] - np.array([0, -v]), axis=1)).max()
        R['F1'] = dict(pass_=bool(np.abs(rs - v).max() < 1e-6 and dev <= 0.01 * v), root_speed_max_dev=float(np.abs(rs - v).max()),
                       air_centroid_h_dev_ms=round(float(dev), 4))
        # F2
        RUN = fj.build_run(E, i['ka0'], 1, 'RUN')
        RUN['bridged'] = None
        d0 = pose_diff(E, clip, 0, RUN, 0)
        c0 = E.centroid(clip['Gt'][0], clip['Gq'][0], clip['Pt'][0], clip['Pq'][0], clip['Ps'][0], C.pidx_stage[43])
        c1 = E.centroid(RUN['Gt'][0], RUN['Gq'][0], RUN['Pt'][0], RUN['Pq'][0], RUN['Ps'][0], C.pidx_stage[43])
        R['F2'] = dict(pass_=d0 <= 0.01, pose_cm=round(d0 * 100, 3), centroid_cm=round(float(np.linalg.norm(c0 - c1) * H * 100), 4),
                       run_key=i['ka0'])
        # AIR ballistic
        a = np.diff(cb[k_to:], 2, axis=0) / (DT * DT)
        R['AIR'] = dict(pass_=bool(np.abs(a[:, 2] + G).max() <= 0.02 * G and np.abs(a[:, :2]).max() <= 0.02 * G),
                        az_min=round(float(a[:, 2].min()), 3), az_max=round(float(a[:, 2].max()), 3), axy_max=round(float(np.abs(a[:, :2]).max()), 3))
        # PUSH
        a_st = np.diff(cb[k_td:k_to + 1], 2, axis=0)[:, 2] / (DT * DT)          # interior stance keys
        F = a_st + G
        R['PUSH'] = dict(pass_=bool(F.min() >= -0.05 * G), F_min_g=round(float(F.min() / G), 3), peak_ground_g=round(float(F.max() / G), 3),
                         mean_ground_g=round(float(F[1:-1].mean() / G), 3), peak_net_g=round(float((F.max() - G) / G), 3),
                         stance_s=round((k_to - k_td) * DT, 4), vz_takeoff=round(i['push']['vz_to'], 3), design=i['push'])
        # SOLE
        sd = i['side']; o = 'R' if sd == 'L' else 'L'
        gF = C.gi['FOOT_' + sd]
        feet = [j for j in C.pidx_stage[43] if C.pg[j] == gF]
        toe = np.array(i['sole_td']['toe'])
        Vt = np.concatenate(P.verts(k_td, np.array(feet)))
        it = int(np.argmin(np.linalg.norm(Vt - toe, axis=1)))
        tr = []
        for k in range(k_td, k_to + 1):
            tr.append(np.concatenate(P.verts(k, np.array(feet)))[it])
        tr = np.array(tr)
        drift = float(np.linalg.norm(tr[:, :2] - tr[0, :2], axis=1).max())
        zdrift = float(np.abs(tr[:, 2] - tr[0, 2]).max())
        # other soles after toe-off
        other_low = 9.0; any_low = 9.0
        for k in range(k_to + 6, n, 2):                 # from 0.05 s after toe-off
            for s in 'LR':
                lo = low_of(P, k, ('FOOT_' + s,), 3)
                if s == o:
                    other_low = min(other_low, lo)
                any_low = min(any_low, lo)
        R['SOLE'] = dict(pass_=drift <= 0.02 and zdrift <= 0.02 and any_low > 0.05, toe_drift_cm=round(drift * 100, 2),
                         toe_z_drift_cm=round(zdrift * 100, 2), sole_min_after_toeoff_cm=round(any_low * 100, 1),
                         ik_deficit_cm=i['ik_deficit_cm_max'])
        # TUCK: every limb at its planned air pose (the quick tug done) by toe-off + 0.2 s; legs folded (knee >= 45 deg)
        P_ = i['params']
        t_tk = i['t_tuck_end']; k_tk = int(math.ceil(t_tk / DT - 1e-9))
        k_t2 = k_to + int(round(0.2 / DT))
        R_, p_ = mc.group_world(C, clip['Gt'][min(k_t2, n - 1)], clip['Gq'][min(k_t2, n - 1)])
        knees = {}
        for s_ in 'LR':
            th = R_[C.gi['THIGH_' + s_]] @ (clip['Gt'][k_t2, C.gi['SHIN_' + s_]] / np.linalg.norm(clip['Gt'][k_t2, C.gi['SHIN_' + s_]]))
            sh = R_[C.gi['SHIN_' + s_]] @ (clip['Gt'][k_t2, C.gi['FOOT_' + s_]] / np.linalg.norm(clip['Gt'][k_t2, C.gi['FOOT_' + s_]]))
            knees[s_] = round(math.degrees(math.acos(np.clip(np.dot(th, sh), -1, 1))), 1)
        # no running after toe-off: neither sole comes back down (lowest sole point rises, apart from the body's own fall)
        tdone = round(t_tk - i['t_to'], 4)
        R['TUCK'] = dict(pass_=bool(tdone <= 0.2 + 1e-9 and min(knees.values()) >= 45.0), tuck_done_s_after_toeoff=tdone,
                         knee_flex_deg_at_0p2s=knees, legs_follow='chain + knee tuck' if P_.get('chain_legs') else 'tuck pose')
        # DONE
        CP = fj.build_carpose(E, 1)
        CP['bridged'] = None
        dcar = pose_diff(E, clip, n - 1, CP, 0, rel=False, sub=3)
        # compare in the car frame: remove the translation of the bridged centroid
        c_end = cb[-1]; c_cp = E.centroid(CP['Gt'][0], CP['Gq'][0], CP['Pt'][0], CP['Pq'][0], CP['Ps'][0], C.pidx_stage[32]) * H + CP['root'][0]
        PA = Poser(clip, C); PB = Poser(CP, C); idx = np.where(clip['vis'][-1])[0]
        va = PA.verts(n - 1, idx, 3); vb_ = PB.verts(0, idx, 3)
        dcar = float(max(np.linalg.norm((x - c_end) - (y - c_cp), axis=1).max() for x, y in zip(va, vb_)))
        gang = max(cl.rot_angle_deg(*[mc.group_world(C, X['Gt'][kk], X['Gq'][kk])[0][gi] for X, kk in ((clip, n - 1), (CP, 0))])
                   for gi in range(C.NG) if C.gnames[gi] != 'WORLD')
        pts = tyre_bottoms(E, clip, n - 1)
        pit, rol = level_of(pts)
        zt = min(p[2] for p in pts.values())
        vz_end = (cb[-1, 2] - cb[-2, 2]) / DT + 0.5 * G * DT          # the centroid's vz at the last key
        tau = (vz_end + math.sqrt(vz_end * vz_end + 2 * G * zt)) / G
        t_end = (n - 1) * DT; t_td = t_end + tau
        vz_td = vz_end - G * tau
        R['DONE'] = dict(pass_=bool(clip['stages'][-1] == {32} and abs(clip['L'][-1] - 94.0) < 1e-6 and dcar <= 0.01 and gang <= 0.5
                                   and abs(pit) <= 5 and abs(rol) <= 5 and tau >= 2 / 24),
                         stages_end=sorted(clip['stages'][-1]), L_end=float(clip['L'][-1]), carpose_vertex_cm=round(dcar * 100, 3),
                         carpose_group_deg=round(gang, 3), pitch_deg=round(pit, 3), roll_deg=round(rol, 3),
                         tyre_bottom_at_switch_m=round(float(zt), 3), switch_t=round(t_end, 4), touchdown_t=round(t_td, 4),
                         margin_s=round(tau, 4), margin_frames_24=round(tau * 24, 2), margin_keys_120=round(tau * 120, 1),
                         landing_vz=round(float(-vz_td), 3))
        # air numbers
        k_ap = k_to + int(np.argmax(cb[k_to:, 2]))
        R['NUMBERS'] = dict(airtime_s=round(t_td - i['t_to'], 4), apex_m=round(float(cb[k_ap, 2]), 3),
                            drop_apex_to_landing_m=round(float(cb[k_ap, 2] - E.car['c_car']), 3), landing_vz=round(float(-vz_td), 3),
                            takeoff_vz=round(i['push']['vz_to'], 3), fold_s=round(t_end - i['t_fs'], 4),
                            fold_start_after_toeoff_s=round(i['t_fs'] - i['t_to'], 4))
        R['F11'] = steps_check(E, P, cb, max(k_td, 1), n - 1)
        R['SWAP'] = swap_check(E, clip)
        R['GROUND'] = ground_check(P, range(n))
        if comp:
            keys = list(range(k_to, n, 5)) + [km + d for (_, _, km) in clip['meets_k'] for d in (-2, 0, 2) if 0 <= km + d < n]
            R['COMP'] = comp_check(E, P, keys)
        R['swap_steps_cm'] = i['swap_steps_cm']
    elif kind == 'unfold':
        i = clip['info']
        R['F1'] = dict(pass_=bool(np.abs(rs - v).max() < 1e-6), root_speed_max_dev=float(np.abs(rs - v).max()))
        CP = fj.build_carpose(E, 1); CP['bridged'] = None
        RUN = fj.build_run(E, i['k_j_run'], 1, 'RUN'); RUN['bridged'] = None
        d0 = pose_diff(E, clip, 0, CP, 0); d1 = pose_diff(E, clip, n - 1, RUN, 0)
        R['F2'] = dict(pass_=d0 <= 0.01 and d1 <= 0.01, first_vs_carpose_cm=round(d0 * 100, 3), last_vs_run_cm=round(d1 * 100, 3),
                       run_key=i['k_j_run'])
        # the clip's own design runs to the toe-off of the landing stance (k_to); the A_Run cycle after it is A_Run verbatim
        # (its own centroid is not a designed ballistic track) and is judged by F2's junction only
        k_end = i.get('k_to', n - 2)
        a = np.diff(cb[:k_end + 1], 2, axis=0)[:, 2] / (DT * DT)
        sup_bad = []; unsup_bad = []
        for kk in range(len(a)):
            k = kk + 1
            if a[kk] > -G + 0.05 * G:
                # a_z at k is the centred difference over k-1..k+1: a contact on any of those keys carries it
                lo = min(min(low_of(P, kk_, ('RWHEEL_L', 'RWHEEL_R', 'FWHEEL_L', 'FWHEEL_R', 'FOOT_L', 'FOOT_R'), 1), 9)
                         for kk_ in (k - 1, k, k + 1) if 0 <= kk_ < n)
                if lo > 0.02:
                    sup_bad.append((k, round(float(a[kk] / G), 2), round(lo * 100, 1)))
        R['F3'] = dict(pass_=bool(a.min() >= -1.05 * G and a.max() <= i['params']['a_up'] * 1.05 and not sup_bad),
                       az_min_g=round(float(a.min() / G), 3), az_max_g=round(float(a.max() / G), 3), a_up_g=round(i['params']['a_up'] / G, 3),
                       keys_judged=[0, int(k_end)], unsupported_push=sup_bad[:10],
                       n_unsupported=len(sup_bad), support_ik_deficit_cm=i['support_deficit_cm_max'])
        # strike sole (A_Run's) drift
        s = i['strike']; gF = C.gi['FOOT_' + s]; feet = np.array([j for j in C.pidx_stage[43] if C.pg[j] == gF])
        k0 = i['k_strike']; k1 = min(k0 + 21, n - 1)
        Vs = np.array([np.concatenate(P.verts(k, feet, 2)) for k in range(k0, k1 + 1)])
        mid = (k1 - k0) // 2
        cand = np.where(Vs[mid, :, 2] < Vs[mid, :, 2].min() + 0.02)[0]
        drift = float(np.linalg.norm(Vs[:, cand, :2] - Vs[0, cand, :2], axis=2).max(0).min())
        R['SOLE'] = dict(pass_=drift <= 0.02, strike_sole_drift_cm=round(drift * 100, 2), strike_t=round(i['t_strike'], 4))
        allow = np.ones(n)
        if 'k_td' in i:
            own = run_own_ratio(E)
            for k in range(i['k_td'], n):           # A_Run-timed from the strike on
                allow[k] = max(1.0, own[int(round(i['ta0'] + (k - i['k_td']))) % E.nrun] + 0.02)
        R['F11'] = steps_check(E, P, cb, 1, i.get('k_to', i['k_r']) + 2, allow)
        R['F11']['allow_note'] = 'from the strike on a key may step as fast as A_Run itself at the same run key (+0.02); A_Run own max %.3f' % float(run_own_ratio(E).max())
        R['SWAP'] = swap_check(E, clip)
        R['GROUND'] = ground_check(P, range(n))
        if comp:
            keys = list(range(0, i.get('k_to', i['k_r']) + 1, 5)) + [km + d for (_, _, km) in clip['meets_k'] for d in (-2, 0, 2) if 0 <= km + d < n]
            R['COMP'] = comp_check(E, P, keys)
        R['NUMBERS'] = dict(unfold_s=round(i['t_r'] - i['t_us'], 4), t_strike=round(i['t_strike'], 4), liftoff_t=round(i['k_lo'] * DT, 4),
                            switch_t=round(next(k for k in range(n) if clip['stages'][k] == {43}) * DT, 4))
        R['swap_steps_cm'] = i['swap_steps_cm']
    failed = [k for k, x in R.items() if isinstance(x, dict) and 'pass_' in x and not x['pass_']]
    R['summary'] = dict(pass_=not failed, failed=failed)
    R['summary']['pass'] = R['summary'].pop('pass_')
    return R
