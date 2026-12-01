"""Corner normals of every master part, rotated into the export rest space (rotation of M_rest), plus loop counts."""
import bpy, json, os
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
CH = os.path.expanduser("~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blockout/chain")
PIV = {g: Vector(v) for g, v in json.load(open(f"{CH}/fitdata/rig.json"))["pivots"].items()}
out = {}
for c in ["Robot_Seg", "Stage41_Seg", "Stage42_Seg", "Stage34_Seg", "Jet_Seg"]:
    for o in bpy.data.collections[c].objects:
        if o.type != "MESH":
            continue
        g = o.parent.name[4:]
        M = Matrix.Scale(8.0, 4) @ Matrix.Translation(PIV[g]) @ o.matrix_parent_inverse @ Matrix([o["chain_mw"][r*4:r*4+4] for r in range(4)])
        R = np.array(M.to_3x3().normalized())
        n = np.empty(len(o.data.loops) * 3); o.data.corner_normals.foreach_get("vector", n)
        out[o.name] = (n.reshape(-1, 3) @ R.T).astype(np.float32)
np.savez_compressed(os.path.join(HERE, "master_corner_normals.npz"), **out)
print("NORMALS_DONE", len(out))
