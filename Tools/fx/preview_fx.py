import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
# Robot Jet World fx: preview captures of every system (side project, rendering ON, never -nullrhi).
#   Tools/fx/run_fx_editor.sh preview Tools/fx/preview_fx.py
# Runs inside the headless editor loop (-ExecutePythonScript, -RenderOffscreen), NOT a commandlet: commandlet worlds
# have no FX system, so Niagara never activates there. The script is a generator stepped once per editor tick
# (slate post-tick callback); it quits the editor when done.
# Env: FX_ONLY = comma list (default all), FX_BIAS = manual exposure bias (default -2.0), FX_CALIB = 1 adds exposure
# calibration frames. Writes raw 640x360 frames to ~/RobotJetWorld_fx/Saved/FXPreview/, then compose_previews.py
# (outside the engine) builds the 1280 px sheets in Tools/fx/preview/.
# Scene: a 400 m WorldGrid floor (1 m grid), an 8 m reference pillar, sun 10 lux + sky atmosphere + real-time sky light,
# manual exposure. The camera looks along -Y from +Y, so local +X (travel / exhaust) points to screen right.
import json
import os
import time
import traceback

import unreal

OUT = f'{_RJ_HOME}/RobotJetWorld_fx/Saved/FXPreview'
os.makedirs(OUT, exist_ok=True)
REPORT = OUT + '/preview_report.json'
FX = '/Game/RobotJet/FX'
R = {'frames': {}, 'errors': {}}
BIAS = float(os.environ.get('FX_BIAS', '-2.0'))
# m2: FX_EXPO=auto (default) = the game's exposure: histogram auto exposure, bias +0.45 (RJCharacter::TickExposure at street
# level), ExtendDefaultLuminanceRange (both projects); the capture keeps its view state and captures every frame while a
# shot waits, so the exposure has converged on the shot itself. FX_EXPO=manual = the old fixed exposure (FX_BIAS).
EXPO = os.environ.get('FX_EXPO', 'auto')
GAME_BIAS = float(os.environ.get('FX_GAME_BIAS', '0.45'))
ONLY = [s for s in os.environ.get('FX_ONLY', '').split(',') if s]
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
V = unreal.Vector


def dump():
    with open(REPORT, 'w') as f:
        json.dump(R, f, indent=1, default=str)


def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0)):
    return EAS.spawn_actor_from_class(cls, V(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))


FLOOR_HLSL = r'''
float2 p = WP.xy / 100.0;                       // metres
float2 f1 = abs(frac(p + 0.5) - 0.5);           // 1 m grid
float2 f5 = abs(frac(p / 5.0 + 0.5) - 0.5) * 5.0;
float l1 = 1.0 - smoothstep(0.0, 0.025, min(f1.x, f1.y));
float l5 = 1.0 - smoothstep(0.0, 0.05, min(f5.x, f5.y));
return float3(0.26, 0.25, 0.23) * (1.0 - 0.35 * l1) * (1.0 - 0.5 * l5);
'''


def floor_material():
    """a world-aligned 1 m / 5 m grid on mid grey (preview only, /Game/FXPreview, never copied)"""
    M = unreal.MaterialEditingLibrary
    path = '/Game/FXPreview/M_PreviewFloor'
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_PreviewFloor', '/Game/FXPreview', unreal.Material, unreal.MaterialFactoryNew())
    wp = M.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -600, 0)
    c = M.create_material_expression(mat, unreal.MaterialExpressionCustom, -300, 0)
    c.set_editor_property('code', FLOOR_HLSL)
    c.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ci = unreal.CustomInput()
    ci.set_editor_property('input_name', 'WP')
    c.set_editor_property('inputs', [ci])
    M.connect_material_expressions(wp, '', c, 'WP')
    M.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
    rough = M.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 200)
    rough.set_editor_property('r', 0.9)
    M.connect_material_property(rough, '', unreal.MaterialProperty.MP_ROUGHNESS)
    M.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path, False)
    return mat


