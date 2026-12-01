"""P44 clips (SPEC_V3_P44 11.1) as rig poses, measured like loco_build.py (same frames JSON, same finalize):
  Blender -b --factory-startup --python loco_build_p44.py -- [A_FallLoop A_LandRoll_Mirror ...]
Writes work/clips/<Clip>.json; loco_export.py turns them into SourceArt/character/loco/<Clip>.fbx + sidecar.
Sources: the film (work/p44/film_465_522.json from sample_film.py, the master read only), the Tripo presets bought in P44
(work/preset_<name>.json v2.5 rig 91578ad7, work/preset_v10_<name>.json v1.0 rig 3493ffda; SourceArt/character/loco/TRIPO_P44.md)
and procedural keys with the film's leg IK (loco_lib)."""
import sys, os, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from mathutils import Vector, Quaternion, Matrix
import loco_lib as LL
import loco_build as LB
from loco_lib import qxyz, qypr, smooth, smoother, lerp, qslerp, qscale, S, D

FPS = 120
ROOT_DIR = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLIPS_DIR = os.path.join(ROOT_DIR, "SourceArt", "character", "clips")
ARMS = LB.ARMS
LEGS = ("THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R")
MIR = {g: (g[:-1] + ("R" if g.endswith("_L") else "L")) if g.endswith(("_L", "_R")) else g for g in LL.ORDER}


def qmir(q):
    """rotation mirrored across the body's YZ plane (x -> -x)"""
    return Quaternion((q.w, q.x, -q.y, -q.z))


_PRE = {}


def preset(name):
    if name not in _PRE:
        _PRE[name] = LL.Preset(name)
    return _PRE[name]


def rots_of(pose):
    return {g: pose[g][1] for g in LL.ORDER}


def lowest(pose, wloc, groups=None):
    return LL.min_z(LL.fk(pose, wloc), groups)


# ================================================================================================ film roll (R1 source)
FILM = None


def film_roll():
    """the film's A_LandRoll at 120 fps as (wloc, rots) per sample: RIG_WORLD's rotation folded into TORSO (loco clips keep
    RIG_WORLD translation-only), the clip's game fixes (c) foot snap and (d) end lift re-applied like export_clips.py."""
    global FILM
    if FILM is not None:
        return FILM
    d = json.load(open(os.path.join(HERE, "work", "p44", "film_465_522.json")))
    side = json.load(open(os.path.join(CLIPS_DIR, "A_LandRoll.json")))
    out = []
    for r in d["rows"]:
        W = Matrix(r["W"]); Wt = W.to_translation(); Rw = W.to_3x3().normalized().to_quaternion()
        q = {g: Quaternion(r["q"][g]) for g in LL.ORDER}
        q["TORSO"] = Rw @ q["TORSO"]
        wloc = Wt + S * (Rw.to_matrix() @ LL.PIV["TORSO"] - LL.PIV["TORSO"])
        out.append([r["f"], wloc, q, Vector(r["c"])])
    # (c) foot snap: FOOT local (to SHIN) slerped with a smoothstep between the window's end locals
    for g, (fa, fb) in (("FOOT_L", (480.0, 482.0)), ("FOOT_R", (481.0, 483.0))):
        ia = min(range(len(out)), key=lambda i: abs(out[i][0] - fa)); ib = min(range(len(out)), key=lambda i: abs(out[i][0] - fb))
        qa, qb = out[ia][2][g], out[ib][2][g]
        for i in range(ia + 1, ib):
            u = (out[i][0] - fa) / (fb - fa); out[i][2][g] = qslerp(qa, qb, u * u * (3 - 2 * u))
    # (d) end lift (street -> roof gait height), same numbers as the exported A_LandRoll
    lf = side["lift"]; dz = lf["dz_cm"] / 100.0; ta, tb = lf["clip_window_s"]
    for r in out:
        t = (r[0] - d["f0"]) / 24.0; u = min(1.0, max(0.0, (t - ta) / (tb - ta)))
        r[1] = r[1] + Vector((0, 0, dz * u * u * (3 - 2 * u)))
        r[3] = r[3] + Vector((0, 0, dz * u * u * (3 - 2 * u)))
    # carrier of the exported clip: centroid - its sidecar centroid rows (cm, UE axes x, -y, z), a straight line
    rows = np.array(side["centroid"]); tt = np.array([(r[0] - d["f0"]) / 24.0 for r in out])
    rel = np.stack([np.interp(tt, rows[:, 0], rows[:, 1]) / 100, -np.interp(tt, rows[:, 0], rows[:, 2]) / 100,
                    np.interp(tt, rows[:, 0], rows[:, 3]) / 100], 1)
    cen = np.array([list(r[3]) for r in out])
    car = cen - rel
    A = np.stack([np.ones_like(tt), tt], 1)
    coef = np.linalg.lstsq(A, car, rcond=None)[0]
    car_line = A @ coef
    FILM = dict(t=tt, rows=out, car=car_line, car_fit_cm=float(np.abs(car - car_line).max() * 100),
                events=side["events"], foot_flat=side["foot_flat"], v=side["carrier_speed"])
    # our centroid formula vs the film's (rj.visible_centroid)
    w0, q0 = out[0][1], out[0][2]
    FILM["centroid_check_cm"] = float((LL.centroid(LL.fk(LL.pose_from(q0), w0)) - out[0][3]).length * 100)
    print("FILMROLL", len(out), "car fit cm", round(FILM["car_fit_cm"], 3), "centroid check cm", round(FILM["centroid_check_cm"], 3),
          "carrier v", [round(x, 4) for x in coef[1]], flush=True)
    return FILM


def film_at(t):
    """(wloc, rots) of the film roll at clip time t (linear / slerp between the 120 fps samples)"""
    F = film_roll(); tt = F["t"]; x = min(max(t, 0.0), tt[-1]) * FPS
    i = min(int(math.floor(x)), len(tt) - 2); u = x - i
    a, b = F["rows"][i], F["rows"][i + 1]
    return a[1].lerp(b[1], u), {g: qslerp(a[2][g], b[2][g], u) for g in LL.ORDER}


def car_at(t):
    F = film_roll(); tt = F["t"]; c = F["car"]
    return Vector([float(np.interp(t, tt, c[:, k])) for k in range(3)])


ROLL_CHAIN = (0.30, 0.69)                    # RollChainLoopStart / End (URJTuning, P40) on A_LandRoll


def build_roll_mirror():
    F = film_roll(); n = len(F["rows"])
    frames, root = [], []
    for i in range(n):
        t = i / FPS
        wl, q = film_at(t)
        rots = {g: qmir(q[MIR[g]]) for g in LL.ORDER}
        pose = LL.pose_from(rots)
        frames.append((Vector((-wl.x, wl.y, wl.z)), pose, {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}))
        c = car_at(t); root.append([-c.x, c.y, c.z])
    sw = {"L": "R", "R": "L"}
    ev = [dict(e, side=sw[e["side"]]) if e.get("side") else dict(e) for e in F["events"]]
    ev += [{"t": ROLL_CHAIN[0], "name": "chain_in"}, {"t": ROLL_CHAIN[1], "name": "chain_out"}]
    ev.sort(key=lambda e: e["t"])
    ff = {sw[s]: v for s, v in F["foot_flat"].items()}
    planted = {s: [any(a - 1e-6 <= i / FPS <= b + 1e-6 for a, b in ff[s]) for i in range(n)] for s in "LR"}
    for i, f in enumerate(frames):
        f[2]["planted"] = {s: planted[s][i] for s in "LR"}; f[2]["flat"] = dict(f[2]["planted"])
    side_b = json.load(open(os.path.join(CLIPS_DIR, "A_LandRoll.json")))
    return dict(clip="A_LandRoll_Mirror", loop=False, carrier_speed=F["v"], frames=frames, root=root,
                phases=[[0.0, round((n - 1) / FPS, 5), "ground"]], events=ev,
                sidecar={"derived_from": "A_LandRoll (film 465-522) mirrored: L/R groups swapped, x negated (no new motion)",
                         "frames_film": [465, 522], "roll_type": 2,
                         "chain": {"chain_in": ROLL_CHAIN[0], "chain_out": ROLL_CHAIN[1],
                                   "note": "same chain window as A_LandRoll (RollChainLoopStart/End 0.30/0.69)"},
                         "boundaries_from_rel": ["touchdown", 0.0, "from A_FallPose / A_UnfoldFall (air, 400) or a chain "
                                                 "crossfade into chain_in"],
                         "end_run_phase": "mirror of A_LandRoll's get-up: the run is entered on the OTHER foot "
                                          "(A_Run phase + 0.5 of its cycle vs A_LandRoll's end)",
                         "notes_replace": "R2 left-shoulder dive roll (P44 J8): the film's A_LandRoll mirrored (left hand plant, "
                                          "left-shoulder roll, right-foot get-up plant; foot snap fix and end lift of the film "
                                          "clip kept). Carrier = the mirror of A_LandRoll's carrier line (same speed "
                                          f"{F['v']:.4f} m/s). Events mirrored + chain_in/chain_out markers."})


# ================================================================================================ A_FallLoop v2
FALL2 = dict(L=6.0, B=1.0, P=(2.1, 2.6, 3.3), Z=4.3, ARM_K=0.8)


def fall2_base():
    """film reach pose (464) eased 70 % toward an open skydiver brace (arms out and up, legs apart, slightly bent)"""
    f464 = LB.film_pose(464)
    br = {"TORSO": qxyz(8, 0, 0), "HEAD": qxyz(14, 0, 0), "CANOPY": Quaternion(), "WING_L": qxyz(-4, 0, 0),
          "WING_R": qxyz(-4, 0, 0)}
    for side, sg in (("L", 1), ("R", -1)):
        br[f"UPPERARM_{side}"] = qxyz(-10, -62 * sg, 0); br[f"FOREARM_{side}"] = qxyz(-35, 0, 0); br[f"HAND_{side}"] = qxyz(-10, 0, 0)
        br[f"THIGH_{side}"] = qxyz(-25, 0, 8 * sg); br[f"SHIN_{side}"] = qxyz(45, 0, 0); br[f"FOOT_{side}"] = qxyz(-10, 0, 0)
    return {g: qslerp(f464[g][1], br[g], 0.7) for g in LL.ORDER}


