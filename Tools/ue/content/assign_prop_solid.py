"""Lambo 2B1 (SPEC_LAMBO 3.2, 6.4 B3 row): the car-solid city props on /Game/RobotJet/Maps/L_World.
RJ_PropSolid (= RJ_Prop exactly + Block RJCar, Config/DefaultEngine.ini) goes to the instanced car_bus / car_sedan / car_suv /
car_taxi / car_van HISMs. RJ_PropBigSolid (= RJ_PropBig + Block RJCar) goes to the meshes in BIG_SOLID (none today: city_meshes.json
has no RJ_PropBig mesh; a mesh is added only when car_props or the Forest drive shows the car passing through a big prop).
LEFT OUT on purpose (2B1, measured by this script's first run, 17:56, and _out/l2b1_probe_boxes.json): 3.2 also names streetlight,
trafficlight and the sign posts, but each of those meshes has ONE box collision = its whole bounds: the streetlight's box is 3.22 x
0.50 x 9.0 m (it spans the 3.1 m arm out over the road, from the ground up), the trafficlight's 9.18 x 0.51 x 6.8 m (its arm across
the road), and an SM_City_Signs_<cell> tile's box 1.8 x 344.7 x 31.9 m (every sign of a 400 m cell merged). Blocking the car on
them would put invisible walls across the lanes; they stay RJ_Prop (the car scrapes through them, 3.2) until their meshes get
post-sized collision (a content change of the proto meshes: open item for the lead / B4).
Only components whose profile is RJ_Prop (RJ_PropBig for BIG_SOLID) change; robot, jet, camera and weapon responses of the new
profiles equal the old ones, so the jet's runs are unchanged (rule J). The content diff is ONLY those components' collision
profile: every RJInstanceActor HISM and every StaticMeshActor component's (mesh, profile, instance count) is recorded before and
after, and the script fails (without saving) if anything else differs.
Also reported: the simple collision of each target mesh (box / convex / sphere / capsule element counts and the body setup's
collision trace flag), since the car's box probe meets that shape.
Re-runnable (a second run finds the profiles already set and changes nothing).
Run: Tools/ue/run_py.sh Tools/ue/content/assign_prop_solid.py <tag>  -> _out/assign_prop_solid.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib

E = unreal
REP = rjlib.Report("assign_prop_solid")
MAP = "/Game/RobotJet/Maps/L_World"
SOLID = {"car_bus", "car_sedan", "car_suv", "car_taxi", "car_van"}
LEFT_OUT = {"streetlight", "trafficlight", "SM_City_Signs_*"}   # bounds-sized single boxes (docstring)
BIG_SOLID = set()          # RJ_PropBig meshes that must stop the car (none today, SPEC_LAMBO 3.2)
EAS = E.get_editor_subsystem(E.EditorActorSubsystem)
LES = E.get_editor_subsystem(E.LevelEditorSubsystem)


def snapshot():
    """(actor label, component name) -> (mesh, profile, instances) for every HISM of an RJInstanceActor and every
    StaticMeshActor component"""
    snap = {}
    for a in EAS.get_all_level_actors():
        if isinstance(a, E.RJInstanceActor):
            for c in a.get_components_by_class(E.HierarchicalInstancedStaticMeshComponent):
                m = c.get_editor_property("static_mesh")
                snap[(a.get_actor_label(), c.get_name())] = (m.get_name() if m else "", str(c.get_collision_profile_name()), c.get_instance_count())
        elif isinstance(a, E.StaticMeshActor):
            c = a.static_mesh_component
            m = c.get_editor_property("static_mesh")
            snap[(a.get_actor_label(), c.get_name())] = (m.get_name() if m else "", str(c.get_collision_profile_name()), 1)
    return snap


def target(mesh, profile):
    """the profile this component should get (None = leave it)"""
    if profile == "RJ_Prop" and mesh in SOLID:
        return "RJ_PropSolid"
    if profile == "RJ_PropBig" and mesh in BIG_SOLID:
        return "RJ_PropBigSolid"
    return None


def collision_info(mesh):
    try:
        bs = mesh.get_editor_property("body_setup")
        ag = bs.get_editor_property("agg_geom")
        return {"box": len(ag.get_editor_property("box_elems")), "convex": len(ag.get_editor_property("convex_elems")),
                "sphere": len(ag.get_editor_property("sphere_elems")), "capsule": len(ag.get_editor_property("sphyl_elems")),
                "trace_flag": str(bs.get_editor_property("collision_trace_flag"))}
    except Exception as ex:
        return {"error": str(ex)}


try:
    if not LES.load_level(MAP):
        raise RuntimeError("L_World missing")
    WPL = E.WorldPartitionBlueprintLibrary
    descs = WPL.get_actor_descs()
    WPL.load_actors([d.get_editor_property("guid") for d in descs])
    REP.log("loaded actor descs", len(descs))
    before = snapshot()
    REP.log("components", len(before))
    changed, coll = {}, {}
    for a in EAS.get_all_level_actors():
        comps = []
        if isinstance(a, E.RJInstanceActor):
            comps = list(a.get_components_by_class(E.HierarchicalInstancedStaticMeshComponent))
        elif isinstance(a, E.StaticMeshActor):
            comps = [a.static_mesh_component]
        for c in comps:
            m = c.get_editor_property("static_mesh")
            if not m:
                continue
            want = target(m.get_name(), str(c.get_collision_profile_name()))
            if want is None:
                continue
            if m.get_name() not in coll:
                coll[m.get_name()] = collision_info(m)
            a.modify()
            c.modify()
            c.set_collision_profile_name(want)
            k = f"{m.get_name()} -> {want}"
            n = c.get_instance_count() if isinstance(c, E.HierarchicalInstancedStaticMeshComponent) else 1
            changed[k] = [changed.get(k, [0, 0])[0] + 1, changed.get(k, [0, 0])[1] + n]
    REP.check("changed_components_instances", changed)
    REP.check("target_mesh_collision", coll)
    after = snapshot()
    diffs, bad = 0, []
    for key, (m, p, n) in before.items():
        a2 = after.get(key)
        if a2 is None:
            bad.append([list(key), "missing after"]); continue
        if a2 == (m, p, n):
            continue
        diffs += 1
        want = target(m, p)
        if not (a2[0] == m and a2[2] == n and want is not None and a2[1] == want):
            bad.append([list(key), [m, p, n], list(a2)])
    extra = [list(k) for k in after if k not in before]
    REP.check("diff", {"components_before": len(before), "components_after": len(after), "changed": diffs, "unexpected": bad[:50],
                       "unexpected_n": len(bad), "new_components": extra[:20]})
    if bad or extra:
        raise RuntimeError(f"unexpected content changes: {len(bad)} changed, {len(extra)} new; NOT saved")
    if diffs:
        saved = E.EditorLoadingAndSavingUtils.save_dirty_packages(True, False)
        REP.log("saved dirty map packages", saved)
    else:
        REP.log("nothing to change (already assigned)")
except Exception as ex:
    REP.err("top", ex)
REP.save()
