import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# t05: OpenWorld template map; 8 km landscape (4065^2) timing; WP component-count limit; skeletal mesh actor placement.
TAG = 't05'
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())
import glob
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LAND = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
EAL = unreal.EditorAssetLibrary

@step('new_level_from_openworld_template')
def _():
    ok = LES.new_level_from_template('/Game/Probe/Maps/L_FromTemplate', '/Engine/Maps/Templates/OpenWorld')
    acts = EAS.get_all_level_actors()
    by = {}
    for a in acts:
        by[a.get_class().get_name()] = by.get(a.get_class().get_name(), 0) + 1
    ls = LAND.get_landscapes()
    out = {'ok': ok, 'actors_by_class': by, 'landscapes': len(ls)}
    if ls:
        out['template_landscape_res'] = str(LAND.get_landscape_resolution(ls[0]))
        out['template_landscape_bounds'] = str(ls[0].get_loaded_bounds())
    return out

@step('wp_component_limit')
def _():
    LES.new_level('/Game/Probe/Maps/L_Big', True)
    try:
        LAND.create_landscape(unreal.Vector(0, 0, 0), unreal.Rotator(), unreal.Vector(100, 100, 100), unreal.IntPoint(17, 17), 1, 63, None, 2)
        return {'raised': False}
    except Exception as e:
        return {'raised': repr(e)[:400]}

@step('landscape_8km_4065')
def _():
    m = unreal.load_asset('/Game/Probe/Materials/M_Landscape_Auto')
    t0 = time.time()
    ls = LAND.create_landscape(unreal.Vector(0, 0, 0), unreal.Rotator(), unreal.Vector(200, 200, 100), unreal.IntPoint(16, 16), 2, 127, m, 4)
    t1 = time.time()
    LAND.import_heightmap_from_file(ls, 'Layer', W + '/data/hm4065.png', False, False)
    t2 = time.time()
    merged = LAND.get_heightmap_data(ls, '')
    t3 = time.time()
    proxies = [a for a in EAS.get_all_level_actors() if isinstance(a, unreal.LandscapeStreamingProxy)]
    LES.save_current_level()
    t4 = time.time()
    files = glob.glob(W + '/PyProbe/Content/__ExternalActors__/Probe/Maps/L_Big/**/*.uasset', recursive=True)
    size = sum(os.path.getsize(f) for f in files) + os.path.getsize(W + '/PyProbe/Content/Probe/Maps/L_Big.umap')
    exp = json.load(open(W + '/data/hm4065.json'))['probe_heights_m']
    res = LAND.get_landscape_resolution(ls)
    got = {k: round(merged[int(k.split(',')[1]) * res.x + int(k.split(',')[0])] / 100, 2) for k in exp}
    return {'sec_create': round(t1 - t0, 1), 'sec_import': round(t2 - t1, 1), 'sec_merge_read': round(t3 - t2, 1), 'sec_save': round(t4 - t3, 1),
            'resolution': [res.x, res.y], 'size_km': round((res.x - 1) * 2.0 / 1000, 2), 'proxies': len(proxies),
            'files': len(files), 'disk_mb': round(size / 1e6, 1), 'expected_m': {k: round(v, 2) for k, v in exp.items()}, 'merged_m': got,
            'bounds': str(ls.get_loaded_bounds())}

@step('skeletal_mesh_actor_with_anim')
def _():
    skm = unreal.load_asset('/Game/Probe/Robot/SK_ProbeBot')
    seq = unreal.load_asset('/Game/Probe/Robot/SK_ProbeBot_Anim')
    a = EAS.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 3000))
    c = a.skeletal_mesh_component
    c.set_skinned_asset_and_update(skm)
    c.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    c.set_animation(seq)
    return {'actor': a.get_class().get_name(), 'mesh': c.get_skinned_asset().get_name(),
            'mode': str(c.get_animation_mode())}

save('t05_extras')
