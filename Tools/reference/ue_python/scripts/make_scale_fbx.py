import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# Scale test at the real character's size: 17 animated empties + 680 rigid mesh parts (~100 verts each, ~68k verts),
# every part with its OWN location/rotation/scale keys, 600 frames @ 24 fps. Exported as an object hierarchy (no armature).
import bpy, math, os, time, random
from mathutils import Vector, Quaternion, Euler
OUT = f'{RJ_ROOT}/Tools/reference/ue_python/fbx'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
NF = 600
sc.frame_start, sc.frame_end = 1, NF
random.seed(3)
t0 = time.time()
def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e)
    if parent: e.parent = parent
    e.location = Vector(loc); e.rotation_mode = 'QUATERNION'
    return e
root = empty('RIG_WORLD', (0, 0, 0))
torso = empty('RIG_TORSO', (0, 0, 1.2), root)
joints = [torso] + [empty('RIG_J%02d' % i, (random.uniform(-.5, .5), random.uniform(-.3, .3), random.uniform(-1, .8)), torso) for i in range(15)]
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.05)
proto = bpy.context.active_object; me = proto.data; bpy.data.objects.remove(proto)
mats = [bpy.data.materials.new('M_Stage%d' % i) for i in range(8)]
parts = []
for i in range(680):
    ob = bpy.data.objects.new('part_%03d' % i, me.copy()); sc.collection.objects.link(ob)
    ob.data.materials.append(mats[i % 8])
    ob.parent = joints[i % len(joints)]
    ob.location = Vector((random.uniform(-.3, .3), random.uniform(-.3, .3), random.uniform(-.3, .3)))
    ob.rotation_mode = 'QUATERNION'
    parts.append(ob)
print('built', time.time() - t0)
# keys: write fcurves directly (fast) instead of keyframe_insert per frame
def key_obj(ob, fn):
    ob.animation_data_create()
    act = bpy.data.actions.new(ob.name + '_act'); ob.animation_data.action = act
    for path, n in (('location', 3), ('rotation_quaternion', 4), ('scale', 3)):
        for idx in range(n):
            ob.keyframe_insert(path, index=idx, frame=1)
    # fill keys through the keyframe API in bulk (layered actions in Blender 5.x: use the slot's channelbag)
    cb = None
    for layer in act.layers:
        for strip in layer.strips:
            for c in strip.channelbags:
                cb = c
    fcs = {(fc.data_path, fc.array_index): fc for fc in cb.fcurves}
    vals = [fn(f) for f in range(1, NF + 1)]
    for (path, idx), fc in fcs.items():
        fc.keyframe_points.clear()
        fc.keyframe_points.add(NF)
        co = []
        for k, v in enumerate(vals):
            loc, rot, scl = v
            val = {'location': loc, 'rotation_quaternion': rot, 'scale': scl}[path][idx]
            co += [k + 1, val]
        fc.keyframe_points.foreach_set('co', co)
        fc.keyframe_points.foreach_set('interpolation', [1] * NF)   # LINEAR
        fc.update()
for j, e in enumerate(joints):
    base = e.location.copy(); ph = j * 0.37
    key_obj(e, lambda f, base=base, ph=ph: (base, Quaternion((1, 0, 0), 0.4 * math.sin(f / 12.0 + ph)), Vector((1, 1, 1))))
base_r = root.location.copy()
key_obj(root, lambda f: (Vector((0, -f * 0.05, 0)), Quaternion((1, 0, 0, 0)), Vector((1, 1, 1))))
for i, ob in enumerate(parts):
    base = ob.location.copy(); ph = i * 0.11
    key_obj(ob, lambda f, base=base, ph=ph: (base + Vector((0, 0, 0.05 * math.sin(f / 20.0 + ph))),
                                             Quaternion((0, 0, 1), 0.3 * math.sin(f / 30.0 + ph)),
                                             Vector((1, 1, 1)) * (1.0 if (f // 100 + i) % 7 else 0.001)))
print('keyed', time.time() - t0)
bpy.ops.object.select_all(action='SELECT')
t1 = time.time()
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'SK_Scale680.fbx'), use_selection=True, object_types={'EMPTY', 'MESH'},
                         bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
                         axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_UNITS', mesh_smooth_type='FACE')
print('PROBE_SCALE_DONE export_sec', round(time.time() - t1, 1), 'total', round(time.time() - t0, 1),
      'verts', sum(len(p.data.vertices) for p in parts), os.path.getsize(os.path.join(OUT, 'SK_Scale680.fbx')))
