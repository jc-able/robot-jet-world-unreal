"""P44 weapon props (SPEC_V3_P44 11.2), procedural, factory Blender (no master):
  memgate.py run --need 2 -- Blender -b --factory-startup --python Tools/blender/props/build_props.py
Writes SourceArt/props/SM_ArmBlaster.fbx, SM_Missile.fbx (+ props.json with sizes and slots, preview PNG).
Units: metres in Blender, FBX with apply_unit_scale (UE imports cm at scale 1). Axes: Blender +X = UE +X = the firing / nose
direction (FBX axis_forward 'Y', axis_up 'Z' as the character export: UE = Blender with Y negated).
SM_ArmBlaster: origin = the muzzle tip (attach to socket Muzzle_R with no offset; sockets.json); barrel back along -X.
SM_Missile: origin = its centre, +X = nose (socket Missile_L / Missile_R).
Material slots (names only; ue_content assigns): blaster `MS_Robot` (robot paint) + `M_BlasterGlow` (emissive, cyan for the
player, red for enemies via a MID); missile `M_Missile` + `M_MissileGlow` (nozzle)."""
import bpy, bmesh, os, json, math
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "props")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def mat(name, col, emit=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = col
    if emit:
        b.inputs["Emission Color"].default_value = col; b.inputs["Emission Strength"].default_value = emit
    return m


def cyl(bm, x0, x1, r0, r1, seg=24, cap=True, mi=0):
    """a frustum along X from x0 (radius r0) to x1 (radius r1)"""
    ring = lambda x, r: [bm.verts.new((x, r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg))) for k in range(seg)]
    a, b = ring(x0, r0), ring(x1, r1)
    for k in range(seg):
        f = bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k])); f.material_index = mi
    if cap:
        for rr, rev in ((a, True), (b, False)):
            f = bm.faces.new(list(reversed(rr)) if rev else rr); f.material_index = mi


def box(bm, c, h, mi=0):
    v = [bm.verts.new((c[0] + sx * h[0], c[1] + sy * h[1], c[2] + sz * h[2])) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        f = bm.faces.new([v[i] for i in q]); f.material_index = mi


def finish(name, bm, mats):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


paint = mat("MS_Robot", (0.55, 0.57, 0.6, 1)); glow = mat("M_BlasterGlow", (0.2, 0.9, 1.0, 1), 8.0)
# ---------------------------------------------------------------- SM_ArmBlaster (length 2.1 m)
bm = bmesh.new()
cyl(bm, -0.10, 0.0, 0.17, 0.15, mi=1)                  # glowing muzzle ring at the tip
cyl(bm, -1.55, -0.10, 0.13, 0.12)                       # barrel
for x in (-0.55, -0.75, -0.95):                         # cooling rings
    cyl(bm, x - 0.05, x + 0.05, 0.19, 0.19)
cyl(bm, -2.10, -1.30, 0.26, 0.24)                       # housing / power cell
cyl(bm, -1.32, -1.20, 0.24, 0.13)                       # housing -> barrel shoulder
box(bm, (-1.70, 0.0, 0.27), (0.34, 0.09, 0.06))        # top rail
cyl(bm, -2.16, -2.10, 0.20, 0.26, mi=1)                 # rear vent glow
blaster = finish("SM_ArmBlaster", bm, [paint, glow])
# ---------------------------------------------------------------- SM_Missile (length 2.5 m, centred)
mbody = mat("M_Missile", (0.82, 0.82, 0.8, 1)); mglow = mat("M_MissileGlow", (1.0, 0.5, 0.15, 1), 6.0)
bm = bmesh.new()
cyl(bm, -1.25, 0.80, 0.17, 0.17, cap=False)
cyl(bm, 0.80, 1.25, 0.17, 0.02)
cyl(bm, -1.32, -1.25, 0.12, 0.17, mi=1)
for k in range(4):                                       # tail fins + small mid fins (X pattern)
    a = math.pi / 4 + k * math.pi / 2
    R = Matrix.Rotation(a, 3, "X")
    for (xc, hx, hr) in ((-1.0, 0.22, 0.20), (0.35, 0.16, 0.10)):
        corners = [Vector((xc + sx * hx, 0.17 + (0 if sy < 0 else hr), sz * 0.012)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        v = [bm.verts.new(R @ c) for c in corners]
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            bm.faces.new([v[i] for i in q])
missile = finish("SM_Missile", bm, [mbody, mglow])
info = {}
FBX = dict(apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", global_scale=1.0, axis_forward="Y", axis_up="Z",
           bake_space_transform=False, use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=False,
           use_triangles=False, path_mode="ABSOLUTE", embed_textures=False, use_custom_props=False, object_types={"MESH"})
for o in (blaster, missile):
    for x in bpy.data.objects:
        x.select_set(x is o)
    bpy.context.view_layer.objects.active = o
    p = os.path.join(OUT, f"{o.name}.fbx")
    bpy.ops.export_scene.fbx(filepath=p, use_selection=True, **FBX)
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    info[o.name] = {"fbx": os.path.relpath(p, ROOT), "verts": len(o.data.vertices), "faces": len(o.data.polygons),
                    "bounds_cm": {"min": [round(min(v[i] for v in bb) * 100, 1) for i in range(3)],
                                  "max": [round(max(v[i] for v in bb) * 100, 1) for i in range(3)]},
                    "material_slots": [m.name for m in o.data.materials]}
info["axes"] = "Blender +X = UE +X = firing / nose direction; UE = Blender with Y negated; cm in UE at import scale 1"
info["SM_ArmBlaster_origin"] = "muzzle tip (socket Muzzle_R, no offset)"
info["SM_Missile_origin"] = "centre of the body (socket Missile_L / Missile_R)"
json.dump(info, open(os.path.join(OUT, "props.json"), "w"), indent=1)
# preview (workbench, both props side by side)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x, sc.render.resolution_y = 800, 360
missile.location = (1.0, 1.2, 0.0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (-0.2, -4.2, 2.0); cam.rotation_euler = (math.radians(66), 0, 0)
sc.render.filepath = os.path.join(OUT, "props_preview.png")
bpy.ops.render.render(write_still=True)
missile.location = (0, 0, 0)
print("PROPS", json.dumps(info), flush=True)
