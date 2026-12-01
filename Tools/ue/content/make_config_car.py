"""CAR COPY of make_config.py (SPEC_LAMBO 2.12: copied, never parametrized in place). URJGameConfig for the car at
/Game/RobotJet/Data/Car/DA_GameConfig_Car. NOT RUN by lambo_proxy_car: the data assets (DA_GameConfig_Car, DA_A_* clip data,
DA_Car) belong to phase 2 after the C++ lands, so this script refuses to run unless RJ_MAKE_CONFIG_CAR=1. Meshes point at the
C7 proxy (/Game/RobotJet/Car/Proxy/SK_ProxyCar32 in the vehicle slot) until the Tripo art exists; phase 2 reviews every slot.
Run (phase 2 only): RJ_MAKE_CONFIG_CAR=1 Tools/ue/run_py.sh Tools/ue/content/make_config_car.py <tag>
-> Tools/ue/content/_out/make_config_car.json
Steps (env RJ_CAR_STEPS, comma list; default "proxy"):
  proxy  (Lambo phase 2A1) the C7 proxy car's data: clip data DA_A_CarPose / DA_A_WheelSpinTest / DA_A_WheelSteerTest /
         DA_A_CarPoseOffsetY in /Game/RobotJet/Data/Car/ProxyClips (from SourceArt/car/proxy/clips/*.json), the config
         DA_GameConfig_CarProxy (SK_ProxyCar32 in the leader AND the vehicle slot, jet_pose = DA_A_CarPose, no robot clips, no
         cue asset, the jet's shared FX read only) and the def DA_CarProxy (PawnClass ARJCarCharacter, wheels from
         SourceArt/car/proxy/wheels_proxy.json with their stage_hubs, WB / Drive capsule from its wheelbase / track, the
         air centroid 50 x H, capsule 160 / 400 x s, sidecar Y in UE space). `-rjchar=carproxy` spawns it.
  car    the real car's DA_GameConfig_Car (below; waits for the Tripo art: not run in phase 2A1)
--- the jet original's docstring follows ---
ue_content item 2b: URJGameConfig at /Game/RobotJet/Data/DA_GameConfig (re-runnable, updated in place).
Fills every slot whose asset exists: meshes, clip data by role, audio cues / submix / limiter, FX systems, crack decal,
surface_by_phys_mat (PM_Hard/Soft/Snow/Water). Missing assets leave the slot empty (C++ uses placeholders).
P44: the clip / mesh / FX / scorch-decal slots of cpp_interfaces "P44" (want_missing lists the ones still empty; pivot, kick
and strafe clips are optional this round). The Tuning map is never touched.
Run: Tools/ue/run_py.sh Tools/ue/content/make_config.py <tag>  -> Tools/ue/content/_out/make_config.json"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, setp

if os.environ.get("RJ_MAKE_CONFIG_CAR") != "1":
    raise SystemExit("make_config_car: phase 2 owns the car data assets; set RJ_MAKE_CONFIG_CAR=1 to run")
REP = rjlib.Report("make_config_car")
G_DATA = "/Game/RobotJet/Data/Car"
G_DATA_JET = "/Game/RobotJet/Data"
G_CHAR = "/Game/RobotJet/Car/Proxy"   # the C7 proxy; the Tripo art goes to /Game/RobotJet/Car/Character
G_CLIPS = f"{G_DATA}/Clips"
G_AUDIO = "/Game/RobotJet/Audio"
G_FX = "/Game/RobotJet/FX"

# proxy: one stage. The LEADER (GetMesh, RJCharacter.cpp:203 MeshRobot43) runs the anim instance and the followers copy its
# pose (SetLeaderPoseComponent), so the proxy fills BOTH slots (proxy_car_review problem 5): the leader drives the pose, the
# stage-32 follower is the one shown (sidecar stages '32' only -> mask bit 16: Jet32 visible, GetMesh hidden, as in the
# jet's own jet form). Phase 2 confirms exactly one visible copy in Drive. The real car: SK_CarRobot43 (leader),
# SK_CarStage41/42/34, SK_Car32 (2.7).
MESHES = {"mesh_robot43": "SK_ProxyCar32", "mesh_jet32": "SK_ProxyCar32"}
CLIPS = {"run": "A_Run", "walk": "A_Walk", "idle": "A_Idle", "fold_level_l": "A_FoldLevel_L", "fold_level_r": "A_FoldLevel_R",
         "fold_dive_l": "A_FoldDive_L", "fold_dive_r": "A_FoldDive_R", "jet_pose": "A_CarPose", "unfold_fall": "A_UnfoldFall",
         "fall_pose": "A_FallPose", "fall_loop": "A_FallLoop", "land_roll": "A_LandRoll", "land_heavy": "A_LandHeavy",
         "land_light": "A_LandLight"}
FX = {"afterburner": "NS_Afterburner", "foot_dust": "NS_FootDust", "snow_puff": "NS_SnowPuff", "splash": "NS_Splash",
      "wake": "NS_Wake", "land_dust": "NS_LandDust", "debris": "NS_Debris", "sparks": "NS_Sparks",
      "scrape_sparks": "NS_ScrapeSparks", "jet_wash": "NS_JetWash", "wind_lines": "NS_WindLines",
      "foot_grass": "NS_FootGrass"}   # m3 brief 5: the PM_Soft footstep / landing puff (fx m2)
# P44 (SPEC v3 11.1 / cpp_interfaces P44): slot -> candidate clip names (the first one that exists fills it; empty = C++ fallback)
P44_CLIPS = {"pivot_l": ["A_Pivot_L"], "pivot_r": ["A_Pivot_R"],
             "turn_l90": ["A_TurnInPlace_L90"], "turn_r90": ["A_TurnInPlace_R90"],
             "turn_l180": ["A_TurnInPlace_L180"], "turn_r180": ["A_TurnInPlace_R180"],
             "punch_jab": ["A_PunchJab_L"], "punch_cross": ["A_PunchCross_R"], "punch_hook": ["A_PunchHook_R"],
             "kick_front": ["A_KickFront_R"], "shoot_aim": ["A_ShootAim_R"], "shoot_recoil": ["A_ShootRecoil_R"],
             "hurt_f": ["A_HurtFlinch_F"], "hurt_l": ["A_HurtFlinch_L"], "hurt_r": ["A_HurtFlinch_R"],
             "knock_back": ["A_KnockBack"], "land_roll_mirror": ["A_LandRoll_Mirror"], "land_roll_tuck": ["A_LandRoll_Tuck"],
             "crash_fall_back": ["A_CrashFallBack"], "land_back": ["A_LandBack"], "getup_back": ["A_GetUpBack"],
             "strafe_l": ["A_StrafeWalk_L"], "strafe_r": ["A_StrafeWalk_R"]}
P44_OPTIONAL = {"pivot_l", "pivot_r", "kick_front", "strafe_l", "strafe_r"}   # not built this round (phase 2 / fallbacks)
P44_MESHES = {"arm_blaster": "/Game/RobotJet/Props/SM_ArmBlaster", "missile": "/Game/RobotJet/Props/SM_Missile"}
P44_FX = {"blaster_bolt": "NS_BlasterBolt", "blaster_muzzle": "NS_BlasterMuzzle", "blaster_impact": "NS_BlasterImpact",
          "tracer_jet": "NS_Tracer_Jet", "jet_muzzle": "NS_JetMuzzle", "gun_impact": "NS_GunImpact",
          "punch_impact": "NS_PunchImpact", "crash_impact": "NS_CrashImpact", "explosion_big": "NS_Explosion_Big",
          "damage_smoke": "NS_DamageSmoke", "missile_trail": "NS_MissileTrail", "overheat_vent": "NS_OverheatVent",
          "vapor_cone": "NS_VaporCone"}   # vapor_cone: P40 slot, filled here too (C++ also loads it by path)
AUDIO = {"audio_cues": f"{G_AUDIO}/DA_AudioCues_Car", "master_submix": f"{G_AUDIO}/SM_Master", "master_limiter": f"{G_AUDIO}/SFX_MasterLimiter"}
# m3: every slot the game expects filled (reported as want_missing when its asset is absent)
WANT = list(MESHES) + list(CLIPS) + ["audio_cues", "master_submix", "master_limiter"] + list(FX) + ["crack_decal"] \
    + [k for k in P44_CLIPS if k not in P44_OPTIONAL] + list(P44_MESHES) + list(P44_FX) + ["scorch_decal"]
SURF = {"PM_Hard": "HARD", "PM_Soft": "SOFT", "PM_Snow": "SNOW", "PM_Water": "WATER"}


def slot(cfg, prop, path, filled, missing):
    a = rjlib.load(path)
    if a is None:
        missing.append(prop)
        setp(cfg, prop, None)
        return
    if setp(cfg, prop, a, REP):
        filled[prop] = a.get_name()
    else:
        missing.append(prop + " (type)")


# ------------------------------------------------------------------ car (lambo_ingame_v0: the real r8B character)
G_CAR_CHAR = "/Game/RobotJet/Car/Character"
# the export tag (lambo_moves): an argument (`-script="make_config_car.py r9D"`) or RJ_CAR_TAG, default r8B; the on-foot clips'
# sidecars from RJ_LOCO_TAG (default = the tag), as import_car_robot.py
_ARGT = [a for a in sys.argv[1:] if __import__("re").fullmatch(r"r\d+[A-Za-z0-9]*", a)]   # an export tag like r8B / r9D
CAR_TAG = _ARGT[0] if _ARGT else os.environ.get("RJ_CAR_TAG", "r8B")
CAR_SRC = f"{RJ_ROOT}/SourceArt/car/export/{CAR_TAG}"
CAR_LOCO = os.path.expanduser(f"{RJ_ROOT}/SourceArt/car/export/{os.environ.get('RJ_LOCO_TAG', CAR_TAG)}/loco")
CAR_MESHES = {"mesh_robot43": "SK_CarRobot43", "mesh_stage41": "SK_CarStage41", "mesh_stage42": None,
              "mesh_stage34": "SK_CarStage34", "mesh_jet32": "SK_Car32"}
# config slot -> car clip. lambo_moves (11-30): every role has its own real car clip (the P12 retargets of the jet's clips +
# the fold master's transform clips); the jet's optional P44 slots pivot / kick / strafe stay empty as for the jet (C++
# fallbacks). unfold_fall: the fold master's A_UnfoldFall when it exists (PLAN contract 3, fold9), else v0's slot filler
# A_UnfoldRun_L (the Drive press in the air is ignored until the transforms role builds the air unfold).
CAR_ROLES = {"run": "A_Run", "walk": "A_Walk", "idle": "A_Idle",
             "fold_level_l": "A_FoldDrive_L", "fold_level_r": "A_FoldDrive_R",
             "fold_dive_l": "A_FoldDrive_L", "fold_dive_r": "A_FoldDrive_R",
             "jet_pose": "A_CarPose", "unfold_fall": ["A_UnfoldFall", "A_UnfoldRun_L"],
             "fall_pose": "A_FallPose", "fall_loop": "A_FallLoop",
             "land_roll": "A_LandRoll", "land_heavy": "A_LandHeavy", "land_light": "A_LandLight",
             "turn_l90": "A_TurnInPlace_L90", "turn_r90": "A_TurnInPlace_R90", "turn_l180": "A_TurnInPlace_L180",
             "turn_r180": "A_TurnInPlace_R180",
             "punch_jab": "A_PunchJab_L", "punch_cross": "A_PunchCross_R", "punch_hook": "A_PunchHook_R",
             "shoot_aim": "A_ShootAim_R", "shoot_recoil": "A_ShootRecoil_R",
             "hurt_f": "A_HurtFlinch_F", "hurt_l": "A_HurtFlinch_L", "hurt_r": "A_HurtFlinch_R", "knock_back": "A_KnockBack",
             "land_roll_mirror": "A_LandRoll_Mirror", "land_roll_tuck": "A_LandRoll_Tuck",
             "crash_fall_back": "A_CrashFallBack", "land_back": "A_LandBack", "getup_back": "A_GetUpBack"}
CAR_EMPTY = ["pivot_l", "pivot_r", "kick_front", "strafe_l", "strafe_r"]
# every clip role of URJGameConfig (RJCharacter.cpp LoadConfig): the missing-role log runs over all of them
ALL_ROLES = list(CAR_ROLES) + CAR_EMPTY
# PLAN contract 1: the car's cue asset (sound role); used when it exists at run time, else the jet's (read only), as in v0
CAR_CUES = "/Game/RobotJet/Data/Car/DA_AudioCues_Car"
JET_CUES = "/Game/RobotJet/Audio/DA_AudioCues"
TUNING_TABLE = f"{RJ_ROOT}/docs/status/lambo_tuning_table.md"


def car_sidecar(name, must=True):
    import json
    for f in (f"{CAR_SRC}/clips/{name}.json", f"{CAR_LOCO}/{name}.json"):
        if os.path.exists(f):
            return json.load(open(f))
    if must:
        raise RuntimeError(f"no sidecar for {name} under {CAR_SRC}")
    return None


def role_clip(v):
    """a role's clip name: the first candidate whose sidecar + imported anim exist"""
    for n in ([v] if isinstance(v, str) else v):
        if car_sidecar(n, must=False) is not None and rjlib.load(f"{G_CAR_CHAR}/Anims/{n}") is not None:
            return n
    return None


