"""export_clips.py -> SourceArt/character/clips/<Clip>.fbx + <Clip>.json (+ verify/_data/<Clip>.npz for verify_clips.py).
Headless on the frozen master (read only, never saved):
  memgate.py run --need 6 -- Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend \
      --python Tools/blender/char/export_clips.py [-- A_Run A_JetPose ...]
Sampling: 120 fps (film frame f0 + k/5), one key per sample, frame 0 = clip time 0, scene at 120 fps.
Root = carrier rule (SPEC 1.3): root under the visible centroid at constant speed v along -Y (Blender), z = ground in
ground phases, z = centroid - 400 cm in air phases. Root is keyed identity (in place); body = RIG_WORLD relative to it.
Game-only fixes: (a) stage-34 A_out correction held until #34 hides; (b) take-off pitch steps (70, 531) eased over 3 frames
about the visible centroid; (c) FOOT_L/R snap 481->482 eased over 480..482. Derived: A_FoldLevel_R (W1 chain, W3 lean),
A_FoldDive_L (W3 chain, W1 pitch), both re-pivoted about the visible centroid.
(d) street->roof lift (m1fix): A_FoldLevel_L / A_FoldDive_L start dz higher (dz = A_Run start rel z - clip start rel z, ~12 cm)
easing (smoothstep) to 0 at the push touchdown 524 (both feet in the air until then); A_LandRoll eases 0 -> dz from the last
foot contact of the get-up quick steps (R lifts at 517) to the clip end, so its end height = A_Run's start height.
Writes are atomic: <Clip>.tmp.fbx/.tmp.json, then renamed over the old files.

CONFIGURABLE COPY: the clip table, the order, the game-only fix windows (a) stage hold and (c) foot snap, the run reference
clip (anchors + lift), the unfold-end anchor clip, the hold length, the sidecar notes, the air rule (centroid - body rest),
the robot stage / feet and the optional nose morph all come from char_config ($RJ_CHAR_CONFIG, default configs/jet.json).
Fix (b) and (d) are switched per clip by the table keys ease/pitch_from and lift, as before.
PROXY CAR fix round (lambo_proxy_car_fix): two optional table keys, absent = unchanged behaviour: carrier_offset_m [x, y]
(the root moved off the centroid, a centroid-Y test clip) and no_foot_flat (foot_flat written empty, the car hold clips)."""
import bpy, json, math, os, sys, time, copy
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rj_skeleton as rj
import char_config

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CFG = rj.CFG
CC = CFG["clips"]
DIRS = char_config.out_dirs(CFG)
OUT = DIRS["out"]
CLIPS_DIR = DIRS["clips"]
VDATA = DIRS["vdata"]
FPS = CC["fps"]
STEP = 24.0 / FPS
ROBOT = rj.ROBOT_STAGE
FEET = rj.FEET
NOSE = CFG.get("nose")
AIR_DZ = rj.BODY_REST_Z_CM / rj.CM                     # air phases: root z = centroid - body rest (jet 4.0 m)
HOLD_N = CC["hold_keys"]                               # hold clips: keys (jet 61 = 0.5 s at 120 fps)
RUN_CLIP = CC.get("run_clip")
UNFOLD_CLIP = CC.get("unfold_end_clip")
FIXC = CC.get("fixes", {})
T0 = time.time()
LOG = {"rj_skeleton": rj.VERSION, "clips": {}}


def tick(n):
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


# --------------------------------------------------------------------------------------------- clip table (film frames)
CLIPS = copy.deepcopy(CC["table"])                      # per clip: chain [f0, f1] | hold f, v, ground (m), air_from, ...
ORDER = list(CC["order"])
SEL = [a for a in ARGV if a in CLIPS] or ORDER

rig = rj.load()
ao, R = rj.build_armature(rig)
rj.set_scene_fps(FPS)
tick("rig + armature")
EDGES = rj.stage_fade_edges(rig)
LOG["fade_edges"] = EDGES


def pitch_of(S):
    return np.array([rj.body_euler_deg(S["Mw"][i]) for i in range(len(S["t"]))])   # (pitch x, roll y, yaw z) deg


