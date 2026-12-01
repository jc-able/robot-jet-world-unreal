"""build_proxy_master.py - the C7 proxy car as a chain "master" .blend that the configurable rj_skeleton path reads.
  memgate.py run --need 4 -- Blender -b --factory-startup --python build_proxy_master.py
Writes (paths from configs/proxy_car.json): paths.master (.blend), paths.rig_json ({"pivots"}), src/build_report.json, the
four material swatch PNGs in src/tex/.
Structure (what rj_skeleton.load() expects, like the jet master):
  collection RIG: RIG_WORLD (scale = cfg scale, at (0, 0, c_car) metres: the proxy's visible-surface centroid over the ground)
     RIG_<group> empties (parent chain of proxy_geom.GROUP_PARENT). FIX ROUND (proxy_car_review.json problem 2): at frame 0
     each group sits at its HOLD pivot rotated by proxy_geom.HOLD_ROT_DEG; rig json "pivots" are the REST pivots (hold +
     REST_OFF, identity rotation = the bind pose), so the rest pose differs from the car hold like the real rig's; the
     wheel group pivots are off the hubs (PIVOT_OFF).
  collection ProxyCar_Seg: one mesh per part (chain units, origin at the box centre / the hub, vertices carry R_group^-1 so the
     hold is the car shape), parented to RIG_<group> with an identity parent inverse (rotation: identity for the body
     parts, R_part for the wheels, see FIX ROUND 2); custom props
     chain_mw (rest matrix_basis, row-major) and fade (keyed 1, CONSTANT). Wheel discs have a cap slot (proxy_geom.SLOT_SEGS)
     so the part's area centroid (its bone head) is off the hub.
  FIX ROUND 2 (proxy_car_review_recheck.json minor 3): each wheel part has its own turn in its group (proxy_geom.PART_REL,
     16-25 deg about an axis perpendicular to the axle; the mesh carries (R_group R_part)^-1), so part_axle != axle_bone.
  Wheel parts are keyed rotation_quaternion Q(axle, 0 -> 2 pi) x R_part every 0.2 film frame over film frames 0 -> 24
     (LINEAR; the clip samples sit on the keys): A_WheelSpinTest.
  The front group empties are keyed every 0.2 film frame over STEER f0..f1 (steer about the hub vertical): A_WheelSteerTest.
  Frame 0 = the car hold (A_CarPose, A_CarPoseOffsetY). Ground = world z 0. Materials tripo_part_0 paint (Miami Blue #0DA8BF),
  tripo_part_1 tyre, tripo_part_2 spoke mark (white), each with a basecolor + flat normal image (all UVs at the swatch centre)."""
import bpy, json, math, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from mathutils import Matrix, Quaternion, Vector
import char_config
import proxy_geom as PG

