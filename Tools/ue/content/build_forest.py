"""m4_world: the forest of /Game/RobotJet/Maps/L_World + tree-trunk colliders (run build_world.py + build_city.py first).
Steps (env RJ_STEPS, default collider,place,check):
- collider : /Game/RobotJet/Environment/Meshes/SM_TrunkCollider = a copy of /Engine/BasicShapes/Cylinder (its one convex hull
             is the simple collision), simple-as-complex, no Nanite (it is never rendered). (StaticMeshEditorSubsystem is not
             available in the commandlet, so the engine cylinder's own hull is kept.)
- place    : removes the actors tagged RJForest, then per 2 km cell of _gen/forest.json (prep_world.py -> forest_gen.py) one
             ARJInstanceActor "Forest_<cx>_<cy>" with the tree wood + leaves HISMs (NoCollision, cull FOREST_CULL_M) and a
             HIDDEN HISM of trunk colliders (profile RJ_Trunk: blocks the robot capsule only, not the jet / camera / ground
             traces); plus "Forest_CityTrunks": colliders for the city's street trees (city_instances.json tree_*_wood).
             Called from build_city.py's place step too (place_forest), so a city re-place keeps the forest + colliders.
- check    : collider responses per channel, hidden + no shadow, instance counts, traces (Visibility / RJCamera / RJGround
             must pass through a trunk).
Trunk collider: radius TRUNK_R x tree scale (the film trees' trunks are r 0.15-0.25 m at the base, leaning up to ~0.4 m off the
pivot by 1.5 m), from the sunk base to TRUNK_H x scale (covers the robot capsule: radius 1.6 m, half height 4.05 m).
Run: Tools/ue/run_py.sh Tools/ue/content/build_forest.py <tag>   -> _out/build_forest.json"""
import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, setp

E = unreal
NAME = "build_forest"
MAP = "/Game/RobotJet/Maps/L_World"
G_MESH = "/Game/RobotJet/City/Meshes/Protos"
G_ENV = "/Game/RobotJet/Environment/Meshes"
COLLIDER = f"{G_ENV}/SM_TrunkCollider"
GEN = f"{rjlib.R}/Tools/ue/content/_gen"
CSRC = f"{rjlib.SA}/world/city"
FOREST_CULL_M = 6000.0          # leaves (m3_look 9 km; m4 perf: 6 km, the forest-floor tint carries the forests beyond)
WOOD_CULL_M = 2500.0            # m4 perf: branches are hidden inside the crowns beyond ~1 km
TRUNK_R = 0.32
TRUNK_H = 4.2
PROFILE = "RJ_Trunk"
STEPS = [s.strip() for s in os.environ.get("RJ_STEPS", "collider,place,check").split(",") if s.strip()]
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def step_collider(rep):
    sm = rjlib.load(COLLIDER)
    if sm is None:
        sm = EAL.duplicate_asset("/Engine/BasicShapes/Cylinder", COLLIDER)
        rep.log("duplicated cylinder", sm is not None)
    bs = sm.get_editor_property("body_setup")
    if bs is not None:
        setp(bs, "collision_trace_flag", E.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX, rep)
    try:
        ns = sm.get_editor_property("nanite_settings")
        if ns.get_editor_property("enabled"):
            ns.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", ns)
    except Exception as ex:
        rep.log("nanite settings", ex)
    EAL.save_loaded_asset(sm)
    b = sm.get_bounds()
    agg = bs.get_editor_property("agg_geom")
    elems = {k: len(agg.get_editor_property(k)) for k in ("box_elems", "sphere_elems", "sphyl_elems", "convex_elems")}
    if not sum(elems.values()):
        rep.err("collider", "SM_TrunkCollider has no simple collision")
    rep.check("collider", {"elems": elems, "trace_flag": str(bs.get_editor_property("collision_trace_flag")),
                           "bounds_origin_cm": [b.origin.x, b.origin.y, b.origin.z],
                           "bounds_extent_cm": [b.box_extent.x, b.box_extent.y, b.box_extent.z]})
    return sm