def ease_profile(t, p, ts, w=1.5):
    """Replace the one-frame step around film time ts by a smoothstep over [ts-w, ts+w] (frames) between the linear
    extrapolations of the curve before (from ts-1.5, ts-0.5) and after (ts+0.5, ts+1.5)."""
    a0, a1, b0, b1 = ts - 1.5, ts - 0.5, ts + 0.5, ts + 1.5
    pa0, pa1, pb0, pb1 = (np.interp(x, t, p) for x in (a0, a1, b0, b1))
    out = p.copy()
    m = (t > ts - w) & (t < ts + w)
    A = pa1 + (t[m] - a1) * (pa1 - pa0)
    B = pb0 + (t[m] - b0) * (pb1 - pb0)
    u = (t[m] - (ts - w)) / (2 * w)
    s = u * u * (3 - 2 * u)
    out[m] = A + (B - A) * s
    return out


def apply_pitch(S, cen, new_pitch_deg):
    """Set RIG_WORLD's Euler-YXZ pitch to new_pitch_deg per sample, rotating everything about the visible centroid."""
    e = pitch_of(S)
    for i in range(len(S["t"])):
        Rold = Euler((math.radians(e[i, 0]), math.radians(e[i, 1]), math.radians(e[i, 2])), "YXZ").to_matrix()
        Rnew = Euler((math.radians(new_pitch_deg[i]), math.radians(e[i, 1]), math.radians(e[i, 2])), "YXZ").to_matrix()
        rj.repivot(rig, S, cen, i, np.array(Rnew @ Rold.inverted()))


def fix_stage34(S):
    """(a) hold #34's A_out correction from the 34>32 meeting until #34 hides (W1 85.24-85.74, W3 544.24-544.74).
    Configurable: clips.fixes.stage_hold = {stage, windows [[meet, hide], ...]} (absent = no fix)."""
    n = 0
    sh = FIXC.get("stage_hold")
    if not sh:
        return 0
    for meet, hide in sh["windows"]:
        m = np.where((S["t"] > meet + 1e-6) & (S["t"] < hide))[0]
        if not len(m):
            continue
        ref = rj.sample_one(rig, meet)
        for o in rig.parts[sh["stage"]]:
            g = rig.group_of[o.name]
            rel = np.linalg.inv(ref["Mg"][g][0]) @ ref["Mp"][o.name][0]
            for i in m:
                S["Mp"][o.name][i] = S["Mg"][g][i] @ rel
        n += len(m)
    return n


FOOT_WIN = (FIXC.get("foot_snap") or {}).get("windows", {})   # jet (probed): FOOT_L 480..482, FOOT_R 481..483


def fix_foot_snap(S):
    """(c) ease FOOT_L/R relative to their parent (SHIN) over per-foot windows (smoothstep slerp between the end locals).
    FOOT_L 480..482 (65 -> 33 deg/frame, L plants at 482 untouched); FOOT_R 481..483 (88 -> 36 deg/frame). The shared window
    480..482 pushed the right toe 24 cm into the street (footfix_probe.json)."""
    tot = 0
    for g in FOOT_WIN:
        f0, f1 = FOOT_WIN[g]
        m = np.where((S["t"] > f0 + 1e-6) & (S["t"] < f1 - 1e-6))[0]
        i0 = int(np.argmin(abs(S["t"] - f0))); i1 = int(np.argmin(abs(S["t"] - f1)))
        tot += len(m)
        pg = rig.gpar[g]
        par = (lambda i: S["Mg"][pg][i]) if pg else (lambda i: S["Mw"][i])
        rel0 = rj._M(np.linalg.inv(par(i0)) @ S["Mg"][g][i0]); rel1 = rj._M(np.linalg.inv(par(i1)) @ S["Mg"][g][i1])
        l0, q0, s0 = rel0.decompose(); l1, q1, s1 = rel1.decompose()
        for i in m:
            u = (S["t"][i] - f0) / (f1 - f0); w = u * u * (3 - 2 * u)
            rel = Matrix.LocRotScale(l0.lerp(l1, w), q0.slerp(q1, w), s0.lerp(s1, w))
            new = par(i) @ np.array(rel)
            X = new @ np.linalg.inv(S["Mg"][g][i])
            S["Mg"][g][i] = new
            for o in rig.all:
                if rig.group_of[o.name] == g:
                    S["Mp"][o.name][i] = X @ S["Mp"][o.name][i]
    return tot


