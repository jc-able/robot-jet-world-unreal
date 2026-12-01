"""Lambo sound (lambo_sound): SourceArt/car/sound -> /Game/RobotJet/Car/Audio + /Game/RobotJet/Data/Car/DA_AudioCues_Car.
Re-runnable, updated in place (the jet's practice, Tools/ue/content/import_audio.py; the jet's content is only READ).
1. Waves: every WAV SourceArt/car/sound/cues_car.json names (layers, variants, loops) -> /Game/RobotJet/Car/Audio/Waves/SW_<stem>
   ((re)imported when its md5 differs from _out/audio_car_import_stamps.json; loops looping). Car waves no cue names any more are
   deleted when nothing references them.
2. DA_AudioCues_Car (URJAudioCues): created once as a duplicate of the jet's /Game/RobotJet/Audio/DA_AudioCues, and on every
   run every property of the jet's asset is copied again (a FULL copy: every event and loop key the jet has, its attenuation,
   P41 / P48 runtime rules), then cues_car.json is applied: the car's events (overrides + new keys), the silent events (no
   layers), the car loops, the silent jet loops (FRJLoopCue.Sound = None), PitchSpread gear_shift.
3. Content checks (SPEC_LAMBO 5.1): every jet event / loop key present in the car asset; no car slot references a jet
   engine-ignition wave (/Game/RobotJet/Audio/Waves/SW_ignite_*, SW_afterburner_ignite_*) or a jet ENGINE loop wave
   (SW_loop_jet_idle / _roar_cruise / _roar_bright / _afterburner / _turbine_whine / _whistle_*, SW_loop_jetbed_original,
   SW_loop_engine_sub; the jet's gun loops stay: the car's guns are the jet's, SPEC_LAMBO A9); ignite_air silent; the contract-2 loop keys present with a sound;
   the jet loop keys silent.
Run: Tools/ue/run_py.sh Tools/ue/content/import_audio_car.py <tag>  -> Tools/ue/content/_out/import_audio_car.json
Then Tools/ue/content/set_car_cues.py points DA_GameConfig_Car.AudioCues at the asset (contract 1)."""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, setp

REP = rjlib.Report("import_audio_car")
SND = f"{rjlib.SA}/car/sound"
G_AUDIO = "/Game/RobotJet/Car/Audio"
G_WAVES = f"{G_AUDIO}/Waves"
JET_DA = "/Game/RobotJet/Audio/DA_AudioCues"
CAR_DIR = "/Game/RobotJet/Data/Car"
CAR_DA = f"{CAR_DIR}/DA_AudioCues_Car"
STAMPS = f"{rjlib.OUT}/audio_car_import_stamps.json"
JET_WAVES = "/Game/RobotJet/Audio/Waves/"
FORBID_EVENT = ("SW_ignite_", "SW_afterburner_ignite_")
# the jet's ENGINE loop waves (the jet's guns loops SW_loop_jet_guns / _distant stay: the car's guns are the jet's, A9)
FORBID_LOOP = ("SW_loop_jet_idle", "SW_loop_jet_roar_cruise", "SW_loop_jet_roar_bright", "SW_loop_jet_afterburner",
               "SW_loop_jet_turbine_whine", "SW_loop_jet_whistle_idle", "SW_loop_jet_whistle_high", "SW_loop_jetbed_original",
               "SW_loop_engine_sub")
CONTRACT2 = ["car_idle", "car_low", "car_mid", "car_high", "car_limiter", "car_offload", "tyre_roll", "tyre_squeal"]
JET_LOOPS_SILENT = ["jet_idle", "jet_roar", "jet_roar_bright", "jet_afterburner"]
# every URJAudioCues property (RJAudioCues.h), copied from the jet's asset on every run
COPY_PROPS = ["events", "loops", "engine_pitch", "attenuation_inner_robot_m", "attenuation_inner_jet_m", "attenuation",
              "afterburner_pitch", "afterburner_fade_in", "afterburner_fade_out", "afterburner_retrigger", "afterburner_bright_under",
              "afterburner_roar_under", "afterburner_sub_db", "boom_duck_db", "boom_duck_hold", "boom_duck_release",
              "roll_speed_db_per_decade", "roll_speed_range_mps", "roll_repeat_speed_range_mps", "roll_repeat_fallback_layers",
              "roll_repeat_fallback_db", "pitch_spread", "echo_duck_keys", "echo_duck_fade", "metal_hit_jet_gun_volume",
              "metal_hit_min_gap", "enemy_shot_volume"]


