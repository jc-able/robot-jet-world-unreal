import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t03: textures + materials (params, usage flags) + MIC + SK material assignment; Enhanced Input assets; Niagara (toolset + duplicate);
#      World Partition runtime-hash ini check on a second new map.
TAG = 't03'
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
S = {}

DELETES = []
def fresh(*paths):
    for path in paths:
        if EAL.does_asset_exist(path):
            DELETES.append((path, EAL.delete_asset(path)))
    unreal.SystemLibrary.collect_garbage()

@step('import_textures')
def _():
    out = {}
    for nm in ['T_Probe_Checker', 'T_Probe_Red']:
        t = unreal.AssetImportTask()
        t.set_editor_property('filename', W + '/data/%s.png' % nm)
        t.set_editor_property('destination_path', '/Game/Probe/Textures')
        t.set_editor_property('automated', True)
        t.set_editor_property('replace_existing', True)
        t.set_editor_property('save', True)
        t0 = time.time()
        AT.import_asset_tasks([t])
        paths = [str(p) for p in t.get_editor_property('imported_object_paths')]
        tex = unreal.load_asset(paths[0])
        S[nm] = tex
        out[nm] = {'sec': round(time.time() - t0, 2), 'paths': paths, 'class': tex.get_class().get_name(),
                   'size': [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()], 'srgb': tex.get_editor_property('srgb'),
                   'compression': str(tex.get_editor_property('compression_settings'))}
    return out

@step('material_with_params_and_usage')
def _():
    p = '/Game/Probe/Materials/M_RobotPart'
    fresh(p)
    m = AT.create_asset('M_RobotPart', '/Game/Probe/Materials', unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property('used_with_skeletal_mesh', True)           # flag route
    m.set_editor_property('used_with_instanced_static_meshes', True)
    MEL.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE, True)   # 5.9 library route (set_material_usage is deprecated)
    ok_usage = MEL.has_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
    tex = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, -100)
    tex.set_editor_property('parameter_name', 'BaseColorTex')
    tex.set_editor_property('texture', S['T_Probe_Checker'])
    tint = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, 150)
    tint.set_editor_property('parameter_name', 'Tint')
    tint.set_editor_property('default_value', unreal.LinearColor(1, 1, 1, 1))
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -400, 0)
    c1 = MEL.connect_material_expressions(tex, 'RGB', mul, 'A')
    c2 = MEL.connect_material_expressions(tint, '', mul, 'B')
    MEL.connect_material_property(mul, '', unreal.MaterialProperty.MP_BASE_COLOR)
    met = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -400, 250)
    met.set_editor_property('parameter_name', 'Metallic')
    met.set_editor_property('default_value', 0.6)
    MEL.connect_material_property(met, '', unreal.MaterialProperty.MP_METALLIC)
    fade = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -700, 400)
    fade.set_editor_property('parameter_name', 'Fade_Stage41')        # same name as the material curve added in t02
    fade.set_editor_property('default_value', 1.0)
    fn = unreal.load_asset('/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA')
    dith = MEL.create_material_function_call(m, fn, -400, 400)
    S['dither_inputs'] = [str(x) for x in MEL.get_material_expression_input_names(dith)]
    S['dither_outputs'] = [str(x) for x in MEL.get_material_expression_output_names(dith)]
    c3 = MEL.connect_material_expressions(fade, '', dith, 'Alpha Threshold')
    MEL.connect_material_property(dith, 'Result', unreal.MaterialProperty.MP_OPACITY_MASK)
    t0 = time.time()
    errs = MEL.recompile_material(m)
    sec = round(time.time() - t0, 2)
    EAL.save_loaded_asset(m)
    S['mat'] = m
    return {'connects': [c1, c2, c3], 'set_material_usage_nanite': ok_usage, 'sec_compile': sec,
            'has_usage_skel': MEL.has_material_usage(m, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH),
            'has_usage_ism': MEL.has_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES),
            'flag_skel': m.get_editor_property('used_with_skeletal_mesh'),
            'scalar_params': [str(x) for x in MEL.get_scalar_parameter_names(m)],
            'vector_params': [str(x) for x in MEL.get_vector_parameter_names(m)],
            'texture_params': [str(x) for x in MEL.get_texture_parameter_names(m)],
            'recompile_errors': [str(e) for e in errs], 'dither_pins': [S.get('dither_inputs'), S.get('dither_outputs')],
            'stats': str(MEL.get_statistics(m))[:400]}

