"""Export the built locomotion clips (work/clips/<Clip>.json from loco_build.py) through rj_skeleton (import, never edit):
SourceArt/character/loco/<Clip>.fbx (animation-only, 120 fps, frames 0..keys-1) + <Clip>.json sidecar (INTERFACES C).
  Tools/memgate_opt.sh run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender -b \
      --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python loco_export.py [-- A_Idle ...]
The master is opened read only and never saved.
"""
import bpy, sys, os, json, math, time
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Matrix, Vector, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "blender", "char"))
import rj_skeleton as rj
OUT = os.path.join(ROOT, "SourceArt", "character", "loco")
os.makedirs(OUT, exist_ok=True)
FPS = 120
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CLIPS = argv or ["A_Idle", "A_Walk", "A_FallLoop", "A_LandHeavy", "A_LandLight"]
LOGNAME = "export_log_p44.json" if argv else "export_log.json"     # P44 runs name their clips; merged into one log
T0 = time.time()
rig = rj.load()
ao, R = rj.build_armature(rig)
rj.set_scene_fps(FPS)
CHAIN_PIV = rig.piv
ORDER_RIG = rig.groups
LOG = {"rj_version": rj.VERSION, "rest_roundoff": rig.rest_roundoff, "clips": {}}
if argv and os.path.exists(os.path.join(OUT, "verify", LOGNAME)):
    LOG["clips"] = json.load(open(os.path.join(OUT, "verify", LOGNAME))).get("clips", {})


def fk_world(wloc, quats, order):
    """world matrices (m, incl. x8) of RIG_WORLD and the groups, from the clip's RIG_WORLD location + group local quats"""
    q = {g: Quaternion(quats[i]) for i, g in enumerate(order)}
    Mw = Matrix.Translation(Vector(wloc)) @ Matrix.Scale(rj.S8, 4)
    M = {}
    for g in ORDER_RIG:
        p = rig.gpar[g]
        loc = CHAIN_PIV[g] - (CHAIN_PIV[p] if p else Vector((0, 0, 0)))
        M[g] = (Mw if p is None else M[p]) @ Matrix.Translation(loc) @ q[g].to_matrix().to_4x4()
    return Mw, M


# sanity: our FK reproduces the master's empties on a film frame
rig.scene.frame_set(464)
dump = json.load(open(os.path.join(HERE, "work", "master_dump.json")))
fr = dump["frames"]["464"]
Mw_c, M_c = fk_world(Vector([r[3] for r in fr["W"][:3]]), [fr[g][1] for g in ORDER_RIG], ORDER_RIG)
fk_err = max((Vector(M_c[g].translation) - rig.rig["RIG_" + g].matrix_world.translation).length for g in ORDER_RIG)
LOG["fk_check_m"] = fk_err
print("FK check vs master (m)", fk_err, flush=True)
assert fk_err < 1e-3


def intervals(flags, t):
    iv, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and flags[j + 1]:
                j += 1
            iv.append([round(float(t[i]), 5), round(float(t[j]), 5)]); i = j + 1
        else:
            i += 1
    return iv