CFG = char_config.load(os.path.join(HERE, "configs", "proxy_car.json"))
S8 = float(CFG["scale"])
MASTER = CFG["paths"]["master"]
RIGJ = CFG["paths"]["rig_json"]
SRC = os.path.dirname(MASTER)
TEXD = os.path.join(SRC, "tex")
os.makedirs(TEXD, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24; sc.render.fps_base = 1.0
sc.frame_start, sc.frame_end = 0, PG.STEER["f1"]

C = PG.centroid()                                   # car chain frame -> RIG_WORLD frame: subtract C
PIV = {g: (p - C) for g, p in PG.pivots().items()}          # hold pivots (frame 0)
PIVR = {g: (p - C) for g, p in PG.rest_pivots().items()}    # rest pivots (rig json "pivots" = the bind pose)
zW = float((C[2] - PG.ZG) * S8)                     # RIG_WORLD world z (m): tyres at world z 0

# ------------------------------------------------------------------ materials (swatch images)
SW = {"tripo_part_0": ("paint", (0x0D, 0xA8, 0xBF)), "tripo_part_1": ("tyre", (0x16, 0x16, 0x18)),
      "tripo_part_2": ("mark", (0xF2, 0xF2, 0xF2))}
MAT = {}
nimg = bpy.data.images.new("proxy_normal_flat", 8, 8, alpha=False)
nimg.pixels.foreach_set(np.tile([0.5, 0.5, 1.0, 1.0], 64).astype(np.float32))
nimg.filepath_raw = os.path.join(TEXD, "proxy_normal_flat.png"); nimg.file_format = "PNG"; nimg.save()
nimg.colorspace_settings.name = "Non-Color"
for mname, (lab, rgb) in SW.items():
    im = bpy.data.images.new(f"proxy_{lab}", 8, 8, alpha=False)
    px = np.tile([rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, 1.0], 64).astype(np.float32)
    im.pixels.foreach_set(px)                         # byte image: stored as sRGB bytes
    im.filepath_raw = os.path.join(TEXD, f"proxy_{lab}.png"); im.file_format = "PNG"; im.save()
    im.colorspace_settings.name = "sRGB"
    m = bpy.data.materials.new(mname)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = im
    nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nimg
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    MAT[mname] = m

# ------------------------------------------------------------------ rig (fix round: rest pose != car hold, see proxy_geom)
rigc = bpy.data.collections.new(CFG["rig"]["collection"]); sc.collection.children.link(rigc)
segc = bpy.data.collections.new(CFG["stages"][0]["collection"]); sc.collection.children.link(segc)
pre = CFG["rig"]["prefix"]
W = bpy.data.objects.new(CFG["rig"]["world"], None); rigc.objects.link(W)
W.location = (0.0, 0.0, zW); W.scale = (S8, S8, S8)
GROUPS = ("TORSO", "HOOD", "FWHEEL_L", "FWHEEL_R", "RWHEEL_L", "RWHEEL_R")
RH = {g: PG.hold_rot(g) for g in GROUPS}                    # hold rotation (RIG_WORLD axes) of each group from its rest


def H4(g):
    """4x4 hold matrix of group g in the RIG_WORLD frame (chain units): rotation RH[g], at its hold pivot."""
    M3 = Matrix(RH[g].tolist()).to_4x4(); M3.translation = tuple(PIV[g])
    return M3


E = {}
for g in GROUPS:
    e = bpy.data.objects.new(pre + g, None); rigc.objects.link(e)
    par = PG.GROUP_PARENT[g]
    e.parent = W if par is None else E[par]
    e.matrix_parent_inverse = Matrix.Identity(4)
    e.rotation_mode = "QUATERNION"
    e.matrix_basis = H4(g) if par is None else H4(par).inverted() @ H4(g)
    e.empty_display_size = 0.03
    E[g] = e
# steer test (A_WheelSteerTest): front group bones turn about the vertical through their HUB, keyed every 0.2 film frame
# (the clip's 120 fps samples) so no key interpolation enters the check
W_ = PG.wheels()
STEER_ROWS = []
QPREV = {}
QFIRST = {g: (H4("TORSO").inverted() @ H4(g)).to_quaternion() for g in PG.STEER["groups"]}
QPREV.update(QFIRST)
for f in np.round(np.arange(PG.STEER["f0"], PG.STEER["f1"] + 1e-9, 0.2), 4):
    th = math.radians(PG.steer_deg(float(f)))
    Rz = Matrix.Rotation(th, 4, "Z")
    STEER_ROWS.append([float(f), PG.steer_deg(float(f))])
    for g in PG.STEER["groups"]:
        hub = Vector(tuple(W_[g]["hub"] - C))
        Mw = Matrix.Translation(hub) @ Rz @ Matrix.Translation(-hub) @ H4(g)
        e = E[g]
        e.matrix_basis = H4("TORSO").inverted() @ Mw
        q = e.rotation_quaternion.copy()
        if g in QPREV and QPREV[g].dot(q) < 0:              # keep the key quaternions on one hemisphere
            e.rotation_quaternion = -q
        QPREV[g] = e.rotation_quaternion.copy()
        e.keyframe_insert("location", frame=float(f)); e.keyframe_insert("rotation_quaternion", frame=float(f))
for g in PG.STEER["groups"]:                                # frame 0 = the hold exactly (same value as the f0 key)
    e = E[g]
    e.matrix_basis = H4("TORSO").inverted() @ H4(g)
    if QFIRST[g].dot(e.rotation_quaternion) < 0:
        e.rotation_quaternion = -e.rotation_quaternion
    e.keyframe_insert("location", frame=0.0); e.keyframe_insert("rotation_quaternion", frame=0.0)

# ------------------------------------------------------------------ parts
REP = {"centroid_chain": C.round(6).tolist(), "c_car_m": round(zW, 5), "rig_world_z_m": zW, "scale": S8,
       "pivots_hold_chain_rig": {g: v.round(6).tolist() for g, v in PIV.items()},
       "pivots_rest_chain_rig": {g: v.round(6).tolist() for g, v in PIVR.items()},
       "hold_rot_deg": {g: list(PG.HOLD_ROT_DEG[g]) for g in GROUPS}, "steer": PG.STEER, "parts": {}}
SPIN_F = np.round(np.arange(0.0, 24.0 + 1e-9, 0.2), 4)   # spin keys every 0.2 film frame (= the clip's 120 fps samples)
for name, g, o, V, F, mark in PG.parts():
    Rg = RH[g]
    Prel = PG.part_rel(name, g)                           # fix round 2: the part's own turn in its group (wheels only)
    Rp = Rg @ Prel                                        # the part's hold rotation in RIG_WORLD axes
    Vl = np.asarray(V, float) @ Rp                        # Rp^-1 baked into the vertices (row vectors: v^T R = (R^T v)^T)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in Vl], [], [tuple(f) for f in F])
    me.update()
    for mn in ("tripo_part_0", "tripo_part_1", "tripo_part_2"):
        me.materials.append(MAT[mn])
    wheel = g in PG.WHEEL_GROUPS
    mi = [1 if wheel else 0] * len(me.polygons)
    for k in mark:
        mi[k] = 2
    me.polygons.foreach_set("material_index", mi)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [0.5] * (2 * len(me.loops)))
    ob = bpy.data.objects.new(name, me); segc.objects.link(ob)
    ob.parent = E[g]; ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.location = tuple(Rg.T @ ((o - C) - PIV[g]))
    ob.rotation_mode = "QUATERNION"
    qP = Matrix(Prel.tolist()).to_quaternion()            # rest / hold rotation in the group = Prel (identity for the body)
    ob.rotation_quaternion = qP
    ob["chain_mw"] = [x for row in ob.matrix_basis for x in row]
    ob["fade"] = 1.0
    ob.keyframe_insert('["fade"]', frame=-100)
    if wheel:                                             # spin test: 0 -> 2 pi about the axle through the hub
        ag = Vector(tuple(Rg.T @ np.array([1.0, 0.0, 0.0])))   # the axle (car's left) in the GROUP frame
        qprev = None                                      # q(f) = Q(axle_g, 2 pi f / 24) qP, keyed every 0.2 film frame
        for f in SPIN_F:                                  # (no key interpolation at the 120 fps samples)
            q = Quaternion(ag, 2 * math.pi * float(f) / 24.0) @ qP
            if qprev is not None and qprev.dot(q) < 0:
                q = -q
            ob.rotation_quaternion = q; qprev = q.copy()
            ob.keyframe_insert("rotation_quaternion", frame=float(f))
        ob.rotation_quaternion = qP
    REP["parts"][name] = {"group": g, "verts": len(me.vertices), "faces": len(me.polygons), "mark_faces": len(mark),
                          "origin_chain": (o - C).round(6).tolist(),
                          "part_rel_deg": round(float(np.degrees(np.arccos(np.clip((np.trace(Prel) - 1) / 2, -1, 1)))), 4)}
