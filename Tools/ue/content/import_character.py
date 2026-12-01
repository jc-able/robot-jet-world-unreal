"""ue_content item 1: the character into UE (re-runnable, updates in place).
RJ_Character.fbx -> /Game/RobotJet/Character/SKEL_RobotJet + SK_Robot43/SK_Stage41/SK_Stage42/SK_Stage34/SK_Jet32
textures + M_RobotMaster + 12 MIs on the named slots; Burner_L/R/C sockets; bounds scale 1.5;
clips (clips/ and loco/) -> /Game/RobotJet/Character/Anims/<Clip>; one URJClipData per clip at /Game/RobotJet/Data/Clips/DA_<Clip>.
Steps by env RJ_STEPS (comma list; default all): mesh, mat, props, sockets, clips, data.
P44: M_RobotMaster gains the enemy tint (PaintTint, TintAmount, AccentTint, EyeGlow); props = SourceArt/props SM_ArmBlaster /
SM_Missile -> /Game/RobotJet/Props (+ M_PropSolid and 4 MIs on their slots); sockets also from SourceArt/props/sockets.json
(Muzzle_R, Gun_L/R/Nose, Missile_L/R); RJ_CLIPS = all | changed | comma list limits the clips + data steps.
Run: Tools/ue/run_py.sh Tools/ue/content/import_character.py <tag>  -> Tools/ue/content/_out/import_character.json"""
import sys, os, json, glob, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, AT, MEL, setp

REP = rjlib.Report("import_character")
CH = f"{rjlib.SA}/character"
G_CHAR = "/Game/RobotJet/Character"
G_TEX = f"{G_CHAR}/Textures"
G_MAT = f"{G_CHAR}/Materials"
G_ANIM = f"{G_CHAR}/Anims"
G_CLIPS = "/Game/RobotJet/Data/Clips"
SKEL = f"{G_CHAR}/SKEL_RobotJet"
MESHES = ["SK_Robot43", "SK_Stage41", "SK_Stage42", "SK_Stage34", "SK_Jet32"]
STEPS = [s.strip() for s in os.environ.get("RJ_STEPS", "mesh,mat,props,sockets,clips,data").split(",") if s.strip()]
# P44: which clips the clips/data steps touch. "all" (default) | "changed" (FBX newer than its AnimSequence, or not imported
# yet) | a comma list of clip names.
CLIP_SEL = os.environ.get("RJ_CLIPS", "all").strip()
G_PROPS = "/Game/RobotJet/Props"
PROPS = f"{rjlib.SA}/props"

# P44 enemy look (SPEC v3 7.2). Inputs are linear: the robot paint averages lum ~0.06. paint = MaskTex G (metallic) < 0.5;
# canopy / eye glass = MaskTex R (roughness) < ~0.15 (glass 0.08, paint 0.40); accents = the saturated warm (orange / amber)
# paint. Tinted paint keeps the texture's light/dark detail (luminance-scaled PaintTint, up to 3x for the light greys); x0.45
# so the enemy's gunmetal PaintTint (0.16, 0.17, 0.19) lands at ~0.075 linear on average: a dark steel grey, a little lighter
# and neutral next to the player's navy (x1.0 rendered as light silver in the first in-game check).
TINT_HLSL = r"""
float lum = dot(Base, float3(0.3, 0.59, 0.11));
float mx = max(Base.r, max(Base.g, Base.b));
float mn = min(Base.r, min(Base.g, Base.b));
float paint = 1.0 - saturate((Mask.g - 0.4) * 10.0);
float canopy = 1.0 - saturate((Mask.r - 0.12) * 20.0);
float accent = saturate((mx - mn - 0.08) * 10.0) * saturate((Base.r - Base.b) * 8.0) * (1.0 - canopy);
float3 t = PaintTint * min(lum / 0.06, 3.0) * 0.45;
t = lerp(t, AccentTint * saturate(lum * 2.5), accent);
t = lerp(t, Base * 0.35, canopy);
Emis = EyeGlow * canopy;
return lerp(Base, t, saturate(TintAmount) * paint);
"""