def foot_heights(S, ground_m):
    """{'L','R': (N,) cm} lowest FOOT_<side> vertex (robot stage 43, every 3rd vertex) above the ground."""
    out = {}
    for side in "LR":
        h = np.full(len(S["t"]), 1e9)
        for o in rig.parts[ROBOT]:
            if rig.group_of[o.name] != FEET[side]:
                continue
            M = S["Mp"][o.name]
            z = np.einsum("nj,kj->nk", M[:, 2, :3], LOCAL[o.name][::3]) + M[:, 2, 3][:, None]
            h = np.minimum(h, z.min(1) * rj.CM - ground_m * rj.CM)
        out[side] = h
    return out


def lift_S(S, dz):
    """(d) translate the whole posed robot of every sample up by dz[i] metres (body, groups, parts; ik feet follow FOOT)."""
    S["Mw"][:, 2, 3] += dz
    for g in S["Mg"]:
        S["Mg"][g][:, 2, 3] += dz
    for p in S["Mp"]:
        S["Mp"][p][:, 2, 3] += dz


def apply_lift(name, cfg, S, t, cen):
    """(d) street gait -> roof gait height match. Returns (cen, info)."""
    mode, f_touch = cfg["lift"]
    g = cfg["ground"]
    fh = foot_heights(S, g)
    k = 0 if mode == "start" else len(t) - 1
    dz = float(RUN_REL[0][2] - (cen[k][2] - g))          # metres: clip rel z at the junction -> A_Run start rel z
    if mode == "start":
        fa, fb = float(t[0]), float(f_touch)
        u = np.clip((t - fa) / (fb - fa), 0.0, 1.0)
        w = 1.0 - u * u * (3 - 2 * u)
    else:                                                # last foot contact (either foot within 1 cm) before the end
        contact = (np.minimum(fh["L"], fh["R"]) <= 1.0) & (t > t[-1] - 15)
        fa, fb = float(t[np.where(contact)[0].max()]), float(t[-1])
        u = np.clip((t - fa) / (fb - fa), 0.0, 1.0)
        w = u * u * (3 - 2 * u)
    win = (t > fa + 1e-6) & (t < fb - 1e-6)
    lift = dz * w
    lift_S(S, lift)
    cen = cen.copy(); cen[:, 2] += lift
    fh2 = foot_heights(S, g)
    info = {"dz_cm": round(dz * 100, 3), "mode": mode, "ease": "smoothstep",
            "film_window": [round(fa, 3), round(fb, 3)], "clip_window_s": [round((fa - t[0]) / 24.0, 5), round((fb - t[0]) / 24.0, 5)],
            "foot_min_cm_in_window_before": {s_: round(float(fh[s_][win].min()), 2) for s_ in "LR"},
            "foot_min_cm_in_window_after": {s_: round(float(fh2[s_][win].min()), 2) for s_ in "LR"},
            "foot_at_window_edges_cm": {s_: [round(float(np.interp(fa, t, fh[s_])), 2), round(float(np.interp(fb, t, fh[s_])), 2)]
                                        for s_ in "LR"}}
    return cen, info


def copyS(S):
    return {"t": S["t"].copy(), "Mw": S["Mw"].copy(), "Mg": {k: v.copy() for k, v in S["Mg"].items()},
            "Mp": {k: v.copy() for k, v in S["Mp"].items()}, "vis": {k: v.copy() for k, v in S["vis"].items()},
            "nose_deg": S["nose_deg"].copy()}