FALL2_FN = None


def fall2_raw(t):
    """non-commensurate sub-cycles 2.1 / 2.6 / 3.3 s (loop-blended over B at the 6 s seam)"""
    pre = preset("fall")
    P1, P2, P3 = FALL2["P"]
    w1, w2, w3 = (2 * math.pi * t / P for P in (P1, P2, P3))
    r = {}
    # owned preset:fall's first 1.2 s of arm flail (Froude x2.11 -> 2.53 s), ping-ponged so it never stops
    tn = (t / 2.11) % 2.4; tn = tn if tn <= 1.2 else 2.4 - tn
    for g in ARMS:
        r[g] = pre.q("local_split", g, tn)
    # windmill / flail angles (deg), arms asymmetric: left on cycle 1, right on cycle 2, both modulated by cycle 3
    r["armL"] = (55 * math.sin(w1), 30 * math.sin(2 * w1 + 0.7) + 12 * math.sin(w3), 40 + 30 * math.sin(w1 + 1.9))
    r["armR"] = (55 * math.sin(w2 + 2.2), 30 * math.sin(2 * w2 + 0.2) + 12 * math.sin(w3 + 1.3), 40 + 30 * math.sin(w2 + 0.4))
    # legs alternate: thigh swing + knee kick, left on cycle 2, right on cycle 1 (half a cycle apart)
    r["legL"] = (28 * math.sin(w2), 50 + 38 * math.sin(w2 + 1.2), 12 * math.sin(w2 + 2.0))
    r["legR"] = (28 * math.sin(w1 + math.pi), 50 + 38 * math.sin(w1 + math.pi + 1.2), 12 * math.sin(w1 + math.pi + 2.0))
    r["torso"] = (10 * math.sin(w3 + 0.3), 6 * math.sin(w2 + 0.9), 5 * math.sin(w1 + 2.4))   # yaw, pitch, roll
    out = {}
    for k, v in r.items():
        if isinstance(v, tuple):
            out[k] = Vector(v)
        elif isinstance(v, Quaternion):
            out[k] = v
    return out


def build_fall2():
    p = FALL2; n = int(round(p["L"] * FPS)); base = fall2_base()
    pre = preset("fall")
    ts = np.linspace(0, 1.2, 40)
    mq = {g: LB.mean_quat([pre.q("local_split", g, x) for x in ts]) for g in ARMS}
    fn = LL.loop_blend(fall2_raw, p["L"], p["B"])
    frames = []
    for i in range(n + 1):
        t = i / FPS; u = fn(t)
        rots = dict(base)
        ty, tp, tr = u["torso"]
        rots["TORSO"] = qypr(ty, tp, tr) @ base["TORSO"]
        rots["HEAD"] = qypr(-0.5 * ty, 6 - 0.5 * tp, -0.5 * tr) @ base["HEAD"]          # looks down toward the ground
        for side, key in (("L", "armL"), ("R", "armR")):
            a, b, e = u[key]; sg = 1 if side == "L" else -1
            flail = {g: qscale(u[g] @ mq[g].inverted(), p["ARM_K"]) for g in (f"UPPERARM_{side}", f"FOREARM_{side}", f"HAND_{side}")}
            rots[f"UPPERARM_{side}"] = flail[f"UPPERARM_{side}"] @ qxyz(-a, -b * sg, 0) @ base[f"UPPERARM_{side}"]
            rots[f"FOREARM_{side}"] = flail[f"FOREARM_{side}"] @ qxyz(-(e - 40), 0, 0) @ base[f"FOREARM_{side}"]
            rots[f"HAND_{side}"] = qxyz(-12 * math.sin(math.radians(e * 3)), 0, 0) @ base[f"HAND_{side}"]
        for side, key in (("L", "legL"), ("R", "legR")):
            th, kn, ft = u[key]; sg = 1 if side == "L" else -1
            rots[f"THIGH_{side}"] = qxyz(-th, 0, 0) @ base[f"THIGH_{side}"]
            rots[f"SHIN_{side}"] = qxyz(kn - 50, 0, 0) @ base[f"SHIN_{side}"]
            rots[f"FOOT_{side}"] = qxyz(ft, 0, 0) @ base[f"FOOT_{side}"]
        fl = 3 * math.sin(2 * math.pi * t / (6.0 / 7))
        rots["WING_L"] = qxyz(fl, 0, 0) @ base["WING_L"]; rots["WING_R"] = qxyz(3 * math.sin(2 * math.pi * t / (6.0 / 7) + 0.8), 0, 0) @ base["WING_R"]
        frames.append((Vector((0.0, 0.0, p["Z"])), LL.pose_from(rots), {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}))
    return dict(clip="A_FallLoop", loop=True, carrier_speed=0.0, frames=frames, phases=[[0.0, p["L"], "air"]], events=[],
                air_hold=True,
                sidecar={"version": "P44 v2", "derived_from": "procedural + owned Tripo preset:fall (task 4198eeab) arm flail",
                         "notes_replace": f"A_FallLoop v2 (P44 J3): a {p['L']} s NON-repeating free-fall loop (frame {n} == frame 0, "
                                          f"seam loop-blended over {p['B']} s). Three overlapping sub-cycles {p['P']} s: arms "
                                          f"windmill/flail asymmetrically (+-55 deg swing, elbows 10-70 deg, plus preset:fall's "
                                          f"first 1.2 s arm flail x{p['ARM_K']}, Froude x2.11, ping-ponged), legs alternate bent/"
                                          f"kicking (thigh +-28 deg, knee 12-88 deg, half a cycle apart), torso yaw +-10 / pitch +-6 / "
                                          f"roll +-5 deg, head looking down. Base = the film's reach pose (464, A_FallPose) eased "
                                          f"70 % toward an open skydiver brace. Enter 0.35 s after robot-solo by a 0.3 s crossfade "
                                          f"from A_FallPose; crossfade back to A_FallPose 0.5 s before touchdown (SPEC v3 3.2). Air "
                                          f"phase: the visible centroid is held exactly 400 cm above root every frame."})


# ================================================================================================ crash set (J9) + knock-back (J5 5.4)
# Supine convention: the body lies with the head toward +Y (behind the actor) and the feet toward -Y (actor forward); the
# get-up ends facing -Y = A_Idle frame 0, so the game keeps the actor yaw through the whole crash / knock-down.
BACKG = ("TORSO", "WING_L", "WING_R", "CANOPY", "HEAD")
NOFEET = tuple(g for g in LL.ORDER if not g.startswith(("FOOT", "SHIN")))


def clamp_z(pose, wloc, groups=None, gap=0.0):
    mz, _ = LL.min_z(LL.fk(pose, wloc), groups)
    return Vector((wloc.x, wloc.y, wloc.z - mz + gap))


def settle_limb(rots, wloc, side, kind, target=0.03, lo=-40.0, hi=60.0):
    """rotate a lying limb about its root's local X (arm: UPPERARM, leg: THIGH) until its lowest point is `target` m above
    the ground (bisection; + angle = backward = toward the ground for a supine body)"""
    g0 = f"UPPERARM_{side}" if kind == "arm" else f"THIGH_{side}"
    chain = [g0] + ([f"FOREARM_{side}", f"HAND_{side}"] if kind == "arm" else [f"SHIN_{side}", f"FOOT_{side}"])
    base = rots[g0]
    for _ in range(26):
        mid = 0.5 * (lo + hi)
        r = dict(rots); r[g0] = qxyz(mid, 0, 0) @ base
        mz, _ = LL.min_z(LL.fk(LL.pose_from(r), wloc), chain)
        if mz > target:
            lo = mid
        else:
            hi = mid
    rots[g0] = qxyz(0.5 * (lo + hi), 0, 0) @ base
    return 0.5 * (lo + hi)


def crash_base_rots():
    """the face-up fall's base pose: torso pitched back 80 deg (chest to the sky), chin tucked (looking toward the feet /
    ground), arms reaching up, knees up"""
    r = {"TORSO": qxyz(-80, 0, 0), "HEAD": qxyz(28, 0, 0), "CANOPY": Quaternion(), "WING_L": qxyz(4, 0, 0), "WING_R": qxyz(4, 0, 0)}
    for side, sg in (("L", 1), ("R", -1)):
        r[f"UPPERARM_{side}"] = qxyz(-95, -25 * sg, 0); r[f"FOREARM_{side}"] = qxyz(-35, 0, 0); r[f"HAND_{side}"] = qxyz(-10, 0, 0)
        r[f"THIGH_{side}"] = qxyz(-45, 0, 6 * sg); r[f"SHIN_{side}"] = qxyz(55, 0, 0); r[f"FOOT_{side}"] = qxyz(-5, 0, 0)
    return r


def lying_rots(wloc):
    """flat on the back: torso -88 deg, head resting, arms out on the ground, legs out, knees a little bent; every limb
    settled so it rests 3 cm above the ground (wloc = the body already clamped on its back)"""
    r = {"TORSO": qxyz(-88, 0, 0), "HEAD": qxyz(6, 0, 0), "CANOPY": Quaternion(), "WING_L": qxyz(2, 0, 0), "WING_R": qxyz(2, 0, 0)}
    for side, sg in (("L", 1), ("R", -1)):
        r[f"UPPERARM_{side}"] = qxyz(0, -48 * sg, 0); r[f"FOREARM_{side}"] = qxyz(-22, 0, 0); r[f"HAND_{side}"] = qxyz(-6, 0, 0)
        r[f"THIGH_{side}"] = qxyz(-14, 0, 7 * sg); r[f"SHIN_{side}"] = qxyz(24, 0, 0); r[f"FOOT_{side}"] = qxyz(-28, 0, 0)
    return r