for ob in list(segc.objects) + [E[g] for g in PG.STEER["groups"]]:
    for layer in ob.animation_data.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT" if fc.data_path == '["fade"]' else "LINEAR"
                    fc.extrapolation = "CONSTANT"
sc.frame_set(0)
# ------------------------------------------------------------------ checks + save
lowest = min((ob.matrix_world @ v.co).z for ob in segc.objects for v in ob.data.vertices)
REP["lowest_vertex_world_m"] = lowest
REP["wheels_cm"] = {g: {"hub_world_cm": [round(float(x), 3) for x in ((w["hub"] - C) * S8 * 100 + [0, 0, zW * 100])],
                        "radius_cm": round(w["radius"] * S8 * 100, 3), "width_cm": round(w["width"] * S8 * 100, 3)}
                    for g, w in PG.wheels().items()}
zs = [(ob.matrix_world @ v.co).z for ob in segc.objects for v in ob.data.vertices]
REP["mesh_height_cm"] = round((max(zs) - min(zs)) * 100, 4)
json.dump({"steer_test": {"clip": PG.STEER["clip"], "groups": PG.STEER["groups"], "film_frames": [PG.STEER["f0"], PG.STEER["f1"]],
                         "axis": "Blender +Z through each hub (+ = toward the car's left)",
                         "rows_film_deg": STEER_ROWS},
           "pivots": {g: [float(x) for x in v] for g, v in PIVR.items()},
           "sockets": {n: {"bone": "HOOD", "point": [float(x) for x in (np.array(p_, float) - C)]} for n, p_ in PG.GUNS.items()},
           "note": "C7 proxy car pivots and fixed sockets, chain units relative to RIG_WORLD (= the proxy's area centroid)"},
          open(RIGJ, "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=MASTER, compress=False)
json.dump(REP, open(os.path.join(SRC, "build_report.json"), "w"), indent=1)
print("PROXY_MASTER_DONE", MASTER, "lowest", round(lowest, 6), "height_cm", REP["mesh_height_cm"])
