"""car_export_lib.py - shared helpers of the CAR-ONLY export wrappers (lambo P11 v0, SPEC_LAMBO 2.7 / 2.8 / 2.12).

The wrappers drive the PROVEN configurable exporter `~/MiamiBlueTransformer/07_chain/export_tools` (rj_skeleton, char_config,
wheel_fit; read only from here) with a car config ($RJ_CHAR_CONFIG = configs/car_<tag>.json, written by make_car_config.py).
They never edit the jet's tools or the export_tools files; car-only behaviour lives in this folder:

1. Rest of each part (`load_car`). rj_skeleton.load() builds a part's rest as H * T(pivot) @ matrix_parent_inverse @ chain_mw.
   The car game master (write_master.py) re-parents every part with an IDENTITY parent inverse and keys the chain's local
   (= lab parent inverse @ basis), while each part's `chain_mw` stays the lab basis. So the lab's parent inverse is read back
   from the snapshot chain dump (work/chain.npz `mpi`, by part name) and the rest is rebuilt with it (measured: lab local at
   the stage key = mpi @ chain_mw to 0.0 on stages 43 / 41 / 32; stage 34's keyed pose sits 0.43 chain units off its binding
   pose, so its bind is the binding pose, as for the jet). The robot sole points (ik_foot rests) are recomputed from it.
2. The `body` bone (`car_body`). The car master folds A_Run's RIG_WORLD offset into TORSO's translation and leaves RIG_WORLD
   on the ground (the root). The car's retargeted loco clips (P2 / P12: body = RIG_WORLD = the chain origin, ~2 m up) need
   the same body meaning, so body = TORSO's world translation - pivot(TORSO) x H, identity rotation (cfg body_bone.mode
   "chain_origin"). Every other bone keeps its exact armature-space pose, so the mesh is the same either way.
3. Clip windows from the master's timeline markers (`clip_windows`): a clip runs from its marker to the frame before the next
   marker (120 fps keys, frame 0 = 0 s); its key count must equal its sidecar's `keys`.
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os, sys
import numpy as np

EXPORT_TOOLS = os.path.expanduser("~/MiamiBlueTransformer/07_chain/export_tools")
os.environ["RJ_ALLOW_GAME_OUT"] = "1"           # the car export writes SourceArt/car/export/<tag> (inside the game)
if not os.environ.get("RJ_CHAR_CONFIG"):
    raise SystemExit("car_export_lib: set RJ_CHAR_CONFIG to the car config (e.g. car_r8B.json)")
if EXPORT_TOOLS not in sys.path:
    sys.path.insert(0, EXPORT_TOOLS)
import char_config                                    # noqa: E402

CFG = char_config.load()
if not (CFG["paths"]["out"] + "/").startswith(f"{RJ_ROOT}/SourceArt/car/export/"):
    raise SystemExit(f"car_export_lib: paths.out {CFG['paths']['out']} must be under SourceArt/car/export/")
FORBIDDEN = [os.path.expanduser(p) for p in (f"{RJ_ROOT}/SourceArt/character", f"{RJ_ROOT}/Content",
                                             f"{RJ_ROOT}/Tools/blender/char", f"{RJ_ROOT}/Tools/blender/car/master")]
for f in FORBIDDEN:
    assert not (CFG["paths"]["out"] + "/").startswith(f + "/"), f


def tag():
    return CFG["tag"]


def load_car(rj):
    """rj.load() + the lab parent-inverse fix of the part rests (module docstring, item 1)."""
    import bpy
    from mathutils import Matrix, Vector
    rig = rj.load()
    d = np.load(CFG["paths"]["chain_npz"], allow_pickle=False)
    pn = [str(x) for x in d["pnames"]]
    mpi = {p: d["mpi"][i] for i, p in enumerate(pn)}
    cmw_npz = {p: d["chain_mw"][i] for i, p in enumerate(pn)}
    fix = 0.0
    for o in rig.all:
        g = rig.group_of[o.name]
        cmw = Matrix([o["chain_mw"][k * 4:k * 4 + 4] for k in range(4)])
        assert np.abs(np.array(cmw) - cmw_npz[o.name]).max() < 1e-9, f"chain_mw of {o.name} differs from the chain dump"
        new = Matrix.Scale(rj.S8, 4) @ Matrix.Translation(rig.piv[g]) @ Matrix(mpi[o.name].tolist()) @ cmw
        fix = max(fix, float(np.abs(np.array(new) - np.array(rig.M_rest[o.name])).max()))
        rig.M_rest[o.name] = new
    rig.mpi_fix_max = fix
    # sole points again (rj.load computed them from the old rests)
    rig.sole_rest = {}
    for side in ("L", "R"):
        gname = rj.FEET[side]
        pts = []
        for o in rig.parts[rj.ROBOT_STAGE]:
            if rig.group_of[o.name] != gname:
                continue
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            M = np.array(rj.G_REST @ Matrix.Scale(rj.CM, 4) @ rig.M_rest[o.name])
            pts.append(co @ M[:3, :3].T + M[:3, 3])
        pts = np.concatenate(pts)
        zmin = pts[:, 2].min()
        low = pts[pts[:, 2] < zmin + 2.0]
        rig.sole_rest[side] = Vector((float(low[:, 0].mean()), float(low[:, 1].mean()), float(zmin)))
    # every config stage must be a master collection and vice versa (never hard-coded stage counts)
    master_stages = sorted(c.name[len(CFG["stage_collection_prefix"]):] for c in bpy.data.collections
                           if c.name.startswith(CFG["stage_collection_prefix"]))
    assert sorted(CFG["stage_ids"]) == master_stages, (CFG["stage_ids"], master_stages)
    return rig


def apply_car_body(rj, rig, S, carrier, P, R):
    """Replace P['body'] (armature space, cm) by the chain origin = TORSO world translation - pivot(TORSO) x H, identity
    rotation, with rj.pose_matrices' rest round-off correction. No-op unless cfg body_bone.mode == "chain_origin"."""
    from mathutils import Matrix, Vector
    if CFG.get("body_bone", {}).get("mode", "rig_world") != "chain_origin":
        return P
    tg = CFG["body_bone"].get("torso", "TORSO")
    piv = np.array(rig.piv[tg]) * rj.S8
    corr = rj.G_REST.inverted() @ R["body"]
    P["body"] = [Matrix.Translation(Vector(((S["Mg"][tg][i][:3, 3] - piv - np.asarray(carrier[i])) * rj.CM).tolist())) @ corr
                 for i in range(len(S["t"]))]
    return P


def clip_windows(scene):
    """{clip: (f0, f1)} from the timeline markers (f1 inclusive = next marker - 1, or frame_end)."""
    mk = sorted([(m.frame, m.name) for m in scene.timeline_markers])
    out = {}
    for i, (f, n) in enumerate(mk):
        f1 = mk[i + 1][0] - 1 if i + 1 < len(mk) else scene.frame_end
        out[n] = (int(f), int(f1))
    return out


def sidecar(name):
    return json.load(open(os.path.join(CFG["paths"]["sidecars"], name + ".json")))


def ue(v, nd=4):
    return [round(float(v[0]), nd), round(float(-v[1]), nd), round(float(v[2]), nd)]


def qrot(v, k, th):
    """Rodrigues = UE FQuat(Axis, Angle).RotateVector (right-hand rule)."""
    v, k = np.asarray(v, float), np.asarray(k, float)
    return v * math.cos(th) + np.cross(k, v) * math.sin(th) + k * (k @ v) * (1 - math.cos(th))


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
