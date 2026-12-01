"""make_car_config.py - writes ~/MiamiBlueTransformer/07_chain/export_tools/configs/car_<tag>.json from a SNAPSHOT of the car game
master (snapshot_inputs.sh), so the whole car export is config driven and works for any stage count (round 8: 43 41 34 32;
round 9 may give 43 32 or 43 34 32).

  memgate.py run --need 4 -- Blender -b --factory-startup SourceArt/car/export/<tag>/_input/car_master_p10.blend \
      --python Tools/blender/car/export/make_car_config.py -- <tag>

Read from the master: the stage collections (Stage_<id>), their part / group membership (wheel groups present per stage),
the timeline markers (clip windows) and the materials per stage (graphite second section on a mid stage). From the sidecars:
every transform clip the master has (and its stage ids). From the chain config (snapshot chain_car.json): H, the stage order.
Never edits the master (no save)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, json, os, sys

argv = sys.argv[sys.argv.index("--") + 1:]
TAG = argv[0]
RJW = f"{RJ_ROOT}"
OUT = os.path.join(RJW, "SourceArt/car/export", TAG)
INP = os.path.join(OUT, "_input")
CONF = os.path.expanduser(f"~/MiamiBlueTransformer/07_chain/export_tools/configs/car_{TAG}.json")
chain = json.load(open(os.path.join(INP, "chain_car.json")))
H = float(chain["car"]["H_m"])
ORDER = chain["stages"]["order"]                      # 43 41 42 34 32
PREFIX = "Stage_"
present = [c.name[len(PREFIX):] for c in bpy.data.collections if c.name.startswith(PREFIX)]
stages_ids = [s for s in ORDER if s in present]
assert set(stages_ids) == set(present), (present, ORDER)
ROBOT, VEH = ORDER[0], ORDER[-1]
assert ROBOT in stages_ids and VEH in stages_ids


def mesh_name(s):
    return "SK_CarRobot" + s if s == ROBOT else ("SK_Car" + s if s == VEH else "SK_CarStage" + s)


# clips: markers that have a sidecar
sc = bpy.context.scene
mk = sorted([(m.frame, m.name) for m in sc.timeline_markers])
side_dir = os.path.join(INP, "clips")
clips = [n for f, n in mk if os.path.exists(os.path.join(side_dir, n + ".json"))]
clip_stages = {}
for c in clips:
    sd = json.load(open(os.path.join(side_dir, c + ".json")))
    clip_stages[c] = sorted(sd["stages"])
    for s in sd["stages"]:
        assert s in stages_ids, (c, s, stages_ids)
SPEC_ROLES = {"FoldLevelL": "A_FoldDrive_L", "FoldLevelR": "A_FoldDrive_R", "FoldDiveL": "A_FoldDrive_L",
              "FoldDiveR": "A_FoldDrive_R", "JetPose": "A_CarPose", "UnfoldRunL": "A_UnfoldRun_L", "UnfoldRunR": "A_UnfoldRun_R",
              "UnfoldFall": "A_UnfoldFall"}
missing_roles = {r: c for r, c in SPEC_ROLES.items() if c not in clips}

# materials per stage: the stage's own (tripo) material -> MS_Car<id>; a graphite section keeps its master name
mats = {}
groups_of_stage = {}
for s in stages_ids:
    for o in bpy.data.collections[PREFIX + s].objects:
        if o.type != "MESH":
            continue
        groups_of_stage.setdefault(s, set()).add(o.parent.name[4:])
        for sl in o.material_slots:
            if sl.material:
                mats.setdefault(sl.material.name, set()).add(s)
slot_of_material = {}
for m, ss in sorted(mats.items()):
    assert len(ss) == 1, (m, ss)
    s = next(iter(ss))
    slot_of_material[m] = m if m.startswith("M_Graphite_Mech") else f"MS_Car{s}"
# junctions with A_Run (P2's retargeted run): the fold starts on A_Run key ka0 (p10_result), the unfold ends on the
# A_Run key its sidecar anchor names
import re
res = json.load(open(os.path.join(INP, "p10_result.json")))
run_junctions = []
for c in clips:
    info = res.get("clips", {}).get(c, {}).get("info", {})
    if "ka0" in info:
        run_junctions.append(["A_Run", int(info["ka0"]), c, "start"])
    sd = json.load(open(os.path.join(side_dir, c + ".json")))
    m = re.search(r"A_Run key (\d+)", str(sd.get("anchor", "")))
    if m:
        run_junctions.append([c, "end", "A_Run", int(m.group(1))])
WHEELS = [{"name": "FWHEEL_L", "group": "FWHEEL_L", "steer": True}, {"name": "FWHEEL_R", "group": "FWHEEL_R", "steer": True},
          {"name": "RWHEEL_L", "group": "RWHEEL_L", "steer": False}, {"name": "RWHEEL_R", "group": "RWHEEL_R", "steer": False}]
cfg = {
    "name": f"car_{TAG}",
    "tag": TAG,
    "description": f"Miami Blue car robot, game master snapshot {TAG} (made by make_car_config.py from {INP}). Car-only "
                   "wrappers: RobotJetWorld/Tools/blender/car/export. Stage list from the master's Stage_<id> collections.",
    "paths": {
        "master": os.path.join(INP, "car_master_p10.blend"),
        "sidecars": os.path.join(INP, "clips"),
        "chain_npz": os.path.join(INP, "work/chain.npz"),
        "rig_json": os.path.join(INP, "rig.json"),
        "wheel_seeds": os.path.join(INP, "wheels_p3.json"),
        "chain_config": os.path.join(INP, "chain_car.json"),
        "out": OUT,
        "run_dir": os.path.join(OUT, "_run"),
    },
    "scale": H,
    "body_rest_z_cm": round(50.0 * H, 4),
    "airz_note": f"body rest = AIRZ_CM = 50 x H = {50 * H:.2f} cm (the master's air rule uses this value; the chain config rounds "
                 f"it to {chain['car']['AIRZ_CM']}). DA_Car.AirCentroidZ must use the same {50 * H:.2f}.",
    "rig": {"collection": "RIG", "world": "RIG_WORLD", "prefix": "RIG_", "not_groups": ["RIG_WORLD"]},
    "stage_collection_prefix": PREFIX,
    "stages": [{"id": s, "collection": PREFIX + s, "mesh": mesh_name(s), "slots": {"mode": "single", "name": f"MS_Car{s}"}}
               for s in stages_ids],
    "robot_stage": ROBOT,
    "vehicle_stage": VEH,
    "feet": {"L": "FOOT_L", "R": "FOOT_R"},
    "nose": None,
    "body_bone": {"mode": "chain_origin", "torso": "TORSO",
                  "note": "body = the chain origin (TORSO world - pivot x H), identity rotation, as the retargeted loco clips"},
    "materials": {
        "slot_of_material": slot_of_material,
        "lamp_slot": "MS_CarLamp",
        "max_mask": 2048,
        "classes": {
            "_source": "SPEC_LAMBO 5.3 starting values (R roughness, G metallic, B coat); unclassified texels keep the Tripo ORM",
            "paint": {"mask": [0.35, 0.70, 1.0], "hue_halfwidth": 0.04, "sat_pct": 10, "hue_stage": VEH,
                      "ref_s_min": 0.3, "ref_v_min": 0.3, "v_min": 0.15,
                      "note": "paint hue = median hue of the vehicle stage's saturated texels; sat floor = the 10th percentile "
                              "of the clearly painted texels (hue band, s >= ref_s_min, v >= ref_v_min) of each stage"},
            "glass": {"mask": [0.05, 0.0, 1.0], "v_max": 0.12, "s_max": 0.25},
            "graphite": {"mask": [0.50, 0.70, 0.1], "s_max": 0.15, "v_min": 0.12, "v_max": 0.60},
            "rim": {"mask": [0.30, 0.90, 0.3], "v_max": 0.25},
            "tyre": {"mask": [0.85, 0.0, 0.0], "r_frac": 0.8},
            "lamp": {"mask": [0.10, 0.0, 1.0], "v_min": 0.80, "s_max": 0.20, "head_groups": ["HOOD"],
                     "tail_rear_frac": 0.12, "stages": [VEH, ROBOT],
                     "note": "face-level: a face whose basecolor (UV centroid + corners) is high value / low saturation, on a "
                             "head_groups part (Y headlamps; on the robot the Y chest lamps) or in the rear tail_rear_frac of "
                             "the car length (tail lamps)"},
        },
    },
    "sockets": [
        {"kind": "wheels_car", "file": "wheels.json", "clip": "A_CarPose", "key": 0, "stage": VEH, "root": "ground",
         "ground": 0.0, "spin_sign_ue": -1, "wheels": WHEELS, "stage_hubs": "all",
         "cylinder": {"r_fac": 1.15, "half_w_add_cm": 1.5},
         "k_spokes": {"k_max": 40, "tol_cm": 0.3, "rim_r_frac": 0.8}},
        {"kind": "car_guns", "file": "sockets.json", "clip": "A_CarPose", "key": 0, "bone": "HOOD",
         "guns": {"CarGun_L": 1, "CarGun_R": -1},
         "place": {"x_frac": 0.55, "z_frac": 0.35, "window_cm": 10.0, "ahead_cm": 2.0,
                   "note": "front intakes by rule: x = +-x_frac x half the car width, z = z_frac x the car height, on the "
                           "car's front surface (the nearest-forward vertex within window_cm), ahead_cm in front of it"}},
        {"kind": "muzzle", "file": "sockets.json", "name": "Muzzle_R", "bone": "FOREARM_R", "hand": "HAND_R",
         "jet": {"past_fist_cm": 25.0, "outside_cm": 54.6, "H_m": 8.0},
         "note": "v0 placement: the jet's Muzzle_R recipe (SourceArt/props/sockets.json) x H / 8 in the robot bind pose; "
                 "re-check at A_ShootAim_R frame 0 once P12 retargets it (SPEC 2.9 blaster row)"},
    ],
    "clips": {"fps": 120, "order": clips, "stages": clip_stages, "spec_roles": SPEC_ROLES, "missing_roles": missing_roles},
    "verify": {"run_json": os.path.join(INP, "A_Run_p2.json"), "run_junctions": run_junctions,
               "robot_height_cm": round(H * 100, 4), "keys_per_clip": 6, "vertex_tol_cm": 0.02, "junction_tol_cm": 1.0,
               "wheel_tol_cm": 0.5, "contact_tol_cm": 1.0, "spin_keys": 121,
               "junctions": [[a, "end", "A_CarPose", "start"] for a in clips if a.startswith("A_FoldDrive")]
                            + [["A_CarPose", "end", b, "start"] for b in clips if b.startswith("A_Unfold")],
               "centroid_clip": next((c for c in clips if c.startswith("A_FoldDrive_L")), clips[0])},
}
os.makedirs(os.path.dirname(CONF), exist_ok=True)
json.dump(cfg, open(CONF, "w"), indent=1)
print("CONFIG", CONF, "stages", stages_ids, "clips", clips, "missing", missing_roles, "groups/stage",
      {s: len(g) for s, g in groups_of_stage.items()})