def setup_scene():
    for a in EAS.get_all_level_actors():
        EAS.destroy_actor(a)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    floor = spawn(unreal.StaticMeshActor, (0, 0, 0))
    floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Plane'))
    floor.static_mesh_component.set_material(0, floor_material())
    floor.set_actor_scale3d(V(5000, 5000, 1))
    pillar = spawn(unreal.StaticMeshActor, (-1400, -900, 0))
    pillar.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cylinder'))
    pillar.set_actor_scale3d(V(1.2, 1.2, 8.0))
    pillar.set_actor_location(V(-1400, -900, 400), False, False)
    noz = spawn(unreal.StaticMeshActor, (-60, 0, 300), (90, 0, 0))
    noz.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cylinder'))
    noz.set_actor_scale3d(V(0.9, 0.9, 1.2))
    noz.set_actor_location(V(-80, 0, 300), False, False)   # its back face at x = -20: the recessed disc shows
    noz.tags = ['FXNozzle']
    noz.set_actor_hidden_in_game(True)
    # P40: a jet proxy for the vapor cone (8.26 m fuselage along X, 7.71 m wing span), centred at JET_LOC, hidden until used
    fus = spawn(unreal.StaticMeshActor, JET_LOC, (90, 0, 0))
    fus.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cylinder'))
    fus.set_actor_scale3d(V(1.3, 1.3, 8.26))
    fus.set_actor_location(V(*JET_LOC), False, False)
    wing = spawn(unreal.StaticMeshActor, JET_LOC)
    wing.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'))
    wing.set_actor_scale3d(V(2.6, 7.71, 0.14))
    wing.set_actor_location(V(JET_LOC[0] - 120, JET_LOC[1], JET_LOC[2]), False, False)
    for a in (fus, wing):
        a.tags = ['FXJet']
        a.set_actor_hidden_in_game(True)
    dec = spawn(unreal.DecalActor, (0, 0, 0), (-90, 0, 0))
    dec.decal.set_decal_material(unreal.load_asset(FX + '/Materials/M_Crack'))
    dec.decal.set_editor_property('decal_size', V(120, 460, 460))
    dec.tags = ['FXCrack']
    dec.set_actor_hidden_in_game(True)
    # P44 blaster scorch: a DecalComponent as C++ spawns it (size (40, 130, 130) cm, projecting into the surface)
    sc = spawn(unreal.DecalActor, (0, 0, 0), (-90, 0, 0))
    sc.decal.set_decal_material(unreal.load_asset(FX + '/Materials/M_ScorchDecal'))
    sc.decal.set_editor_property('decal_size', V(40, 130, 130))
    sc.tags = ['FXScorch']
    sc.set_actor_hidden_in_game(True)
    sun = spawn(unreal.DirectionalLight, (8000, 8000, 1000), (-42, -55, 0))   # light from the camera side
    sun.light_component.set_intensity(10.0)
    spawn(unreal.SkyAtmosphere, (8000, 8000, 0))
    sky = spawn(unreal.SkyLight, (8000, 8000, 500))
    try:
        sky.light_component.set_editor_property('real_time_capture', True)
    except Exception:  # noqa: BLE001
        pass
    sky.light_component.set_intensity(1.0)
    return world