CRASH = {}


def crash_layout():
    """shared world layout of the four clips: idle stance at the origin (A_Idle frame 0), the lying body with its hips 3 m
    behind the final soles and its centroid on the idle root's x, the carriers (roots) of each clip"""
    if CRASH:
        return CRASH
    w0, p0, _ = LB.idle0()
    c0 = LL.centroid(LL.fk(p0, w0))
    rel0 = json.load(open(os.path.join(ROOT_DIR, "SourceArt", "character", "loco", "A_Idle.json")))["centroid"][0]
    R_id = c0 - Vector((rel0[1] / 100, -rel0[2] / 100, rel0[3] / 100))
    R_id.z = 0.0
    # lying pose: hips (TORSO pivot) at y = soles + 3.0 m, clamped on the back
    yH = LB.SOLE_Y0 + 3.0
    rl = lying_rots(Vector((0, 0, 0)))
    wl = Vector((0.0, yH - S * LL.PIV["TORSO"].y, 2.0))
    wl = clamp_z(LL.pose_from(rl), wl, BACKG)
    for side in "LR":
        settle_limb(rl, wl, side, "arm"); settle_limb(rl, wl, side, "leg")
    wl = clamp_z(LL.pose_from(rl), wl)                                  # nothing below the ground
    cl = LL.centroid(LL.fk(LL.pose_from(rl), wl))
    wl.x += R_id.x - cl.x; cl = LL.centroid(LL.fk(LL.pose_from(rl), wl))
    # touchdown pose (= the face-up fall's base), its back on the ground, centroid xy over the lying centroid
    rb = crash_base_rots()
    wb = clamp_z(LL.pose_from(rb), Vector((wl.x, wl.y, 2.0)), BACKG)
    cb = LL.centroid(LL.fk(LL.pose_from(rb), wb))
    wb.x += cl.x - cb.x; wb.y += cl.y - cb.y
    R_lb = Vector((cl.x, cl.y, 0.0))
    CRASH.update(w0=w0, p0=p0, c0=c0, R_id=R_id, wl=wl, rl=rl, cl=cl, wb=wb, rb=rb, R_lb=R_lb)
    print("CRASH layout: idle root", [round(x, 3) for x in R_id], "lying root", [round(x, 3) for x in R_lb],
          "lying wloc", [round(x, 3) for x in wl], flush=True)
    return CRASH


def line_root(a, b, n):
    return [[a.x + (b.x - a.x) * i / (n - 1), a.y + (b.y - a.y) * i / (n - 1), 0.0] for i in range(n)]


CFB = dict(L=6.0, B=1.0)


def crash_fall_raw(t):
    w1, w2, w3 = (2 * math.pi * t / P for P in (2.1, 2.6, 3.3))
    return {"arm": Vector((35 * math.sin(w1), 30 * math.sin(w2 + 1.0), 20 * math.sin(2 * w1 + 0.5))),
            "arm2": Vector((25 * math.sin(w1 + 1.7), 25 * math.sin(w2 + 2.3), 20 * math.sin(w3 + 0.4))),
            "leg": Vector((20 * math.sin(w2), 30 * math.sin(w2 + 1.1), 20 * math.sin(w1 + 2.6))),
            "body": Vector((8 * math.sin(w3), 5 * math.sin(w2 + 0.7), 6 * math.sin(w1 + 1.3)))}


def build_crash_fall():
    L = crash_layout(); base = L["rb"]; n = int(round(CFB["L"] * FPS))
    fn = LL.loop_blend(crash_fall_raw, CFB["L"], CFB["B"])
    frames = []
    for i in range(n + 1):
        t = i / FPS; u = fn(t); r = dict(base)
        tw, tp, hd = u["body"]
        r["TORSO"] = qxyz(-80 + tp, 0, tw)                                  # twist about the spine, pitch wobble
        r["HEAD"] = qxyz(28 + hd, 0, 0)
        for side, sg, a in (("L", 1, u["arm"]), ("R", -1, u["arm2"])):
            r[f"UPPERARM_{side}"] = qxyz(-95 + a.x, (-25 + a.z) * sg, 0)
            r[f"FOREARM_{side}"] = qxyz(-35 + a.y, 0, 0)
            r[f"HAND_{side}"] = qxyz(-10 + 0.5 * a.y, 0, 0)
        lg = u["leg"]
        for side, sg, ph in (("L", 1, 1.0), ("R", -1, -1.0)):
            r[f"THIGH_{side}"] = qxyz(-45 + ph * lg.x, 0, 6 * sg); r[f"SHIN_{side}"] = qxyz(55 + ph * lg.y, 0, 0)
            r[f"FOOT_{side}"] = qxyz(-5 + ph * lg.z, 0, 0)
        frames.append((L["wb"].copy(), LL.pose_from(r), {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}))
    root = [[L["R_lb"].x, L["R_lb"].y, 0.0]] * (n + 1)
    return dict(clip="A_CrashFallBack", loop=True, carrier_speed=0.0, frames=frames, phases=[[0.0, CFB["L"], "air"]], events=[],
                root=root,
                sidecar={"derived_from": "procedural (no Tripo preset is a fall onto the back)", "supine": True,
                         "notes_replace": f"Face-up crash fall (P44 J9): a {CFB['L']} s non-repeating loop (seam loop-blended over "
                                          f"{CFB['B']} s; sub-cycles 2.1 / 2.6 / 3.3 s). The body is SUPINE in the clip (torso pitched "
                                          "back 80 deg, chest to the sky, head toward +Y = behind the actor, feet toward the actor's "
                                          "forward): the game keeps the mesh pivot upright and only drives the actor yaw. Arms reach "
                                          "up and flail (+-35 deg), legs kick alternately (thigh +-20, knee +-30 deg), twist about the "
                                          "spine +-6 deg, pitch +-5 deg, chin tucked (head 28 +-8 deg) looking toward the ground. Root "
                                          "convention of cpp_interfaces P44 (NOT the 400 cm air rule): root = the ground / capsule-"
                                          "bottom plane under the body, the body held where A_LandBack frame 0 has it (back on the "
                                          "root plane, centroid ~1.25 m above it), so the touchdown is continuous; crossfade into "
                                          "A_LandBack there (its frame 0 = this loop's base pose without the flail). The flailing "
                                          "limbs may dip up to ~1 m below the root plane while in the air."})


LBK = dict(T=0.9, KEYS=[(0.0, 0.0), (0.15, 0.30), (0.30, 0.0), (0.38, 0.05), (0.46, 0.0), (0.9, 0.0)])


def landback_pose(t):
    L = crash_layout(); rb, rl = L["rb"], L["rl"]
    wa = smoother(t / 0.24); wlg = smoother((t - 0.04) / 0.34); wt = smooth(t / 0.16)
    r = {}
    for g in LL.ORDER:
        w = wa if g.startswith(("UPPERARM", "FOREARM", "HAND")) else wlg if g.startswith(("THIGH", "SHIN", "FOOT")) else wt
        r[g] = qslerp(rb[g], rl[g], w)
    hk = LL.hermite_keys([(0.0, 28.0), (0.08, -6.0), (0.22, 12.0), (0.45, 6.0), (0.9, 6.0)], t)   # head whips back, settles
    r["HEAD"] = qxyz(hk, 0, 0)
    # small arm bounce on the slam (forearms flop)
    fl = 10 * math.sin(math.pi * min(1.0, max(0.0, (t - 0.2) / 0.3)))
    for side in "LR":
        r[f"FOREARM_{side}"] = qxyz(-fl, 0, 0) @ r[f"FOREARM_{side}"]
    pose = LL.pose_from(r)
    zoff = max(0.0, LL.hermite_keys(LBK["KEYS"], t))
    wl = L["wb"].lerp(L["wl"], smooth(t / 0.3))
    wl = clamp_z(pose, wl, BACKG, gap=zoff)
    mz, _ = LL.min_z(LL.fk(pose, wl))
    if mz < 0.0:
        wl.z -= mz
    return wl, pose


def build_land_back():
    L = crash_layout(); n = int(round(LBK["T"] * FPS))
    frames = []
    for i in range(n + 1):
        wl, pose = landback_pose(i / FPS)
        frames.append((wl, pose, {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}))
    root = [[L["R_lb"].x, L["R_lb"].y, 0.0]] * (n + 1)
    ev = [{"t": 0.0, "name": "touchdown"}, {"t": 0.0, "name": "back_hit"}, {"t": 0.30, "name": "back_contact"},
          {"t": LBK["T"], "name": "lie"}]
    return dict(clip="A_LandBack", loop=False, carrier_speed=0.0, frames=frames, root=root, phases=[[0.0, LBK["T"], "ground"]],
                events=ev,
                sidecar={"derived_from": "procedural (heavy-landing machinery, back clamp on the lowest TORSO/WING/CANOPY/HEAD "
                                         "point)", "supine": True,
                         "boundaries_from_rel": ["touchdown", 0.0, "continuous: from A_CrashFallBack (same root plane and "
                                                 "body height; supine) or the end of A_KnockBack (same pose and height)", "same"],
                         "notes_replace": f"Back landing (P44 J9): t 0 = the back touches the ground in A_CrashFallBack's base "
                                          f"pose; slam, a 0.30 m bounce (0.15 s), second contact at 0.30 s, a 0.05 m rebound, still by "
                                          f"0.46 s; arms slam down to the ground (0.24 s), legs drop (0.38 s), head whips back and "
                                          f"settles; ends lying flat on the back (= A_GetUpBack frame 0). Every limb rests on the "
                                          f"ground (settled 3 cm above it); nothing goes below the ground. In place (carrier 0): the "
                                          f"game kills the remaining horizontal speed as a short back slide. Hold the last frame "
                                          f"for the 'lie' phase."})


