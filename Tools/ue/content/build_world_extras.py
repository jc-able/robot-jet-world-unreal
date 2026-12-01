"""m2_world: horizon, rocks and test starts in /Game/RobotJet/Maps/L_World (run AFTER build_world.py and build_city.py;
rebuild_world_all.py runs the three in one editor session). Re-runnable: everything it places carries the tag
RJWorldExtra and is removed first. Steps (env RJ_STEPS, default all): import, mat, place, check.
- import : SourceArt/world/far/SM_FarTerrain.fbx -> /Game/RobotJet/Environment/World/Far/ (Interchange static, Nanite,
           no collision, vertex colours Replace, no distance field), SourceArt/world/rocks/*.glb ->
           /Game/RobotJet/Environment/Rocks/ (glTF materials + embedded textures, Nanite, complex-as-simple collision).
           Incremental by file stamp (_out/extras_import_stamps.json).
- mat    : M_FarTerrain (vertex colour albedo, rough 0.92, spec 0.3); rock material tint toward the landscape rock grade.
- place  : far terrain actor (always loaded, no collision, no DF lighting), rocks as ARJInstanceActor per 2 km cell
           (RJ_World big / RJ_Prop small), PlayerStarts from SourceArt/world/test_starts.json (all but Roof, which
           build_world.py places), save.
- fog    : m4_world horizon fog (HORIZON_FOG: thin layer + broad second layer on the HeightFog actor), save.
- check  : mesh bounds vs the sources, instance counts, a trace down at each ground start (the ground within 0.6 m of the
           start's feet), sky above each start clear of rocks, the far seam.
Run: Tools/ue/run_py.sh Tools/ue/content/build_world_extras.py <tag>   -> _out/build_world_extras.json"""
import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, MEL, setp

E = unreal
REP = rjlib.Report("build_world_extras")
MAP = "/Game/RobotJet/Maps/L_World"
G_ENV = "/Game/RobotJet/Environment"
G_FAR = f"{G_ENV}/World/Far"
G_ROCK = f"{G_ENV}/Rocks"
WSRC = f"{rjlib.SA}/world"
STAMPS = f"{rjlib.OUT}/extras_import_stamps.json"
STEPS = [s.strip() for s in os.environ.get("RJ_STEPS", "import,mat,place,fog,check").split(",") if s.strip()]
# m4_world horizon fog: the look's single thin fog layer (density 0.016, height falloff 0.2 = halves every ~50 m) drew a flat
# white sheet at the horizon from altitude (the far ground deep in the layer, the sky just above it clear). Split it: the thin
# layer at 0.013 + a broad second layer 0.003 with falloff 0.03 (halves every ~330 m): the same density at street level
# (0.016), a smooth haze gradient from the jet instead of a sheet edge. Applied to the HeightFog actor after build_world's look.
HORIZON_FOG = {"fog_density": 0.013, "second": {"fog_density": 0.003, "fog_height_falloff": 0.03, "fog_height_offset": 0.0}}
TAG = "RJWorldExtra"
IMPORT_BUDGET_S = float(os.environ.get("RJ_IMPORT_BUDGET", "400"))
ROCK_CELL_M = 2000.0
ROCKS = json.load(open(f"{WSRC}/rocks/rock_instances.json"))
STARTS = json.load(open(f"{WSRC}/test_starts.json"))["starts"]
FAR = json.load(open(f"{WSRC}/far/far.json"))
LES = E.get_editor_subsystem(E.LevelEditorSubsystem)
EAS = E.get_editor_subsystem(E.EditorActorSubsystem)
ROCK_TINT = (0.80, 0.78, 0.76)    # multiplies the scans' albedo toward the landscape's graded rock (0.16, 0.15, 0.14)


