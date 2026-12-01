import bpy, numpy as np, json
from mathutils import Matrix
sc = bpy.context.scene
def fcs(a):
    out=[]
    for l in a.layers:
        for s in l.strips:
            for cb in s.channelbags:
                for fc in cb.fcurves: out.append((fc.data_path, fc.array_index, len(fc.keyframe_points), fc.keyframe_points[0].co[0], fc.keyframe_points[-1].co[0]))
    return out
R = {o.name:o for o in bpy.data.objects if o.name.startswith('RIG_')}
print('PARENTS', {n:(o.parent.name if o.parent else None) for n,o in R.items()})
print('RIG_WORLD anim', R['RIG_WORLD'].animation_data)
print('RIG_TORSO fcs', fcs(R['RIG_TORSO'].animation_data.action)[:12])
m = bpy.data.objects['C1_002']; print('C1_002 fcs', fcs(m.animation_data.action))
r0 = [o for o in bpy.data.objects if o.type=='MESH' and o.get('stage')=='43'][0]
print('robot mesh', r0.name, r0.parent.name, 'fcs', fcs(r0.animation_data.action) if r0.animation_data and r0.animation_data.action else None)
print(' mpi', [list(map(lambda x: round(x,4), r)) for r in r0.matrix_parent_inverse])
print(' rest_mw', np.round(np.array(r0['rest_mw']),4).reshape(4,4).tolist(), 'chain_mw', np.round(np.array(r0['chain_mw']),4).reshape(4,4).tolist())
for f in (1, 11, 23, 43, 59, 94, 103):
    sc.frame_set(f)
    W = R['RIG_WORLD'].matrix_world; T = R['RIG_TORSO'].matrix_world
    print('F', f, 'WORLD t', np.round(np.array(W.translation),4), 'rot', np.round(np.degrees(W.to_euler()),2), 'sc', np.round(np.array(W.to_scale()),4), '| TORSO t', np.round(np.array(T.translation),4), np.round(np.degrees(T.to_euler()),2))
    vis = {}
    for o in bpy.data.objects:
        if o.type=='MESH' and o.get('stage'):
            if not o.hide_render and o.get('fade',0)>-1:
                pass
    st = {}
    for o in bpy.data.objects:
        if o.type=='MESH' and o.get('stage'):
            st.setdefault(o['stage'], []).append(round(float(o['fade']),2))
    print('   fade', {k:(min(v),max(v)) for k,v in st.items()}, 'hide', {k: sum(1 for o in bpy.data.objects if o.type=='MESH' and o.get('stage')==k and o.hide_render) for k in st})
sc.frame_set(11)
dg = bpy.context.evaluated_depsgraph_get()
V=[]
for o in bpy.data.objects:
    if o.type=='MESH' and o.get('stage')=='43':
        M = np.array(o.matrix_world); v = np.array([x.co for x in o.data.vertices]); V.append(v@M[:3,:3].T+M[:3,3])
V=np.concatenate(V); print('robot@11 bbox', V.min(0).round(3), V.max(0).round(3))
print('mats on robot', set(s.material.name for o in bpy.data.objects if o.type=='MESH' and o.get('stage')=='43' for s in o.material_slots))
print('CAM', [(c.name, c.data.type, round(c.data.ortho_scale,3)) for c in bpy.data.objects if c.type=='CAMERA'])
print('mats', [(m.name, m.use_nodes, [n.type for n in m.node_tree.nodes] if m.node_tree else None) for m in bpy.data.materials])
