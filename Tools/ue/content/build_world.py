"""ue_content item 3 (Milestone 2): World Partition map /Game/RobotJet/Maps/L_World (re-runnable: the map is rebuilt from scratch;
build_city.py must run again afterwards because it places its actors into this map).
- landscape 4065^2 at 4 m (16 x 16 components, 2 x 127-quad sections) from SourceArt/world/terrain.json via
  LandscapeEditorSubsystem; location/scale from terrain.json ue_landscape_import (z exact to the 2.5 cm step)
- M_Landscape: Grass / Rock / Snow / Sand weight-blended CC0 layers (near/far tiling, distance-flattened normals, macro
  variation), weights from the four masks (ImportWeightmapFromFile), physical materials per layer
- water: one Single Layer Water slab (RJ_Water) per terrain.json water body at z -1.5 (bbox + margin; land hides the rest)
- sky / sun / clouds / fog / post per SPEC 5 (= L_Test), PlayerStart (tag Roof) from terrain.json spawn, GameMode RJGameMode
- streaming OFF (RJEditorLib.set_world_partition_streaming(world, False)), merged heights forced before saving
Needs: Tools/ue/content/prep_world.py run first (_gen/terrain_samples.json, _gen/water.json).
Run: Tools/ue/run_py.sh Tools/ue/content/build_world.py <tag>   -> _out/build_world.json"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, AT, MEL, setp

REP = rjlib.Report(os.environ.get("RJ_REPORT", "build_world"))
MAP = "/Game/RobotJet/Maps/L_World"
G_ENV = "/Game/RobotJet/Environment"
G_WORLD = f"{G_ENV}/World"
G_TEX = f"{G_ENV}/Textures"
G_LAYERS = f"{G_WORLD}/Layers"
G_PM = "/Game/RobotJet/Data/PhysMats"
WSRC = f"{rjlib.SA}/world"
GEN = f"{rjlib.R}/Tools/ue/content/_gen"
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LAND = unreal.get_editor_subsystem(unreal.LandscapeEditorSubsystem)
CUBE = "/Engine/BasicShapes/Cube.Cube"
T = json.load(open(f"{WSRC}/terrain.json"))
TEXJ = json.load(open(f"{WSRC}/textures/textures.json"))["textures"]
LAYERS = [("Grass", "grass", "PM_Soft", 0.85), ("Rock", "rock", "PM_Hard", 0.8), ("Snow", "snow", "PM_Snow", 0.6),
          ("Sand", "sand", "PM_Soft", 0.9)]   # (layer, texture set, phys mat, far roughness)
FAR_MUL = 9.0          # far tiling = 9 x the real size
FADE_CM = (2500.0, 9000.0)
STEPS = [s.strip() for s in os.environ.get("RJ_STEPS", "tex,mat,map,land,water,sky,save,check").split(",") if s.strip()]
# RJ_STEPS=look (m3_look): only re-apply LOOK to the existing map's sky/sun/fog/post actors (+ M_Water / M_Landscape when
# "mat" is also given), no landscape rebuild. The full build applies LOOK right after rjlib.build_sky.
B = rjlib.MatBuilder
E = unreal


# ------------------------------------------------------------------ textures
def textures():
    out = {}
    for _, ts, _, _ in LAYERS + [("", "rock_ground", "", 0)]:
        maps = TEXJ[ts]["maps"]
        d = {}
        for kind, key in (("basecolor", "albedo"), ("normal", "normal"), ("mask", "roughness")):
            if key in maps:
                d[key] = rjlib.import_texture(f"{WSRC}/textures/{maps[key]}", f"{G_TEX}/{ts}", f"T_{ts}_{key}", kind, REP)
        out[ts] = d
    REP.check("textures", {k: sorted(v) for k, v in out.items()})
    return out


def tex_node(mb, tex, uv, sampler, x, y):
    e = mb.node(E.MaterialExpressionTextureSample, x, y)
    e.set_editor_property("texture", tex)
    e.set_editor_property("sampler_type", sampler)
    e.set_editor_property("sampler_source", E.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    mb.link(uv, e, "UVs")
    return e


# ------------------------------------------------------------------ landscape material
# film-like target albedos (linear) per layer: lush grass, grey rock, bright snow, pale sand; (desaturation, target)
GRADE = {"Grass": (0.5, (0.055, 0.085, 0.032)), "Rock": (0.7, (0.16, 0.15, 0.14)), "Snow": (0.5, (0.72, 0.75, 0.8)),
         "Sand": (0.35, (0.30, 0.26, 0.19))}
TEXMEAN = json.load(open(f"{GEN}/tex_means.json"))


def layer_grade(L, ts):
    desat, target = GRADE[L]
    m = TEXMEAN[ts]["albedo_lin"]
    lum = 0.3 * m[0] + 0.59 * m[1] + 0.11 * m[2]
    m = [c * (1 - desat) + lum * desat for c in m]
    return desat, tuple(max(0.2, min(5.0, target[i] / max(m[i], 1e-3))) for i in range(3))


ROCK_TRI_HLSL = r"""
// m3_look: triplanar rock (cliffs read as rock, not stretched bands): near + far scale, whiteout-blended normals (world space)
// m4_world anti-tiling: each scale samples a domain-warped position (smooth value-noise offsets of +-Warp/2 tile with a
// ~2.7-tile period: no straight repeat grid), the far scale blends with a rotated 1.37x copy by a noise mask, a rotated
// 3.7 x far-scale sample modulates the luminance (macro overlay),
// value-noise brightness + warm/cool variation, soft horizontal strata on steep faces (canyon walls)
struct RJN {
  float h(float2 p) { float3 p3 = frac(float3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return frac((p3.x + p3.y) * p3.z); }
  float n(float2 p) { float2 i = floor(p); float2 f = frac(p); f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y); }
};
RJN q;
float3 n = normalize(N);
float3 w = pow(abs(n), 6.0); w /= max(w.x + w.y + w.z, 1e-4);
float3 Pm = WP * 0.01;
float2 pk = float2(Pm.x + 0.61 * Pm.z, Pm.y - 0.37 * Pm.z);
float m1 = q.n(pk / 23.0), m2 = q.n(pk / 87.0 + 17.3), m3 = q.n(pk / 7.0 + 5.1);
float3 alb = 0; float3 wn = 0;
float sizes[2] = {Size, Size * Far};
float k[2] = {1.0 - Fade, Fade};
float2x2 Rb = float2x2(0.8253, -0.5646, 0.5646, 0.8253);       // 34.4 deg
for (int i = 0; i < 2; i++) {
  float S = sizes[i];
  float2 wq = pk / (S * 0.027);
  float3 Pw = WP + (float3(q.n(wq + 1.7), q.n(wq + 9.2), q.n(wq + 4.4)) - 0.5) * (S * Warp);
  float2 ux = Pw.zy / S, uy = Pw.xz / S, uz = Pw.xy / S;
  float3 a = Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), ux).rgb * w.x
           + Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), uy).rgb * w.y
           + Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), uz).rgb * w.z;
  float2 gx = Texture2DSample(TN, GetMaterialSharedSampler(TNSampler, View.MaterialTextureBilinearWrapedSampler), ux).rg * 2 - 1;
  float2 gy = Texture2DSample(TN, GetMaterialSharedSampler(TNSampler, View.MaterialTextureBilinearWrapedSampler), uy).rg * 2 - 1;
  float2 gz = Texture2DSample(TN, GetMaterialSharedSampler(TNSampler, View.MaterialTextureBilinearWrapedSampler), uz).rg * 2 - 1;
  if (i == 1) {
    // far scale (what the jet sees on the canyon walls): blend with a rotated, 1.37x, offset copy by a ~1.5-tile noise mask
    float bm = smoothstep(0.3, 0.7, q.n(pk / (S * 0.016) + 3.3));
    float2 o = float2(0.37, 0.71);
    float2 rx = mul(Rb, ux * 1.37) + o, ry = mul(Rb, uy * 1.37) + o, rz = mul(Rb, uz * 1.37) + o;
    float3 a2 = Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), rx).rgb * w.x
              + Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), ry).rgb * w.y
              + Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), rz).rgb * w.z;
    float2x2 Rt = transpose(Rb);
    float2 hx = mul(Rt, Texture2DSample(TN, GetMaterialSharedSampler(TNSampler, View.MaterialTextureBilinearWrapedSampler), rx).rg * 2 - 1);
    float2 hy = mul(Rt, Texture2DSample(TN, GetMaterialSharedSampler(TNSampler, View.MaterialTextureBilinearWrapedSampler), ry).rg * 2 - 1);
    float2 hz = mul(Rt, Texture2DSample(TN, GetMaterialSharedSampler(TNSampler, View.MaterialTextureBilinearWrapedSampler), rz).rg * 2 - 1);
    a = lerp(a, a2, bm); gx = lerp(gx, hx, bm); gy = lerp(gy, hy, bm); gz = lerp(gz, hz, bm);
  }
  alb += a * k[i];
  float3 tx, ty, tz;
  tx.xy = gx; ty.xy = gy; tz.xy = gz;
  tx.z = sqrt(saturate(1 - dot(tx.xy, tx.xy))); ty.z = sqrt(saturate(1 - dot(ty.xy, ty.xy))); tz.z = sqrt(saturate(1 - dot(tz.xy, tz.xy)));
  float3 nx = float3(tx.xy * Strength + n.zy, abs(tx.z) * n.x);
  float3 ny = float3(ty.xy * Strength + n.xz, abs(ty.z) * n.y);
  float3 nz = float3(tz.xy * Strength + n.xy, abs(tz.z) * n.z);
  wn += normalize(nx.zyx * w.x + ny.xzy * w.y + nz.xyz * w.z) * k[i];
}
float S3 = Size * Far * 3.7;
float2x2 Rm = float2x2(0.8, -0.6, 0.6, 0.8);
float3 am = Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), mul(Rm, WP.zy / S3)).rgb * w.x
          + Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), mul(Rm, WP.xz / S3)).rgb * w.y
          + Texture2DSample(TA, GetMaterialSharedSampler(TASampler, View.MaterialTextureBilinearWrapedSampler), mul(Rm, WP.xy / S3)).rgb * w.z;
