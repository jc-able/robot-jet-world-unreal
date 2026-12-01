"""Numpy noise / erosion helpers for make_terrain.py (no scipy)."""
import numpy as np


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def perlin(x, y, seed=0):
    """2D gradient noise in [-1, 1] (approx). x, y: float arrays (lattice units)."""
    rng = np.random.default_rng(seed)
    perm = rng.permutation(256)
    perm = np.concatenate([perm, perm]).astype(np.int64)
    ang = rng.uniform(0, 2 * np.pi, 256)
    gx, gy = np.cos(ang), np.sin(ang)
    xi = np.floor(x).astype(np.int64); yi = np.floor(y).astype(np.int64)
    xf = x - xi; yf = y - yi
    xi &= 255; yi &= 255

    def g(ix, iy, dx, dy):
        h = perm[perm[ix] + iy]
        return gx[h] * dx + gy[h] * dy

    n00 = g(xi, yi, xf, yf)
    n10 = g(xi + 1, yi, xf - 1, yf)
    n01 = g(xi, yi + 1, xf, yf - 1)
    n11 = g(xi + 1, yi + 1, xf - 1, yf - 1)
    u = _fade(xf); v = _fade(yf)
    a = n00 + u * (n10 - n00)
    b = n01 + u * (n11 - n01)
    return (a + v * (b - a)) * 1.41


def fbm(X, Y, wavelength, octaves, seed, lac=2.0, gain=0.5, warp=None):
    """Fractal sum; X, Y in metres; returns ~[-1, 1]."""
    tot = np.zeros_like(X); amp = 1.0; norm = 0.0; f = 1.0 / wavelength
    for o in range(octaves):
        tot += amp * perlin(X * f + 17.3 * o, Y * f - 9.1 * o, seed + 101 * o)
        norm += amp; amp *= gain; f *= lac
    return tot / norm


def ridged(X, Y, wavelength, octaves, seed, lac=2.0, gain=0.5):
    """Ridged multifractal in [0, 1]: sharp crests (1 - |n|)^2 with octave weighting by the previous signal."""
    tot = np.zeros_like(X); amp = 1.0; norm = 0.0; f = 1.0 / wavelength; w = np.ones_like(X)
    for o in range(octaves):
        n = 1.0 - np.abs(perlin(X * f + 5.7 * o, Y * f + 3.3 * o, seed + 37 * o))
        n = n * n * w
        tot += amp * n
        w = np.clip(n * 1.6, 0, 1)
        norm += amp; amp *= gain; f *= lac
    return tot / norm


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def upsample4_cubic(c):
    """Catmull-Rom upsample of an (n x n) grid at spacing s to (4(n-1)+1)^2 at spacing s/4 (corner-aligned)."""
    def axis(a, ax):
        a = np.moveaxis(a, ax, 0)
        n = a.shape[0]
        p = np.concatenate([2 * a[:1] - a[1:2], a, 2 * a[-1:] - a[-2:-1]], 0)  # padded: index k+1 = a[k]
        m = 4 * (n - 1) + 1
        out = np.empty((m,) + a.shape[1:], a.dtype)
        for r in range(4):
            t = r / 4.0
            w0 = -0.5 * t ** 3 + t ** 2 - 0.5 * t
            w1 = 1.5 * t ** 3 - 2.5 * t ** 2 + 1
            w2 = -1.5 * t ** 3 + 2 * t ** 2 + 0.5 * t
            w3 = 0.5 * t ** 3 - 0.5 * t ** 2
            k = np.arange(n - 1) if r else np.arange(n)
            out[r::4] = w0 * p[k] + w1 * p[k + 1] + w2 * p[k + 2] + w3 * p[k + 3] if r else a
        return np.moveaxis(out, 0, ax)
    return axis(axis(c, 0), 1)


