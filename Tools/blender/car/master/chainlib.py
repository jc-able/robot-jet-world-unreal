"""chainlib.py (lambo_p10) - pure numpy access to the chain dump written by extract_chain.py.

Units: the dump is in chain units; everything returned here is in METRES (x H) unless a name says otherwise.
Frames: lab frames (24 fps, lab = fold_a frame - 90). Blender axes: robot / car forward = -Y, up = +Z, right = -X? (the rig's
_R side sits at -X in the chain; nothing here depends on it).
"""
import json
import numpy as np

H = 4.891                  # robot height = chain scale (SPEC_LAMBO 1.3, measured L32 0.9814)
G = 9.81
STAGES = (43, 41, 42, 34, 32)
LEGS = ('THIGH_L', 'SHIN_L', 'FOOT_L', 'RWHEEL_L', 'THIGH_R', 'SHIN_R', 'FOOT_R', 'RWHEEL_R')
WHEELS = ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R')


def quat_from_mat(R):
    R = np.asarray(R, float)
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2; w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s; y = (R[0, 2] - R[2, 0]) / s; z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        w = (R[2, 1] - R[1, 2]) / s; x = 0.25 * s; y = (R[0, 1] + R[1, 0]) / s; z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        w = (R[0, 2] - R[2, 0]) / s; x = (R[0, 1] + R[1, 0]) / s; y = 0.25 * s; z = (R[1, 2] + R[2, 1]) / s
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        w = (R[1, 0] - R[0, 1]) / s; x = (R[0, 2] + R[2, 0]) / s; y = (R[1, 2] + R[2, 1]) / s; z = 0.25 * s
    q = np.array([w, x, y, z]); return q / np.linalg.norm(q)


def mat_from_quat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(q0, q1, u):
    d = float(np.dot(q0, q1))
    if d < 0:
        q1 = -q1; d = -d
    if d > 0.9995:
        q = q0 + u * (q1 - q0); return q / np.linalg.norm(q)
    th = np.arccos(d); s = np.sin(th)
    return (np.sin((1 - u) * th) * q0 + np.sin(u * th) * q1) / s


def decompose(M):
    """4x4 -> (t, q, scale) (scale per axis, positive)"""
    A = M[:3, :3]; sc = np.linalg.norm(A, axis=0); R = A / sc
    if np.linalg.det(R) < 0:
        R[:, 0] *= -1; sc[0] *= -1
    return M[:3, 3].copy(), quat_from_mat(R), sc


def compose(t, q, sc):
    M = np.eye(4); M[:3, :3] = mat_from_quat(q) * sc; M[:3, 3] = t; return M


def interp_mat(A, B, u):
    ta, qa, sa = decompose(A); tb, qb, sb = decompose(B)
    return compose(ta + u * (tb - ta), slerp(qa, qb, u), sa + u * (sb - sa))


def rot_angle_deg(Ra, Rb):
    """angle of Ra^T Rb (degrees), rotation parts only (normalised)"""
    Ra = Ra / np.linalg.norm(Ra, axis=0); Rb = Rb / np.linalg.norm(Rb, axis=0)
    c = (np.trace(Ra.T @ Rb) - 1) / 2
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))))


