import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# Headless Blender: build a small rigid-part robot rig that mirrors the real one (rigid parts, each 100 % on one bone),
# two actions, an animated custom property, and export (1) mesh+armature+Run anim, (2) armature-only Fold anim.
import bpy, math, os, sys
from mathutils import Vector, Quaternion
OUT = f'{RJ_ROOT}/Tools/reference/ue_python/fbx'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 25
# armature
arm_data = bpy.data.armatures.new('ProbeBotRig')
arm = bpy.data.objects.new('Armature', arm_data)
sc.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
B = {}
def bone(name, head, tail, parent=None):
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    if parent: b.parent = B[parent]
    B[name] = b
bone('root', (0, 0, 0), (0, 0.3, 0))
bone('RIG_PELVIS', (0, 0, 1.0), (0, 0, 1.2), 'root')
bone('RIG_TORSO', (0, 0, 1.2), (0, 0, 1.7), 'RIG_PELVIS')
bone('RIG_HEAD', (0, 0, 1.7), (0, 0, 2.0), 'RIG_TORSO')
bone('RIG_UPPERARM_L', (0.35, 0, 1.6), (0.35, 0, 1.2), 'RIG_TORSO')
bone('RIG_UPPERARM_R', (-0.35, 0, 1.6), (-0.35, 0, 1.2), 'RIG_TORSO')
bone('RIG_THIGH_L', (0.15, 0, 1.0), (0.15, 0, 0.5), 'RIG_PELVIS')
bone('RIG_THIGH_R', (-0.15, 0, 1.0), (-0.15, 0, 0.5), 'RIG_PELVIS')
bone('RIG_WING_L', (0.2, 0.1, 1.5), (0.6, 0.3, 1.5), 'RIG_TORSO')
bpy.ops.object.mode_set(mode='OBJECT')
# rigid parts: box per bone, one vertex group at weight 1
import bmesh
def part(name, bone_name, center, size):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) + Vector(center)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    vg = ob.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    mod = ob.modifiers.new('Armature', 'ARMATURE'); mod.object = arm
    ob.parent = arm
    mat = bpy.data.materials.get('M_' + bone_name.split('_')[1]) or bpy.data.materials.new('M_' + bone_name.split('_')[1])
    me.materials.append(mat)
    return ob
parts = [part('pelvis_plate', 'RIG_PELVIS', (0, 0, 1.1), (0.4, 0.25, 0.2)),
         part('chest_block', 'RIG_TORSO', (0, 0, 1.45), (0.5, 0.3, 0.45)),
         part('head_box', 'RIG_HEAD', (0, 0, 1.85), (0.25, 0.25, 0.28)),
         part('arm_l', 'RIG_UPPERARM_L', (0.35, 0, 1.4), (0.12, 0.12, 0.45)),
         part('arm_r', 'RIG_UPPERARM_R', (-0.35, 0, 1.4), (0.12, 0.12, 0.45)),
         part('leg_l', 'RIG_THIGH_L', (0.15, 0, 0.75), (0.15, 0.15, 0.5)),
         part('leg_r', 'RIG_THIGH_R', (-0.15, 0, 0.75), (0.15, 0.15, 0.5)),
         part('wing_l', 'RIG_WING_L', (0.4, 0.2, 1.5), (0.4, 0.05, 0.25))]
# actions
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
for pb in arm.pose.bones:
    pb.rotation_mode = 'QUATERNION'
arm.pose.bones['RIG_TORSO']['fade'] = 0.0
def key_action(name, fn):
    act = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = act
    for f in range(1, 26):
        fn(f)
        for pb in arm.pose.bones:
            pb.keyframe_insert('location', frame=f)
            pb.keyframe_insert('rotation_quaternion', frame=f)
        arm.pose.bones['RIG_TORSO'].keyframe_insert('["fade"]', frame=f)
    act.use_fake_user = True
    return act
def run_pose(f):
    t = (f - 1) / 24.0
    s = math.sin(t * 2 * math.pi)
    P = arm.pose.bones
    P['root'].location = Vector((0, t * 2.0, 0))       # bone-local Y = forward along root bone
    P['RIG_THIGH_L'].rotation_quaternion = Quaternion((1, 0, 0), 0.6 * s)
    P['RIG_THIGH_R'].rotation_quaternion = Quaternion((1, 0, 0), -0.6 * s)
    P['RIG_UPPERARM_L'].rotation_quaternion = Quaternion((1, 0, 0), -0.5 * s)
    P['RIG_UPPERARM_R'].rotation_quaternion = Quaternion((1, 0, 0), 0.5 * s)
    P['RIG_TORSO'].rotation_quaternion = Quaternion((0, 1, 0), 0.15 * s)   # core rotation
    P['RIG_TORSO']['fade'] = 0.0
def fold_pose(f):
    t = (f - 1) / 24.0
    P = arm.pose.bones
    P['root'].location = Vector((0, 0, 0))
    for n in ['RIG_THIGH_L', 'RIG_THIGH_R', 'RIG_TORSO']:
        P[n].rotation_quaternion = Quaternion((1, 0, 0, 0))
    P['RIG_UPPERARM_L'].rotation_quaternion = Quaternion((0, 1, 0), -1.4 * t)
    P['RIG_UPPERARM_R'].rotation_quaternion = Quaternion((0, 1, 0), 1.4 * t)
    P['RIG_WING_L'].rotation_quaternion = Quaternion((0, 0, 1), 1.2 * t)
    P['RIG_TORSO']['fade'] = t
run = key_action('Run', run_pose)
fold = key_action('Fold', fold_pose)
bpy.ops.object.mode_set(mode='OBJECT')
common = dict(use_selection=True, add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
              bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
              use_custom_props=True, axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_UNITS',
              primary_bone_axis='Y', secondary_bone_axis='X', use_armature_deform_only=False, mesh_smooth_type='FACE')
# export 1: mesh + armature + Run
arm.animation_data.action = run
bpy.ops.object.select_all(action='DESELECT')
arm.select_set(True)
for p in parts: p.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'SK_ProbeBot.fbx'), object_types={'ARMATURE', 'MESH'}, **common)
# export 2: armature only + Fold
arm.animation_data.action = fold
bpy.ops.object.select_all(action='DESELECT')
arm.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'A_ProbeBot_Fold.fbx'), object_types={'ARMATURE'}, **common)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'probe_bot.blend'))
print('PROBE_FBX_DONE', os.listdir(OUT))
