import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t02: Interchange FBX import (skeletal mesh + skeleton + anim; anim onto existing skeleton; empties hierarchy),
#      then float curves, material curves and notifies on an AnimSequence.
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
AL = unreal.AnimationLibrary
SKS = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
F = W + '/fbx/'
S = {}

def pipeline(skeleton=None, anim_only=False, materials=True):
    p = unreal.InterchangeGenericAssetsPipeline()
    p.set_editor_property('import_offset_uniform_scale', 1.0)
    cm = p.get_editor_property('common_meshes_properties')
    cm.set_editor_property('force_all_mesh_as_type', unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
    cm.set_editor_property('convert_statics_with_animated_transform_to_skeletals', True)
    cm.set_editor_property('convert_statics_in_bone_hierarchy_to_skeletals', True)
    cm.set_editor_property('recompute_normals', False)
    cm.set_editor_property('import_lods', False)
    sk = p.get_editor_property('common_skeletal_meshes_and_animations_properties')
    sk.set_editor_property('import_only_animations', anim_only)
    sk.set_editor_property('use_t0_as_ref_pose', False)
    if skeleton is not None:
        sk.set_editor_property('skeleton', skeleton)
    mp = p.get_editor_property('mesh_pipeline')
    mp.set_editor_property('import_static_meshes', False)
    mp.set_editor_property('import_skeletal_meshes', not anim_only)
    mp.set_editor_property('create_physics_asset', False)
    mp.set_editor_property('import_morph_targets', False)
    mp.set_editor_property('combine_skeletal_meshes_behavior', unreal.InterchangeCombineSkeletalMeshesBehavior.BY_SKELETON)
    ap = p.get_editor_property('animation_pipeline')
    ap.set_editor_property('import_animations', True)
    ap.set_editor_property('import_custom_attribute', True)
    ap.set_editor_property('animation_range', unreal.InterchangeAnimationRange.TIMELINE)
    mat = p.get_editor_property('material_pipeline')
    mat.set_editor_property('import_materials', materials)
    return p

def import_task(fbx, dest, pipe, name=None):
    task = unreal.AssetImportTask()
    task.set_editor_property('filename', fbx)
    task.set_editor_property('destination_path', dest)
    if name:
        task.set_editor_property('destination_name', name)
    task.set_editor_property('automated', True)
    task.set_editor_property('replace_existing', True)
    task.set_editor_property('save', True)
    so = unreal.InterchangePipelineStackOverride()
    so.add_pipeline(pipe)
    task.set_editor_property('options', so)
    t0 = time.time()
    AT.import_asset_tasks([task])
    sec = round(time.time() - t0, 2)
    paths = [str(x) for x in task.get_editor_property('imported_object_paths')]
    try:
        objs = task.get_objects()
    except Exception:
        objs = [unreal.load_asset(p) for p in paths]
    return sec, paths, objs

def bone_names(skeleton):
    pose = skeleton.get_reference_pose()
    return [str(b) for b in unreal.AnimPoseExtensions.get_bone_names(pose)]

def describe(objs):
    out = {}
    for o in objs:
        if o is None:
            continue
        c = o.get_class().get_name()
        out.setdefault(c, []).append(o.get_path_name())
    return out

def anim_info(seq, bones=()):
    d = {'path': seq.get_path_name(), 'skeleton': seq.get_skeleton().get_path_name(),
         'num_frames': AL.get_num_frames(seq), 'length': AL.get_sequence_length(seq),
         'float_curves': [str(x) for x in AL.get_animation_curve_names(seq, unreal.RawCurveTrackTypes.RCT_FLOAT)],
         'tracks': [str(x) for x in AL.get_animation_track_names(seq)][:40]}
    for b in bones:
        try:
            p = AL.get_bone_pose_for_frame(seq, b, AL.get_num_frames(seq) // 4, False)
            d['pose_f%d_%s' % (AL.get_num_frames(seq) // 4, b)] = [round(v, 3) for v in (p.translation.x, p.translation.y, p.translation.z)] + \
                [round(v, 2) for v in (p.rotation.rotator().roll, p.rotation.rotator().pitch, p.rotation.rotator().yaw)]
            pe = AL.get_bone_pose_for_frame(seq, b, AL.get_num_frames(seq), False)
            d['pose_last_%s' % b] = [round(v, 3) for v in (pe.translation.x, pe.translation.y, pe.translation.z)]
        except Exception as e:
            d['pose_err_' + b] = repr(e)[:200]
    return d

@step('import_sk_armature_fbx')
def _():
    sec, paths, objs = import_task(F + 'SK_ProbeBot.fbx', '/Game/Probe/Robot', pipeline())
    by = describe(objs)
    skm = next(o for o in objs if isinstance(o, unreal.SkeletalMesh))
    seq = next((o for o in objs if isinstance(o, unreal.AnimSequence)), None)
    S['skm'], S['seq'], S['skel'] = skm, seq, skm.skeleton
    b = skm.get_bounds()
    out = {'sec': sec, 'paths': paths, 'by_class': by, 'bones': bone_names(skm.skeleton),
           'bounds_origin': [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
           'bounds_extent': [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
           'sections_lod0': SKS.get_num_sections(skm, 0), 'verts_lod0': SKS.get_num_verts(skm, 0),
           'materials': [(str(m.material_slot_name), m.material_interface.get_class().get_name() if m.material_interface else None) for m in skm.materials],
           'physics_asset': str(skm.physics_asset)}
    if seq:
        out['anim'] = anim_info(seq, ['root', 'RIG_THIGH_L', 'RIG_TORSO'])
    return out

@step('import_anim_onto_existing_skeleton')
def _():
    sec, paths, objs = import_task(F + 'A_ProbeBot_Fold.fbx', '/Game/Probe/Robot/Anims', pipeline(skeleton=S['skel'], anim_only=True, materials=False))
    seqs = [o for o in objs if isinstance(o, unreal.AnimSequence)]
    S['fold'] = seqs[0] if seqs else None
    return {'sec': sec, 'paths': paths, 'by_class': describe(objs),
            'same_skeleton': bool(seqs) and seqs[0].get_skeleton() == S['skel'],
            'anim': anim_info(seqs[0], ['RIG_UPPERARM_L', 'RIG_WING_L']) if seqs else None}

@step('import_empties_hierarchy_fbx')
def _():
    sec, paths, objs = import_task(F + 'SK_ProbeBot_Empties.fbx', '/Game/Probe/RobotEmpties', pipeline())
    by = describe(objs)
    out = {'sec': sec, 'paths': paths, 'by_class': by}
    skms = [o for o in objs if isinstance(o, unreal.SkeletalMesh)]
    if skms:
        skm = skms[0]
        out['bones'] = bone_names(skm.skeleton)
        out['sections_lod0'] = SKS.get_num_sections(skm, 0)
        b = skm.get_bounds()
        out['bounds_extent'] = [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)]
    seqs = [o for o in objs if isinstance(o, unreal.AnimSequence)]
    if seqs:
        out['anim'] = anim_info(seqs[0], ['RIG_WORLD', 'RIG_THIGH_L', 'wing_panel'])
    return out

@step('import_engine_fbx_via_interchange_manager')
def _():
    im = unreal.InterchangeManager.get_interchange_manager_scripted()
    src = unreal.InterchangeManager.create_source_data('/Users/Shared/Epic Games/UE_5.9/Engine/Content/FbxEditorAutomation/AnimatedCharacter.fbx')
    p = pipeline()
    params = unreal.ImportAssetParameters()
    params.set_editor_property('is_automated', True)
    params.set_editor_property('replace_existing', True)
    params.set_editor_property('override_pipelines', [unreal.SoftObjectPath(p.get_path_name())])
    t0 = time.time()
    r = im.import_asset('/Game/Probe/EngineSample', src, params)
    sec = round(time.time() - t0, 2)
    ok, objs = (r if isinstance(r, tuple) else (r, []))
    EAL.save_directory('/Game/Probe/EngineSample', False, True)
    out = {'sec': sec, 'ok': ok, 'by_class': describe(objs)}
    skms = [o for o in objs if isinstance(o, unreal.SkeletalMesh)]
    if skms:
        out['num_bones'] = len(bone_names(skms[0].skeleton))
    seqs = [o for o in objs if isinstance(o, unreal.AnimSequence)]
    if seqs:
        out['anim_frames'] = AL.get_num_frames(seqs[0]); out['anim_len'] = AL.get_sequence_length(seqs[0])
    return out

@step('float_curves')
def _():
    seq = S['seq']
    AL.add_curve(seq, 'Fade_Stage41', unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    AL.add_float_curve_keys(seq, 'Fade_Stage41', [0.0, 0.25, 0.5, 1.0], [0.0, 1.0, 1.0, 0.0])
    AL.add_curve(seq, 'Burner', unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    AL.add_float_curve_key(seq, 'Burner', 0.0, 0.0)
    AL.add_float_curve_key(seq, 'Burner', 0.75, 1.0)
    keys = AL.get_float_keys(seq, 'Fade_Stage41')
    out = {'exists': AL.does_curve_exist(seq, 'Fade_Stage41', unreal.RawCurveTrackTypes.RCT_FLOAT),
           'keys': [list(map(lambda v: round(v, 3), keys[0])), list(map(lambda v: round(v, 3), keys[1]))],
           'value_at_0.125': round(AL.get_float_value_at_time(seq, 'Fade_Stage41', 0.125), 3),
           'curve_names': [str(x) for x in AL.get_animation_curve_names(seq, unreal.RawCurveTrackTypes.RCT_FLOAT)]}
    skel = S['skel']
    out['metadata_added'] = AL.add_curve_meta_data(skel, 'Fade_Stage41')
    AL.set_curve_meta_data_material(skel, 'Fade_Stage41', True)
    out['is_material_curve'] = AL.get_curve_meta_data_material(skel, 'Fade_Stage41')
    out['skeleton_curve_names'] = [str(x) for x in AL.get_curve_meta_data_names(skel)]
    return out

@step('notifies_and_markers')
def _():
    seq = S['seq']
    out = {}
    AL.add_animation_notify_track(seq, 'Events', unreal.LinearColor(1, 0.5, 0, 1))
    AL.add_animation_notify_track(seq, 'SFX')
    n1 = AL.add_animation_notify_event(seq, 'SFX', 0.5, unreal.AnimNotify_PlaySound)
    out['playsound_notify'] = n1.get_class().get_name() if n1 else None
    if n1:
        n1.set_editor_property('volume_multiplier', 0.8)
    n2 = AL.add_animation_notify_state_event(seq, 'Events', 0.2, 0.3, unreal.AnimNotifyState_TimedNiagaraEffect)
    out['state_notify'] = n2.get_class().get_name() if n2 else None
    n3 = AL.add_animation_notify_event(seq, 'Events', 0.75, None)      # class-less notify
    out['classless_returned'] = str(n3)
    # try to give names to notifies through the sequence's notifies array (skeleton-style named notifies)
    try:
        evs = list(seq.get_editor_property('notifies'))
        out['notifies_prop_len'] = len(evs)
        renamed = False
        for ev in evs:
            if ev.get_editor_property('notify') is None and ev.get_editor_property('notify_state_class') is None:
                ev.set_editor_property('notify_name', 'Ignite')
                renamed = True
        seq.set_editor_property('notifies', evs)
        out['renamed_via_notifies_prop'] = renamed
    except Exception as e:
        out['notifies_prop_err'] = repr(e)[:300]
    AL.add_animation_sync_marker(seq, 'FootL', 0.25, 'Events')
    AL.add_animation_sync_marker(seq, 'FootR', 0.75, 'Events')
    evs = AL.get_animation_notify_events(seq)
    out['events'] = [(str(e.get_editor_property('notify_name')), round(AL.get_anim_notify_event_trigger_time(e), 3),
                      round(AL.get_anim_notify_event_duration(e), 3)) for e in evs]
    out['tracks'] = [str(x) for x in AL.get_animation_notify_track_names(seq)]
    out['markers'] = [str(x) for x in AL.get_unique_marker_names(seq)]
    out['saved'] = EAL.save_loaded_asset(seq)
    out['skeleton_saved'] = EAL.save_loaded_asset(S['skel'])
    return out

save('t02_import_anim')
