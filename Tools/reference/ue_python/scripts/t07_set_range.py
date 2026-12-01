import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t06: animation range (Timeline vs AnimatedTime) on the object-hierarchy FBX; physics asset on import.
TAG = 't07'
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())
AT = unreal.AssetToolsHelpers.get_asset_tools()
AL = unreal.AnimationLibrary
F = W + '/fbx/'

def pipe(rng=None, physics=False):
    p = unreal.InterchangeGenericAssetsPipeline()
    cm = p.get_editor_property('common_meshes_properties')
    cm.set_editor_property('force_all_mesh_as_type', unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
    mp = p.get_editor_property('mesh_pipeline')
    mp.set_editor_property('import_static_meshes', False)
    mp.set_editor_property('create_physics_asset', physics)
    p.get_editor_property('material_pipeline').set_editor_property('import_materials', False)
    if rng is not None:
        ap = p.get_editor_property('animation_pipeline')
        ap.set_editor_property('animation_range', rng)
        if rng == unreal.InterchangeAnimationRange.SET_RANGE:
            ap.set_editor_property('frame_import_range', unreal.Int32Interval(min=1, max=25))
    return p

def imp(fbx, dest, p):
    t = unreal.AssetImportTask()
    for k, v in [('filename', fbx), ('destination_path', dest), ('automated', True), ('replace_existing', True), ('save', True)]:
        t.set_editor_property(k, v)
    so = unreal.InterchangePipelineStackOverride(); so.add_pipeline(p); t.set_editor_property('options', so)
    AT.import_asset_tasks([t])
    return [unreal.load_asset(str(x)) for x in t.get_editor_property('imported_object_paths')]

def ys(seq, bone, frames):
    return [round(AL.get_bone_pose_for_frame(seq, bone, f, False).translation.y, 2) for f in frames]


@step('empties_set_range_1_25')
def _():
    objs = imp(F + 'SK_ProbeBot_Empties.fbx', '/Game/Probe/Range_set', pipe(unreal.InterchangeAnimationRange.SET_RANGE))
    seq = next(o for o in objs if isinstance(o, unreal.AnimSequence))
    n = AL.get_num_frames(seq)
    return {'frames': n, 'length': round(AL.get_sequence_length(seq), 4), 'RIG_WORLD_y_f0_1_2_last': ys(seq, 'RIG_WORLD', [0, 1, 2, n])}

save('t07_set_range')