# --------------------------------------------------------------------------------------------- run reference (anchors)
RUN_REL = None
if RUN_CLIP:                                           # the run loop: relative centroid track used by anchors and lift
    _rc = CLIPS[RUN_CLIP]
    RUN_T = rj.film_times(_rc["chain"][0], _rc["chain"][1], FPS)
    RUN_S = rj.sample(rig, RUN_T)
    RUN_C = rj.visible_centroid(rig, RUN_S)
    RUN_CAR = np.array([[RUN_C[0][0], RUN_C[0][1] - _rc["v"] * (t - _rc["chain"][0]) / 24.0, _rc["ground"]] for t in RUN_T])
    RUN_REL = RUN_C - RUN_CAR                          # metres, Blender axes
tick("run reference")
UNFOLD_END_REL = None


def unfold_end_rel():
    """A_UnfoldFall's end relative centroid (xy, m) without exporting it (A_LandRoll's carrier anchor)."""
    cfg = CLIPS[UNFOLD_CLIP]
    tt = rj.film_times(*cfg["chain"], FPS)
    Su = rj.sample(rig, tt)
    cu = rj.visible_centroid(rig, Su)
    cu_car, _ = carrier_for(UNFOLD_CLIP, cfg, tt, cu)
    return (cu - cu_car)[-1][:2].copy()


def body_rot(M):
    return rj._M(np.asarray(M)).to_3x3().normalized().to_quaternion()


def carrier_for(name, cfg, t, cen):
    v = cfg["v"]
    N = len(t)
    anc = cfg.get("anchor", ("start", 0))
    if anc[0] == "run":                      # match the run's relative centroid at loop index anc[1] (film 1 + anc[1])
        ia, target = 0, RUN_REL[int(round(anc[1] * 5))][:2]
    elif anc[0] == "run_end":                # last sample = run loop start
        ia, target = N - 1, RUN_REL[0][:2]
    elif anc[0] == "unfold_end":
        ia, target = 0, UNFOLD_END_REL
    else:
        ia, target = 0, np.zeros(2)
    car = np.zeros((N, 3))
    if anc[0] == "both":                     # straight line from the fall pose's relative centroid to the run's start
        a = cen[0][:2] - UNFOLD_END_REL; b = cen[-1][:2] - RUN_REL[0][:2]
        u = (t - t[0]) / (t[-1] - t[0])
        car[:, 0] = a[0] + (b[0] - a[0]) * u
        car[:, 1] = a[1] + (b[1] - a[1]) * u
        cfg["v_eff"] = float((a[1] - b[1]) / ((t[-1] - t[0]) / 24.0))
    else:
        x0 = cen[ia][0] - target[0]
        y0 = cen[ia][1] - target[1]
        car[:, 0] = x0
        car[:, 1] = y0 - v * (t - t[ia]) / 24.0
    air = np.zeros(N, dtype=bool)
    if cfg["air_from"] == "all":
        air[:] = True
    elif cfg["air_from"] is not None:
        air = t >= cfg["air_from"] - 1e-9
    car[:, 2] = np.where(air, cen[:, 2] - AIR_DZ, cfg["ground"] if cfg["ground"] is not None else 0.0)
    if cfg.get("carrier_offset_m"):          # proxy fix round: a test clip with the root off the centroid (centroid-Y check)
        car[:, 0] += cfg["carrier_offset_m"][0]
        car[:, 1] += cfg["carrier_offset_m"][1]
    return car, air


def clip_events(cfg, f0, dur):
    ev = []
    for fr, name, side in cfg["events"]:
        t = round((fr - f0) / 24.0, 5)
        if -1e-6 <= t <= dur + 1e-6:
            e = {"t": max(0.0, t), "name": name}
            if side:
                e["side"] = side
            ev.append(e)
    return sorted(ev, key=lambda e: e["t"])


def intervals(mask, t_clip):
    out, on = [], None
    for i, m in enumerate(mask):
        if m and on is None:
            on = t_clip[i]
        if not m and on is not None:
            out.append([round(on, 5), round(t_clip[i], 5)]); on = None
    if on is not None:
        out.append([round(on, 5), round(t_clip[-1], 5)])
    return out


