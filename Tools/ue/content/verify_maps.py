"""ue_content stage 3 check: load L_Test and L_World in the commandlet and report what is in them, plus a read-back of
DA_GameConfig (every slot, every clip, every cue sound). Nothing is saved.
The engine log between the markers 'RJC[verify_maps] BEGIN <map>' / 'END <map>' is checked afterwards by
verify_maps_log.py (errors and load warnings per map).
Run: Tools/ue/run_py.sh Tools/ue/content/verify_maps.py <tag>
     /opt/homebrew/bin/python3 Tools/ue/content/verify_maps_log.py <tag>      -> _out/verify_maps.json + _out/verify_maps_log.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL

REP = rjlib.Report("verify_maps")
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MAPS = ["/Game/RobotJet/Maps/L_Test", "/Game/RobotJet/Maps/L_World"]
CFG = "/Game/RobotJet/Data/DA_GameConfig"
SKEL = "/Game/RobotJet/Character/SKEL_RobotJet.SKEL_RobotJet"
CFG_SLOTS = ["mesh_robot43", "mesh_stage41", "mesh_stage42", "mesh_stage34", "mesh_jet32",
             "run", "walk", "idle", "fold_level_l", "fold_level_r", "fold_dive_l", "fold_dive_r", "jet_pose", "unfold_fall",
             "fall_pose", "fall_loop", "land_roll", "land_heavy", "land_light",
             "audio_cues", "master_submix", "master_limiter",
             "afterburner", "foot_dust", "snow_puff", "splash", "wake", "land_dust", "debris", "sparks", "scrape_sparks",
             "jet_wash", "wind_lines", "crack_decal"]


def map_report(m):
    unreal.log_warning(f"RJC[verify_maps] BEGIN {m}")
    r = {}
    ok = LES.load_level(m)
    r["load_level"] = bool(ok)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    r["world"] = world.get_path_name() if world else None
    if world:
        actors = EAS.get_all_level_actors()
        classes = {}
        for a in actors:
            c = a.get_class().get_name()
            classes[c] = classes.get(c, 0) + 1
        r["actors"] = len(actors)
        r["actor_classes"] = dict(sorted(classes.items(), key=lambda kv: -kv[1]))
        ws = world.get_world_settings()
        r["game_mode"] = str(ws.get_editor_property("default_game_mode"))
        ps = [a for a in actors if isinstance(a, unreal.PlayerStart)]
        r["player_starts"] = [[a.get_actor_label()] + [round(v / 100.0, 2) for v in
                              (a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z)] +
                              [round(a.get_actor_rotation().yaw, 1)] for a in ps]
        inst = 0
        for a in actors:
            if isinstance(a, unreal.RJInstanceActor):
                for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                    inst += c.get_instance_count()
        r["instances_in_rj_instance_actors"] = inst
        try:
            descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
            r["world_partition_actor_descs"] = len(descs)
        except Exception as ex:
            r["world_partition_actor_descs"] = f"none ({type(ex).__name__})"
        # what the first PlayerStart stands on: the highest static mesh top under it (bounds), and a down trace.
        # (In this commandlet only the landscape answered traces after load_level; static mesh collision is checked in a
        # -game run instead, see the stage 3 report.)
        if ps:
            p = ps[0].get_actor_location()
            tops = []
            for a in actors:
                if isinstance(a, unreal.StaticMeshActor):
                    o, ext = a.get_actor_bounds(False)
                    top = o.z + ext.z
                    if abs(o.x - p.x) <= ext.x and abs(o.y - p.y) <= ext.y and top <= p.z:
                        tops.append((round(top / 100.0, 2), a.get_actor_label(),
                                     str(a.static_mesh_component.get_collision_profile_name())))
            tops.sort(reverse=True)
            r["spawn_support"] = tops[:3]
            try:
                hit = unreal.SystemLibrary.line_trace_single(world, p, unreal.Vector(p.x, p.y, p.z - 100000.0),
                                                             unreal.TraceTypeQuery.ECC_VISIBILITY, True, [], unreal.DrawDebugTrace.NONE, True)
                t = hit.to_tuple() if hit else None
                r["spawn_trace_hit_z_m"] = round(t[4].z / 100.0, 2) if t and t[0] else None
            except Exception as ex:
                r["spawn_trace_hit_z_m"] = f"? {ex}"
        unreal.SystemLibrary.execute_console_command(world, "MAP CHECK")
    unreal.log_warning(f"RJC[verify_maps] END {m}")
    return r


def config_report():
    cfg = rjlib.load(CFG)
    if cfg is None:
        REP.err("config", RuntimeError("DA_GameConfig missing"))
        return
    slots, empty = {}, []
    for s in CFG_SLOTS:
        v = cfg.get_editor_property(s)
        if v is None:
            empty.append(s)
        else:
            slots[s] = f"{v.get_class().get_name()} {v.get_name()}"
    REP.check("config_slots", slots)
    REP.check("config_empty", empty)
    REP.check("surface_by_phys_mat", {str(k): str(v) for k, v in cfg.get_editor_property("surface_by_phys_mat").items()})
    clips, bad = {}, []
    for s in CFG_SLOTS[5:19]:
        da = cfg.get_editor_property(s)
        if da is None:
            continue
        an = da.get_editor_property("anim")
        sk = an.get_editor_property("skeleton") if an else None
        keys = unreal.AnimationLibrary.get_num_keys(an) if an else 0
        dur = float(da.get_editor_property("duration"))
        want = int(round(dur * 120)) + 1
        row = {"anim": an.get_name() if an else None, "keys": keys, "want": want, "dur": round(dur, 4),
               "loop": bool(da.get_editor_property("loop")), "events": len(da.get_editor_property("events")),
               "skel_ok": bool(sk and sk.get_path_name() == SKEL)}
        clips[s] = row
        if not (row["anim"] and row["skel_ok"] and keys == want):
            bad.append(s)
    REP.check("config_clips", clips)
    REP.check("config_clips_bad", bad)
    cues = cfg.get_editor_property("audio_cues")
    if cues:
        ev = cues.get_editor_property("events")
        null_layers = [str(k) for k, v in ev.items() for l in v.get_editor_property("layers")
                       if l.get_editor_property("sound") is None or any(x is None for x in l.get_editor_property("variants"))]
        lp = cues.get_editor_property("loops")
        REP.check("cues", {"events": len(ev), "layers": sum(len(v.get_editor_property("layers")) for v in ev.values()),
                           "loops": len(lp), "null_sounds": null_layers,
                           "null_loops": [str(k) for k, v in lp.items() if v.get_editor_property("sound") is None],
                           "attenuation": str(cues.get_editor_property("attenuation").get_name()
                                              if cues.get_editor_property("attenuation") else None)})
    fx = {}
    for s in CFG_SLOTS[22:33]:
        ns = cfg.get_editor_property(s)
        if ns is None:
            continue
        try:
            ems = ns.get_editor_property("emitter_handles") if hasattr(ns, "get_editor_property") else []
            fx[s] = len(ems)
        except Exception:
            fx[s] = "?"
    REP.check("fx_emitter_handles", fx)


try:
    maps = {}
    for m in MAPS:
        try:
            maps[m.rsplit("/", 1)[-1]] = map_report(m)
        except Exception as ex:
            REP.err(f"map {m}", ex)
    REP.check("maps", maps)
    config_report()
    REP.check("asset_count", len(EAL.list_assets("/Game/RobotJet", recursive=True, include_folder=False)))
    REP.check("content_bytes", rjlib.folder_bytes("RobotJet"))
except Exception as ex:
    REP.err("top", ex)
REP.save()
