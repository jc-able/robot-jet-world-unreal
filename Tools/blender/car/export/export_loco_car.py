"""export_loco_car.py - the car robot's on-foot clips (loco work-clip layout: RIG_WORLD location m (root-relative) + 22 group
local quats per 120 fps key, + per-key local translation offsets of the shoulder pods / shoulder slide) as animation-only FBX
+ jet-schema sidecars on the r8B skeleton (the jet's loco_export.py recipe through the proven export_tools rj_skeleton, read
only).

Source (env RJ_LOCO_SRC):
  p12 (default, lambo_moves 11-30): the 26 P12 retargets SourceArt/car/p12_retarget/<version>/clips/<clip>.json (every
      non-transform jet clip; the P12 config = $P12_CONFIG or Tools/blender/car/p12_retarget/config/r8B.json)
  p2  (lambo_ingame_v0): P2's five, SourceArt/car/p2_retarget/clips/ (A_Idle, A_Walk, A_Run, A_PunchCross_R, A_LandRoll)

  RJ_CHAR_CONFIG=car_r8B.json memgate.py run --need 6 -- Blender -b --factory-startup \
      SourceArt/car/export/r8B/_input/car_master_p10.blend --python Tools/blender/car/export/export_loco_car.py [-- A_Run ...]

FK = the retarget's own: RIG_WORLD = T(wloc) @ Scale(H), group g = parent @ T(piv[g] - piv[parent] + offset[g][key]) @ q[g]
with the snapshot rig.json pivots / parents (offset = the clip's loc_offsets_chain: SHOULDER_L/R (pod hinge) and
UPPERARM_L/R (shoulder slide), chain units, local to TORSO). body bone = RIG_WORLD (= the chain origin: the r8B body meaning);
parts rigid on their group at the bind (rj.fill_rigid); ik_foot_l/r keyed rigidly to FOOT_L/R (rj._fill_ik); root keyed
identity (in place); 120 fps.
Sidecar = the jet's loco sidecar schema (2.8): phases (air phases kept: A_FallPose / A_FallLoop hold the visible centroid at
AirCentroidZ, the P12 air hold), events, foot_flat / foot_contact, the jet's per-clip fields (layer, additive_ref, hit_from,
supine, supine_end, roll_type, chain (x k'), end_run_phase, aim_axis, end_body, can_move_t, yaw_track_deg, hit_*),
boundaries from the jet's (touchdown from the air: [AirCentroidZ, the car's centroid at t]; continuous: [c, c]), stages: only
the robot stage 43; centroid = area-weighted centroid of the stage-43 parts every 5 keys + the last key, cm relative to root,
UE component space (Blender x, -y, z) like the car's transform sidecars (DA_Car.bSidecarYIsUE = true).
Output: SourceArt/car/export/<tag>/loco/ (+ export_loco_log.json)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, json, os, sys, time
import numpy as np
from mathutils import Matrix, Vector, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_export_lib as L
import rj_skeleton as rj

RJW = f"{RJ_ROOT}"
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SRC_KIND = os.environ.get("RJ_LOCO_SRC", "p12")
CFG = L.CFG
if SRC_KIND == "p2":
    SRC = os.path.join(RJW, "SourceArt/car/p2_retarget/clips")
    ALL = ["A_Idle", "A_Walk", "A_Run", "A_PunchCross_R", "A_LandRoll"]
    JET_SIDE = os.path.join(RJW, "SourceArt/car/p12_retarget/r8B/inputs/jet_sidecars")
    P12V = None
else:
    sys.path.insert(0, os.path.join(RJW, "Tools/blender/car/p12_retarget"))
    import p12cfg
    PC = p12cfg.load()
    SRC = PC["dirs"]["clips"]; JET_SIDE = PC["snap"]["jet_sidecars"]; P12V = PC["version"]
    ALL = list(p12cfg.jet_clips(PC))
SEL = [c for c in ARGV if c in ALL] or ALL
OUT = os.path.join(CFG["paths"]["out"], "loco")
os.makedirs(OUT, exist_ok=True)
FPS = 120
H = float(CFG["scale"])
AIRZ = float(CFG["body_rest_z_cm"])
T0 = time.time()

rig = L.load_car(rj)
ao, R = rj.build_armature(rig)
rj.set_scene_fps(FPS)
RJ = json.load(open(CFG["paths"]["rig_json"]))
PIV = {g: Vector(v) for g, v in RJ["pivots"].items()}
PAR = RJ["parent"]
ROBOT = rig.parts[rj.ROBOT_STAGE]
W_A = np.array([rig.geo[o.name][0] for o in ROBOT])
LOGP = os.path.join(OUT, "export_loco_log.json")
LOG = {"config": CFG["_path"], "source": SRC_KIND, "source_dir": SRC, "p12_version": P12V,
       "gpar_vs_rigjson": {g: [rig.gpar[g], PAR.get(g)] for g in rig.groups if rig.gpar[g] != PAR.get(g)}, "clips": {}}
if ARGV and os.path.exists(LOGP):                       # a partial run keeps the other clips' log rows
    LOG["clips"] = json.load(open(LOGP)).get("clips", {})
print("rig ok", len(rig.groups), "groups", len(ROBOT), "robot parts", f"{time.time() - T0:.1f}s", flush=True)
if SRC_KIND == "p12":
    # the P12 rig snapshot must be the exporter's rig (same pivots and parents), else the clips would not fit this skeleton
    PR = json.load(open(PC["snap"]["rig_json"]))
    dp = max((Vector(PR["pivots"][g]) - PIV[g]).length for g in rig.groups)
    assert dp < 1e-9 and all(PR["parent"][g] == PAR[g] for g in rig.groups), ("P12 rig snapshot differs from the export rig", dp)
    LOG["p12_rig_vs_export_rig_max_pivot_diff"] = dp


def fk(wloc, quats, order, lo=None):
    q = {g: Quaternion(quats[i]) for i, g in enumerate(order)}
    Mw = Matrix.Translation(Vector(wloc)) @ Matrix.Scale(H, 4)
    M = {}
    todo = list(order)
    while todo:                                           # parents first
        for g in list(todo):
            p = PAR.get(g)
            if p and p not in M:
                continue
            loc = PIV[g] - (PIV[p] if p else Vector((0, 0, 0)))
            if lo and g in lo:
                loc = loc + lo[g]
            M[g] = (Mw if not p else M[p]) @ Matrix.Translation(loc) @ q[g].to_matrix().to_4x4()
            todo.remove(g)
    return Mw, M


def centroid_row(P, i, t):
    pts = np.array([list(P[o.name][i].translation) for o in ROBOT])
    c = (pts * W_A[:, None]).sum(0) / W_A.sum()
    return [round(t, 5), round(float(c[0]), 2), round(float(-c[1]), 2), round(float(c[2]), 2)]


def cz_at(cen, t):
    ts = [r[0] for r in cen]; zs = [r[3] for r in cen]
    return float(np.interp(t, ts, zs))


KEEP = ("layer", "additive_ref", "hit_from", "supine", "supine_end", "roll_type", "end_run_phase", "aim_axis", "end_body",
        "can_move_t", "yaw_track_deg", "hit_limb", "hit_t", "hit_reach_m", "contact_ground_speed_mps_median")
for name in SEL:
    tc = time.time()
    src = os.path.join(SRC, f"{name}.json")
    d = json.load(open(src))
    F = d["frames"]; n = len(F); order = d["order"]
    assert n == d["keys"], (name, n, d["keys"])
    assert set(order) == set(rig.groups), (name, sorted(set(order) ^ set(rig.groups)))
    LO = d.get("loc_offsets_chain") or {}
    assert all(len(v) == n for v in LO.values()), name
    P = {"root": [Matrix.Identity(4) for _ in range(n)], "body": []}
    for g in rig.groups:
        P[g] = []
    corr = {"body": rj.G_REST.inverted() @ R["body"]}
    for g in rig.groups:
        corr[g] = (rj.G_REST @ Matrix.Translation(rig.piv[g] * rj.S8 * rj.CM)).inverted() @ R[g]
    for i, f in enumerate(F):
        Mw, M = fk(f[0], f[1:], order, {g: Vector(v[i]) for g, v in LO.items()})
        P["body"].append(rj.to_cm(rj.rigid(Mw)[0]) @ corr["body"])
        for g in rig.groups:
            P[g].append(rj.to_cm(rj.rigid(M[g])[0]) @ corr[g])
    rj.fill_rigid(rig, R, P, n)
    act = rj.write_action(ao, R, P, name)
    fbx_tmp = os.path.join(OUT, f"{name}.tmp.fbx")
    exp = rj.export_clip(ao, act, fbx_tmp, n, FPS)
    os.replace(fbx_tmp, os.path.join(OUT, f"{name}.fbx"))
    dur = round((n - 1) / FPS, 5)
    cen = [centroid_row(P, i, i / FPS) for i in range(0, n, 5)]
    if (n - 1) % 5:
        cen.append(centroid_row(P, n - 1, dur))
    jet = json.load(open(os.path.join(JET_SIDE, f"{name}.json")))
    kk = float((d.get("mapping") or {}).get("k_eff") or (dur / float(jet["duration"])))
    bounds = []
    for b in jet.get("boundaries") or []:
        t = round(min(float(b["t"]) * kk, dur), 5)
        before, after = (b.get("centroid_above_root_cm") or [None, None])[:2]
        c_t = round(cz_at(cen, t), 2)
        air_before = before is not None and abs(float(before) - 400.0) < 1.0
        bounds.append({"t": t, "kind": b["kind"], "centroid_above_root_cm": [AIRZ if air_before else c_t, c_t],
                       "note": ("from an air clip (the car's air centroid AirCentroidZ above root) into this ground clip"
                                if air_before else "continuous: the same root plane and body height on both sides (as the jet's)")
                       + f" (jet: {b.get('centroid_above_root_cm')})"})
    phases = [{"t0": round(float(p["t0"]), 5), "t1": round(min(float(p["t1"]), dur), 5), "kind": p["kind"]} for p in d["phases"]]
    stages = {s: [] for s in CFG["stage_ids"]}
    stages[rj.ROBOT_STAGE] = [[0.0, dur]]
    ff = d["foot_flat"]
    side = {"clip": name, "char": "car", "fps": FPS, "duration": dur, "frames_film": None, "keys": n,
            "carrier_speed": d["carrier_speed"], "loop": d["loop"], "push_foot": None, "takeoff_time": None, "switch_t": None,
            "phases": phases, "boundaries": bounds, "end_body": None, "stages": stages, "events": d["events"],
            "morph": {},
            "centroid": cen,
            "centroid_space": "cm relative to root, UE component space (Blender x, -y, z): +Y = forward (read as is: "
                              "DA_Car.bSidecarYIsUE = true)",
            "foot_flat": ff, "foot_contact": d.get("foot_contact") or ff, "ground_cm": 0.0, "fixes": [],
            "derived_from": d.get("derived_from")}
    for k in KEEP:
        if k in d:
            side[k] = d[k]
    if "chain" in d:                                       # the jet's roll chain window, in the car's clip seconds
        ch = dict(d["chain"])
        for k in ("chain_in", "chain_out"):
            if isinstance(ch.get(k), (int, float)):
                ch[k] = round(ch[k] * kk, 5)
        ch["note"] = (ch.get("note") or "") + f" (car: the jet's times x k' {kk:.5f})"
        side["chain"] = ch
    if d.get("loop") and isinstance(jet.get("loop_seam"), dict):
        side["loop_seam"] = {"note": "the last key repeats key 0 (keys - 1 = one cycle), as the jet's loops"}
    air = [p for p in phases if p["kind"] == "air"]
    side["notes"] = (f"car robot {name} (P12 group-level retarget of the jet's {name}, lambo_p12 / lambo_moves; s_r "
                     f"{(d.get('mapping') or {}).get('s_r', 0):.5f}, time x k' {kk:.5f}) on the {CFG['tag']} skeleton "
                     "(export_loco_car.py). root is keyed identity (in place); move the actor at carrier_speed (play rate = v / "
                     "carrier_speed on ground). Only stage 43 (the robot) is visible."
                     + (f" Air phase(s) {[(p['t0'], p['t1']) for p in air]}: the visible centroid is held at AirCentroidZ "
                        f"{AIRZ} cm above root where the jet holds its own at 400 cm." if air else "")
                     + (" Loop: the last key equals the first." if d.get("loop") else ""))
    side["export"] = {"tag": CFG["tag"], "tool": "Tools/blender/car/export/export_loco_car.py", "source": src,
                      "source_kind": SRC_KIND, "source_sha256": L.sha256(src), "keys": n, "bones": len(ao.data.bones),
                      "body_bone": "RIG_WORLD = the chain origin", "nonrigid": act["rj_nonrigid"],
                      "loc_offsets": sorted(LO), "pods_off": (d.get("mapping") or {}).get("pods_off")}
    json.dump(side, open(os.path.join(OUT, f"{name}.json"), "w"), indent=1)
    LOG["clips"][name] = {"keys": n, "duration": dur, "export": exp, "nonrigid": act["rj_nonrigid"],
                          "centroid_z_t0": cen[0][3], "centroid_z_range": [min(r[3] for r in cen), max(r[3] for r in cen)],
                          "boundaries": bounds, "seconds": round(time.time() - tc, 1)}
    bpy.data.actions.remove(act)
    print("EXPORTED", name, n, "keys", json.dumps(exp), "centroid0", cen[0], flush=True)
json.dump(LOG, open(LOGP, "w"), indent=1, default=str)
print("LOCO_DONE", len(SEL), round(time.time() - T0, 1), flush=True)