GUB = dict(T=2.0)


def getup_pose(t, ctx):
    """lying -> sit up with the knees drawn in (feet planted at the idle soles from 0.40 s) -> roll toward the right onto the
    right hand (0.55-1.15 s) -> hips forward over the feet (deep squat) -> stand = A_Idle frame 0 (blend from 1.45 s)"""
    L = crash_layout(); rl, wl0 = L["rl"], L["wl"]; w0, p0 = L["w0"], L["p0"]
    soles = LB.idle_soles()
    k = lambda keys: LL.hermite_keys(keys, t)
    pitch = k([(0.0, -88.0), (0.40, -40.0), (0.70, 14.0), (0.95, 50.0), (1.25, 44.0), (1.50, 24.0), (2.0, LB.IDLE["LEAN"])])
    twist = k([(0.0, 0.0), (0.35, -6.0), (0.70, -30.0), (1.00, -24.0), (1.35, -6.0), (1.6, 0.0), (2.0, 0.0)])
    yaw = k([(0.0, 0.0), (0.50, -8.0), (0.90, -14.0), (1.30, -4.0), (1.6, 0.0), (2.0, 0.0)])
    hy = k([(0.0, wl0.y + S * LL.PIV["TORSO"].y), (0.40, wl0.y + S * LL.PIV["TORSO"].y - 0.35), (0.75, LB.SOLE_Y0 + 2.1),
            (1.10, LB.SOLE_Y0 + 1.05), (1.45, LB.SOLE_Y0 + 0.55), (2.0, w0.y + S * LL.PIV["TORSO"].y)])
    hx = k([(0.0, wl0.x), (0.6, wl0.x - 0.25), (1.1, wl0.x - 0.35), (1.6, w0.x), (2.0, w0.x)])
    hz = k([(0.0, wl0.z + S * LL.PIV["TORSO"].z), (0.40, 1.15), (0.75, 1.15), (1.05, 1.45), (1.45, 2.45), (2.0, w0.z + S * LL.PIV["TORSO"].z)])
    r = dict(rl)
    r["TORSO"] = qxyz(0, 0, yaw) @ qxyz(pitch, 0, twist)
    r["HEAD"] = qxyz(k([(0.0, 6.0), (0.3, 30.0), (0.7, 10.0), (1.0, -18.0), (1.5, -12.0), (2.0, -(LB.IDLE["LEAN"] - 2.0) * 0.8)]), 0, 0)
    # arms: FK keys until the hands plant / after they lift
    armL = qslerp(rl["UPPERARM_L"], qxyz(-70, -20, 0), smooth((t - 0.45) / 0.5))
    r["UPPERARM_L"] = armL; r["FOREARM_L"] = qslerp(rl["FOREARM_L"], qxyz(-45, 0, 0), smooth((t - 0.45) / 0.5))
    r["UPPERARM_R"] = qslerp(rl["UPPERARM_R"], qxyz(-40, 30, 0), smooth((t - 0.2) / 0.4))
    r["FOREARM_R"] = qslerp(rl["FOREARM_R"], qxyz(-20, 0, 0), smooth((t - 0.2) / 0.4))
    pose = LL.pose_from(r)
    wloc = Vector((hx, hy, hz)) - S * LL.PIV["TORSO"]
    info = {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}, "hand": False}
    # legs: lying FK -> feet drawn in along the ground -> planted flat at the idle soles from 0.40 s
    wf = smoother((t - 0.05) / 0.35)
    if "lie_ank" not in ctx:                                            # the lying feet: ankle world + world sole pitch
        Ml = LL.fk(LL.pose_from(rl), wl0); ctx["lie_ank"] = {}
        for side in "LR":
            fy_, fp_, fr_ = LL.ypr(Ml[f"FOOT_{side}"].to_quaternion())
            ctx["lie_ank"][side] = (Ml[f"FOOT_{side}"].translation.copy(), fp_)
    for side in "LR":
        fy = LB.FOOT_OUT if side == "L" else -LB.FOOT_OUT
        a0, p0_ = ctx["lie_ank"][side]
        a1 = LL.ankle_flat(soles[side], fy)
        ank = a0.lerp(a1, wf); ank.z = max(ank.z, a1.z) if wf > 0.5 else ank.z
        ank.z += 0.35 * math.sin(math.pi * wf)                         # the heel lifts a little while the knee comes up
        fp = lerp(p0_, 0.0, wf)
        info["planted"][side] = info["flat"][side] = wf >= 1.0
        hip = LL.hip_world(pose, side, wloc)
        pole = LL.knee_pole(side, hip, ank, planted=wf >= 1.0)
        if wf < 1.0:
            pole = (pole + Vector((0.3 if side == "L" else -0.3, 0, 1.0 - wf))).normalized()
        LL.solve_leg(pose, side, ank, fp, wloc, foot_yaw=lerp(0.0, fy, wf), pole=pole)
    # right hand plant 0.55-1.15 s (to the right of the hips, a little forward), left hand pushes behind 0.15-0.55 s
    if "handR" not in ctx and not ctx.get("nohand"):
        wq, pq, _ = getup_pose(0.58, {"nohand": True, "lie_ank": ctx.get("lie_ank")})
        sh = LL.fk(pq, wq)["UPPERARM_R"].translation
        ctx["handR"] = (sh.x - 0.9, sh.y + 0.2)
    for side, (ta, tb), cxy in (("R", (0.50, 0.80), ctx.get("handR")), ("L", (0.12, 0.55), (wl0.x + 2.4, wl0.y + 1.0))):
        if ctx.get("nohand"):
            break
        if ta - 0.15 < t < tb + 0.25:
            ik = dict(pose)
            LB.hand_plant(ik, wloc, side, cxy, qypr(yaw - (40 if side == "R" else -140), -10.0, 0.0))
            w = smooth((t - (ta - 0.15)) / 0.15) * (1 - smooth((t - tb) / 0.25))
            for g in (f"UPPERARM_{side}", f"FOREARM_{side}", f"HAND_{side}"):
                pose[g] = (pose[g][0], qslerp(pose[g][1], ik[g][1], w))
            info["hand"] = info["hand"] or (ta <= t <= tb)
    # blend everything above the legs into A_Idle frame 0, legs planted on the idle soles
    wb = smoother((t - 1.45) / 0.55)
    if wb > 0:
        for g in LL.ORDER:
            if not g.startswith(("THIGH", "SHIN", "FOOT")):
                pose[g] = (pose[g][0], qslerp(pose[g][1], p0[g][1], wb))
        wloc = wloc.lerp(w0, wb)
        LB.plant_legs(pose, wloc, soles)
    # nothing below the ground while sitting: lift the body (never pull it down)
    if t < 1.0:
        mz, _ = LL.min_z(LL.fk(pose, wloc), NOFEET)
        if mz < 0.0:
            wloc.z -= mz
            if wf >= 1.0:
                LB.plant_legs(pose, wloc, soles)
    return wloc, pose, info


def build_getup_back():
    L = crash_layout(); n = int(round(GUB["T"] * FPS)); ctx = {}
    frames = [getup_pose(i / FPS, ctx) for i in range(n + 1)]
    frames[-1] = (L["w0"], {g: L["p0"][g] for g in LL.ORDER}, frames[-1][2])
    root = line_root(L["R_lb"], L["R_id"], n + 1)
    T = GUB["T"]; v = -(L["R_id"].y - L["R_lb"].y) / T
    ev = [{"t": 0.0, "name": "getup_start"}, {"t": 0.40, "name": "plant", "side": "L"}, {"t": 0.40, "name": "plant", "side": "R"},
          {"t": 0.50, "name": "hand_plant", "side": "R"}, {"t": 0.80, "name": "hand_lift", "side": "R"},
          {"t": 0.85, "name": "getup"}, {"t": 1.6, "name": "run_ok"}, {"t": 1.6, "name": "can_move"}, {"t": T, "name": "stand"}]
    return dict(clip="A_GetUpBack", loop=False, carrier_speed=round(v, 4), frames=frames, root=root,
                phases=[[0.0, T, "ground"]], events=ev,
                sidecar={"derived_from": "procedural (no Tripo preset contains a get-up; film leg IK, arm IK hand plants)",
                         "supine": True, "can_move_t": 1.6,
                         "notes_replace": f"Get-up from the back (P44 J9): from A_LandBack's last frame (lying flat, head toward "
                                          f"+Y): curls up with the knees drawn in (heels slide, feet flat at the A_Idle soles from "
                                          f"0.40 s, held there to the end), sits up on the left hand behind, rolls toward the right "
                                          f"onto the right hand (plant 0.50-0.80 s), drives the hips forward over the feet (deep "
                                          f"squat) and stands; everything blends into A_Idle frame 0 from 1.45 s and the last frame "
                                          f"IS A_Idle's first. Event getup at 0.85 s (the feet take the weight, the hips leave the ground); "
                                          f"run_ok / can_move at 1.6 s (blend into walk / run if the stick is held). "
                                          f"Carrier: the root moves in a straight line from A_LandBack's root (under the lying "
                                          f"centroid) to A_Idle's root, {abs(v * T):.2f} m forward over {T} s (carrier_speed {v:.3f} "
                                          f"m/s along the actor forward)."})


KNB = dict(T=1.2, T_LIFT=0.42)