def make_capture(world):
    rt = unreal.RenderingLibrary.create_render_target2d(world, 640, 360, unreal.TextureRenderTargetFormat.RTF_RGBA8, unreal.LinearColor(0, 0, 0, 1), False)
    cap = spawn(unreal.SceneCapture2D, (0, 1500, 300))
    cap.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)   # it is moved inside the Simulate world
    c = cap.capture_component2d
    c.set_editor_property('texture_target', rt)
    c.set_editor_property('capture_source', unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    c.set_editor_property('capture_every_frame', False)
    c.set_editor_property('capture_on_movement', False)
    c.set_editor_property('fov_angle', 55.0)
    pp = c.get_editor_property('post_process_settings')
    if EXPO == 'auto':
        ex = [('override_auto_exposure_method', True), ('auto_exposure_method', unreal.AutoExposureMethod.AEM_HISTOGRAM),
              ('override_auto_exposure_bias', True), ('auto_exposure_bias', GAME_BIAS),
              ('override_auto_exposure_speed_up', True), ('auto_exposure_speed_up', 40.0),
              ('override_auto_exposure_speed_down', True), ('auto_exposure_speed_down', 40.0)]
        try:
            c.set_editor_property('always_persist_rendering_state', True)   # eye adaptation history between captures
        except Exception as e:  # noqa: BLE001
            R['errors']['persist'] = repr(e)
    else:
        ex = [('override_auto_exposure_method', True), ('auto_exposure_method', unreal.AutoExposureMethod.AEM_MANUAL),
              ('override_auto_exposure_bias', True), ('auto_exposure_bias', BIAS),
              ('override_auto_exposure_apply_physical_camera_exposure', True), ('auto_exposure_apply_physical_camera_exposure', False)]
    R['exposure'] = EXPO
    for k, v in ex + [('override_motion_blur_amount', True), ('motion_blur_amount', 0.0)]:
        try:
            pp.set_editor_property(k, v)
        except Exception as e:  # noqa: BLE001
            R['errors']['pp_' + k] = repr(e)
    c.set_editor_property('post_process_settings', pp)
    c.set_editor_property('post_process_blend_weight', 1.0)
    flags = []
    for nm in ('EyeAdaptation', 'Bloom'):
        fs = unreal.EngineShowFlagsSetting()
        fs.set_editor_property('show_flag_name', nm)
        fs.set_editor_property('enabled', True)
        flags.append(fs)
    try:
        c.set_editor_property('show_flag_settings', flags)
    except Exception as e:  # noqa: BLE001
        R['errors']['showflags'] = repr(e)
    return cap, rt


def pose(cap, cam, target):
    c = cap.capture_component2d
    rot = unreal.MathLibrary.find_look_at_rotation(V(*cam), V(*target))
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_world_location_and_rotation(V(*cam), rot, False, False)


def shoot(world, cap, rt, cam, target, name):
    c = cap.capture_component2d
    pose(cap, cam, target)
    c.capture_scene()
    c.capture_scene()   # second pass: sky light / atmosphere luts settle
    unreal.RenderingLibrary.export_render_target(world, rt, OUT, name + '.png')
    loc = c.get_world_location()
    R['frames'].setdefault(name.split('__')[0], []).append([name, [round(loc.x), round(loc.y), round(loc.z)]])


# P40: the vapor cone's jet (proxy) flies along +X at 9 m
JET_LOC = (0, 0, 900)
# system: actor (loc, rot), user params, camera (loc, target), capture times (s after activation)
GROUND_CAM = ((300, 1900, 520), (300, 0, 150))
# m2: backlit = the camera looks toward the sun (sun travel (0.43, -0.61, -0.67): the camera sits on the far side)
BACK_CAM = ((1380, -1560, 520), (300, 0, 150))
LAND_CAM = ((300, 3200, 900), (300, 0, 200))
LAND_BACK = ((2120, -2620, 900), (300, 0, 200))
# the game's follow camera behind the landing robot (travel +X): ~7.5 m back, 4.2 m up, inside the dust ring
INSIDE_CAM = ((-750, 0, 420), (150, 0, 280))
CONFIG = {
    # absorbs the session's first exported capture, which never shows the Niagara proxies (cause not found; the
    # same shot repeated later renders); compose_previews.py skips zz_ sheets
    'zz_Warm': dict(path=FX + '/NS_Afterburner', loc=(0, 0, 300), shots=[(0.5, (150, 650, 380), (140, 0, 300), {})] * 2),
    # P40: Level 1 (normal flight, unchanged) and the afterburner stage (Level 2.5 / 3) framed wide for the 7 m plume
    'NS_Afterburner': dict(loc=(0, 0, 300), rot=(0, 0, 0), params={'Level': 1.0, 'Throttle': 1.0}, nozzle=True,
                           shots=[(0.5, (150, 650, 380), (140, 0, 300), {'Level': 1.0}),
                                  (0.5, (330, 1150, 430), (330, 0, 300), {'Level': 1.0}),
                                  (0.5, (330, 1150, 430), (330, 0, 300), {'Level': 2.5}),
                                  (0.5, (330, 1150, 430), (330, 0, 300), {'Level': 3.0}),
                                  (0.5, (1500, 650, 520), (250, 0, 300), {'Level': 2.5}),
                                  (0.5, (1300, 40, 330), (0, 0, 300), {'Level': 2.5})]),
    # P40 vapor cone around the jet proxy (+X = flight): side, the game's drone camera behind-above, front 3/4
    'NS_VaporCone': dict(loc=JET_LOC, jet=True,
                         shots=[(0.08, (-200, 2300, 1100), (-50, 0, 900), {}),
                                (0.25, (-200, 2300, 1100), (-50, 0, 900), {}),
                                (0.45, (-200, 2300, 1100), (-50, 0, 900), {}),
                                (0.62, (-200, 2300, 1100), (-50, 0, 900), {}),
                                (0.15, (-2400, 500, 1500), (0, 0, 900), {}),
                                (0.30, (1900, 1500, 1200), (-100, 0, 900), {})]),
    'NS_FootDust': dict(shots=[(0.4, GROUND_CAM[0], GROUND_CAM[1], {'Scale': 1.0}), (0.9, GROUND_CAM[0], GROUND_CAM[1], {'Scale': 1.6}),
                               (0.4, BACK_CAM[0], BACK_CAM[1], {'Scale': 1.0}), (0.9, BACK_CAM[0], BACK_CAM[1], {'Scale': 1.6})]),
    'NS_FootGrass': dict(shots=[(0.3, GROUND_CAM[0], GROUND_CAM[1], {'Scale': 1.0}), (0.8, GROUND_CAM[0], GROUND_CAM[1], {'Scale': 1.6}),
                                (0.3, BACK_CAM[0], BACK_CAM[1], {'Scale': 1.0}), (0.8, BACK_CAM[0], BACK_CAM[1], {'Scale': 1.6})]),
    'NS_SnowPuff': dict(shots=[(0.4, GROUND_CAM[0], GROUND_CAM[1], {}), (0.9, GROUND_CAM[0], GROUND_CAM[1], {}),
                               (0.4, BACK_CAM[0], BACK_CAM[1], {}), (0.9, BACK_CAM[0], BACK_CAM[1], {})]),
    'NS_Splash': dict(shots=[(t, GROUND_CAM[0], GROUND_CAM[1], {}) for t in (0.15, 0.45, 0.9, 1.6)]),
    'NS_Wake': dict(loc=(-1200, 0, 0), move=(700, 0, 0), shots=[(t, (0, 2600, 900), (0, 0, 0), {}) for t in (0.5, 1.5, 2.5, 3.5)]),
    # Scale 3 = what the game passes at a 25-40 m/s landing (clamp(vz / 800, 0.5, 3))
    'NS_LandDust': dict(params={'Scale': 3.0}, shots=[(0.3, LAND_CAM[0], LAND_CAM[1], {}), (1.2, LAND_CAM[0], LAND_CAM[1], {}),
                                                      (0.3, LAND_BACK[0], LAND_BACK[1], {}), (1.2, LAND_BACK[0], LAND_BACK[1], {})]),
    'NS_LandDust_Cam': dict(path=FX + '/NS_LandDust', with_=[FX + '/NS_Debris'], params={'Scale': 3.0},
                            shots=[(t, INSIDE_CAM[0], INSIDE_CAM[1], {}) for t in (0.3, 0.6, 1.0, 1.6)]),
    'NS_Debris': dict(params={'Scale': 3.0}, shots=[(0.5, (500, 1500, 380), (500, 0, 60), {}), (1.5, (500, 1500, 380), (500, 0, 60), {}),
                                                    (0.5, (1300, -1300, 380), (500, 0, 60), {}), (1.5, (1300, -1300, 380), (500, 0, 60), {})]),
    'NS_Sparks': dict(params={'Rate': 600.0}, shots=[(t, (180, 650, 160), (180, 0, 90), {}) for t in (0.1, 0.25, 0.5, 0.8)]),
    'NS_ScrapeSparks': dict(loc=(-600, 0, 0), move=(600, 0, 0), shots=[(t, (0, 1300, 300), (0, 0, 50), {}) for t in (0.2, 0.6, 1.2, 2.0)]),
    'NS_JetWash': dict(rot=(0, 0, 0), shots=[(1.0, (-300, 2600, 800), (-500, 0, 100), {'Strength': 1.0, 'bWater': False}),
                                              (2.5, (900, -2300, 800), (-500, 0, 100), {'Strength': 1.0, 'bWater': False}),
                                              (2.5, (-300, 2600, 800), (-500, 0, 100), {'Strength': 0.35, 'bWater': False}),
                                              (2.5, (-300, 2600, 800), (-500, 0, 100), {'Strength': 1.0, 'bWater': True})]),
    'NS_WindLines': dict(loc=(0, 0, 3000), params={'Speed': 160.0},
                         shots=[(1.0, (-1500, 150, 3150), (2000, 0, 3000), {'Speed': 160.0}),
                                (1.0, (-1500, 150, 3150), (2000, 0, 3000), {'Speed': 230.0})]),
}

# P44 (SPEC_V3_P44 11.4). Bolts / tracers: one frame (1/30 s) and two frames after the shot at the real speed, then slowed
# 10x to show the streak; impacts on a wall seen 3/4 (+X = the normal, yaw 60: toward the camera side) and on the ground
# (pitch 90: +X up) per Surface; the explosion on the ground and in the air; trails on moving owners.
WALL3 = ((300, 800, 420), (0, 0, 300))
GND_I = ((300, 900, 350), (0, 0, 80))
CONFIG.update({
    'NS_BlasterBolt': dict(loc=(-3000, 0, 300), params={'Distance': 6000.0},
                           shots=[(1 / 30, (0, 2600, 420), (0, 0, 300), {'Speed': 60000.0}),
                                  (2 / 30, (0, 2600, 420), (0, 0, 300), {'Speed': 60000.0}),
                                  (0.3, (-750, 1400, 400), (-750, 0, 300), {'Speed': 6000.0}),
                                  (0.3, (300, 450, 360), (-750, 0, 300), {'Speed': 6000.0})]),
    'NS_Tracer_Jet': dict(loc=(-6000, 0, 300), params={'Distance': 12000.0},
                          shots=[(1 / 30, (0, 3600, 500), (0, 0, 300), {'Speed': 120000.0}),
                                 (2 / 30, (0, 3600, 500), (0, 0, 300), {'Speed': 120000.0}),
                                 (0.3, (-1650, 1600, 400), (-1650, 0, 300), {'Speed': 12000.0}),
                                 (0.3, (-700, 500, 360), (-1650, 0, 300), {'Speed': 12000.0})]),
    'NS_BlasterMuzzle': dict(loc=(0, 0, 300), shots=[(t, (150, 600, 360), (100, 0, 300), {}) for t in (1 / 30, 2 / 30, 0.1)] +
                             [(1 / 30, (700, 250, 340), (100, 0, 300), {})]),
    'NS_JetMuzzle': dict(loc=(0, 0, 300), params={'Fire': 1.0},
                         shots=[(0.3, (150, 700, 380), (150, 0, 300), {'Fire': 1.0}), (0.5, (150, 700, 380), (150, 0, 300), {'Fire': 1.0}),
                                (0.5, (900, 300, 360), (100, 0, 300), {'Fire': 1.0}), (0.5, (150, 700, 380), (150, 0, 300), {'Fire': 0.0})]),
    'NS_BlasterImpact': dict(loc=(0, 0, 300), rot=(0, 60, 0), params={'Surface': 0.0},
                             shots=[(t, WALL3[0], WALL3[1], {}) for t in (1 / 30, 0.15, 0.4, 1.0)]),
    'NS_BlasterImpact_Ground': dict(path=FX + '/NS_BlasterImpact', rot=(90, 0, 0),
                                    shots=[(0.15, GND_I[0], GND_I[1], {'Surface': 0.0}), (0.15, GND_I[0], GND_I[1], {'Surface': 1.0}),
                                           (0.6, GND_I[0], GND_I[1], {'Surface': 1.0}), (0.3, GND_I[0], GND_I[1], {'Surface': 2.0})]),
    'NS_GunImpact': dict(loc=(0, 0, 300), rot=(0, 60, 0), params={'Surface': 0.0},
                         shots=[(t, (200, 520, 360), (0, 0, 300), {}) for t in (1 / 30, 0.1, 0.3, 0.7)]),
    'NS_GunImpact_Ground': dict(path=FX + '/NS_GunImpact', rot=(90, 0, 0),
                                shots=[(0.1, (200, 600, 300), (0, 0, 80), {'Surface': 0.0}), (0.2, (200, 600, 300), (0, 0, 80), {'Surface': 1.0}),
                                       (0.5, (200, 600, 300), (0, 0, 80), {'Surface': 1.0}), (0.3, (200, 600, 300), (0, 0, 80), {'Surface': 2.0})]),
    'NS_PunchImpact': dict(loc=(0, 0, 500), shots=[(1 / 30, (0, 900, 520), (100, 0, 500), {}), (0.1, (0, 900, 520), (100, 0, 500), {}),
                                                   (0.1, (0, 900, 520), (100, 0, 500), {'Scale': 1.6}),
                                                   (0.1, (700, 500, 560), (0, 0, 500), {'Scale': 1.6}),
                                                   (0.25, (0, 900, 520), (100, 0, 500), {'Scale': 1.6}), (0.6, (0, 900, 520), (100, 0, 500), {})]),
    'NS_CrashImpact': dict(loc=(0, 0, 1500), rot=(0, 60, 0),
                           shots=[(t, (-1200, 3800, 1800), (0, 0, 1300), {'Glass': g}) for t, g in
                                  ((0.07, 0.0), (0.4, 0.0), (1.2, 0.0), (2.5, 0.0), (0.4, 1.0), (1.2, 1.0))]),
    'NS_Explosion_Big': dict(loc=(0, 0, 0), params={'Ground': 1.0},
                             shots=[(t, (0, 7000, 1800), (0, 0, 1200), {}) for t in (0.1, 0.4, 1.2, 2.5, 5.0, 9.0)]),
    'NS_Explosion_Big_Air': dict(path=FX + '/NS_Explosion_Big', loc=(0, 0, 4000), params={'Ground': 0.0, 'Velocity': (8000.0, 0.0, 0.0)},
                                 shots=[(t, (0, 8000, 3600), (0, 0, 3600), {}) for t in (0.4, 1.5, 3.0, 6.0)]),
    'NS_DamageSmoke': dict(loc=(-2500, 0, 800), move=(2000, 0, 0),
                           shots=[(1.5, (0, 3500, 1200), (-500, 0, 800), {'Intensity': 1.0}), (2.5, (0, 3500, 1200), (0, 0, 800), {'Intensity': 1.0}),
                                  (2.5, (0, 3500, 1200), (0, 0, 800), {'Intensity': 0.4})]),
    'NS_DamageSmoke_Fast': dict(path=FX + '/NS_DamageSmoke', loc=(-25000, 0, 1500), move=(20000, 0, 0),
                                shots=[(1.25, (-1500, 6000, 1900), (-1500, 0, 1500), {'Intensity': 1.0}),
                                       (1.25, (600, 900, 1650), (-400, 0, 1500), {'Intensity': 1.0})]),
    'NS_MissileTrail': dict(loc=(-22500, 0, 1500), move=(45000, 0, 0),
                            shots=[(0.5, (-1000, 4000, 1800), (-1000, 0, 1500), {}), (1.0, (-1000, 4000, 1800), (-1000, 0, 1500), {}),
                                   (0.5, (200, 800, 1580), (-200, 0, 1500), {})]),
    'NS_OverheatVent': dict(loc=(0, 0, 300), shots=[(t, (100, 600, 380), (-50, 0, 320), {}) for t in (0.2, 0.6, 1.2, 2.0)]),
})


def set_params(comp, params):
    for k, v in params.items():
        if isinstance(v, bool):
            comp.set_variable_bool(k, v)
        elif isinstance(v, (tuple, list)) and len(v) == 4:
            comp.set_variable_linear_color(k, unreal.LinearColor(*v))
        elif isinstance(v, (tuple, list)):
            comp.set_variable_vec3(k, V(*v))
        else:
            comp.set_variable_float(k, float(v))


def tagged(gw, tag):
    """props are spawned hidden in the editor world before Simulate starts (Python cannot spawn into the game
    world); each preview unhides its own in the simulate world copy"""
    return list(unreal.GameplayStatics.get_all_actors_with_tag(gw, tag))


def preview(gw, cap, rt, sysn, cfg):
    """spawn the system the way the game does (NiagaraFunctionLibrary.spawn_system_at_location) into the simulating
    world, let the world tick it for t seconds (fixed 1/30 s steps), capture"""
    sysa = unreal.load_asset(cfg['path'] if 'path' in cfg else FX + '/' + sysn)
    if sysa is None:
        R['errors'][sysn] = 'missing asset'
        return
    extras = []
    if cfg.get('nozzle'):   # a dark nozzle can (radius ~R) so the plume has its context
        extras = tagged(gw, 'FXNozzle')
        for e in extras:
            e.set_actor_hidden_in_game(False)
    if cfg.get('jet'):      # the jet proxy for the vapor cone
        extras = extras + tagged(gw, 'FXJet')
        for e in extras:
            e.set_actor_hidden_in_game(False)
    loc = V(*cfg.get('loc', (0, 0, 0)))
    r = cfg.get('rot', (0, 0, 0))
    rot = unreal.Rotator(roll=r[2], pitch=r[0], yaw=r[1])
    # the first shot of a system is repeated: its first capture is a warm-up (it came out empty for the afterburner)
    for i, (t, cam, tgt, p) in enumerate([cfg['shots'][0]] + list(cfg['shots'])):
        i -= 1
        if i < 0:
            t = max(t, 2.5)      # Niagara delays rendering a new system until its PSOs are precached
        comp = unreal.NiagaraFunctionLibrary.spawn_system_at_location(cap, sysa, loc, rot, V(1, 1, 1), False, False,
                                                                     unreal.NCPoolMethod.NONE, False)
        set_params(comp, dict(cfg.get('params', {}), **p))
        comp.activate(True)
        mates = []
        for wp in cfg.get('with_', []):     # companion systems spawned with it (landing: dust + debris)
            mc = unreal.NiagaraFunctionLibrary.spawn_system_at_location(cap, unreal.load_asset(wp), loc, rot, V(1, 1, 1), False, False,
                                                                       unreal.NCPoolMethod.NONE, False)
            set_params(mc, dict(cfg.get('params', {}), **p))
            mc.activate(True)
            mates.append(mc)
        if i >= 0:
            pose(cap, cam, tgt)
        act = -1
        for k in range(300):          # activation waits for the system's compile / readiness
            if comp.is_active():
                act = k
                break
            comp.activate(True)
            yield
        st = [act]
        w0 = unreal.GameplayStatics.get_time_seconds(gw)
        mv = cfg.get('move')
        for k in range(int(t * 30 * 3) + 30):
            el = unreal.GameplayStatics.get_time_seconds(gw) - w0
            if mv:     # a moving owner (wake, scrape): the world-space trail shows
                comp.set_world_location(V(loc.x + mv[0] * el, loc.y + mv[1] * el, loc.z + mv[2] * el), False, False)
            if el >= t - 1e-3:
                break
            if EXPO == 'auto' and i >= 0:
                cap.capture_component2d.capture_scene()   # eye adaptation converges on this very shot
            yield
        st += [round(unreal.GameplayStatics.get_time_seconds(gw) - w0, 3), comp.is_active()]
        if os.environ.get('FX_DIAG'):
            unreal.SystemLibrary.execute_console_command(gw, 'fx.Niagara.DumpComponents')
            unreal.SystemLibrary.execute_console_command(gw, 'fx.DumpParticleData 1')
            yield
            unreal.SystemLibrary.execute_console_command(gw, 'fx.DumpParticleData 0')
        if i >= 0:
            shoot(gw, cap, rt, cam, tgt, '%s__%d_t%.2f' % (sysn, i, t))
            R.setdefault('active', {})['%s_%d' % (sysn, i)] = st
        else:
            cap.capture_component2d.capture_scene()
        for c in [comp] + mates:
            c.deactivate()
            c.destroy_component(c)
        yield
    for e in extras:
        e.set_actor_hidden_in_game(True)


def crack(world, cap, rt):
    for _ in range(int(os.environ.get('FX_CRACK_WAIT', '0'))):
        yield
    ds = tagged(world, 'FXCrack')
    for d in ds:
        d.set_actor_hidden_in_game(False)
    for k, (cam, nm) in enumerate((((0, 900, 1100), 'M_Crack__0_top'), ((400, 1600, 350), 'M_Crack__1_low'))):
        pose(cap, cam, (0, 0, 0))
        for _ in range(20 if EXPO == 'auto' else 0):
            cap.capture_component2d.capture_scene()
            yield
        shoot(world, cap, rt, cam, (0, 0, 0), nm)
    for d in ds:
        d.set_actor_hidden_in_game(True)


def scorch(world, cap, rt):
    ds = tagged(world, 'FXScorch')
    for d in ds:
        d.set_actor_hidden_in_game(False)
    for cam, nm in (((0, 260, 420), 'M_ScorchDecal__0_top'), ((160, 420, 120), 'M_ScorchDecal__1_low')):
        pose(cap, cam, (0, 0, 0))
        for _ in range(20 if EXPO == 'auto' else 0):
            cap.capture_component2d.capture_scene()
            yield
        shoot(world, cap, rt, cam, (0, 0, 0), nm)
    for d in ds:
        d.set_actor_hidden_in_game(True)


def run():
    t0 = time.time()
    try:
        for _ in range(30):      # let the editor finish starting
            yield
        for cmd in ('fx.Niagara.ForceWaitForCompilationOnActivate 1', 'r.PSOPrecaching 0', 'r.AllowOcclusionQueries 0'):
            unreal.SystemLibrary.execute_console_command(None, cmd)
        world = setup_scene()
        cap, rt = make_capture(world)
        for a in unreal.EditorAssetLibrary.list_assets(FX, True, False):
            unreal.load_asset(a)        # textures / meshes / materials start building now (async in the editor)
        for _ in range(120):
            yield
        les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
        les.editor_play_simulate()
        gw = None
        for _ in range(600):
            yield
            gw = ues.get_game_world()
            if gw:
                break
        if not gw:
            raise RuntimeError('simulate did not start')
        for _ in range(15):
            yield
        cap = unreal.GameplayStatics.get_all_actors_of_class(gw, unreal.SceneCapture2D)[0]
        # the Simulate world duplicated the render target too: give its capture a target of its own and export that
        rt = unreal.RenderingLibrary.create_render_target2d(gw, 640, 360, unreal.TextureRenderTargetFormat.RTF_RGBA8, unreal.LinearColor(0, 0, 0, 1), False)
        cap.capture_component2d.set_editor_property('texture_target', rt)
        world = gw
        R['game_world'] = gw.get_name()
        # global warm-up: the very first system spawned in a session never rendered in its first capture; spawn every
        # system once, far from the set, and let them run before any shot
        warm = []
        for a in unreal.EditorAssetLibrary.list_assets(FX, False, False):
            o = unreal.load_asset(a)
            if isinstance(o, unreal.NiagaraSystem):
                warm.append(unreal.NiagaraFunctionLibrary.spawn_system_at_location(cap, o, V(30000, 30000, 300), unreal.Rotator(), V(1, 1, 1), False, True, unreal.NCPoolMethod.NONE, False))
        for _ in range(75):
            yield
        # the first set_mobility + capture in the Simulate world drops the Niagara proxies from that capture: do it here
        cap.capture_component2d.set_mobility(unreal.ComponentMobility.MOVABLE)
        cap.capture_component2d.set_world_location_and_rotation(V(30000, 29000, 500), unreal.MathLibrary.find_look_at_rotation(V(30000, 29000, 500), V(30000, 30000, 300)), False, False)
        for _ in range(3):
            cap.capture_component2d.capture_scene()
            yield
        for w in warm:
            w.deactivate()
            w.destroy_component(w)
        yield
        if os.environ.get('FX_CALIB'):
            for b in (-4.0, -2.0, 0.0, 2.0):
                pp = cap.capture_component2d.get_editor_property('post_process_settings')
                pp.set_editor_property('auto_exposure_bias', b)
                cap.capture_component2d.set_editor_property('post_process_settings', pp)
                shoot(world, cap, rt, GROUND_CAM[0], GROUND_CAM[1], 'calib__b%+.0f' % b)
                yield
            pp.set_editor_property('auto_exposure_bias', BIAS)
            cap.capture_component2d.set_editor_property('post_process_settings', pp)
        for sysn, cfg in CONFIG.items():
            if ONLY and sysn not in ONLY:
                continue
            try:
                yield from preview(world, cap, rt, sysn, cfg)
            except Exception as e:  # noqa: BLE001
                R['errors'][sysn] = repr(e)[:1500] + traceback.format_exc()[-1500:]
            dump()
        if not ONLY or 'M_ScorchDecal' in ONLY:
            try:
                yield from scorch(world, cap, rt)
            except Exception as e:  # noqa: BLE001
                R['errors']['M_ScorchDecal'] = repr(e)[:1500] + traceback.format_exc()[-1500:]
        if not ONLY or 'M_Crack' in ONLY:
            try:
                yield from crack(world, cap, rt)
            except Exception as e:  # noqa: BLE001
                R['errors']['M_Crack'] = repr(e)[:1500] + traceback.format_exc()[-1500:]
    except Exception as e:  # noqa: BLE001
        R['errors']['fatal'] = repr(e)[:1500] + traceback.format_exc()[-2000:]
    try:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
    except Exception:  # noqa: BLE001
        pass
    for _ in range(10):
        yield
    R['sec'] = round(time.time() - t0, 1)
    R['done'] = True
    dump()
    unreal.log('FXB| PREVIEW_DONE')


GEN = run()
STATE = {'handle': None}


def _tick(dt):
    try:
        next(GEN)
    except StopIteration:
        unreal.unregister_slate_post_tick_callback(STATE['handle'])
        unreal.EditorPythonScripting.set_keep_python_script_alive(False)   # the executer then exits the editor


unreal.EditorPythonScripting.set_keep_python_script_alive(True)   # else -ExecutePythonScript quits after this file
STATE['handle'] = unreal.register_slate_post_tick_callback(_tick)