def box_blur(a, r):
    """Separable box blur radius r (cells), edge-clamped, via cumulative sums."""
    if r <= 0:
        return a
    def ax(b, axis):
        pad = [(0, 0)] * b.ndim; pad[axis] = (r + 1, r)
        p = np.pad(b, pad, mode="edge")
        c = np.cumsum(p, axis=axis, dtype=np.float64)
        sl_hi = [slice(None)] * b.ndim; sl_lo = [slice(None)] * b.ndim
        sl_hi[axis] = slice(2 * r + 1, None); sl_lo[axis] = slice(0, -2 * r - 1)
        return (c[tuple(sl_hi)] - c[tuple(sl_lo)]) / (2 * r + 1)
    return ax(ax(a, 0), 1).astype(a.dtype)


def gauss_blur(a, r):
    """~Gaussian blur by three box passes."""
    for _ in range(3):
        a = box_blur(a, max(1, int(round(r / 1.7))))
    return a


def thermal(h, cell, talus_deg, iters, rate=0.5, mask=None):
    """Thermal erosion: material above the talus slope slides to lower 4-neighbours."""
    tmax = cell * np.tan(np.radians(talus_deg))
    h = h.copy()
    ny, nx = h.shape
    for _ in range(iters):
        delta = np.zeros_like(h)
        p = np.pad(h, 1, mode="edge")             # edge-clamped neighbours (m2_world: np.roll wrapped the map edges
        for (dy, dx) in ((0, 1), (0, -1), (1, 0), (-1, 0)):   # into each other and raised lips/ditches along them)
            nb = p[1 - dy:1 - dy + ny, 1 - dx:1 - dx + nx]
            d = h - nb
            mv = np.where(d > tmax, (d - tmax) * rate * 0.25, 0.0)
            if mask is not None:
                mv *= mask
            delta -= mv
            q = np.pad(mv, 1)                       # zero fill: nothing slides off the map
            delta += q[1 + dy:1 + dy + ny, 1 + dx:1 + dx + nx]
        h += delta
    return h