def clip_tuning(sides):
    """the tuning table's "car clip" rows (lambo_tuning_table.md), from the car's own clips: the jet's clip-time constants x the
    car clip's time scale k' (its duration / the jet clip's), or the clip's own events / lengths"""
    import json
    jet = lambda n: json.load(open(f"{rjlib.SA}/character/{'clips' if n in ('A_Run', 'A_LandRoll', 'A_FallPose') else 'loco'}/{n}.json"))
    kk = lambda n: float(sides[n]["duration"]) / float(jet(n)["duration"])
    tun, vec, src = {}, {}, {}
    pc = [sides.get(n) for n in ("A_PunchJab_L", "A_PunchCross_R", "A_PunchHook_R")]
    if all(pc):
        vec["PunchLength"] = [float(p["duration"]) for p in pc]
        vec["PunchHitT"] = [next((float(e["t"]) for e in p["events"] if e["name"] == "hit"), float(p.get("hit_t", 0.2))) for p in pc]
        src["PunchLength/PunchHitT"] = "the car punch clips' lengths and 'hit' events (jab, cross, hook)"
    if "A_LandRoll" in sides:
        k = kk("A_LandRoll")
        tun["RollChainLoopStart"] = round(0.30 * k, 5); tun["RollChainLoopEnd"] = round(0.69 * k, 5)
        vec["RollBlendRange"] = [round(0.10 * k, 5), round(0.16 * k, 5), 0.0]
        tun["RollChainOutJitter"] = round(0.03 * k, 5)
        src["Roll*"] = f"the jet's 0.30 / 0.69 / (0.10, 0.16) / 0.03 s x A_LandRoll's k' {k:.5f}"
    if "A_LandLight" in sides:
        tun["WallStaggerTime"] = round(0.55 * kk("A_LandLight"), 5)
        src["WallStaggerTime"] = f"0.55 s x A_LandLight's k' {kk('A_LandLight'):.5f}"
    if "A_LandBack" in sides:
        tun["CrashLandTime"] = float(sides["A_LandBack"]["duration"])
        src["CrashLandTime"] = "A_LandBack's length"
    if "A_Run" in sides:
        r = sides["A_Run"]; fl = next((float(e["t"]) for e in r["events"] if e["name"] == "footstep" and e.get("side") == "L"), None)
        if fl is not None:
            tun["WalkPhaseOffset"] = round(fl / float(r["duration"]), 5)
            src["WalkPhaseOffset"] = "A_Run's left footstep / its length (the jet: 0.0833 / 1.0 = its 0.0833)"
    return tun, vec, src