# ------------------------------------------------------------------ pipelines
def base_pipeline():
    p = unreal.InterchangeGenericAssetsPipeline()
    setp(p, "import_offset_uniform_scale", 1.0, REP)
    mp = p.get_editor_property("mesh_pipeline")
    setp(mp, "combine_skeletal_meshes_behavior", unreal.InterchangeCombineSkeletalMeshesBehavior.DO_NOT_COMBINE, REP)
    setp(mp, "import_morph_targets", True, REP)
    setp(mp, "create_physics_asset", False, REP)
    setp(mp, "import_static_meshes", False, REP)
    mat = p.get_editor_property("material_pipeline")
    setp(mat, "import_materials", False, REP)
    try:
        setp(mat.get_editor_property("texture_pipeline"), "import_textures", False, REP)
    except Exception as ex:
        REP.log("no texture_pipeline", ex)
    cm = p.get_editor_property("common_meshes_properties")
    setp(cm, "recompute_normals", False, REP)
    setp(cm, "recompute_tangents", True, REP)
    return p


def mesh_pipeline(skel):
    p = base_pipeline()
    sk = p.get_editor_property("common_skeletal_meshes_and_animations_properties")
    setp(sk, "import_only_animations", False, REP)
    if skel is not None:
        setp(sk, "skeleton", skel, REP)
    setp(p.get_editor_property("animation_pipeline"), "import_animations", False, REP)
    return p


def anim_pipeline(skel, name):
    p = base_pipeline()
    setp(p, "use_source_name_for_asset", False, REP)
    setp(p, "asset_name", name, REP)
    sk = p.get_editor_property("common_skeletal_meshes_and_animations_properties")
    setp(sk, "import_only_animations", True, REP)
    setp(sk, "skeleton", skel, REP)
    ap = p.get_editor_property("animation_pipeline")
    setp(ap, "import_animations", True, REP)
    setp(ap, "import_bone_tracks", True, REP)
    setp(ap, "animation_range", unreal.InterchangeAnimationRange.TIMELINE, REP)
    setp(ap, "use30_hz_to_bake_bone_animation", False)
    setp(ap, "custom_bone_animation_sample_rate", 120, REP)
    return p


# ------------------------------------------------------------------ 1a meshes + skeleton
def step_mesh():
    skel = rjlib.load(SKEL)
    REP.log("mesh import; existing skeleton:", skel is not None)
    paths = rjlib.import_file(f"{CH}/RJ_Character.fbx", G_CHAR, mesh_pipeline(skel))
    REP.log("imported", paths)
    if skel is None:
        # first import: rename the generated skeleton to SKEL_RobotJet
        cands = [p for p in EAL.list_assets(G_CHAR, recursive=False, include_folder=False)
                 if rjlib.asset_class(p) == "Skeleton"]
        REP.log("skeleton candidates", cands)
        if not cands:
            raise RuntimeError("no Skeleton created by the import")
        src = cands[0].split(".")[0]
        if not EAL.rename_asset(src, SKEL):
            raise RuntimeError(f"rename {src} -> {SKEL} failed")
        rjlib.save_folder(G_CHAR)
        rjlib.fix_redirectors(G_CHAR, REP)
    skel = unreal.load_asset(SKEL)
    rp = unreal.AnimPoseExtensions.get_reference_pose(skel)
    bones = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(rp)]
    REP.check("skeleton_bones", len(bones))
    REP.check("skeleton_has_ik_feet", "ik_foot_l" in bones and "ik_foot_r" in bones)
    sme = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    info = {}
    for m in MESHES:
        mesh = rjlib.load(f"{G_CHAR}/{m}")
        if mesh is None:
            REP.err(f"mesh {m} missing", RuntimeError("not imported"))
            continue
        msk = mesh.get_editor_property("skeleton")
        b = mesh.get_bounds()
        i = {"skeleton": msk.get_path_name() if msk else None,
             "verts": sme.get_num_verts(mesh, 0), "lods": sme.get_lod_count(mesh),
             "slots": [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("materials")],
             "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
             "physics_asset": str(mesh.get_editor_property("physics_asset"))}
        try:
            i["morphs"] = [str(n) for n in mesh.get_all_morph_target_names()]
        except Exception as ex:
            i["morphs_err"] = str(ex)
        info[m] = i
    REP.check("meshes", info)
    rjlib.save_folder(G_CHAR)


