"""P44 weapon sockets (SPEC_V3_P44 11.2), read only on the frozen master (never saved):
  memgate.py run --need 6 -- Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend \
      --python Tools/blender/props/props_sockets.py
Writes SourceArt/props/sockets.json:
  Muzzle_R  on group bone FOREARM_R (robot rest = the armature rest): beside the outer (right) forearm, the barrel line
            along the forearm axis, the muzzle 0.25 m past the fist; socket +X = the firing direction.
  Gun_L / Gun_R / Gun_Nose / Missile_L / Missile_R  on bone `body` in the jet pose (film frame 300 = A_JetPose): measured on
            the jet stage's own vertices in the body (RIG_WORLD) frame like SourceArt/character/burner_sockets.json; socket +X =
            the jet's nose direction.
Space: UE bone space = Blender bone space with Y negated, cm; rotation = UE FRotator (pitch, yaw, roll) deg."""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "blender", "char"))
import rj_skeleton as rj
OUT = os.path.join(ROOT, "SourceArt", "props", "sockets.json")
rig = rj.load()
CM = rj.CM


def rot_from_dir(d_ue):
    d = Vector(d_ue).normalized()
    return {"pitch": round(math.degrees(math.asin(max(-1, min(1, d.z)))), 3), "yaw": round(math.degrees(math.atan2(d.y, d.x)), 3), "roll": 0.0}


def ue(v):
    return [round(float(v[0]), 2), round(float(-v[1]), 2), round(float(v[2]), 2)]


out = {"space": "UE bone space of the named bone (Blender bone space with Y negated), cm; rotation = UE FRotator (pitch, yaw, "
                "roll) deg; socket +X = the firing direction", "sockets": {}}
# ---------------------------------------------------------------- Muzzle_R (robot rest, group bones have identity rest)
pts = {}
for o in rig.parts["43"]:
    g = rig.group_of[o.name]
    if g not in ("FOREARM_R", "HAND_R"):
        continue
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    M = np.array(rj.G_REST @ Matrix.Scale(CM, 4) @ rig.M_rest[o.name])          # armature rest, cm
    pts.setdefault(g, []).append(co @ M[:3, :3].T + M[:3, 3])
for g in pts:
    pts[g] = np.concatenate(pts[g])
piv_f = np.array(rj.G_REST @ Vector(rig.piv["FOREARM_R"] * rj.S8 * CM))
piv_h = np.array(rj.G_REST @ Vector(rig.piv["HAND_R"] * rj.S8 * CM))
d = (piv_h - piv_f); d /= np.linalg.norm(d)
fist = float(((pts["HAND_R"] - piv_f) @ d).max())                               # fist end along the forearm axis
side = np.array([-1.0, 0.0, 0.0]); side -= d * side.dot(d); side /= np.linalg.norm(side)
rad = float(((np.concatenate([pts["FOREARM_R"], pts["HAND_R"]]) - piv_f) @ side).max())   # outer surface
muzzle = piv_f + d * (fist + 25.0) + side * (rad + 16.0) - piv_f                 # relative to the FOREARM_R head (bone space)
out["sockets"]["Muzzle_R"] = {"bone": "FOREARM_R", "location_cm": ue(muzzle), "rotation_deg": rot_from_dir(ue(d)),
                              "firing_axis_ue_bone": [round(x, 4) for x in ue(d)],
                              "notes": f"fist end {fist:.1f} cm along the forearm axis from the elbow pivot; the barrel axis "
                                       f"{rad + 16.0:.1f} cm outside the forearm axis on the robot's right; muzzle 25 cm past the fist. "
                                       "SM_ArmBlaster's origin is its muzzle tip and its +X the firing direction: attach it to "
                                       "this socket with no offset."}
# ---------------------------------------------------------------- jet sockets (film frame 300, body frame)
S = rj.sample(rig, [300.0])
Wr = rj.to_cm(rj.rigid(rj._M(S["Mw"][0]))[0])
Wi = np.array(Wr.inverted())
V = []
for o in rig.parts["32"]:
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    M = S["Mp"][o.name][0]
    w = (co @ M[:3, :3].T + M[:3, 3]) * CM
    V.append(w @ Wi[:3, :3].T + Wi[:3, 3])
V = np.concatenate(V)
ymin, ymax = float(V[:, 1].min()), float(V[:, 1].max())
xmax = float(np.abs(V[:, 0]).max())
nose = V[np.argmin(V[:, 1])]
fwd_ue = [0.0, 1.0, 0.0]                                                         # Blender -Y (nose) -> UE +Y
out["jet_extent_body_cm"] = {"min": [round(float(x), 1) for x in V.min(0)], "max": [round(float(x), 1) for x in V.max(0)]}
gn = np.array([nose[0], nose[1] + 30.0, nose[2]])
out["sockets"]["Gun_Nose"] = {"bone": "body", "location_cm": ue(gn), "rotation_deg": rot_from_dir(fwd_ue)}
ys = ymin + 0.28 * (ymax - ymin)
slab = V[(np.abs(V[:, 1] - ys) < 25.0)]
for sd, sg in (("L", 1.0), ("R", -1.0)):
    half = slab[(slab[:, 0] * sg > 0)]
    near = half[np.abs(half[:, 0]) < np.percentile(np.abs(half[:, 0]), 40)]   # the fuselage flank, not the wing tip
    xg = float(np.abs(near[:, 0]).max()); zg = float(np.median(near[:, 2]))
    out["sockets"][f"Gun_{sd}"] = {"bone": "body", "location_cm": ue((sg * (xg + 8.0), ys, zg)), "rotation_deg": rot_from_dir(fwd_ue)}
    xm = 0.55 * xmax
    band = V[(np.abs(V[:, 0] - sg * xm) < 30.0)]
    ym = float(np.median(band[:, 1])); zm = float(band[:, 2].min()) - 32.0
    out["sockets"][f"Missile_{sd}"] = {"bone": "body", "location_cm": ue((sg * xm, ym, zm)), "rotation_deg": rot_from_dir(fwd_ue),
                                       "notes": "SM_Missile hangs here (its origin = its centre, +X = nose); launch along +X"}
out["jet_notes"] = ("Jet sockets are on bone `body`, measured in the jet pose (A_JetPose = film frame 300), where the body frame "
                    "is the jet's: nose = UE +Y of the body bone. Valid in jet form only (the guns fire in jet form). Jet "
                    f"length {ymax - ymin:.0f} cm, span {2 * xmax:.0f} cm.")
json.dump(out, open(OUT, "w"), indent=1)
print("SOCKETS", json.dumps(out["sockets"]), flush=True)
