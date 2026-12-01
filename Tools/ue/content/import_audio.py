"""ue_content item 5a: SourceArt/audio -> /Game/RobotJet/Audio (re-runnable, updated in place).
WAVs -> SoundWaves in Audio/Waves (every file cues.json names: layer wav, layer variants, loops; loops looping). A WAV is
(re)imported when its md5 differs from _out/audio_import_stamps.json; SoundWaves no cue references any more are deleted.
ATT_RJ attenuation (robot/jet inner radius from cues.json rules); SFX_MasterLimiter (-1 dB peak limiter preset) + SM_Master
submix carrying it; DA_AudioCues (URJAudioCues) from cues.json: layers with sound + delay + gain_db + pitch + variants (the
layer's whole variants list in order, cpp_interfaces m1fix), loops under their cues.json keys. Unknown keys are ignored.
Run: Tools/ue/run_py.sh Tools/ue/content/import_audio.py <tag>  -> Tools/ue/content/_out/import_audio.json"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, AT, setp

REP = rjlib.Report("import_audio")
AU = f"{rjlib.SA}/audio"
G_AUDIO = "/Game/RobotJet/Audio"
G_WAVES = f"{G_AUDIO}/Waves"
CUE_KEYS = ["footstep_hard", "footstep_soft", "footstep_snow", "footstep_water", "pushoff_ground", "pushoff_roof", "jump",
            "ack_fold", "fold_ground", "fold_air", "lock_ground", "lock_air", "ignite_ground", "ignite_air", "ack_unfold",
            "airbrake", "unfold", "unfold_lock", "engine_cut", "landing", "landing_heavy", "landing_light", "splash", "roll",
            "roll_contact", "skid_scrape", "getup", "wall_hit", "flyby",
            "afterburner_ignite", "sonic_boom",          # INTERFACES E (fixed) + P40 (afterburner stage, Mach 1)
            "roll_repeat",                               # P41: each repeated roll of a roll chain (rules.roll_chain.repeat_cue)
            # P44 (cpp_interfaces P44 "Cue keys")
            "crash_impact", "crash_unfold", "crash_land", "getup_back", "roll_tuck", "punch_whoosh", "punch_hit",
            "blaster_deploy", "blaster_fire", "blaster_impact", "blaster_overheat", "jet_guns_tail", "gun_impact",
            "missile_launch", "missile_lock", "missile_hit", "explosion_big", "enemy_down", "hit_taken", "hitmarker",
            "bullet_hit_metal"]                          # P48 (rules.p48.bullet_hit_metal)
LOOP_KEYS = ["jet_roar", "jet_roar_bright", "turbine_whine", "whistle_idle", "whistle_high", "engine_sub", "jetbed_original",
             "wind_fall", "air_rush", "robot_idle_hum", "walk_servo", "city_street", "wind_gusts_high",
             "jet_afterburner", "jet_idle",  # cpp_interfaces + P40
             "jet_guns", "crash_fall"]       # P44 (the audio role's extras jet_guns_distant / missile_seek are imported too)
STAMPS = f"{rjlib.OUT}/audio_import_stamps.json"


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
        src = f"{AU}/wav/{wav}"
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
    bad_loop = [w for w, sw in waves.items() if bool(sw.get_editor_property("looping")) != (w in loops)]
    REP.check("looping_flag_mismatch", bad_loop)
    durs = {w: round(float(sw.get_editor_property("duration")), 3) for w, sw in waves.items()}
    REP.check("zero_length_waves", sorted(w for w, d in durs.items() if d <= 0.0))
    REP.check("loop_durations_s", {w: durs[w] for w in sorted(loops) if w in durs})
    return waves


def prune_waves(waves):
    """Delete SoundWaves in Audio/Waves that cues.json no longer names (only when nothing references them)."""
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


def attenuation(rules):
    att, _ = rjlib.ensure_asset("ATT_RJ", G_AUDIO, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    inner = float(rules.get("attenuation_inner_m", {}).get("robot", 25)) * 100.0
    setp(s, "attenuate", True, REP)
    setp(s, "spatialize", True, REP)
    setp(s, "attenuation_shape", unreal.AttenuationShape.SPHERE, REP)
    setp(s, "attenuation_shape_extents", unreal.Vector(inner, 0.0, 0.0), REP)
    setp(s, "falloff_distance", 40000.0, REP)
    setp(s, "distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND, REP)
    setp(s, "attenuate_with_lpf", True, REP)
    att.set_editor_property("attenuation", s)
    EAL.save_loaded_asset(att)
    return att


def limiter_and_submix():
    fac = unreal.SoundSubmixEffectFactory()
    setp(fac, "sound_effect_submix_preset_class", unreal.SubmixEffectDynamicsProcessorPreset.static_class(), REP)
    lim, _ = rjlib.ensure_asset("SFX_MasterLimiter", G_AUDIO, unreal.SubmixEffectDynamicsProcessorPreset, fac)
    st = lim.get_editor_property("settings")
    setp(st, "dynamics_processor_type", unreal.SubmixEffectDynamicsProcessorType.LIMITER, REP)
    setp(st, "peak_mode", unreal.SubmixEffectDynamicsPeakMode.PEAK, REP)
    setp(st, "threshold_db", -1.0, REP)
    setp(st, "look_ahead_msec", 3.0, REP)
    setp(st, "attack_time_msec", 1.0, REP)
    setp(st, "release_time_msec", 120.0, REP)
    setp(st, "input_gain_db", 0.0, REP)
    setp(st, "output_gain_db", 0.0, REP)
    try:
        lim.set_settings(st)
    except Exception:
        setp(lim, "settings", st, REP)
    EAL.save_loaded_asset(lim)
    rb = lim.get_editor_property("settings")
    REP.check("limiter_readback", {k: str(rb.get_editor_property(k)) for k in
                                   ("dynamics_processor_type", "threshold_db", "look_ahead_msec", "attack_time_msec", "release_time_msec")})
    sm, _ = rjlib.ensure_asset("SM_Master", G_AUDIO, unreal.SoundSubmix, unreal.SoundSubmixFactory())
    setp(sm, "submix_effect_chain", [lim], REP)
    EAL.save_loaded_asset(sm)
    return lim, sm


def cues_asset(cues, waves, att):
    E = unreal
    fac = unreal.DataAssetFactory()
    fac.set_editor_property("data_asset_class", unreal.RJAudioCues.static_class())
    da, _ = rjlib.ensure_asset("DA_AudioCues", G_AUDIO, unreal.RJAudioCues, fac)
    events = {}
    for key, layers in cues["events"].items():
        ls = []
        for l in layers:
            sw = waves.get(l["wav"])
            if sw is None:
                REP.err(f"cue {key}", RuntimeError(f"wave missing {l['wav']}"))
                continue
            var = [waves[v] for v in (l.get("variants") or []) if v in waves]
            if len(var) != len(l.get("variants") or []):
                REP.err(f"cue {key}", RuntimeError(f"variants missing for layer {l['wav']}"))
            ls.append(E.RJSoundLayer(sound=sw, delay=float(l.get("delay", 0.0)), gain_db=float(l.get("gain_db", 0.0)),
                                     pitch=float(l.get("pitch", 1.0)), variants=var))
        events[key] = E.RJSoundLayers(layers=ls)
    da.set_editor_property("events", events)
    loops = {}
    for key, l in cues["loops"].items():
        sw = waves.get(l["wav"])
        if sw is None:
            continue
        loops[key] = E.RJLoopCue(sound=sw, gain_db=float(l.get("gain_db", 0.0)))
    da.set_editor_property("loops", loops)
    r = cues.get("rules", {})
    ep = r.get("engine_pitch", [0.92, 1.12])
    da.set_editor_property("engine_pitch", E.Vector2D(float(ep[0]), float(ep[1])))
    am = r.get("attenuation_inner_m", {})
    da.set_editor_property("attenuation_inner_robot_m", float(am.get("robot", 25)))
    da.set_editor_property("attenuation_inner_jet_m", float(am.get("jet", 25)))
    da.set_editor_property("attenuation", att)
    # P48-audio: rules.p48.runtime -> URJAudioCues P48 fields (random pitch, echo duck, metal-hit volume / gap, enemy shots)
    rt = r.get("p48", {}).get("runtime")
    if rt:
        try:
            da.set_editor_property("pitch_spread", {unreal.Name(k): float(v) for k, v in rt["pitch_spread"].items()})
            da.set_editor_property("echo_duck_keys", [unreal.Name(k) for k in rt["echo_duck_keys"]])
            da.set_editor_property("echo_duck_fade", float(rt["echo_duck_fade_s"]))
            da.set_editor_property("metal_hit_jet_gun_volume", float(rt["metal_hit_jet_gun_volume"]))
            da.set_editor_property("metal_hit_min_gap", float(rt["metal_hit_min_gap_s"]))
            da.set_editor_property("enemy_shot_volume", float(10 ** (float(rt["enemy_shot_db"]) / 20.0)))
        except Exception as ex:
            REP.err("p48 runtime rules (is the editor built with the P48 URJAudioCues fields?)", ex)
    EAL.save_loaded_asset(da)
    ev = da.get_editor_property("events")
    REP.check("cue_keys", len(ev))
    REP.check("layers", sum(len(v.get_editor_property("layers")) for v in ev.values()))
    REP.check("loop_keys", sorted(str(k) for k in da.get_editor_property("loops").keys()))
    REP.check("layers_with_variants", sum(1 for v in ev.values() for l in v.get_editor_property("layers")
                                          if len(l.get_editor_property("variants")) > 0))
    REP.check("variant_refs", sum(len(l.get_editor_property("variants")) for v in ev.values() for l in v.get_editor_property("layers")))
    REP.check("missing_cue_keys", sorted(set(CUE_KEYS) - {str(k) for k in ev.keys()}))
    REP.check("missing_loop_keys", sorted(set(LOOP_KEYS) - {str(k) for k in da.get_editor_property("loops").keys()}))
    REP.check("empty_cues", sorted(str(k) for k, v in ev.items() if len(v.get_editor_property("layers")) == 0))
    try:                                                         # P48-audio readback
        REP.check("p48_runtime", {"pitch_spread": {str(k): round(float(v), 3) for k, v in da.get_editor_property("pitch_spread").items()},
                                  "echo_duck_keys": [str(k) for k in da.get_editor_property("echo_duck_keys")],
                                  "echo_duck_fade": round(float(da.get_editor_property("echo_duck_fade")), 3),
                                  "metal_hit_jet_gun_volume": round(float(da.get_editor_property("metal_hit_jet_gun_volume")), 3),
                                  "metal_hit_min_gap": round(float(da.get_editor_property("metal_hit_min_gap")), 3),
                                  "enemy_shot_volume": round(float(da.get_editor_property("enemy_shot_volume")), 3)})
        bhm = ev.get(unreal.Name("bullet_hit_metal")) or ev.get("bullet_hit_metal")
        REP.check("bullet_hit_metal_variants", len(bhm.get_editor_property("layers")[0].get_editor_property("variants")) if bhm else 0)
    except Exception as ex:
        REP.err("p48 readback", ex)


try:
    cues = json.load(open(f"{AU}/cues.json"))
    waves = import_waves(cues)
    att = attenuation(cues.get("rules", {}))
    try:
        lim, sm = limiter_and_submix()
        REP.check("limiter", lim.get_path_name())
        REP.check("submix_chain", [e.get_name() for e in sm.get_editor_property("submix_effect_chain") if e])
    except Exception as ex:
        REP.err("limiter/submix", ex)
    cues_asset(cues, waves, att)
    prune_waves(waves)
    REP.check("wave_assets", len(EAL.list_assets(G_WAVES, recursive=False, include_folder=False)))
    REP.check("content_bytes_audio", rjlib.folder_bytes("RobotJet/Audio"))
except Exception as ex:
    REP.err("top", ex)
REP.save()
