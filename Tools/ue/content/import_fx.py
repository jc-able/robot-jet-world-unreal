"""ue_content item 5b (engine part, after import_fx.sh copied the files): load every asset under /Game/RobotJet/FX,
recompile materials, resave everything in this project's engine/plugin versions, and report the Niagara systems.
-> Tools/ue/content/_out/import_fx.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, MEL

REP = rjlib.Report("import_fx")
G_FX = "/Game/RobotJet/FX"
WANT = ["NS_Afterburner", "NS_FootDust", "NS_SnowPuff", "NS_Splash", "NS_Wake", "NS_LandDust", "NS_Debris", "NS_Sparks",
        "NS_ScrapeSparks", "NS_JetWash", "NS_WindLines", "NS_FootGrass", "NS_VaporCone",
        # P44 (SPEC v3 11.4)
        "NS_BlasterBolt", "NS_BlasterMuzzle", "NS_BlasterImpact", "NS_Tracer_Jet", "NS_JetMuzzle", "NS_GunImpact",
        "NS_PunchImpact", "NS_CrashImpact", "NS_Explosion_Big", "NS_DamageSmoke", "NS_MissileTrail", "NS_OverheatVent"]
try:
    paths = EAL.list_assets(G_FX, recursive=True, include_folder=False)
    counts, mat_errs, bad = {}, {}, []
    for p in paths:
        a = unreal.load_asset(p)
        if a is None:
            bad.append(p)
            continue
        cls = a.get_class().get_name()
        counts[cls] = counts.get(cls, 0) + 1
        if isinstance(a, unreal.Material):
            errs = MEL.recompile_material(a)
            if errs:
                mat_errs[a.get_name()] = [str(e) for e in errs]
    for p in paths:   # resave (Niagara systems finish their compile on save)
        a = unreal.load_asset(p)
        if a is not None:
            EAL.save_loaded_asset(a, only_if_is_dirty=False)
    REP.check("asset_classes", counts)
    REP.check("load_failures", bad)
    REP.check("material_errors", mat_errs)
    REP.check("systems_missing", [n for n in WANT if not EAL.does_asset_exist(f"{G_FX}/{n}")])
    REP.check("crack_decal", EAL.does_asset_exist(f"{G_FX}/Materials/M_Crack"))
    REP.check("scorch_decal", EAL.does_asset_exist(f"{G_FX}/Materials/M_ScorchDecal"))
    REP.check("content_bytes_fx", rjlib.folder_bytes("RobotJet/FX"))
except Exception as ex:
    REP.err("top", ex)
REP.save()
