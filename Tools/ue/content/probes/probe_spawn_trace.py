"""Probe: why the verify_maps spawn trace misses the roof. Traces down from each map's PlayerStart (simple / complex,
Visibility and RJGround) and lists the tower actor's collision setup. -> _out/probe_spawn_trace.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import unreal, rjlib
REP = rjlib.Report("probe_spawn_trace")
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
res = {}
for m in ["/Game/RobotJet/Maps/L_Test", "/Game/RobotJet/Maps/L_World"]:
    LES.load_level(m)
    world = UES.get_editor_world()
    actors = EAS.get_all_level_actors()
    ps = [a for a in actors if isinstance(a, unreal.PlayerStart)][0]
    p = ps.get_actor_location()
    e = unreal.Vector(p.x, p.y, p.z - 100000.0)
    r = {}
    for ch_name in ("ECC_VISIBILITY", "TRACE_TYPE_QUERY4", "TRACE_TYPE_QUERY6"):
        ch = getattr(unreal.TraceTypeQuery, ch_name, None)
        if ch is None:
            continue
        for cx in (False, True):
            try:
                hits = unreal.SystemLibrary.line_trace_multi(world, p, e, ch, cx, [], unreal.DrawDebugTrace.NONE, True)
                r[f"{ch_name}_complex{cx}"] = [(h.to_tuple()[9].get_name() if h.to_tuple()[9] else None,
                                                round(h.to_tuple()[4].z / 100.0, 2)) for h in (hits or [])][:6]
            except Exception as ex:
                r[f"{ch_name}_complex{cx}"] = str(ex)
    # actors under the start (xy within 50 m)
    near = []
    for a in actors:
        if isinstance(a, unreal.StaticMeshActor):
            o, ext = a.get_actor_bounds(False)
            if abs(o.x - p.x) <= ext.x and abs(o.y - p.y) <= ext.y:
                c = a.static_mesh_component
                sm = c.static_mesh
                bs = sm.get_editor_property("body_setup") if sm else None
                near.append({"label": a.get_actor_label(), "mesh": sm.get_name() if sm else None,
                             "profile": str(c.get_collision_profile_name()), "enabled": str(c.get_collision_enabled()),
                             "top_m": round((o.z + ext.z) / 100.0, 2),
                             "trace_flag": str(bs.get_editor_property("collision_trace_flag")) if bs else None,
                             "simple_shapes": (len(bs.get_editor_property("agg_geom").get_editor_property("box_elems")) +
                                               len(bs.get_editor_property("agg_geom").get_editor_property("convex_elems"))) if bs else None,
                             "phys_state": c.is_physics_state_created() if hasattr(c, "is_physics_state_created") else "?"})
    r["start_m"] = [round(p.x / 100, 2), round(p.y / 100, 2), round(p.z / 100, 2)]
    r["actors_under_start"] = near[:10]
    res[m.rsplit("/", 1)[-1]] = r
REP.check("traces", res)
REP.save()
