"""Headless Blender (--factory-startup): far_mesh.npz -> SourceArt/world/far/SM_FarTerrain_<cx>_<cy>.fbx, one per chunk
(called by far_terrain.py; writes only the FBX files). Mesh in FBX file space (= UE (x, -y, z) m), pivot at the world
origin, triangles, smooth shading, LINEAR float vertex colours 'Col'."""
import os
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
src, outdir = argv[0], argv[1]
d = np.load(src)
P, F, C, K = d["P"], d["F"], d["C"], d["K"]
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
mat = bpy.data.materials.new("M_FarTerrain")
n_ok = 0
for k in np.unique(K):
    name = f"SM_FarTerrain_{k // 100}_{k % 100}"
    Fk = F[K == k]
    used = np.unique(Fk)
    remap = -np.ones(len(P), np.int64)
    remap[used] = np.arange(len(used))
    Fk = remap[Fk]
    # quads -> 2 triangles each (split along the shorter... fixed diagonal 0-2)
    T = np.concatenate([Fk[:, [0, 1, 2]], Fk[:, [0, 2, 3]]], 0)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(used))
    me.vertices.foreach_set("co", P[used].ravel())
    nf = len(T)
    me.loops.add(nf * 3)
    me.loops.foreach_set("vertex_index", T.ravel().astype(np.int32))
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(nf, 3, np.int32))
    me.update(calc_edges=True)
    me.validate(verbose=False)
    me.polygons.foreach_set("use_smooth", np.ones(nf, bool))
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", C[used].ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(outdir, name + ".fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             global_scale=1.0, mesh_smooth_type="FACE", use_mesh_modifiers=False, colors_type="LINEAR",
                             use_triangles=True, bake_space_transform=False, add_leaf_bones=False, path_mode="AUTO",
                             embed_textures=False, use_custom_props=False, use_tspace=False)
    bpy.data.objects.remove(ob, do_unlink=True)
    n_ok += 1
print("FAR_FBX_OK", n_ok, "chunks", outdir)
