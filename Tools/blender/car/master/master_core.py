"""master_core.py (lambo_p10) - the numpy core of the car GAME master: poses on the REAL stages, physics choreography, leg IK.

Representation of one clip (all at 120 fps keys, t = k / 120):
  root[k]      RIG_WORLD location (metres, Blender world; z 0; forward = -Y), RIG_WORLD scale = H (chain units -> metres)
  Gt/Gq[k, g]  group local translation (chain units) / quaternion (w, x, y, z) relative to the parent empty (lab convention =
               rig.json pivots, rest = identity; TORSO's parent is RIG_WORLD)
  Pt/Pq/Ps[k, p] part local translation / quaternion / scale relative to its group empty (the chain's part motion)
  vis[k, p]    part visible (fade 1, both stages on a swap overlap)
Everything is built from the chain dump (extract_chain.py) and P2's A_Run.

Choreography (SPEC_LAMBO 2.10 / 2.11, lead decisions D40-D51), see car_master.py for the parameters and the search.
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

FPS = 120
DT = 1.0 / FPS
G = cl.G
H = cl.H
A_MAX = 1.5 * G            # A20
RJW = f'{RJ_ROOT}'
A_RUN = os.path.join(RJW, 'SourceArt/car/p2_retarget/clips/A_Run.json')
RIG_JSON = os.path.join(RJW, 'SourceArt/car/p2_retarget/chain_copy/blockout/chain/fitdata/rig.json')


# ------------------------------------------------------------------------------------------------ vector quaternion helpers
def q_from_m(R):
    """vectorised rotation matrix (...,3,3) -> quaternion (...,4) w,x,y,z"""
    R = np.asarray(R, float); sh = R.shape[:-2]; R = R.reshape(-1, 3, 3)
    out = np.array([cl.quat_from_mat(r) for r in R]); return out.reshape(sh + (4,))


def m_from_q(q):
    q = np.asarray(q, float); q = q / np.linalg.norm(q, axis=-1, keepdims=True)
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    R = np.empty(q.shape[:-1] + (3, 3))
    R[..., 0, 0] = 1 - 2 * (y * y + z * z); R[..., 0, 1] = 2 * (x * y - z * w); R[..., 0, 2] = 2 * (x * z + y * w)
    R[..., 1, 0] = 2 * (x * y + z * w); R[..., 1, 1] = 1 - 2 * (x * x + z * z); R[..., 1, 2] = 2 * (y * z - x * w)
    R[..., 2, 0] = 2 * (x * z - y * w); R[..., 2, 1] = 2 * (y * z + x * w); R[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return R


def q_mul(a, b):
    w1, x1, y1, z1 = np.moveaxis(a, -1, 0); w2, x2, y2, z2 = np.moveaxis(b, -1, 0)
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], -1)


def q_conj(a):
    return a * np.array([1, -1, -1, -1.0])


def q_nlerp(a, b, u):
    u = np.asarray(u, float)[..., None] if np.ndim(u) else u
    s = np.sign(np.sum(a * b, -1, keepdims=True)); s[s == 0] = 1
    q = a + u * (s * b - a); return q / np.linalg.norm(q, axis=-1, keepdims=True)


def q_slerp(a, b, u):
    return cl.slerp(np.asarray(a, float), np.asarray(b, float), float(u))


def q_angle_deg(a, b):
    d = np.abs(np.sum(a * b, -1)); return np.degrees(2 * np.arccos(np.clip(d, -1, 1)))


def q_axis_angle(axis, ang):
    axis = np.asarray(axis, float); axis = axis / np.linalg.norm(axis)
    return np.concatenate([[math.cos(ang / 2)], math.sin(ang / 2) * axis])


def q_twist_angle(q, axis):
    """signed twist angle (rad) of q about unit axis (swing-twist decomposition)"""
    p = np.dot(q[1:], axis); return 2 * math.atan2(p, q[0])


def q_remove_twist(q, axis):
    p = np.dot(q[1:], axis)
    tw = np.concatenate([[q[0]], p * axis]); n = np.linalg.norm(tw)
    if n < 1e-12:
        return q.copy()
    tw = tw / n
    return q_mul(q, q_conj(tw))  # swing = q * twist^-1


def smoothstep(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def smoother(x):
    x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)


# ------------------------------------------------------------------------------------------------ chain on a grid (vectorised)
class ChainGrid:
    def __init__(self, path):
        C = self.C = cl.Chain(path)
        S = len(C.grid)
        self.Gt = C.G_local[:, :, :3, 3].copy()
        self.Gq = q_from_m(C.G_local[:, :, :3, :3] / np.linalg.norm(C.G_local[:, :, :3, :3], axis=-2, keepdims=True))
        A = C.M_local[:, :, :3, :3]; sc = np.linalg.norm(A, axis=-2)
        self.Ps = sc; self.Pt = C.M_local[:, :, :3, 3].copy()
        self.Pq = q_from_m(A / sc[..., None, :])
        # hemisphere continuity along the grid
        for arr in (self.Gq, self.Pq):
            for s in range(1, S):
                d = np.sum(arr[s] * arr[s - 1], -1); arr[s][d < 0] *= -1
        self.static = np.all(np.abs(np.diff(C.M_local, axis=0)).max(axis=(2, 3)) < 1e-9, axis=0)

    def at(self, L):
        C = self.C
        x = (np.clip(L, C.grid[0], C.grid[-1]) - C.grid[0]) / C.step
        i = min(int(np.floor(x)), len(C.grid) - 2); u = float(x - i)
        Gt = self.Gt[i] + u * (self.Gt[i + 1] - self.Gt[i]); Gq = q_nlerp(self.Gq[i], self.Gq[i + 1], u)
        Pt = self.Pt[i] + u * (self.Pt[i + 1] - self.Pt[i]); Pq = q_nlerp(self.Pq[i], self.Pq[i + 1], u)
        Ps = self.Ps[i] + u * (self.Ps[i + 1] - self.Ps[i])
        return Gt, Gq, Pt, Pq, Ps


# ------------------------------------------------------------------------------------------------ A_Run
class Run:
    def __init__(self, C):
        R = json.load(open(A_RUN)); rig = json.load(open(RIG_JSON))
        self.meta = R
        self.v_c = float(R['carrier_speed']); self.dur = float(R['duration']); self.n = int(R['keys']) - 1
        PIV = {g: np.array(v) for g, v in rig['pivots'].items()}; PAR = rig['parent']
        self.Gt = np.zeros((self.n + 1, C.NG, 3)); self.Gq = np.zeros((self.n + 1, C.NG, 4)); self.Gq[..., 0] = 1
        for k, f in enumerate(R['frames']):
            wloc = np.array(f[0])
            for j, g in enumerate(R['order']):
                gi = C.gi[g]; p = PAR[g]
                self.Gt[k, gi] = PIV[g] - (PIV[p] if p else 0) + (wloc / H if p is None else 0)
                self.Gq[k, gi] = np.array(f[1 + j])
        for k in range(1, self.n + 1):
            d = np.sum(self.Gq[k] * self.Gq[k - 1], -1); self.Gq[k][d < 0] *= -1
        self.events = R['events']; self.foot_flat = R['foot_flat']

    def at(self, tk):
        """group locals at loop key tk (float, wraps); TORSO translation includes A_Run's RIG_WORLD offset"""
        n = self.n; x = tk % n; i = int(np.floor(x)); u = x - i; j = i + 1
        Gt = self.Gt[i] + u * (self.Gt[j] - self.Gt[i]); Gq = q_nlerp(self.Gq[i], self.Gq[j], u)
        return Gt, Gq


