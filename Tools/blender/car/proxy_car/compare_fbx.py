"""compare_fbx.py - prove two FBX exports are the same apart from header time stamps. Factory Blender, never saves:
  Blender -b --factory-startup --python compare_fbx.py -- <out.json> <a.fbx> <b.fbx> [<a2.fbx> <b2.fbx> ...] [--import]
1. Tree diff (io_scene_fbx.parse_fbx): every element and property compared; the header fields that hold the export time
   (CreationTime, CreationTimeStamp, FileId and the SceneInfo/Original|LastSaved DateTime_GMT, "file name" properties) are
   listed separately as "ignored".  Numeric arrays are compared exactly, then by max abs difference.
2. With --import (character files): import both into one fresh scene (anim_offset 0) and compare bone names + order,
   bone matrix_local (bind, cm after the importer's unit handling), parent names, use_deform, mesh vertex positions,
   vertex groups, material slots and shape keys."""
import bpy, json, sys, os, time
import numpy as np
import io_scene_fbx.parse_fbx as pf

A = sys.argv[sys.argv.index("--") + 1:]
DO_IMPORT = "--import" in A
A = [a for a in A if a != "--import"]
OUTJ, FILES = A[0], A[1:]
PAIRS = list(zip(FILES[0::2], FILES[1::2]))
TIME_IDS = {b"CreationTime", b"CreationTimeStamp", b"FileId"}
TIME_PROPS = {"DateTime_GMT", "Original|DateTime_GMT", "LastSaved|DateTime_GMT", "Original|FileName", "DocumentUrl",
              "SrcDocumentUrl", "Original|ApplicationActiveProject", "LastSaved|ApplicationActiveProject"}


def tree_diff(pa, pb):
    ra, va = pf.parse(pa); rb, vb = pf.parse(pb)
    res = {"version": [va, vb], "elements": 0, "diffs": [], "ignored": [], "max_array_abs_diff": 0.0, "uids_mapped": 0}
    umap = {}                                   # object UIDs differ per Blender session: map a -> b by element order

    def uid(a_, b_, here):
        if a_ in umap and umap[a_] != b_:
            res["diffs"].append({"path": here, "what": "uid map conflict"})
        umap[a_] = b_

    def pname(e):
        if e.id == b"P" and e.props:
            return e.props[0].decode(errors="replace")
        return None

    def cmp_val(x, y, path):
        if isinstance(x, (bytes, str)) or isinstance(y, (bytes, str)):
            return x == y
        if hasattr(x, "__len__") and hasattr(y, "__len__"):
            ax, ay = np.asarray(x), np.asarray(y)
            if ax.shape != ay.shape:
                return False
            if ax.dtype.kind in "fi" and ay.dtype.kind in "fi":
                d = float(np.abs(ax.astype(np.float64) - ay.astype(np.float64)).max()) if ax.size else 0.0
                res["max_array_abs_diff"] = max(res["max_array_abs_diff"], d)
                return d == 0.0
            return list(ax) == list(ay)
        return x == y

    def walk(a, b, path):
        res["elements"] += 1
        if a.id != b.id:
            res["diffs"].append({"path": path, "what": "id", "a": str(a.id), "b": str(b.id)}); return
        p = pname(a)
        here = path + "/" + a.id.decode(errors="replace") + (f"[{p}]" if p else "")
        if a.id in TIME_IDS or (p in TIME_PROPS):
            if [str(x) for x in a.props] != [str(x) for x in b.props]:
                res["ignored"].append(here)
            return
        if len(a.props) != len(b.props):
            res["diffs"].append({"path": here, "what": "n_props"}); return
        skip = set()
        if path in ("/Objects", "/Documents") and a.props and isinstance(a.props[0], int):
            uid(a.props[0], b.props[0], here); skip.add(0)
        if path == "/Documents/Document" and a.id == b"RootNode":
            skip.add(0)
        if path == "/Connections" and a.id == b"C":
            for k in (1, 2):
                if a.props[k] == 0 and b.props[k] == 0:
                    continue
                if umap.get(a.props[k]) != b.props[k]:
                    res["diffs"].append({"path": here, "what": f"connection uid {k}", "a": str(a.props[k]), "b": str(b.props[k])})
            skip |= {1, 2}
        if path == "/Takes/Take" or (path.startswith("/Objects") and a.id in (b"LocalTime", b"ReferenceTime")):
            pass
        for k, (x, y) in enumerate(zip(a.props, b.props)):
            if k in skip:
                continue
            if isinstance(x, int) and not isinstance(x, bool) and x in umap and x > 1000:   # a UID reference
                if umap[x] != y:
                    res["diffs"].append({"path": here, "what": f"uid ref {k}", "a": str(x), "b": str(y)})
                continue
            if not cmp_val(x, y, here):
                if len(res["diffs"]) < 50:
                    res["diffs"].append({"path": here, "what": f"prop {k}", "a": str(x)[:120], "b": str(y)[:120]})
                else:
                    res["diffs_truncated"] = True
        if len(a.elems) != len(b.elems):
            res["diffs"].append({"path": here, "what": "n_children", "a": len(a.elems), "b": len(b.elems)}); return
        for ca, cb in zip(a.elems, b.elems):
            walk(ca, cb, here)
    if len(ra.elems) != len(rb.elems):
        res["diffs"].append({"path": "/", "what": "n_top", "a": len(ra.elems), "b": len(rb.elems)})
    for ca, cb in zip(ra.elems, rb.elems):       # pass 1: collect the UID map (forward references, e.g. Pose nodes)
        walk(ca, cb, "")
    res["diffs"] = []; res["elements"] = 0; res["ignored"] = []
    if len(ra.elems) != len(rb.elems):
        res["diffs"].append({"path": "/", "what": "n_top", "a": len(ra.elems), "b": len(rb.elems)})
    for ca, cb in zip(ra.elems, rb.elems):       # pass 2: the real comparison
        walk(ca, cb, "")
    res["uids_mapped"] = len(umap)
    res["identical_apart_from_time"] = not res["diffs"]
    return res


