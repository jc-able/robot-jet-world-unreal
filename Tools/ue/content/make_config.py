"""ue_content item 2b: URJGameConfig at /Game/RobotJet/Data/DA_GameConfig (re-runnable, updated in place).
Fills every slot whose asset exists: meshes, clip data by role, audio cues / submix / limiter, FX systems, crack decal,
surface_by_phys_mat (PM_Hard/Soft/Snow/Water). Missing assets leave the slot empty (C++ uses placeholders).
P44: the clip / mesh / FX / scorch-decal slots of cpp_interfaces "P44" (want_missing lists the ones still empty; pivot, kick
and strafe clips are optional this round). The Tuning map is never touched.
Run: Tools/ue/run_py.sh Tools/ue/content/make_config.py <tag>  -> Tools/ue/content/_out/make_config.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, setp

REP = rjlib.Report("make_config")
G_DATA = "/Game/RobotJet/Data"
G_CHAR = "/Game/RobotJet/Character"
G_CLIPS = f"{G_DATA}/Clips"
G_AUDIO = "/Game/RobotJet/Audio"
G_FX = "/Game/RobotJet/FX"

MESHES = {"mesh_robot43": "SK_Robot43", "mesh_stage41": "SK_Stage41", "mesh_stage42": "SK_Stage42",
          "mesh_stage34": "SK_Stage34", "mesh_jet32": "SK_Jet32"}
CLIPS = {"run": "A_Run", "walk": "A_Walk", "idle": "A_Idle", "fold_level_l": "A_FoldLevel_L", "fold_level_r": "A_FoldLevel_R",
         "fold_dive_l": "A_FoldDive_L", "fold_dive_r": "A_FoldDive_R", "jet_pose": "A_JetPose", "unfold_fall": "A_UnfoldFall",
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
AUDIO = {"audio_cues": f"{G_AUDIO}/DA_AudioCues", "master_submix": f"{G_AUDIO}/SM_Master", "master_limiter": f"{G_AUDIO}/SFX_MasterLimiter"}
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


try:
    fac = unreal.DataAssetFactory()
    fac.set_editor_property("data_asset_class", unreal.RJGameConfig.static_class())
    cfg, created = rjlib.ensure_asset("DA_GameConfig", G_DATA, unreal.RJGameConfig, fac)
    REP.log("DA_GameConfig", "created" if created else "updated")
    filled, missing = {}, []
    for p, n in MESHES.items():
        slot(cfg, p, f"{G_CHAR}/{n}", filled, missing)
    for p, n in CLIPS.items():
        slot(cfg, p, f"{G_CLIPS}/DA_{n}", filled, missing)
    for p, path in AUDIO.items():
        slot(cfg, p, path, filled, missing)
    for p, n in FX.items():
        slot(cfg, p, f"{G_FX}/{n}", filled, missing)
    slot(cfg, "crack_decal", f"{G_FX}/Materials/M_Crack", filled, missing)
    # P44
    for p, names in P44_CLIPS.items():
        hit = next((n for n in names if EAL.does_asset_exist(f"{G_CLIPS}/DA_{n}")), names[0])
        slot(cfg, p, f"{G_CLIPS}/DA_{hit}", filled, missing)
    for p, path in P44_MESHES.items():
        slot(cfg, p, path, filled, missing)
    for p, n in P44_FX.items():
        slot(cfg, p, f"{G_FX}/{n}", filled, missing)
    slot(cfg, "scorch_decal", f"{G_FX}/Materials/M_ScorchDecal", filled, missing)
    surf = {}
    for pm, s in SURF.items():
        if EAL.does_asset_exist(f"{G_DATA}/PhysMats/{pm}"):
            surf[pm] = getattr(unreal.RJSurface, s)
    setp(cfg, "surface_by_phys_mat", surf, REP)
    EAL.save_loaded_asset(cfg)
    REP.check("filled", filled)
    REP.check("missing", missing)
    REP.check("want_missing", [w for w in WANT if w not in filled])
    REP.check("foot_grass", str(cfg.get_editor_property("foot_grass")))
    REP.check("surface_by_phys_mat", {str(k): str(v) for k, v in cfg.get_editor_property("surface_by_phys_mat").items()})
    REP.check("path", cfg.get_path_name())
    # every object property of the class that this script does not know (a cpp role added a slot): report it
    known = set(MESHES) | set(CLIPS) | set(FX) | set(AUDIO) | set(P44_CLIPS) | set(P44_MESHES) | set(P44_FX) | {
        "crack_decal", "scorch_decal", "surface_by_phys_mat", "tuning"}
    unknown = []
    for name in dir(cfg):
        if name.startswith("_") or name in known:
            continue
        try:
            v = cfg.get_editor_property(name)
        except Exception:
            continue
        if v is None or isinstance(v, unreal.Object):
            unknown.append(name)
    REP.check("unknown_slots", sorted(unknown))
except Exception as ex:
    REP.err("top", ex)
REP.save()