# ------------------------------------------------------------------ 1b textures + materials
def import_texture(fname, kind):
    stem = os.path.splitext(fname)[0]
    name = f"T_{stem}"
    path = f"{G_TEX}/{name}"
    t = rjlib.load(path)
    if t is None:
        rjlib.import_file(f"{CH}/textures/{fname}", G_TEX, None, name=name)
        t = rjlib.load(path)
    if t is None:
        raise RuntimeError(f"texture import failed {fname}")
    if kind == "basecolor":
        setp(t, "srgb", True, REP)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT, REP)
    elif kind == "normal":
        setp(t, "srgb", False, REP)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP, REP)
        setp(t, "flip_green_channel", True, REP)  # OpenGL (+Y) source -> UE DirectX convention
    else:
        setp(t, "srgb", False, REP)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_MASKS, REP)
    EAL.save_loaded_asset(t)
    return t


def build_master(tex0):
    m, created = rjlib.ensure_asset("M_RobotMaster", G_MAT, unreal.Material, unreal.MaterialFactoryNew())
    REP.log("M_RobotMaster created" if created else "M_RobotMaster rebuilt in place")
    MEL.delete_all_material_expressions(m)
    setp(m, "used_with_skeletal_mesh", True, REP)
    setp(m, "used_with_morph_targets", True, REP)   # SK_Robot43 carries NoseBend
    setp(m, "shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT, REP)
    E = unreal

    def tex_param(name, tex, sampler, x, y):
        e = MEL.create_material_expression(m, E.MaterialExpressionTextureSampleParameter2D, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("texture", tex)
        e.set_editor_property("sampler_type", sampler)
        return e

    def scalar(name, val, x, y):
        e = MEL.create_material_expression(m, E.MaterialExpressionScalarParameter, x, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", val)
        return e

    bc = tex_param("BaseColorTex", tex0["basecolor"], E.MaterialSamplerType.SAMPLERTYPE_COLOR, -900, -300)
    mk = tex_param("MaskTex", tex0["mask"], E.MaterialSamplerType.SAMPLERTYPE_MASKS, -900, 0)
    nm = tex_param("NormalTex", tex0["normal"], E.MaterialSamplerType.SAMPLERTYPE_NORMAL, -900, 350)
    # P44 enemy look (SPEC v3 7.2): base colour through the tint node; defaults (TintAmount 0, EyeGlow black) = the
    # unchanged player look. Enemy MIDs (RJEnemy.cpp) set PaintTint / TintAmount / AccentTint / EyeGlow.
    mb = rjlib.MatBuilder(m)
    tint = mb.custom(TINT_HLSL, [("Base", (bc, "RGB")), ("Mask", (mk, "RGB")),
                                 ("PaintTint", mb.vec("PaintTint", (1.0, 1.0, 1.0), -650, -520)),
                                 ("TintAmount", mb.scalar("TintAmount", 0.0, -650, -440)),
                                 ("AccentTint", mb.vec("AccentTint", (1.0, 0.05, 0.03), -650, -380)),
                                 ("EyeGlow", mb.vec("EyeGlow", (0.0, 0.0, 0.0), -650, -300))], -400, -400,
                     extra_outputs=[("Emis", E.CustomMaterialOutputType.CMOT_FLOAT3)], desc="RJ enemy tint (P44)")
    mb.out(tint, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(tint, E.MaterialProperty.MP_EMISSIVE_COLOR, "Emis")
    # roughness = mask.R * RoughnessScale
    rs = scalar("RoughnessScale", 1.0, -650, -60)
    mul = MEL.create_material_expression(m, E.MaterialExpressionMultiply, -450, -20)
    MEL.connect_material_expressions(mk, "R", mul, "A")
    MEL.connect_material_expressions(rs, "", mul, "B")
    MEL.connect_material_property(mul, "", E.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(mk, "G", E.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(mk, "B", E.MaterialProperty.MP_CUSTOM_DATA0)        # clear coat weight
    cr = scalar("CoatRoughness", 0.14, -450, 150)
    MEL.connect_material_property(cr, "", E.MaterialProperty.MP_CUSTOM_DATA1)         # clear coat roughness
    sp = scalar("Specular", 0.5, -450, 230)
    MEL.connect_material_property(sp, "", E.MaterialProperty.MP_SPECULAR)
    # normal = lerp((0,0,1), N, NormalStrength)
    flat = MEL.create_material_expression(m, E.MaterialExpressionConstant3Vector, -650, 300)
    flat.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
    ns = scalar("NormalStrength", 0.45, -650, 480)
    lp = MEL.create_material_expression(m, E.MaterialExpressionLinearInterpolate, -400, 380)
    MEL.connect_material_expressions(flat, "", lp, "A")
    MEL.connect_material_expressions(nm, "RGB", lp, "B")
    MEL.connect_material_expressions(ns, "", lp, "Alpha")
    MEL.connect_material_property(lp, "", E.MaterialProperty.MP_NORMAL)
    errs = MEL.recompile_material(m)
    REP.check("master_compile_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    return m


def step_mat():
    mats = json.load(open(f"{CH}/materials.json"))
    consts = mats.get("constants", {})
    slots = mats["slots"]
    tex = {}
    for slot, s in slots.items():
        tex[slot] = {k: import_texture(s[k]["file"], k) for k in ("basecolor", "normal", "mask")}
    REP.log("textures", sum(len(v) for v in tex.values()))
    first = "MS_Robot_0" if "MS_Robot_0" in tex else sorted(tex)[0]
    master = build_master(tex[first])
    mis = {}
    for slot, s in slots.items():
        name = "MI_" + slot.replace("MS_", "")
        mi, _ = rjlib.ensure_asset(name, G_MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, master)
        MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex[slot]["basecolor"])
        MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", tex[slot]["mask"])
        MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", tex[slot]["normal"])
        MEL.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(s.get("normal_strength", 0.45)))
        MEL.set_material_instance_scalar_parameter_value(mi, "Specular", float(consts.get("specular", 0.5)))
        MEL.set_material_instance_scalar_parameter_value(mi, "CoatRoughness", float(consts.get("paint_coat_roughness", 0.14)))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        mis[slot] = mi
    # assign on the meshes by slot name
    assigned = {}
    for m in MESHES:
        mesh = rjlib.load(f"{G_CHAR}/{m}")
        if mesh is None:
            continue
        arr = list(mesh.get_editor_property("materials"))
        names = []
        for sm in arr:
            sn = str(sm.get_editor_property("material_slot_name"))
            isn = str(sm.get_editor_property("imported_material_slot_name"))
            mi = mis.get(sn) or mis.get(isn)
            if mi is None:
                REP.err(f"{m} slot {sn}/{isn} has no instance", RuntimeError("unmatched slot"))
            else:
                sm.set_editor_property("material_interface", mi)
            names.append([sn, mi.get_name() if mi else None])
        mesh.set_editor_property("materials", arr)
        EAL.save_loaded_asset(mesh)
        assigned[m] = names
    REP.check("material_slots", assigned)
    # read back one instance
    mi = mis.get("MS_Jet32")
    if mi:
        REP.check("MI_Jet32_NormalStrength", MEL.get_material_instance_scalar_parameter_value(mi, "NormalStrength"))


# ------------------------------------------------------------------ 1c sockets + bounds
def step_sockets():
    skel = unreal.load_asset(SKEL)
    socks = dict(json.load(open(f"{CH}/burner_sockets.json"))["sockets"])
    # P44: Muzzle_R (FOREARM_R), Gun_L / Gun_R / Gun_Nose and Missile_L / Missile_R (bone `body`), same format
    if os.path.exists(f"{PROPS}/sockets.json"):
        socks.update(json.load(open(f"{PROPS}/sockets.json"))["sockets"])
    res = {}
    for name, s in socks.items():
        loc = unreal.Vector(*[float(v) for v in s["location_cm"]])
        r = s["rotation_deg"]
        rot = unreal.Rotator(roll=float(r["roll"]), pitch=float(r["pitch"]), yaw=float(r["yaw"]))
        res[name] = bool(unreal.RJEditorLib.add_skeleton_socket(skel, name, s["bone"], loc, rot))
    EAL.save_loaded_asset(skel)
    REP.check("sockets_added", res)
    bounds = {}
    for m in MESHES:
        mesh = rjlib.load(f"{G_CHAR}/{m}")
        if mesh is None:
            continue
        ok = unreal.RJEditorLib.set_skeletal_mesh_bounds_scale(mesh, 1.5)
        EAL.save_loaded_asset(mesh)
        b = mesh.get_bounds()
        bounds[m] = [ok, round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)]
    REP.check("bounds_scale_1.5", bounds)


# ------------------------------------------------------------------ P44 props (SM_ArmBlaster, SM_Missile)
# Slot -> (paint linear colour, metallic, roughness, glow HDR colour). MS_Robot = the robot's average paint (linear mean of
# the MS_Robot_* basecolours ~(0.05, 0.06, 0.075)); the glows: player blaster cyan (enemies: a MID sets GlowColor red),
# missile nozzle orange. Every MI keeps PaintTint / TintAmount so the enemy MIDs of M_RobotMaster work on the props too.
PROP_SLOTS = {"MS_Robot": ("MI_Prop_RobotPaint", (0.052, 0.060, 0.076), 0.15, 0.40, (0.0, 0.0, 0.0)),
              "M_BlasterGlow": ("MI_Prop_BlasterGlow", (0.20, 0.90, 1.00), 0.0, 0.30, (0.6, 2.7, 3.0)),
              "M_Missile": ("MI_Prop_Missile", (0.62, 0.62, 0.60), 0.35, 0.45, (0.0, 0.0, 0.0)),
              "M_MissileGlow": ("MI_Prop_MissileGlow", (1.00, 0.50, 0.15), 0.0, 0.30, (6.0, 3.0, 0.9))}
PROP_SRC = {"SM_ArmBlaster": "SM_ArmBlaster.fbx", "SM_Missile": "SM_Missile.fbx"}

PROP_HLSL = r"""
float3 b = lerp(Base, PaintTint * dot(Base, float3(0.3, 0.59, 0.11)) / 0.06, saturate(TintAmount));
return b;
"""


def prop_pipeline(name):
    p = unreal.InterchangeGenericAssetsPipeline()
    setp(p, "import_offset_uniform_scale", 1.0, REP)
    setp(p, "use_source_name_for_asset", False, REP)
    setp(p, "asset_name", name, REP)
    mp = p.get_editor_property("mesh_pipeline")
    setp(mp, "import_static_meshes", True, REP)
    setp(mp, "import_skeletal_meshes", False, REP)
    setp(mp, "combine_static_meshes", True, REP)
    setp(mp, "import_collision", False, REP)
    setp(mp, "build_nanite", False, REP)
    setp(mp, "generate_lightmap_u_vs", False)
    setp(p.get_editor_property("animation_pipeline"), "import_animations", False, REP)
    mat = p.get_editor_property("material_pipeline")
    setp(mat, "import_materials", False, REP)
    try:
        setp(mat.get_editor_property("texture_pipeline"), "import_textures", False, REP)
    except Exception as ex:
        REP.log("no texture_pipeline", ex)
    cm = p.get_editor_property("common_meshes_properties")
    setp(cm, "recompute_normals", False, REP)
    setp(cm, "recompute_tangents", True, REP)
    return p


def build_prop_master():
    E = unreal
    m, _ = rjlib.ensure_asset("M_PropSolid", f"{G_PROPS}/Materials", E.Material, E.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    mb = rjlib.MatBuilder(m)
    base = mb.vec("BaseColor", (0.052, 0.060, 0.076), -900, -300)
    c = mb.custom(PROP_HLSL, [("Base", base), ("PaintTint", mb.vec("PaintTint", (1.0, 1.0, 1.0), -900, -200)),
                              ("TintAmount", mb.scalar("TintAmount", 0.0, -900, -120))], -500, -250, desc="RJ prop tint (P44)")
    mb.out(c, E.MaterialProperty.MP_BASE_COLOR)
    mb.out(mb.scalar("Metallic", 0.15, -500, -60), E.MaterialProperty.MP_METALLIC)
    mb.out(mb.scalar("Roughness", 0.4, -500, 20), E.MaterialProperty.MP_ROUGHNESS)
    mb.out(mb.vec("GlowColor", (0.0, 0.0, 0.0), -500, 100), E.MaterialProperty.MP_EMISSIVE_COLOR)
    errs = MEL.recompile_material(m)
    REP.check("prop_master_compile_errors", [str(e) for e in errs] if errs else [])
    EAL.save_loaded_asset(m)
    mis = {}
    for slot, (name, col, met, rough, glow) in PROP_SLOTS.items():
        mi, _ = rjlib.ensure_asset(name, f"{G_PROPS}/Materials", E.MaterialInstanceConstant, E.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, m)
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", E.LinearColor(col[0], col[1], col[2], 1.0))
        MEL.set_material_instance_vector_parameter_value(mi, "GlowColor", E.LinearColor(glow[0], glow[1], glow[2], 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(met))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(rough))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi)
        mis[slot] = mi
    return mis


def _num_verts(sm):
    try:
        return int(sm.get_num_vertices(0))
    except Exception as ex:
        return f"n/a ({ex})"[:80]


def step_props():
    E = unreal
    mis = build_prop_master()
    want = json.load(open(f"{PROPS}/props.json"))
    res = {}
    for name, fname in PROP_SRC.items():
        src = f"{PROPS}/{fname}"
        path = f"{G_PROPS}/{name}"
        try:
            before = set(EAL.list_assets(G_PROPS, recursive=False, include_folder=False)) if EAL.does_directory_exist(G_PROPS) else set()
            imported = rjlib.import_file(src, G_PROPS, prop_pipeline(name), name=name)
            sm = rjlib.load(path)
            if sm is None or not isinstance(sm, E.StaticMesh):
                new = [p for p in EAL.list_assets(G_PROPS, recursive=False, include_folder=False)
                       if p not in before and rjlib.asset_class(p) == "StaticMesh"]
                REP.log(name, "not at its path; new:", new, "imported:", imported)
                if new:
                    EAL.rename_asset(new[0].split(".")[0], path)
                    sm = rjlib.load(path)
            if sm is None:
                raise RuntimeError("no StaticMesh")
            mats = list(sm.get_editor_property("static_materials"))
            slots = []
            for sm_mat in mats:
                sn = str(sm_mat.get_editor_property("material_slot_name"))
                isn = str(sm_mat.get_editor_property("imported_material_slot_name"))
                mi = mis.get(sn) or mis.get(isn)
                if mi is None:
                    REP.err(f"{name} slot {sn}/{isn}", RuntimeError("no MI for this slot"))
                else:
                    sm_mat.set_editor_property("material_interface", mi)
                slots.append([sn, mi.get_name() if mi else None])
            sm.set_editor_property("static_materials", mats)
            try:
                bs = sm.get_editor_property("body_setup")
                if bs:
                    bs.set_editor_property("collision_trace_flag", E.CollisionTraceFlag.CTF_USE_DEFAULT)
            except Exception:
                pass
            EAL.save_loaded_asset(sm)
            bb = sm.get_bounding_box()
            w = want.get(name, {}).get("bounds_cm", {})
            got = {"min": [round(bb.min.x, 1), round(bb.min.y, 1), round(bb.min.z, 1)],
                   "max": [round(bb.max.x, 1), round(bb.max.y, 1), round(bb.max.z, 1)]}
            ok = bool(w) and all(abs(a - b) <= 1.0 for k in ("min", "max") for a, b in zip(got[k], w[k]))
            res[name] = {"slots": slots, "bounds_cm": got, "want_bounds_cm": w, "bounds_ok": ok,
                         "verts": _num_verts(sm)}
            if not ok:
                REP.err(f"{name} bounds", RuntimeError(json.dumps(res[name])))
        except Exception as ex:
            REP.err(f"prop {name}", ex)
    REP.check("props", res)
    rjlib.save_folder(G_PROPS)


# ------------------------------------------------------------------ 1d clips
_SELECTED = None


def _clip_selected(name, fbx):
    if CLIP_SEL == "all":
        return True
    if CLIP_SEL == "changed":
        ua = f"{rjlib.R}/Content{G_ANIM[len('/Game'):]}/{name}.uasset"
        return (not os.path.exists(ua)) or os.path.getmtime(fbx) > os.path.getmtime(ua)
    return name in [c.strip() for c in CLIP_SEL.split(",")]


def clip_sidecars():
    """The selection is made once per run (the clips step's import makes "changed" clips current; data uses the same set)."""
    global _SELECTED
    out = []
    for folder in (f"{CH}/clips", f"{CH}/loco"):
        for j in sorted(glob.glob(f"{folder}/A_*.json")):
            fbx = j[:-5] + ".fbx"
            if os.path.exists(fbx):
                sc = json.load(open(j))
                if _SELECTED is None or sc["clip"] in _SELECTED:
                    out.append((sc, fbx))
    if _SELECTED is None:
        out = [(sc, f) for sc, f in out if _clip_selected(sc["clip"], f)]
        _SELECTED = {sc["clip"] for sc, _ in out}
        REP.check("clips_selected", sorted(_SELECTED))
    return out


def step_clips():
    skel = unreal.load_asset(SKEL)
    res = {}
    for sc, fbx in clip_sidecars():
        name = sc["clip"]
        path = f"{G_ANIM}/{name}"
        try:
            before = set(EAL.list_assets(G_ANIM, recursive=False, include_folder=False)) if EAL.does_directory_exist(G_ANIM) else set()
            paths = rjlib.import_file(fbx, G_ANIM, anim_pipeline(skel, name), name=name)
            seq = rjlib.load(path)
            if seq is None:  # the name option was ignored: rename the new sequence
                new = [p for p in EAL.list_assets(G_ANIM, recursive=False, include_folder=False)
                       if p not in before and rjlib.asset_class(p) == "AnimSequence"]
                REP.log(name, "not at its path; new:", new, "imported:", paths)
                if new:
                    EAL.rename_asset(new[0].split(".")[0], path)
                    seq = rjlib.load(path)
            if seq is None:
                raise RuntimeError(f"no AnimSequence for {name}")
            keys = unreal.AnimationLibrary.get_num_keys(seq)
            length = seq.get_play_length()
            want = int(round(float(sc["duration"]) * 120)) + 1
            ok = (keys == want) and abs(length - float(sc["duration"])) < 0.5 / 120 + 1e-4
            sk2 = seq.get_editor_property("skeleton")
            res[name] = {"keys": keys, "want_keys": want, "len": round(length, 5), "dur": sc["duration"], "ok": ok,
                         "skeleton_ok": bool(sk2 and sk2.get_path_name() == skel.get_path_name())}
            EAL.save_loaded_asset(seq)
            if not ok:
                REP.err(f"clip {name} frames", RuntimeError(json.dumps(res[name])))
            REP.log("clip", name, res[name])
        except Exception as ex:
            REP.err(f"clip {name}", ex)
    rjlib.fix_redirectors(G_ANIM, REP)
    REP.check("clips", res)


# ------------------------------------------------------------------ 1e URJClipData
def fnum(v, default=-1.0):
    return float(v) if v is not None else default


def fill_clip_data(da, sc, seq):
    E = unreal
    da.set_editor_property("anim", seq)
    da.set_editor_property("clip_name", sc["clip"])
    da.set_editor_property("duration", float(sc["duration"]))
    da.set_editor_property("fps", float(sc.get("fps", 120)))
    ff = sc.get("frames_film") or [0, 0]
    da.set_editor_property("frames_film", E.Vector2D(float(ff[0] or 0), float(ff[1] or 0)))
    da.set_editor_property("carrier_speed", float(sc.get("carrier_speed") or 0.0) * 100.0)
    da.set_editor_property("loop", bool(sc.get("loop")))
    da.set_editor_property("push_foot", sc.get("push_foot") or "")
    da.set_editor_property("takeoff_time", fnum(sc.get("takeoff_time")))
    da.set_editor_property("switch_t", fnum(sc.get("switch_t")))
    da.set_editor_property("phases", [E.RJPhase(t0=float(p["t0"]), t1=float(p["t1"]), air=(p.get("kind") == "air"))
                                      for p in sc.get("phases", [])])
    bnds = []
    for b in sc.get("boundaries", []):
        c = b.get("centroid_above_root_cm") or [0.0, 0.0]
        bnds.append(E.RJBoundary(t=float(b["t"]), kind=b.get("kind", ""), centroid_before=float(c[0]), centroid_after=float(c[1])))
    da.set_editor_property("boundaries", bnds)
    st = []
    for stage, ivs in (sc.get("stages") or {}).items():
        for iv in ivs:
            st.append(E.RJStageInterval(stage=int(stage), t0=float(iv[0]), t1=float(iv[1])))
    st.sort(key=lambda s: (s.t0, s.stage))
    da.set_editor_property("stage_on", st)
    da.set_editor_property("events", [E.RJClipEvent(t=float(e["t"]), name=e["name"], side=e.get("side") or "")
                                      for e in sc.get("events", [])])
    nb = (sc.get("morph") or {}).get("NoseBend") or []
    da.set_editor_property("nose_bend", [E.Vector2D(float(k[0]), float(k[1])) for k in nb])
    da.set_editor_property("centroid", [E.RJCentroidKey(t=float(r[0]), loc=E.Vector(float(r[1]), float(r[2]), float(r[3])))
                                        for r in sc.get("centroid", [])])
    fl = []
    for side, ivs in (sc.get("foot_flat") or {}).items():
        for iv in ivs:
            fl.append(E.RJFootFlat(side=side, t0=float(iv[0]), t1=float(iv[1])))
    da.set_editor_property("foot_flat", fl)
    eb = sc.get("end_body") or {}
    da.set_editor_property("end_body_rot", E.Rotator(roll=float(eb.get("roll_deg", 0.0)), pitch=float(eb.get("pitch_deg", 0.0)),
                                                     yaw=float(eb.get("yaw_deg", 0.0))))
    da.set_editor_property("notes", sc.get("notes") or "")


def step_data():
    if not os.path.exists(f"{rjlib.R}/docs/build/CPP_INTERFACES_READY"):
        REP.log("CPP_INTERFACES_READY missing: skipping clip data")
        return
    res = {}
    for sc, _ in clip_sidecars():
        name = sc["clip"]
        try:
            seq = rjlib.load(f"{G_ANIM}/{name}")
            if seq is None:
                raise RuntimeError("anim missing")
            fac = unreal.DataAssetFactory()
            fac.set_editor_property("data_asset_class", unreal.RJClipData.static_class())
            da, created = rjlib.ensure_asset(f"DA_{name}", G_CLIPS, unreal.RJClipData, fac)
            fill_clip_data(da, sc, seq)
            EAL.save_loaded_asset(da)
            # read back through the C++ queries
            res[name] = {"created": created, "events": len(da.get_editor_property("events")),
                         "stage_rows": len(da.get_editor_property("stage_on")),
                         "centroid_rows": len(da.get_editor_property("centroid")),
                         "carrier_cm_s": round(da.get_editor_property("carrier_speed"), 1),
                         "stage_mask_t0": da.stage_mask_at(0.0), "nose_bend_end": round(da.nose_bend_at(float(sc["duration"])), 3),
                         "air_at_end": da.is_air_at(float(sc["duration"]) - 1e-3)}
        except Exception as ex:
            REP.err(f"clip data {name}", ex)
    REP.check("clip_data", res)


try:
    REP.log("steps", STEPS)
    for s in STEPS:
        fn = {"mesh": step_mesh, "mat": step_mat, "props": step_props, "sockets": step_sockets, "clips": step_clips, "data": step_data}[s]
        try:
            fn()
        except Exception as ex:
            REP.err(f"step {s}", ex)
            if s == "mesh":
                break
    REP.check("content_bytes_character", rjlib.folder_bytes("RobotJet/Character"))
    REP.check("asset_count", len(EAL.list_assets("/Game/RobotJet", recursive=True, include_folder=False)))
except Exception as ex:
    REP.err("top", ex)
REP.save()
