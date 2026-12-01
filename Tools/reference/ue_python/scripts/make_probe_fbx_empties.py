import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# Headless Blender: the master.blend structure in miniature -- NO armature: animated EMPTIES (RIG_*) with rigid mesh parts
# object-parented to them, plus a part with its own keys. Exported as one FBX with object animation baked.
import bpy, math, os
from mathutils import Vector, Quaternion
OUT = f'{RJ_ROOT}/Tools/reference/ue_python/fbx'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 25
def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e.empty_display_type = 'PLAIN_AXES'
    if parent:
        e.parent = parent
    e.location = Vector(loc)
    e.rotation_mode = 'QUATERNION'
    return e
import bmesh
def part(name, parent, center_world, size):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    ob.location = Vector(center_world)
    ob.rotation_mode = 'QUATERNION'
    mat = bpy.data.materials.get('M_' + parent.name) or bpy.data.materials.new('M_' + parent.name)
    me.materials.append(mat)
    return ob
W_ = empty('RIG_WORLD', (0, 0, 0))
T = empty('RIG_TORSO', (0, 0, 1.2), W_)
H = empty('RIG_HEAD', (0, 0, 0.5), T)
AL = empty('RIG_UPPERARM_L', (0.35, 0, 0.4), T)
AR = empty('RIG_UPPERARM_R', (-0.35, 0, 0.4), T)
TL = empty('RIG_THIGH_L', (0.15, 0, -0.2), T)
TR = empty('RIG_THIGH_R', (-0.15, 0, -0.2), T)
bpy.context.view_layer.update()
parts = [part('chest', T, (0, 0, 1.45), (0.5, 0.3, 0.45)), part('head', H, (0, 0, 1.85), (0.25, 0.25, 0.28)),
         part('arm_l', AL, (0.35, 0, 1.4), (0.12, 0.12, 0.45)), part('arm_r', AR, (-0.35, 0, 1.4), (0.12, 0.12, 0.45)),
         part('leg_l', TL, (0.15, 0, 0.75), (0.15, 0.15, 0.5)), part('leg_r', TR, (-0.15, 0, 0.75), (0.15, 0.15, 0.5)),
         part('wing_panel', T, (0.4, 0.2, 1.5), (0.4, 0.05, 0.25))]
wing = parts[-1]
wing['fade'] = 1.0
for f in range(1, 26):
    t = (f - 1) / 24.0
    s = math.sin(t * 2 * math.pi)
    W_.location = Vector((0, -t * 2.0, 0))
    TL.rotation_quaternion = Quaternion((1, 0, 0), 0.6 * s)
    TR.rotation_quaternion = Quaternion((1, 0, 0), -0.6 * s)
    AL.rotation_quaternion = Quaternion((1, 0, 0), -0.5 * s)
    AR.rotation_quaternion = Quaternion((1, 0, 0), 0.5 * s)
    T.rotation_quaternion = Quaternion((0, 0, 1), 0.15 * s)
    wing.location = Vector((0.4, 0.2 + 0.3 * t, 1.5))       # a part with its OWN keys (slides out)
    wing.scale = Vector((1, 1, 1)) * (1.0 - 0.5 * t)
    wing['fade'] = 1.0 - t
    for e in [W_, TL, TR, AL, AR, T]:
        e.keyframe_insert('location', frame=f); e.keyframe_insert('rotation_quaternion', frame=f)
    wing.keyframe_insert('location', frame=f); wing.keyframe_insert('scale', frame=f); wing.keyframe_insert('["fade"]', frame=f)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'SK_ProbeBot_Empties.fbx'), use_selection=True, object_types={'EMPTY', 'MESH'},
                         bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0, use_custom_props=True,
                         axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_UNITS', mesh_smooth_type='FACE')
print('PROBE_FBX2_DONE', os.listdir(OUT))