def pipeline(name, nanite, collision, materials):
    p = E.InterchangeGenericAssetsPipeline()
    setp(p, "import_offset_uniform_scale", 1.0, REP)
    mp = p.get_editor_property("mesh_pipeline")
    setp(mp, "import_static_meshes", True, REP)
    setp(mp, "import_skeletal_meshes", False, REP)
    setp(mp, "combine_static_meshes_behavior", E.InterchangeCombineStaticMeshesBehavior.ALL, REP)
    setp(mp, "build_nanite", nanite, REP)
    setp(mp, "generate_lightmap_u_vs", False, REP)
    setp(mp, "collision", collision, REP)
    if collision:
        setp(mp, "fallback_collision_type", E.InterchangeMeshCollision.BOX, REP)
    mat = p.get_editor_property("material_pipeline")
    setp(mat, "import_materials", materials, REP)
    try:
        setp(mat.get_editor_property("texture_pipeline"), "import_textures", materials, REP)
    except Exception as ex:
        REP.log("no texture_pipeline", ex)
    cm = p.get_editor_property("common_meshes_properties")
    setp(cm, "force_all_mesh_as_type", E.InterchangeForceMeshType.IFMT_STATIC_MESH, REP)
    setp(cm, "recompute_normals", False, REP)
    setp(cm, "recompute_tangents", True, REP)
    setp(cm, "bake_meshes", True, REP)
    setp(cm, "vertex_color_import_option", E.InterchangeVertexColorImportOption.IVCIO_REPLACE, REP)
    setp(cm, "import_lods", False, REP)
    setp(p, "use_source_name_for_asset", False, REP)
    setp(p, "asset_name", name, REP)
    return p


def import_one(src, folder, name, nanite, collision, materials, stamps):
    path = f"{folder}/{name}"
    st = f"{os.path.getmtime(src):.0f}:{os.path.getsize(src)}"
    if stamps.get(name) == st and EAL.does_asset_exist(path):
        return rjlib.load(path), False
    got = rjlib.import_file(src, folder, pipeline(name, nanite, collision, materials), name=name)
    sm = rjlib.load(path)
    if sm is None or not isinstance(sm, E.StaticMesh):
        cand = [g.split(".")[0] for g in got if rjlib.asset_class(g.split(".")[0]) == "StaticMesh"]
        REP.log("import", name, "came out as", got)
        if cand:
            if EAL.does_asset_exist(path):
                EAL.delete_asset(path)
            EAL.rename_asset(cand[0], path)
            sm = rjlib.load(path)
    if sm is None:
        raise RuntimeError(f"no static mesh at {path}; imported {got}")
    stamps[name] = st
    return sm, True


