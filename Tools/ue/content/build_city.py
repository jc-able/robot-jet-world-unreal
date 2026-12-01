"""ue_content item 4 (Milestone 2): the film's city + forests in /Game/RobotJet/Maps/L_World (run build_world.py first).
Steps (env RJ_STEPS, default all): import, mat, place, check.
- import : SourceArt/world/city/**.fbx -> /Game/RobotJet/City/Meshes/<Kind>/ (Interchange static: combine all, no lightmap
           UVs, vertex colours Replace, recompute normals off, Nanite per city_meshes.json, simple box collision for props,
           complex-as-simple for buildings/ground/tower). Incremental: a mesh is re-imported only when its FBX changed
           (stamps in _out/city_import_stamps.json); stops after IMPORT_BUDGET_S and says so (run again to continue).
- mat    : M_Facade (world-position window grid, vertex colour R = brand, G = style index -> the film's style table),
           M_CitySimple (constants + per-instance car paint / leaf tint), M_CityTextured (world-aligned CC0 textures),
           MI_<film material> per slot; slots assigned by name.
- place  : one StaticMeshActor per static FBX at the origin (collision profile per class), instances from city_instances.json
           into ARJInstanceActor per 800 m cell (add_mesh_instances_flat), forest scatter (_gen/forest.json) per 2 km cell.
- check  : tower bounds + footprint terrain, lamp arms over the road (traces), instance counts.
Run: Tools/ue/run_py.sh Tools/ue/content/build_city.py <tag>   -> _out/build_city.json"""
import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, AT, MEL, setp

E = unreal
REP = rjlib.Report(os.environ.get("RJ_REPORT", "build_city"))
MAP = "/Game/RobotJet/Maps/L_World"
G_CITY = "/Game/RobotJet/City"
G_MESH = f"{G_CITY}/Meshes"
G_MAT = f"{G_CITY}/Materials"
G_TEX = "/Game/RobotJet/Environment/Textures"
CSRC = f"{rjlib.SA}/world/city"
WSRC = f"{rjlib.SA}/world"
GEN = f"{rjlib.R}/Tools/ue/content/_gen"
STAMPS = f"{rjlib.OUT}/city_import_stamps.json"
STEPS = [s.strip() for s in os.environ.get("RJ_STEPS", "import,mat,place,check").split(",") if s.strip()]
IMPORT_BUDGET_S = float(os.environ.get("RJ_IMPORT_BUDGET", "420"))
INST_CELL_M = 800.0
INCLUDE_TRAFFIC = True          # film_traffic_f1 (stopped film traffic, optional per README); False = empty lanes
INCLUDE_FOREST = True
FOREST_CULL_M = 6000.0   # m3_look 9 km; m4_world perf 6 km (forest placement lives in build_forest.py)
KIND_DIR = {"buildings": "Buildings", "parapets": "Parapets", "ground": "Ground", "tower": "Tower", "tower_lights": "Tower",
            "street_decals": "Street", "street_props": "Street", "proto": "Protos"}
COMPLEX = {"buildings", "ground", "tower", "parapets"}
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MESHES = json.load(open(f"{CSRC}/city_meshes.json"))["meshes"]
CMAT = json.load(open(f"{CSRC}/city_materials.json"))
TEXJ = json.load(open(f"{WSRC}/textures/textures.json"))["textures"]
TEXMEAN = json.load(open(f"{GEN}/tex_means.json"))


def mesh_path(m):
    return f"{G_MESH}/{KIND_DIR[m['kind']]}/{m['mesh']}"


# ================================================================== import
def static_pipeline(m):
    p = E.InterchangeGenericAssetsPipeline()
    setp(p, "import_offset_uniform_scale", 1.0, REP)
    mp = p.get_editor_property("mesh_pipeline")
    setp(mp, "import_static_meshes", True, REP)
    setp(mp, "import_skeletal_meshes", False, REP)
    setp(mp, "combine_static_meshes_behavior", E.InterchangeCombineStaticMeshesBehavior.ALL, REP)
    setp(mp, "build_nanite", bool(m["nanite"]), REP)
    setp(mp, "generate_lightmap_u_vs", False, REP)
    coll = m["collision"] != "None"
    setp(mp, "collision", coll, REP)
    if coll:
        setp(mp, "fallback_collision_type", E.InterchangeMeshCollision.BOX, REP)
    mat = p.get_editor_property("material_pipeline")
    setp(mat, "import_materials", False, REP)
    try:
        setp(mat.get_editor_property("texture_pipeline"), "import_textures", False, REP)
    except Exception as ex:
        REP.log("no texture_pipeline", ex)
    cm = p.get_editor_property("common_meshes_properties")
    setp(cm, "force_all_mesh_as_type", E.InterchangeForceMeshType.IFMT_STATIC_MESH, REP)
    setp(cm, "recompute_normals", False, REP)
    setp(cm, "recompute_tangents", True, REP)
    setp(cm, "bake_meshes", True, REP)
    setp(cm, "vertex_color_import_option", E.InterchangeVertexColorImportOption.IVCIO_REPLACE, REP)
    setp(cm, "import_lods", False, REP)
    setp(p, "use_source_name_for_asset", False, REP)
    setp(p, "asset_name", m["mesh"], REP)
    return p


