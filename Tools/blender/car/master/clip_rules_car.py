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
     on from switch_t, tyre bottoms at z 0) >= switch_t + 2 frames (2/24 s); D57: switch_t 0.50-0.65 s after take-off (DONE_WIN_S,
     the fold done around the apex) and the complete car then falls >= 0.55 s (CAR_FALL_MIN_S) before touchdown
 F11 nothing pops: on every consecutive key pair each group's world rotation step <= F11_FAC x the jet fold clip's largest step of
     its jet group, each visible vertex step relative to the bridged centroid's step <= F11_FAC x the jet group's largest (x H/8);
     F11_FAC = fold_jump.F11_FAC = 2.0 since D57 (the faster fold; 1.25 before), the same for the unfold;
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
 QUICK (D57, the fold's mirror) the unfold is complete (the reversed chain at the robot, lab 11, the robot alone on screen)
    0.45-0.65 s after the kick's lift-off (UNF_DONE_WIN_S), before the strike; the robot then falls and lands running (LANDRUN)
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


F11_SUB = 1                # fix10: F11 / GROUND on every visible vertex in the final check (the tuner samples every 4th)


def steps_check(E, P, cb, k0, k1, allow=None, sub=1):
    """F11 on keys k0..k1; allow[k] (optional) = the limit factor of key k (default 1: A_Run-timed keys may step as fast as
    A_Run itself does at the same run key)"""
    C = E.C; rworst = (0, -1, ''); vworst = (0, -1, ''); over = []
    lim = (lambda k: 1.0) if allow is None else (lambda k: float(allow[k]))
    prevR = None; prevV = {}
    for k in range(k0, k1 + 1):
        R, p = P.groups(k)
        idx = P.vis_idx(k)
        V = {int(j): v for j, v in zip(idx, P.verts(k, idx, sub))}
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
                vert_worst=dict(ratio=round(vworst[0], 3), k=vworst[1], group=vworst[2]), n_over=len(over), over=over[:20], over_all=over)


def step_series(E, clip, k0, k1, skip=None):
    """F11's per-key worst ratio (max over groups of rotation and visible-vertex steps / limits), keys k0..k1 (index = key);
    skip(k, group) -> True leaves that group out on key k (the fold tuner's chain-only feedback)"""
    C = E.C; P = Poser(clip, C); cb = clip['bridged']; out = np.zeros(clip['n'])
    prevR = None; prevV = {}
    for k in range(k0, k1 + 1):
        R, p = P.groups(k)
        idx = P.vis_idx(k)
        V = {int(j): v for j, v in zip(idx, P.verts(k, idx, 4))}
        if prevR is not None:
            r = 0.0
            for g in C.gnames:
                if g != 'WORLD' and not (skip and skip(k, g)):
                    r = max(r, cl.rot_angle_deg(prevR[C.gi[g]], R[C.gi[g]]) / E.lim_rot[g])
            dc = cb[k] - cb[k - 1]
            for j, v in V.items():
                if j in prevV:
                    g = C.gnames[C.pg[j]]
                    if skip and skip(k, g, j):
                        continue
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