def asset_name(wav):
    return "SW_" + os.path.splitext(wav)[0]


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def needed_wavs(cues):
    need = set()
    for layers in cues["events"].values():
        for l in layers:
            need.add(l["wav"])
            need.update(l.get("variants") or [])
    loops = {v["wav"] for v in cues["loops"].values()}
    return need | loops, loops


def import_waves(cues):
    need, loops = needed_wavs(cues)
    try:
        stamps = json.load(open(STAMPS))
    except Exception:
        stamps = {}
    waves, missing, reimported = {}, [], []
    for wav in sorted(need):
        src = f"{SND}/wav/{wav}"
        if not os.path.exists(src):
            missing.append(wav)
            continue
        path = f"{G_WAVES}/{asset_name(wav)}"
        h = md5(src)
        sw = rjlib.load(path)
        if sw is None or stamps.get(wav) != h:
            rjlib.import_file(src, G_WAVES, None, name=asset_name(wav), replace=True)
            sw = rjlib.load(path)
            reimported.append(wav)
        if sw is None:
            missing.append(wav + " (import failed)")
            continue
        stamps[wav] = h
        setp(sw, "looping", wav in loops, REP)
        EAL.save_loaded_asset(sw)
        waves[wav] = sw
    with open(STAMPS, "w") as f:
        json.dump(stamps, f, indent=0, sort_keys=True)
    REP.check("waves_needed", len(need))
    REP.check("waves_imported", len(waves))
    REP.check("waves_reimported", len(reimported))
    REP.check("waves_missing", missing)
    REP.check("looping_flag_mismatch", [w for w, sw in waves.items() if bool(sw.get_editor_property("looping")) != (w in loops)])
    durs = {w: round(float(sw.get_editor_property("duration")), 3) for w, sw in waves.items()}
    REP.check("zero_length_waves", sorted(w for w, d in durs.items() if d <= 0.0))
    REP.check("loop_durations_s", {w: durs[w] for w in sorted(loops) if w in durs})
    return waves


def prune_waves(waves):
    keep = {f"{G_WAVES}/{asset_name(w)}" for w in waves}
    gone, kept = [], []
    for p in EAL.list_assets(G_WAVES, recursive=False, include_folder=False):
        pkg = p.split(".")[0]
        if pkg in keep or rjlib.asset_class(pkg) != "SoundWave":
            continue
        refs = [r for r in EAL.find_package_referencers_for_asset(pkg, load_assets_to_confirm=False) if r != pkg]
        if refs:
            kept.append(pkg)
            continue
        if EAL.delete_asset(pkg):
            gone.append(pkg.rsplit("/", 1)[-1])
    REP.check("pruned_waves", gone)
    REP.check("stale_waves_still_referenced", kept)


def car_asset():
    jet = rjlib.load(JET_DA)
    if jet is None:
        raise RuntimeError(f"jet cue asset missing: {JET_DA}")
    car = rjlib.load(CAR_DA)
    created = False
    if car is None:
        car = EAL.duplicate_asset(JET_DA, CAR_DA)
        created = True
        if car is None:
            raise RuntimeError(f"duplicate_asset {JET_DA} -> {CAR_DA} failed")
    REP.check("car_asset_created_now", created)
    failed = []
    for p in COPY_PROPS:
        try:
            car.set_editor_property(p, jet.get_editor_property(p))
        except Exception as ex:
            failed.append(f"{p}: {ex}")
    REP.check("copy_from_jet_failed", failed)
    return jet, car


def layer(l, waves):
    sw = waves.get(l["wav"])
    if sw is None:
        raise RuntimeError(f"wave missing {l['wav']}")
    var = [waves[v] for v in (l.get("variants") or []) if v in waves]
    if len(var) != len(l.get("variants") or []):
        raise RuntimeError(f"variants missing for {l['wav']}")
    return unreal.RJSoundLayer(sound=sw, delay=float(l.get("delay", 0.0)), gain_db=float(l.get("gain_db", 0.0)),
                               pitch=float(l.get("pitch", 1.0)), variants=var)


def apply(car, cues, waves):
    events = {str(k): v for k, v in car.get_editor_property("events").items()}
    for key, layers in cues["events"].items():
        try:
            events[key] = unreal.RJSoundLayers(layers=[layer(l, waves) for l in layers])
        except Exception as ex:
            REP.err(f"event {key}", ex)
    for key in cues.get("silent_events", []):
        events[key] = unreal.RJSoundLayers(layers=[])
    car.set_editor_property("events", events)
    loops = {str(k): v for k, v in car.get_editor_property("loops").items()}
    for key, l in cues["loops"].items():
        sw = waves.get(l["wav"])
        if sw is None:
            REP.err(f"loop {key}", RuntimeError(f"wave missing {l['wav']}"))
            continue
        loops[key] = unreal.RJLoopCue(sound=sw, gain_db=float(l.get("gain_db", 0.0)))
    for key in cues.get("silent_loops", []):
        loops[key] = unreal.RJLoopCue(sound=None, gain_db=0.0)
    car.set_editor_property("loops", loops)
    ps = {str(k): float(v) for k, v in car.get_editor_property("pitch_spread").items()}
    ps.update({k: float(v) for k, v in cues.get("pitch_spread", {}).items()})
    car.set_editor_property("pitch_spread", {unreal.Name(k): v for k, v in ps.items()})
    EAL.save_loaded_asset(car)