def step_import():
    stamps = json.load(open(STAMPS)) if os.path.exists(STAMPS) else {}
    t0 = time.time()
    done = skipped = 0
    left = []
    for m in MESHES:
        src = f"{CSRC}/{m['fbx']}"
        key = m["mesh"]
        st = f"{os.path.getmtime(src):.0f}:{os.path.getsize(src)}"
        path = mesh_path(m)
        if stamps.get(key) == st and EAL.does_asset_exist(path):
            skipped += 1
            continue
        if time.time() - t0 > IMPORT_BUDGET_S:
            left.append(key)
            continue
        folder = path.rsplit("/", 1)[0]
        try:
            got = rjlib.import_file(src, folder, static_pipeline(m), name=m["mesh"])
            sm = rjlib.load(path)
            if sm is None:
                # name came out differently: take the static mesh among the imported objects and rename it
                cand = [g.split(".")[0] for g in got if rjlib.asset_class(g.split(".")[0]) == "StaticMesh"]
                if cand:
                    EAL.rename_asset(cand[0], path)
                    sm = rjlib.load(path)
            if sm is None:
                raise RuntimeError(f"no static mesh at {path}; imported {got}")
            body = sm.get_editor_property("body_setup")
            if body is not None:
                if m["kind"] in COMPLEX:
                    body.set_editor_property("collision_trace_flag", E.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                else:
                    body.set_editor_property("collision_trace_flag", E.CollisionTraceFlag.CTF_USE_DEFAULT)
            EAL.save_loaded_asset(sm)
            stamps[key] = st
            done += 1
        except Exception as ex:
            REP.err(f"import {key}", ex)
        if done % 25 == 0 and done:
            json.dump(stamps, open(STAMPS, "w"), indent=0)
            REP.log("imported", done, round(time.time() - t0, 1), "s")
    json.dump(stamps, open(STAMPS, "w"), indent=0)
    REP.check("import", {"imported": done, "unchanged": skipped, "left_for_next_run": len(left), "seconds": round(time.time() - t0, 1)})
    return not left


# ================================================================== materials
FACADE_HLSL = r"""
float3 P = WP * 0.01;
float brand = saturate(VC.r);
int s = clamp((int)round(VC.g * 10.0), 0, 9);
float3 WALL[10] = {%(WALL)s};
float3 GLASS[10] = {%(GLASS)s};
float BAY[10] = {%(BAY)s};
float FLR[10] = {%(FLR)s};
float WU[10] = {%(WU)s};
float WV0[10] = {%(WV0)s};
float WV1[10] = {%(WV1)s};
float MET[10] = {%(MET)s};
float KIND[10] = {%(KIND)s};
float BRICK[10] = {%(BRICK)s};
float h = P.x - P.y - 950.0;
float z = P.z;
float gsc = 0.88 + 0.3 * brand;
float bay = BAY[s] * gsc;
float flr = FLR[s] * gsc;
float u = h / bay;
float v = z / flr;
float fu = frac(u);
float fv = frac(v);
float2 cell = floor(float2(u, v));
float foot = max(Dist * 0.01 * PixelAngle, 0.002);
float wu = max(foot / bay, 0.002);
float wv = max(foot / flr, 0.002);
// m4_world far LOD: the bay (vertical) pattern fades first, the floor bands much later (far city reads as facades, not
// as plain boxes, out to ~2-3 km); far, groups of windows vary in brightness (lit / blinds) instead of a flat average
float farU = saturate((foot / bay - 0.12) / 0.3);
float farV = saturate((foot / flr - 0.25) / 0.45);
float far = max(farU, farV);
float bu = saturate((fu - WU[s]) / wu) * saturate((1.0 - WU[s] - fu) / wu);
float bv = saturate((fv - WV0[s]) / wv) * saturate((1.0 - WV1[s] - fv) / wv);
float win = lerp(bu, 1.0 - 2.0 * WU[s], farU) * lerp(bv, 1.0 - WV0[s] - WV1[s], farV);
float3 tint = brand < 0.5 ? lerp(float3(0.85, 0.85, 0.85), float3(1.0, 1.0, 1.0), brand * 2.0)
                          : lerp(float3(1.0, 1.0, 1.0), float3(1.12, 1.08, 1.02), brand * 2.0 - 1.0);
float3 wall = WALL[s] * tint;
float r1 = frac(sin(dot(cell + float2(s * 17.0, brand * 131.0), float2(12.9898, 78.233))) * 43758.5453);
float r2 = frac(r1 * 91.7 + 0.31);
float3 interior = float3(0.03, 0.03, 0.03) * (0.9 + 0.2 * r2);
if (r1 < 0.08) interior = (0.35 + 0.2 * r2).xxx;
else if (r1 < 0.12) interior = float3(0.50, 0.44, 0.36) * (0.75 + 0.25 * r2);
interior = lerp(interior, float3(0.06, 0.06, 0.06), far);
float3 glass;
float3 frameC;
float gR, gM, wR, wM;
float curtain = KIND[s] < 0.5 ? 1.0 : 0.0;
if (curtain > 0.5) {
  glass = lerp(GLASS[s], interior * 0.35, 0.45);
  float spand = saturate((WV0[s] - fv) / wv) * (1.0 - far);
  frameC = lerp(wall, wall * 0.7, spand);
  gR = 0.06 + 0.04 * r2; gM = saturate(MET[s] - 0.03 + 0.06 * r1); wR = 0.35; wM = 0.6;
} else {
  glass = lerp(float3(0.10, 0.13, 0.17), interior, 0.6);
  float isB = BRICK[s];
  float bw = isB > 0.5 ? 0.223 : 1.20;
  float bh = isB > 0.5 ? 0.073 : 0.60;
  float mo = isB > 0.5 ? 0.008 : 0.006;
  float3 moC = isB > 0.5 ? float3(0.42, 0.40, 0.37) : float3(0.40, 0.39, 0.36);
  float row = floor(z / bh);
  float hb = h / bw + 0.5 * fmod(abs(row), 2.0);
  float ex = min(frac(hb), 1.0 - frac(hb)) * bw;
  float ez = min(frac(z / bh), 1.0 - frac(z / bh)) * bh;
  float mortar = 1.0 - saturate(min(ex, ez) / mo - 0.5);
  float brR = frac(sin(dot(float2(floor(hb), row), float2(7.13, 3.71))) * 43758.5453);
  float nearB = 1.0 - saturate((Dist * 0.01 - 45.0) / 30.0);
  float3 bc = lerp(wall * (0.92 + 0.16 * brR), moC * tint, mortar);
  wall = lerp(wall, bc, nearB);
  float3 fr = brand < 0.455 ? float3(0.70, 0.69, 0.66) : float3(0.06, 0.055, 0.05);
  float fw = 0.035;
  float inner = saturate((fu - WU[s] - fw) / wu) * saturate((1.0 - WU[s] - fw - fu) / wu)
              * saturate((fv - WV0[s] - fw) / wv) * saturate((1.0 - WV1[s] - fw - fv) / wv);
  inner = lerp(inner, 1.0, far);
  glass = lerp(fr, glass, inner);
  float sill = saturate((fv - (WV0[s] - 0.045)) / wv) * saturate((WV0[s] - fv) / wv) * bu * (1.0 - far);
  wall = lerp(wall, float3(0.66, 0.64, 0.60), sill);
  float course = (1.0 - far) * saturate(1.0 - abs(fmod(abs(cell.y), 4.0) - 0.0) * 10.0) * saturate((0.04 - fv) / wv);
  wall = lerp(wall, float3(0.66, 0.64, 0.60), course);
  frameC = wall;
  gR = 0.08; gM = 0.57 + 0.06 * r1; wR = 0.8; wM = 0.0;
}
float r3 = frac(sin(dot(floor(float2(u * 0.25, v * 0.34)) + float2(s * 7.0, brand * 57.0), float2(39.346, 11.135))) * 43758.5453);
glass *= lerp(1.0, 0.7 + 0.6 * r3, farU);
float gn = frac(sin(dot(floor(float2(h * 3.0, brand * 13.0 + z * 0.06)), float2(12.9898, 78.233))) * 43758.5453);
float streak = gn * (curtain > 0.5 ? 0.08 : 0.16);
float baseDark = 0.3 * saturate(1.0 - z / (3.5 + 4.0 * brand));
float3 base = lerp(frameC, glass, win) * (1.0 - streak) * (1.0 - baseDark);
Rough = lerp(wR, gR, win);
Metal = lerp(wM, gM, win);
Emis = float3(0.0, 0.0, 0.0);
if (z < 4.6) {
  float fh = frac(h / 4.0);
  float wq = max(foot / 4.0, 0.002);
  float wz = max(foot, 0.01);
  float bandH = saturate((fh - 0.05) / wq) * saturate((0.95 - fh) / wq);
  float shop = bandH * saturate((z - 0.35) / wz) * saturate((3.9 - z) / wz);
  float rs = frac(sin(floor(h / 4.0) * 12.9898 + brand * 78.233) * 43758.5453);
  float lit = rs < 0.85 ? 1.0 : 0.0;
  base = lerp(base, float3(0.05, 0.05, 0.05), shop);
  Rough = lerp(Rough, 0.05, shop);
  Metal = lerp(Metal, 0.3, shop);
  float strip = saturate((z - 3.25) / wz) * saturate((3.45 - z) / wz) * bandH;
  Emis = float3(1.0, 0.82, 0.6) * (shop * lit * (0.25 + 0.15 * frac(rs * 7.3)) + 2.5 * strip * lit) * ShopEmissive;
}
return base;
"""


def facade_code():
    st = sorted(CMAT["styles"], key=lambda s: s["index"])
    f3 = lambda key: ", ".join(f"float3({a:.4f}, {b:.4f}, {c:.4f})" for a, b, c in (s[key] for s in st))
    f1 = lambda vals: ", ".join(f"{v:.4f}" for v in vals)
    return FACADE_HLSL % {
        "WALL": f3("wall_rgb"), "GLASS": f3("glass_rgb"), "BAY": f1(s["bay_m"] for s in st), "FLR": f1(s["floor_m"] for s in st),
        "WU": f1(s["win_u"] for s in st), "WV0": f1(s["win_v0"] for s in st), "WV1": f1(s["win_v1"] for s in st),
        "MET": f1(s["metal"] for s in st), "KIND": f1(0.0 if s["kind"] == "curtain" else 1.0 for s in st),
        "BRICK": f1(1.0 if "brick" in s["name"].lower() else 0.0 for s in st)}


def usage(m):
    setp(m, "used_with_instanced_static_meshes", True, REP)
    MEL.set_base_material_usage(m, E.MaterialUsage.MATUSAGE_NANITE, True)


def build_facade():
    m, _ = rjlib.ensure_asset("M_Facade", G_MAT, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    usage(m)
    mb = rjlib.MatBuilder(m)
    wp = mb.node(E.MaterialExpressionWorldPosition, -900, 0)
    vc = mb.node(E.MaterialExpressionVertexColor, -900, 150)
    dp = mb.node(E.MaterialExpressionPixelDepth, -900, 300)
    pa = mb.scalar("PixelAngle", 0.0009, -900, 400)
    se = mb.scalar("ShopEmissive", 1.0, -900, 500)
    c = mb.custom(facade_code(), [("WP", wp), ("VC", vc), ("Dist", dp), ("PixelAngle", pa), ("ShopEmissive", se)], -500, 0,
                  extra_outputs=[("Rough", E.CustomMaterialOutputType.CMOT_FLOAT1), ("Metal", E.CustomMaterialOutputType.CMOT_FLOAT1),
                                 ("Emis", E.CustomMaterialOutputType.CMOT_FLOAT3)], desc="RJ facade (film styles)")
    mb.out(c, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(c, E.MaterialProperty.MP_ROUGHNESS, "Rough")
    mb.out(c, E.MaterialProperty.MP_METALLIC, "Metal")
    mb.out(c, E.MaterialProperty.MP_EMISSIVE_COLOR, "Emis")
    errs = MEL.recompile_material(m)
    REP.check("facade_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    return m


SIMPLE_HLSL = r"""
float3 c = Base;
c *= lerp(1.0, 0.82 + 0.36 * saturate(VC.r), VTint);
c.r *= lerp(1.0, 0.85 + 0.3 * saturate(VC.r), VTint);
if (CarPaint > 0.5) {
  float3 PAL[8] = {float3(0.80, 0.80, 0.78), float3(0.02, 0.02, 0.022), float3(0.45, 0.46, 0.47), float3(0.16, 0.16, 0.17),
                   float3(0.03, 0.06, 0.16), float3(0.40, 0.03, 0.03), float3(0.04, 0.10, 0.06), float3(0.50, 0.44, 0.34)};
  float2 o = floor(OP.xy * 0.1);                       // instance origin in 10 cm steps
  float3 p3 = frac(float3(o.xyx) * 0.1031);              // hash12 (Hoskins): stable for large inputs, no sin()
  p3 += dot(p3, p3.yzx + 33.33);
  float r = frac((p3.x + p3.y) * p3.z);
  c = PAL[(int)floor(r * 7.999)];
}
return c;
"""


def build_simple():
    m, _ = rjlib.ensure_asset("M_CitySimple", G_MAT, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    usage(m)
    mb = rjlib.MatBuilder(m)
    base = mb.vec("BaseColor", (0.5, 0.5, 0.5), -900, -200)
    vc = mb.node(E.MaterialExpressionVertexColor, -900, 0)
    vt = mb.scalar("VTint", 0.0, -900, 120)
    cp = mb.scalar("CarPaint", 0.0, -900, 200)
    zero = mb.const((0.0, 0.0, 0.0), -1100, 300)
    op = mb.node(E.MaterialExpressionTransformPosition, -900, 300)
    op.set_editor_property("transform_source_type", E.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    op.set_editor_property("transform_type", E.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    mb.link(zero, op)          # the instance origin (per instance for HISM): body and parts share it -> same paint
    c = mb.custom(SIMPLE_HLSL, [("Base", base), ("VC", vc), ("VTint", vt), ("CarPaint", cp), ("OP", op)], -500, 0, desc="RJ simple")
    mb.out(c, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(mb.scalar("Roughness", 0.5, -500, 200), E.MaterialProperty.MP_ROUGHNESS)
    mb.out(mb.scalar("Metallic", 0.0, -500, 280), E.MaterialProperty.MP_METALLIC)
    em = mb.op(E.MaterialExpressionMultiply, mb.vec("EmissiveColor", (1, 1, 1), -700, 400), mb.scalar("EmissiveStrength", 0.0, -700, 520), -500, 400)
    mb.out(em, E.MaterialProperty.MP_EMISSIVE_COLOR)
    errs = MEL.recompile_material(m)
    REP.check("simple_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    return m


UV_HLSL = r"""
float3 p = WP / Size;
return float4(p.x, p.y, p.x + p.y, p.z);
"""
NRM_HLSL = r"""
float3 n = normalize(N);
float3 t = float3(TN.x * Strength, TN.y * Strength, TN.z);
float3 top = normalize(float3(t.x, t.y, max(t.z, 0.05)));
return normalize(lerp(n, top * sign(n.z + 1e-4), W));
"""


def tex_param(mb, name, tex, uv, sampler, x, y):
    e = mb.node(E.MaterialExpressionTextureSampleParameter2D, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("texture", tex)
    e.set_editor_property("sampler_type", sampler)
    e.set_editor_property("sampler_source", E.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    mb.link(uv, e, "UVs")
    return e


def build_textured(tex):
    m, _ = rjlib.ensure_asset("M_CityTextured", G_MAT, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    usage(m)
    setp(m, "tangent_space_normal", False, REP)
    mb = rjlib.MatBuilder(m)
    wp = mb.node(E.MaterialExpressionWorldPosition, -1600, 0)
    size = mb.scalar("SizeCm", 300.0, -1600, 120)
    uv = mb.custom(UV_HLSL, [("WP", wp), ("Size", size)], -1400, 0, out_type=E.CustomMaterialOutputType.CMOT_FLOAT4, desc="RJ world uv")
    top = mb.node(E.MaterialExpressionComponentMask, -1200, -100, r=True, g=True, b=False, a=False); mb.link(uv, top)
    side = mb.node(E.MaterialExpressionComponentMask, -1200, 100, r=False, g=False, b=True, a=True); mb.link(uv, side)
    far = mb.op(E.MaterialExpressionDivide, top, 8.0, -1200, 250)
    nws = mb.node(E.MaterialExpressionVertexNormalWS, -1200, 400)
    nz = mb.node(E.MaterialExpressionComponentMask, -1050, 400, r=False, g=False, b=True, a=False); mb.link(nws, nz)
    nzabs = mb.node(E.MaterialExpressionAbs, -950, 400); mb.link(nz, nzabs)
    wsub = mb.op(E.MaterialExpressionSubtract, nzabs, 0.55, -850, 400)
    wmul = mb.op(E.MaterialExpressionMultiply, wsub, 5.0, -750, 400)
    w = mb.node(E.MaterialExpressionSaturate, -650, 400); mb.link(wmul, w)
    depth = mb.node(E.MaterialExpressionPixelDepth, -1200, 550)
    fd = mb.op(E.MaterialExpressionDivide, mb.op(E.MaterialExpressionSubtract, depth, 3000.0, -1100, 550), 12000.0, -1000, 550)
    fade = mb.node(E.MaterialExpressionSaturate, -900, 550); mb.link(fd, fade)
    C, N, M = E.MaterialSamplerType.SAMPLERTYPE_COLOR, E.MaterialSamplerType.SAMPLERTYPE_NORMAL, E.MaterialSamplerType.SAMPLERTYPE_MASKS
    a_top = tex_param(mb, "Albedo", tex["albedo"], top, C, -900, -400)
    a_far = tex_param(mb, "Albedo", tex["albedo"], far, C, -900, -250)
    a_side = tex_param(mb, "Albedo", tex["albedo"], side, C, -900, -100)
    at = mb.node(E.MaterialExpressionLinearInterpolate, -600, -350)
    mb.link(a_top, at, "A", "RGB"); mb.link(a_far, at, "B", "RGB"); mb.link(fade, at, "Alpha")
    alb = mb.node(E.MaterialExpressionLinearInterpolate, -400, -250)
    mb.link(a_side, alb, "A", "RGB"); mb.link(at, alb, "B"); mb.link(w, alb, "Alpha")
    des = mb.node(E.MaterialExpressionDesaturation, -320, -250)
    mb.link(alb, des, "")
    mb.link(mb.scalar("Desat", 0.0, -450, -180), des, "Fraction")
    tinted = mb.op(E.MaterialExpressionMultiply, des, mb.vec("Tint", (1, 1, 1), -600, -150), -250, -250)
    mb.out(tinted, E.MaterialProperty.MP_BASE_COLOR)
    r_top = tex_param(mb, "Rough", tex["roughness"], top, M, -900, 50)
    rmul = mb.op(E.MaterialExpressionMultiply, r_top, mb.scalar("RoughMul", 1.0, -700, 150), -500, 50)
    MEL.connect_material_expressions(r_top, "R", rmul, "A")
    mb.out(rmul, E.MaterialProperty.MP_ROUGHNESS)
    n_top = tex_param(mb, "Normal", tex["normal"], top, N, -900, 250)
    nrm = mb.custom(NRM_HLSL, [("N", nws), ("TN", (n_top, "RGB")), ("W", w), ("Strength", mb.scalar("NormalStrength", 1.0, -700, 330))],
                    -400, 250, desc="RJ top normal")
    mb.out(nrm, E.MaterialProperty.MP_NORMAL)
    errs = MEL.recompile_material(m)
    REP.check("textured_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    return m


TEXTURED = {"STREET_asphalt": "asphalt", "STREET_sidewalk": "concrete_sidewalk", "ROOF_membrane": "roof_gravel",
            "TOWER_roof_membrane": "roof_gravel", "TOWER_parapet": "concrete_wall", "STREET_median_grass": "grass"}
DESAT = {"STREET_asphalt": 0.85, "STREET_sidewalk": 0.85, "ROOF_membrane": 0.85, "TOWER_roof_membrane": 0.85, "TOWER_parapet": 0.85}
ROUGH_DEFAULT = {"CAR_paint": 0.3, "CAR_bus_paint": 0.35, "STREET_paint_white": 0.6, "STREET_paint_yellow": 0.6,
                 "STREET_manhole": 0.5, "ROOF_hvac_grime": 0.7}
METAL_DEFAULT = {"CAR_paint": 0.45}


def fnum(v, d):
    return float(v) if isinstance(v, (int, float)) else d


def build_instances(masters, texsets):
    mis = {}
    tex_means = TEXMEAN
    for name, c in sorted(CMAT["materials"].items()):
        mi, _ = rjlib.ensure_asset(f"MI_{name}", G_MAT, E.MaterialInstanceConstant, E.MaterialInstanceConstantFactoryNew())
        base = c["base_color"] if isinstance(c["base_color"], list) else c.get("base_color_fallback", c["viewport_color"])
        if name in TEXTURED:
            ts = TEXTURED[name]
            MEL.set_material_instance_parent(mi, masters["textured"])
            MEL.set_material_instance_texture_parameter_value(mi, "Albedo", texsets[ts]["albedo"])
            MEL.set_material_instance_texture_parameter_value(mi, "Normal", texsets[ts]["normal"])
            MEL.set_material_instance_texture_parameter_value(mi, "Rough", texsets[ts]["roughness"])
            rs = TEXJ[ts]["real_size_m"]
            MEL.set_material_instance_scalar_parameter_value(mi, "SizeCm", (rs[0] if isinstance(rs, list) else rs) * 100.0)
            mean = tex_means[ts]["albedo_lin"]
            desat = DESAT.get(name, 0.0)
            lum = 0.3 * mean[0] + 0.59 * mean[1] + 0.11 * mean[2]          # Desaturation node's default luminance factors
            mean = [m_ * (1 - desat) + lum * desat for m_ in mean]
            tint = [max(0.2, min(4.0, base[i] / max(mean[i], 1e-3))) for i in range(3)]   # match the film's colour on average
            MEL.set_material_instance_scalar_parameter_value(mi, "Desat", desat)
            MEL.set_material_instance_vector_parameter_value(mi, "Tint", E.LinearColor(tint[0], tint[1], tint[2], 1.0))
        else:
            MEL.set_material_instance_parent(mi, masters["simple"])
            MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", E.LinearColor(base[0], base[1], base[2], 1.0))
            rough = fnum(c["roughness"], ROUGH_DEFAULT.get(name, 0.5))
            if fnum(c.get("coat"), 0.0) > 0.5:
                rough = min(rough, 0.3)
            MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
            MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", fnum(c["metallic"], METAL_DEFAULT.get(name, 0.0)))
            es = fnum(c.get("emission_strength"), 0.0)
            if es > 0:
                ec = c["emission_color"] if isinstance(c["emission_color"], list) else base
                MEL.set_material_instance_vector_parameter_value(mi, "EmissiveColor", E.LinearColor(ec[0], ec[1], ec[2], 1.0))
                MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", es)
            if name == "TREE_leaves":
                MEL.set_material_instance_scalar_parameter_value(mi, "VTint", 1.0)
            if name in ("CAR_paint",):
                MEL.set_material_instance_scalar_parameter_value(mi, "CarPaint", 1.0)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        mis[name] = mi
    mis["M_Facade"] = masters["facade"]
    return mis


def step_mat():
    texsets = {}
    for ts in sorted(set(TEXTURED.values())):
        maps = TEXJ[ts]["maps"]
        texsets[ts] = {k: rjlib.import_texture(f"{WSRC}/textures/{maps[k]}", f"{G_TEX}/{ts}", f"T_{ts}_{k}",
                                               {"albedo": "basecolor", "normal": "normal", "roughness": "mask"}[k], REP)
                       for k in ("albedo", "normal", "roughness")}
    masters = {"facade": build_facade(), "simple": build_simple(), "textured": build_textured(texsets["asphalt"])}
    mis = build_instances(masters, texsets)
    # assign by slot name
    missing, nslots, nmesh = {}, 0, 0
    for m in MESHES:
        sm = rjlib.load(mesh_path(m))
        if sm is None:
            continue
        mats = list(sm.get_editor_property("static_materials"))
        for sl in mats:
            nm = str(sl.get_editor_property("material_slot_name"))
            mi = mis.get(nm)
            if mi is None:
                missing[nm] = missing.get(nm, 0) + 1
                continue
            sl.set_editor_property("material_interface", mi)
            nslots += 1
        sm.set_editor_property("static_materials", mats)
        EAL.save_loaded_asset(sm)
        nmesh += 1
    REP.check("material_assign", {"meshes": nmesh, "slots": nslots, "missing_slot_names": missing, "instances": len(mis)})


# ================================================================== look (m3_look: foliage)
LEAF_LOOK = {"base": (0.085, 0.14, 0.035), "subsurface": (0.16, 0.24, 0.04), "rough": 0.6, "near_fade_cm": 250.0,
             "fade_range_cm": 450.0, "forest_cull_m": 6000.0, "city_tree_cull_m": 4000.0}   # m4_world perf: forest 9 -> 6 km (build_forest.py)
LEAF_HLSL = r"""
float3 c = Base;
c *= 0.82 + 0.36 * saturate(VC.r);
c.r *= 0.85 + 0.3 * saturate(VC.r);
return c;
"""


DITHER_HLSL = r"""
if (Alpha >= 0.999) return 1.0;      // beyond the fade: plain opaque (no dither work)
float2 p = Parameters.SvPosition.xy + float(View.StateFrameIndexMod8) * float2(47.0, 17.0);
float n = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
return saturate(Alpha) + n - 0.5;
"""


# m4_look: leaves between the camera and the robot fade too (not only within 2.5-7 m of the camera): a cone from the camera
# (radius RJLeafCone.x) to the robot (radius .y), soft edge .z, ending .w cm in front of the robot centre. C++ (RJCharacterCamera
# .cpp) writes the camera / robot positions into MPC_RJLook every frame; RJTarget.w = 0 (the default, e.g. in the editor) = off.
MPC_NAME = "MPC_RJLook"
MPC_VECTORS = {"RJCam": (0.0, 0.0, 0.0, 0.0), "RJTarget": (0.0, 0.0, 0.0, 0.0), "RJLeafCone": (150.0, 480.0, 160.0, 120.0)}
CONE_HLSL = r"""
float3 d = Tgt.xyz - Cam.xyz;
float L = length(d);
if (Tgt.w < 0.5 || L < 10.0) return 1.0;
float3 u = d / L;
float s = dot(WP - Cam.xyz, u);
float3 perp = WP - (Cam.xyz + u * s);
float r = lerp(Cone.x, Cone.y, saturate(s / L));
float radial = saturate((length(perp) - r) / max(Cone.z, 1.0));
float past = saturate((s - (L - Cone.w)) / 150.0);
float behind = saturate(-s / 150.0);
return max(max(radial, past), behind);
"""


def build_mpc():
    mpc, created = rjlib.ensure_asset(MPC_NAME, G_MAT, E.MaterialParameterCollection, E.MaterialParameterCollectionFactoryNew())
    have = {str(v.get_editor_property("parameter_name")): v for v in mpc.get_editor_property("vector_parameters")}
    vecs = []
    for n, v in MPC_VECTORS.items():
        p = have.get(n) or E.CollectionVectorParameter()
        p.set_editor_property("parameter_name", n)
        p.set_editor_property("default_value", E.LinearColor(*v))
        vecs.append(p)
    mpc.set_editor_property("vector_parameters", vecs)
    EAL.save_loaded_asset(mpc)
    REP.check("leaf_mpc", {"created": created, "vectors": sorted(MPC_VECTORS)})
    return mpc


def mpc_param(mb, mpc, name, x, y):
    e = mb.node(E.MaterialExpressionCollectionParameter, x, y)
    e.set_editor_property("collection", mpc)
    e.set_editor_property("parameter_name", name)
    return e


# m5_fix: the forest was bare trunks from the air. Cause (A/B renders, mountain_pass 6-16 s): Nanite simplifies the leaf meshes
# (~18k separate leaf quads, 48-73k tris) like solid meshes, so leaves are decimated away with distance - beyond ~150 m at
# r.Nanite.MaxPixelsPerEdge 1, beyond ~60 m at the m4 perf gate's 2; the M_Leaves fades / MPC cone are not involved (cone off =
# same picture). Fix: Nanite shape preservation "Preserve Area" on the leaf meshes (the remaining triangles grow to keep the
# canopy's area). "Voxelize" (Nanite foliage) needs r.Nanite.Foliage + a voxel material usage; not used.
# RJ_LEAF_SHAPE=none|area|voxel overrides (tests).
LEAF_SHAPE = os.environ.get("RJ_LEAF_SHAPE", "area")
LEAF_KEEP = float(os.environ.get("RJ_LEAF_KEEP", "1.0"))   # Nanite keep-percent-triangles of the leaf meshes (1 = all)
# m5_fix perf (1440p, free-running, perf-gate method): the kept canopy costs Nanite raster - mountain_pass p95 15.9 -> 19.8 ms,
# forest_run 17.3 -> 18.5 (the m4 gate passed on the bare forest). Keep-percent 0.4 saves nothing (distance LODs dominate);
# the masked (pixel programmable) raster is ~1.2 ms: beyond LEAF_PP_DIST_CM from the camera the leaf instances raster as
# opaque (the near fade ends 7 m out, the camera -> robot cone at the robot, <= ~21 m; + tree radius <= ~8.5 m < 35 m) ->
# mountain_pass p95 18.2, forest_run 17.8 ms. r.Nanite.MaxPixelsPerEdge 3 / 4 (global, Config) would give ~-1.5 / -2.5 ms.
LEAF_PP_DIST_CM = 3500.0


def leaf_nanite_shape():
    enum = getattr(E, "NaniteShapePreservation", None)
    want = {"none": "NONE", "area": "PRESERVE_AREA", "voxel": "VOXELIZE"}.get(LEAF_SHAPE, "PRESERVE_AREA")
    done = {}
    if enum is None:
        REP.err("leaf_nanite_shape", "unreal.NaniteShapePreservation missing")
        return
    val = getattr(enum, want)
    for mm in MESHES:
        if not mm["mesh"].endswith("_leaves"):
            continue
        sm = rjlib.load(mesh_path(mm))
        if sm is None:
            continue
        ns = sm.get_editor_property("nanite_settings")
        before = str(ns.get_editor_property("shape_preservation"))
        keep0 = float(ns.get_editor_property("keep_percent_triangles"))
        if before != str(val) or abs(keep0 - LEAF_KEEP) > 1e-4:
            ns.set_editor_property("shape_preservation", val)
            ns.set_editor_property("keep_percent_triangles", LEAF_KEEP)
            sm.set_editor_property("nanite_settings", ns)
            EAL.save_loaded_asset(sm)
        done[mm["mesh"]] = {"before": before, "now": str(sm.get_editor_property("nanite_settings").get_editor_property("shape_preservation")),
                            "nanite": bool(ns.get_editor_property("enabled")),
                            "keep": [keep0, float(sm.get_editor_property("nanite_settings").get_editor_property("keep_percent_triangles"))]}
    REP.check("leaf_nanite_shape", done)


def build_leaves():
    """Two-sided foliage leaves (no black backsides), subsurface light through the canopy, dithered fade near the camera so the
    camera never sits inside a canopy (masked: Nanite programmable raster)."""
    m, _ = rjlib.ensure_asset("M_Leaves", G_MAT, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    usage(m)
    setp(m, "shading_model", E.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, REP)
    setp(m, "two_sided", True, REP)
    setp(m, "blend_mode", E.BlendMode.BLEND_MASKED, REP)
    setp(m, "opacity_mask_clip_value", 0.5, REP)
    L = LEAF_LOOK
    mb = rjlib.MatBuilder(m)
    base = mb.vec("BaseColor", L["base"], -900, -200)
    vc = mb.node(E.MaterialExpressionVertexColor, -900, 0)
    c = mb.custom(LEAF_HLSL, [("Base", base), ("VC", vc)], -500, 0, desc="RJ leaves")
    mb.out(c, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(mb.scalar("Roughness", L["rough"], -500, 200), E.MaterialProperty.MP_ROUGHNESS)
    ss = mb.op(E.MaterialExpressionMultiply, mb.vec("SubsurfaceColor", L["subsurface"], -900, 300), c, -500, 300)
    mb.out(ss, E.MaterialProperty.MP_SUBSURFACE_COLOR)
    # camera distance from world positions (PixelDepth is not usable in Nanite's masked raster pass: the forest vanished)
    wpn = mb.node(E.MaterialExpressionWorldPosition, -1300, 450)
    cpn = mb.node(E.MaterialExpressionCameraPositionWS, -1300, 550)
    dp = mb.node(E.MaterialExpressionDistance, -1100, 500)
    mb.link(wpn, dp, "A"); mb.link(cpn, dp, "B")
    f0 = mb.op(E.MaterialExpressionSubtract, dp, mb.scalar("NearFadeCm", L["near_fade_cm"], -1100, 600), -900, 500)
    f1 = mb.op(E.MaterialExpressionDivide, f0, mb.scalar("FadeRangeCm", L["fade_range_cm"], -1100, 680), -800, 500)
    fs = mb.node(E.MaterialExpressionSaturate, -700, 500)
    mb.link(f1, fs)
    # m4_look: camera -> robot cone fade (MPC_RJLook), combined with the near fade; shadows keep every leaf
    mpc = build_mpc()
    cone = mb.custom(CONE_HLSL, [("WP", wpn), ("Cam", (mpc_param(mb, mpc, "RJCam", -1300, 750), "")),
                                 ("Tgt", mpc_param(mb, mpc, "RJTarget", -1300, 850)), ("Cone", mpc_param(mb, mpc, "RJLeafCone", -1300, 950))],
                     -900, 800, out_type=E.CustomMaterialOutputType.CMOT_FLOAT1, desc="RJ leaf cone fade")
    both = mb.node(E.MaterialExpressionMin, -700, 650)
    mb.link(fs, both, "A"); mb.link(cone, both, "B")
    dith = mb.custom(DITHER_HLSL, [("Alpha", both)], -550, 500, out_type=E.CustomMaterialOutputType.CMOT_FLOAT1, desc="RJ dither fade")
    sw = mb.node(E.MaterialExpressionShadowReplace, -350, 500)   # "ShadowPassSwitch" in the editor
    mb.link(dith, sw, "Default"); mb.link(mb.const(1.0, -550, 650), sw, "Shadow")
    mb.out(sw, E.MaterialProperty.MP_OPACITY_MASK)
    errs = MEL.recompile_material(m)
    REP.check("leaves_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    mi = rjlib.load(f"{G_MAT}/MI_TREE_leaves")
    MEL.set_material_instance_parent(mi, m)
    MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", E.LinearColor(*L["base"], 1.0))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    REP.check("leaf_look", dict(L, cone=MPC_VECTORS["RJLeafCone"]))
    leaf_nanite_shape()
    # Lumen software tracing: leaf canopies get two-sided distance fields (solid blobs read black inside)
    SMES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or getattr(unreal, "EditorStaticMeshLibrary", None)
    done = []
    if SMES is None:
        REP.check("leaf_meshes_two_sided_df", "skipped: no static mesh editor API in this session")
        return
    for mm in MESHES:
        if mm["mesh"].endswith("_leaves"):
            sm = rjlib.load(mesh_path(mm))
            if sm is None:
                continue
            try:
                bs = SMES.get_lod_build_settings(sm, 0)
            except Exception as ex:
                REP.log("lod build settings unavailable", mm["mesh"], ex)
                continue
            if not bs.get_editor_property("generate_distance_field_as_if_two_sided"):
                bs.set_editor_property("generate_distance_field_as_if_two_sided", True)
                SMES.set_lod_build_settings(sm, 0, bs)
                EAL.save_loaded_asset(sm)
            done.append(mm["mesh"])
    REP.check("leaf_meshes_two_sided_df", done)


def step_look():
    build_leaves()
    world = load_world()
    L = LEAF_LOOK
    n = {"forest": 0, "city_trees": 0, "leaf_pp_dist": 0}
    for a in EAS.get_all_level_actors():
        tags = [str(t) for t in a.tags]
        if "RJForest" not in tags and "RJCity" not in tags:
            continue
        for h in a.get_components_by_class(E.HierarchicalInstancedStaticMeshComponent):
            sm = h.get_editor_property("static_mesh")
            nm = sm.get_name() if sm else ""
            if not nm.startswith("tree_"):
                continue
            if "RJForest" in tags:
                cull = 2500.0 if nm.endswith("_wood") else L["forest_cull_m"]   # m4_world: forest wood culls at 2.5 km (build_forest.py)
                h.set_cull_distances(0, int(cull * 100)); n["forest"] += 1
            elif nm.endswith(("_leaves", "_wood")):
                h.set_cull_distances(0, int(L["city_tree_cull_m"] * 100)); n["city_trees"] += 1
            if nm.endswith("_leaves"):
                setp(h, "nanite_pixel_programmable_distance", LEAF_PP_DIST_CM, REP); n["leaf_pp_dist"] += 1
    REP.check("tree_cull_components", n)
    saved = E.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    REP.log("saved dirty packages", saved)


# ================================================================== place
def load_world():
    ok = LES.load_level(MAP)
    REP.log("load_level", ok)
    if not ok:
        raise RuntimeError("L_World missing (run build_world.py first)")
    WPL = E.WorldPartitionBlueprintLibrary
    descs = WPL.get_actor_descs()
    WPL.load_actors([d.get_editor_property("guid") for d in descs])
    REP.log("loaded actor descs", len(descs))
    return E.EditorLevelLibrary.get_editor_world()


def clear_ours():
    old = [a for a in EAS.get_all_level_actors() if any(str(t) in ("RJCity", "RJForest") for t in a.tags)]
    if old:
        EAS.destroy_actors(old)
    REP.log("removed previous city/forest actors", len(old))


def profile(c):
    return "NoCollision" if c in (None, "None") else c


def tag(a, t):
    a.set_editor_property("tags", [t])


def step_place():
    world = load_world()
    clear_ours()
    t0 = time.time()
    n_static = 0
    missing = []
    for m in MESHES:
        if m["kind"] == "proto":
            continue
        sm = rjlib.load(mesh_path(m))
        if sm is None:
            missing.append(m["mesh"])
            continue
        a = EAS.spawn_actor_from_class(E.StaticMeshActor, E.Vector(0, 0, 0), E.Rotator(0, 0, 0))
        a.set_actor_label(m["mesh"])
        c = a.static_mesh_component
        c.set_static_mesh(sm)
        c.set_collision_profile_name(profile(m["collision"]))
        if m["kind"] == "street_decals":
            setp(c, "cast_shadow", False, REP)
        a.set_folder_path(f"City/{KIND_DIR[m['kind']]}")
        tag(a, "RJCity")
        n_static += 1
    REP.log("static actors", n_static, round(time.time() - t0, 1), "s")
    # instances
    inst = json.load(open(f"{CSRC}/city_instances.json"))
    protos = {m["mesh"]: m for m in MESHES if m["kind"] == "proto"}
    cells = {}
    counts = {}
    for e in inst:
        if e.get("group") == "film_traffic_f1" and not INCLUDE_TRAFFIC:
            continue
        T = e["transforms"]
        for k in range(len(T)):
            r = T[k]
            key = (int(math.floor(r[3] / INST_CELL_M)), int(math.floor(r[7] / INST_CELL_M)))
            cells.setdefault(key, {}).setdefault((e["proto"], e["collision"], e.get("cull_m", 0)), []).extend(r)
        counts[e["group"]] = counts.get(e["group"], 0) + len(T)
    meshes = {p: rjlib.load(mesh_path(protos[p])) for p in protos}
    n_inst = 0
    for (cx, cy), groups in sorted(cells.items()):
        a = EAS.spawn_actor_from_class(E.RJInstanceActor, E.Vector((cx + 0.5) * INST_CELL_M * 100, (cy + 0.5) * INST_CELL_M * 100, 0), E.Rotator(0, 0, 0))
        a.set_actor_label(f"CityInst_{cx}_{cy}")
        a.set_folder_path("City/Instances")
        tag(a, "RJCity")
        for (proto, coll, cull), flat in groups.items():
            sm = meshes.get(proto)
            if sm is None:
                missing.append(proto)
                continue
            n_inst += a.add_mesh_instances_flat(sm, flat, profile(coll) if coll != "None" else "None", float(cull) * 100.0)
    REP.log("instances", n_inst, "actors", len(cells), round(time.time() - t0, 1), "s")
    REP.check("instances", {"placed": n_inst, "cell_actors": len(cells), "by_group": counts, "traffic": INCLUDE_TRAFFIC})
    if INCLUDE_FOREST:
        # m4_world: forest cells + hidden RJ_Trunk trunk colliders (forest and city street trees) from build_forest.py
        import build_forest
        build_forest.place_forest(REP, EAS, meshes)
    REP.check("static_actors", n_static)
    REP.check("missing_meshes", sorted(set(missing)))
    t1 = time.time()
    saved = LES.save_current_level()
    REP.log("saved", saved, round(time.time() - t1, 1), "s")
    return world


# ================================================================== checks
def trace_down(world, x, y, z0, z1, ignore):
    hit = E.SystemLibrary.line_trace_single(world, E.Vector(x, y, z0), E.Vector(x, y, z1), E.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                            True, ignore, E.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    t = hit.to_tuple()
    blocking = t[0]
    if not blocking:
        return None
    loc = t[4]
    actor = t[9] if len(t) > 9 else None
    return loc.z, (actor.get_actor_label() if actor else "")


def step_check(world):
    out = {}
    tower = rjlib.load(f"{G_MESH}/Tower/SM_City_Tower")
    if tower is not None:
        bb = tower.get_bounding_box()
        out["tower_bounds_cm"] = [[round(bb.min.x), round(bb.min.y), round(bb.min.z)], [round(bb.max.x), round(bb.max.y), round(bb.max.z)]]
        out["tower_bounds_ok"] = (abs(bb.min.x + 3300) < 60 and abs(bb.max.x - 3300) < 60 and abs(bb.min.y + 102900) < 60
                                  and abs(bb.max.y + 93700) < 60 and abs(bb.min.z) < 5)
    LAND = E.get_editor_subsystem(E.LandscapeEditorSubsystem)
    lss = LAND.get_landscapes()
    if lss:
        ls = lss[0]
        res = LAND.get_landscape_resolution(ls)
        H = LAND.get_heightmap_data(ls, "")
        zs = []
        for j in range(int((-1029 + 8128) / 4), int((-937 + 8128) / 4) + 2):
            for i in range(int((-33 + 8128) / 4), int((33 + 8128) / 4) + 2):
                zs.append(H[j * res.x + i])
        out["tower_footprint_terrain_cm"] = [round(min(zs), 2), round(max(zs), 2)]
        out["tower_footprint_flat"] = max(zs) - min(zs) < 0.5 and max(zs) <= 0.0
        del H
    # lamp arms: local arm tip (3, 0, 9) m over the road (asphalt at z 0), base on the sidewalk (z 0.15)
    inst = json.load(open(f"{CSRC}/city_instances.json"))
    ignore = [a for a in EAS.get_all_level_actors() if isinstance(a, E.RJInstanceActor)]
    lamps = []
    for e in inst:
        if e["proto"] == "streetlight":
            lamps += e["transforms"]
    step = max(1, len(lamps) // 300)
    road = side = other = 0
    ex = []
    for r in lamps[::step]:
        tip = (r[0] * 3 + r[1] * 0 + r[2] * 9 + r[3], r[4] * 3 + r[5] * 0 + r[6] * 9 + r[7], r[8] * 3 + r[10] * 9 + r[11])
        ht = trace_down(world, tip[0] * 100, tip[1] * 100, 500.0, -500.0, ignore)
        hb = trace_down(world, r[3] * 100 + 0.0, r[7] * 100, 500.0, -500.0, ignore)
        zt = ht[0] if ht else None
        zb = hb[0] if hb else None
        ok = zt is not None and zb is not None and zt < 5.0 and zb > 8.0
        if ok:
            road += 1
        elif zt is None or zb is None:
            other += 1
        else:
            side += 1
        if len(ex) < 4:
            ex.append({"base_m": [round(r[3], 2), round(r[7], 2), round(r[11], 2)], "tip_m": [round(v, 2) for v in tip],
                       "tip_hit_z_cm": None if zt is None else round(zt, 1), "tip_hit": ht[1] if ht else "",
                       "base_hit_z_cm": None if zb is None else round(zb, 1), "base_hit": hb[1] if hb else ""})
    out["lamp_arms"] = {"sampled": len(lamps[::step]), "tip_over_road_and_base_on_sidewalk": road, "bad": side, "no_hit": other,
                        "examples": ex}
    # tower roof from the spawn: a trace down at the spawn point must hit the roof at ~240 m
    sp = trace_down(world, 0.0, -100000.0, 30000.0, 20000.0, [])
    out["spawn_roof_hit_cm"] = list(sp) if sp else None
    tot = 0
    for a in ignore:
        tot += a.get_total_instance_count()
    out["instance_total"] = tot
    out["content_mb"] = {"City": round(rjlib.folder_bytes("RobotJet/City") / 1e6, 1),
                         "Environment": round(rjlib.folder_bytes("RobotJet/Environment") / 1e6, 1)}
    REP.check("checks", out)


try:
    REP.log("steps", STEPS)
    complete = True
    if "import" in STEPS:
        complete = step_import()
    if not complete:
        REP.log("import incomplete: run again to continue (later steps skipped)")
    else:
        if "mat" in STEPS:
            step_mat()
        elif "facade" in STEPS:
            build_facade()   # m4_world: RJ_STEPS=facade = M_Facade only (far LOD)
        if "mat" in STEPS or "look" in STEPS or "leaves" in STEPS:
            if "look" in STEPS:
                step_look()
            else:
                build_leaves()   # m4_look: RJ_STEPS=leaves = M_Leaves + MPC_RJLook only
        world = None
        if "place" in STEPS:
            world = step_place()
        if "check" in STEPS:
            if world is None:
                world = load_world()
            step_check(world)
except Exception as ex:
    REP.err("top", ex)
REP.save()