alb *= lerp(1.0, clamp(dot(am, float3(0.3, 0.59, 0.11)) / max(MeanL, 1e-3), 0.55, 1.6), Macro);
alb *= 0.84 + 0.32 * (0.6 * m1 + 0.4 * m3);
alb *= lerp(float3(1.05, 1.0, 0.94), float3(0.95, 0.99, 1.05), m2);
float strata = 0.5 + 0.5 * sin(Pm.z / 5.7 + m2 * 5.0 + m1 * 2.0);
float strata2 = 0.5 + 0.5 * sin(Pm.z / 1.9 + m3 * 3.0);
alb *= lerp(1.0, lerp(0.72, 1.16, strata) * lerp(0.92, 1.05, strata2), saturate(1.0 - n.z * 1.4) * Strata);
NrmW = normalize(lerp(wn, n, Fade * 0.5));
Slope = saturate((SlopeLo - n.z) / SlopeW);
return alb;
"""
ROCK_LOOK = {"size_m": 4.0, "far_mul": 9.0, "strength": 1.0, "slope_lo": 0.84, "slope_w": 0.14, "rough": 0.8,
             "warp": 0.55, "macro": 0.7, "strata": 0.9}   # m4_world: anti-tiling (warp / macro overlay / strata)
# m4_world: forest floor under the forests (forest_gen.py forest_mask.png, 16 m texels): darker, browner ground
FOREST_FLOOR = {"tint": (0.48, 0.55, 0.42), "strength": 1.0}


def rock_mean_lum():
    m = TEXMEAN["rock"]["albedo_lin"]
    return 0.3 * m[0] + 0.59 * m[1] + 0.11 * m[2]


def forest_mask_texture():
    """m4_world: (re)import _gen/forest_mask.png -> T_ForestMask (linear, grayscale, clamped)."""
    src = f"{GEN}/forest_mask.png"
    if not os.path.exists(src):
        return None
    rjlib.import_file(src, G_TEX, None, name="T_ForestMask", replace=True)
    t = rjlib.load(f"{G_TEX}/T_ForestMask")
    if t is None:
        return None
    setp(t, "srgb", False, REP)
    setp(t, "compression_settings", E.TextureCompressionSettings.TC_GRAYSCALE, REP)
    setp(t, "address_x", E.TextureAddress.TA_CLAMP, REP)
    setp(t, "address_y", E.TextureAddress.TA_CLAMP, REP)
    EAL.save_loaded_asset(t)
    return t


def landscape_material(tex):
    m, created = rjlib.ensure_asset("M_Landscape", G_WORLD, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    mb = B(m)
    wp = mb.node(E.MaterialExpressionWorldPosition, -3000, 0)
    xy = mb.node(E.MaterialExpressionComponentMask, -2800, 0, r=True, g=True, b=False, a=False)
    mb.link(wp, xy)
    depth = mb.node(E.MaterialExpressionPixelDepth, -2800, 400)
    fsub = mb.op(E.MaterialExpressionSubtract, depth, FADE_CM[0], -2650, 400)
    fdiv = mb.op(E.MaterialExpressionDivide, fsub, FADE_CM[1] - FADE_CM[0], -2500, 400)
    fade = mb.node(E.MaterialExpressionSaturate, -2350, 400)
    mb.link(fdiv, fade)
    flatn = mb.const((0.0, 0.0, 1.0), -2350, 520)
    vn = mb.node(E.MaterialExpressionVertexNormalWS, -3000, 800)
    # triplanar rock (m3_look): albedo + world normal + slope mask
    ta = mb.node(E.MaterialExpressionTextureObject, -3000, 1000, texture=tex["rock"]["albedo"])
    tn = mb.node(E.MaterialExpressionTextureObject, -3000, 1150, texture=tex["rock"]["normal"])
    R = ROCK_LOOK
    rock = mb.custom(ROCK_TRI_HLSL, [("TA", ta), ("TN", tn), ("WP", wp), ("N", vn), ("Size", mb.const(R["size_m"] * 100.0, -2800, 1300)),
                                     ("Far", mb.const(R["far_mul"], -2800, 1350)), ("Fade", fade),
                                     ("Strength", mb.scalar("RockNormalStrength", R["strength"], -2800, 1400)),
                                     ("SlopeLo", mb.scalar("RockSlopeLo", R["slope_lo"], -2800, 1450)),
                                     ("SlopeW", mb.scalar("RockSlopeW", R["slope_w"], -2800, 1500)),
                                     ("Warp", mb.scalar("RockWarp", R["warp"], -2800, 1550)),
                                     ("Macro", mb.scalar("RockMacro", R["macro"], -2800, 1600)),
                                     ("Strata", mb.scalar("RockStrata", R["strata"], -2800, 1650)),
                                     ("MeanL", mb.const(rock_mean_lum(), -2800, 1700))], -2500, 1000,
                     extra_outputs=[("NrmW", E.CustomMaterialOutputType.CMOT_FLOAT3), ("Slope", E.CustomMaterialOutputType.CMOT_FLOAT1)],
                     desc="RJ rock triplanar")
    rock_ts = mb.node(E.MaterialExpressionTransform, -2200, 1100)
    rock_ts.set_editor_property("transform_source_type", E.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    rock_ts.set_editor_property("transform_type", E.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    mb.link(rock, rock_ts, "", "NrmW")
    blends = {}
    for k, (pin, ytop) in enumerate((("base", -1200), ("normal", 0), ("rough", 1200))):
        lb = mb.node(E.MaterialExpressionLandscapeLayerBlend, -300, ytop)
        lb.set_editor_property("layers", [rjlib.mkstruct(E.LayerBlendInput, layer_name=L, blend_type=E.LandscapeLayerBlendType.LB_WEIGHT_BLEND,
                                                                         preview_weight=1.0 if i == 0 else 0.0)
                                          for i, (L, _, _, _) in enumerate(LAYERS)])
        blends[pin] = lb
    rock_graded = None
    for i, (L, ts, _, far_r) in enumerate(LAYERS):
        y = -1500 + i * 700
        size_cm = TEXJ[ts]["real_size_m"][0] * 100.0 if isinstance(TEXJ[ts]["real_size_m"], list) else TEXJ[ts]["real_size_m"] * 100.0
        uvn = mb.op(E.MaterialExpressionDivide, xy, size_cm, -2500, y)
        if L == "Rock":
            alb0, nrm = rock, rock_ts
        else:
            uvf = mb.op(E.MaterialExpressionDivide, xy, size_cm * FAR_MUL, -2500, y + 150)
            an = tex_node(mb, tex[ts]["albedo"], uvn, E.MaterialSamplerType.SAMPLERTYPE_COLOR, -2200, y)
            af = tex_node(mb, tex[ts]["albedo"], uvf, E.MaterialSamplerType.SAMPLERTYPE_COLOR, -2200, y + 200)
            alb0 = mb.node(E.MaterialExpressionLinearInterpolate, -1800, y)
            mb.link(an, alb0, "A", "RGB"); mb.link(af, alb0, "B", "RGB"); mb.link(fade, alb0, "Alpha")
            nn = tex_node(mb, tex[ts]["normal"], uvn, E.MaterialSamplerType.SAMPLERTYPE_NORMAL, -2200, y + 400)
            nrm = mb.node(E.MaterialExpressionLinearInterpolate, -1800, y + 300)
            mb.link(nn, nrm, "A", "RGB"); mb.link(flatn, nrm, "B"); mb.link(fade, nrm, "Alpha")
        # colour grade per layer toward the film's palette: desaturate, then tint (defaults from the texture means)
        desat, tint = layer_grade(L, ts)
        des = mb.node(E.MaterialExpressionDesaturation, -1650, y)
        mb.link(alb0, des, "")
        mb.link(mb.scalar(f"{L}Desat", desat, -1800, y + 100), des, "Fraction")
        alb = mb.op(E.MaterialExpressionMultiply, des, mb.vec(f"{L}Tint", tint, -1800, y + 180), -1550, y)
        if L == "Rock":
            rock_graded = alb
        rn = tex_node(mb, tex[ts]["roughness"], uvn, E.MaterialSamplerType.SAMPLERTYPE_MASKS, -2200, y + 600)
        rr = mb.node(E.MaterialExpressionLinearInterpolate, -1800, y + 500)
        mb.link(rn, rr, "A", "R"); mb.link(mb.const(far_r, -2000, y + 650), rr, "B"); mb.link(fade, rr, "Alpha")
        mb.link(alb, blends["base"], f"Layer {L}")
        mb.link(nrm, blends["normal"], f"Layer {L}")
        mb.link(rr, blends["rough"], f"Layer {L}")
    # macro variation: rock_ground albedo at 600 m tiling (breaks repetition seen from the jet)
    uvm = mb.op(E.MaterialExpressionDivide, xy, 60000.0, -600, -1700)
    mt = tex_node(mb, tex["rock_ground"]["albedo"], uvm, E.MaterialSamplerType.SAMPLERTYPE_COLOR, -400, -1700)
    mg = mb.node(E.MaterialExpressionComponentMask, -200, -1700, r=False, g=True, b=False, a=False)
    mb.link(mt, mg, "", "RGB")
    mgn = mb.op(E.MaterialExpressionDivide, mg, 0.155, -120, -1700)     # rock_ground mean G = 0.0775 (linear) -> 0.5 on average
    mgs = mb.node(E.MaterialExpressionSaturate, -100, -1650)
    mb.link(mgn, mgs)
    mvar = mb.node(E.MaterialExpressionLinearInterpolate, -50, -1700)
    mb.link(mb.const(0.8, -200, -1600), mvar, "A"); mb.link(mb.const(1.2, -200, -1550), mvar, "B"); mb.link(mgs, mvar, "Alpha")
    # steep slopes are rock whatever the weightmap says (m3_look: cliffs read as rock)
    bsl = mb.node(E.MaterialExpressionLinearInterpolate, 0, -1200)
    mb.link(blends["base"], bsl, "A"); mb.link(rock_graded, bsl, "B"); mb.link(rock, bsl, "Alpha", "Slope")
    nsl = mb.node(E.MaterialExpressionLinearInterpolate, 0, 0)
    mb.link(blends["normal"], nsl, "A"); mb.link(rock_ts, nsl, "B"); mb.link(rock, nsl, "Alpha", "Slope")
    rsl = mb.node(E.MaterialExpressionLinearInterpolate, 0, 1200)
    mb.link(blends["rough"], rsl, "A"); mb.link(mb.const(R["rough"], -100, 1300), rsl, "B"); mb.link(rock, rsl, "Alpha", "Slope")
    base = mb.op(E.MaterialExpressionMultiply, bsl, mvar, 150, -1200)
    # m4_world: forest floor (forest_mask.png over the landscape, row = Y): darker, browner ground under the forests, so a
    # forest reads as forest from several km even between the crowns (not on rock slopes)
    fm = forest_mask_texture()
    if fm is not None:
        uvo = mb.op(E.MaterialExpressionSubtract, xy, -812800.0, 150, -1900)
        uvf = mb.op(E.MaterialExpressionDivide, uvo, 1625600.0, 300, -1900)
        ft = tex_node(mb, fm, uvf, E.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, 450, -1900)
        fr = mb.node(E.MaterialExpressionComponentMask, 650, -1900, r=True, g=False, b=False, a=False)
        mb.link(ft, fr, "", "RGB")
        nsl1 = mb.node(E.MaterialExpressionOneMinus, 650, -1800)
        mb.link(rock, nsl1, "", "Slope")
        fa = mb.op(E.MaterialExpressionMultiply, fr, nsl1, 800, -1900)
        fa2 = mb.op(E.MaterialExpressionMultiply, fa, mb.scalar("ForestFloorStrength", FOREST_FLOOR["strength"], 650, -1750), 950, -1900)
        ftint = mb.node(E.MaterialExpressionLinearInterpolate, 1100, -1900)
        mb.link(mb.const((1.0, 1.0, 1.0), 950, -1800), ftint, "A")
        mb.link(mb.vec("ForestFloorTint", FOREST_FLOOR["tint"], 950, -1750), ftint, "B")
        mb.link(fa2, ftint, "Alpha")
        base = mb.op(E.MaterialExpressionMultiply, base, ftint, 1250, -1200)
    REP.check("forest_floor", {"mask": fm is not None, **FOREST_FLOOR})
    mb.out(base, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(nsl, E.MaterialProperty.MP_NORMAL)
    mb.out(rsl, E.MaterialProperty.MP_ROUGHNESS)
    errs = MEL.recompile_material(m)
    REP.check("landscape_material_errors", [str(e) for e in errs] if errs else [])
    REP.check("rock_look", ROCK_LOOK)
    EAL.save_loaded_asset(m)
    REP.log("M_Landscape", "created" if created else "rebuilt", "nodes", MEL.get_num_material_expressions(m))
    return m


# ------------------------------------------------------------------ water material
WATER_HLSL = r"""
// m4_look: unrolled waves (no local arrays) + a guard that never returns an invalid or downward normal.
float2 p = WP.xy * 0.01;
float fade = saturate(1.0 - Dist / 250000.0);
float2 d = float2(0.0, 0.0);
float2 dd; float k; float ph;
dd = normalize(float2(1.0, 0.3));  k = 6.2831853 / 9.0; ph = dot(dd, p) * k - sqrt(9.81 * k) * Time; d += dd * (0.05 * k * cos(ph));
dd = normalize(float2(-0.4, 1.0)); k = 6.2831853 / 4.3; ph = dot(dd, p) * k - sqrt(9.81 * k) * Time; d += dd * (0.035 * k * cos(ph));
dd = normalize(float2(0.7, -0.8)); k = 6.2831853 / 2.3; ph = dot(dd, p) * k - sqrt(9.81 * k) * Time; d += dd * (0.025 * k * cos(ph));
dd = normalize(float2(-1.0, -0.2)); k = 6.2831853 / 1.3; ph = dot(dd, p) * k - sqrt(9.81 * k) * Time; d += dd * (0.015 * k * cos(ph) * fade);
dd = normalize(float2(0.2, 0.9));  k = 6.2831853 / 0.7; ph = dot(dd, p) * k - sqrt(9.81 * k) * Time; d += dd * (0.008 * k * cos(ph) * fade);
float3 n = float3(-d.x, -d.y, 1.0);
n *= rsqrt(max(dot(n, n), 1e-6));
if (!(n.z > 0.0) || any(isnan(n))) n = float3(0.0, 0.0, 1.0);
return n;
"""
# m4_look: the water read near-black from above (sRGB (1, 4, 18) in the landings check) and dark from the beach.
# Measured in game (landings water case): the slab receives neither sun nor sky light (a lighter albedo, a tangent-space
# normal, an unrolled wave normal and a planet top below the sea each changed nothing; only an emissive term showed; cause
# not found), so the EMISSIVE carries the look: a blue-grey scatter floor (light scattered back out of the water body; nits,
# scales with exposure like a lit surface) + a Fresnel sky sheen toward grazing angles (beach view). Result: (61, 75, 91)
# from above (was (1, 4, 18)), (81, 96, 116) from the beach. If lighting starts reaching it, the albedo adds ~0.06-0.1.
WATER_LOOK = {"near": (0.06, 0.09, 0.105), "far": (0.05, 0.08, 0.10), "rough": 0.1, "scatter": (0.05, 0.068, 0.085),
              "sheen": (0.16, 0.19, 0.22), "sheen_exp": 4.0}


def water_material(pms):
    """m3_look: opaque Default Lit water (blue-grey albedo + wave normals, low roughness -> Lumen sky reflections). The Single
    Layer Water version rendered near-black from the beach and from altitude (deep absorption, no visible reflection)."""
    m, created = rjlib.ensure_asset("M_Water", G_WORLD, E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    setp(m, "shading_model", E.MaterialShadingModel.MSM_DEFAULT_LIT, REP)
    setp(m, "blend_mode", E.BlendMode.BLEND_OPAQUE, REP)
    # m4_look: tangent-space normal (the waves in the cube top face's tangent plane = world XY)
    setp(m, "tangent_space_normal", True, REP)
    setp(m, "phys_material", pms["PM_Water"], REP)
    mb = B(m)
    wp = mb.node(E.MaterialExpressionWorldPosition, -900, 0)
    tm = mb.node(E.MaterialExpressionTime, -900, 150)
    dp = mb.node(E.MaterialExpressionPixelDepth, -900, 250)
    n = mb.custom(WATER_HLSL, [("WP", wp), ("Time", tm), ("Dist", dp)], -600, 0, desc="RJ water waves")
    mb.out(n, E.MaterialProperty.MP_NORMAL)
    # depth-faded albedo: a touch greener/lighter near the camera (shallow read), deep blue-grey far away
    near = mb.vec("WaterColorNear", WATER_LOOK["near"], -900, -350)
    far = mb.vec("WaterColor", WATER_LOOK["far"], -900, -250)
    fd = mb.node(E.MaterialExpressionSaturate, -700, -150)
    mb.link(mb.op(E.MaterialExpressionDivide, dp, 30000.0, -800, -150), fd)
    col = mb.node(E.MaterialExpressionLinearInterpolate, -500, -300)
    mb.link(near, col, "A"); mb.link(far, col, "B"); mb.link(fd, col, "Alpha")
    mb.out(col, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(mb.scalar("Roughness", WATER_LOOK["rough"], -600, 300), E.MaterialProperty.MP_ROUGHNESS)
    fr = mb.node(E.MaterialExpressionFresnel, -800, 560, exponent=WATER_LOOK["sheen_exp"], base_reflect_fraction=0.02)
    sheen = mb.op(E.MaterialExpressionMultiply, mb.vec("SheenColor", WATER_LOOK["sheen"], -800, 660), fr, -600, 600)
    emis = mb.op(E.MaterialExpressionAdd, mb.vec("ScatterColor", WATER_LOOK["scatter"], -600, 460), sheen, -400, 500)
    mb.out(emis, E.MaterialProperty.MP_EMISSIVE_COLOR)
    mb.out(mb.const(0.5, -600, 380), E.MaterialProperty.MP_SPECULAR)
    errs = MEL.recompile_material(m)
    REP.check("water_material_errors", [str(e) for e in errs] if errs else [])
    REP.check("water_look", WATER_LOOK)
    EAL.save_loaded_asset(m)
    return m


# ------------------------------------------------------------------ look (m3_look: the film's cool look, measured vs the film)
# Sun: the atmosphere already tints the sun light (transmittance), so its colour is whiter than the film's lamp (1, .90, .76).
LOOK = {
    "sun_intensity": 10.0, "sun_color": (1.0, 0.97, 0.93), "sun_angle": 0.55,
    "sky_intensity": 2.0, "sky_color": (1.0, 1.0, 1.0),
    # the default volumetric cloud layer greyed the whole sky and, through the real-time sky capture, tinted every shadow
    # olive/sepia: off (the film's clouds were camera-ray-only cumulus)
    "cloud_visible": False,
    # SkyAtmosphere: hazier, whiter sky like the film's aerosol 0.7 (Mie x4), brighter sky fill (luminance 1.4)
    "atmosphere": {"mie_scattering_scale": 0.003996 * 4.0, "sky_luminance_factor": (1.4, 1.4, 1.4),
                   "aerial_pespective_view_distance_scale": 2.0},
    "planet_top_z_cm": -16000.0,   # m4_look: below every surface (terrain z_min -60 m, water -1.5 m)
    # height fog: film haze 28 % at 1 km / 43 % at 2 km toward a pale blue-white; brighter + a little more neutral than the
    # film's (0.55, 0.62, 0.72) because the 5600 K white balance cools it
    "fog": {"start_distance": 8000.0, "fog_density": 0.016, "fog_height_falloff": 0.2, "fog_max_opacity": 0.6,
            "fog_inscattering_luminance": (0.62 * 3.2, 0.67 * 3.2, 0.74 * 3.2)},
    # the unbound volume carries the same grade as the camera (RJCharacterCamera.cpp RJLook defaults)
    "post": {"white_temp": 5600.0, "bloom_intensity": 0.3, "vignette_intensity": 0.25, "motion_blur_amount": 0.25,
             "color_saturation": 0.95},
}


def apply_look(acts):
    """acts: label -> actor (Sun, SkyLight, VolumetricCloud, HeightFog, PostProcess)."""
    L = LOOK
    got = {}
    sun = acts.get("Sun")
    if sun:
        lc = sun.get_component_by_class(E.DirectionalLightComponent)
        setp(lc, "intensity", L["sun_intensity"], REP)
        c = L["sun_color"]
        setp(lc, "light_color", E.Color(r=int(round(c[0] * 255)), g=int(round(c[1] * 255)), b=int(round(c[2] * 255)), a=255), REP)
        setp(lc, "light_source_angle", L["sun_angle"], REP)
        got["sun"] = [L["sun_intensity"], list(c)]
    sl = acts.get("SkyLight")
    if sl:
        slc = sl.get_component_by_class(E.SkyLightComponent)
        setp(slc, "real_time_capture", True, REP)
        setp(slc, "intensity", L["sky_intensity"], REP)
        c = L["sky_color"]
        setp(slc, "light_color", E.Color(r=int(round(c[0] * 255)), g=int(round(c[1] * 255)), b=int(round(c[2] * 255)), a=255), REP)
        got["sky"] = [L["sky_intensity"], list(c)]
    cl = acts.get("VolumetricCloud")
    if cl:
        cl.set_actor_hidden_in_game(not L["cloud_visible"])
        got["cloud_visible"] = L["cloud_visible"]
    atm = acts.get("SkyAtmosphere")
    if atm:
        ac = atm.get_component_by_class(E.SkyAtmosphereComponent)
        for k, v in L["atmosphere"].items():
            setp(ac, k, E.LinearColor(v[0], v[1], v[2], 1.0) if isinstance(v, tuple) else v, REP)
        got["atmosphere"] = {k: list(v) if isinstance(v, tuple) else v for k, v in L["atmosphere"].items()}
        # m4_look: the planet's top sat at z 0, so the sea and rivers (-1.5 m) and the low terrain (down to -60 m) were
        # inside the planet; its top now sits at -160 m, below every surface (tested: no visible change on the water)
        mode = getattr(E.SkyAtmosphereTransformMode, "PLANET_TOP_AT_COMPONENT_TRANSFORM", None)
        if mode is not None:
            setp(ac, "transform_mode", mode, REP)
        atm.set_actor_location(E.Vector(0.0, 0.0, L["planet_top_z_cm"]), False, False)
        got["planet_top"] = [str(ac.get_editor_property("transform_mode")), atm.get_actor_location().z]
    fog = acts.get("HeightFog")
    if fog:
        fc = fog.get_component_by_class(E.ExponentialHeightFogComponent)
        for k, v in L["fog"].items():
            setp(fc, k, E.LinearColor(v[0], v[1], v[2], 1.0) if isinstance(v, tuple) else v, REP)
        got["fog"] = {k: list(v) if isinstance(v, tuple) else v for k, v in L["fog"].items()}
    ppv = acts.get("PostProcess")
    if ppv:
        st = ppv.get_editor_property("settings")
        for k, v in L["post"].items():
            setp(st, "override_" + k, True, REP)
            setp(st, k, E.Vector4(v, v, v, 1.0) if k == "color_saturation" else v, REP)
        ppv.set_editor_property("settings", st)
        got["post"] = L["post"]
    REP.check("look", got)


def look_actors():
    return {a.get_actor_label(): a for a in EAS.get_all_level_actors()
            if a.get_actor_label() in ("Sun", "SkyLight", "VolumetricCloud", "HeightFog", "PostProcess", "SkyAtmosphere")}


def step_look():
    ok = LES.load_level(MAP)
    REP.log("load_level", ok)
    if not ok:
        raise RuntimeError("L_World missing")
    acts = look_actors()
    REP.check("look_actors", sorted(acts))
    apply_look(acts)
    t0 = time.time()
    saved = E.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    REP.log("saved dirty packages", saved, round(time.time() - t0, 1), "s")


# ------------------------------------------------------------------ map
def fresh_map():
    if EAL.does_asset_exist(MAP):
        # the map is rebuilt from scratch: drop it and its external actor/object packages
        for d in ("/Game/__ExternalActors__/RobotJet/Maps/L_World", "/Game/__ExternalObjects__/RobotJet/Maps/L_World"):
            if EAL.does_directory_exist(d):
                REP.log("delete dir", d, EAL.delete_directory(d))
        REP.log("delete map", EAL.delete_asset(MAP))
        unreal.SystemLibrary.collect_garbage()
    ok = LES.new_level(MAP, True)
    REP.log("new WP level", ok)
    if not ok:
        raise RuntimeError("new_level failed")
    return unreal.EditorLevelLibrary.get_editor_world()


def layer_infos(pms):
    out = {}
    for L, _, pm, _ in LAYERS:
        path = f"{G_LAYERS}/LI_{L}"
        li = rjlib.load(path)
        if li is None:
            li = LAND.create_target_layer_info(L, G_LAYERS)
            # rename to our path when the subsystem picked its own name
            cur = li.get_path_name().split(".")[0]
            if cur != path:
                EAL.rename_asset(cur, path)
                li = rjlib.load(path)
        setp(li, "phys_material", pms[pm], REP)
        EAL.save_loaded_asset(li)
        out[L] = li
    return out


def landscape(mat, pms):
    imp = T["ue_landscape_import"]
    sc = imp["scale_xy_cm"]
    n = T["size"]
    half = (n - 1) * sc / 2.0
    loc = E.Vector(imp["location_cm"][0] + half, imp["location_cm"][1] + half, imp["location_cm"][2])   # centre
    t0 = time.time()
    ls = LAND.create_landscape(loc, E.Rotator(0, 0, 0), E.Vector(sc, sc, imp["scale_z"]), E.IntPoint(16, 16), 2, 127, mat, 4)
    REP.log("create_landscape", round(time.time() - t0, 1), "s")
    ls.set_actor_label("Landscape")
    res = LAND.get_landscape_resolution(ls)
    REP.check("landscape_resolution", [res.x, res.y])
    REP.check("landscape_actor_location", [ls.get_actor_location().x, ls.get_actor_location().y, ls.get_actor_location().z])
    t0 = time.time()
    LAND.import_heightmap_from_file(ls, "Layer", f"{WSRC}/{T['heightmap']}", False, False)
    REP.log("import heightmap", round(time.time() - t0, 1), "s")
    lis = layer_infos(pms)
    names = [str(x) for x in LAND.get_target_layer_names(ls)]
    REP.check("target_layers_from_material", names)
    for L, li in lis.items():
        if L not in names:
            LAND.add_target_layer(ls, L, li)
        else:
            LAND.set_target_layer_info(ls, L, li)
        t0 = time.time()
        LAND.import_weightmap_from_file(ls, "Layer", L, f"{WSRC}/{T['layers'][L]}", False, False)
        REP.log("weightmap", L, round(time.time() - t0, 1), "s")
    # collision profile: terrain = RJ_World (SPEC 2.8)
    try:
        bi = ls.get_editor_property("body_instance")
        bi.set_editor_property("collision_profile_name", "RJ_World")
        ls.set_editor_property("body_instance", bi)
        REP.check("landscape_collision_profile", str(ls.get_editor_property("body_instance").get_editor_property("collision_profile_name")))
    except Exception as ex:
        REP.log("landscape collision profile not set", ex)
        REP.check("landscape_collision_profile", f"default ({ex})")
    # weights read back at the sample points (edit layer 'Layer') vs the mask PNGs
    S = json.load(open(f"{GEN}/terrain_samples.json"))["samples"]
    werr = {}
    for L in lis:
        wd = LAND.get_weightmap_data(ls, "Layer", L)
        werr[L] = round(max(abs(wd[s["j"] * res.x + s["i"]] - s["w"][L]) for s in S), 4)
        del wd
    REP.check("weight_samples_max_abs_err", werr)
    t0 = time.time()
    merged = LAND.get_heightmap_data(ls, "")
    REP.log("merged read", len(merged), round(time.time() - t0, 1), "s")
    check_heights(merged, res)
    return ls


def check_heights(merged, res):
    S = json.load(open(f"{GEN}/terrain_samples.json"))
    errs, named = [], {}
    for s in S["samples"]:
        v = merged[s["j"] * res.x + s["i"]]
        e = v - s["z_cm"]
        errs.append(abs(e))
        if s["name"] != "rnd":
            named[s["name"]] = {"expected_cm": s["z_cm"], "got_cm": round(v, 3)}
    REP.check("height_samples", {"n": len(errs), "max_abs_err_cm": round(max(errs), 4), "named": named})
    mn, mx = min(merged), max(merged)
    REP.check("height_range_m", [round(mn / 100, 3), round(mx / 100, 3)])


# ------------------------------------------------------------------ water
def water(wmat):
    cube = unreal.load_asset(CUBE)
    W = json.load(open(f"{GEN}/water.json"))
    out = []
    for w in W:
        (x0, y0), (x1, y1) = w["min_m"], w["max_m"]
        z = w["z_m"] * 100.0
        a = EAS.spawn_actor_from_class(E.StaticMeshActor, E.Vector((x0 + x1) * 50.0, (y0 + y1) * 50.0, z - 5.0), E.Rotator(0, 0, 0))
        a.set_actor_label(f"Water_{w['name']}")
        a.set_actor_scale3d(E.Vector((x1 - x0) * 100.0 / 100.0, (y1 - y0) * 100.0 / 100.0, 0.1))
        c = a.static_mesh_component
        c.set_static_mesh(cube)
        c.set_material(0, wmat)
        c.set_collision_profile_name("RJ_Water")
        setp(c, "cast_shadow", False, REP)
        setp(c, "affect_distance_field_lighting", False, REP)
        setp(a, "is_spatially_loaded", False, REP)
        out.append([w["name"], x0, y0, x1, y1, w["z_m"]])
    REP.check("water_planes", out)


def player_start():
    sp = T["spawn"]
    x, y, z = sp["loc_m"]
    ps = EAS.spawn_actor_from_class(E.PlayerStart, E.Vector(x * 100.0, y * 100.0, z * 100.0 + 405.0),
                                    E.Rotator(roll=0.0, pitch=0.0, yaw=float(sp["yaw_deg"])))
    ps.set_actor_label("PlayerStart_Roof")
    setp(ps, "player_start_tag", "Roof", REP)
    setp(ps, "is_spatially_loaded", False, REP)
    REP.check("player_start", [x * 100.0, y * 100.0, z * 100.0 + 405.0, sp["yaw_deg"]])


try:
    REP.log("steps", STEPS)
    pms = {n: rjlib.load(f"{G_PM}/{n}") for n in ("PM_Hard", "PM_Soft", "PM_Snow", "PM_Water")}
    REP.check("phys_mats", {k: v is not None for k, v in pms.items()})
    if "mat" in STEPS or "map" in STEPS:
        tex = textures()
        lmat = landscape_material(tex)
        wmat = water_material(pms)
    if "lmat" in STEPS and "mat" not in STEPS and "map" not in STEPS:
        landscape_material(textures())   # m4_world: RJ_STEPS=lmat = M_Landscape only (rock anti-tiling, forest floor)
    if "wmat" in STEPS and "mat" not in STEPS and "map" not in STEPS:
        water_material(pms)   # m4_look: RJ_STEPS=wmat = M_Water only
    if "look" in STEPS and "map" not in STEPS:
        step_look()
    if "map" in STEPS:
        world = fresh_map()
        ls = landscape(lmat, pms)
        water(wmat)
        sky = rjlib.build_sky(REP, EAS, spatial=False)
        apply_look({a.get_actor_label(): a for a in sky})
        player_start()
        ws = world.get_world_settings()
        setp(ws, "default_game_mode", unreal.RJGameMode.static_class(), REP)
        ok = unreal.RJEditorLib.set_world_partition_streaming(world, False)
        REP.check("streaming_off_call", ok)
        REP.check("streaming_now", unreal.RJEditorLib.get_world_partition_streaming(world))
        LAND.get_heightmap_data(ls, "")       # force the merge right before saving
        t0 = time.time()
        saved = LES.save_current_level()
        rjlib.save_folder(G_ENV)
        REP.log("saved", saved, round(time.time() - t0, 1), "s")
        acts = EAS.get_all_level_actors()
        cls = {}
        for a in acts:
            k = a.get_class().get_name()
            cls[k] = cls.get(k, 0) + 1
        REP.check("actor_classes", cls)
        REP.check("game_mode", str(ws.get_editor_property("default_game_mode")))
        REP.check("map_exists", EAL.does_asset_exist(MAP))
        REP.check("content_mb", {"Maps+external": round(sum(os.path.getsize(os.path.join(dp, f)) for base in
                                  (f"{rjlib.R}/Content/RobotJet/Maps", f"{rjlib.R}/Content/__ExternalActors__/RobotJet/Maps/L_World")
                                  if os.path.isdir(base) for dp, _, fs in os.walk(base) for f in fs) / 1e6, 1),
                                  "Environment": round(rjlib.folder_bytes("RobotJet/Environment") / 1e6, 1)})
except Exception as ex:
    REP.err("top", ex)
REP.save()