def part_verts_local(o):
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


LOCAL = {o.name: part_verts_local(o) for o in rig.all}
BENT = None
if NOSE:                                               # bent NoseBend local coords (shape key at -40)
    _afc = [fc for fc in rj._fcs(rig.nose_obj) if NOSE["modifier"] in fc.data_path]
    for fc in _afc:
        fc.mute = True
    rig.nose_md.angle = math.radians(NOSE["full_deg"])
    bpy.context.scene.frame_set(NOSE["shape_frame"])
    _dg = bpy.context.evaluated_depsgraph_get()
    _ev = rig.nose_obj.evaluated_get(_dg); _me = _ev.to_mesh()
    BENT = np.array([tuple(v.co) for v in _me.vertices]); _ev.to_mesh_clear()
    for fc in _afc:
        fc.mute = False
if True:                                               # fix round: always (was: only if missing -> stale after a topology change)
    fd = {}
    for o in rig.all:
        me = o.data; me.calc_loop_triangles()
        tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri)
        fd[o.name] = tri.reshape(-1, 3)
    np.savez_compressed(os.path.join(VDATA, "faces.npz"), **fd)
    json.dump({"stage_of": rig.stage_of, "group_of": rig.group_of}, open(os.path.join(VDATA, "parts.json"), "w"))


def world_verts(S, i, car, nose_w):
    """{part: (n,3) cm, root space} rigid skin + linear NoseBend blend (what the engine does)."""
    out = {}
    C = np.asarray(car[i]) * rj.CM
    for o in rig.all:
        M = S["Mp"][o.name][i]
        loc = LOCAL[o.name]
        if NOSE and o.name == NOSE["object"] and nose_w > 0:
            loc = loc + (BENT - loc) * nose_w
        out[o.name] = ((loc @ M[:3, :3].T + M[:3, 3]) * rj.CM - C).astype(np.float32)
    return out