def import_cmp(pa, pb):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    out = {}
    objs = []
    for p in (pa, pb):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=p, anim_offset=0.0)
        objs.append([o for o in bpy.data.objects if o not in before])
    arms = [next(o for o in ob if o.type == "ARMATURE") for ob in objs]
    ba, bb = arms[0].data.bones, arms[1].data.bones
    na, nb = [b.name for b in ba], [b.name for b in bb]
    out["bones"] = [len(na), len(nb)]
    out["bone_names_and_order_identical"] = na == nb
    out["parents_identical"] = [b.parent.name if b.parent else None for b in ba] == [b.parent.name if b.parent else None for b in bb]
    out["use_deform_identical"] = [b.use_deform for b in ba] == [b.use_deform for b in bb]
    # bind: armature-space rest matrices, in the importer's units; scale to cm by the armature object's world scale
    sa = arms[0].matrix_world.to_scale()[0]
    dmax, worst = 0.0, None
    for x, y in zip(ba, bb):
        Ma, Mb = np.array(x.matrix_local), np.array(y.matrix_local)
        d = float(np.abs(Ma[:3, 3] - Mb[:3, 3]).max()) * sa
        r = float(np.abs(Ma[:3, :3] - Mb[:3, :3]).max())
        if d > dmax:
            dmax, worst = d, x.name
        out["max_bind_rot_abs_diff"] = max(out.get("max_bind_rot_abs_diff", 0.0), r)
    out["armature_world_scale"] = sa
    out["max_bind_translation_diff_cm"] = dmax
    out["worst_bone"] = worst
    ma = {o.name.split(".")[0]: o for o in objs[0] if o.type == "MESH"}
    mb = {o.name.split(".")[0]: o for o in objs[1] if o.type == "MESH"}
    out["meshes"] = {}
    for n in sorted(ma):
        A_, B_ = ma[n].data, mb.get(n).data if n in mb else None
        if B_ is None:
            out["meshes"][n] = "missing in b"; continue
        ca = np.empty(len(A_.vertices) * 3); A_.vertices.foreach_get("co", ca)
        cb = np.empty(len(B_.vertices) * 3); B_.vertices.foreach_get("co", cb)
        out["meshes"][n] = {"verts": [len(A_.vertices), len(B_.vertices)],
                            "max_vertex_diff_cm": float(np.abs(ca - cb).max() * ma[n].matrix_world.to_scale()[0]) if ca.size == cb.size else None,
                            "vgroups_identical": [g.name for g in ma[n].vertex_groups] == [g.name for g in mb[n].vertex_groups],
                            "slots_identical": [m.name.split(".")[0] for m in A_.materials] == [m.name.split(".")[0] for m in B_.materials],
                            "shape_keys": [[k.name for k in A_.shape_keys.key_blocks] if A_.shape_keys else [],
                                           [k.name for k in B_.shape_keys.key_blocks] if B_.shape_keys else []]}
    return out


REP = {"pairs": []}
for pa, pb in PAIRS:
    t = time.time()
    r = {"a": pa, "b": pb, "bytes": [os.path.getsize(pa), os.path.getsize(pb)], "tree": tree_diff(pa, pb)}
    if DO_IMPORT:
        r["import"] = import_cmp(pa, pb)
    r["seconds"] = round(time.time() - t, 2)
    REP["pairs"].append(r)
    print("CMP", os.path.basename(pa), r["tree"]["identical_apart_from_time"], r["tree"]["ignored"][:4], len(r["tree"]["diffs"]), flush=True)
json.dump(REP, open(OUTJ, "w"), indent=1, default=str)
print("COMPARE_DONE")
