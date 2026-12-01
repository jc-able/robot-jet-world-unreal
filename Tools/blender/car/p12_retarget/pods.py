"""pods.py (lambo_p12) - the shoulder-pod rule (P2 open item 1): the pod (SHOULDER + its front wheel FWHEEL) hinges UP and OUT
about a hinge line on its rear-top edge while the upper arm swings, like a transformer's shoulder armour; where the CHEST (HOOD)
is in the arm's way, the shoulder joint slides outward on the torso's lateral axis (every arm direction kept); a small
whole-arm rotation (abduction about the torso's forward axis + flexion about its lateral axis, about the shoulder pivot) only
where hinge + slide do not clear the arm. Pure numpy (runs inside Blender's Python too).

Everything is solved in the TORSO frame (chain units, origin = the TORSO pivot): K_g = TORSO^-1 @ group (no scale).
Clearance = signed-distance grids of the rest groups (sdf_build.py), sampled with up to N_SAMP fixed rest vertices per group,
NEW penetration only (a sample already inside the other group at rest is ignored, as selfx_check.py), both directions, over:
  pod (SHOULDER_s, FWHEEL_s) vs UPPERARM_s / FOREARM_s / HAND_s       chest / body (HOOD, TORSO, ROOF) vs the same arm segments
  pod vs HEAD / HOOD / ROOF / TORSO (the hinge must not cut the head, chest, back or body)
Per key and side: the smallest hinge angle (step HSTEP) that clears to CLEAR_CM; if none does, the (angle, abduction, flexion)
with the least effort (1 deg of arm = ARM_COST deg of hinge) that clears; else the least depth. Then smooth() over time
(max-filter + Gaussian, never below the raw need) - the game plays the result as ordinary bone keys.
"""
import math, os
import numpy as np


REST_EPS_CM = 0.5      # as selfx_check.py: inside at rest only if deeper than this


def pt_tri_dist(p, tri):
    A, B, C = tri
    ab, ac, ap = B - A, C - A, p - A
    d1 = np.einsum("ij,ij->i", ab, ap); d2 = np.einsum("ij,ij->i", ac, ap)
    bp = p - B; d3 = np.einsum("ij,ij->i", ab, bp); d4 = np.einsum("ij,ij->i", ac, bp)
    cp = p - C; d5 = np.einsum("ij,ij->i", ab, cp); d6 = np.einsum("ij,ij->i", ac, cp)
    vc = d1 * d4 - d3 * d2; vb = d5 * d2 - d1 * d6; va = d3 * d6 - d5 * d4
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-18, 1e-18, den)
    v = vb / den; w = vc / den
    Q = A + ab * v[:, None] + ac * w[:, None]
    m = (d1 <= 0) & (d2 <= 0); Q[m] = A[m]
    m = (d3 >= 0) & (d4 <= d3); Q[m] = B[m]
    m = (d6 >= 0) & (d5 <= d6); Q[m] = C[m]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    t = d1 / np.where(np.abs(d1 - d3) < 1e-18, 1e-18, d1 - d3); Q[m] = (A + ab * t[:, None])[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    t = d2 / np.where(np.abs(d2 - d6) < 1e-18, 1e-18, d2 - d6); Q[m] = (A + ac * t[:, None])[m]
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    t = (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-18, 1e-18, (d4 - d3) + (d5 - d6))
    Q[m] = (B + (C - B) * t[:, None])[m]
    return float(np.linalg.norm(Q - p, axis=1).min())


def gwn(tri, P):
    A, B, C = tri; out = np.zeros(len(P))
    for i0 in range(0, len(P), 64):
        p = P[i0:i0 + 64][:, None, :]
        a, b, c = A[None] - p, B[None] - p, C[None] - p
        la, lb, lc = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2), np.linalg.norm(c, axis=2)
        num = np.einsum("ijk,ijk->ij", a, np.cross(b, c))
        den = la * lb * lc + np.einsum("ijk,ijk->ij", a, b) * lc + np.einsum("ijk,ijk->ij", b, c) * la + np.einsum("ijk,ijk->ij", c, a) * lb
        out[i0:i0 + 64] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return out


def rot(axis, deg):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); t = math.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def tr(R=None, t=None):
    M = np.eye(4)
    if R is not None:
        M[:3, :3] = R
    if t is not None:
        M[:3, 3] = t
    return M


