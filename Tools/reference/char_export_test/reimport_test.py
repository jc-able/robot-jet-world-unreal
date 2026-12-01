"""Round-trip check in a FRESH factory-startup Blender: import the exported FBX, compare every part's evaluated world
vertices with the master's (master_verts_f<frame>.npz), check hidden parts are collapsed, render the same frames with the
same camera/Workbench settings as the master pass.
  Blender -b --factory-startup --python reimport_test.py -- <fbx> <tag>"""
import bpy, json, os, sys, time, math
import numpy as np
from mathutils import Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:]
FBX, TAG = argv[0], argv[1]
FRAMES = [445, 452, 455, 470]
rep = {"fbx": FBX, "tag": TAG}
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
t = time.time()
res = bpy.ops.import_scene.fbx(filepath=FBX, use_anim=True, automatic_bone_orientation=False, ignore_leaf_bones=False,
                               use_custom_normals=True, use_image_search=False, anim_offset=0.0)
rep["import_s"] = round(time.time() - t, 2)
rep["import_result"] = list(res)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
meshes = sorted([o for o in sc.objects if o.type == "MESH"], key=lambda o: o.name)
rep["armature"] = {"name": arm.name, "bones": len(arm.data.bones), "scale": list(arm.scale),
                   "root_bones": [b.name for b in arm.data.bones if b.parent is None],
                   "action": arm.animation_data.action.name if arm.animation_data and arm.animation_data.action else None,
                   "frame_range": list(arm.animation_data.action.frame_range) if arm.animation_data and arm.animation_data.action else None}
rep["meshes"] = {m.name: {"verts": len(m.data.vertices), "vgroups": len(m.vertex_groups), "parent": m.parent.name if m.parent else None,
                          "scale": [round(x, 5) for x in m.scale], "materials": len(m.data.materials),
                          "shape_keys": [k.name for k in m.data.shape_keys.key_blocks] if m.data.shape_keys else []} for m in meshes}
# vertex -> part (vertex group) membership
member = {}
for m in meshes:
    vg_names = {vg.index: vg.name for vg in m.vertex_groups}
    idx = {}
    for v in m.data.vertices:
        gs = [g for g in v.groups if g.weight > 0.5]
        if len(gs) != 1:
            idx.setdefault("__bad__", []).append(v.index)
            continue
        idx.setdefault(vg_names[gs[0].group], []).append(v.index)
    member[m.name] = {k: np.array(v) for k, v in idx.items()}
rep["bad_weight_verts"] = sum(len(member[m].get("__bad__", [])) for m in member)
cams = json.load(open(os.path.join(HERE, "cams.json")))
cam_d = bpy.data.cameras.new("CAM_TEST"); cam_d.lens = 50.0; cam_d.sensor_width = 36.0
cam = bpy.data.objects.new("CAM_TEST", cam_d); sc.collection.objects.link(cam); sc.camera = cam
try:
    sc.render.engine = "BLENDER_WORKBENCH"
except TypeError as ex:
    print("engine", ex)
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 520, 390, 100
sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (0.72, 0.72, 0.72)
sh.show_shadows = False; sh.show_cavity = False; sh.show_object_outline = False; sh.show_backface_culling = False
try:
    sh.studio_light = "Default"
except Exception as ex:
    print("studio_light", ex)
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.render.use_motion_blur = False; sc.render.use_compositing = False; sc.render.use_sequencer = False
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.0; sc.view_settings.gamma = 1.0
rep["frames"] = {}
for f in FRAMES:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    W = {}
    for m in meshes:
        ev = m.evaluated_get(dg); me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        M = np.array(ev.matrix_world)
        W[m.name] = co @ M[:3, :3].T + M[:3, 3]
        ev.to_mesh_clear()
    mv = np.load(os.path.join(HERE, f"master_verts_f{f}.npz"))
    vis = json.load(open(os.path.join(HERE, f"master_vis_f{f}.json")))
    worst_vis, worst_name, n_vis, n_hid, hid_bad, cnt_mismatch, worst_hidden_extent = 0.0, None, 0, 0, [], [], 0.0
    errs = []
    for m in meshes:
        for name, ids in member[m.name].items():
            if name == "__bad__":
                continue
            ref = mv[name]
            got = W[m.name][ids]
            if len(ref) != len(got):
                cnt_mismatch.append(name); continue
            if vis[name]:
                e = float(np.linalg.norm(ref - got, axis=1).max())
                errs.append(e); n_vis += 1
                if e > worst_vis:
                    worst_vis, worst_name = e, name
            else:
                n_hid += 1
                ext = float(np.linalg.norm(got.max(0) - got.min(0)))
                worst_hidden_extent = max(worst_hidden_extent, ext)
                if ext > 0.01:
                    hid_bad.append((name, round(ext, 4)))
    rep["frames"][f] = {"visible_parts": n_vis, "hidden_parts": n_hid, "max_vertex_error_m": worst_vis, "worst_part": worst_name,
                        "mean_part_max_error_m": float(np.mean(errs)) if errs else None,
                        "hidden_parts_not_collapsed(>1cm)": hid_bad[:10], "n_hidden_not_collapsed": len(hid_bad),
                        "largest_hidden_extent_m": worst_hidden_extent, "vertex_count_mismatch": cnt_mismatch[:10]}
    c = cams[str(f)]
    cam.location = Vector(c["loc"]); cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = Quaternion(c["quat"])
    sc.render.filepath = os.path.join(HERE, f"reimport_{TAG}_f{f}.png")
    bpy.ops.render.render(write_still=True)
# NoseBend value check
rob = next((m for m in meshes if m.data.shape_keys), None)
if rob:
    kb = rob.data.shape_keys.key_blocks.get("NoseBend")
    vals = {}
    for f in (452, 453, 454, 455, 456, 457):
        sc.frame_set(f); vals[f] = round(kb.value, 4)
    rep["nosebend_values"] = vals
json.dump(rep, open(os.path.join(HERE, f"reimport_report_{TAG}.json"), "w"), indent=1, default=str)
print("REIMPORT_DONE", json.dumps(rep["frames"], default=str))