# --------------------------------------------------------------------------------------------- per clip
def build_clip(name):
    global UNFOLD_END_REL
    cfg = CLIPS[name]
    tc = time.time()
    fixes = []
    if "hold" in cfg:
        f0 = f1 = cfg["hold"]
        t = np.full(HOLD_N, float(cfg["hold"]))
        S1 = rj.sample(rig, [float(cfg["hold"])])
        S = {"t": t, "Mw": np.repeat(S1["Mw"], HOLD_N, 0), "Mg": {k: np.repeat(v, HOLD_N, 0) for k, v in S1["Mg"].items()},
             "Mp": {k: np.repeat(v, HOLD_N, 0) for k, v in S1["Mp"].items()},
             "vis": {k: np.repeat(v, HOLD_N, 0) for k, v in S1["vis"].items()}, "nose_deg": np.repeat(S1["nose_deg"], HOLD_N)}
        t_clip = np.arange(HOLD_N) / FPS
        dur = (HOLD_N - 1) / FPS
    else:
        f0, f1 = cfg["chain"]
        t = rj.film_times(f0, f1, FPS)
        S = rj.sample(rig, t)
        t_clip = (t - f0) / 24.0
        dur = (f1 - f0) / 24.0
    S_orig = copyS(S)
    n34 = fix_stage34(S)
    if n34:
        fixes.append(FIXC["stage_hold"]["label"].format(n=n34))
    if cfg.get("foot_fix"):
        nf = fix_foot_snap(S)
        fixes.append(FIXC["foot_snap"]["label"].format(n=nf))
    cen = rj.visible_centroid(rig, S)
    e_src = pitch_of(S)
    pitch_info = None
    if "ease" in cfg or "pitch_from" in cfg:
        if "pitch_from" in cfg:                          # derived: pitch profile of the other window (eased there)
            tp = rj.film_times(f0 + cfg["pitch_from"] - 3, f1 + cfg["pitch_from"] + 3, FPS)
            Sp = rj.sample(rig, tp)
            pp = ease_profile(tp, pitch_of(Sp)[:, 0], cfg["pitch_ease"])
            newp = np.interp(t + cfg["pitch_from"], tp, pp)
            fixes.append(f"derived: RIG_WORLD pitch replaced by film {f0 + cfg['pitch_from']:.0f}-{f1 + cfg['pitch_from']:.0f} "
                         f"profile (eased at {cfg['pitch_ease']}), re-pivoted about the visible centroid")
        else:
            newp = ease_profile(t, e_src[:, 0], cfg["ease"])
            fixes.append(f"(b) take-off pitch step at {cfg['ease']} eased over 3 frames about the visible centroid "
                         f"(max change {np.abs(newp - e_src[:, 0]).max():.2f} deg)")
        apply_pitch(S, cen, newp)
        cen2 = rj.visible_centroid(rig, S)
        pitch_info = {"max_pitch_change_deg": round(float(np.abs(newp - e_src[:, 0]).max()), 3),
                      "centroid_shift_after_repivot_cm": round(float(np.linalg.norm(cen2 - cen, axis=1).max() * 100), 3),
                      "pitch_src_deg": [round(float(x), 3) for x in e_src[::5, 0]],
                      "pitch_new_deg": [round(float(x), 3) for x in newp[::5]]}
        cen = cen2
    lift_info = None
    if cfg.get("lift"):
        cen, lift_info = apply_lift(name, cfg, S, t, cen)
        fixes.append(f"(d) street->roof lift {lift_info['dz_cm']:.2f} cm, {lift_info['mode']} "
                     f"(smoothstep over film {lift_info['film_window'][0]:g}-{lift_info['film_window'][1]:g})")
    if cfg.get("anchor", ("start", 0))[0] in ("both", "unfold_end") and UNFOLD_END_REL is None:
        UNFOLD_END_REL = unfold_end_rel()
    car, air = carrier_for(name, cfg, t, cen)
    rel = cen - car                                       # m
    if name == UNFOLD_CLIP:
        UNFOLD_END_REL = rel[-1][:2].copy()
    P = rj.pose_matrices(rig, S, car, R)
    act = rj.write_action(ao, R, P, name)
    n = len(t)
    fbx = os.path.join(CLIPS_DIR, f"{name}.fbx")
    fbx_tmp = os.path.join(CLIPS_DIR, f"{name}.tmp.fbx")
    exp = rj.export_clip(ao, act, fbx_tmp, n, FPS)
    # ------------------------------------------------------------------ sidecar
    sw_t = None
    if cfg.get("switch") is not None:
        sw_t = round((cfg["switch"] - f0) / 24.0, 5)
    eb = None
    e_body = np.array([rj.body_euler_deg(np.array(P["body"][i])) for i in range(n)])
    if sw_t is not None:
        k = sw_t * FPS
        i0 = min(int(math.floor(k)), n - 1); i1 = min(i0 + 1, n - 1); w = k - i0
        Rb = rj._M(np.array(P["body"][i0])).to_quaternion().slerp(rj._M(np.array(P["body"][i1])).to_quaternion(), w).to_matrix()
        pu, yu, ru = rj.ue_rotator_from_blender(Rb)
        eu = Rb.to_euler("YXZ")
        eb = {"pitch_deg": round(pu, 3), "roll_deg": round(ru, 3), "yaw_deg": round(yu, 3),
              "convention": "UE FRotator of the actor (forward +X, + pitch = nose up)",
              "blender_yxz_deg": [round(math.degrees(eu.x), 3), round(math.degrees(eu.y), 3), round(math.degrees(eu.z), 3)]}
    takeoff_t = None
    phases, bounds = [], []
    if cfg["air_from"] == "all":
        phases = [{"t0": 0.0, "t1": round(dur, 5), "kind": "air"}]
    elif cfg["air_from"] is None:
        phases = [{"t0": 0.0, "t1": round(dur, 5), "kind": "ground"}]
    else:
        takeoff_t = round((cfg["air_from"] - f0) / 24.0, 5)
        phases = [{"t0": 0.0, "t1": takeoff_t, "kind": "ground"}, {"t0": takeoff_t, "t1": round(dur, 5), "kind": "air"}]
        zc = float(np.interp(cfg["air_from"], t, cen[:, 2])) - cfg["ground"]
        bounds.append({"t": takeoff_t, "kind": "takeoff", "centroid_above_root_cm": [round(zc * 100, 2), rj.BODY_REST_Z_CM]})
    if cfg.get("touchdown_from_air"):                     # a ground clip entered from an air clip (jet: A_LandRoll)
        bounds.append({"t": 0.0, "kind": "touchdown", "centroid_above_root_cm": [rj.BODY_REST_Z_CM, round(float(rel[0][2]) * 100, 2)],
                       "note": cfg["touchdown_from_air"]})
    stages = {}
    if "hold" in cfg:
        for s in rig.parts:
            if S["vis"][s][0]:
                stages[s] = [[0.0, 0.5]]
            else:
                stages[s] = []
    else:
        stages = rj.stage_intervals(rig, f0, f1)
    nose_w = np.clip(S["nose_deg"] / NOSE["full_deg"], 0.0, 1.0) if NOSE else np.zeros(n)
    morph = []
    for i in range(n):
        if i == 0 or i == n - 1 or abs(nose_w[i] - nose_w[i - 1]) > 1e-6 or abs(nose_w[i + 1] - nose_w[i]) > 1e-6:
            morph.append([round(float(t_clip[i]), 5), round(float(nose_w[i]), 5) + 0.0])
    cen_rows = [[round(float(t_clip[i]), 5), round(float(rel[i][0] * 100), 2), round(float(-rel[i][1] * 100), 2),
                 round(float(rel[i][2] * 100), 2)] for i in range(0, n, 5)]
    # feet: sole points in world (cm) = root space + carrier
    sp = rj.sole_points(rig, P, R)
    foot = {}
    foot_minz = {}
    for side in "LR":
        g = (cfg["ground"] if cfg["ground"] is not None else -1e9) * rj.CM
        fparts = [o.name for o in rig.parts[ROBOT] if rig.group_of[o.name] == FEET[side]]
        h = np.full(n, 1e9)
        for pn in fparts:
            loc = LOCAL[pn][::3]
            M = S["Mp"][pn]
            z = np.einsum("nj,kj->nk", M[:, 2, :3], loc) + M[:, 2, 3][:, None]
            h = np.minimum(h, z.min(1) * rj.CM - g)
        ground_ph = ~air
        h_src = np.full(n, 1e9)
        for pn in fparts:
            M = S_orig["Mp"][pn]
            z = np.einsum("nj,kj->nk", M[:, 2, :3], LOCAL[pn][::3]) + M[:, 2, 3][:, None]
            h_src = np.minimum(h_src, z.min(1) * rj.CM - g)
        if ground_ph.any() and cfg["ground"] is not None:
            im, ims = int(np.argmin(np.where(ground_ph, h, 1e9))), int(np.argmin(np.where(ground_ph, h_src, 1e9)))
            LOG.setdefault("foot_penetration", {})[f"{name}_{side}"] = {
                "min_cm": round(float(h[im]), 2), "at_t": round(float(t_clip[im]), 4),
                "film_min_cm": round(float(h_src[ims]), 2), "film_at_t": round(float(t_clip[ims]), 4)}
        flat = ground_ph & (h < 5.0) & S["vis"][ROBOT]
        foot[side] = intervals(flat, t_clip) if cfg["ground"] is not None and not cfg.get("no_foot_flat") else []
        foot_minz[side] = round(float(h[ground_ph].min()), 2) if ground_ph.any() and cfg["ground"] is not None else None
    ev = clip_events(cfg, f0, dur)
    side = {"clip": name, "fps": FPS, "duration": round(dur, 5), "frames_film": [f0, f1], "keys": n,
            "carrier_speed": round(cfg.get("v_eff", cfg["v"]), 4), "loop": bool(cfg.get("loop", False)), "push_foot": cfg.get("push"),
            "takeoff_time": takeoff_t, "switch_t": sw_t, "phases": phases, "boundaries": bounds, "end_body": eb,
            "stages": stages, "events": ev, "morph": {NOSE["morph"]: morph} if NOSE else {},
            "centroid": cen_rows, "centroid_space": "cm relative to root, UE component space (Blender x, -y, z): +Y = forward "
                                                  "(the leader mesh has yaw -90, so actor +X)",
            "foot_flat": foot, "ground_cm": None if cfg["ground"] is None else cfg["ground"] * 100,
            "fixes": fixes, "derived_from": cfg.get("derived"), "lift": lift_info,
            "notes": CC["notes"]}
    if cfg.get("notes_extra"):
        side["notes"] += cfg["notes_extra"]
    js_tmp = os.path.join(CLIPS_DIR, f"{name}.tmp.json")
    with open(js_tmp, "w") as fh_:
        json.dump(side, fh_, indent=1)
    os.replace(fbx_tmp, fbx)
    os.replace(js_tmp, os.path.join(CLIPS_DIR, f"{name}.json"))
    # junctions against A_Run (relative centroid cm, UE axes; body rotation angle deg)
    junc = {}
    for lab, k, kr in ([] if RUN_REL is None else (("start_vs_Run_end", 0, len(RUN_T) - 1), ("start_vs_Run_start", 0, 0),
                       ("end_vs_Run_start", n - 1, 0))):
        d = (rel[k] - RUN_REL[kr]) * 100
        junc[lab] = {"d_rel_centroid_cm": [round(float(d[0]), 3), round(float(-d[1]), 3), round(float(d[2]), 3)],
                     "body_angle_deg": round(math.degrees(body_rot(S["Mw"][k]).rotation_difference(body_rot(RUN_S["Mw"][kr])).angle), 3)}
    # ------------------------------------------------------------------ verify data (6 samples)
    if n > 1:
        idx = sorted(set(int(round(x)) for x in np.linspace(0, n - 1, 6)))
    else:
        idx = [0]
    vd = {"idx": np.array(idx), "t_clip": t_clip[idx], "film_t": t[idx], "nose_w": nose_w[idx], "car": car[idx],
          "car_all": car, "rel_all": rel, "t_all": t_clip, "nose_all": nose_w}
    for k in idx:
        for p, v in world_verts(S, k, car, nose_w[k]).items():
            vd[f"int|{k}|{p}"] = v
        # untouched film (source chain), placed on the same carrier
        for p, v in world_verts(S_orig, k, car, nose_w[k]).items():
            vd[f"src|{k}|{p}"] = v
        for s in rig.parts:
            vd[f"vis|{k}|{s}"] = np.array(bool(S["vis"][s][k]))
    np.savez_compressed(os.path.join(VDATA, f"{name}.npz"), **vd)
    LOG["clips"][name] = {"keys": n, "duration": dur, "export": exp, "fixes": fixes, "pitch": pitch_info,
                          "nonrigid": act["rj_nonrigid"], "foot_min_height_cm_ground": foot_minz,
                          "rel_centroid_start_cm": (rel[0] * 100).round(2).tolist(),
                          "rel_centroid_end_cm": (rel[-1] * 100).round(2).tolist(),
                          "lift": lift_info, "junctions_vs_run": junc,
                          "seconds": round(time.time() - tc, 1)}
    bpy.data.actions.remove(act)
    tick(f"{name}: {n} keys, {dur:.4f} s, fbx {exp['bytes']} B")


NEED_UNFOLD = any(CLIPS[c].get("anchor", ("start", 0))[0] == "unfold_end" for c in SEL)
for name in ORDER:
    if name in SEL or (name == UNFOLD_CLIP and NEED_UNFOLD):
        build_clip(name)
LOG["total_s"] = round(time.time() - T0, 1)
LOG["config"] = CFG["_path"]
json.dump(LOG, open(os.path.join(DIRS["verify"], f"clips_log{'_' + '_'.join(SEL) if SEL != ORDER else ''}.json"), "w"), indent=1, default=str)
print("CLIPS_DONE", LOG["total_s"])
