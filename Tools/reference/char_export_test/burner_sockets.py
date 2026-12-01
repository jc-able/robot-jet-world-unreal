"""Burner sockets for Unreal: at a jet frame (300) find, for FX_burner_L/R/C, the jet part whose geometry is nearest the
nozzle centre, and express the burner root (exhaust axis = root +Z) relative to (a) that part's export bone, (b) its group
bone, (c) the root bone (body frame). Same bone conventions as export_test.py (cm, part bone head at the part centroid).
Also measures the jet's size and the nozzle rims. Read-only on the master."""
import bpy, json, os, sys, math
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CM, S8 = 100.0, 8.0
CH = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain")
PIV = {g: Vector(v) for g, v in json.load(open(f"{CH}/fitdata/rig.json"))["pivots"].items()}
sc = bpy.context.scene
F = 300
sc.frame_set(F)
dg = bpy.context.evaluated_depsgraph_get()
W = bpy.data.objects["RIG_WORLD"]


def rigid(M):
    l, r, s = M.decompose()
    return Matrix.Translation(l) @ r.to_matrix().to_4x4()


def cm(M):
    R = M.copy(); R.translation = M.translation * CM; return R


def chain(o):
    return Matrix([o["chain_mw"][r * 4:r * 4 + 4] for r in range(4)])


jet = [o for o in bpy.data.collections["Jet_Seg"].objects if o.type == "MESH"]
out = {"frame": F}
Wr = cm(rigid(W.matrix_world))
allv = []
for o in jet:
    co = np.array([o.matrix_world @ v.co for v in o.data.vertices])
    allv.append(co)
allv = np.concatenate(allv)
body = np.array([(Wr.inverted() @ Vector(p * CM)) for p in allv])    # cm in the root (body) frame
out["jet_extent_body_cm"] = {"min": body.min(0).round(1).tolist(), "max": body.max(0).round(1).tolist()}
for side in "LRC":
    root = bpy.data.objects[f"FX_burner_{side}_root"]
    Bw = cm(rigid(root.matrix_world))                 # burner root, world cm, exhaust = local +Z
    c = Bw.translation
    best = None
    for o in jet:
        co = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) * CM
        d = np.linalg.norm(co - np.array(c), axis=1).min()
        if best is None or d < best[0]:
            best = (d, o)
    d, o = best
    g = o.parent.name[4:]
    # export part bone (rest R_p) -> pose at F: bone_world = Mf @ Mrest^-1 @ R_p  (all in cm)
    M_rest = Matrix.Scale(S8, 4) @ Matrix.Translation(PIV[g]) @ o.matrix_parent_inverse @ chain(o)
    N0 = rigid(M_rest); k = M_rest.to_scale()[0]
    ctr = Vector(np.mean([v.co for v in o.data.vertices], axis=0))
    R_p = cm(N0) @ Matrix.Translation(ctr * k * CM)
    bone_w = Matrix.Scale(CM, 4) @ o.matrix_world @ M_rest.inverted() @ Matrix.Scale(CM, 4).inverted() @ R_p
    grp_w = cm(rigid(bpy.data.objects["RIG_" + g].matrix_world))
    def rel(Mb):
        L = Mb.inverted() @ Bw
        axis = (L.to_3x3() @ Vector((0, 0, 1))).normalized()
        return {"loc_cm": [round(x, 2) for x in L.translation], "exhaust_axis": [round(x, 4) for x in axis],
                "quat_wxyz": [round(x, 5) for x in L.to_quaternion()]}
    # nozzle rim: jet vertices within 1.2 R of the axis in the last 15 cm before the exit plane
    ps = bpy.data.objects[f"FX_burner_{side}_disc"]
    R_disc_m = ps.dimensions[0] / 2.0 / 0.5            # disc radius = 0.5 R  -> R (metres)
    out[side] = {"nearest_part": o.name, "part_group": g, "dist_to_part_cm": round(float(d), 2),
                 "nozzle_radius_R_m": round(R_disc_m, 3), "plume_len_m(6.5R)": round(6.5 * R_disc_m, 3),
                 "in_root_body_frame": rel(Wr), "in_group_bone": rel(grp_w), "in_part_bone": rel(bone_w),
                 "light_radius_m": bpy.data.objects[f"FX_burner_{side}_light"].data.shadow_soft_size}
json.dump(out, open(os.path.join(HERE, "burner_sockets.json"), "w"), indent=1)
print("SOCKETS_DONE", json.dumps(out))