for name in CLIPS:
    tc = time.time()
    d = json.load(open(os.path.join(HERE, "work", "clips", f"{name}.json")))
    F = d["frames"]; n = len(F); order = d["order"]
    t = np.arange(n) / FPS
    car = np.array(d["root"])
    Mw = np.zeros((n, 4, 4)); Mg = {g: np.zeros((n, 4, 4)) for g in ORDER_RIG}
    for i, f in enumerate(F):
        a, M = fk_world(f[0], f[1:], order)
        Mw[i] = np.array(a)
        for g in ORDER_RIG:
            Mg[g][i] = np.array(M[g])
    # rj.pose_matrices' body/group part (parts come from rj.fill_rigid: robot rest, rigid on their group)
    P = {"root": [Matrix.Identity(4) for _ in range(n)]}
    Cinv = [Matrix.Translation(-Vector(car[i]) * rj.CM) for i in range(n)]
    P["body"] = [Cinv[i] @ rj.to_cm(rj.rigid(rj._M(Mw[i]))[0]) for i in range(n)]
    for g in ORDER_RIG:
        P[g] = [Cinv[i] @ rj.to_cm(rj.rigid(rj._M(Mg[g][i]))[0]) for i in range(n)]
    for nm in ["body"] + ORDER_RIG:
        Rint = rj.G_REST if nm == "body" else rj.G_REST @ Matrix.Translation(CHAIN_PIV[nm] * rj.S8 * rj.CM)
        corr = Rint.inverted() @ R[nm]
        P[nm] = [p @ corr for p in P[nm]]
    rj.fill_rigid(rig, R, P, n)
    act = rj.write_action(ao, R, P, name)
    fbx = os.path.join(OUT, f"{name}.fbx")
    exp = rj.export_clip(ao, act, fbx, n, FPS)
    # ------------------------------------------------------------------ checks on the exported pose data
    sp = rj.sole_points(rig, P, R)                       # cm, root space
    sole_w = {s: sp[s] + car * rj.CM for s in "LR"}
    flat = {s: [bool(x) for x in d["planted"][s]] for s in "LR"}
    ff = d["foot_flat"]
    ik_slide, ik_h = {}, {}
    for s in "LR":
        worst, hmax = 0.0, 0.0
        for a_, b_ in ff[s]:
            i0, i1 = int(round(a_ * FPS)), int(round(b_ * FPS))
            seg = sole_w[s][i0:i1 + 1]
            worst = max(worst, float(np.linalg.norm(seg[:, :2] - seg[0, :2], axis=1).max()))
            hmax = max(hmax, float(np.abs(seg[:, 2]).max()))
        ik_slide[s] = round(worst, 3); ik_h[s] = round(hmax, 3)
    # body (RIG_WORLD) height above root, sidecar data
    dur = round((n - 1) / FPS, 5)
    rel = np.array(d["centroid_world"]) - car
    cen_rows = [[round(float(t[i]), 5), round(float(rel[i][0] * 100), 2), round(float(-rel[i][1] * 100), 2),
                 round(float(rel[i][2] * 100), 2)] for i in range(0, n, 5)]
    phases = [{"t0": round(a_, 5), "t1": round(b_, 5), "kind": k_} for a_, b_, k_ in d["phases"]]
    bounds = []
    if name in ("A_LandHeavy", "A_LandLight"):
        bounds.append({"t": 0.0, "kind": "touchdown", "centroid_above_root_cm": [400.0, round(float(rel[0][2] * 100), 2)],
                       "note": "from A_FallLoop / A_FallPose / any air clip (centroid 400 cm above root) into this ground clip"})
    contact = {s: intervals([bool(x) for x in d["planted"][s]], t) for s in "LR"}
    side = {"clip": name, "fps": FPS, "duration": dur, "frames_film": None, "keys": n,
            "carrier_speed": d["carrier_speed"], "loop": d["loop"], "push_foot": None, "takeoff_time": None, "switch_t": None,
            "phases": phases, "boundaries": bounds, "end_body": None,
            "stages": {"43": [[0.0, dur]], "41": [], "42": [], "34": [], "32": []},
            "events": d["events"], "morph": {"NoseBend": [[0.0, 0.0], [dur, 0.0]]},
            "centroid": cen_rows,
            "centroid_space": "cm relative to root, UE component space (Blender x, -y, z): +Y = forward (the leader mesh has "
                              "yaw -90, so actor +X)",
            "foot_flat": ff,
            "foot_contact": contact,
            "foot_contact_note": "foot_flat = sole flat on the ground (lock the foot); foot_contact = heel strike -> toe-off "
                                 "(includes the heel rocker and the heel rise, where the foot pivots about its heel / toe)",
            "ground_cm": 0.0, "fixes": [], "derived_from": "Tripo rig 91578ad7 presets + film IK (char_locomotion)",
            "notes": d["notes"] + (" Loop: the last key equals the first (keys - 1 = one cycle), like A_Run." if d["loop"] else "")
                     + " root is keyed identity (in place); move the actor at carrier_speed (play rate = v / carrier_speed on "
                       "ground). Only stage 43 (the robot) is visible. Upper-body motion source: Tripo presets retargeted on "
                       "rig task 91578ad7 (task 4198eeab: idle, walk, fall, jump)."}
    if d["loop"]:
        side["loop_seam"] = d["report"].get("loop_seam")
    ext = d.get("sidecar") or {}                                         # P44: per-clip fields (layer, derived_from, ...)
    if ext:
        note_x = ext.pop("notes_replace", None)
        if note_x is not None:
            side["notes"] = note_x + (" Loop: the last key equals the first (keys - 1 = one cycle)." if d["loop"] else "") + \
                " root is keyed identity (in place); move the actor at carrier_speed (play rate = v / carrier_speed on ground)." \
                " Only stage 43 (the robot) is visible."
        if ext.get("boundaries_from_rel"):                               # [kind, t, note]: centroid_above_root [400, rel z at t]
            bf = ext.pop("boundaries_from_rel")
            kind, tb, note = bf[:3]
            ib = min(n - 1, int(round(tb * FPS)))
            after = round(float(rel[ib][2] * 100), 2)
            before = after if (len(bf) > 3 and bf[3] == "same") else 400.0      # P44 crash: continuous with the fall clip
            side["boundaries"] = [{"t": tb, "kind": kind, "centroid_above_root_cm": [before, after], "note": note}]
        side.update(ext)
    json.dump(side, open(os.path.join(OUT, f"{name}.json"), "w"), indent=1)
    LOG["clips"][name] = {"keys": n, "duration": dur, "export": exp, "nonrigid": act["rj_nonrigid"],
                          "ik_foot_slide_in_foot_flat_cm": ik_slide, "ik_foot_abs_z_in_foot_flat_cm": ik_h,
                          "build_report": d["report"], "seconds": round(time.time() - tc, 1)}
    bpy.data.actions.remove(act)
    print("EXPORTED", name, json.dumps(LOG["clips"][name]["export"]), "slide", ik_slide, "z", ik_h, flush=True)
json.dump(LOG, open(os.path.join(OUT, "verify", LOGNAME), "w"), indent=1)
print("DONE", round(time.time() - T0, 1), flush=True)