def sound_path(s):
    return s.get_path_name().split(".")[0] if s else ""


def checks(jet, car, cues):
    jev = {str(k) for k in jet.get_editor_property("events").keys()}
    jlo = {str(k) for k in jet.get_editor_property("loops").keys()}
    cev = {str(k): v for k, v in car.get_editor_property("events").items()}
    clo = {str(k): v for k, v in car.get_editor_property("loops").items()}
    REP.check("jet_event_keys", len(jev))
    REP.check("jet_loop_keys", len(jlo))
    REP.check("car_event_keys", len(cev))
    REP.check("car_loop_keys", len(clo))
    REP.check("missing_jet_event_keys", sorted(jev - set(cev)))
    REP.check("missing_jet_loop_keys", sorted(jlo - set(clo)))
    bad, info = [], []
    for k, v in cev.items():
        for l in v.get_editor_property("layers"):
            for s in [l.get_editor_property("sound")] + list(l.get_editor_property("variants")):
                p = sound_path(s)
                n = p.rsplit("/", 1)[-1]
                if p.startswith(JET_WAVES) and n.startswith(FORBID_EVENT):
                    bad.append(f"event {k}: {p}")
                elif "ignition" in n.lower() or "ignite" in n.lower():
                    info.append(f"event {k}: {p}")
    for k, v in clo.items():
        p = sound_path(v.get_editor_property("sound"))
        n = p.rsplit("/", 1)[-1]
        if p.startswith(JET_WAVES) and n in FORBID_LOOP:
            bad.append(f"loop {k}: {p}")
    REP.check("forbidden_refs (jet engine ignition / jet engine loop waves)", bad)
    REP.check("other_refs_named_ignit (info: the kept weapon cues)", sorted(set(info)))
    ia = cev.get("ignite_air")
    REP.check("ignite_air_layers", len(ia.get_editor_property("layers")) if ia else None)
    REP.check("contract2_loops_with_sound", {k: bool(clo.get(k) and clo[k].get_editor_property("sound")) for k in CONTRACT2})
    REP.check("engine_band_loops_with_sound", {k: bool(clo.get(k) and clo[k].get_editor_property("sound"))
                                                for k in cues["loops"] if k.startswith("car_")})
    REP.check("jet_loops_silent", {k: (k in clo and clo[k].get_editor_property("sound") is None) for k in JET_LOOPS_SILENT + cues.get("silent_loops", [])})
    REP.check("car_events_layers", {k: len(cev[k].get_editor_property("layers")) for k in cues["events"] if k in cev})
    REP.check("pitch_spread", {str(k): round(float(v), 3) for k, v in car.get_editor_property("pitch_spread").items()})
    # unchanged jet keys still point at the jet's own waves (a full copy)
    same = 0
    for k in jev - set(cues["events"]) - set(cues.get("silent_events", [])):
        a = [sound_path(l.get_editor_property("sound")) for l in jet.get_editor_property("events")[unreal.Name(k)].get_editor_property("layers")]
        b = [sound_path(l.get_editor_property("sound")) for l in cev[k].get_editor_property("layers")]
        same += int(a == b)
    REP.check("unchanged_jet_events_identical", f"{same} / {len(jev - set(cues['events']) - set(cues.get('silent_events', [])))}")
    ok = not bad and not (jev - set(cev)) and not (jlo - set(clo)) and ia is not None and len(ia.get_editor_property("layers")) == 0 \
        and all(clo.get(k) and clo[k].get_editor_property("sound") for k in CONTRACT2) \
        and all(k in clo and clo[k].get_editor_property("sound") is None for k in JET_LOOPS_SILENT)
    REP.check("content_check_pass", bool(ok))


try:
    cues = json.load(open(f"{SND}/cues_car.json"))
    waves = import_waves(cues)
    jet, car = car_asset()
    apply(car, cues, waves)
    prune_waves(waves)
    checks(jet, car, cues)
    REP.check("car_asset", CAR_DA)
    REP.check("content_bytes_car_audio", rjlib.folder_bytes("RobotJet/Car/Audio"))
except Exception as ex:
    REP.err("top", ex)
REP.save()