# ------------------------------------------------------------------------------------------------ rig geometry for IK
class Rig:
    def __init__(self, CG, run):
        C = CG.C; self.C = C
        gi = C.gi
        Gt11 = CG.at(11.0)[0]
        self.off = {g: Gt11[gi[g]].copy() for g in C.gnames}       # constant pivot offsets (checked below)
        drift = {g: float(np.abs(CG.Gt[:, gi[g]] - Gt11[gi[g]]).max()) for g in C.gnames if g not in ('TORSO',)}
        self.offset_drift = drift
        self.torso_piv = run.Gt[0, gi['TORSO']] * 0 + np.array(json.load(open(RIG_JSON))['pivots']['TORSO'])

    def leg(self, side):
        o = self.off
        return dict(T=o['THIGH_' + side], S=o['SHIN_' + side], F=o['FOOT_' + side], W=o['RWHEEL_' + side])


def rotx(th):
    c, s = math.cos(th), math.sin(th)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def frame_from(a, b):
    e1 = a / np.linalg.norm(a); e2 = b - np.dot(b, e1) * e1; n = np.linalg.norm(e2)
    if n < 1e-9:
        e2 = np.cross(e1, [0, 0, 1.0]); n = np.linalg.norm(e2)
    e2 = e2 / n; e3 = np.cross(e1, e2)
    return np.stack([e1, e2, e3], 1)