def car_tuning():
    """the per-character rows of lambo_tuning_table.md with a numeric car value (float x1 / 'a / b' / 'a / b / c')"""
    tun, vec = {}, {}
    for line in open(TUNING_TABLE):
        if not line.startswith("|"):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 8 or c[5] != "per-character" or c[1] in ("CapsuleRadius", "CapsuleHalfHeight"):
            continue
        try:
            nums = [float(x) for x in c[7].split("/")]
        except ValueError:
            continue
        if len(nums) == 1 and c[2] in ("float", "double", "int32", "int"):
            tun[c[1]] = nums[0]
        elif len(nums) in (2, 3):
            vec[c[1]] = nums + [0.0] * (3 - len(nums))
    return tun, vec


def step_car():
    import json
    assert G_CLIPS.startswith("/Game/RobotJet/Data/Car/")
    # 1. clip data (the car's own clips; the jet's /Game/RobotJet/Data/Clips is never touched)
    roles = {p: role_clip(v) for p, v in CAR_ROLES.items()}
    names = sorted({n for n in roles.values() if n} | {"A_UnfoldRun_L", "A_UnfoldRun_R"})
    clips, sides = {}, {}
    for name in names:
        sc = car_sidecar(name)
        seq = rjlib.load(f"{G_CAR_CHAR}/Anims/{name}")
        if seq is None:
            REP.err(f"clip {name}", "anim missing under " + G_CAR_CHAR)
            continue
        fac = unreal.DataAssetFactory()
        fac.set_editor_property("data_asset_class", unreal.RJClipData.static_class())
        da, created = rjlib.ensure_asset(f"DA_{name}", G_CLIPS, unreal.RJClipData, fac)
        fill_clip_data(da, sc, seq)
        EAL.save_loaded_asset(da)
        clips[name], sides[name] = da, sc
        REP.log(f"DA_{name}", "created" if created else "updated", "centroid rows", len(da.get_editor_property("centroid")),
                "stage mask t0", da.stage_mask_at(0.0))
    # 2. the car's game config
    fac = unreal.DataAssetFactory()
    fac.set_editor_property("data_asset_class", unreal.RJGameConfig.static_class())
    cfg, created = rjlib.ensure_asset("DA_GameConfig_Car", G_DATA, unreal.RJGameConfig, fac)
    REP.log("DA_GameConfig_Car", "created" if created else "updated")
    filled, missing = {}, []
    for p, n in CAR_MESHES.items():
        if n is None:
            setp(cfg, p, None)
            continue
        slot(cfg, p, f"{G_CAR_CHAR}/{n}", filled, missing)
    for p, n in roles.items():
        if n and n in clips and setp(cfg, p, clips[n], REP):
            filled[p] = f"DA_{n}"
        else:
            missing.append(p)
    for p in CAR_EMPTY:
        setp(cfg, p, None)
    # missing-role log over EVERY clip role (only the jet's own empty P44 roles may be empty)
    role_missing = [p for p in ALL_ROLES if cfg.get_editor_property(p) is None]
    REP.check("missing_roles", {"missing": role_missing, "allowed_empty": CAR_EMPTY,
                                "unexpected": [p for p in role_missing if p not in CAR_EMPTY],
                                "unfold_fall": roles.get("unfold_fall")})
    # audio (PLAN contract 1): the car's own cue set when it exists, else the jet's (read only, as in v0)
    cues = CAR_CUES if EAL.does_asset_exist(CAR_CUES) else JET_CUES
    slot(cfg, "audio_cues", cues, filled, missing)
    slot(cfg, "master_submix", f"{G_AUDIO}/SM_Master", filled, missing)
    slot(cfg, "master_limiter", f"{G_AUDIO}/SFX_MasterLimiter", filled, missing)
    for p, n in FX.items():
        slot(cfg, p, f"{G_FX}/{n}", filled, missing)
    slot(cfg, "crack_decal", f"{G_FX}/Materials/M_Crack", filled, missing)
    for p, path in P44_MESHES.items():
        slot(cfg, p, path, filled, missing)
    for p, n in P44_FX.items():
        slot(cfg, p, f"{G_FX}/{n}", filled, missing)
    slot(cfg, "scorch_decal", f"{G_FX}/Materials/M_ScorchDecal", filled, missing)
    surf = {}
    for pm, s_ in SURF.items():
        if EAL.does_asset_exist(f"{G_DATA_JET}/PhysMats/{pm}"):
            surf[pm] = getattr(unreal.RJSurface, s_)
    setp(cfg, "surface_by_phys_mat", surf, REP)
    EAL.save_loaded_asset(cfg)
    REP.check("car_config", {"path": cfg.get_path_name(), "created": created, "filled": filled, "missing": missing,
                             "audio_cues": cues})
    # 3. the def
    wj = json.load(open(f"{CAR_SRC}/wheels.json"))
    wheels = []
    for bone in WHEEL_ORDER:
        w = wj["wheels"][bone]
        parts = []
        for stage, sh in sorted(w["stage_hubs"].items()):
            for part, pv in sorted(sh["parts"].items()):
                parts.append(unreal.RJWheelPart(stage=str(stage), part_bone=part, part_hub_cm=vec(pv["part_hub_cm"]),
                                                part_axle=vec(pv["part_axle"])))
        wh = unreal.RJWheel()
        wh.set_editor_property("bone", w["bone"])
        wh.set_editor_property("hub_bone_cm", vec(w["hub_bone_cm"]))
        wh.set_editor_property("axle_bone", vec(w["axle_bone"]))
        wh.set_editor_property("steer_axis_bone", vec(w["steer_axis_bone"]))
        wh.set_editor_property("radius_cm", float(w["radius_cm"]))
        wh.set_editor_property("steer", bool(w["steer"]))
        wh.set_editor_property("spin_sign_ue", float(w["spin_sign_ue"]))
        wh.set_editor_property("k_spokes", int(w.get("rim_symmetry_k") or wj.get("rim_symmetry") or 0))
        wh.set_editor_property("stage_hubs", parts)
        wheels.append(wh)
    car = unreal.RJCarDef()
    model = car.get_editor_property("model")
    model.set_editor_property("wb", float(wj["wheelbase_cm"]) / 100.0)
    car.set_editor_property("model", model)
    car.set_editor_property("wheels", wheels)
    half_track = 0.5 * min(float(wj["track_front_cm"]), float(wj["track_rear_cm"]))
    car.set_editor_property("capsule", unreal.Vector2D(half_track, half_track))
    fac = unreal.DataAssetFactory()
    fac.set_editor_property("data_asset_class", unreal.RJTransformerDef.static_class())
    d, created = rjlib.ensure_asset("DA_Car", G_DATA, unreal.RJTransformerDef, fac)
    s = H_PROXY / 8.0
    tun, tvec = car_tuning()
    vz = [float(sides[n]["takeoff_vz_cms"]) for n in ("A_FoldDrive_L", "A_FoldDrive_R") if n in sides and sides[n].get("takeoff_vz_cms")]
    if vz:
        tun["TakeoffVzLevel"] = tun["TakeoffVzDive"] = sum(vz) / len(vz)
    ctun, cvec, csrc = clip_tuning(sides)               # lambo_moves: every "car clip" row from the car's own clips
    tun.update(ctun); tvec.update(cvec)
    REP.check("clip_tuning", {"scalars": ctun, "vectors": cvec, "from": csrc})
    setp(d, "config", cfg, REP)
    setp(d, "pawn_class", unreal.RJCarCharacter.static_class(), REP)
    setp(d, "car", car, REP)
    setp(d, "air_centroid_z", 244.55, REP)
    setp(d, "robot_capsule", unreal.Vector2D(160.0 * s, 400.0 * s), REP)
    setp(d, "sidecar_y_is_ue", True, REP)
    setp(d, "placeholder_clips", False, REP)
    setp(d, "tuning", {k: float(v) for k, v in tun.items()}, REP)
    setp(d, "tuning_vec", {k: unreal.Vector(*[float(x) for x in v]) for k, v in tvec.items()}, REP)
    # the ground unfold (Drive -> robot running): its clips and the A_Run phase each hands over on (sidecar anchor "A_Run key N")
    run_len = float(sides["A_Run"]["duration"]) if "A_Run" in sides else 0.76667
    ends = []
    for n in ("A_UnfoldRun_L", "A_UnfoldRun_R"):
        import re
        m = re.search(r"A_Run key (\d+)", (sides.get(n) or {}).get("anchor") or "")
        ends.append(((int(m.group(1)) / 120.0) / run_len) % 1.0 if m else 0.0)
    setp(d, "unfold_run_l", clips.get("A_UnfoldRun_L"), REP)
    setp(d, "unfold_run_r", clips.get("A_UnfoldRun_R"), REP)
    setp(d, "unfold_run_end_phase", unreal.Vector2D(ends[0], ends[1]), REP)
    EAL.save_loaded_asset(d)
    cd = d.get_editor_property("car")
    REP.check("car_def", {"path": d.get_path_name(), "created": created, "pawn_class": str(d.get_editor_property("pawn_class")),
                          "wheels": [(str(w.get_editor_property("bone")), round(w.get_editor_property("radius_cm"), 4),
                                      len(w.get_editor_property("stage_hubs"))) for w in cd.get_editor_property("wheels")],
                          "wb_m": round(cd.get_editor_property("model").get_editor_property("wb"), 5),
                          "capsule": str(cd.get_editor_property("capsule")),
                          "air_centroid_z": d.get_editor_property("air_centroid_z"),
                          "robot_capsule": str(d.get_editor_property("robot_capsule")),
                          "tuning_n": len(d.get_editor_property("tuning")), "tuning_vec_n": len(d.get_editor_property("tuning_vec")),
                          "takeoff_vz": tun.get("TakeoffVzLevel"), "run_speed": tun.get("RunSpeed"),
                          "unfold_end_phase": str(d.get_editor_property("unfold_run_end_phase")),
                          "unfold_l": str(d.get_editor_property("unfold_run_l")), "unfold_r": str(d.get_editor_property("unfold_run_r"))})