def knock_pose(t):
    """hit stagger (head snaps back, arms fling up, torso arches) -> the body topples backward about the heels -> airborne
    -> reaches A_LandBack frame 0 (pose and height) at T"""
    L = crash_layout(); w0, p0 = L["w0"], L["p0"]; soles = LB.idle_soles()
    p = KNB
    k = lambda keys: LL.hermite_keys(keys, t)
    r = {g: p0[g][1] for g in LL.ORDER}
    hb = k([(0.0, 0.0), (0.10, -32.0), (0.30, -18.0), (0.6, 10.0), (p["T"], 28.0)])
    arm = smooth(t / 0.22)
    for side, sg in (("L", 1), ("R", -1)):
        r[f"UPPERARM_{side}"] = qslerp(p0[f"UPPERARM_{side}"][1], qxyz(-70, -35 * sg, 0), arm)
        r[f"FOREARM_{side}"] = qslerp(p0[f"FOREARM_{side}"][1], qxyz(-55, 0, 0), arm)
    if t <= p["T_LIFT"]:
        # rigid topple about the heel line: the whole standing body (legs included) pitched back by th
        th = k([(0.0, 0.0), (0.12, -6.0), (p["T_LIFT"], -26.0)])
        r["TORSO"] = qxyz(th, 0, 0) @ p0["TORSO"][1]
        r["HEAD"] = qxyz(hb, 0, 0) @ p0["HEAD"][1]
        pose = LL.pose_from(r)
        M0 = LL.fk(LL.pose_from({g: p0[g][1] for g in LL.ORDER}), w0)
        heel0 = 0.5 * (LL.foot_corners_world(M0, "L")[1] + LL.foot_corners_world(M0, "R")[1])
        M1 = LL.fk(pose, w0)
        heel1 = 0.5 * (LL.foot_corners_world(M1, "L")[1] + LL.foot_corners_world(M1, "R")[1])
        wl = w0 + (heel0 - heel1)
        pl = t < 0.12
        return wl, pose, {"planted": {"L": pl, "R": pl}, "flat": {"L": pl, "R": pl}}
    # airborne: from the lift-off pose (and its velocity) to A_LandBack frame 0
    if "lift" not in CRASH:
        a = knock_pose(p["T_LIFT"]); b = knock_pose(p["T_LIFT"] - 1.0 / FPS)
        CRASH["lift"] = (a[0], {g: a[1][g][1] for g in LL.ORDER}, (a[0] - b[0]) * FPS)
    wa, ra, va = CRASH["lift"]
    wb_, rb = L["wb"], L["rb"]
    u = (t - p["T_LIFT"]) / (p["T"] - p["T_LIFT"]); h = p["T"] - p["T_LIFT"]
    wl = wa * (2 * u ** 3 - 3 * u ** 2 + 1) + va * h * (u ** 3 - 2 * u ** 2 + u) + wb_ * (-2 * u ** 3 + 3 * u ** 2) + \
        Vector((0, 0, -9.0)) * h * (u ** 3 - u ** 2)
    w = smoother(u)
    r2 = {g: qslerp(ra[g], rb[g], w) for g in LL.ORDER}
    r2["HEAD"] = qslerp(ra["HEAD"], rb["HEAD"], smooth(u))
    pose = LL.pose_from(r2)
    mz, _ = LL.min_z(LL.fk(pose, wl))
    if mz < 0.0 and u < 1.0:
        wl.z -= mz
    return wl, pose, {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}


def build_knock_back():
    L = crash_layout(); n = int(round(KNB["T"] * FPS))
    frames = [knock_pose(i / FPS) for i in range(n + 1)]
    frames[-1] = (L["wb"], LL.pose_from(L["rb"]), frames[-1][2])
    root = line_root(L["R_id"], L["R_lb"], n + 1)
    v = -(L["R_lb"].y - L["R_id"].y) / KNB["T"]
    ev = [{"t": 0.0, "name": "hit"}, {"t": KNB["T_LIFT"], "name": "liftoff"}, {"t": KNB["T"], "name": "back_touchdown"}]
    return dict(clip="A_KnockBack", loop=False, carrier_speed=round(v, 4), frames=frames, root=root,
                phases=[[0.0, KNB["T_LIFT"], "ground"], [KNB["T_LIFT"], KNB["T"], "air"]], events=ev,
                sidecar={"derived_from": "procedural (stagger keys after v1.0 hit_to_head's head snap; topple about the heels)",
                         "supine_end": True,
                         "notes_replace": f"Knock-back (P44 J5 5.4): starts on A_Idle frame 0; the hit snaps the head back "
                                          f"(-32 deg at 0.10 s), arms fling up, the whole body topples backward about the heel line "
                                          f"(-26 deg by {KNB['T_LIFT']} s), lifts off and falls onto its back, reaching A_LandBack "
                                          f"frame 0 (same pose, same height) at {KNB['T']} s = the back touchdown: switch to "
                                          f"A_LandBack there. Carrier: the root moves in a straight line from A_Idle's root to "
                                          f"A_LandBack's root, {abs(v * KNB['T']):.2f} m BACKWARD (carrier_speed {v:.3f} m/s, negative "
                                          f"= backward along the actor forward). The 'air' phase here is not a fall mode: the game "
                                          f"plays the clip to its end on the ground."})


# ================================================================================================ Tripo full-body mapping (P44)
def preset_world(pre, tn):
    """{group: world Quaternion} of a preset at native time tn (chain frame; our rest = the Tripo bind pose of the same
    robot mesh) with our TORSO = 50 % slerp of the preset Pelvis and Spine02 (the robot has no CHEST group; SPEC v3 5.5)"""
    W = {g: pre.q("world_quat", g, tn) for g in pre.d["world_quat"]}
    W["TORSO"] = qslerp(W["TORSO"], W["CHEST"], 0.5)
    for g in ("CANOPY", "WING_L", "WING_R"):
        W[g] = W["TORSO"]
    return W


def world_to_local(W):
    r = {}
    for g in LL.ORDER:
        p = LL.PAR[g]
        r[g] = W[g] if p is None else (W[p].inverted() @ W[g])
    return r


def preset_full(pre, tn, origin):
    """(wloc, local rots) of a preset frame on our rig: rotations as above, the body carried by the preset's own TORSO-pivot
    track (torso_pivot_chain x 8 m) minus `origin` (xy of the clip's first frame), raw (no foot lock / ground clamp)"""
    W = preset_world(pre, tn)
    tp = pre.v("torso_pivot_chain", tn)
    wloc = S * (tp - LL.PIV["TORSO"]) - Vector((origin.x, origin.y, -4.0))   # chain soles z -0.5 -> ground 0
    return wloc, world_to_local(W)


def mirror_frame(wloc, rots):
    return Vector((-wloc.x, wloc.y, wloc.z)), {g: qmir(rots[MIR[g]]) for g in LL.ORDER}


def raw_preset_frames(pre_name, a, b, K, mirror=False):
    """[wloc, rots] per 120 fps frame of preset native window [a, b] played K x slower (Froude-style), optional mirror"""
    pre = preset(pre_name); o = S * pre.v("torso_pivot_chain", a)
    n = int(round((b - a) * K * FPS)); out = []
    for i in range(n + 1):
        w, r = preset_full(pre, a + i / FPS / K, o)
        if mirror:
            w, r = mirror_frame(w, r)
        out.append([w, r])
    return out


def _intervals(flags, min_len=0):
    iv, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and flags[j + 1]:
                j += 1
            if j - i + 1 >= min_len:
                iv.append((i, j))
            i = j + 1
        else:
            i += 1
    return iv


