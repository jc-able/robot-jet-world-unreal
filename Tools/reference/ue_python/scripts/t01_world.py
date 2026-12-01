import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t01: World Partition map + sky/lighting + landscape (heightmap, material, layers, proxies) + HISM bulk + save
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())
import glob
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LAND = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MAP = '/Game/Probe/Maps/L_OpenWorld'
MATDIR = '/Game/Probe/Materials'
HM = W + '/data/hm1009'
S = {}

@step('new_wp_level')
def _():
    ok = LES.new_level(MAP, True)          # True = partitioned (World Partition) world
    world = UES.get_editor_world()
    info = {'new_level_returned': ok, 'world': world.get_path_name()}
    try:
        info['editor_world_bounds'] = str(unreal.WorldPartitionBlueprintLibrary.get_editor_world_bounds())
    except Exception as e:
        info['editor_world_bounds_err'] = repr(e)
    ws = world.get_world_settings()
    for prop in ['world_partition', 'enable_world_partition']:
        try:
            v = ws.get_editor_property(prop); info['ws.' + prop] = str(v)
        except Exception as e:
            info['ws.' + prop + '_err'] = repr(e)[:200]
    S['world'] = world
    return info

@step('wp_runtime_hash')
def _():
    ws = S['world'].get_world_settings()
    wp = ws.get_editor_property('world_partition')
    out = {'wp_class': wp.get_class().get_name()}
    try:
        out['runtime_hash_py'] = str(wp.get_editor_property('runtime_hash'))
    except Exception as e:
        out['runtime_hash_py_err'] = repr(e)[:200]
    TL = unreal.ToolsetLibrary
    try:
        out['wp_prop_names'] = [str(x) for x in TL.list_object_property_names(wp)][:80]
    except Exception as e:
        out['wp_prop_names_err'] = repr(e)[:300]
    try:
        out['wp_runtime_hash_json'] = TL.get_object_properties(wp, ['RuntimeHash', 'bEnableStreaming'])[:3000]
    except Exception as e:
        out['wp_runtime_hash_json_err'] = repr(e)[:300]
    return out

def spawn(cls, loc=(0, 0, 0), rot=None, label=None):
    a = EAS.spawn_actor_from_class(cls, unreal.Vector(*loc), rot or unreal.Rotator(roll=0, pitch=0, yaw=0))
    if label:
        a.set_actor_label(label)
    return a

def not_spatial(a):
    # always-loaded actors in a World Partition map
    for name in ['is_spatially_loaded', 'spatially_loaded']:
        try:
            a.set_editor_property(name, False)
            return name
        except Exception:
            pass
    return None

@step('sky_and_lights')
def _():
    out = {}
    sun = spawn(unreal.DirectionalLight, (0, 0, 2000), unreal.Rotator(roll=0, pitch=-35, yaw=40), 'Sun')
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property('atmosphere_sun_light', True)
    lc.set_editor_property('intensity', 10.0)            # lux
    lc.set_editor_property('light_source_angle', 0.5)
    out['sun_rot'] = str(sun.get_actor_rotation())
    sky = spawn(unreal.SkyAtmosphere, (0, 0, 0), None, 'SkyAtmosphere')
    cloud = spawn(unreal.VolumetricCloud, (0, 0, 0), None, 'VolumetricCloud')
    sl = spawn(unreal.SkyLight, (0, 0, 500), None, 'SkyLight')
    slc = sl.get_component_by_class(unreal.SkyLightComponent)
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property('real_time_capture', True)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0), None, 'HeightFog')
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property('fog_density', 0.01)
    fc.set_editor_property('enable_volumetric_fog', True)
    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0), None, 'GlobalPPV')
    ppv.set_editor_property('unbound', True)
    s = ppv.get_editor_property('settings')
    s.set_editor_property('override_auto_exposure_bias', True)
    s.set_editor_property('auto_exposure_bias', 0.5)
    s.set_editor_property('override_dynamic_global_illumination_method', True)
    s.set_editor_property('dynamic_global_illumination_method', unreal.DynamicGlobalIlluminationMethod.LUMEN)
    s.set_editor_property('override_reflection_method', True)
    s.set_editor_property('reflection_method', unreal.ReflectionMethod.LUMEN)
    ppv.set_editor_property('settings', s)
    out['spatial_prop'] = [not_spatial(a) for a in [sun, sky, cloud, sl, fog, ppv]]
    out['ppv_unbound'] = ppv.get_editor_property('unbound')
    out['ppv_bias'] = ppv.get_editor_property('settings').get_editor_property('auto_exposure_bias')
    out['sun_atmos'] = lc.get_editor_property('atmosphere_sun_light')
    S['lights'] = [sun, sky, cloud, sl, fog, ppv]
    return out