@step('material_instance')
def _():
    p = '/Game/Probe/Materials/MI_RobotPart_Red'
    fresh(p)
    mi = AT.create_asset('MI_RobotPart_Red', '/Game/Probe/Materials', unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, S['mat'])
    a = MEL.set_material_instance_texture_parameter_value(mi, 'BaseColorTex', S['T_Probe_Red'])
    b = MEL.set_material_instance_vector_parameter_value(mi, 'Tint', unreal.LinearColor(1.0, 0.8, 0.8, 1.0))
    c = MEL.set_material_instance_scalar_parameter_value(mi, 'Metallic', 0.9)
    bad = MEL.set_material_instance_scalar_parameter_value(mi, 'DoesNotExist', 0.1)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    S['mi'] = mi
    return {'set_returns': [a, b, c], 'set_unknown_param_returns': bad,
            'read_tex': MEL.get_material_instance_texture_parameter_value(mi, 'BaseColorTex').get_name(),
            'read_tint': str(MEL.get_material_instance_vector_parameter_value(mi, 'Tint')),
            'read_metallic': MEL.get_material_instance_scalar_parameter_value(mi, 'Metallic'),
            'parent': mi.get_editor_property('parent').get_name()}

@step('assign_to_skeletal_mesh')
def _():
    skm = unreal.load_asset('/Game/Probe/Robot/SK_ProbeBot')
    mats = list(skm.get_editor_property('materials'))
    before = [m.material_interface.get_name() for m in mats]
    for i, sm in enumerate(mats):
        sm.set_editor_property('material_interface', S['mi'] if i % 2 == 0 else S['mat'])
    skm.set_editor_property('materials', mats)
    EAL.save_loaded_asset(skm)
    after = [m.material_interface.get_name() for m in skm.get_editor_property('materials')]
    return {'before': before, 'after': after}

@step('enhanced_input_assets')
def _():
    D = '/Game/Probe/Input'
    fresh(*[D + '/' + n for n in ['IMC_Robot', 'IA_Move', 'IA_Look', 'IA_Transform', 'IA_Throttle']])   # referencer first
    def ia(name, vt):
        a = AT.create_asset(name, D, unreal.InputAction, unreal.InputAction_Factory())
        a.set_editor_property('value_type', vt)
        return a
    move = ia('IA_Move', unreal.InputActionValueType.AXIS2D)
    look = ia('IA_Look', unreal.InputActionValueType.AXIS2D)
    tf = ia('IA_Transform', unreal.InputActionValueType.BOOLEAN)
    thr = ia('IA_Throttle', unreal.InputActionValueType.AXIS1D)
    tf.set_editor_property('triggers', [unreal.new_object(unreal.InputTriggerPressed, outer=tf)])
    imc = AT.create_asset('IMC_Robot', D, unreal.InputMappingContext, unreal.InputMappingContext_Factory())
    out = {}
    def key(name):
        k = unreal.Key()
        k.import_text(name)
        return k
    out['key_W'] = str(key('W').export_text())
    ret = imc.map_key(tf, key('F'))
    out['map_key_returns'] = type(ret).__name__
    imc.map_key(tf, key('Gamepad_FaceButton_Top'))
    for k in ['W', 'S', 'A', 'D', 'Gamepad_Left2D']:
        imc.map_key(move, key(k))
    imc.map_key(look, key('Mouse2D'))
    imc.map_key(look, key('Gamepad_Right2D'))
    imc.map_key(thr, key('Gamepad_RightTriggerAxis'))
    # modifiers must be written into the stored mapping array (map_key returns a copy)
    dkm = imc.get_editor_property('default_key_mappings')
    maps = list(dkm.get_editor_property('mappings'))
    for mp in maps:
        kn = str(mp.get_editor_property('key').export_text())
        mods = []
        if mp.get_editor_property('action') == move:
            if kn in ('W', 'S'):
                sw = unreal.new_object(unreal.InputModifierSwizzleAxis, outer=imc)
                sw.set_editor_property('order', unreal.InputAxisSwizzle.YXZ)
                mods.append(sw)
            if kn in ('S', 'A'):
                mods.append(unreal.new_object(unreal.InputModifierNegate, outer=imc))
            if kn == 'Gamepad_Left2D':
                dz = unreal.new_object(unreal.InputModifierDeadZone, outer=imc)
                dz.set_editor_property('lower_threshold', 0.2)
                mods.append(dz)
        if mods:
            mp.set_editor_property('modifiers', mods)
    dkm.set_editor_property('mappings', maps)
    imc.set_editor_property('default_key_mappings', dkm)
    for a in [move, look, tf, thr, imc]:
        EAL.save_loaded_asset(a)
    back = imc.get_editor_property('default_key_mappings').get_editor_property('mappings')
    out['mappings'] = [(mp.get_editor_property('action').get_name(), str(mp.get_editor_property('key').export_text()),
                        [m.get_class().get_name() for m in mp.get_editor_property('modifiers')]) for m_ in [0] for mp in back]
    out['deprecated_mappings_prop'] = len(imc.get_editor_property('mappings'))
    out['ia_transform_triggers'] = [t.get_class().get_name() for t in tf.get_editor_property('triggers')]
    out['deletes'] = DELETES[-5:]
    return out

