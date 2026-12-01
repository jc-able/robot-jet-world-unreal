import bpy, sys, json, collections
sc = bpy.context.scene
print('SCENE', sc.name, sc.render.fps, sc.render.fps_base, sc.frame_start, sc.frame_end)
def walk(c, d=0):
    objs = list(c.objects)
    types = collections.Counter(o.type for o in objs)
    print('  '*d + 'COLL', c.name, len(objs), dict(types))
    for ch in c.children: walk(ch, d+1)
walk(sc.collection)
emp = [o for o in bpy.data.objects if o.type=='EMPTY']
print('EMPTIES', len(emp), [o.name for o in emp][:40])
meshes = [o for o in bpy.data.objects if o.type=='MESH']
o = meshes[0]
print('MESH0', o.name, o.parent.name if o.parent else None, o.parent_type, list(o.keys()), o.animation_data and o.animation_data.action and o.animation_data.action.name)
for o in meshes[:3]+meshes[-3:]:
    ad = o.animation_data
    print('M', o.name, 'par', o.parent and o.parent.name, 'props', {k:(str(o[k])[:60]) for k in o.keys()}, 'mods', [m.type for m in o.modifiers], 'mats', [m.name for m in o.data.materials][:3], 'nv', len(o.data.vertices))
    if ad and ad.action:
        a = ad.action
        try:
            fcs = [ (fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in a.fcurves][:8]
        except Exception as e:
            fcs = str(e)
        print('   action', a.name, a.frame_range[:], fcs)
for o in emp[:4]:
    ad = o.animation_data
    print('E', o.name, 'par', o.parent and o.parent.name, {k:(str(o[k])[:60]) for k in o.keys()}, ad and ad.action and (ad.action.name, ad.action.frame_range[:]))
cams = [o.name for o in bpy.data.objects if o.type=='CAMERA']; print('CAMS', cams)
print('ACTIONS', len(bpy.data.actions), 'MATS', len(bpy.data.materials), [m.name for m in bpy.data.materials][:20])
print('SCENEKEYS', {k:str(sc[k])[:200] for k in sc.keys()})