# ------------------------------------------------------------------ proxy (Lambo phase 2A1)
R_ = f"{RJ_ROOT}"
PROXY_SRC = f"{R_}/SourceArt/car/proxy"
G_PCLIPS = f"{G_DATA}/ProxyClips"
PROXY_CLIPS = ["A_CarPose", "A_WheelSpinTest", "A_WheelSteerTest", "A_CarPoseOffsetY"]
H_PROXY = 4.891            # spec 1.3 measured robot height (s = H / 8)
WHEEL_ORDER = ["FWHEEL_L", "FWHEEL_R", "RWHEEL_L", "RWHEEL_R"]   # FL, FR, RL, RR (FRJCarDef.Wheels)


def fnum(v, default=-1.0):
    return float(v) if v is not None else default


def fill_clip_data(da, sc, seq):
    """CAR COPY of import_character.py fill_clip_data (jet script never parametrized in place)"""
    E = unreal
    da.set_editor_property("anim", seq)
    da.set_editor_property("clip_name", sc["clip"])
    da.set_editor_property("duration", float(sc["duration"]))
    da.set_editor_property("fps", float(sc.get("fps", 120)))
    ff = sc.get("frames_film") or [0, 0]
    da.set_editor_property("frames_film", E.Vector2D(float(ff[0] or 0), float(ff[1] or 0)))
    da.set_editor_property("carrier_speed", float(sc.get("carrier_speed") or 0.0) * 100.0)
    da.set_editor_property("loop", bool(sc.get("loop")))
    da.set_editor_property("push_foot", sc.get("push_foot") or "")
    da.set_editor_property("takeoff_time", fnum(sc.get("takeoff_time")))
    da.set_editor_property("switch_t", fnum(sc.get("switch_t")))
    da.set_editor_property("phases", [E.RJPhase(t0=float(p["t0"]), t1=float(p["t1"]), air=(p.get("kind") == "air"))
                                      for p in sc.get("phases", [])])
    bnds = []
    for b in sc.get("boundaries", []):
        c = b.get("centroid_above_root_cm") or [0.0, 0.0]
        bnds.append(E.RJBoundary(t=float(b["t"]), kind=b.get("kind", ""), centroid_before=float(c[0]), centroid_after=float(c[1])))
    da.set_editor_property("boundaries", bnds)
    st = []
    for stage, ivs in (sc.get("stages") or {}).items():
        for iv in ivs:
            st.append(E.RJStageInterval(stage=int(stage), t0=float(iv[0]), t1=float(iv[1])))
    st.sort(key=lambda s_: (s_.t0, s_.stage))
    da.set_editor_property("stage_on", st)
    da.set_editor_property("events", [E.RJClipEvent(t=float(e["t"]), name=e["name"], side=e.get("side") or "")
                                      for e in sc.get("events", [])])
    nb = (sc.get("morph") or {}).get("NoseBend") or []
    da.set_editor_property("nose_bend", [E.Vector2D(float(k[0]), float(k[1])) for k in nb])
    da.set_editor_property("centroid", [E.RJCentroidKey(t=float(r[0]), loc=E.Vector(float(r[1]), float(r[2]), float(r[3])))
                                        for r in sc.get("centroid", [])])
    fl = []
    for side, ivs in (sc.get("foot_flat") or {}).items():
        for iv in ivs:
            fl.append(E.RJFootFlat(side=side, t0=float(iv[0]), t1=float(iv[1])))
    da.set_editor_property("foot_flat", fl)
    eb = sc.get("end_body") or {}
    da.set_editor_property("end_body_rot", E.Rotator(roll=float(eb.get("roll_deg", 0.0)), pitch=float(eb.get("pitch_deg", 0.0)),
                                                     yaw=float(eb.get("yaw_deg", 0.0))))
    da.set_editor_property("notes", sc.get("notes") or "")


