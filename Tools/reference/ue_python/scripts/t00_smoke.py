import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys
exec(open(f'{RJ_ROOT}/Tools/reference/ue_python/scripts/pu.py').read())

@step('engine')
def _():
    return {'engine': unreal.SystemLibrary.get_engine_version(), 'python': sys.version,
            'is_cmdlet': True}

NAMES = ['LandscapeEditorSubsystem', 'LevelEditorSubsystem', 'EditorLevelLibrary', 'EditorActorSubsystem',
         'UnrealEditorSubsystem', 'EditorAssetLibrary', 'EditorAssetSubsystem', 'AssetToolsHelpers', 'AssetImportTask',
         'InterchangeManager', 'InterchangeGenericAssetsPipeline', 'InterchangePipelineStackOverride', 'InterchangeSourceData',
         'ImportAssetParameters', 'InterchangeGenericMeshPipeline', 'InterchangeGenericAnimationPipeline',
         'InterchangeGenericCommonMeshesProperties', 'InterchangeGenericCommonSkeletalMeshesAndAnimationsProperties',
         'InterchangeGenericMaterialPipeline', 'InterchangeGenericTexturePipeline', 'FbxImportUI',
         'AnimationLibrary', 'AnimSequence', 'Skeleton', 'SkeletalMesh', 'SkeletalMeshEditorSubsystem',
         'MaterialEditingLibrary', 'MaterialFactoryNew', 'MaterialInstanceConstantFactoryNew', 'Material', 'MaterialInstanceConstant',
         'InputAction', 'InputMappingContext', 'EnhancedActionKeyMapping', 'InputAction_Factory', 'InputMappingContext_Factory',
         'NiagaraSystem', 'NiagaraSystemFactoryNew', 'NiagaraComponent', 'ToolsetRegistry',
         'SubobjectDataSubsystem', 'HierarchicalInstancedStaticMeshComponent', 'InstancedStaticMeshComponent',
         'StaticMeshEditorSubsystem', 'WorldPartition', 'WorldPartitionBlueprintLibrary', 'WorldFactory',
         'SkyAtmosphere', 'VolumetricCloud', 'DirectionalLight', 'SkyLight', 'ExponentialHeightFog', 'PostProcessVolume',
         'Landscape', 'LandscapeProxy', 'LandscapeStreamingProxy', 'LandscapeLayerInfoObject', 'MaterialExpressionLandscapeLayerBlend',
         'MaterialExpressionLandscapeLayerCoords', 'DataLayerEditorSubsystem', 'WorldPartitionEditorLoaderAdapter']
@step('api_dump')
def _():
    d = {}
    missing = []
    for n in NAMES:
        c = getattr(unreal, n, None)
        if c is None:
            missing.append(n); continue
        d[n] = sorted(x for x in dir(c) if not x.startswith('_'))
    with open(W + '/data/api_dump.json', 'w') as f:
        json.dump(d, f, indent=0)
    return {'missing': missing, 'found': len(d)}

@step('cvars')
def _():
    out = {}
    for n in ['r.DynamicGlobalIlluminationMethod', 'r.ReflectionMethod', 'r.Shadow.Virtual.Enable', 'r.AntiAliasingMethod',
              'r.GenerateMeshDistanceFields', 'r.Nanite.ProjectEnabled', 'r.AllowStaticLighting', 'r.Lumen.HardwareRayTracing',
              'r.RayTracing']:
        try:
            out[n] = unreal.SystemLibrary.get_console_variable_int_value(n)
        except Exception as e:
            out[n] = repr(e)
    return out

@step('toolset_registry')
def _():
    TR = unreal.ToolsetRegistry
    r = {'available': TR.is_available(), 'niagara_registered': TR.is_toolset_registered('NiagaraToolsets.NiagaraToolset_System')}
    return r

save('t00_smoke')
