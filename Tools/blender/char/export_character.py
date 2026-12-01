"""export_character.py -> SourceArt/character/RJ_Character.fbx (+ textures/, materials.json, burner_sockets.json,
character_report.json). Headless on the frozen master (read only, never saved):
  memgate.py run --need 6 -- Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend \
      --python Tools/blender/char/export_character.py [-- --notex]
Skeleton = rj_skeleton (691 bones). 5 skinned stage meshes (rigid, one bone per part) at the bind pose, NoseBend shape key
(-40 deg, value = angle / -40) on SK_Robot43, material slots MS_Robot_0..7, MS_S41, MS_S42, MS_S34, MS_Jet32.
Textures: per slot basecolor + normal (copied as is) + packed mask PNG (R roughness, G metallic, B coat weight) computed per
texel from the basecolor exactly as ultra_shading's HSV node math does (on linear colour), without its object-space noise."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import bpy, json, math, os, sys, time, shutil
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rj_skeleton as rj

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = f"{RJ_ROOT}/SourceArt/character"
TEX = os.path.join(OUT, "textures")
os.makedirs(TEX, exist_ok=True)
T0 = time.time()
REP = {"rj_skeleton": rj.VERSION}


def tick(n):
    REP.setdefault("timing_s", {})[n] = round(time.time() - T0, 2)
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


sc = bpy.context.scene
vl = bpy.context.view_layer
rig = rj.load()
ao, R = rj.build_armature(rig)
EXP = ao.users_collection[0]
REP["bones"] = len(ao.data.bones)
REP["rest_roundoff_cm"] = rig.rest_roundoff
tick("armature")

# ------------------------------------------------------------------ NoseBend shape (-40 deg, base pose of frame 300)
r001 = rig.nose_obj
nb = rig.nose_md
afc = [fc for fc in rj._fcs(r001) if "NoseBend" in fc.data_path]
for fc in afc:
    fc.mute = True
nb.angle = math.radians(-40.0)
sc.frame_set(300)
dg = bpy.context.evaluated_depsgraph_get()
ev = r001.evaluated_get(dg); me = ev.to_mesh()
BENT = [v.co.copy() for v in me.vertices]
ev.to_mesh_clear()
for fc in afc:
    fc.mute = False
nb.angle = 0.0
tick("nosebend shape")

# ------------------------------------------------------------------ material slot names
SLOT = {}
for s, col, sk in rj.STAGES:
    for o in rig.parts[s]:
        for sl in o.material_slots:
            m = sl.material
            if not m or m.name in SLOT:
                continue
            if s == "43":
                k = int(m.name.split("tripo_part_")[1].split("_")[0])
                SLOT[m.name] = f"MS_Robot_{k}"
            else:
                SLOT[m.name] = {"41": "MS_S41", "42": "MS_S42", "34": "MS_S34", "32": "MS_Jet32"}[s]
REP["slot_from_material"] = dict(SLOT)
MATS = {SLOT[n]: bpy.data.materials[n] for n in SLOT}
for n, new in SLOT.items():
    bpy.data.materials[n].name = new                   # in memory only (the master is never saved)

# ------------------------------------------------------------------ meshes: rigid skin, one per stage
G = rj.G_REST
STAGE_OBJS = {}
for s, col, skname in rj.STAGES:
    objs = []
    for o in rig.parts[s]:
        me = o.data.copy(); me.name = "EXP_" + o.name
        Mv = G @ Matrix.Scale(rj.CM, 4) @ rig.M_rest[o.name]
        me.transform(Mv)
        ob = bpy.data.objects.new("EXP_" + o.name, me); EXP.objects.link(ob)
        vg = ob.vertex_groups.new(name=o.name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        if o.name == "R_001":
            ob.shape_key_add(name="Basis", from_mix=False)
            skk = ob.shape_key_add(name="NoseBend", from_mix=False)
            for j, p in enumerate(BENT):
                skk.data[j].co = Mv @ p
        objs.append(ob)
    act_obj = next((ob for ob in objs if ob.data.shape_keys), objs[0])
    for o in vl.objects:
        o.select_set(False)
    for ob in objs:
        ob.select_set(True)
    vl.objects.active = act_obj
    with bpy.context.temp_override(active_object=act_obj, object=act_obj, selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    act_obj.name = skname; act_obj.data.name = skname
    act_obj.parent = ao
    md = act_obj.modifiers.new("Armature", "ARMATURE"); md.object = ao
    STAGE_OBJS[s] = act_obj
    me = act_obj.data
    mi = np.empty(len(me.polygons), dtype=np.int32); me.polygons.foreach_get("material_index", mi)
    cnt = np.bincount(mi, minlength=len(me.materials))
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    REP.setdefault("meshes", {})[skname] = {
        "parts": len(rig.parts[s]), "verts": len(me.vertices), "tris": int(sum(len(p.vertices) - 2 for p in me.polygons)),
        "vertex_groups": len(act_obj.vertex_groups), "slots": [m.name if m else None for m in me.materials],
        "faces_per_slot": [int(c) for c in cnt],
        "shape_keys": [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else [],
        "custom_normals": me.has_custom_normals,
        "bounds_cm": {"min": co.min(0).round(2).tolist(), "max": co.max(0).round(2).tolist()}}
tick("meshes")

# ------------------------------------------------------------------ export the character FBX (bind pose, no animation)
rj.set_scene_fps(120)
sc.frame_start, sc.frame_end = 0, 1
for o in vl.objects:
    o.select_set(False)
ao.select_set(True)
for ob in STAGE_OBJS.values():
    ob.select_set(True)
vl.objects.active = ao
fbx = os.path.join(OUT, "RJ_Character.fbx")
t = time.time()
res = bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, bake_anim=False,
                               **rj.FBX_COMMON)
REP["fbx"] = {"path": fbx, "result": list(res), "seconds": round(time.time() - t, 2), "bytes": os.path.getsize(fbx)}
tick("fbx")

# ------------------------------------------------------------------ burner sockets (frame 300, jet held pose)
times = [300.0]
S = rj.sample(rig, times)
cen = rj.visible_centroid(rig, S)
car = np.array([[cen[0][0], cen[0][1], cen[0][2] - 4.0]])
P = rj.pose_matrices(rig, S, car, R)
sockets = {"frame": 300, "space": "UE bone space of the named part bone (Blender bone space with Y negated), cm; "
                                  "rotation = UE FRotator (pitch, yaw, roll) deg of the socket, socket +X along the exhaust",
           "sockets": {}}
jet = rig.parts["32"]


def _unexclude_for(obj, lc=None):
    lc = lc or vl.layer_collection
    for ch in lc.children:
        if obj.name in ch.collection.all_objects:
            ch.exclude = False
            _unexclude_for(obj, ch)


for side in "LRC":
    _unexclude_for(bpy.data.objects[f"FX_burner_{side}_root"])
sc.frame_set(300)
for side in "LRC":
    root = bpy.data.objects[f"FX_burner_{side}_root"]
    Bw = rj.to_cm(rj.rigid(root.matrix_world)[0])
    Barm = Matrix.Translation(-Vector(car[0]) * rj.CM) @ Bw            # armature (root) space
    c = Bw.translation
    best = None
    for o in jet:
        co = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) * rj.CM
        d = float(np.linalg.norm(co - np.array(c), axis=1).min())
        if best is None or d < best[0]:
            best = (d, o)
    d, o = best
    L = P[o.name][0].inverted() @ Barm
    ax = (L.to_3x3() @ Vector((0, 0, 1))).normalized()                # exhaust = burner root local +Z (Blender bone space)
    ue_loc = [round(L.translation.x, 3), round(-L.translation.y, 3), round(L.translation.z, 3)]
    ue_ax = Vector((ax.x, -ax.y, ax.z))
    pitch = math.degrees(math.asin(max(-1, min(1, ue_ax.z))))
    yaw = math.degrees(math.atan2(ue_ax.y, ue_ax.x))
    disc = bpy.data.objects.get(f"FX_burner_{side}_disc")
    Rn = disc.dimensions[0] / 2.0 / 0.5 if disc else None
    sockets["sockets"][f"Burner_{side}"] = {
        "bone": o.name, "group": rig.group_of[o.name], "dist_to_part_cm": round(d, 2), "location_cm": ue_loc,
        "rotation_deg": {"pitch": round(pitch, 3), "yaw": round(yaw, 3), "roll": 0.0},
        "exhaust_axis_ue_bone": [round(x, 4) for x in ue_ax], "nozzle_radius_m": round(Rn, 4) if Rn else None,
        "body_frame_cm_blender": [round(x, 2) for x in (P["body"][0].inverted() @ Barm).translation]}
json.dump(sockets, open(os.path.join(OUT, "burner_sockets.json"), "w"), indent=1)
REP["burner_sockets"] = {k: (v["bone"], v["location_cm"]) for k, v in sockets["sockets"].items()}
tick("sockets")

# ------------------------------------------------------------------ textures + materials.json
def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def rgb_to_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.max(rgb, -1); mn = np.min(rgb, -1); d = mx - mn
    v = mx
    s = np.where(mx > 0, d / np.maximum(mx, 1e-12), 0.0)
    h = np.zeros_like(mx)
    dd = np.maximum(d, 1e-12)
    rc, gc, bc = (mx - r) / dd, (mx - g) / dd, (mx - b) / dd
    h = np.where(r == mx, bc - gc, np.where(g == mx, 2.0 + rc - bc, 4.0 + gc - rc))
    h = np.where(d > 0, (h / 6.0) % 1.0, 0.0)
    return h, s, v


def mr(x, a, b, c, d):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return c + (d - c) * t


def mask_from_basecolor(px_srgb, jetskin):
    lin = srgb_to_lin(px_srgb)
    H, Sat, V = rgb_to_hsv(lin)
    metal = mr(Sat, 0.04, 0.10, 1.0, 0.0) * mr(V, 0.06, 0.20, 0.0, 1.0) * mr(V, 0.40, 0.50, 1.0, 0.0) * 0.7
    orange = mr(H, 0.015, 0.035, 0.0, 1.0) * mr(H, 0.11, 0.14, 1.0, 0.0) * mr(Sat, 0.45, 0.65, 0.0, 1.0)
    paint = 0.47 if jetskin else 0.40
    rough = paint + (0.50 - paint) * metal
    rough = rough + (0.08 - rough) * orange
    coat_a = 0.06 if jetskin else 0.22
    coat = (coat_a + (1.0 - coat_a) * orange) * (1.0 - metal)
    return rough, metal, coat, orange


MAX_MASK = 2048
mats_json = {"normal_convention": "OpenGL (+Y green) as authored; UE expects DirectX: flip green (verify on one stage under raking light)",
             "mask": "R roughness, G metallic, B coat weight (linear, 8-bit PNG); object-space roughness noise of ultra_shading NOT baked",
             "constants": {"specular": 0.5, "metal_roughness": 0.5, "canopy_roughness": 0.08, "canopy_coat": 1.0,
                           "canopy_coat_roughness": 0.03, "paint_coat_roughness": 0.14,
                           "noise_film": "roughness += noise(scale 3) * +-0.07 + noise(scale 60) * +-0.05 (object space)"},
             "slots": {}}
if "--notex" not in ARGV:
    for slot, m in sorted(MATS.items()):
        nt = m.node_tree
        imgs = [n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image]
        base = next((i for i in imgs if i.colorspace_settings.name.lower().startswith("srgb")), None)
        nrm = next((i for i in imgs if i is not base), None)
        jetskin = slot in ("MS_Jet32", "MS_S34")
        entry = {"mesh": next(sk for s, c, sk in rj.STAGES if any(slot == x for x in REP["meshes"][sk]["slots"])),
                 "jet_skin": jetskin, "paint_roughness": 0.47 if jetskin else 0.40, "paint_coat": 0.06 if jetskin else 0.22,
                 "normal_strength": 0.2 if jetskin else 0.45}
        for kind, im in (("basecolor", base), ("normal", nrm)):
            if im is None:
                entry[kind] = None
                continue
            src = bpy.path.abspath(im.filepath, library=im.library)
            ext = os.path.splitext(src)[1].lower()
            if not os.path.exists(src):
                ext = ".png"
            dst = os.path.join(TEX, f"{slot}_{kind}{ext}")
            if os.path.exists(src):
                shutil.copyfile(src, dst)
            else:
                im.save_render(dst)
            entry[kind] = {"file": os.path.basename(dst), "size": list(im.size), "colorspace": im.colorspace_settings.name}
        # mask
        w, h = base.size
        px = np.empty(w * h * 4, dtype=np.float32); base.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)[..., :3].astype(np.float64)
        rough, metal, coat, orange = mask_from_basecolor(px, jetskin)
        f = max(1, w // MAX_MASK)
        def ds(a):
            return a.reshape(h // f, f, w // f, f).mean((1, 3)) if f > 1 else a
        mask = np.stack([ds(rough), ds(metal), ds(coat), np.ones((h // f, w // f))], -1).astype(np.float32)
        mi = bpy.data.images.new(f"{slot}_mask", w // f, h // f, alpha=False, float_buffer=False)
        mi.colorspace_settings.name = "Non-Color"
        mi.pixels.foreach_set(mask.ravel())
        mp = os.path.join(TEX, f"{slot}_mask.png")
        mi.filepath_raw = mp; mi.file_format = "PNG"; mi.save()
        entry["mask"] = {"file": os.path.basename(mp), "size": [w // f, h // f], "colorspace": "Non-Color",
                         "mean_rgb": [round(float(x), 4) for x in mask[..., :3].reshape(-1, 3).mean(0)],
                         "metal_texels_pct": round(float((metal > 0.35).mean() * 100), 2),
                         "canopy_texels_pct": round(float((orange > 0.5).mean() * 100), 2)}
        mats_json["slots"][slot] = entry
        tick(f"tex {slot}")
    json.dump(mats_json, open(os.path.join(OUT, "materials.json"), "w"), indent=1)
REP["total_s"] = round(time.time() - T0, 1)
json.dump(REP, open(os.path.join(OUT, "verify", "character_report.json"), "w"), indent=1, default=str)
print("CHARACTER_DONE", json.dumps(REP["fbx"]), REP["bones"])