class Chain:
    def __init__(self, path):
        d = np.load(path, allow_pickle=False)
        self.path = path
        self.grid = d['grid']; self.step = float(self.grid[1] - self.grid[0])
        self.gnames = [str(x) for x in d['gnames']]; self.gi = {n: i for i, n in enumerate(self.gnames)}
        self.gpar = d['gpar']
        self.pnames = [str(x) for x in d['pnames']]; self.pg = d['pg']; self.stage = d['stage']
        self.mat = [str(x) for x in d['mat']]
        self.mpi = d['mpi']; self.rest_mw = d['rest_mw']; self.chain_mw = d['chain_mw']
        self.area = d['area']; self.acen = d['acen']
        self.V = d['V'].astype(np.float64); self.voff = d['voff']
        self.G_world = d['G_world']; self.M_local = d['M_local'].astype(np.float64)
        self.vis_lab = d['vis']; self.fade = d['fade']
        self.timing = json.loads(str(d['timing'])) if str(d['timing']) else {}
        self.src = str(d['src'])
        self.NP = len(self.pnames); self.NG = len(self.gnames)
        # every stage the chain has (a chain may drop mid2: 4 stages, D56); the order = the chain's key frames (TK)
        self.pidx_stage = {s: np.where(self.stage == s)[0] for s in sorted(set(STAGES) | set(int(x) for x in np.unique(self.stage)))}
        self.pidx_group = {g: np.where(self.pg == self.gi[g])[0] for g in self.gnames}
        self.vpart = np.repeat(np.arange(self.NP), np.diff(self.voff))
        TK = self.timing.get('TK', {"43": 11, "41": 23, "42": 43, "34": 59, "32": 94})
        self.TK = {int(k): float(v) for k, v in TK.items() if int(k) in set(int(x) for x in np.unique(self.stage))}
        self.stages = sorted(self.TK, key=lambda s_: self.TK[s_])           # robot .. car, as keyed
        self.mids = [s_ for s_ in self.stages if s_ not in (43, 32)]
        ML = self.timing.get('MEET_LAB', {})
        self.MEET = [(int(k.split('>')[0]), int(k.split('>')[1]), float(v)) for k, v in ML.items()]
        self.MEET.sort(key=lambda x: x[2])
        # group local matrices relative to the parent empty (lab), on the grid
        self.G_local = np.zeros_like(self.G_world)
        for gi, p in enumerate(self.gpar):
            if p < 0:
                self.G_local[:, gi] = self.G_world[:, gi]
            else:
                self.G_local[:, gi] = np.linalg.solve(self.G_world[:, p], self.G_world[:, gi])
        # topological order of groups (parents first)
        order, seen = [], set()
        while len(order) < self.NG:
            for gi, p in enumerate(self.gpar):
                if gi not in seen and (p < 0 or p in seen):
                    order.append(gi); seen.add(gi)
        self.gorder = order

    # ---------------------------------------------------------------------------------------------- sampling
    def _bracket(self, L):
        x = (np.clip(L, self.grid[0], self.grid[-1]) - self.grid[0]) / self.step
        i = int(np.floor(x)); i = min(i, len(self.grid) - 2); u = float(x - i)
        return i, u

    def group_local(self, L):
        i, u = self._bracket(L)
        return np.array([interp_mat(self.G_local[i, g], self.G_local[i + 1, g], u) for g in range(self.NG)])

    def part_local(self, L, idx=None):
        i, u = self._bracket(L)
        idx = range(self.NP) if idx is None else idx
        out = {}
        for j in idx:
            A = self.M_local[i, j]; B = self.M_local[i + 1, j]
            out[j] = A if np.allclose(A, B, atol=1e-9) else interp_mat(A, B, u)
        return out

    def fk(self, Gl, root=np.eye(4)):
        """group world matrices from group local matrices (lab RIG_WORLD replaced by `root`, chain units)"""
        W = np.zeros((self.NG, 4, 4))
        for g in self.gorder:
            p = self.gpar[g]
            W[g] = (root @ Gl[g]) if p < 0 else W[p] @ Gl[g]
        return W

    def verts_world(self, GW, PL, idx, scale=H, T=None):
        """visible vertices (metres) of parts idx: scale * (GW[group] @ PL[part]) applied, optional extra 4x4 T after"""
        out = []
        for j in idx:
            M = GW[self.pg[j]] @ PL[j]
            if T is not None:
                M = T @ M
            v = self.V[self.voff[j]:self.voff[j + 1]]
            out.append((v @ M[:3, :3].T + M[:3, 3]) * scale)
        return out

    def centroid(self, GW, PL, idx, scale=H):
        acc = np.zeros(3); A = 0.0
        for j in idx:
            M = GW[self.pg[j]] @ PL[j]
            sc = np.linalg.norm(M[:3, :3], axis=0).mean()
            a = self.area[j] * sc * sc
            acc += a * (M[:3, :3] @ self.acen[j] + M[:3, 3]); A += a
        return acc / max(A, 1e-12) * scale