def vec(v):
    return unreal.Vector(float(v[0]), float(v[1]), float(v[2]))


def step_proxy():
    import json
    assert G_PCLIPS.startswith("/Game/RobotJet/Data/Car/")
    # 1. clip data (proxy clips only; the jet's /Game/RobotJet/Data/Clips is never touched)
    clips = {}
    for name in PROXY_CLIPS:
        sc = json.load(open(f"{PROXY_SRC}/clips/{name}.json"))
        seq = rjlib.load(f"{G_CHAR}/Anims/{name}")
        if seq is None:
            REP.err(f"clip {name}", "anim missing under " + G_CHAR)
            continue
        fac = unreal.DataAssetFactory()
        fac.set_editor_property("data_asset_class", unreal.RJClipData.static_class())
        da, created = rjlib.ensure_asset(f"DA_{name}", G_PCLIPS, unreal.RJClipData, fac)
        fill_clip_data(da, sc, seq)
        EAL.save_loaded_asset(da)
        clips[name] = da
        REP.log(f"DA_{name}", "created" if created else "updated", "centroid rows", len(da.get_editor_property("centroid")),
                "stage mask t0", da.stage_mask_at(0.0))
    # 2. the proxy's game config
    fac = unreal.DataAssetFactory()
    fac.set_editor_property("data_asset_class", unreal.RJGameConfig.static_class())
    cfg, created = rjlib.ensure_asset("DA_GameConfig_CarProxy", G_DATA, unreal.RJGameConfig, fac)
    filled, missing = {}, []
    for p_ in MESHES:
        slot(cfg, p_, f"{G_CHAR}/{MESHES[p_]}", filled, missing)
    if "A_CarPose" in clips:
        setp(cfg, "jet_pose", clips["A_CarPose"], REP); filled["jet_pose"] = "DA_A_CarPose"
    for p_, n in FX.items():
        slot(cfg, p_, f"{G_FX}/{n}", filled, missing)
    surf = {}
    for pm, s_ in SURF.items():
        if EAL.does_asset_exist(f"{G_DATA_JET}/PhysMats/{pm}"):
            surf[pm] = getattr(unreal.RJSurface, s_)
    setp(cfg, "surface_by_phys_mat", surf, REP)
    EAL.save_loaded_asset(cfg)
    REP.check("proxy_config", {"path": cfg.get_path_name(), "created": created, "filled": filled, "missing": missing,
                               "run_slot": str(cfg.get_editor_property("run")), "audio_cues": str(cfg.get_editor_property("audio_cues"))})
    # 3. the def
    wj = json.load(open(f"{PROXY_SRC}/wheels_proxy.json"))
    wheels = []
    for bone in WHEEL_ORDER:
        w = wj["wheels"][bone]
        parts = []
        for stage, sh in sorted(w["stage_hubs"].items()):
            for part, pv in sorted(sh["parts"].items()):
                parts.append(unreal.RJWheelPart(stage=str(stage), part_bone=part, part_hub_cm=vec(pv["part_hub_cm"]),
                                                part_axle=vec(pv["part_axle"])))
        wh = unreal.RJWheel()
        wh.set_editor_property("bone", w["bone"])
        wh.set_editor_property("hub_bone_cm", vec(w["hub_bone_cm"]))
        wh.set_editor_property("axle_bone", vec(w["axle_bone"]))
        wh.set_editor_property("steer_axis_bone", vec(w["steer_axis_bone"]))
        wh.set_editor_property("radius_cm", float(w["radius_cm"]))
        wh.set_editor_property("steer", bool(w["steer"]))
        wh.set_editor_property("spin_sign_ue", float(w["spin_sign_ue"]))
        wh.set_editor_property("k_spokes", int(w.get("rim_symmetry") or 0))
        wh.set_editor_property("stage_hubs", parts)
        wheels.append(wh)
    car = unreal.RJCarDef()
    model = car.get_editor_property("model")
    model.set_editor_property("wb", float(wj["wheelbase_cm"]) / 100.0)
    car.set_editor_property("model", model)
    car.set_editor_property("wheels", wheels)
    half_track = 0.5 * min(float(wj["track_front_cm"]), float(wj["track_rear_cm"]))
    car.set_editor_property("capsule", unreal.Vector2D(half_track, half_track))
    fac = unreal.DataAssetFactory()
    fac.set_editor_property("data_asset_class", unreal.RJTransformerDef.static_class())
    d, created = rjlib.ensure_asset("DA_CarProxy", G_DATA, unreal.RJTransformerDef, fac)
    s = H_PROXY / 8.0
    setp(d, "config", cfg, REP)
    setp(d, "pawn_class", unreal.RJCarCharacter.static_class(), REP)
    setp(d, "car", car, REP)
    setp(d, "air_centroid_z", 50.0 * H_PROXY, REP)
    setp(d, "robot_capsule", unreal.Vector2D(160.0 * s, 400.0 * s), REP)
    setp(d, "sidecar_y_is_ue", True, REP)
    setp(d, "placeholder_clips", True, REP)
    EAL.save_loaded_asset(d)
    cd = d.get_editor_property("car")
    REP.check("proxy_def", {"path": d.get_path_name(), "created": created, "pawn_class": str(d.get_editor_property("pawn_class")),
                            "wheels": [(str(w.get_editor_property("bone")), round(w.get_editor_property("radius_cm"), 4),
                                        len(w.get_editor_property("stage_hubs"))) for w in cd.get_editor_property("wheels")],
                            "wb_m": round(cd.get_editor_property("model").get_editor_property("wb"), 5),
                            "capsule": str(cd.get_editor_property("capsule")),
                            "air_centroid_z": d.get_editor_property("air_centroid_z"),
                            "robot_capsule": str(d.get_editor_property("robot_capsule"))})


try:
    STEPS_ = [x.strip() for x in os.environ.get("RJ_CAR_STEPS", "proxy").split(",") if x.strip()]
    REP.log("steps", STEPS_)
    for st_ in STEPS_:
        try:
            {"proxy": step_proxy, "car": step_car}[st_]()
        except Exception as ex:
            REP.err(st_, ex)
except Exception as ex:
    REP.err("top", ex)
REP.save()