def ground_check(P, keys, lim=-0.01, sub=1):
    worst = (9.0, -1)
    for k in keys:
        idx, vs = _keys_pose(P, k, sub)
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
    ours = []; chain = []; lit = []; worst = {'excess_cm': -1}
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
            lit.append(rec)
            if ref is None and f['excess_cm'] > COMP_LIMIT * 100 or (ref is not None and add > COMP_LIMIT * 100):
                ours.append(rec)
    # fix10 (p10_check major): judged LITERALLY on the clip as shown, whatever the cause; the chain-own / P10-added split is
    # reported so the chain round gets its list (agg_literal: per cluster, worst excess, keys, whether the lab has it too)
    agg = {}
    for f in lit:
        kk = (f['stage'], tuple(f['groups']), tuple(sorted(f['parts'])))
        a_ = agg.setdefault(kk, dict(stage=f['stage'], groups=f['groups'], parts=f['parts'], n=0, worst_cm=0.0, k0=f['k'], k1=f['k'],
                                     in_chain=False, worst_added_cm=-99.0))
        a_['n'] += 1; a_['worst_cm'] = max(a_['worst_cm'], f['excess_cm']); a_['k0'] = min(a_['k0'], f['k']); a_['k1'] = max(a_['k1'], f['k'])
        a_['in_chain'] |= f['chain_excess_cm'] is not None; a_['worst_added_cm'] = max(a_['worst_added_cm'], f['added_cm'])
    aggl = sorted(agg.values(), key=lambda x: -x['worst_cm'])
    return dict(pass_=not lit, judged='literal (fix10)', n_fail=len(lit), worst=max(lit, key=lambda f: f['excess_cm']) if lit else None,
                n_clusters=len(aggl), clusters=aggl[:40], n_added_over_chain=len(ours), worst_added=worst, chain_own_fails=len(chain),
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


# ------------------------------------------------------------------------------------------------ fix10 rules
TUCK_LIMBS = ('THIGH', 'SHIN', 'FOOT', 'UPPERARM', 'FOREARM', 'HAND')
TUCK_DONE_S = 0.2          # D53: tucked within ~0.12-0.2 s of toe-off
DONE_WIN_S = (0.50, 0.65)  # D57: the fold (tug + chain) is complete 0.5-0.65 s after take-off (around the apex)
CAR_FALL_MIN_S = 0.55      # D57: then the complete car falls the rest (~0.6-0.7 s) before touchdown
AIRTIME_S = (1.2, 1.3)     # D57: airtime ~1.2-1.3 s (reported with DONE; the drop ~3 m)
UNF_DONE_WIN_S = (0.45, 0.65)  # D57 unfold mirror: the unfold complete 0.45-0.65 s after the kick's lift-off, then the robot falls
TUCK_HOLD_S = 0.1          # "held": every limb group stays within TUCK_TOL_DEG of the tuck for >= 0.1 s
TUCK_TOL_DEG = 3.0
TUCK_KNEE_MIN = 60.0       # knee flexion relative to the rest pose (identity locals), deg
TUCK_HIP_MIN = 45.0        # hip flexion (thigh forward of its rest direction, torso frame), deg
TUCK_ELBOW_MIN = 45.0      # elbow flexion relative to rest, deg
TUCK_FEET_DY = 0.5         # feet under the hips: foot pivot within 0.5 m fore-aft of its hip pivot (torso frame), m
SCISSOR_DY = 0.4           # no fore-aft scissor after the tuck: |foot L - foot R| fore-aft (torso frame) <= 0.4 m
MONO_TOL_DEG = 2.0         # one monotone move: the angle to the end pose / the knee / elbow never turns back by more
SWAP_STEP_CM = 15.0        # SWAPC (proposed, the lead to confirm; calibrated on the chain's own swaps with chain-posed limbs:
                           # p95 17-21 cm, steps 5-10 cm except 42>34 ~40 cm): the visible centroid step at a swap's meet key
SWAP_SIL_P95_CM = 25.0     #   and the 95th percentile of each stage's vertices' distance to the other stage's surface
NSIL = 2500
FEET_TOL_CM = 2.0          # FEETUP (fix11, D56 "legs tucked up, never hanging"): no foot below the body's lowest point
FEET_PITCH_DEG = 45.0      #   (TORSO / HOOD / ROOF visible vertices) on every air key once the torso has pitched over by this
                           #   much (an upright tuck has its feet under the hips by design: TUCK's feet rule) and on every key
                           #   of the legs' fold into the rear quarters
LAND_NEAR = 0.15           # LANDRUN (fix11): before its final descent the strike foot stays >= 15 cm above the road
IMPULSE_PEAK_G = 7.0       # F3 (D55): an impulsive push (the fold's take-off stance, the unfold's kick, the robot's landing
                           #   stances) may peak at ~7 g ground reaction (a_z <= 6 g) and never pulls; A20 (+1.5 g) elsewhere


def _limb_geo(E, clip, k):
    C = E.C; Gt = clip['Gt'][k]; R, p = mc.group_world(C, Gt, clip['Gq'][k]); iT = C.gi['TORSO']; RT = R[iT]
    out = {'rel': {}, 'loc': {}, 'knee': {}, 'elbow': {}, 'thigh_T': {}, 'foot_dy': {}, 'foot_y': {}}
    for s in 'LR':
        for b in TUCK_LIMBS:
            g = b + '_' + s; out['rel'][g] = RT.T @ R[C.gi[g]]
            out['loc'][g] = R[C.gpar[C.gi[g]]].T @ R[C.gi[g]]          # the joint's own rotation (relative to its parent)
        u = lambda a, c: (R[C.gi[a]] @ (Gt[C.gi[c]] / np.linalg.norm(Gt[C.gi[c]])))
        th, sh = u('THIGH_' + s, 'SHIN_' + s), u('SHIN_' + s, 'FOOT_' + s)
        ua, fa = u('UPPERARM_' + s, 'FOREARM_' + s), u('FOREARM_' + s, 'HAND_' + s)
        out['knee'][s] = math.degrees(math.acos(np.clip(th @ sh, -1, 1)))
        out['elbow'][s] = math.degrees(math.acos(np.clip(ua @ fa, -1, 1)))
        out['thigh_T'][s] = RT.T @ th
        hip = RT.T @ (p[C.gi['THIGH_' + s]] - p[iT]); ft = RT.T @ (p[C.gi['FOOT_' + s]] - p[iT])
        out['foot_dy'][s] = float((ft[1] - hip[1]) * H); out['foot_y'][s] = float(ft[1] * H)
    return out


def _rest_geo(E):
    if '_rest_geo' not in E.__dict__:
        Gt, Gq, Pt, Pq, Ps = E.lab_pose(11.0); Gq = Gq.copy()
        for g in E.C.gnames:
            if g.rsplit('_', 1)[0] in TUCK_LIMBS:
                Gq[E.C.gi[g]] = [1.0, 0, 0, 0]
        c = dict(Gt=Gt[None], Gq=Gq[None]); E._rest_geo = _limb_geo(E, c, 0)
    return E._rest_geo


def _turnback(x):
    """largest rise of a series that should never increase (cumulative minimum excess)"""
    x = np.asarray(x, float); return float((x - np.minimum.accumulate(x)).max()) if len(x) else 0.0


def _design_clip(E, clip):
    """the clip with every limb group's joint offset (Gt) put back to the robot's own (rest): what the master's ROTATIONS do,
    apart from the chain's joint offsets (the chain round's)"""
    Gt0 = E.lab_pose(11.0)[0]; c = dict(Gt=clip['Gt'].copy(), Gq=clip['Gq'])
    for g in E.C.gnames:
        if g.rsplit('_', 1)[0] in TUCK_LIMBS:
            c['Gt'][:, E.C.gi[g]] = Gt0[E.C.gi[g]]
    return c


def feet_up(E, clip, k0, k_move0):
    """FEETUP: feet lowest vertex vs the body's lowest (TORSO / HOOD / ROOF visible parts) per key from k0; judged where the
    torso has pitched >= FEET_PITCH_DEG from upright or from the legs' move start (k_move0) on"""
    C = E.C; P = Poser(clip, C); body = {C.gi[g] for g in ('TORSO', 'HOOD', 'ROOF') if g in C.gi}
    feet = {C.gi[g] for g in ('FOOT_L', 'FOOT_R')}; iT = C.gi['TORSO']
    rows = []; worst = (9e9, -1); worst_all = (9e9, -1); d_ref = None; wm = (9e9, -1)
    for k in range(k0, clip['n']):
        R, p = mc.group_world(C, clip['Gt'][k], clip['Gq'][k])
        pitch = math.degrees(math.acos(np.clip((R[iT] @ np.array([0, 0, 1.0]))[2], -1, 1)))
        idx = P.vis_idx(k); idx = idx[np.isin(C.pg[idx], list(body | feet))]
        lo_b = 9e9; lo_f = 9e9
        for j, v in zip(idx, P.verts(k, idx, 2)):
            z = float(v[:, 2].min())
            if C.pg[j] in feet:
                lo_f = min(lo_f, z)
            else:
                lo_b = min(lo_b, z)
        if lo_b > 1e8 or lo_f > 1e8:
            continue
        d = (lo_f - lo_b) * 100
        if d_ref is None:
            d_ref = d                    # the held tuck (k0): an upright tuck has its feet under the hips by design
        judged = pitch >= FEET_PITCH_DEG or k >= k_move0
        # D57 (fast fold: the legs' move can start before the body has pitched over): pitched >= FEET_PITCH_DEG -> the feet stay
        # above the body's lowest point; during the legs' move before that -> no foot sinks below its held-tuck level (the legs
        # never hang down out of the tuck)
        lim = -FEET_TOL_CM if pitch >= FEET_PITCH_DEG else min(-FEET_TOL_CM, d_ref - FEET_TOL_CM)
        if d < worst_all[0]:
            worst_all = (d, k)
        if judged and d < worst[0]:
            worst = (d, k)
        if judged and d - lim < wm[0]:
            wm = (d - lim, k)
        if (k - k0) % 6 == 0:
            rows.append([k, round(pitch, 1), round(d, 1), judged])
    return dict(pass_=bool(wm[0] >= 0), worst_margin_cm=round(wm[0], 1), k_worst_margin=int(wm[1]),
                tuck_level_cm=round(d_ref, 1) if d_ref is not None else None,
                worst_judged_cm=round(worst[0], 1), k_worst=int(worst[1]),
                worst_any_air_cm=round(worst_all[0], 1), k_worst_any=int(worst_all[1]), tol_cm=FEET_TOL_CM, pitch_from_deg=FEET_PITCH_DEG,
                judged_from_k_move=int(k_move0), series_k_pitch_footminusbody_cm_judged=rows,
                what='feet never below the body (TORSO / HOOD / ROOF) lowest point once pitched >= %.0f deg, never below their held-tuck '
                     'level during the legs\' move before that: legs tucked UP, never hanging (D56 / D57)' % FEET_PITCH_DEG)


def tuck_check(E, clip, k_to):
    """TUCK, measured on the geometry (not the clip's parameters): every leg AND arm group's rotation relative to TORSO reaches a
    pose it then HOLDS (within TUCK_TOL_DEG for TUCK_HOLD_S) within TUCK_DONE_S of toe-off; at that tuck the knees are flexed
    >= TUCK_KNEE_MIN and the hips >= TUCK_HIP_MIN relative to the rest pose, the elbows >= TUCK_ELBOW_MIN, the feet under the hips;
    toe-off -> tuck is one tug (each group's angle to the tuck never turns back); tuck -> the end (the car) is ONE monotone move
    (each group's angle to its end pose, every knee and elbow angle never turn back by more than MONO_TOL_DEG), and the feet never
    scissor fore-aft"""
    C = E.C; n = clip['n']; rest = _rest_geo(E)
    geo = [_limb_geo(E, clip, k) for k in range(n)]
    groups = list(geo[0]['rel'])
    nh = int(round(TUCK_HOLD_S / DT))
    k_h = None
    for k in range(k_to, n - nh):
        if all(cl.rot_angle_deg(geo[k]['rel'][g], geo[kk]['rel'][g]) <= TUCK_TOL_DEG for g in groups for kk in range(k + 1, k + nh + 1)):
            k_h = k; break
    if k_h is None:
        return dict(pass_=False, reason='no held tuck after toe-off')
    t_h = (k_h - k_to) * DT; T = geo[k_h]
    knee = {s: round(T['knee'][s] - rest['knee'][s], 1) for s in 'LR'}
    elbow = {s: round(T['elbow'][s] - rest['elbow'][s], 1) for s in 'LR'}
    hip = {}
    for s in 'LR':
        a = rest['thigh_T'][s]; b = T['thigh_T'][s]
        ang = math.degrees(math.acos(np.clip(a @ b, -1, 1)))
        hip[s] = round(ang if b[1] < a[1] else -ang, 1)          # forward = -Y (torso frame)
    feet = {s: round(T['foot_dy'][s], 2) for s in 'LR'}
    # one tug: toe-off -> tuck (each group's angle to the tuck pose never turns back)
    tug_back = {g: round(_turnback([cl.rot_angle_deg(geo[k]['rel'][g], T['rel'][g]) for k in range(k_to, k_h + 1)]), 2) for g in groups}
    # one move: tuck -> end. fix11: the arms' one move ends where they join the chain (arm_join: just after the last swap, so
    # the chain's own door close, forearm / hand L 74 -> 94, plays progressively); it is judged tuck -> join and the door
    # close after it is reported (DOORS); the legs are judged tuck -> the car (the clip's end)
    lw = (clip.get('info') or {}).get('limb_windows') or {}
    k_arm = min(int(round(lw['arm']['move1'] / DT)), n - 1) if 'arm' in lw else n - 1
    # how long the tuck is held: from k_h while every group stays within TUCK_TOL_DEG of it
    k_r = k_h
    while k_r + 1 < n and all(cl.rot_angle_deg(geo[k_r + 1]['rel'][g], T['rel'][g]) <= TUCK_TOL_DEG for g in groups):
        k_r += 1
    nheld = k_r - k_h

    def settled(series):
        # D57: the one move is judged from the held tuck's settled end: inside the held window (every group within
        # TUCK_TOL_DEG) the series may still settle (the tug's tail, the chain's joint offsets moving under a held rotation);
        # the move starts at the held window's extreme in the move's direction (a turn-back after it is judged)
        a = np.asarray(series, float)
        if len(a) < 2 or nheld <= 0:
            return a
        h = a[:min(nheld, len(a) - 1) + 1]
        j0 = int(np.argmax(h)) if a[-1] <= a[0] else int(np.argmin(h))
        return a[j0:]
    is_arm = lambda g: g.rsplit('_', 1)[0] in ('UPPERARM', 'FOREARM', 'HAND')
    kend = lambda g: k_arm if is_arm(g) else n - 1
    # fix11: each JOINT's own rotation (relative to its parent group) moves once toward its end (the knee / elbow angles are
    # judged on their own below); the same relative to TORSO (a distal group carries its parents' moves) is reported
    mv_back = {g: round(_turnback(settled([cl.rot_angle_deg(geo[k]['loc'][g], geo[kend(g)]['loc'][g]) for k in range(k_h, kend(g) + 1)])), 2)
               for g in groups}
    mv_back_torso = {g: round(_turnback(settled([cl.rot_angle_deg(geo[k]['rel'][g], geo[kend(g)]['rel'][g]) for k in range(k_h, kend(g) + 1)])), 2)
                     for g in groups}
    def mono(series):
        a = settled(series); return round(min(_turnback(a), _turnback(-a)), 2)
    knee_back = {s: mono([geo[k]['knee'][s] for k in range(k_h, n)]) for s in 'LR'}
    elbow_back = {s: mono([geo[k]['elbow'][s] for k in range(k_h, k_arm + 1)]) for s in 'LR'}
    scissor = round(max(abs(geo[k]['foot_y']['L'] - geo[k]['foot_y']['R']) for k in range(k_h, n)), 2)
    # the same with the robot's own joint offsets (the master's rotations only; the rest is the chain's joint offsets)
    dc = _design_clip(E, clip); dgeo = [_limb_geo(E, dc, k) for k in range(n)]
    design = dict(knee_turnback_deg={s: mono([dgeo[k]['knee'][s] for k in range(k_h, n)]) for s in 'LR'},
                  feet_scissor_max_m=round(max(abs(dgeo[k]['foot_y']['L'] - dgeo[k]['foot_y']['R']) for k in range(k_h, n)), 2),
                  move_turnback_deg={g: round(_turnback([cl.rot_angle_deg(dgeo[k]['loc'][g], dgeo[kend(g)]['loc'][g])
                                                         for k in range(k_h, kend(g) + 1)]), 2) for g in groups},
                  note='rotations as built, every limb joint offset = the robot\'s own: what the master designs; the literal '
                       'numbers above also carry the chain\'s joint offsets (hips / knees moving inside the mid stages)')
    doors = dict(k_join=int(k_arm), keys_after_join=int(n - 1 - k_arm),
                 s_after_join=round((n - 1 - k_arm) * DT, 3),
                 elbow_change_after_join_deg={s: round(geo[n - 1]['elbow'][s] - geo[k_arm]['elbow'][s], 1) for s in 'LR'},
                 forearm_turn_after_join_deg={s: round(cl.rot_angle_deg(geo[k_arm]['rel']['FOREARM_' + s], geo[n - 1]['rel']['FOREARM_' + s]), 1) for s in 'LR'})
    ok = (t_h <= TUCK_DONE_S + 1e-9 and min(knee.values()) >= TUCK_KNEE_MIN and min(hip.values()) >= TUCK_HIP_MIN
          and min(elbow.values()) >= TUCK_ELBOW_MIN and max(abs(x) for x in feet.values()) <= TUCK_FEET_DY
          and max(tug_back.values()) <= MONO_TOL_DEG)
    ok_move = (max(mv_back.values()) <= MONO_TOL_DEG and max(knee_back.values()) <= MONO_TOL_DEG
               and max(elbow_back.values()) <= MONO_TOL_DEG and scissor <= SCISSOR_DY)
    held = {}
    for g in groups:
        kk = k_h
        while kk + 1 < n and cl.rot_angle_deg(geo[kk + 1]['rel'][g], T['rel'][g]) <= TUCK_TOL_DEG:
            kk += 1
        held[g] = round((kk - k_h) * DT, 3)
    return dict(pass_=bool(ok), move_pass=bool(ok_move), tuck_reached_s_after_toeoff=round(t_h, 4), held_all_s=round((k_r - k_h) * DT, 3),
                held_per_group_s=held, k_tuck=int(k_h),
                knee_flex_from_rest_deg=knee, hip_flex_from_rest_deg=hip, elbow_flex_from_rest_deg=elbow, feet_dy_from_hip_m=feet,
                tug_turnback_deg_max=max(tug_back.values()), move_turnback_deg=mv_back, knee_turnback_deg=knee_back,
                elbow_turnback_deg=elbow_back, feet_scissor_max_m=scissor, design_only=design, doors=doors, k_arm_join=int(k_arm),
                move_turnback_torso_frame_deg=mv_back_torso,
                limits=dict(done_s=TUCK_DONE_S, tol_deg=TUCK_TOL_DEG, knee=TUCK_KNEE_MIN, hip=TUCK_HIP_MIN, elbow=TUCK_ELBOW_MIN,
                            feet_dy=TUCK_FEET_DY, scissor=SCISSOR_DY, mono_tol=MONO_TOL_DEG))


def _nearest(A, B):
    """distance of every point of A to its nearest point of B (chunked brute force)"""
    out = np.empty(len(A))
    for i in range(0, len(A), 256):
        d = ((A[i:i + 256, None, :] - B[None, :, :]) ** 2).sum(-1); out[i:i + 256] = np.sqrt(d.min(1))
    return out


def swap_cont_check(P, ov):
    """SWAPC: at every swap's meet key the old and new stage must look like the same body: visible-centroid step <= SWAP_STEP_CM,
    and each stage's vertices lie within SWAP_SIL_P95_CM (95th percentile) of the other stage's (no part appearing or vanishing)"""
    C = P.C; rows = []; ok = True
    for (a, b, k0, k1, km) in ov:
        ia = np.array([j for j in P.vis_idx(km) if C.stage[j] == a]); ib = np.array([j for j in P.vis_idx(km) if C.stage[j] == b])
        if len(ia) == 0 or len(ib) == 0:
            continue
        VA = np.concatenate(P.verts(km, ia)); VB = np.concatenate(P.verts(km, ib))
        rng = np.random.default_rng(0)
        VA = VA[rng.choice(len(VA), min(NSIL, len(VA)), replace=False)]; VB = VB[rng.choice(len(VB), min(NSIL, len(VB)), replace=False)]
        dab = _nearest(VA, VB); dba = _nearest(VB, VA)
        step = float(np.linalg.norm(P.stage_centroid(km, b) - P.stage_centroid(km, a)) * 100)
        p95 = max(float(np.percentile(dab, 95)), float(np.percentile(dba, 95))) * 100
        r = dict(swap=f'{a}>{b}', k_meet=int(km), centroid_step_cm=round(step, 1), sil_p95_cm=round(p95, 1),
                 old_to_new_max_cm=round(float(dab.max()) * 100, 1), new_to_old_max_cm=round(float(dba.max()) * 100, 1),
                 pass_=bool(step <= SWAP_STEP_CM and p95 <= SWAP_SIL_P95_CM))
        ok &= r['pass_']; rows.append(r)
    return dict(pass_=bool(ok), swaps=rows, limits=dict(step_cm=SWAP_STEP_CM, sil_p95_cm=SWAP_SIL_P95_CM, status='proposed, lead to confirm'))


# ------------------------------------------------------------------------------------------------ the checks
def shape_diff(E, A, ka, B, kb, sub=3):
    """fold9: max vertex distance (m) between key ka of clip A and key kb of clip B over the parts visible in both, each relative
    to its own visible-surface centroid (the junction measure of the export's verify: shape, centroid aligned)"""
    C = E.C
    idx = np.array(sorted(set(np.where(A['vis'][ka])[0].tolist()) & set(np.where(B['vis'][kb])[0].tolist())))
    if len(idx) == 0:
        return float('inf')
    PA = Poser(A, C); PB = Poser(B, C)
    va = PA.verts(ka, idx, sub); vb = PB.verts(kb, idx, sub)
    ca = np.concatenate(va).mean(0); cb_ = np.concatenate(vb).mean(0)
    return float(max(np.linalg.norm((x - ca) - (y - cb_), axis=1).max() for x, y in zip(va, vb)))


def unfoldfall_rules(E, clip, R, P, cb, rs, v, comp=True):
    """fold9 (SPEC_LAMBO 2.11, PLAN contract 3): A_UnfoldFall, the plain air unfold (unfold_fall.py). The rules that fit: F1 (the
    carrier), F2 (starts on A_CarPose, ENDS on A_FallPose key 0: 0 cm, shape with the centroid aligned), AIR (the stored centroid
    over the root = (0, 0, AIRZ) on every key, zero residual), F11 (2.0 x the jet's steps), SWAP (one 5-key overlap per swap; the
    hand-over fade gives it one solid key), SWAPC (no pop), COMP (literal, every key), QUICK (the unfold complete 0.45-0.65 s
    after unfold_start), LEGMOVE (the legs' tuck out of the car: ONE monotone move per leg joint into the fall pose, no knee
    turn-back)"""
    import fold_jump as fj, unfold_fall as uf
    C = E.C; n = clip['n']; i = clip['info']; prm = i['params']
    R['F1'] = dict(pass_=bool(np.abs(rs - v).max() < 1e-6), root_speed_max_dev=float(np.abs(rs - v).max()))
    CP = fj.build_carpose(E, 1); CP['bridged'] = None
    FGt, FGq, fm = uf.fall_pose(E, prm.get('fall_pose') or '', int(prm.get('fall_key', 0)))
    FP = fj.new_clip(E, 1, 'A_FallPose'); FP['Gt'][0] = FGt; FP['Gq'][0] = FGq
    Pr = E.lab_pose(11.0)[2:]; FP['Pt'][0], FP['Pq'][0], FP['Ps'][0] = Pr[0], Pr[1], Pr[2]
    FP['stages'] = [{43}]; fj.set_vis(E, FP); FP['bridged'] = None
    d0 = shape_diff(E, clip, 0, CP, 0); d1 = shape_diff(E, clip, n - 1, FP, 0)
    R['F2'] = dict(pass_=bool(d0 <= 0.01 and d1 <= 0.0001), first_vs_carpose_cm=round(d0 * 100, 4), last_vs_fallpose_cm=round(d1 * 100, 4),
                   fall_pose=fm, what='starts on A_CarPose (1 cm), ends on A_FallPose key 0 (0 cm): shape, centroid aligned')
    rel = cb - clip['root']; dev = float(np.abs(rel - np.array([0.0, 0.0, fj.AIRZ])).max())
    # the shown stage at the first (the car) and the last key (the robot): no 'act' array needed (a re-judged clip has none)
    vis_rel = [(P.stage_centroid(k, s_) - clip['root'][k]) for k, s_ in ((0, 32), (n - 1, 43))]
    R['AIR'] = dict(pass_=bool(dev <= 1e-6), stored_rel_dev_mm=round(dev * 1000, 5), airz_cm=round(fj.AIRZ * 100, 2),
                    visible_rel_first_cm=np.round(vis_rel[0] * 100, 2).tolist(), visible_rel_last_cm=np.round(vis_rel[1] * 100, 2).tolist(),
                    what='one air phase: the stored (D46 bridged, robot-end offset spread over the fall-pose blend) centroid over the '
                         'root = (0, 0, AIRZ) exactly; the root never rotates (no nose-up from RIG_WORLD, rule 32)')
    R['F11'] = steps_check(E, P, cb, 1, n - 1, sub=F11_SUB)
    R['SWAP'] = swap_check(E, clip)
    R['SWAPC'] = swap_cont_check(P, overlaps(P))
    if comp:
        # judged on every key before the protected end (unfold_fall.protect_end: from there the parts are A_FallPose's own, so
        # its own gaps are reported, not judged: they belong to the P12 clip that plays next)
        ep = i.get('end_protect') or {}; k_j = int(ep.get('k_from', n))
        R['COMP'] = comp_check(E, P, list(range(0, k_j)))
        own = comp_check(E, P, [n - 1])
        R['COMP']['fall_pose_own'] = dict(n_fail=own.get('n_fail'), worst=own.get('worst'), keys_judged_until=k_j - 1,
                                          note='A_FallPose key 0 itself (the last key, exact): reported for P12, not judged here')
    k_sw = next(k for k in range(n) if clip['stages'][k] == {43})
    k_ch = next((k for k in range(n) if not np.isnan(clip['L'][k]) and clip['L'][k] <= 11.0 + 1e-6), n - 1)
    k_dn = max(k_ch, k_sw); t_dn = (k_dn - i['k_us']) * DT
    R['QUICK'] = dict(pass_=bool(UNF_DONE_WIN_S[0] - 1e-9 <= t_dn <= UNF_DONE_WIN_S[1] + 1e-9),
                      unfold_end_after_start_s=round(t_dn, 4), robot_alone_after_start_s=round((k_sw - i['k_us']) * DT, 4),
                      fall_pose_reached_s=round(i['t_reach'] - i['t_us'], 4), window_s=list(UNF_DONE_WIN_S),
                      what='D57 quick: the reversed chain complete (lab 11, the robot alone) 0.45-0.65 s after unfold_start')
    # LEGMOVE: from the leg move's start (the meeting into the robot) to the end
    k_m0 = int(math.floor(i['t_m0'] / DT)); geo = [_limb_geo(E, clip, k) for k in range(k_m0, n)]
    legs = [b + '_' + s for s in 'LR' for b in TUCK_LIMBS if b in ('THIGH', 'SHIN', 'FOOT')]
    tb = {g: round(_turnback([cl.rot_angle_deg(x['loc'][g], geo[-1]['loc'][g]) for x in geo]), 2) for g in legs}
    kn = {s: round(_turnback([abs(x['knee'][s] - geo[-1]['knee'][s]) for x in geo]), 2) for s in 'LR'}
    R['LEGMOVE'] = dict(pass_=bool(max(tb.values()) <= MONO_TOL_DEG and max(kn.values()) <= MONO_TOL_DEG), move_turnback_deg=tb,
                        knee_turnback_deg=kn, knee_start_end_deg={s: [round(geo[0]['knee'][s], 1), round(geo[-1]['knee'][s], 1)] for s in 'LR'},
                        what='the legs leave the car in ONE monotone move per joint into the fall pose (no knee turn-back > %.0f deg)' % MONO_TOL_DEG)
    R['NUMBERS'] = dict(duration_s=round((n - 1) * DT, 4), unfold_start_t=round(i['t_us'], 4), switch_t=round(k_sw * DT, 4),
                        unfold_end_after_start_s=round(t_dn, 4), reach_t=round(i['t_reach'], 4),
                        robot_offset_cm=i['robot_offset_cm'])
    R['swap_steps_cm'] = i['swap_steps_cm']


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
        # TUCK (fix10): measured on the geometry, legs AND arms (tuck_check)
        R['TUCK'] = tuck_check(E, clip, k_to)
        R['TUCK']['design'] = dict(t_tuck_end_param=round(i['t_tuck_end'] - i['t_to'], 4), limb_windows=i.get('limb_windows'))
        mv = {k_: R['TUCK'].get(k_) for k_ in ('move_turnback_deg', 'knee_turnback_deg', 'elbow_turnback_deg', 'feet_scissor_max_m',
                                                'design_only', 'move_turnback_torso_frame_deg')}
        lw = i.get('limb_windows') or {}
        k_m0 = int(round(lw['leg']['move0'] / DT)) if 'leg' in lw else n - 1
        R['FEETUP'] = feet_up(E, clip, R['TUCK'].get('k_tuck', k_to), k_m0)
        dr = R['TUCK'].get('doors', {})
        R['DOORS'] = dict(pass_=bool(dr.get('s_after_join', 0) >= 0.1), **dr,
                          what='the doors (forearm / hand groups in the car stage) close on the chain after the arms join it, '
                               'over >= 0.1 s (not in the last key); their steps are judged by F11')
        R['TUCKMOVE'] = dict(pass_=bool(R['TUCK'].pop('move_pass', False)), what='tuck -> car: one monotone move per group, no knee / elbow '
                             'turn-back > %.0f deg, no fore-aft scissor > %.1f m' % (MONO_TOL_DEG, SCISSOR_DY), **mv)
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
        t_fold = t_end - i['t_to']
        R['DONE'] = dict(pass_=bool(clip['stages'][-1] == {32} and abs(clip['L'][-1] - 94.0) < 1e-6 and dcar <= 0.01 and gang <= 0.5
                                   and abs(pit) <= 5 and abs(rol) <= 5 and tau >= 2 / 24
                                   and DONE_WIN_S[0] - 1e-9 <= t_fold <= DONE_WIN_S[1] + 1e-9 and tau >= CAR_FALL_MIN_S - 1e-9),
                         fold_end_after_takeoff_s=round(t_fold, 4), car_fall_s=round(tau, 4), window_s=list(DONE_WIN_S),
                         car_fall_min_s=CAR_FALL_MIN_S,
                         stages_end=sorted(clip['stages'][-1]), L_end=float(clip['L'][-1]), carpose_vertex_cm=round(dcar * 100, 3),
                         carpose_group_deg=round(gang, 3), pitch_deg=round(pit, 3), roll_deg=round(rol, 3),
                         tyre_bottom_at_switch_m=round(float(zt), 3), switch_t=round(t_end, 4), touchdown_t=round(t_td, 4),
                         margin_s=round(tau, 4), margin_frames_24=round(tau * 24, 2), margin_keys_120=round(tau * 120, 1),
                         landing_vz=round(float(-vz_td), 3))
        # air numbers
        k_ap = k_to + int(np.argmax(cb[k_to:, 2]))
        R['NUMBERS'] = dict(airtime_s=round(t_td - i['t_to'], 4), airtime_window_s=list(AIRTIME_S),
                            fold_end_after_takeoff_s=round(t_fold, 4), car_fall_s=round(tau, 4),
                            fold_end_rel_apex_s=round(t_end - k_ap * DT, 4),
                            apex_m=round(float(cb[k_ap, 2]), 3),
                            drop_apex_to_landing_m=round(float(cb[k_ap, 2] - E.car['c_car']), 3), landing_vz=round(float(-vz_td), 3),
                            takeoff_vz=round(i['push']['vz_to'], 3), fold_s=round(t_end - i['t_fs'], 4),
                            fold_start_after_toeoff_s=round(i['t_fs'] - i['t_to'], 4))
        R['F11'] = steps_check(E, P, cb, max(k_td, 1), n - 1, sub=F11_SUB)
        R['SWAP'] = swap_check(E, clip)
        R['SWAPC'] = swap_cont_check(P, overlaps(P))
        R['GROUND'] = ground_check(P, range(n), sub=1)
        # PUSH on the VISIBLE centroid too (p10_check medium): the robot stage's own centroid through the stance
        cv = np.array([P.stage_centroid(k, 43) for k in range(max(k_td - 1, 0), k_to + 2)])
        Fv = np.diff(cv[:, 2], 2) / (DT * DT) + G
        R['PUSH'].update(visible_peak_ground_g=round(float(Fv.max() / G), 3), visible_min_ground_g=round(float(Fv.min() / G), 3),
                         visible_rise_cm=round(float((cv[-2, 2] - cv[1, 2]) * 100), 1),
                         stored_rise_cm=round(float((cb[k_to, 2] - cb[k_td, 2]) * 100), 1))
        R['PUSH']['pass_'] = bool(R['PUSH']['pass_'] and Fv.min() >= -0.05 * G)
        # F3 (fix11, D55): the take-off stance is an impulsive push (<= IMPULSE_PEAK_G ground reaction, never pulling), the air
        # is ballistic (AIR), A20 elsewhere: the A_Run lead-in keys before the push foot's touchdown
        # the lead-in is judged on the VISIBLE robot centroid (A_Run's own body; the stored track carries the D46 robot-end
        # offset ramped in over these keys, bookkeeping only)
        cvl = np.array([P.stage_centroid(k, 43) for k in range(0, k_td + 1)])
        lead = np.diff(cvl[:, 2], 2) / (DT * DT)
        # (the lead-in keys are A_Run verbatim: its own visible-centroid a_z is reported, not judged - P2's run, F2 junction)
        R['F3'] = dict(pass_=bool(F.max() <= IMPULSE_PEAK_G * G * 1.0 and F.min() >= -0.05 * G and Fv.max() <= IMPULSE_PEAK_G * G),
                       takeoff_push_peak_ground_g=round(float(max(F.max(), Fv.max()) / G), 3), takeoff_push_min_ground_g=round(float(min(F.min(), Fv.min()) / G), 3),
                       lead_in_A_Run_own_az_g=[round(float(lead.min() / G), 3), round(float(lead.max() / G), 3)] if len(lead) else None,
                       impulse_cap_ground_g=IMPULSE_PEAK_G, a20_g=round(A20 / G, 2),
                       note='D55: an impulsive push may peak at ~7 g and never pulls; A20 (+1.5 g) is for sustained accelerations')
        if comp:
            keys = list(range(k_to, n))              # fix11: literal on EVERY air key (p10_recheck: sampling hid 2.7 cm)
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
                # spec 2.10 F3 support, per sample: a tyre within 1 cm or a sole within 5 cm of z 0
                lt = min(min(low_of(P, kk_, ('RWHEEL_L', 'RWHEEL_R', 'FWHEEL_L', 'FWHEEL_R'), 1), 9) for kk_ in (k - 1, k, k + 1) if 0 <= kk_ < n)
                ls = min(min(low_of(P, kk_, ('FOOT_L', 'FOOT_R'), 1), 9) for kk_ in (k - 1, k, k + 1) if 0 <= kk_ < n)
                if lt > 0.01 and ls > 0.05:
                    sup_bad.append((k, round(float(a[kk] / G), 2), round(min(lt, ls) * 100, 1)))
        # fix11 (D55): the impulsive pushes - the kick (squat end -> lift-off) and the robot's landing stances - may peak at
        # IMPULSE_PEAK_G ground reaction (a_z <= IMPULSE_PEAK_G - 1 g); A20 (+1.5 g) on every other key; never pulling (a_z >= -g)
        win = [('kick', i['k_sq'], i['k_lo'])]
        if 'k_to1' in i:
            win += [('landing stance 1', i['k_td'], i['k_to1']), ('landing stance 2', i['k_td2'], i['k_to'])]
        inwin = np.zeros(len(a), bool); peaks = {}
        for nm, k0_, k1_ in win:
            m = np.zeros(len(a), bool); m[max(k0_ - 1, 0):max(k1_, 0)] = True       # a[kk] = key kk + 1
            inwin |= m; peaks[nm] = round(float((a[m].max() + G) / G), 3) if m.any() else None
        cap = np.where(inwin, (IMPULSE_PEAK_G - 1.0) * G, A20)
        over = [(kk + 1, round(float(a[kk] / G), 2)) for kk in range(len(a)) if a[kk] > cap[kk] * 1.0 + 1e-9]
        R['F3'] = dict(pass_=bool(a.min() >= -1.05 * G and not over and not sup_bad),
                       az_min_g=round(float(a.min() / G), 3), az_max_g=round(float(a.max() / G), 3),
                       az_max_outside_impulses_g=round(float(a[~inwin].max() / G), 3) if (~inwin).any() else None,
                       impulse_peak_ground_g=peaks, impulse_cap_ground_g=IMPULSE_PEAK_G, a20_g=round(A20 / G, 3),
                       over=over[:10], keys_judged=[0, int(k_end)], unsupported_push=sup_bad[:10],
                       n_unsupported=len(sup_bad), support_ik_deficit_cm=i['support_deficit_cm_max'],
                       note='D55: the kick and the landing catch are impulsive pushes (<= ~7 g peak, never pulling); A20 elsewhere')
        # LANDRUN (fix11, D55: the robot lands running, no skim, no stutter): before the strike no foot comes within 2 cm of the
        # road (the strike foot: until its last 0.03 s) and the strike foot's height never rises again once it has started its
        # final descent (no near-touch and re-lift); the other foot stays >= 2 cm up until its own strike
        s_ = i['strike']; o_ = 'L' if s_ == 'R' else 'R'
        # judged from the moment the legs have left the car's rear quarters (the feet are part of the car's tail at lift-off)
        k_f = i['k_lo'] + int(round(i['params'].get('T_um', 0.35) / DT))
        zf = {sd: np.array([low_of(P, k, ('FOOT_' + sd,), 2) for k in range(k_f, i['k_td'] + 1)]) for sd in 'LR'}
        # the strike foot's final approach = the last run of keys over which its height never rises (1 cm tolerance) ending at
        # the strike; before it the foot stays >= LAND_NEAR above the road (a dip near the road and a re-lift = a stutter)
        z_ = zf[s_]; j_ = len(z_) - 1
        while j_ > 0 and z_[j_ - 1] >= z_[j_] - 0.01:
            j_ -= 1
        pre = z_[:j_]
        skim_s = float(pre.min()) if len(pre) else 9.0
        relift = float(z_[j_:].max() - z_[j_]) if len(z_) else 0.0
        zo = np.array([low_of(P, k, ('FOOT_' + o_,), 2) for k in range(k_f, max(i.get('k_td2', i['k_td']) - 2, k_f + 1))])
        R['LANDRUN'] = dict(pass_=bool(skim_s >= LAND_NEAR and zo.min() >= 0.02),
                            strike_foot_min_before_final_descent_cm=round(skim_s * 100, 1),
                            final_descent_s=round((len(z_) - 1 - j_) * DT, 3), final_descent_from_cm=round(float(z_[j_]) * 100, 1),
                            near_cm=LAND_NEAR * 100,
                            other_foot_min_cm=round(float(zo.min()) * 100, 1),
                            strike_foot_z_cm_last_12_keys=[round(float(x) * 100, 1) for x in zf[s_][-12:]],
                            what='D55: the legs come down into a running stride and the robot lands running: no foot skims the road '
                                 'before its strike, the strike foot never re-lifts')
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
        R['F11'] = steps_check(E, P, cb, 1, i.get('k_to', i['k_r']) + 2, allow, sub=F11_SUB)
        R['F11']['allow_note'] = 'from the strike on a key may step as fast as A_Run itself at the same run key (+0.02); A_Run own max %.3f' % float(run_own_ratio(E).max())
        R['F11']['allow_status'] = 'allowance needs the lead OK (p10_check medium)'
        R['SWAP'] = swap_check(E, clip)
        R['SWAPC'] = swap_cont_check(P, overlaps(P))
        R['GROUND'] = ground_check(P, range(n), sub=1)
        if comp:
            keys = list(range(0, i.get('k_to', i['k_r']) + 1))      # fix11: every key of the unfold's own design
            R['COMP'] = comp_check(E, P, keys)
        k_sw = next(k for k in range(n) if clip['stages'][k] == {43})
        t_rob = k_sw * DT - i['k_lo'] * DT
        # the unfold is complete where the reversed chain reaches the robot (lab 11) with the robot alone on screen
        k_ch = next((k for k in range(i['k_lo'], n) if not np.isnan(clip['L'][k]) and clip['L'][k] <= 11.0 + 1e-6), n - 1)
        k_dn = max(k_ch, k_sw); t_dn = (k_dn - i['k_lo']) * DT
        R['QUICK'] = dict(pass_=bool(UNF_DONE_WIN_S[0] - 1e-9 <= t_dn <= UNF_DONE_WIN_S[1] + 1e-9 and k_dn < i['k_td']),
                          unfold_end_after_liftoff_s=round(t_dn, 4), robot_alone_after_liftoff_s=round(t_rob, 4),
                          robot_fall_s=round(i['t_td'] - k_dn * DT, 4), window_s=list(UNF_DONE_WIN_S),
                          what='D57 (the unfold mirrors the fast fold): the kick, a fast unfold, the complete robot falls and lands running')
        R['NUMBERS'] = dict(unfold_s=round(i['t_r'] - i['t_us'], 4), t_strike=round(i['t_strike'], 4), liftoff_t=round(i['k_lo'] * DT, 4),
                            switch_t=round(k_sw * DT, 4), robot_alone_after_liftoff_s=round(t_rob, 4),
                            unfold_end_after_liftoff_s=round(t_dn, 4), robot_fall_s=round(i['t_td'] - k_dn * DT, 4), airtime_s=round(i['t_td'] - i['k_lo'] * DT, 4),
                            apex_above_liftoff_m=round(float(i['apex'] - i['z_lo']), 3), apex_m=round(float(i['apex']), 3))
        R['swap_steps_cm'] = i['swap_steps_cm']
    elif kind == 'unfoldfall':
        unfoldfall_rules(E, clip, R, P, cb, rs, v, comp)
    failed = [k for k, x in R.items() if isinstance(x, dict) and 'pass_' in x and not x['pass_']]
    R['summary'] = dict(pass_=not failed, failed=failed)
    R['summary']['pass'] = R['summary'].pop('pass_')
    return R