def rot_between(a, b):
    """minimal rotation matrix taking direction a to direction b"""
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = float(np.dot(a, b))
    if c < -0.999999:
        ax = np.cross(a, [1.0, 0, 0]);
        if np.linalg.norm(ax) < 1e-6: ax = np.cross(a, [0, 1.0, 0])
        ax /= np.linalg.norm(ax); return 2 * np.outer(ax, ax) - np.eye(3)
    V = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + V + V @ V / (1 + c)


def ik_leg(RT_w, pT_w, oT, oS, oE, Rth0, Rsh0, target, d_ref=0.0):
    """chain-preserving two-bone IK (RIG frame, chain units). The leg keeps the reference shape (thigh local Rth0, shin
    local Rsh0, offsets oT/oS/oE of the current pose) except an extra knee hinge d about the shin's own X axis and a
    minimal swing of the thigh about the hip, so that the end point (oE in the shin frame) lands on `target`.
    Returns thigh local rotation, shin local rotation, d, deficit (chain units; > 0 = target out of reach)."""
    hip = pT_w + RT_w @ oT
    Rth0_w = RT_w @ Rth0
    want = target - hip; dist = np.linalg.norm(want)
    ds = d_ref + np.radians(np.linspace(-170, 170, 681))
    E = np.einsum('ij,njk,k->ni', Rth0_w @ Rsh0, rotx_v(ds), oE) + (Rth0_w @ oS)[None]
    Ln = np.linalg.norm(E, axis=1)
    # every crossing of |e(d)| = dist; the one nearest the previous key's d (continuity: no knee flip)
    f_ = Ln - dist; cross = np.where(np.sign(f_[:-1]) != np.sign(f_[1:]))[0]
    if len(cross):
        i = int(cross[np.argmin(np.abs(ds[cross] - d_ref))])
    else:
        i = int(np.argmin(np.abs(f_) + 1e-3 * np.abs(ds - d_ref)))
    lo, hi = ds[max(i - 1, 0)], ds[min(i + 1, len(ds) - 1)]
    f = lambda d: abs(np.linalg.norm(Rth0_w @ (oS + Rsh0 @ rotx(d) @ oE)) - dist)
    for _ in range(40):
        m1 = lo + (hi - lo) / 3; m2 = hi - (hi - lo) / 3
        if f(m1) < f(m2): hi = m2
        else: lo = m1
    d = 0.5 * (lo + hi)
    e = Rth0_w @ (oS + Rsh0 @ rotx(d) @ oE)
    Rsw = rot_between(e, want)
    Rth = RT_w.T @ Rsw @ Rth0_w
    return Rth, Rsh0 @ rotx(d), d, dist - np.linalg.norm(e)


def rotx_v(ths):
    c, s = np.cos(ths), np.sin(ths); n = len(ths)
    R = np.zeros((n, 3, 3)); R[:, 0, 0] = 1; R[:, 1, 1] = c; R[:, 1, 2] = -s; R[:, 2, 1] = s; R[:, 2, 2] = c
    return R


def hinge_angle(q):
    """signed angle about local X of a (near-)hinge quaternion"""
    return q_twist_angle(q, np.array([1.0, 0, 0]))