class SDF:
    def __init__(self, npz, g):
        self.o = npz[g + "__o"].astype(float); self.h = float(npz[g + "__h"]); self.d = npz[g + "__d"]; self.w = npz[g + "__w"]
        self.n = np.array(self.d.shape)

    def __call__(self, P):
        """signed distance (metres) of points P (chain units, rest frame): trilinear unsigned distance, negative where the
        trilinear |winding number| > 0.5; outside the grid = +1 m"""
        x = (P - self.o) / self.h
        i = np.floor(x).astype(int); f = x - i
        ok = np.all((i >= 0) & (i < self.n - 1), axis=1)
        out = np.full(len(P), 1.0, np.float32)
        if ok.any():
            i, f = i[ok], f[ok]
            acc = 0.0; accw = 0.0
            for dx in (0, 1):
                wx = f[:, 0] if dx else 1 - f[:, 0]
                for dy in (0, 1):
                    wy = f[:, 1] if dy else 1 - f[:, 1]
                    for dz in (0, 1):
                        wz = f[:, 2] if dz else 1 - f[:, 2]
                        ww = wx * wy * wz; ix = (i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
                        acc = acc + ww * self.d[ix]; accw = accw + ww * self.w[ix]
            out[ok] = np.where(accw > 0.5, -acc, acc)
        return out


class PodSolver:
    def __init__(self, sdf_npz, VC, PIV, opts, tris=None, rest_cache=None, seed=11):
        """tris = {group: (A, B, C) rest triangles, chain units} for the exact rest-inside flags"""
        self.PIV = {g: np.asarray(v, float) for g, v in PIV.items()}
        self.opt = dict(dict(max_deg=60, step_deg=2, clear_cm=2.0, n_samp=350, axis_mix_deg=0.0, arm_cost=20.0, slide_cost=1.5,
                             slide_max_cm=25.0, slide_step_cm=2.5, rot_grid_abd=[0, 3, 6, 10, 15, 20],
                             rot_grid_flex=[-10, -5, 0, 5, 10]), **(opts or {}))
        self.S = float(opts.get("S", 4.891)) if opts else 4.891
        rng = np.random.default_rng(seed)
        self.sdf = {g: SDF(sdf_npz, g) for g in ("SHOULDER_L", "SHOULDER_R", "FWHEEL_L", "FWHEEL_R", "UPPERARM_L", "UPPERARM_R",
                                                 "FOREARM_L", "FOREARM_R", "HAND_L", "HAND_R", "HEAD", "HOOD", "ROOF", "TORSO")}
        n = self.opt["n_samp"]
        self.V = {g: (VC[g] if len(VC[g]) <= n else VC[g][rng.choice(len(VC[g]), n, replace=False)]) for g in self.sdf}
        self.pairs = {}
        for s in "LR":
            arm = [f"UPPERARM_{s}", f"FOREARM_{s}", f"HAND_{s}"]; pod = [f"SHOULDER_{s}", f"FWHEEL_{s}"]
            self.pairs[s] = {"pod_arm": [(a, b) for a in pod for b in arm],
                             "body_arm": [(a, b) for a in ("HOOD", "TORSO", "ROOF") for b in arm],
                             "pod_body": [(a, b) for a in pod for b in ("HEAD", "HOOD", "ROOF", "TORSO")]}
        # rest inside flags (NEW only): y's samples inside x at rest, by the EXACT winding number on x's triangles (as
        # selfx_check.py; the grid's interpolation near a touching surface would hide vertices that start just outside)
        K0 = self.rest_K()
        self.rest_in = {}
        cache = {}
        if rest_cache and os.path.exists(rest_cache):
            z = np.load(rest_cache); cache = {k: z[k] for k in z.files}
        n_cached = len(cache)
        for s in "LR":
            for kind in self.pairs[s].values():
                for a, b in kind:
                    for x, y in ((a, b), (b, a)):
                        key = f"{x}|{y}|{len(self.V[y])}|eps{REST_EPS_CM}"
                        if key not in cache:
                            P = self.into(K0[x], K0[y], x, y)
                            lo, hi = tris[x][0].min(0), tris[x][0].max(0)
                            cand = np.all((P >= lo) & (P <= hi), axis=1); ins = np.zeros(len(P), bool)
                            if cand.any():
                                ins[cand] = np.abs(gwn(tris[x], P[cand])) > 0.5
                            for j in np.nonzero(ins)[0]:              # contact vertices ON the surface stay NEW-eligible
                                if pt_tri_dist(P[j], tris[x]) * self.S * 100 <= REST_EPS_CM:
                                    ins[j] = False
                            cache[key] = ins
                        self.rest_in[(x, y)] = cache[key]
        if rest_cache and len(cache) > n_cached:
            # clips (lambo_clips): written only when it grew, and atomically (run_all -j N: a process read the file while another
            # rewrote it -> EOFError, Blender still exited 0 and the clip silently kept its old version)
            tmp = f"{rest_cache[:-4] if rest_cache.endswith('.npz') else rest_cache}.tmp{os.getpid()}.npz"
            np.savez(tmp, **cache); os.replace(tmp, rest_cache)
        # hinge per side: a line on the pod's rear-top edge (rear = +Y, top = +Z of the rest frame); axis = the lateral axis
        # turned toward the forward axis by axis_mix_deg (0 = pure pitch: the front lifts; 90 = pure roll: the outer side lifts)
        self.hinge = {}
        for s in "LR":
            P = np.concatenate([VC[f"SHOULDER_{s}"], VC[f"FWHEEL_{s}"]])
            inner = P[:, 0].min() if s == "L" else P[:, 0].max()
            h = np.array([inner, P[:, 1].max(), P[:, 2].max()])
            m = math.radians(self.opt["axis_mix_deg"])
            sx = 1.0 if s == "L" else -1.0
            front = h + np.array([0.0, -0.3, 0.0])                  # a point in front of the hinge (forward = -Y)
            outer = h + np.array([0.3 * sx, 0.0, 0.0])              # a point outboard of the hinge
            ap = np.array([1.0, 0.0, 0.0]); ar = np.array([0.0, 1.0, 0.0])
            if (h + rot(ap, 5.0) @ (front - h))[2] < front[2]:
                ap = -ap                                             # + angle lifts the front
            if (h + rot(ar, 5.0) @ (outer - h))[2] < outer[2]:
                ar = -ar                                             # + angle lifts the outer side
            axis = math.cos(m) * ap + math.sin(m) * ar
            self.hinge[s] = {"point": h, "axis": axis / np.linalg.norm(axis)}

    # -------------------------------------------------------------- transforms (TORSO frame, chain units)
    def rest_K(self):
        T = self.PIV["TORSO"]
        K = {}
        for g in self.sdf:
            K[g] = tr(t=self.PIV[g] - T)
        return K

    def into(self, Kx, Ky, x, y):
        """y's samples into x's rest frame"""
        A = np.linalg.solve(Kx, Ky)
        return (self.V[y] - self.PIV[y]) @ A[:3, :3].T + A[:3, 3] + self.PIV[x]

    def pod_local(self, s, deg):
        """SHOULDER_s local (rotation 3x3, translation OFFSET from its rest local translation, chain units) for hinge angle"""
        hg = self.hinge[s]; R = rot(hg["axis"], deg)
        h = hg["point"] - self.PIV["TORSO"]; p = self.PIV[f"SHOULDER_{s}"] - self.PIV["TORSO"]
        return R, (h + R @ (p - h)) - p

    def pod_K(self, s, deg):
        R, off = self.pod_local(s, deg)
        KS = tr(R, self.PIV[f"SHOULDER_{s}"] - self.PIV["TORSO"] + off)
        return {f"SHOULDER_{s}": KS, f"FWHEEL_{s}": KS @ tr(t=self.PIV[f"FWHEEL_{s}"] - self.PIV[f"SHOULDER_{s}"])}

    def arm_R(self, beta, gamma, s):
        """whole-arm correction in the TORSO frame: abduction beta (outward, about the forward axis) then flexion gamma
        (+ = forward/up, about the lateral axis)"""
        out = 1.0 if s == "L" else -1.0
        Ra = rot((0.0, -1.0, 0.0), beta * out)     # about -Y (forward): a hanging L arm (-Z) turns toward +X (out)
        Rf = rot((1.0, 0.0, 0.0), -gamma)
        return Rf @ Ra

    def slide_vec(self, s, slide_cm):
        """the shoulder joint slides OUTWARD along the torso's lateral axis (chain units)"""
        out = 1.0 if s == "L" else -1.0
        return np.array([out * slide_cm / 100.0 / self.S, 0.0, 0.0])

    def arm_K(self, Karm, s, beta, gamma, slide=0.0):
        if beta == 0 and gamma == 0 and slide == 0:
            return Karm
        u = self.PIV[f"UPPERARM_{s}"] - self.PIV["TORSO"]
        C = tr(t=u + self.slide_vec(s, slide)) @ tr(self.arm_R(beta, gamma, s)) @ tr(t=-u)
        return {g: C @ M for g, M in Karm.items()}

    # -------------------------------------------------------------- depth
    def depth(self, K, pairs):
        worst, which = 0.0, None
        for a, b in pairs:
            for x, y in ((a, b), (b, a)):
                d = self.sdf[x](self.into(K[x], K[y], x, y))
                d = np.where(self.rest_in[(x, y)], 1.0, d)
                m = float(-d.min())
                if m > worst:
                    worst, which = m, f"{y} in {x}"
        return worst * 100.0, which

    def solve(self, Kbody, Karm, s, rot_ok=True, slide_ok=True):
        """Kbody: K of HEAD/HOOD/ROOF/TORSO (current pose); Karm: K of the side's arm groups (no pod, no correction).
        Candidates in order of arm effort: none; the shoulder slide (keeps every arm direction); the slide + a small whole-arm
        rotation. For each, the smallest hinge angle that clears. Effort = hinge deg + SLIDE_COST x slide cm + ARM_COST x arm deg."""
        o = self.opt; P = self.pairs[s]; clear = o["clear_cm"]
        K = dict(Kbody); K.update(Karm)
        pods = {}; dpb = {}

        def pod(th):
            if th not in pods:
                pods[th] = self.pod_K(s, th); K.update(pods[th]); dpb[th] = self.depth(K, P["pod_body"])
            return pods[th], dpb[th]

        def theta_search(step):
            best = None
            for th in np.arange(0.0, o["max_deg"] + 1e-9, step):
                pk, (db, wb) = pod(float(th)); K.update(pk)
                da, wa = self.depth(K, P["pod_arm"])
                d = max(da, db); w = wa if da >= db else wb
                if best is None or d < best[0] - 1e-6:
                    best = (d, float(th), w)
                if d <= clear:
                    return d, float(th), w
            return best
        eff_arm = lambda c: o["arm_cost"] * math.hypot(c[0], c[1]) + o["slide_cost"] * c[2]
        best_ok, best_any, hinge_only = None, None, None

        def consider(c, dba, wba, step):
            nonlocal best_ok, best_any, hinge_only
            ea = eff_arm(c)
            if dba > clear:
                if best_any is None or (round(dba, 1), ea) < (round(best_any[1], 1), best_any[0]):
                    best_any = (ea, dba, c, 0.0, wba)
                return
            d, th, w = theta_search(step)
            if c == (0.0, 0.0, 0.0):
                hinge_only = max(d, dba)
            dd = max(d, dba); tot = ea + th
            if dd <= clear:
                if best_ok is None or tot < best_ok[0]:
                    best_ok = (tot, dd, c, th, w)
            elif best_any is None or (round(dd, 1), tot) < (round(best_any[1], 1), best_any[0]):
                best_any = (tot, dd, c, th, w)

        # A: the hinge alone; B: + the shoulder slide (keeps every arm direction)
        stage = [(0.0, 0.0, 0.0)]
        if slide_ok:
            stage += [(0.0, 0.0, float(x)) for x in np.arange(o["slide_step_cm"], o["slide_max_cm"] + 1e-9, o["slide_step_cm"])]
        for c in stage:
            if best_ok is not None and eff_arm(c) >= best_ok[0]:
                break
            K.update(self.arm_K(Karm, s, *c)); dba, wba = self.depth(K, P["body_arm"])
            consider(c, dba, wba, o["step_deg"] if c == (0.0, 0.0, 0.0) else max(o["step_deg"], 4.0))
        # C: a small whole-arm rotation (+ slide) only where A and B found nothing: rank the candidates by the cheap body test,
        # then hinge-search at most C_MAX of them (in effort order among those that clear the body; else the least deep)
        if best_ok is None and rot_ok:
            rc = []
            for be in o["rot_grid_abd"]:
                for ga in o["rot_grid_flex"]:
                    if be == 0 and ga == 0:
                        continue
                    for sl in ([0.0] + ([float(x) for x in np.arange(5.0, o["slide_max_cm"] + 1e-9, 5.0)] if slide_ok else [])):
                        c = (float(be), float(ga), sl)
                        K.update(self.arm_K(Karm, s, *c)); dba, wba = self.depth(K, P["body_arm"])
                        rc.append((dba, eff_arm(c), c, wba))
            okb = sorted([r_ for r_ in rc if r_[0] <= clear], key=lambda r_: r_[1])
            pick = okb[:o.get("c_max", 6)] if okb else sorted(rc, key=lambda r_: (round(r_[0], 1), r_[1]))[:3]
            for dba, ea, c, wba in pick:
                if best_ok is not None and ea >= best_ok[0]:
                    break
                K.update(self.arm_K(Karm, s, *c))
                consider(c, dba, wba, max(o["step_deg"], 4.0))
        r = best_ok or best_any
        return {"ok": best_ok is not None, "theta": r[3], "beta": r[2][0], "gamma": r[2][1], "slide": r[2][2], "depth_cm": r[1], "which": r[4],
                "arm": r[2] != (0.0, 0.0, 0.0), "hinge_only_best_cm": hinge_only if hinge_only is not None else r[1]}

    def evaluate(self, Kbody, Karm, s, th, be=0.0, ga=0.0, sl=0.0):
        """deepest NEW penetration (cm) over every pair of side s for one (hinge, abduction, flexion, slide)"""
        K = dict(Kbody); K.update(self.arm_K(Karm, s, be, ga, sl)); K.update(self.pod_K(s, th))
        return max(self.depth(K, v)[0] for v in self.pairs[s].values())

    def repair(self, Kbody, Karm, s, th, be, ga, sl):
        """after smoothing: if the smoothed values do not clear, raise the hinge and / or the slide (never lower them) by the
        least effort that clears; returns ((th, be, ga, sl), depth)"""
        o = self.opt; clear = o["clear_cm"]
        d0 = self.evaluate(Kbody, Karm, s, th, be, ga, sl)
        if d0 <= clear:
            return (th, be, ga, sl), d0
        best = None; low = (d0, (th, be, ga, sl))
        for dsl in np.arange(0.0, max(0.0, o["slide_max_cm"] - sl) + 1e-9, 2 * o["slide_step_cm"]):
            if best is not None and o["slide_cost"] * dsl >= best[0]:
                break
            for th2 in np.arange(th, o["max_deg"] + 1e-9, 2 * o["step_deg"]):
                eff = (th2 - th) + o["slide_cost"] * dsl
                if best is not None and eff >= best[0]:
                    break
                d = self.evaluate(Kbody, Karm, s, float(th2), be, ga, sl + float(dsl))
                if d < low[0]:
                    low = (d, (float(th2), be, ga, sl + float(dsl)))
                if d <= clear:
                    best = (eff, (float(th2), be, ga, sl + float(dsl)), d)
                    break
        return (best[1], best[2]) if best else (low[1], low[0])


def smooth(raw, loop, w=4, sig=3.0, floor=True):
    """max-filter (+-w keys) then Gaussian (sigma keys); never below raw when floor (the envelope keeps the clearance).
    loop: the clip's last key repeats key 0 (keys - 1 = one cycle), so the filter wraps over the first keys - 1 values and the
    last value is set to the first (moves lambo_moves: an exact seam; wrapping over all n keys counted the seam key twice)."""
    raw = np.asarray(raw, float); n = len(raw)
    if loop is True and n > 2:
        y = smooth(raw[:-1], "periodic", w, sig, floor)
        return np.append(y, y[0])
    if n == 0 or np.abs(raw).max() == 0:
        return raw.copy()
    mode = "wrap" if loop else "edge"
    x = np.pad(raw, w, mode=mode)
    mx = np.array([x[i:i + 2 * w + 1].max() for i in range(n)]) if floor else raw
    r = int(4 * sig) + 1
    ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); ker /= ker.sum()
    g = np.convolve(np.pad(mx, r, mode=mode), ker, mode="valid")
    return np.maximum(g, raw) if floor else g