def step_import():
    stamps = json.load(open(STAMPS)) if os.path.exists(STAMPS) else {}
    t0 = time.time()
    out = {}
    far_names = sorted(FAR["chunks_tris"])
    if os.environ.get("RJ_FAR_ONLY"):
        far_names = [n for n in far_names if n in os.environ["RJ_FAR_ONLY"].split(",")]
    for name in far_names:
        if time.time() - t0 > IMPORT_BUDGET_S:
            out[name] = "left for the next run"
            continue
        try:
            t1 = time.time()
            sm, new = import_one(f"{WSRC}/far/{name}.fbx", G_FAR, name, True, False, False, stamps)
            if new:
                try:
                    bs = E.EditorStaticMeshLibrary.get_lod_build_settings(sm, 0)
                    setp(bs, "distance_field_resolution_scale", 0.0, REP)
                    E.EditorStaticMeshLibrary.set_lod_build_settings(sm, 0, bs)
                except Exception as ex:
                    REP.log("far DF off failed", ex)
                EAL.save_loaded_asset(sm)
                json.dump(stamps, open(STAMPS, "w"), indent=0)
            out[name] = f"imported {time.time() - t1:.1f} s" if new else "unchanged"
        except Exception as ex:
            REP.err(f"import {name}", ex)
    if os.environ.get("RJ_ROCKS_ONLY") == "none":
        json.dump(stamps, open(STAMPS, "w"), indent=0)
        REP.check("import", {"meshes": out, "seconds": round(time.time() - t0, 1)})
        return
    for rid, m in ROCKS["meta"].items():
        name = f"SM_Rock_{rid}"
        try:
            sm, new = import_one(f"{WSRC}/rocks/{m['glb']}", f"{G_ROCK}/{rid}", name, True, True, True, stamps)
            if new:
                body = sm.get_editor_property("body_setup")
                if body is not None:
                    body.set_editor_property("collision_trace_flag", E.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                EAL.save_loaded_asset(sm)
            out[name] = "imported" if new else "unchanged"
        except Exception as ex:
            REP.err(f"import {name}", ex)
    json.dump(stamps, open(STAMPS, "w"), indent=0)
    rjlib.save_folder(G_FAR)
    rjlib.save_folder(G_ROCK)
    REP.check("import", {"meshes": out, "seconds": round(time.time() - t0, 1)})


# ------------------------------------------------------------------ materials
def far_material():
    m, created = rjlib.ensure_asset("M_FarTerrain", G_FAR, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    mb = rjlib.MatBuilder(m)
    vc = mb.node(E.MaterialExpressionVertexColor, -600, 0)
    base = mb.node(E.MaterialExpressionMultiply, -350, 0)
    mb.link(vc, base, "A", "")
    mb.link(mb.scalar("Bright", 1.0, -600, 150), base, "B")
    mb.out(base, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(mb.scalar("Roughness", 0.92, -350, 200), E.MaterialProperty.MP_ROUGHNESS)
    mb.out(mb.scalar("Specular", 0.3, -350, 300), E.MaterialProperty.MP_SPECULAR)
    errs = MEL.recompile_material(m)
    REP.check("far_material_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    return m


def step_mat():
    fm = far_material()
    for name in FAR["chunks_tris"]:
        sm = rjlib.load(f"{G_FAR}/{name}")
        if sm is not None and sm.get_material(0) != fm:
            sm.set_material(0, fm)
            EAL.save_loaded_asset(sm)
    # rocks: the glTF import made material instances; tint their base colour factor toward the landscape rock
    info = {}
    for rid in ROCKS["meta"]:
        sm = rjlib.load(f"{G_ROCK}/{rid}/SM_Rock_{rid}")
        if sm is None:
            continue
        mats = []
        for k in range(len(sm.static_materials)):
            mi = sm.get_material(k)
            if mi is None:
                mats.append(None)
                continue
            d = {"path": mi.get_path_name(), "class": mi.get_class().get_name()}
            if isinstance(mi, E.MaterialInstanceConstant):
                vp = [str(p.parameter_info.name) for p in mi.get_editor_property("vector_parameter_values")]
                d["vector_params"] = vp
                for pn in ("BaseColorFactor", "Base Color Factor", "BaseColor"):
                    try:
                        cur = MEL.get_material_instance_vector_parameter_value(mi, pn)
                        MEL.set_material_instance_vector_parameter_value(mi, pn, E.LinearColor(ROCK_TINT[0], ROCK_TINT[1], ROCK_TINT[2], 1.0))
                        MEL.update_material_instance(mi)
                        EAL.save_loaded_asset(mi)
                        d["tinted"] = pn
                        break
                    except Exception:
                        continue
            mats.append(d)
        info[rid] = mats
    REP.check("rock_materials", info)


# ------------------------------------------------------------------ place
def load_world():
    ok = LES.load_level(MAP)
    if not ok:
        raise RuntimeError("L_World missing (run build_world.py first)")
    WPL = E.WorldPartitionBlueprintLibrary
    descs = WPL.get_actor_descs()
    WPL.load_actors([d.get_editor_property("guid") for d in descs])
    REP.log("loaded actor descs", len(descs))
    return E.EditorLevelLibrary.get_editor_world()


def tag(a):
    a.set_editor_property("tags", [TAG])
    setp(a, "is_spatially_loaded", False, REP)


def step_place():
    world = load_world()
    old = [a for a in EAS.get_all_level_actors() if TAG in [str(t) for t in a.tags]]
    if old:
        EAS.destroy_actors(old)
    REP.log("removed previous extras", len(old))
    # far terrain (one actor per chunk, pivots at the origin)
    n_far = 0
    for name in sorted(FAR["chunks_tris"]):
        sm = rjlib.load(f"{G_FAR}/{name}")
        if sm is None:
            continue
        n_far += 1
        a = EAS.spawn_actor_from_class(E.StaticMeshActor, E.Vector(0, 0, 0), E.Rotator(0, 0, 0))
        a.set_actor_label(name.replace("SM_", ""))
        a.set_folder_path("World/Horizon")
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_collision_profile_name("NoCollision")
        setp(c, "affect_distance_field_lighting", False, REP)
        setp(c, "cast_shadow", True, REP)
        tag(a)
    REP.check("far_actors", {"placed": n_far, "chunks": len(FAR["chunks_tris"])})
    # rocks per 2 km cell
    cells = {}
    for e in ROCKS["entries"]:
        Tm = e["transforms"]
        for k in range(0, len(Tm), 12):
            r = Tm[k:k + 12]
            key = (int(math.floor(r[3] / ROCK_CELL_M)), int(math.floor(r[7] / ROCK_CELL_M)))
            cells.setdefault(key, {}).setdefault((e["proto"], e["collision"], e["cull_m"]), []).extend(r)
    meshes = {f"SM_Rock_{rid}": rjlib.load(f"{G_ROCK}/{rid}/SM_Rock_{rid}") for rid in ROCKS["meta"]}
    n = 0
    missing = sorted(k for k, v in meshes.items() if v is None)
    for (cx, cy), groups in sorted(cells.items()):
        a = EAS.spawn_actor_from_class(E.RJInstanceActor, E.Vector((cx + 0.5) * ROCK_CELL_M * 100, (cy + 0.5) * ROCK_CELL_M * 100, 0), E.Rotator(0, 0, 0))
        a.set_actor_label(f"Rocks_{cx}_{cy}")
        a.set_folder_path("World/Rocks")
        tag(a)
        for (proto, coll, cull), flat in groups.items():
            if meshes.get(proto) is None:
                continue
            n += a.add_mesh_instances_flat(meshes[proto], flat, coll, float(cull) * 100.0)
    REP.check("rocks", {"placed": n, "expected": sum(e["count"] for e in ROCKS["entries"]), "cell_actors": len(cells),
                        "missing_meshes": missing})
    # test starts (Roof is build_world.py's)
    ps_out = []
    for s in STARTS:
        if s["tag"] == "Roof":
            continue
        x, y, z = s["actor_loc_m"]
        ps = EAS.spawn_actor_from_class(E.PlayerStart, E.Vector(x * 100.0, y * 100.0, z * 100.0),
                                        E.Rotator(roll=0.0, pitch=0.0, yaw=float(s["yaw_deg"])))
        ps.set_actor_label(f"PlayerStart_{s['tag']}")
        setp(ps, "player_start_tag", s["tag"], REP)
        ps.set_folder_path("World/TestStarts")
        tag(ps)
        ps_out.append([s["tag"], round(x * 100.0, 1), round(y * 100.0, 1), round(z * 100.0, 1), s["yaw_deg"]])
    REP.check("player_starts", ps_out)
    t0 = time.time()
    saved = LES.save_current_level()
    REP.log("saved", saved, round(time.time() - t0, 1), "s")
    return world


# ------------------------------------------------------------------ horizon fog (m4_world)
def step_fog(world):
    fog = [a for a in EAS.get_all_level_actors() if a.get_actor_label() == "HeightFog"]
    if not fog:
        REP.err("fog", "no HeightFog actor")
        return
    fc = fog[0].get_component_by_class(E.ExponentialHeightFogComponent)
    setp(fc, "fog_density", HORIZON_FOG["fog_density"], REP)
    sd = fc.get_editor_property("second_fog_data")
    for k, v in HORIZON_FOG["second"].items():
        setp(sd, k, v, REP)
    fc.set_editor_property("second_fog_data", sd)
    sd2 = fc.get_editor_property("second_fog_data")
    REP.check("horizon_fog", {"fog_density": fc.get_editor_property("fog_density"),
                              "fog_height_falloff": fc.get_editor_property("fog_height_falloff"),
                              "fog_max_opacity": fc.get_editor_property("fog_max_opacity"),
                              "second": {k: sd2.get_editor_property(k) for k in HORIZON_FOG["second"]}})
    saved = LES.save_current_level()
    REP.log("fog saved", saved)


# ------------------------------------------------------------------ check
def trace(world, x, y, z0, z1, ignore=()):
    hit = E.SystemLibrary.line_trace_single(world, E.Vector(x, y, z0), E.Vector(x, y, z1), E.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                            True, list(ignore), E.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    t = hit.to_tuple()
    if not t[0]:
        return None
    a = t[9] if len(t) > 9 else None
    return round(t[4].z, 1), (a.get_actor_label() if a else "")


def step_check(world):
    out = {}
    mn = [1e18] * 3; mx = [-1e18] * 3; nan = []; missing = []
    for name in FAR["chunks_tris"]:
        sm = rjlib.load(f"{G_FAR}/{name}")
        if sm is None:
            missing.append(name)
            continue
        bb = sm.get_bounding_box()
        mn = [min(mn[0], bb.min.x), min(mn[1], bb.min.y), min(mn[2], bb.min.z)]
        mx = [max(mx[0], bb.max.x), max(mx[1], bb.max.y), max(mx[2], bb.max.z)]
        try:
            if not sm.get_editor_property("nanite_settings").get_editor_property("enabled"):
                nan.append(name)
        except Exception:
            pass
    if not missing:
        out["far_bounds_m"] = [[round(v / 100, 1) for v in mn], [round(v / 100, 1) for v in mx]]
        out["far_bounds_ok"] = (abs(mn[0] / 100 + FAR["half_size_m"]) < 5 and abs(mx[0] / 100 - FAR["half_size_m"]) < 5
                                and abs(mx[2] / 100 - FAR["z_range_m"][1]) < 2)
    out["far_missing"] = missing
    out["far_nanite_off"] = nan
    rb = {}
    for rid, m in ROCKS["meta"].items():
        r = rjlib.load(f"{G_ROCK}/{rid}/SM_Rock_{rid}")
        if r is None:
            rb[rid] = None
            continue
        bb = r.get_bounding_box()
        mn, mx = m["aabb_min_m_yup"], m["aabb_max_m_yup"]
        rb[rid] = {"ue_min_cm": [round(bb.min.x), round(bb.min.y), round(bb.min.z)], "ue_max_cm": [round(bb.max.x), round(bb.max.y), round(bb.max.z)],
                   "gltf_min_m": mn, "gltf_max_m": mx,
                   "base_z_ok": abs(bb.min.z / 100.0 - mn[1]) < 0.05 and abs(bb.max.z / 100.0 - mx[1]) < 0.05,
                   "collision": str(r.get_editor_property("body_setup").get_editor_property("collision_trace_flag")) if r.get_editor_property("body_setup") else None}
    out["rock_bounds"] = rb
    # starts: ground under each ground start; nothing blocking just above the feet
    st = {}
    for s in STARTS:
        x, y, z = s["loc_m"]
        h = trace(world, x * 100.0, y * 100.0, z * 100.0 + 3000.0, z * 100.0 - 3000.0)
        rec = {"ground_hit_cm": h[0] if h else None, "hit": h[1] if h else None}
        if s["ground"]:
            rec["ok"] = h is not None and abs(h[0] - z * 100.0) < 60.0
        else:
            rec["clear_below_m"] = None if h is None else round(z - h[0] / 100.0, 1)
            rec["ok"] = h is None or (z * 100.0 - h[0]) > 2000.0
        st[s["tag"]] = rec
    out["starts"] = st
    acts = EAS.get_all_level_actors()
    out["player_start_tags"] = sorted(str(a.get_editor_property("player_start_tag")) for a in acts if isinstance(a, E.PlayerStart))
    tot = 0
    for a in acts:
        if isinstance(a, E.RJInstanceActor) and TAG in [str(t) for t in a.tags]:
            tot += a.get_total_instance_count()
    out["rock_instances_in_map"] = tot
    water = [a for a in acts if a.get_actor_label().startswith("Water_")]
    out["water_actors"] = {a.get_actor_label(): [round(a.get_actor_location().x / 100), round(a.get_actor_location().y / 100),
                                                 round(a.get_actor_scale3d().x), round(a.get_actor_scale3d().y)] for a in water}
    out["content_mb"] = {"Environment": round(rjlib.folder_bytes("RobotJet/Environment") / 1e6, 1)}
    REP.check("checks", out)


try:
    REP.log("steps", STEPS)
    if "import" in STEPS:
        step_import()
    if "mat" in STEPS:
        step_mat()
    world = None
    if "place" in STEPS:
        world = step_place()
    if "fog" in STEPS:
        if world is None:
            world = load_world()
        step_fog(world)
    if "check" in STEPS:
        if world is None:
            world = load_world()
        step_check(world)
except Exception as ex:
    REP.err("top", ex)
REP.save()