def collider_rows(sm, pts):
    """pts: flat [x, y, z_base, scale, ...] (UE m) -> flat 3x4 rows for add_mesh_instances_flat (UE m)."""
    b = sm.get_bounds()
    ex, ez, oz = b.box_extent.x, b.box_extent.z, b.origin.z          # cm
    out = []
    for k in range(0, len(pts), 4):
        x, y, z, s = pts[k:k + 4]
        sxy = (TRUNK_R * s * 100.0) / ex
        sz = (TRUNK_H * s * 100.0) / (2.0 * ez)
        zc = z + TRUNK_H * s * 0.5 - oz * sz / 100.0
        out += [sxy, 0.0, 0.0, x, 0.0, sxy, 0.0, y, 0.0, 0.0, sz, zc]
    return out


def hide_colliders(actor, sm):
    n = 0
    for h in actor.get_components_by_class(E.HierarchicalInstancedStaticMeshComponent):
        if h.get_editor_property("static_mesh") == sm:
            h.set_visibility(False, False)
            setp(h, "hidden_in_game", True)
            setp(h, "cast_shadow", False)
            setp(h, "affect_distance_field_lighting", False)
            setp(h, "affect_dynamic_indirect_lighting", False)
            setp(h, "generate_overlap_events", False)
            n += 1
    return n


def city_trunk_points():
    inst = json.load(open(f"{CSRC}/city_instances.json"))
    pts = []
    for e in inst:
        if not (e["proto"].startswith("tree_") and e["proto"].endswith("_wood")):
            continue
        T = e["transforms"]
        for k in range(0, len(T)):
            r = T[k]
            s = math.sqrt(r[0] ** 2 + r[4] ** 2 + r[8] ** 2)
            pts += [r[3], r[7], r[11], s]
    return pts


def place_forest(rep, eas=EAS, meshes=None, collider=None):
    """Spawn the forest cells + trunk colliders into the loaded L_World (actors tagged RJForest). Returns counts."""
    F = json.load(open(f"{GEN}/forest.json"))
    sm_c = collider or rjlib.load(COLLIDER)
    if sm_c is None:
        sm_c = step_collider(rep)
    meshes = meshes or {}
    t0 = time.time()
    n = {"trees": F["count"], "wood_leaves": 0, "colliders": 0, "city_colliders": 0, "cells": 0, "missing": []}
    for key, groups in sorted(F["cells"].items()):
        cx, cy = (int(v) for v in key.split("_"))
        a = eas.spawn_actor_from_class(E.RJInstanceActor, E.Vector((cx + 0.5) * F["cell_m"] * 100, (cy + 0.5) * F["cell_m"] * 100, 0), E.Rotator(0, 0, 0))
        a.set_actor_label(f"Forest_{cx}_{cy}")
        a.set_folder_path("Forest")
        a.set_editor_property("tags", ["RJForest"])
        for proto, flat in groups.items():
            sm = meshes.get(proto) or rjlib.load(f"{G_MESH}/{proto}")
            if sm is None:
                n["missing"].append(proto)
                continue
            meshes[proto] = sm
            cull = WOOD_CULL_M if proto.endswith("_wood") else FOREST_CULL_M
            n["wood_leaves"] += a.add_mesh_instances_flat(sm, flat, "None", cull * 100.0)
        pts = F.get("trunks", {}).get(key, [])
        if pts:
            n["colliders"] += a.add_mesh_instances_flat(sm_c, collider_rows(sm_c, pts), PROFILE, 0.0)
            hide_colliders(a, sm_c)
        n["cells"] += 1
    pts = city_trunk_points()
    a = eas.spawn_actor_from_class(E.RJInstanceActor, E.Vector(0, -95000, 0), E.Rotator(0, 0, 0))
    a.set_actor_label("Forest_CityTrunks")
    a.set_folder_path("Forest")
    a.set_editor_property("tags", ["RJForest"])
    n["city_colliders"] = a.add_mesh_instances_flat(sm_c, collider_rows(sm_c, pts), PROFILE, 0.0)
    hide_colliders(a, sm_c)
    n["missing"] = sorted(set(n["missing"]))
    n["seconds"] = round(time.time() - t0, 1)
    rep.check("forest", n)
    rep.log("forest placed", json.dumps(n))
    return n


def load_world(rep):
    ok = LES.load_level(MAP)
    rep.log("load_level", ok)
    if not ok:
        raise RuntimeError("L_World missing")
    WPL = E.WorldPartitionBlueprintLibrary
    descs = WPL.get_actor_descs()
    WPL.load_actors([d.get_editor_property("guid") for d in descs])
    rep.log("loaded actor descs", len(descs))
    return E.EditorLevelLibrary.get_editor_world()