def lock_feet(raw, h_on=0.07, v_on=0.8, edge=0.06):
    """ground clamp (the lower foot's lowest point -> 0, smoothed over 0.25 s) + foot plants: a foot whose lowest point is
    < h_on above the ground and moving < v_on m/s is planted; each planted interval is locked flat at its mean ankle xy and
    yaw with the film leg IK (knee pole rule), eased in/out over `edge` s. Returns frames (wloc, pose, info)."""
    n = len(raw); info = []
    for w, r in raw:
        M = LL.fk(LL.pose_from(r), w); d = {}
        for sd in "LR":
            mz, _ = LL.min_z(M, [f"FOOT_{sd}"])
            d[sd] = (mz, M[f"FOOT_{sd}"].translation.copy(), LL.ypr(M[f"FOOT_{sd}"].to_quaternion())[0])
        info.append(d)
    low = np.array([min(d["L"][0], d["R"][0]) for d in info])
    k = int(0.25 * FPS); pad = np.pad(low, k, mode="edge"); sm = np.convolve(pad, np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
    sm = np.minimum(sm, low)                                             # never leave a foot below the ground
    frames = [(raw[i][0] - Vector((0, 0, float(sm[i]))), LL.pose_from(raw[i][1]),
               {"planted": {"L": False, "R": False}, "flat": {"L": False, "R": False}}) for i in range(n)]
    ne = max(1, int(round(edge * FPS)))
    plans = []
    for sd in "LR":
        z = np.array([info[i][sd][0] - sm[i] for i in range(n)])
        p = np.array([list(info[i][sd][1]) for i in range(n)])
        v = np.zeros(n); v[1:] = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) * FPS; v[0] = v[1] if n > 1 else 0
        c = (z < h_on) & (v < v_on)
        for i0, i1 in _intervals(list(c), min_len=int(0.08 * FPS)):
            ax = float(p[i0:i1 + 1, 0].mean()); ay = float(p[i0:i1 + 1, 1].mean())
            yaw = float(np.mean([info[i][sd][2] for i in range(i0, i1 + 1)]))
            plans.append((sd, i0, i1, Vector((ax, ay, LL.ANKLE_H * S)), yaw))
    # lower the body where a locked ankle is out of reach (<= 0.985 of the leg), smoothed so the drop never pops
    drop = np.zeros(n)
    for sd, i0, i1, ank, yaw in plans:
        for i in range(i0, i1 + 1):
            wl, pose, _ = frames[i]
            if LB.reach_ratio(sd, ank, wl, pose["TORSO"][1]) <= 0.985:
                continue
            lo, hi = 0.0, 3.0
            for _ in range(24):
                mid = 0.5 * (lo + hi)
                if LB.reach_ratio(sd, ank, wl - Vector((0, 0, mid)), pose["TORSO"][1]) <= 0.985:
                    hi = mid
                else:
                    lo = mid
            drop[i] = max(drop[i], hi)
    if drop.max() > 0:
        k2 = int(0.12 * FPS)
        mx = np.array([drop[max(0, i - k2):i + k2 + 1].max() for i in range(n)])
        pad = np.pad(mx, k2, mode="edge"); dsm = np.convolve(pad, np.ones(2 * k2 + 1) / (2 * k2 + 1), mode="valid")
        dsm = np.maximum(dsm, drop)
        frames = [(frames[i][0] - Vector((0, 0, float(dsm[i]))), frames[i][1], frames[i][2]) for i in range(n)]
    for sd in "LR":
        z = np.array([info[i][sd][0] - sm[i] for i in range(n)])
        p = np.array([list(info[i][sd][1]) for i in range(n)])
        v = np.zeros(n); v[1:] = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1) * FPS; v[0] = v[1] if n > 1 else 0
        c = (z < h_on) & (v < v_on)
        for i0, i1 in _intervals(list(c), min_len=int(0.08 * FPS)):
            ax = float(p[i0:i1 + 1, 0].mean()); ay = float(p[i0:i1 + 1, 1].mean())
            yaw = float(np.mean([info[i][sd][2] for i in range(i0, i1 + 1)]))
            ank = Vector((ax, ay, LL.ANKLE_H * S))
            for i in range(max(0, i0 - ne), min(n, i1 + ne + 1)):
                wl, pose, inf = frames[i]
                raw_q = {g: pose[g][1] for g in (f"THIGH_{sd}", f"SHIN_{sd}", f"FOOT_{sd}")}
                hip = LL.hip_world(pose, sd, wl)
                LL.solve_leg(pose, sd, ank, 0.0, wl, foot_yaw=yaw, pole=LL.knee_pole(sd, hip, ank, planted=True))
                w = 1.0 if i0 <= i <= i1 else smooth(1.0 - (i0 - i) / ne) if i < i0 else smooth(1.0 - (i - i1) / ne)
                if w < 1.0:
                    for g, q in raw_q.items():
                        pose[g] = (pose[g][0], qslerp(q, pose[g][1], w))
                if i0 <= i <= i1:
                    inf["planted"][sd] = inf["flat"][sd] = True
    # a swing foot never goes through the ground: lift its ankle by the penetration (IK, same world foot yaw / pitch)
    for i in range(n):
        wl, pose, inf = frames[i]
        for sd in "LR":
            if inf["planted"][sd]:
                continue
            M = LL.fk(pose, wl)
            mz, _ = LL.min_z(M, [f"FOOT_{sd}", f"SHIN_{sd}"])
            if mz >= 0.01:
                continue
            fy, fp, _ = LL.ypr(M[f"FOOT_{sd}"].to_quaternion())
            ank = M[f"FOOT_{sd}"].translation + Vector((0, 0, 0.01 - mz))
            hip = LL.hip_world(pose, sd, wl)
            for _ in range(3):
                LL.solve_leg(pose, sd, ank, fp, wl, foot_yaw=fy, pole=LL.knee_pole(sd, hip, ank, planted=False))
                mz2, _ = LL.min_z(LL.fk(pose, wl), [f"FOOT_{sd}", f"SHIN_{sd}"])
                if mz2 >= 0.0:
                    break
                ank = ank + Vector((0, 0, 0.01 - mz2))
    return frames


def reach_peak(frames, side, axis=(0, -1, 0), t_lo=0.0, t_hi=99.0):
    """time of the hand's farthest reach along a world axis (relative to the TORSO pivot): the punch's hit"""
    best, bt = -1e9, 0.0
    ax = Vector(axis)
    for i, (w, pose, _) in enumerate(frames):
        t = i / FPS
        if not (t_lo <= t <= t_hi):
            continue
        M = LL.fk(pose, w)
        W = LL.group_pts_world(M, f"HAND_{side}")
        rel = W - np.array(list(M["TORSO"].translation))
        d = float((rel @ np.array(list(ax))).max())
        if d > best:
            best, bt = d, t
    return round(bt, 4), best


PUNCH = {  # clip: (preset, native window, K, mirror, punching side, hit axis, damage note)
    "A_PunchJab_L": ("v10_box_01", (0.38, 1.10), 1.32, False, "L", (0, -1, 0)),
    "A_PunchCross_R": ("v10_box_02", (1.60, 2.06), 1.32, False, "R", (0, -1, 0)),
    "A_PunchHook_R": ("v10_box_02", (0.95, 1.56), 1.32, False, "R", (0.5, -1, 0)),
    "A_KickFront_R": ("v10_front_kick_01", (0.45, 1.95), 1.32, False, "R", (0, -1, 0)),
}


def build_punch(name):
    pre_name, (a, b), K, mir, side, axis = PUNCH[name]
    frames = lock_feet(raw_preset_frames(pre_name, a, b, K, mir))
    T = (len(frames) - 1) / FPS
    if name.startswith("A_Kick"):
        # the kicking foot's reach (FOOT group) instead of the hand
        best, bt = -1e9, 0.0
        for i, (w, pose, _) in enumerate(frames):
            M = LL.fk(pose, w); W = LL.group_pts_world(M, f"FOOT_{side}")
            d = float((W - np.array(list(M["TORSO"].translation)))[:, 1].min() * -1)
            if d > best:
                best, bt = d, i / FPS
        hit, reach = round(bt, 4), best
        limb = f"FOOT_{side}"
    else:
        hit, reach = reach_peak(frames, side, axis)
        limb = f"HAND_{side}"
    ev = [{"t": 0.0, "name": "windup", "side": side}, {"t": round(max(0.0, hit - 0.12), 4), "name": "whoosh", "side": side},
          {"t": hit, "name": "hit", "side": side}, {"t": round(min(T, hit + 0.35), 4), "name": "recover", "side": side}]
    for sd in "LR":
        for i0, i1 in _intervals([f[2]["planted"][sd] for f in frames]):
            if i0 > 0:
                ev.append({"t": round(i0 / FPS, 4), "name": "footstep", "side": sd})
    ev.sort(key=lambda e: e["t"])
    task = "e4e85f10" if pre_name.startswith("v10_") else "c4f95307"
    return dict(clip=name, loop=False, carrier_speed=0.0, frames=frames, phases=[[0.0, round(T, 5), "ground"]], events=ev,
                sidecar={"derived_from": f"Tripo preset:biped:{pre_name[4:]} (v1.0 rig 3493ffda, task {task}) native "
                                         f"{a:.2f}-{b:.2f} s, x{K} slower" + (", mirrored" if mir else ""),
                         "layer": "full", "hit_limb": limb, "hit_t": hit, "hit_reach_m": round(reach, 3),
                         "notes_replace": f"{name} (P44 J5): full body from Tripo preset:biped:{pre_name[4:]} (native "
                                          f"{a:.2f}-{b:.2f} s, played x{K} slower = SPEC v3 5.5's x1.6 speed-up of the x2.11 "
                                          f"Froude slow-down): TORSO = 50 % of the preset Pelvis + Spine02, every group the "
                                          f"preset's world rotation (our rest = the Tripo bind pose of the same mesh), the body "
                                          f"carried by the preset's own pelvis track, ground clamp on the lower foot, foot plants "
                                          f"locked flat by the film leg IK (foot_flat). Event 'hit' at {hit:.3f} s = the {limb}'s "
                                          f"farthest reach ({reach:.2f} m ahead of the TORSO pivot); 'whoosh' 0.12 s before, "
                                          f"'recover' 0.35 s after (combo window). Starts and ends in the preset's guard stance: "
                                          f"crossfade from idle / run in, out to idle. In place (carrier 0): the game lunges."})


HURT = {  # clip: (preset, window, K, mirror)
    "A_HurtFlinch_F": ("v10_hit_to_head", (0.0, 1.30), 1.32, False),
    "A_HurtFlinch_L": ("v10_hit_to_side", (0.0, 1.23), 1.32, False),   # the preset: hit from the robot's LEFT (bends right)
    "A_HurtFlinch_R": ("v10_hit_to_side", (0.0, 1.23), 1.32, True),
}
UPPER = ("TORSO", "HEAD", "CANOPY", "WING_L", "WING_R") + ARMS