# ------------------------------------------------------------------------------------------------ vertical profile (QP)
def solve_profile(n, z0, v0, kind, amax, eq_z, eq_v, w_smooth=1.0, iters=3000, rho=50.0):
    """accelerations a[0..n-1] on 1/120 s keys (a[k] acts on k -> k+1): flight keys a = -g, stance keys in [-g, amax];
    equalities z(k) = val (eq_z {k: val}), v(k) = val (eq_v). Minimise smoothness of a inside each stance + 1e-3 |a + g|^2.
    ADMM on (equality QP) x (box). Returns a, z, v, residual."""
    lo = np.where(kind == 'F', -G, -G); hi = np.where(kind == 'F', -G, amax)
    rows, rhs = [], []
    for k, val in eq_z.items():
        r = np.zeros(n)
        for j in range(k):
            r[j] = ((k - j - 1) + 0.5) * DT * DT
        rows.append(r); rhs.append(val - z0 - v0 * k * DT)
    for k, val in eq_v.items():
        r = np.zeros(n); r[:k] = DT; rows.append(r); rhs.append(val - v0)
    A = np.array(rows); b = np.array(rhs)
    D = np.zeros((max(n - 1, 1), n))
    for k in range(n - 1):
        if kind[k] == 'S' and kind[k + 1] == 'S':
            D[k, k] = -1; D[k, k + 1] = 1
    P = w_smooth * D.T @ D + 1e-3 * np.eye(n)
    q = 1e-3 * G * np.ones(n)          # pull toward -g (free fall) where free
    # x-update: min 1/2 x'Px + q'x + rho/2 |x - z + u|^2 s.t. Ax = b
    K = np.block([[P + rho * np.eye(n), A.T], [A, np.zeros((len(b), len(b)))]])
    Kinv = np.linalg.pinv(K)
    zb = np.clip(np.full(n, -G), lo, hi); u = np.zeros(n)
    for it in range(iters):
        rhs_ = np.concatenate([-q + rho * (zb - u), b])
        x = (Kinv @ rhs_)[:n]
        zb_new = np.clip(x + u, lo, hi)
        u = u + x - zb_new
        if it > 50 and np.abs(zb_new - zb).max() < 1e-7 and np.abs(x - zb_new).max() < 1e-6:
            zb = zb_new; break
        zb = zb_new
    a = zb
    z = np.zeros(n + 1); v = np.zeros(n + 1); z[0] = z0; v[0] = v0
    for k in range(n):
        z[k + 1] = z[k] + v[k] * DT + 0.5 * a[k] * DT * DT; v[k + 1] = v[k] + a[k] * DT
    res = float(np.abs(A @ a - b).max()) if len(b) else 0.0
    return a, z, v, res


# ------------------------------------------------------------------------------------------------ the clip container
class Clip:
    def __init__(self, name, n, C):
        self.name = name; self.n = n
        self.root = np.zeros((n, 3))
        self.Gt = np.zeros((n, C.NG, 3)); self.Gq = np.zeros((n, C.NG, 4)); self.Gq[..., 0] = 1
        self.Pt = np.zeros((n, C.NP, 3)); self.Pq = np.zeros((n, C.NP, 4)); self.Pq[..., 0] = 1
        self.Ps = np.ones((n, C.NP, 3)); self.vis = np.zeros((n, C.NP), bool)
        self.L = np.full(n, np.nan)      # lab time used for the parts (nan = A_Run / rest)
        self.events = []; self.info = {}
        self.plants = []                 # planned stances: dict(side, t0, t1)
        self.wheel_contact = {}

    def t(self):
        return np.arange(self.n) * DT


def group_world(C, Gt, Gq):
    """group world rotation (3x3) and position (chain units, RIG_WORLD frame) for one key"""
    R = np.zeros((C.NG, 3, 3)); p = np.zeros((C.NG, 3)); Rl = m_from_q(Gq)
    for g in C.gorder:
        par = C.gpar[g]
        if par < 0 or C.gnames[par] == 'WORLD':
            R[g] = Rl[g]; p[g] = Gt[g]
        else:
            R[g] = R[par] @ Rl[g]; p[g] = p[par] + R[par] @ Gt[g]
    return R, p


def part_world(C, R, p, Pt, Pq, Ps, idx):
    """part world 3x4 (rotation incl. scale | translation) for parts idx, chain units"""
    g = C.pg[idx]
    Rp = m_from_q(Pq[idx]) * Ps[idx][:, None, :]
    Rw = R[g] @ Rp; pw = p[g] + np.einsum('nij,nj->ni', R[g], Pt[idx])
    return Rw, pw


def verts_of(C, Rw, pw, idx, sub=1):
    out = []
    for n, j in enumerate(idx):
        v = C.V[C.voff[j]:C.voff[j + 1]:sub]
        out.append(v @ Rw[n].T + pw[n])
    return out


def centroid_of(C, Rw, pw, idx):
    sc = np.linalg.norm(Rw, axis=1).mean(1)
    a = C.area[idx] * sc * sc
    c = np.einsum('nij,nj->ni', Rw, C.acen[idx]) + pw
    return (a[:, None] * c).sum(0) / max(a.sum(), 1e-12)