def droplets(h, n_drops, steps, seed, cell, mask=None, batch=120000, inertia=0.05, cap=4.0, erode=0.3, deposit=0.3,
             evap=0.01, min_slope=0.01, gravity=4.0, max_dz=None, zscale=200.0):
    """Vectorised particle hydraulic erosion (Beyer-style) on grid h (metres). Horizontal unit = 1 cell, vertical unit =
    `zscale` metres, so slopes sit in the range the classic parameters were tuned for (heightmaps of 0..1)."""
    rng = np.random.default_rng(seed)
    H = (h / zscale).astype(np.float64)
    ny, nx = H.shape
    done = 0
    while done < n_drops:
        n = min(batch, n_drops - done); done += n
        if mask is not None:
            # sample start points by the mask (erosion only where it matters)
            p = mask.ravel() / mask.sum()
            idx = rng.choice(mask.size, n, p=p)
            py = (idx // nx).astype(np.float64) + rng.random(n); px = (idx % nx).astype(np.float64) + rng.random(n)
        else:
            px = rng.random(n) * (nx - 2); py = rng.random(n) * (ny - 2)
        px = np.clip(px, 0, nx - 2.001); py = np.clip(py, 0, ny - 2.001)
        dxv = np.zeros(n); dyv = np.zeros(n)
        vel = np.ones(n); water = np.ones(n); sed = np.zeros(n)
        alive = np.ones(n, bool)
        for _ in range(steps):
            ix = px.astype(np.int64); iy = py.astype(np.int64)
            fx = px - ix; fy = py - iy
            h00 = H[iy, ix]; h10 = H[iy, ix + 1]; h01 = H[iy + 1, ix]; h11 = H[iy + 1, ix + 1]
            gx = (h10 - h00) * (1 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            hc = h00 * (1 - fx) * (1 - fy) + h10 * fx * (1 - fy) + h01 * (1 - fx) * fy + h11 * fx * fy
            dxv = dxv * inertia - gx * (1 - inertia)
            dyv = dyv * inertia - gy * (1 - inertia)
            ln = np.sqrt(dxv * dxv + dyv * dyv)
            dead = ln < 1e-9
            ln[dead] = 1.0
            dxv /= ln; dyv /= ln
            nxp = px + dxv; nyp = py + dyv
            out = (nxp < 0) | (nxp >= nx - 2.001) | (nyp < 0) | (nyp >= ny - 2.001) | dead
            alive &= ~out
            nxp = np.clip(nxp, 0, nx - 2.001); nyp = np.clip(nyp, 0, ny - 2.001)
            jx = nxp.astype(np.int64); jy = nyp.astype(np.int64)
            gx2 = nxp - jx; gy2 = nyp - jy
            hn = (H[jy, jx] * (1 - gx2) * (1 - gy2) + H[jy, jx + 1] * gx2 * (1 - gy2) +
                  H[jy + 1, jx] * (1 - gx2) * gy2 + H[jy + 1, jx + 1] * gx2 * gy2)
            dh = hn - hc
            capacity = np.maximum(-dh, min_slope) * vel * water * cap
            # deposit when uphill or over capacity, else erode
            dep = np.where(dh > 0, np.minimum(dh, sed), np.where(sed > capacity, (sed - capacity) * deposit, 0.0))
            ero = np.where((dh <= 0) & (sed <= capacity), np.minimum((capacity - sed) * erode, -dh), 0.0)
            if max_dz is not None:
                ero = np.minimum(ero, max_dz)
            amt = (dep - ero) * alive
            sed = sed - dep + ero
            w00 = (1 - fx) * (1 - fy); w10 = fx * (1 - fy); w01 = (1 - fx) * fy; w11 = fx * fy
            base = iy * nx + ix
            idx = np.concatenate([base, base + 1, base + nx, base + nx + 1])
            wts = np.concatenate([amt * w00, amt * w10, amt * w01, amt * w11])
            H += np.bincount(idx, wts, minlength=H.size).reshape(H.shape)
            vel = np.sqrt(np.maximum(vel * vel + (-dh) * gravity, 0.0))
            water *= (1 - evap)
            px, py = nxp, nyp
            if not alive.any():
                break
    return H * zscale


def stream_power(h, cell, iters=5, k=0.006, mask=None, max_total=80.0):
    """Hydraulic pass (stream-power incision): D8 flow accumulation, then h -= k * sqrt(A) * S, never below the
    receiver. Gives dendritic valleys without the instability of parallel droplets."""
    h = h.astype(np.float64).copy()
    ny, nx = h.shape
    h_start = h.copy()
    offs = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    dist = np.array([np.hypot(a, b) * cell for a, b in offs])
    idx = np.arange(ny * nx).reshape(ny, nx)
    for _ in range(iters):
        p = np.pad(h, 1, mode="edge")
        pi = np.pad(idx, 1, mode="edge")
        best = np.zeros((ny, nx)); rec = idx.copy()
        for k_, (a, b) in enumerate(offs):
            nb = p[1 + a:1 + a + ny, 1 + b:1 + b + nx]
            s = (h - nb) / dist[k_]
            better = s > best
            best = np.where(better, s, best)
            rec = np.where(better, pi[1 + a:1 + a + ny, 1 + b:1 + b + nx], rec)
        recf = rec.ravel(); acc = np.ones(ny * nx)
        order = np.argsort(-h.ravel(), kind="stable")
        for i in order.tolist():
            r = recf[i]
            if r != i:
                acc[r] += acc[i]
        A = acc.reshape(ny, nx) * cell * cell
        drop = k * np.sqrt(A) * best
        if mask is not None:
            drop *= mask
        floor = h.ravel()[recf].reshape(ny, nx) + 0.01
        h = np.maximum(np.minimum(h, h - drop), np.minimum(h, floor))
        h = np.maximum(h, h_start - max_total)
    return h