@step('niagara_toolset_create')
def _():
    TR = unreal.ToolsetRegistry
    TS = 'NiagaraToolsets.NiagaraToolset_System'
    calls = []
    def call(tool, args):
        t0 = time.time()
        r = TR.execute_tool(TS, tool, json.dumps(args))
        rec = {'tool': tool, 'complete': r.get_editor_property('is_complete'), 'error': r.get_editor_property('error')[:300],
               'value': (r.get_editor_property('value') or '')[:300], 'sec': round(time.time() - t0, 3)}
        calls.append(rec)
        return rec
    sysref = {'refPath': '/Game/Probe/FX/NS_Burner2.NS_Burner2'}
    call('CreateNiagaraSystem', {'assetName': 'NS_Burner2', 'assetPath': '/Game/Probe/FX',
                                 'templateSystem': {'refPath': '/Niagara/DefaultAssets/DefaultSystem.DefaultSystem'}})
    call('GetSystemSummary', {'system': sysref})
    call('RemoveEmitter', {'emitterRef': {'system': sysref, 'emitterName': 'Fountain'}})
    call('AddEmitter', {'system': sysref, 'templateEmitter': {'refPath': '/Niagara/DefaultAssets/Templates/Emitters/Minimal.Minimal'},
                        'emitterName': 'Flame'})
    call('AddModule', {'moduleLocationRef': {'system': sysref, 'emitterName': 'Flame', 'scriptName': 'EmitterUpdateScript'},
                       'moduleAsset': {'refPath': '/Niagara/Modules/Emitter/SpawnRate.SpawnRate'}})
    call('SetStackInputData', {'stackInputRef': {'system': sysref, 'emitterName': 'Flame', 'scriptName': 'EmitterUpdateScript',
                                                 'moduleName': 'SpawnRate', 'inputNameStack': ['SpawnRate']},
                               'inputData': {'struct': {'refPath': '/Script/Niagara.NiagaraFloat'}, 'value': {'value': 200.0}}})
    call('AddUserVariables', {'system': sysref, 'variablesToAdd': [
        {'name': 'User.Throttle', 'type': {'classStructOrEnum': {'refPath': '/Script/Niagara.NiagaraFloat'}},
         'defaultValue': {'struct': {'refPath': '/Script/Niagara.NiagaraFloat'}, 'value': {'value': 1.0}}}]})
    cs = call('GetSystemCompileState', {'system': sysref})
    ns = unreal.load_asset('/Game/Probe/FX/NS_Burner2')
    saved = EAL.save_loaded_asset(ns) if ns else False
    cs2 = call('GetSystemCompileState', {'system': sysref})
    return {'calls': calls, 'asset': ns.get_path_name() if ns else None, 'saved': saved,
            'emitters': [str(h.get_editor_property('name')) for h in ns.get_editor_property('emitter_handles')] if ns else None}

@step('niagara_duplicate_template')
def _():
    fresh('/Game/Probe/FX/NS_Sparks')
    src = unreal.load_asset('/Niagara/DefaultAssets/Templates/Systems/DirectionalBurst.DirectionalBurst')
    dup = AT.duplicate_asset('NS_Sparks', '/Game/Probe/FX', src)      # AssetTools: works without the asset registry entry
    ok = EAL.save_loaded_asset(dup) if dup else False
    return {'dup': dup.get_path_name() if dup else None, 'class': dup.get_class().get_name() if dup else None, 'saved': ok,
            'emitters': [str(h.get_editor_property('name')) for h in dup.get_editor_property('emitter_handles')] if dup else None}

@step('niagara_delete_gc_recreate_same_name_then_save')
def _():
    TR = unreal.ToolsetRegistry
    path = '/Game/Probe/FX/NS_Burner2'
    d = EAL.delete_asset(path)
    unreal.SystemLibrary.collect_garbage()
    r = TR.execute_tool('NiagaraToolsets.NiagaraToolset_System', 'CreateNiagaraSystem', json.dumps(
        {'assetName': 'NS_Burner2', 'assetPath': '/Game/Probe/FX', 'templateSystem': {'refPath': '/Niagara/DefaultAssets/DefaultSystem.DefaultSystem'}}))
    ns = unreal.load_asset(path)
    log('about to save recreated NS_Burner2')
    ok = EAL.save_loaded_asset(ns)
    return {'deleted': d, 'create_error': r.get_editor_property('error'), 'saved': ok}

save('t03_mat_input_fx')