def build_hurt(name):
    """upper body = A_Idle frame 0 + the preset's world deltas from its own first frame (x0.8); legs planted on the idle soles;
    a small pelvis offset (30 % of the preset's TORSO-pivot motion). Frame 0 == A_Idle frame 0, so it works as an additive
    layer (reference = frame 0) or as an override on the upper-body mask."""
    pre_name, (a, b), K, mir = HURT[name]
    pre = preset(pre_name); w0, p0, _ = LB.idle0()
    M0 = LL.fk(p0, w0); IW = {g: M0[g].to_quaternion() for g in LL.ORDER}
    W0 = preset_world(pre, a); tp0 = pre.v("torso_pivot_chain", a)
    n = int(round((b - a) * K * FPS)); frames = []
    for i in range(n + 1):
        tn = a + i / FPS / K
        W = preset_world(pre, tn)
        Wd = {}
        for g in UPPER:
            dq = W[g] @ W0[g].inverted()
            if mir:
                dq = qmir(W[MIR[g]] @ W0[MIR[g]].inverted())
            Wd[g] = qscale(dq, 0.8) @ IW[g]
        for g in LL.ORDER:
            if g not in Wd:
                Wd[g] = IW[g]
        rots = world_to_local(Wd)
        pose = LL.pose_from(rots)
        dp = S * (pre.v("torso_pivot_chain", tn) - tp0) * 0.3
        if mir:
            dp.x = -dp.x
        wl = w0 + Vector((dp.x, dp.y, min(0.0, dp.z)))
        LB.plant_legs(pose, wl, LB.idle_soles())
        frames.append((wl, pose, {"planted": {"L": True, "R": True}, "flat": {"L": True, "R": True}}))
    T = (len(frames) - 1) / FPS
    # peak of the reaction: largest TORSO + HEAD deviation from frame 0
    dev = [max(LL.qangle(frames[i][1]["TORSO"][1], frames[0][1]["TORSO"][1]), LL.qangle(frames[i][1]["HEAD"][1], frames[0][1]["HEAD"][1])) for i in range(len(frames))]
    ip = int(np.argmax(dev))
    hit_from = {"A_HurtFlinch_F": "front (head)", "A_HurtFlinch_R": "the robot's right", "A_HurtFlinch_L": "the robot's left"}[name]
    return dict(clip=name, loop=False, carrier_speed=0.0, frames=frames, phases=[[0.0, round(T, 5), "ground"]],
                events=[{"t": 0.0, "name": "hit"}, {"t": round(ip / FPS, 4), "name": "flinch_peak"}],
                sidecar={"derived_from": f"Tripo preset:biped:{pre_name[4:]} (v1.0 rig 3493ffda, task "
                                         f"{'e4e85f10' if 'head' in pre_name else 'cfc68ce8'})" + (", mirrored" if mir else ""),
                         "layer": "upper", "additive_ref": "frame 0 (== A_Idle frame 0)", "hit_from": hit_from,
                         "notes_replace": f"{name} (P44 J5 5.4): hit reaction from {hit_from}. Upper body (TORSO, HEAD, arms, "
                                          f"wings, canopy) = A_Idle frame 0 + 80 % of Tripo preset:biped:{pre_name[4:]}'s world "
                                          f"rotation deltas from its first frame (native {a:.2f}-{b:.2f} s, x{K} slower"
                                          + (", mirrored L/R" if mir else "") + f"); legs planted on the idle soles (IK) with 30 % "
                                          f"of the preset's pelvis motion. Peak {dev[ip]:.1f} deg at {ip / FPS:.2f} s. Frame 0 IS "
                                          f"A_Idle frame 0: use it as an additive upper-body layer (reference = frame 0) or as an "
                                          f"override on the upper-body mask; the player never staggers on blaster / gun hits."})


# ---------------------------------------------------------------------------------------------- shooting (arm blaster, right)
def aim_pose(t, ctx):
    """A_Idle frame 0 legs; torso turned 14 deg left so the right shoulder leads, right arm straight forward at shoulder height
    (arm IK, wrist on the shoulder's forward line), left fist in a guard; breathing sway on a 2 s loop"""
    w0, p0, _ = LB.idle0()
    w = 2 * math.pi * t / 2.0
    r = {g: p0[g][1] for g in LL.ORDER}
    r["TORSO"] = qypr(14.0 + 0.6 * math.sin(w), LB.IDLE["LEAN"] + 0.4 * math.sin(2 * w), 0.5 * math.sin(w + 0.5))
    r["HEAD"] = qypr(-14.0, -1.0, 0.0)
    r["UPPERARM_L"] = qxyz(-48, -12, 0); r["FOREARM_L"] = qxyz(-95, 0, 0); r["HAND_L"] = qxyz(-10, 0, 0)
    pose = LL.pose_from(r)
    wl = Vector((w0.x, w0.y, w0.z - 0.03 + 0.01 * math.sin(2 * w)))
    M = LL.fk(pose, wl)
    sh = M["UPPERARM_R"].translation
    reach = (LL.ARM["R"]["L1"] + LL.ARM["R"]["L2"]) * S * 0.985
    aim = Vector((0.0, -1.0, 0.0))
    wrist = sh + aim * reach + Vector((0.0, 0.0, 0.12 + 0.03 * math.sin(w)))
    hand_q = qypr(0.0, -90.0, 0.0)                        # the hand's long axis points forward (blaster line)
    LL.arm_ik(pose, "R", wrist, Vector((-0.6, 0.3, -1.0)), hand_q, wl)
    LB.plant_legs(pose, wl, LB.idle_soles())
    return wl, pose, {"planted": {"L": True, "R": True}, "flat": {"L": True, "R": True}}


def build_shoot_aim():
    T = 2.0; n = int(round(T * FPS)); ctx = {}
    frames = [aim_pose(i / FPS, ctx) for i in range(n + 1)]
    frames[-1] = frames[0]
    M = LL.fk(frames[0][1], frames[0][0])
    fwd = M["HAND_R"].to_quaternion().to_matrix() @ Vector((0, 0, -1))
    return dict(clip="A_ShootAim_R", loop=True, carrier_speed=0.0, frames=frames, phases=[[0.0, T, "ground"]], events=[],
                sidecar={"derived_from": "procedural (arm IK). Tripo preset:shoot (v2.5, task c4f95307) is a kneeling LEFT-arm "
                                         "aim held for 9 s: used only as a reference for the straight aiming arm",
                         "layer": "upper", "aim_axis": "the right forearm / hand point along the actor forward (+X in UE)",
                         "notes_replace": "A_ShootAim_R (P44 J5 5.3): the arm-blaster aim, a 2.0 s breathing loop. Upper body: the "
                                          "torso turned 14 deg to the left so the right shoulder leads, the RIGHT arm straight "
                                          "forward at shoulder height (arm IK; FOREARM_R / HAND_R along the actor forward, the "
                                          "Muzzle_R socket line), the left fist up in a guard, the head turned back to the front. "
                                          "Legs = A_Idle frame 0 planted. Use on the upper-body mask; the game adds its own TORSO "
                                          "yaw twist toward the aim (yaw only, never roll). Hip fire while running: the same arm "
                                          "pose over the run's legs."})


def build_shoot_recoil():
    T = 0.30; n = int(round(T * FPS)); frames = []
    w0, base, _ = aim_pose(0.0, {})
    for i in range(n + 1):
        t = i / FPS
        k = (t / 0.035) if t < 0.035 else math.exp(-(t - 0.035) / 0.07) * (1.0 - smooth((t - 0.22) / 0.08))
        pose = {g: base[g] for g in LL.ORDER}
        for g, (ax, amt) in (("UPPERARM_R", ("x", 6.0)), ("FOREARM_R", ("x", 5.0)), ("HAND_R", ("x", 4.0)), ("TORSO", ("x", -1.5))):
            q = qxyz(amt * k, 0, 0)
            pose[g] = (pose[g][0], (q @ pose[g][1]) if g != "TORSO" else (pose[g][1] @ qxyz(-1.5 * k, 0, 1.2 * k)))
        pose = dict(pose)
        wl = w0 + Vector((0, 0.06 * k, 0))
        LB.plant_legs(pose, wl, LB.idle_soles())
        frames.append((wl, pose, {"planted": {"L": True, "R": True}, "flat": {"L": True, "R": True}}))
    return dict(clip="A_ShootRecoil_R", loop=False, carrier_speed=0.0, frames=frames, phases=[[0.0, T, "ground"]],
                events=[{"t": 0.0, "name": "fire", "side": "R"}, {"t": 0.035, "name": "recoil_peak", "side": "R"}],
                sidecar={"derived_from": "procedural", "layer": "upper", "additive_ref": "frame 0 (== A_ShootAim_R frame 0)",
                         "notes_replace": "A_ShootRecoil_R (P44 J5 5.3): one blaster shot's kick, ADDITIVE on the upper body "
                                          "(reference = frame 0 = A_ShootAim_R frame 0): the right arm kicks up (upper arm 6, forearm "
                                          "5, hand 4 deg) in 0.035 s and decays (70 ms), the torso rocks back 1.5 deg and turns 1.2 "
                                          "deg, the body 6 cm back; back to frame 0 by 0.30 s (6 shots/s = one per 0.167 s: restart "
                                          "it per shot)."})


# ---------------------------------------------------------------------------------------------- turn in place (Tripo turn)
TURN = {"A_TurnInPlace_R180": (-1, 180.0), "A_TurnInPlace_L180": (1, 180.0), "A_TurnInPlace_R90": (-1, 90.0),
        "A_TurnInPlace_L90": (1, 90.0)}


def build_turn(name):
    sign, ang = TURN[name]
    a, b, K = 1.0, 2.3, 1.32
    raw = raw_preset_frames("turn", a, b, K, mirror=(sign > 0))         # the preset turns RIGHT (yaw -185 deg)
    yaws = [LL.ypr(r["TORSO"])[0] for _, r in raw]
    yaws = list(np.degrees(np.unwrap(np.radians(yaws))))
    y0 = yaws[0]; ye = yaws[-1] - y0
    k = ang / abs(ye)
    c = raw[0][0] + S * LL.PIV["TORSO"]
    for i, (w, r) in enumerate(raw):
        dz = (k - 1.0) * (yaws[i] - y0) - y0                            # also face the actor forward at the start
        Rz = Quaternion(Vector((0, 0, 1)), math.radians(dz))
        piv = w + S * LL.PIV["TORSO"]
        piv2 = c + Rz.to_matrix() @ (piv - c)
        raw[i][0] = piv2 - S * LL.PIV["TORSO"]
        raw[i][1] = dict(r); raw[i][1]["TORSO"] = Rz @ r["TORSO"]
    frames = lock_feet(raw)
    T = (len(frames) - 1) / FPS
    track = [[round(i / FPS, 4), round(-k * (yaws[i] - y0), 2)] for i in range(0, len(raw), 6)]   # UE yaw sign
    ev = []
    for sd in "LR":
        for i0, i1 in _intervals([f[2]["planted"][sd] for f in frames]):
            if i0 > 0:
                ev.append({"t": round(i0 / FPS, 4), "name": "footstep", "side": sd})
    ev.sort(key=lambda e: e["t"])
    side = "left" if sign > 0 else "right"
    return dict(clip=name, loop=False, carrier_speed=0.0, frames=frames, phases=[[0.0, round(T, 5), "ground"]], events=ev,
                sidecar={"derived_from": "Tripo preset:turn (v2.5 rig 91578ad7, task c4f95307) native 1.0-2.3 s, x1.32 slower"
                                         + (", mirrored" if sign > 0 else "") + (f", body yaw scaled x{k:.3f}" if abs(k - 1) > 1e-3 else ""),
                         "end_body": {"pitch_deg": 0.0, "roll_deg": 0.0, "yaw_deg": round(-sign * ang, 1),
                                      "convention": "UE FRotator yaw of the body at the clip end relative to its start (UE yaw "
                                                    "+ = clockwise from above = a RIGHT turn); add it to the actor yaw when the "
                                                    "clip ends"},
                         "yaw_track_deg": track, "layer": "full",
                         "notes_replace": f"{name} (P44 J1): turn in place {ang:.0f} deg to the {side} by stepping, from Tripo "
                                          f"preset:turn (a 185 deg right turn; native 1.0-2.3 s, x1.32 slower"
                                          + (", mirrored" if sign > 0 else "") + f", every frame's body yaw scaled so the turn ends "
                                          f"at exactly {ang:.0f} deg). The body turns INSIDE the clip (root keyed identity, actor "
                                          f"not rotated); at the end add end_body.yaw_deg to the actor yaw and continue with A_Idle. "
                                          f"Feet planted flat by the film leg IK between steps (foot_flat); yaw_track_deg = the "
                                          f"body yaw over time, UE sign (for a game that prefers to rotate the actor instead)."})


