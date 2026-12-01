"""analysis 3: per clip range - visible centroid vs a constant-speed line, RIG_WORLD vs centroid, attitudes, lowest point"""
import json, math, sys
import numpy as np

r = json.load(open(sys.argv[1]))
F = r["frames"]


def M(lst):
    return np.array(lst).reshape(4, 4)


def ang_q(qa, qb):
    d = abs(sum(a * b for a, b in zip(qa, qb)))
    return math.degrees(2 * math.acos(min(1.0, d)))


CLIPS = [("A run loop (roof)", 3, 27, 18.5, 240.0),
         ("B1 fold roof W1 (R push)", 61, 87, 18.5, 240.0),
         ("B2 fold street W3 (L push)", 522, 546, 20.5, 0.0),
         ("D unfold W2 + fall", 445, 465, 20.5, 0.0),
         ("E land+roll+getup", 465, 522, 20.5, 0.0),
         ("E2 getup steady part", 500, 522, 20.5, 0.0)]
for name, a, b, v, gz in CLIPS:
    fr = list(range(a, b + 1))
    B = np.array([F[str(f)]["body_ref"] for f in fr])
    Wl = np.array([F[str(f)]["world_loc"] for f in fr])
    Eu = np.array([F[str(f)]["world_eul_deg"] for f in fr])
    t = (np.array(fr) - a) / 24.0
    yl = B[0, 1] - v * t
    res = B[:, 1] - yl
    # best-fit speed too
    A = np.vstack([t, np.ones_like(t)]).T
    sl, ic = np.linalg.lstsq(A, B[:, 1], rcond=None)[0]
    off = Wl - B
    zmin = np.array([F[str(f)]["zmin"][0] for f in fr])
    print(f"\n== {name}: frames {a}-{b} ({b - a} intervals, {(b - a) / 24:.3f} s), carrier speed {v} m/s")
    print(f"   centroid y residual vs line: min {res.min():+.3f} max {res.max():+.3f} m; best-fit speed {-sl:.3f} m/s")
    print(f"   centroid x: {B[:, 0].min():+.3f}..{B[:, 0].max():+.3f}   centroid z above ground {gz}: {B[:, 2].min() - gz:.3f}..{B[:, 2].max() - gz:.3f}")
    print(f"   RIG_WORLD - centroid (m): x {off[:, 0].min():+.2f}..{off[:, 0].max():+.2f}  y {off[:, 1].min():+.2f}..{off[:, 1].max():+.2f}  z {off[:, 2].min():+.2f}..{off[:, 2].max():+.2f}")
    print(f"   RIG_WORLD euler (pitch, roll, yaw) deg: p {Eu[:, 0].min():.2f}..{Eu[:, 0].max():.2f} r {Eu[:, 1].min():.2f}..{Eu[:, 1].max():.2f} y {Eu[:, 2].min():.2f}..{Eu[:, 2].max():.2f}")
    print(f"   lowest visible point above ground: {zmin.min() - gz:+.3f}..{zmin.max() - gz:+.3f}")
    # per-frame TORSO world rotation step (deg/frame) and centroid z per frame
    steps = []
    for f in fr[1:]:
        Ta = M(F[str(f - 1)]["g"]["RIG_TORSO"]["mw"]); Tb = M(F[str(f)]["g"]["RIG_TORSO"]["mw"])
        Ra = Ta[:3, :3] / np.linalg.norm(Ta[:3, :3], axis=0); Rb = Tb[:3, :3] / np.linalg.norm(Tb[:3, :3], axis=0)
        R = Ra.T @ Rb
        steps.append(math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2)))))
    print(f"   TORSO world rotation per frame: max {max(steps):.1f} deg (frame {fr[1 + int(np.argmax(steps))]}), total path {sum(steps):.0f} deg")
    print("   per frame: f, centroid y-res, centroid z-gz, RIG-centroid (x,y,z), world pitch, torso step")
    for i, f in enumerate(fr):
        print(f"     {f}: {res[i]:+.3f} {B[i, 2] - gz:6.3f} ({off[i, 0]:+.2f},{off[i, 1]:+.2f},{off[i, 2]:+.2f}) p{Eu[i, 0]:6.2f} {steps[i - 1] if i else 0:5.1f}" if (b - a) <= 60 else "", end="\n" if (b - a) <= 60 else "")
# jet hold identical across the flight and the climb?
def local_pose(f):
    return {g: d["q"] for g, d in F[str(f)]["g"].items()}, {g: d["loc"] for g, d in F[str(f)]["g"].items()}
qa, la = local_pose(200); qb, lb = local_pose(600); qc, lc = local_pose(90)
print("\njet hold: max local rot diff 200 vs 600:", round(max(ang_q(qa[g], qb[g]) for g in qa), 4), "deg; 90 vs 200:",
      round(max(ang_q(qc[g], qa[g]) for g in qa), 4))
print("jet hold TORSO local quat:", qa["RIG_TORSO"], "loc", la["RIG_TORSO"])
