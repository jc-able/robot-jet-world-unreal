"""Lambo sound (lambo_sound), contract 1 of docs/briefs/lambo_finish/PLAN.md: point DA_GameConfig_Car.AudioCues at
/Game/RobotJet/Data/Car/DA_AudioCues_Car. Sets ONLY that one property (nothing else in the config changes); idempotent (no
write when it already points there); does nothing (and says so) when either asset is missing.
Run: Tools/ue/run_py.sh Tools/ue/content/set_car_cues.py <tag>  -> Tools/ue/content/_out/set_car_cues.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL

REP = rjlib.Report("set_car_cues")
CFG = "/Game/RobotJet/Data/Car/DA_GameConfig_Car"
CUES = "/Game/RobotJet/Data/Car/DA_AudioCues_Car"

try:
    cfg, cues = rjlib.load(CFG), rjlib.load(CUES)
    REP.check("config", CFG if cfg else None)
    REP.check("cue_asset", CUES if cues else None)
    if cfg is None or cues is None:
        REP.check("result", "skipped: an asset is missing")
    else:
        cur = cfg.get_editor_property("audio_cues")
        before = cur.get_path_name() if cur else None
        REP.check("before", before)
        if cur is not None and cur.get_path_name() == cues.get_path_name():
            REP.check("result", "unchanged: already DA_AudioCues_Car")
        else:
            cfg.set_editor_property("audio_cues", cues)
            EAL.save_loaded_asset(cfg)
            REP.check("result", "set")
        after = cfg.get_editor_property("audio_cues")
        REP.check("after", after.get_path_name() if after else None)
        REP.check("pass", bool(after and after.get_path_name() == cues.get_path_name()))
except Exception as ex:
    REP.err("top", ex)
REP.save()
