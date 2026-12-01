"""car_rest.py (lambo_p2) - the REAL car robot parts (06_parts/robot/parts.glb, copied to chain_copy/robot_parts.glb) in the
chain frame (robot stage: -90 deg about Z, 1.0 tall, centred on its bbox; forward -Y, up +Z, left +X), grouped by the copied
chain membership, one joined object per group (origin = chain origin, materials kept). Also the jet's robot stage (43) from
its chain fitdata tris (grey, one object per group). Writes SourceArt/car/p2_retarget/work/rest.blend + rest.npz.
  memgate.py run --need 3 -- Blender -b --factory-startup --python car_rest.py
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, os, sys, json
sys.dont_write_bytecode = True
import numpy as np
from mathutils import Matrix

P2 = f"{RJ_ROOT}/SourceArt/car/p2_retarget"
CC = os.path.join(P2, "chain_copy")
WORK = os.path.join(P2, "work")
JETFIT = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain/fitdata")
os.makedirs(WORK, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
mem = json.load(open(os.path.join(CC, "blockout/robot_part_membership.json")))
group_of = {p: g for g, ps in mem.items() for p in ps}
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(CC, "robot_parts.glb"))
new = [o for o in bpy.data.objects if o not in before]
meshes = [o for o in new if o.type == "MESH"]
rep = {"imported_meshes": len(meshes), "materials": len(bpy.data.materials), "images": len(bpy.data.images)}
# rename like import_raw.py: CR_<trailing digits of the Tripo name, 3 digits>
for o in meshes:
    num = int("".join(ch for ch in o.name.split("_")[-1].split(".")[0] if ch.isdigit()))
    o.name = f"CR_{num:03d}"
bpy.context.view_layer.update()
# chain transform: Rz(-90) of the world (as imported), then the robot report says scale 1.0, translation 0
T = Matrix.Rotation(-np.pi / 2, 4, "Z")
for o in meshes:
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = T @ mw
bpy.context.view_layer.update()
# bake transforms into the mesh data (chain coordinates)
for o in meshes:
    o.data = o.data.copy() if o.data.users > 1 else o.data
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
for o in new:
    if o.type != "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
allv = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in meshes])
rep["bbox"] = [allv.min(0).round(4).tolist(), allv.max(0).round(4).tolist()]
# compare with the chain's tris_43 (same frame?)
tr = np.load(os.path.join(CC, "blockout/chain/fitdata/tris_43.npz"))
rep["tris43_bbox"] = [tr["V"].min(0).round(4).tolist(), tr["V"].max(0).round(4).tolist()]
names = [str(n) for n in tr["part_names"]]
worst = 0.0
for k, nm in enumerate(names):
    o = bpy.data.objects.get(nm)
    if o is None:
        rep.setdefault("missing", []).append(nm); continue
    f = np.where(tr["face_part"] == k)[0]
    vi = np.unique(tr["F"][f].ravel())
    a = tr["V"][vi]; b = np.array([v.co[:] for v in o.data.vertices])
    worst = max(worst, float(np.abs(a.min(0) - b.min(0)).max()), float(np.abs(a.max(0) - b.max(0)).max()))
rep["part_bbox_vs_tris43_max"] = worst
unassigned = [o.name for o in meshes if o.name not in group_of]
rep["unassigned"] = unassigned
# join per group
col = bpy.data.collections.new("CAR"); bpy.context.scene.collection.children.link(col)
GV = {}
for g, ps in mem.items():
    objs = [bpy.data.objects[p] for p in ps]
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "CAR_" + g; ob.data.name = ob.name
    GV[g] = np.array([v.co[:] for v in ob.data.vertices])
for o in [o for o in bpy.data.objects if o.name.startswith("CR_")]:
    bpy.data.objects.remove(o, do_unlink=True)
# jet robot stage 43 (grey) from its chain tris
jr = json.load(open(os.path.join(JETFIT, "rig.json")))
jt = np.load(os.path.join(JETFIT, "tris_43.npz"))
jgroup_of = {p: g for g, ps in jr["groups"].items() for p in ps}
jnames = [str(n) for n in jt["part_names"]]
jcol = bpy.data.collections.new("JET"); bpy.context.scene.collection.children.link(jcol)
JV = {}
mat = bpy.data.materials.new("JET_grey"); mat.use_nodes = True
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.42, 0.44, 0.47, 1); bsdf.inputs["Metallic"].default_value = 0.6
bsdf.inputs["Roughness"].default_value = 0.45
fg = np.array([jgroup_of.get(jnames[i], "?") for i in jt["face_part"]])
rep["jet_unassigned_faces"] = int((fg == "?").sum())
for g in jr["groups"]:
    f = jt["F"][fg == g]
    vi, inv = np.unique(f.ravel(), return_inverse=True)
    V = jt["V"][vi]; F = inv.reshape(-1, 3)
    me = bpy.data.meshes.new("JET_" + g); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new("JET_" + g, me); jcol.objects.link(ob)
    JV[g] = V
rep["jet_bbox"] = [jt["V"].min(0).round(4).tolist(), jt["V"].max(0).round(4).tolist()]
rep["car_group_verts"] = {g: len(v) for g, v in GV.items()}
np.savez(os.path.join(WORK, "rest.npz"), **{"car__" + g: v for g, v in GV.items()}, **{"jet__" + g: v for g, v in JV.items()})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "rest.blend"), compress=True)
json.dump(rep, open(os.path.join(WORK, "rest_report.json"), "w"), indent=1)
print("REST", json.dumps(rep)[:3000])
