import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t04: fresh process -- reload the World Partition map, load its actors, verify landscape/HISM/assets persisted.
TAG = 't04'
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LAND = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
EAL = unreal.EditorAssetLibrary
import glob
AL = unreal.AnimationLibrary
WPL = unreal.WorldPartitionBlueprintLibrary
S = {}

@step('load_level')
def _():
    t0 = time.time()
    try:
        ok = LES.load_level('/Game/Probe/Maps/L_OpenWorld', unreal.LevelEditorUnsavedChangesPolicy.FAIL)
    except Exception:
        ok = LES.load_level('/Game/Probe/Maps/L_OpenWorld')
    acts = EAS.get_all_level_actors()
    return {'ok': ok, 'sec': round(time.time() - t0, 2), 'actors_loaded_after_open': len(acts),
            'classes': sorted(set(a.get_class().get_name() for a in acts))}

@step('wp_load_all_actors')
def _():
    descs = WPL.get_actor_descs()
    guids = [d.get_editor_property('guid') for d in descs]
    t0 = time.time()
    WPL.load_actors(guids)
    acts = EAS.get_all_level_actors()
    by = {}
    for a in acts:
        by[a.get_class().get_name()] = by.get(a.get_class().get_name(), 0) + 1
    d0 = descs[0]
    return {'descs': len(descs), 'sec_load': round(time.time() - t0, 2), 'loaded_by_class': by,
            'desc_fields_sample': {k: str(d0.get_editor_property(k)) for k in ['label', 'native_class', 'is_spatially_loaded'] if True}}

@step('landscape_persisted')
def _():
    ls = LAND.get_landscapes()
    l = ls[0]
    res = LAND.get_landscape_resolution(l)
    layer = LAND.get_heightmap_data(l, 'Layer')
    t0 = time.time()
    merged = LAND.get_heightmap_data(l, '')
    sec = round(time.time() - t0, 2)
    exp = json.load(open(W + '/data/hm1009.json'))['probe_heights_m']
    cmp = {}
    maxdiff = 0.0
    for i in range(0, len(layer), 997):
        maxdiff = max(maxdiff, abs(layer[i] - merged[i]))
    for k in exp:
        x, y = map(int, k.split(','))
        cmp[k] = (round(exp[k], 2), round(layer[y * res.x + x] / 100, 2), round(merged[y * res.x + x] / 100, 2))
    return {'landscapes': len(ls), 'resolution': [res.x, res.y], 'sec_merged_read': sec,
            'expected_layer_merged_m': cmp, 'max_abs_diff_layer_vs_merged_cm_sampled': round(maxdiff, 3),
            'targets': [str(x) for x in LAND.get_target_layer_names(l)],
            'material': l.get_editor_property('landscape_material').get_name()}

@step('hism_persisted')
def _():
    acts = [a for a in EAS.get_all_level_actors() if a.get_actor_label() == 'District_HISM']
    c = acts[0].get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    return {'instances': c.get_instance_count(), 'profile': str(c.get_collision_profile_name())}

@step('assets_persisted')
def _():
    out = {}
    imc = unreal.load_asset('/Game/Probe/Input/IMC_Robot')
    out['imc_mappings'] = len(imc.get_editor_property('default_key_mappings').get_editor_property('mappings'))
    out['imc_mods'] = [[m.get_class().get_name() for m in mp.get_editor_property('modifiers')]
                       for mp in imc.get_editor_property('default_key_mappings').get_editor_property('mappings')]
    seq = unreal.load_asset('/Game/Probe/Robot/SK_ProbeBot_Anim')
    out['seq_curves'] = [str(x) for x in AL.get_animation_curve_names(seq, unreal.RawCurveTrackTypes.RCT_FLOAT)]
    out['seq_notifies'] = [str(e.get_editor_property('notify_name')) for e in AL.get_animation_notify_events(seq)]
    out['seq_markers'] = [str(x) for x in AL.get_unique_marker_names(seq)]
    for p in ['/Game/Probe/FX/NS_Burner', '/Game/Probe/FX/NS_Sparks', '/Game/Probe/Materials/MI_RobotPart_Red']:
        a = unreal.load_asset(p)
        out[p] = a.get_class().get_name() if a else None
    out['all_assets'] = len(EAL.list_assets('/Game/Probe', recursive=True, include_folder=False))
    return out

@step('scale_import_680_parts_600_frames')
def _():
    AT = unreal.AssetToolsHelpers.get_asset_tools()
    p = unreal.InterchangeGenericAssetsPipeline()
    cm = p.get_editor_property('common_meshes_properties')
    cm.set_editor_property('force_all_mesh_as_type', unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
    cm.set_editor_property('convert_statics_with_animated_transform_to_skeletals', True)
    cm.set_editor_property('recompute_normals', False)
    mp = p.get_editor_property('mesh_pipeline')
    mp.set_editor_property('import_static_meshes', False)
    mp.set_editor_property('create_physics_asset', False)
    mp.set_editor_property('import_morph_targets', False)
    p.get_editor_property('material_pipeline').set_editor_property('import_materials', False)
    task = unreal.AssetImportTask()
    task.set_editor_property('filename', W + '/fbx/SK_Scale680.fbx')
    task.set_editor_property('destination_path', '/Game/Probe/Scale')
    task.set_editor_property('automated', True)
    task.set_editor_property('replace_existing', True)
    task.set_editor_property('save', True)
    so = unreal.InterchangePipelineStackOverride()
    so.add_pipeline(p)
    task.set_editor_property('options', so)
    t0 = time.time()
    AT.import_asset_tasks([task])
    sec = round(time.time() - t0, 1)
    paths = [str(x) for x in task.get_editor_property('imported_object_paths')]
    out = {'sec_import': sec, 'paths': paths}
    for x in paths:
        a = unreal.load_asset(x)
        if isinstance(a, unreal.SkeletalMesh):
            names = unreal.AnimPoseExtensions.get_bone_names(a.skeleton.get_reference_pose())
            out['bones'] = len(names)
            out['sections'] = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem).get_num_sections(a, 0)
            out['verts'] = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem).get_num_verts(a, 0)
        if isinstance(a, unreal.AnimSequence):
            out['frames'] = AL.get_num_frames(a); out['length'] = AL.get_sequence_length(a)
            pz = AL.get_bone_pose_for_frame(a, 'part_005', 150, False)
            out['part_005_scale_f150'] = [round(pz.scale3d.x, 4), round(pz.scale3d.y, 4), round(pz.scale3d.z, 4)]
            pz = AL.get_bone_pose_for_frame(a, 'part_005', 250, False)
            out['part_005_scale_f250'] = [round(pz.scale3d.x, 4), round(pz.scale3d.y, 4), round(pz.scale3d.z, 4)]
    sizes = {}
    for f in glob.glob(W + '/PyProbe/Content/Probe/Scale/*.uasset'):
        sizes[os.path.basename(f)] = os.path.getsize(f)
    out['uasset_bytes'] = sizes
    return out

save('t04_reload')
