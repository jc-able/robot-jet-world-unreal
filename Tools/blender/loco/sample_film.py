"""P44: sample film frames of the frozen master at 120 fps (read only, never saved) for clips derived from the film's roll.
  memgate.py run --need 6 -- Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend \
      --python sample_film.py -- <f0> <f1> <out.json>
Per sample (film frame f0 + k/5): RIG_WORLD matrix_world (4x4, metres, incl. the x8), every group's LOCAL quaternion
(w x y z, its parent group or RIG_WORLD) and the visible centroid (rj_skeleton.visible_centroid, metres)."""
import bpy, sys, os, json
import numpy as np
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "blender", "char"))
import rj_skeleton as rj
a = sys.argv[sys.argv.index("--") + 1:]
f0, f1, OUT = float(a[0]), float(a[1]), a[2]
rig = rj.load()
t = rj.film_times(f0, f1, 120)
S = rj.sample(rig, t)
cen = rj.visible_centroid(rig, S)
rows = []
for i in range(len(t)):
    Mw = Matrix(S["Mw"][i].tolist())
    row = {"f": float(t[i]), "W": [list(r) for r in S["Mw"][i]], "c": cen[i].tolist(), "q": {}}
    for g in rig.groups:
        p = rig.gpar[g]
        Mp = Mw if p is None else Matrix(S["Mg"][p][i].tolist())
        L = Mp.inverted() @ Matrix(S["Mg"][g][i].tolist())
        row["q"][g] = list(L.to_quaternion())
    rows.append(row)
json.dump({"f0": f0, "f1": f1, "fps": 120, "groups": list(rig.groups), "rows": rows}, open(OUT, "w"))
print("SAMPLED", len(rows), OUT, flush=True)