def new_material(name):
    p = MATDIR + '/' + name
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
    return AT.create_asset(name, MATDIR, unreal.Material, unreal.MaterialFactoryNew())

@step('landscape_material_layers')
def _():
    m = new_material('M_Landscape_Layers')
    lb = MEL.create_material_expression(m, unreal.MaterialExpressionLandscapeLayerBlend, -400, 0)
    layers = []
    for nm in ['Grass', 'Rock']:
        li = unreal.LayerBlendInput()
        li.set_editor_property('layer_name', nm)
        li.set_editor_property('blend_type', unreal.LandscapeLayerBlendType.LB_WEIGHT_BLEND)
        li.set_editor_property('preview_weight', 1.0 if nm == 'Grass' else 0.0)
        layers.append(li)
    lb.set_editor_property('layers', layers)
    cols = {'Grass': (0.08, 0.2, 0.05), 'Rock': (0.25, 0.22, 0.2)}
    y = -200
    for nm, c in cols.items():
        k = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -800, y)
        k.set_editor_property('constant', unreal.LinearColor(c[0], c[1], c[2], 1.0))
        ok = MEL.connect_material_expressions(k, '', lb, 'Layer ' + nm)
        S['conn_' + nm] = ok
        y += 200
    MEL.connect_material_property(lb, '', unreal.MaterialProperty.MP_BASE_COLOR)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 300)
    r.set_editor_property('r', 0.9)
    MEL.connect_material_property(r, '', unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    S['mat_layers'] = m
    return {'connect': [S.get('conn_Grass'), S.get('conn_Rock')],
            'layers_from_material': [str(x) for x in LAND.retrieve_target_layer_names_from_material(m)],
            'num_expressions': MEL.get_num_material_expressions(m)}

@step('landscape_material_auto')
def _():
    # slope-based auto material: no paint layers needed
    m = new_material('M_Landscape_Auto')
    n = MEL.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -1000, 200)
    mask = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -800, 200)
    for ch, v in zip('rgba', (False, False, True, False)):
        mask.set_editor_property(ch, v)
    MEL.connect_material_expressions(n, '', mask, '')
    om = MEL.create_material_expression(m, unreal.MaterialExpressionOneMinus, -650, 200)
    MEL.connect_material_expressions(mask, '', om, '')
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -500, 200)
    mul.set_editor_property('const_b', 5.0)
    MEL.connect_material_expressions(om, '', mul, 'A')
    sat = MEL.create_material_expression(m, unreal.MaterialExpressionSaturate, -350, 200)
    MEL.connect_material_expressions(mul, '', sat, '')
    g = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, -100)
    g.set_editor_property('constant', unreal.LinearColor(0.08, 0.2, 0.05, 1))
    rk = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, 50)
    rk.set_editor_property('constant', unreal.LinearColor(0.25, 0.22, 0.2, 1))
    lerp = MEL.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -200, 0)
    a = MEL.connect_material_expressions(g, '', lerp, 'A')
    b = MEL.connect_material_expressions(rk, '', lerp, 'B')
    c = MEL.connect_material_expressions(sat, '', lerp, 'Alpha')
    MEL.connect_material_property(lerp, '', unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    S['mat_auto'] = m
    return {'connects': [a, b, c], 'num_expressions': MEL.get_num_material_expressions(m)}

@step('create_landscape')
def _():
    t0 = time.time()
    ls = LAND.create_landscape(unreal.Vector(0, 0, 0), unreal.Rotator(roll=0, pitch=0, yaw=0), unreal.Vector(100, 100, 100),
                               unreal.IntPoint(16, 16), 1, 63, S['mat_layers'], 2)
    S['ls'] = ls
    return {'sec_create': round(time.time() - t0, 2), 'label': ls.get_actor_label(), 'loc': str(ls.get_actor_location()),
            'resolution': str(LAND.get_landscape_resolution(ls)), 'components': str(LAND.get_landscape_component_count(ls)),
            'edit_layers': [str(x) for x in LAND.get_edit_layer_names(ls)],
            'target_layers': [str(x) for x in LAND.get_target_layer_names(ls)],
            'bounds': str(ls.get_loaded_bounds())}

@step('streaming_proxies')
def _():
    acts = EAS.get_all_level_actors()
    proxies = [a for a in acts if isinstance(a, unreal.LandscapeStreamingProxy)]
    lands = [a for a in acts if type(a) is unreal.Landscape]
    S['proxies'] = proxies
    return {'landscape_actors': len(lands), 'streaming_proxies': len(proxies),
            'first_proxy': proxies[0].get_actor_label() if proxies else None}

@step('import_heightmap_png')
def _():
    t0 = time.time()
    LAND.import_heightmap_from_file(S['ls'], 'Layer', HM + '.png', False, False)
    return {'sec': round(time.time() - t0, 2)}

@step('read_edit_layer_heights')
def _():
    t0 = time.time()
    hs = LAND.get_heightmap_data(S['ls'], 'Layer')
    exp = json.load(open(HM + '.json'))['probe_heights_m']
    res = LAND.get_landscape_resolution(S['ls'])
    got = {}
    for k in exp:
        x, y = map(int, k.split(','))
        got[k] = round(hs[y * res.x + x] / 100.0, 3)      # cm -> m
    return {'sec': round(time.time() - t0, 2), 'count': len(hs), 'expected_m': exp, 'got_m': got}

@step('merged_read_nullrhi')
def _():
    try:
        hs = LAND.get_heightmap_data(S['ls'], '')
        return {'merged_count': len(hs)}
    except Exception as e:
        return {'raised': repr(e)[:400]}

@step('set_heightmap_data_python_list')
def _():
    # write a modified copy via a Python list (1,018,081 doubles) to time the TArray<double> conversion
    hs = list(LAND.get_heightmap_data(S['ls'], 'Layer'))
    t0 = time.time()
    hs2 = [h + 0.0 for h in hs]
    LAND.set_heightmap_data(S['ls'], 'Layer', hs2)
    return {'sec_set': round(time.time() - t0, 2), 'n': len(hs2)}

@step('target_layer_infos_and_weights')
def _():
    ls = S['ls']
    out = {'targets_before': [str(x) for x in LAND.get_target_layer_names(ls)],
           'default_folder': LAND.get_target_layer_info_default_folder()}
    infos = {}
    for nm in ['Grass', 'Rock']:
        p = '/Game/Probe/Landscape/%s_LayerInfo' % nm
        if EAL.does_asset_exist(p):
            EAL.delete_asset(p)
        li = LAND.create_target_layer_info(nm, '/Game/Probe/Landscape')
        LAND.set_target_layer_info(ls, nm, li)
        EAL.save_loaded_asset(li)
        infos[nm] = li.get_path_name()
    out['infos'] = infos
    res = LAND.get_landscape_resolution(ls)
    n = res.x * res.y
    hs = LAND.get_heightmap_data(ls, 'Layer')
    # rock where the heightfield is steep (finite differences), grass elsewhere
    t0 = time.time()
    rock = [0.0] * n
    for y in range(1, res.y - 1):
        row = y * res.x
        for x in range(1, res.x - 1):
            i = row + x
            dz = abs(hs[i + 1] - hs[i - 1]) + abs(hs[i + res.x] - hs[i - res.x])
            rock[i] = 1.0 if dz > 120.0 else 0.0
    grass = [1.0 - r for r in rock]
    out['sec_build_lists'] = round(time.time() - t0, 2)
    t0 = time.time()
    LAND.set_weightmap_data(ls, 'Layer', 'Grass', grass)
    LAND.set_weightmap_data(ls, 'Layer', 'Rock', rock)
    out['sec_set_weights'] = round(time.time() - t0, 2)
    out['rock_fraction'] = round(sum(rock) / n, 4)
    w = LAND.get_weightmap_data(ls, 'Layer', 'Rock')
    out['rock_readback_fraction'] = round(sum(w) / len(w), 4)
    return out

@step('hism_10k')
def _():
    SDS = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    cube = unreal.load_asset('/Engine/BasicShapes/Cube.Cube')
    actor = spawn(unreal.Actor, (0, 0, 2000), None, 'District_HISM')
    handles = SDS.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent)
    new_handle, fail = SDS.add_new_subobject(params)
    comp = actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    out = {'fail_reason': str(fail), 'comp': comp.get_name() if comp else None, 'root': str(actor.root_component)}
    comp.set_editor_property('static_mesh', cube)
    comp.set_collision_profile_name('BlockAll')
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    t0 = time.time()
    xfs = []
    for i in range(10000):
        x, y = (i % 100) * 400.0 - 20000.0, (i // 100) * 400.0 - 20000.0
        xfs.append(unreal.Transform(location=unreal.Vector(x, y, 0), rotation=unreal.Rotator(roll=0, pitch=0, yaw=(i * 37) % 360),
                                    scale=unreal.Vector(2.0, 2.0, 1.0 + (i % 7))))
    out['sec_build_transforms'] = round(time.time() - t0, 3)
    t0 = time.time()
    comp.add_instances(xfs, False, False)
    out['sec_add_instances'] = round(time.time() - t0, 3)
    out['count'] = comp.get_instance_count()
    out['collision'] = str(comp.get_collision_enabled())
    out['profile'] = str(comp.get_collision_profile_name())
    t0 = time.time()
    for i in range(1000):
        comp.add_instance(unreal.Transform(location=unreal.Vector(i * 10.0, 30000, 0)), False)
    out['sec_add_instance_x1000_singly'] = round(time.time() - t0, 3)
    out['count_after'] = comp.get_instance_count()
    S['hism_actor'] = actor
    return out

@step('static_mesh_actors_500')
def _():
    cube = unreal.load_asset('/Engine/BasicShapes/Cube.Cube')
    out = {}
    a0 = EAS.spawn_actor_from_object(cube, unreal.Vector(29000, 0, 100))
    out['spawn_actor_from_object'] = a0.get_class().get_name() if a0 else None
    t0 = time.time()
    acts = []
    for i in range(500):
        a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(30000 + (i % 25) * 300.0, (i // 25) * 300.0, 100))
        a.static_mesh_component.set_static_mesh(cube)
        acts.append(a)
    out['sec_spawn_500_from_class'] = round(time.time() - t0, 3)
    out['mesh'] = acts[0].static_mesh_component.static_mesh.get_name()
    return out

@step('save_level_and_assets')
def _():
    t0 = time.time()
    ok = LES.save_current_level()
    t1 = time.time()
    ok2 = EAL.save_directory('/Game/Probe', False, True)
    content = W + '/PyProbe/Content'
    ext = glob.glob(content + '/__ExternalActors__/**/*.uasset', recursive=True)
    exto = glob.glob(content + '/__ExternalObjects__/**/*.uasset', recursive=True)
    umap = glob.glob(content + '/Probe/Maps/*.umap')
    return {'save_current_level': ok, 'sec_save_level': round(t1 - t0, 2), 'save_directory': ok2,
            'sec_save_dir': round(time.time() - t1, 2), 'external_actor_files': len(ext), 'external_object_files': len(exto),
            'umap': [os.path.basename(u) for u in umap]}

save('t01_world')