# ---------------------------------------------------------------------------------------------- R3 forward tuck roll (J8)
TUCK = dict(TR=0.75)                      # contact point ~still on the ground at the film carrier speed (measured)


def car_line(t):
    F = film_roll(); tt = F["t"]; c = F["car"]
    a = Vector(list(c[0])); b = Vector(list(c[-1]))
    return a + (b - a) * (t / tt[-1])


def tuck_rots(sg_unused=None):
    r = {"HEAD": qxyz(38, 0, 0), "CANOPY": Quaternion(), "WING_L": qxyz(6, 0, 0), "WING_R": qxyz(6, 0, 0)}
    for side, sg in (("L", 1), ("R", -1)):
        r[f"UPPERARM_{side}"] = qxyz(-72, -14 * sg, 0); r[f"FOREARM_{side}"] = qxyz(-100, 0, 0); r[f"HAND_{side}"] = qxyz(-20, 0, 0)
        r[f"THIGH_{side}"] = qxyz(-112, 0, 6 * sg); r[f"SHIN_{side}"] = qxyz(128, 0, 0); r[f"FOOT_{side}"] = qxyz(-22, 0, 0)
    return r


def build_roll_tuck():
    F = film_roll(); TR = TUCK["TR"]; t_in, t_out_film = ROLL_CHAIN
    t_out = t_in + TR; dlt = t_out - t_out_film
    T = F["t"][-1] + dlt; n = int(round(T * FPS))
    wA, qA = film_at(t_in); wB0, qB = film_at(t_out_film)
    wB = wB0 + (car_line(t_out) - car_line(t_out_film))
    cA = LL.centroid(LL.fk(LL.pose_from(qA), wA)); cB = LL.centroid(LL.fk(LL.pose_from(qB), wB))
    relA = cA - car_line(t_in); relB = cB - car_line(t_out)
    TK = tuck_rots()
    ffl = F["foot_flat"]
    frames, root = [], []
    for i in range(n + 1):
        t = i / FPS
        root.append(list(car_line(t)))
        if t <= t_in:
            wl, q = film_at(t)
            pl = {sd: any(a - 1e-6 <= t <= b + 1e-6 for a, b in ffl[sd]) for sd in "LR"}
        elif t >= t_out:
            tf = t - dlt
            wl, q = film_at(tf); wl = wl + (car_line(t) - car_line(tf))
            pl = {sd: any(max(a, t_out_film) - 1e-6 <= tf <= b + 1e-6 for a, b in ffl[sd]) for sd in "LR"}
        else:
            sv = (t - t_in) / TR
            sig = smoother(sv) * 0.25 + sv * 0.75                          # nearly constant roll rate, soft ends
            q = {}
            for g in LL.ORDER:
                q[g] = qslerp(qA[g], qB[g], sig)
            q["TORSO"] = Quaternion(Vector((1, 0, 0)), 2 * math.pi * sig) @ q["TORSO"]
            wt = smooth(sv / 0.18) * (1.0 - smooth((sv - 0.74) / 0.26))
            for g, tq in TK.items():
                q[g] = qslerp(q[g], tq, wt)
            pose = LL.pose_from(q)
            rel = relA.lerp(relB, smoother(sv))
            want = car_line(t) + rel
            wl = wA.lerp(wB, sv)
            c = LL.centroid(LL.fk(pose, wl)); wl = wl + Vector((want.x - c.x, want.y - c.y, 0.0))
            zc = clamp_z(pose, wl).z
            wc = smooth(sv / 0.12) * (1.0 - smooth((sv - 0.88) / 0.12))
            zf = wA.z + (wB.z - wA.z) * sv
            wl.z = max(zc, zf * (1 - wc) + zc * wc)
            pl = {"L": False, "R": False}
            frames.append((wl, pose, {"planted": pl, "flat": dict(pl)}))
            continue
        frames.append((wl, LL.pose_from(q), {"planted": pl, "flat": dict(pl)}))
    # contact skid of the rolling segment: the lowest vertex's own forward ground speed to the next frame (<= 5 cm high)
    sk = []
    for i in range(int(t_in * FPS) + 2, int(t_out * FPS) - 2):
        M0 = LL.fk(frames[i][1], frames[i][0]); M1 = LL.fk(frames[i + 1][1], frames[i + 1][0]); best = None
        for g in LL.ORDER:
            W = LL.group_pts_world(M0, g); j = int(np.argmin(W[:, 2]))
            if best is None or W[j, 2] < best[0]:
                best = (W[j, 2], g, j)
        if best[0] < 0.05:
            sk.append(float((LL.group_pts_world(M1, best[1])[best[2]] - LL.group_pts_world(M0, best[1])[best[2]])[1]) * FPS)
    skid = round(float(np.median(sk)), 2) if sk else None
    print("TUCK contact ground speed m/s: median", skid, "mean |v|", round(float(np.mean(np.abs(sk))), 2) if sk else None,
          "n", len(sk), flush=True)
    ev = [e for e in F["events"] if e["t"] <= t_in]
    ev += [{"t": t_in, "name": "chain_in"}, {"t": round(t_in + 0.08 * TR, 4), "name": "hand_plant", "side": "L"},
           {"t": round(t_in + 0.08 * TR, 4), "name": "hand_plant", "side": "R"},
           {"t": round(t_in + 0.40 * TR, 4), "name": "roll_contact", "side": "B"},
           {"t": round(t_in + 0.72 * TR, 4), "name": "roll_contact", "side": "B"}, {"t": round(t_out, 4), "name": "chain_out"}]
    ev += [dict(e, t=round(e["t"] + dlt, 5)) for e in F["events"] if e["t"] >= t_out_film - 1e-6]
    ev.sort(key=lambda e: e["t"])
    return dict(clip="A_LandRoll_Tuck", loop=False, carrier_speed=F["v"], frames=frames, root=root,
                phases=[[0.0, round(n / FPS, 5), "ground"]], events=ev,
                sidecar={"derived_from": "A_LandRoll (film 465-522): 0-0.30 s and its get-up tail from 0.69 s kept; the forward "
                                         "tuck roll in between is procedural", "roll_type": 3,
                         "chain": {"chain_in": t_in, "chain_out": round(t_out, 4),
                                   "note": f"crossfade INTO chain_in from the previous roll's chain_out; the roll itself is "
                                           f"{TR:.2f} s (R1's is 0.39 s)"},
                         "contact_ground_speed_mps_median": skid,
                         "boundaries_from_rel": ["touchdown", 0.0, "from A_FallPose / A_UnfoldFall (air, 400) or a chain "
                                                 "crossfade into chain_in"],
                         "notes_replace": f"R3 forward tuck roll (P44 J8). 0-{t_in:.2f} s = A_LandRoll's touchdown and dive; "
                                          f"{t_in:.2f}-{t_out:.2f} s = a forward tuck roll: the TORSO pitches through a full 360 deg "
                                          f"(about the actor's right axis) on top of the film's own path from its {t_in:.2f} s pose "
                                          f"to its {t_out_film:.2f} s pose, hands plant, legs tucked (thighs -112, knees 128 deg), head "
                                          f"tucked, the body ground-clamped on its lowest point (back, then hips) and carried at the "
                                          f"film carrier speed {F['v']:.2f} m/s; from {t_out:.2f} s = A_LandRoll's own get-up tail "
                                          f"(from 0.69 s) shifted {dlt:.2f} s later and {F['v'] * dlt:.2f} m further, so it rises "
                                          f"straight into the run like R1. Events: chain_in / chain_out, hand_plant, roll_contact "
                                          f"(side B = back), the film's tail events shifted."})


BUILDERS = {"A_FallLoop": build_fall2, "A_LandRoll_Mirror": build_roll_mirror, "A_CrashFallBack": build_crash_fall,
            "A_LandBack": build_land_back, "A_GetUpBack": build_getup_back, "A_KnockBack": build_knock_back}
for _n in PUNCH:
    BUILDERS[_n] = (lambda nm: (lambda: build_punch(nm)))(_n)
BUILDERS["A_ShootAim_R"] = build_shoot_aim
BUILDERS["A_LandRoll_Tuck"] = build_roll_tuck
BUILDERS["A_ShootRecoil_R"] = build_shoot_recoil
for _n in TURN:
    BUILDERS[_n] = (lambda nm: (lambda: build_turn(nm)))(_n)
for _n in HURT:
    BUILDERS[_n] = (lambda nm: (lambda: build_hurt(nm)))(_n)

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = argv or list(BUILDERS)
    for nm in names:
        c = BUILDERS[nm]()
        c.setdefault("notes", c.get("sidecar", {}).get("notes_replace", ""))
        LB.finalize(c)
    print("DONE", flush=True)