def step_place(rep):
    world = load_world(rep)
    old = [a for a in EAS.get_all_level_actors() if any(str(t) == "RJForest" for t in a.tags)]
    if old:
        EAS.destroy_actors(old)
    rep.log("removed previous forest actors", len(old))
    place_forest(rep)
    t1 = time.time()
    saved = LES.save_current_level()
    rep.log("saved", saved, round(time.time() - t1, 1), "s")
    return world


def step_check(rep, world):
    sm_c = rjlib.load(COLLIDER)
    CH = E.CollisionChannel
    acts = [a for a in EAS.get_all_level_actors() if any(str(t) == "RJForest" for t in a.tags)]
    resp, hidden, total, sample = {}, [], 0, None
    for a in acts:
        for h in a.get_components_by_class(E.HierarchicalInstancedStaticMeshComponent):
            if h.get_editor_property("static_mesh") != sm_c:
                continue
            total += h.get_instance_count()
            hidden.append(bool(not h.is_visible()) and bool(h.get_editor_property("hidden_in_game")) and not h.get_editor_property("cast_shadow"))
            if not resp:
                for nm, ch in (("RJRobot", CH.ECC_RJ_ROBOT), ("RJJet", CH.ECC_RJ_JET),
                               ("RJCamera", CH.ECC_RJ_CAMERA), ("RJGround", CH.ECC_RJ_GROUND),
                               ("Visibility", CH.ECC_VISIBILITY), ("Camera", CH.ECC_CAMERA), ("Pawn", CH.ECC_PAWN)):
                    resp[nm] = str(h.get_collision_response_to_channel(ch))
                resp["profile"] = str(h.get_collision_profile_name())
                resp["enabled"] = str(h.get_collision_enabled())
            if sample is None and h.get_instance_count() > 0:
                r = h.get_instance_transform(0, True)
                if isinstance(r, tuple):
                    r = next((v for v in r if isinstance(v, E.Transform)), None)
                sample = r if isinstance(r, E.Transform) else None
    out = {"collider_instances": total, "collider_components": len(hidden), "all_hidden": all(hidden), "responses": resp}
    if sample is not None:
        p = sample.translation
        traces = {}
        TQ = E.TraceTypeQuery
        pick = lambda *ns: next((getattr(TQ, n) for n in ns if hasattr(TQ, n)), None)
        out["trace_type_names"] = [n for n in dir(TQ) if n.isupper()][:12]
        for nm, tq in (("Visibility", pick("TRACE_TYPE_QUERY1", "ECC_VISIBILITY")), ("Camera", pick("TRACE_TYPE_QUERY2", "ECC_CAMERA")),
                       ("RJCamera", pick("TRACE_TYPE_QUERY3", "ECC_RJ_CAMERA")), ("RJGround", pick("TRACE_TYPE_QUERY4", "ECC_RJ_GROUND"))):
            if tq is None:
                continue
            hit = E.SystemLibrary.line_trace_single(world, E.Vector(p.x - 300, p.y, p.z), E.Vector(p.x + 300, p.y, p.z), tq, True, [],
                                                    E.DrawDebugTrace.NONE, True)
            t = hit.to_tuple() if hit is not None else None
            comp = t[10] if t and len(t) > 10 else None
            traces[nm] = {"blocking": bool(t[0]) if t else False,
                          "hit_collider": bool(comp is not None and comp.get_class().get_name().endswith("InstancedStaticMeshComponent")
                                               and comp.get_editor_property("static_mesh") == sm_c)}
        out["traces_through_trunk"] = traces
        out["sample_cm"] = [round(p.x), round(p.y), round(p.z)]
    rep.check("checks", out)


if __name__ == "__main__":
    REP = rjlib.Report(NAME)
    try:
        REP.log("steps", STEPS)
        if "collider" in STEPS:
            step_collider(REP)
        world = None
        if "place" in STEPS:
            world = step_place(REP)
        if "check" in STEPS:
            step_check(REP, world or load_world(REP))
    except Exception as ex:
        REP.err("top", ex)
    REP.save()
