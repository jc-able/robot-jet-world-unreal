"""wheel_fit.py - hub / axle / radius of a wheel from its vertices (pure numpy; used by export_character's "wheels" sockets).
Self-test (synthetic tyres, any orientation):  /opt/homebrew/bin/python3 wheel_fit.py"""
import numpy as np


def _radial(V, c, a):
    d = V - c
    return np.linalg.norm(d - np.outer(d @ a, a), axis=1)


def _refine_cylinder(V, hub, axle, frac=0.92, iters=12):
    """Refine the PCA axle on the tread: the points whose distance from the axle is >= frac x the largest lie on a cylinder;
    Gauss-Newton on (axis tilt 2, centre shift 2) minimising the spread of their radii. The hub is then re-centred along the
    new axle (box centre of all points along it)."""
    r = _radial(V, hub, axle)
    T = V[r >= frac * r.max()]
    if len(T) < 12:
        return hub, axle
    c, a = hub.copy(), axle.copy()

    def basis(a_):
        h = np.array([1.0, 0, 0]) if abs(a_[0]) < 0.9 else np.array([0, 1.0, 0])
        e1 = np.cross(a_, h); e1 /= np.linalg.norm(e1); e2 = np.cross(a_, e1)
        return e1, e2

    def resid(x, c0, a0, e1, e2):
        aa = a0 + x[0] * e1 + x[1] * e2; aa /= np.linalg.norm(aa)
        rr = _radial(T, c0 + x[2] * e1 + x[3] * e2, aa)
        return rr - rr.mean()
    for _ in range(iters):
        e1, e2 = basis(a)
        x0 = np.zeros(4)
        f0 = resid(x0, c, a, e1, e2)
        J = np.empty((len(T), 4))
        for k, h in enumerate((1e-5, 1e-5, 1e-4 * (1 + np.abs(f0).max()), 1e-4 * (1 + np.abs(f0).max()))):
            x = x0.copy(); x[k] = h
            J[:, k] = (resid(x, c, a, e1, e2) - f0) / h
        dx = np.linalg.lstsq(J, -f0, rcond=None)[0]
        a = a + dx[0] * e1 + dx[1] * e2; a /= np.linalg.norm(a)
        c = c + dx[2] * e1 + dx[3] * e2
        if np.abs(dx).max() < 1e-9:
            break
    along = (V - c) @ a
    hub = c + a * (along.min() + along.max()) / 2.0
    return hub, a


def fit_wheel(V, refine=True):
    """V (n,3) vertices of one wheel (tyre + rim), any units. PCA: axle = least-variance direction (a wheel is wider than
    it is thick); hub = the box centre in the PCA frame (robust to uneven vertex density); radius = largest distance from
    the axle line; width = extent along the axle; contact = lowest point of the tyre circle (hub + radius * (-Z made
    perpendicular to the axle)), None when the axle is vertical. Axle sign: pointing outward (same sign of x as the hub);
    the caller decides the spin sign at runtime. Returns a dict of numpy arrays / floats."""
    V = np.asarray(V, dtype=np.float64)
    mu = V.mean(0)
    ev, evec = np.linalg.eigh(np.cov((V - mu).T))
    order = np.argsort(ev)
    E = evec[:, order]                                  # columns: least .. most variance
    Q = (V - mu) @ E
    hub = mu + E @ ((Q.min(0) + Q.max(0)) / 2.0)
    axle = E[:, 0] / np.linalg.norm(E[:, 0])
    if refine:
        hub, axle = _refine_cylinder(V, hub, axle)
    if (axle[0] * hub[0] < 0) or (abs(hub[0]) < 1e-6 and axle[0] < 0):
        axle = -axle
    d = V - hub
    along = d @ axle
    radial = np.linalg.norm(d - np.outer(along, axle), axis=1)
    radius = float(radial.max())
    width = float(along.max() - along.min())
    down = np.array([0.0, 0.0, -1.0]) - axle * (-axle[2])
    nd = np.linalg.norm(down)
    contact = hub + down / nd * radius if nd > 1e-6 else None
    return {"hub": hub, "axle": axle, "radius": radius, "width": width, "contact": contact, "variance": ev[order]}


def _selftest():
    rng = np.random.default_rng(7)
    worst = {"hub": 0.0, "axle_deg": 0.0, "radius": 0.0, "contact": 0.0}
    for k in range(200):
        R0, W = rng.uniform(25, 45), rng.uniform(15, 32)        # tyre radius / width (cm): car-like, width < radius
        th = rng.uniform(0, 2 * np.pi, 4000); u = rng.uniform(-W / 2, W / 2, 4000)
        rr = np.where(rng.random(4000) < 0.7, R0, rng.uniform(0.4 * R0, R0, 4000))   # tread + sidewall / rim
        P = np.stack([u, rr * np.cos(th), rr * np.sin(th)], 1)  # axle = local x
        a = rng.normal(size=3); a /= np.linalg.norm(a)
        if k % 2 == 0:                                           # half of the cases: a road wheel (axle near horizontal)
            a[2] *= 0.1; a /= np.linalg.norm(a)
        x = np.array([1.0, 0, 0]); v = np.cross(x, a); s = np.linalg.norm(v); c = x @ a
        Vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        Rm = np.eye(3) + Vx + Vx @ Vx * ((1 - c) / s ** 2) if s > 1e-9 else np.eye(3)
        hub = rng.uniform(-200, 200, 3); hub[0] = abs(hub[0]) + 50
        V = P @ Rm.T + hub
        f = fit_wheel(V)
        worst["hub"] = max(worst["hub"], float(np.linalg.norm(f["hub"] - hub)))
        worst["axle_deg"] = max(worst["axle_deg"], float(np.degrees(np.arccos(min(1.0, abs(f["axle"] @ a))))))
        worst["radius"] = max(worst["radius"], abs(f["radius"] - R0))
        dn = np.array([0, 0, -1.0]) - a * (-a[2]); dn /= np.linalg.norm(dn)
        worst["contact"] = max(worst["contact"], float(np.linalg.norm(f["contact"] - (hub + dn * R0))))
    return worst


if __name__ == "__main__":
    w = _selftest()
    ok = w["hub"] < 0.5 and w["axle_deg"] < 1.0 and w["radius"] < 0.5 and w["contact"] < 1.0
    print("WHEEL_FIT_SELFTEST", {k: round(v, 4) for k, v in w.items()}, "PASS" if ok else "FAIL")
