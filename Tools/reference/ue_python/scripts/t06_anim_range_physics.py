import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t06: animation range (Timeline vs AnimatedTime) on the object-hierarchy FBX; physics asset on import.
TAG = 't06'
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
        p.get_editor_property('animation_pipeline').set_editor_property('animation_range', rng)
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

for nm, rng in [('timeline', unreal.InterchangeAnimationRange.TIMELINE), ('animated', unreal.InterchangeAnimationRange.ANIMATED)]:
    @step('empties_range_' + nm)
    def _(nm=nm, rng=rng):
        objs = imp(F + 'SK_ProbeBot_Empties.fbx', '/Game/Probe/Range_' + nm, pipe(rng))
        seq = next(o for o in objs if isinstance(o, unreal.AnimSequence))
        n = AL.get_num_frames(seq)
        return {'frames': n, 'length': round(AL.get_sequence_length(seq), 4), 'RIG_WORLD_y_f0_1_2_last': ys(seq, 'RIG_WORLD', [0, 1, 2, n])}
    @step('armature_range_' + nm)
    def _(nm=nm, rng=rng):
        objs = imp(F + 'SK_ProbeBot.fbx', '/Game/Probe/RangeArm_' + nm, pipe(rng))
        seq = next(o for o in objs if isinstance(o, unreal.AnimSequence))
        n = AL.get_num_frames(seq)
        return {'frames': n, 'length': round(AL.get_sequence_length(seq), 4), 'root_y_f0_1_2_last': ys(seq, 'root', [0, 1, 2, n])}

@step('physics_asset_on_import')
def _():
    objs = imp(F + 'SK_ProbeBot.fbx', '/Game/Probe/RobotPhys', pipe(None, physics=True))
    by = {}
    for o in objs:
        by.setdefault(o.get_class().get_name(), []).append(o.get_name())
    skm = next(o for o in objs if isinstance(o, unreal.SkeletalMesh))
    pa = skm.get_editor_property('physics_asset')
    out = {'by_class': by, 'physics_asset': pa.get_path_name() if pa else None}
    if pa:
        try:
            out['bodies'] = len(pa.get_editor_property('skeletal_body_setups'))
        except Exception as e:
            out['bodies_err'] = repr(e)[:200]
    return out

save('t06_anim_range_physics')
