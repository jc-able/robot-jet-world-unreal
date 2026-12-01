"""ue_content item 2 (Milestone 1): /Game/RobotJet/Maps/L_Test (re-runnable: rebuilds the map's actors in place).
Grey box: 16 km flat ground (top z 0; covers the 2 km of SPEC 8 and the bot's StreetStart at (-1500, 600) m), the 240 m
tower (92 x 66 m roof, centred at the origin like ARJGameMode's placeholder), a 1.1 m RJ_Parapet, a few RJ_World blocks
(incl. the blocked-dash wall and block at the placeholder's places), a 2.5 m deep water strip (RJ_Water surface + an
RJ_WadeVolume box), sky/sun/fog/clouds/post per SPEC 5, one PlayerStart on the roof facing the +X edge (tag Roof),
GameMode override RJGameMode. Physical materials PM_Hard/PM_Soft/PM_Snow/PM_Water in /Game/RobotJet/Data/PhysMats.
Run: Tools/ue/run_py.sh Tools/ue/content/build_test_level.py <tag>  -> Tools/ue/content/_out/build_test_level.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, AT, MEL, setp

REP = rjlib.Report("build_test_level")
MAP = "/Game/RobotJet/Maps/L_Test"
G_ENV = "/Game/RobotJet/Environment"
G_PM = "/Game/RobotJet/Data/PhysMats"
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
CUBE = "/Engine/BasicShapes/Cube.Cube"   # 100 cm cube, pivot at the centre

TOWER_HALF = (4600.0, 3300.0, 12000.0)    # 92 x 66 x 240 m
ROOF_Z = 24000.0
TOWER_ROOF_SPAWN = unreal.Vector(-4000.0, 0.0, ROOF_Z + 405.0)  # = ARJGameMode::TowerRoof + 405
STREET = (-150000.0, 60000.0, 0.0)        # = ARJGameMode::StreetStart
WATER = {"x0": 40000.0, "x1": 44000.0, "y0": -30000.0, "y1": 30000.0, "surface": -20.0, "depth": 250.0}
GROUND_HALF = 800000.0                    # 16 km x 16 km (the 4 km edge showed on the horizon)
GROUND_THICK = 1000.0


def physmats():
    out = {}
    for n, fr in (("PM_Hard", 0.8), ("PM_Soft", 0.9), ("PM_Snow", 0.4), ("PM_Water", 0.1)):
        fac = unreal.PhysicalMaterialFactoryNew()
        pm, _ = rjlib.ensure_asset(n, G_PM, unreal.PhysicalMaterial, fac)
        setp(pm, "friction", fr, REP)
        EAL.save_loaded_asset(pm)
        out[n] = pm
    return out


def checker_material():
    """M_TestGrid: world-aligned 10 m checker in two greys (WorldGridMaterial's 1 m grid turned to noise at range)."""
    E = unreal
    m, _ = rjlib.ensure_asset("M_TestGrid", G_ENV, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    wp = MEL.create_material_expression(m, E.MaterialExpressionWorldPosition, -1200, 0)
    cell = MEL.create_material_expression(m, E.MaterialExpressionScalarParameter, -1200, 150)
    cell.set_editor_property("parameter_name", "CellCm")
    cell.set_editor_property("default_value", 1000.0)
    div = MEL.create_material_expression(m, E.MaterialExpressionDivide, -1000, 50)
    MEL.connect_material_expressions(wp, "", div, "A")
    MEL.connect_material_expressions(cell, "", div, "B")
    fl = MEL.create_material_expression(m, E.MaterialExpressionFloor, -850, 50)
    MEL.connect_material_expressions(div, "", fl, "")
    ones = MEL.create_material_expression(m, E.MaterialExpressionConstant3Vector, -850, 180)
    ones.set_editor_property("constant", E.LinearColor(1.0, 1.0, 1.0, 1.0))
    dot = MEL.create_material_expression(m, E.MaterialExpressionDotProduct, -700, 100)
    MEL.connect_material_expressions(fl, "", dot, "A")
    MEL.connect_material_expressions(ones, "", dot, "B")
    half = MEL.create_material_expression(m, E.MaterialExpressionMultiply, -550, 100)
    half.set_editor_property("const_b", 0.5)
    MEL.connect_material_expressions(dot, "", half, "A")
    fr = MEL.create_material_expression(m, E.MaterialExpressionFrac, -420, 100)
    MEL.connect_material_expressions(half, "", fr, "")
    a = MEL.create_material_expression(m, E.MaterialExpressionVectorParameter, -420, -120)
    a.set_editor_property("parameter_name", "ColorA")
    a.set_editor_property("default_value", E.LinearColor(0.16, 0.16, 0.165, 1.0))
    b = MEL.create_material_expression(m, E.MaterialExpressionVectorParameter, -420, 250)
    b.set_editor_property("parameter_name", "ColorB")
    b.set_editor_property("default_value", E.LinearColor(0.28, 0.28, 0.27, 1.0))
    lp = MEL.create_material_expression(m, E.MaterialExpressionLinearInterpolate, -200, 50)
    MEL.connect_material_expressions(a, "", lp, "A")
    MEL.connect_material_expressions(b, "", lp, "B")
    MEL.connect_material_expressions(fr, "", lp, "Alpha")
    MEL.connect_material_property(lp, "", E.MaterialProperty.MP_BASE_COLOR)
    r = MEL.create_material_expression(m, E.MaterialExpressionConstant, -200, 250)
    r.set_editor_property("r", 0.85)
    MEL.connect_material_property(r, "", E.MaterialProperty.MP_ROUGHNESS)
    errs = MEL.recompile_material(m)
    REP.check("grid_material_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    return m


def materials(pms):
    grid = checker_material()
    mi, _ = rjlib.ensure_asset("MI_TestGrid", G_ENV, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, grid)
    setp(mi, "phys_material", pms["PM_Hard"], REP)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    # simple water: translucent deep blue, glossy
    w, _ = rjlib.ensure_asset("M_TestWater", G_ENV, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(w)
    setp(w, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT, REP)
    setp(w, "phys_material", pms["PM_Water"], REP)
    try:
        setp(w, "translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, REP)
    except Exception as ex:
        REP.log("translucency mode", ex)
    col = MEL.create_material_expression(w, unreal.MaterialExpressionConstant3Vector, -400, -100)
    col.set_editor_property("constant", unreal.LinearColor(0.02, 0.07, 0.10, 1.0))
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = MEL.create_material_expression(w, unreal.MaterialExpressionConstant, -400, 50)
    rough.set_editor_property("r", 0.05)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    op = MEL.create_material_expression(w, unreal.MaterialExpressionConstant, -400, 150)
    op.set_editor_property("r", 0.82)
    MEL.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    errs = MEL.recompile_material(w)
    REP.check("water_material_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(w)
    return mi, w


def box(label, center, half, profile, mat, cube, hidden=False):
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*center), unreal.Rotator(0, 0, 0))
    a.set_actor_label(label)
    c = a.static_mesh_component
    c.set_static_mesh(cube)
    a.set_actor_scale3d(unreal.Vector(half[0] / 50.0, half[1] / 50.0, half[2] / 50.0))
    c.set_collision_profile_name(profile)
    if mat is not None:
        c.set_material(0, mat)
    if hidden:
        a.set_actor_hidden_in_game(True)
        setp(c, "visible", False)
        setp(c, "cast_shadow", False)
    return a


def geometry(grid, water):
    cube = unreal.load_asset(CUBE)
    n = 0
    W = WATER
    gz = -GROUND_THICK / 2.0
    # ground, top z 0, with the trench for the water strip cut out (5 boxes)
    H = GROUND_HALF
    box("Ground_W", ((-H + W["x0"]) / 2, 0, gz), ((W["x0"] + H) / 2, H, GROUND_THICK / 2), "RJ_World", grid, cube); n += 1
    box("Ground_E", ((W["x1"] + H) / 2, 0, gz), ((H - W["x1"]) / 2, H, GROUND_THICK / 2), "RJ_World", grid, cube); n += 1
    xm, xh = (W["x0"] + W["x1"]) / 2, (W["x1"] - W["x0"]) / 2
    box("Ground_N", (xm, (W["y1"] + H) / 2, gz), (xh, (H - W["y1"]) / 2, GROUND_THICK / 2), "RJ_World", grid, cube); n += 1
    box("Ground_S", (xm, (-H + W["y0"]) / 2, gz), (xh, (W["y0"] + H) / 2, GROUND_THICK / 2), "RJ_World", grid, cube); n += 1
    bed_top = W["surface"] - W["depth"]
    ym, yh = (W["y0"] + W["y1"]) / 2, (W["y1"] - W["y0"]) / 2
    box("WaterBed", (xm, ym, bed_top - GROUND_THICK / 2), (xh, yh, GROUND_THICK / 2), "RJ_World", grid, cube); n += 1
    # trench walls are the faces of the neighbouring ground boxes; water surface (10 cm slab, top at surface)
    box("WaterSurface", (xm, ym, W["surface"] - 5.0), (xh, yh, 5.0), "RJ_Water", water, cube); n += 1
    box("WadeVolume", (xm, ym, (W["surface"] + bed_top) / 2), (xh, yh, W["depth"] / 2), "RJ_WadeVolume", None, cube, hidden=True); n += 1
    # tower + parapet (0.3 m thick, 1.1 m high, on the roof edge)
    tx, ty, tz = TOWER_HALF
    box("Tower", (0, 0, tz), (tx, ty, tz), "RJ_World", grid, cube); n += 1
    ph, pt = 55.0, 15.0
    pz = ROOF_Z + ph
    box("Parapet_E", (tx - pt, 0, pz), (pt, ty, ph), "RJ_Parapet", grid, cube); n += 1
    box("Parapet_W", (-tx + pt, 0, pz), (pt, ty, ph), "RJ_Parapet", grid, cube); n += 1
    box("Parapet_N", (0, ty - pt, pz), (tx - 2 * pt, pt, ph), "RJ_Parapet", grid, cube); n += 1
    box("Parapet_S", (0, -ty + pt, pz), (tx - 2 * pt, pt, ph), "RJ_Parapet", grid, cube); n += 1
    # blocks: the placeholder's blocked-dash wall and block (bot scenarios), plus a few buildings and a 1 m step
    sx, sy, _ = STREET
    box("Wall_BlockedDash", (sx, sy + 20000.0, 1500.0), (200.0, 3000.0, 1500.0), "RJ_World", grid, cube); n += 1
    box("Block_Street", (sx + 60000.0, sy - 20000.0, 2000.0), (3000.0, 3000.0, 2000.0), "RJ_World", grid, cube); n += 1
    for i, (c, h) in enumerate([((30000.0, 25000.0, 3000.0), (2000.0, 2000.0, 3000.0)),
                                ((-30000.0, -30000.0, 4500.0), (2500.0, 1500.0, 4500.0)),
                                ((70000.0, -20000.0, 1500.0), (1500.0, 1500.0, 1500.0)),
                                ((-60000.0, 40000.0, 6000.0), (3000.0, 3000.0, 6000.0)),
                                ((110000.0, 30000.0, 2500.0), (4000.0, 2000.0, 2500.0))]):
        box(f"Building_{i}", c, h, "RJ_World", grid, cube); n += 1
    box("Step_1m", (20000.0, -6000.0, 50.0), (1000.0, 1000.0, 50.0), "RJ_World", grid, cube); n += 1
    return n


def sky():
    sun = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 50000), unreal.Rotator(roll=0.0, pitch=-59.3, yaw=-64.4))
    sun.set_actor_label("Sun")
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "atmosphere_sun_light", True, REP)
    setp(lc, "intensity", 10.0, REP)
    setp(lc, "light_color", unreal.Color(r=255, g=230, b=194, a=255), REP)   # (1.0, 0.90, 0.76)
    setp(lc, "light_source_angle", 0.55, REP)
    try:
        lc.set_lighting_channels(True, True, False)
    except Exception as ex:
        REP.log("sun lighting channels", ex)
    atm = EAS.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    atm.set_actor_label("SkyAtmosphere")
    sl = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000), unreal.Rotator(0, 0, 0))
    sl.set_actor_label("SkyLight")
    slc = sl.get_component_by_class(unreal.SkyLightComponent)
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(slc, "real_time_capture", True, REP)
    setp(slc, "intensity", 0.8, REP)
    cl = EAS.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    cl.set_actor_label("VolumetricCloud")
    cc = cl.get_component_by_class(unreal.VolumetricCloudComponent)
    setp(cc, "layer_bottom_altitude", 1.5, REP)   # km
    setp(cc, "layer_height", 1.75, REP)
    fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    fog.set_actor_label("HeightFog")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(fc, "start_distance", 8000.0, REP)
    setp(fc, "fog_density", 0.012, REP)
    setp(fc, "fog_height_falloff", 0.2, REP)
    setp(fc, "fog_inscattering_luminance", unreal.LinearColor(0.55, 0.62, 0.72, 1.0), REP)
    ppv = EAS.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    ppv.set_actor_label("PostProcess")
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    for k, v in (("white_temp", 6800.0), ("bloom_intensity", 0.3), ("vignette_intensity", 0.25), ("motion_blur_amount", 0.25)):
        setp(s, "override_" + k, True, REP)
        setp(s, k, v, REP)
    setp(s, "override_color_saturation", True, REP)
    setp(s, "color_saturation", unreal.Vector4(1.12, 1.12, 1.12, 1.0), REP)
    setp(s, "override_auto_exposure_method", True, REP)
    setp(s, "auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM, REP)
    setp(s, "override_dynamic_global_illumination_method", True, REP)
    setp(s, "dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.LUMEN, REP)
    setp(s, "override_reflection_method", True, REP)
    setp(s, "reflection_method", unreal.ReflectionMethod.LUMEN, REP)
    ppv.set_editor_property("settings", s)
    return 6


def player_start():
    ps = EAS.spawn_actor_from_class(unreal.PlayerStart, TOWER_ROOF_SPAWN, unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    ps.set_actor_label("PlayerStart_Roof")
    setp(ps, "player_start_tag", "Roof", REP)
    return ps


try:
    pms = physmats()
    grid, water = materials(pms)
    if EAL.does_asset_exist(MAP):
        ok = LES.load_level(MAP)
        REP.log("loaded existing map", ok)
        old = [a for a in EAS.get_all_level_actors() if a.get_class().get_name() not in ("WorldSettings", "Brush")]  # volumes are Brushes too
        EAS.destroy_actors(old)
        REP.log("removed actors", len(old))
    else:
        ok = LES.new_level(MAP, False)
        REP.log("new level", ok)
        if not ok:
            raise RuntimeError("new_level failed")
    n = geometry(grid, water)
    n += sky()
    player_start()
    world = unreal.EditorLevelLibrary.get_editor_world()
    ws = world.get_world_settings()
    setp(ws, "default_game_mode", unreal.RJGameMode.static_class(), REP)
    saved = LES.save_current_level()
    REP.log("saved", saved, "actors", n + 1)
    # read back
    acts = EAS.get_all_level_actors()
    REP.check("actor_count", len(acts))
    cls = {}
    for a in acts:
        k = a.get_class().get_name()
        cls[k] = cls.get(k, 0) + 1
    REP.check("actor_classes", cls)
    REP.check("game_mode", str(ws.get_editor_property("default_game_mode")))
    profs = {}
    for a in acts:
        if isinstance(a, unreal.StaticMeshActor):
            p = str(a.static_mesh_component.get_collision_profile_name())
            profs[p] = profs.get(p, 0) + 1
    REP.check("collision_profiles", profs)
    st = [a for a in acts if isinstance(a, unreal.PlayerStart)]
    REP.check("player_start", [[a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z,
                                a.get_actor_rotation().yaw] for a in st])
    REP.check("map_exists", EAL.does_asset_exist(MAP))
except Exception as ex:
    REP.err("top", ex)
REP.save()
