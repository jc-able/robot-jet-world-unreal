import bpy
for im in bpy.data.images: print(im.name, im.packed_file is not None, im.filepath, im.size[:])
m = bpy.data.materials[0]
for n in m.node_tree.nodes:
    print(n.type, n.name, getattr(n, 'attribute_name', ''), getattr(n,'attribute_type',''))
print('blend_method', getattr(m, 'blend_method', None), getattr(m, 'surface_render_method', None))
