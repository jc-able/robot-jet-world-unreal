"""CAR COPY of import_character.py (SPEC_LAMBO 2.12; the jet's script is never parametrized in place). This copy imports the
C7 PROXY CAR (lambo_proxy_car): SourceArt/car/proxy/RJ_Character.fbx -> /Game/RobotJet/Car/Proxy/SKEL_ProxyCar + SK_ProxyCar32;
textures + MIs (parent = the jet's M_RobotMaster, loaded read-only, never rebuilt or saved) -> Textures/, Materials/;
sockets CarGun_L/_R + WheelHub_* from proxy_sockets.json; bounds scale 1.5; clips SourceArt/car/proxy/clips/A_*.fbx ->
Anims/<Clip> (120 Hz). NO data assets (clip data, game config and DA_Car belong to phase 2).
Guards: every write destination starts with /Game/RobotJet/Car/Proxy/ (else RuntimeError before anything is written);
the jet's folders are checked by `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` outside.
Steps by env RJ_STEPS (comma list; default mesh,mat,sockets,clips; "fresh" first = delete this copy's skeleton, mesh and
clips so a changed bind pose is imported clean, lambo_proxy_car_fix). The pipelines are the jet's settings unchanged.
Run: Tools/ue/run_py.sh Tools/ue/content/import_character_car.py <tag>  -> _out/import_character_car.json"""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, MEL, setp

REP = rjlib.Report("import_character_car")
CH = f"{rjlib.SA}/car/proxy"
G_ROOT = "/Game/RobotJet/Car/Proxy"
G_CHAR = G_ROOT
G_TEX = f"{G_CHAR}/Textures"
G_MAT = f"{G_CHAR}/Materials"
G_ANIM = f"{G_CHAR}/Anims"
SKEL = f"{G_CHAR}/SKEL_ProxyCar"
MESHES = ["SK_ProxyCar32"]
MASTER = "/Game/RobotJet/Character/Materials/M_RobotMaster"     # the jet's master: READ ONLY (SPEC_LAMBO 2.7 "reused, not copied")
STEPS = [s.strip() for s in os.environ.get("RJ_STEPS", "mesh,mat,sockets,clips").split(",") if s.strip()]


def guard(dest):
    if not (dest + "/").startswith(G_ROOT + "/"):
        raise RuntimeError(f"destination {dest} is outside {G_ROOT}")
    return dest


def import_file(filename, dest, pipeline=None, name=None):
    return rjlib.import_file(filename, guard(dest), pipeline, name=name)


def ensure_asset(name, folder, cls, factory):
    return rjlib.ensure_asset(name, guard(folder), cls, factory)


# ------------------------------------------------------------------ pipelines (the jet's, unchanged)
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


# ------------------------------------------------------------------ fresh (fix round): the bind pose changed
def step_fresh():
    """RJ_STEPS 'fresh' (lambo_proxy_car_fix): the proxy's bind pose changed (rest != car hold), and a re-import against the
    existing SKEL_ProxyCar would keep the skeleton's OLD reference pose. Delete this copy's own AnimSequences, skeletal mesh
    and skeleton under /Game/RobotJet/Car/Proxy (guarded; textures and MIs stay), then the mesh step imports fresh."""
    gone = []
    for cls in ("AnimSequence", "SkeletalMesh", "Skeleton"):
        for p_ in EAL.list_assets(G_ROOT, recursive=True, include_folder=False):
            if rjlib.asset_class(p_) == cls:
                guard(p_.rsplit("/", 1)[0])
                if EAL.delete_asset(p_.split(".")[0]):
                    gone.append(p_.split(".")[0])
    REP.check("fresh_deleted", gone)
    rjlib.fix_redirectors(guard(G_ROOT), REP)


# ------------------------------------------------------------------ meshes + skeleton
def step_mesh():
    skel = rjlib.load(SKEL)
    REP.log("mesh import; existing skeleton:", skel is not None)
    # one mesh in the FBX: Interchange names the asset after the FILE (the jet's 5 meshes are named by node), so name it
    paths = import_file(f"{CH}/RJ_Character.fbx", G_CHAR, mesh_pipeline(skel), name=MESHES[0])
    REP.log("imported", paths)
    if skel is None:
        cands = [p for p in EAL.list_assets(G_CHAR, recursive=False, include_folder=False)
                 if rjlib.asset_class(p) == "Skeleton"]
        REP.log("skeleton candidates", cands)
        if not cands:
            raise RuntimeError("no Skeleton created by the import")
        src = cands[0].split(".")[0]
        if not EAL.rename_asset(src, SKEL):
            raise RuntimeError(f"rename {src} -> {SKEL} failed")
        rjlib.save_folder(guard(G_CHAR))
        rjlib.fix_redirectors(guard(G_CHAR), REP)
    skel = unreal.load_asset(SKEL)
    stray = f"{G_CHAR}/RJ_Character"                    # left by the first run of this copy (13:32, file-named mesh): ours
    if rjlib.load(stray) is not None:
        mesh = rjlib.load(f"{G_CHAR}/{MESHES[0]}")
        ok = bool(mesh is not None and EAL.consolidate_assets(mesh, [rjlib.load(stray)]))   # references -> the named mesh
        if rjlib.load(stray) is not None:
            ok = bool(EAL.delete_asset(stray))
        rjlib.save_folder(guard(G_CHAR))
        rjlib.fix_redirectors(guard(G_CHAR), REP)
        REP.check("stray_RJ_Character_removed", ok and not EAL.does_asset_exist(stray))
    rp = unreal.AnimPoseExtensions.get_reference_pose(skel)
    bones = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(rp)]
    REP.check("skeleton_bones", len(bones))
    REP.check("skeleton_bone_names", bones)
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
        info[m] = {"skeleton": msk.get_path_name() if msk else None,
                   "verts": sme.get_num_verts(mesh, 0), "lods": sme.get_lod_count(mesh),
                   "slots": [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("materials")],
                   "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
                   "physics_asset": str(mesh.get_editor_property("physics_asset"))}
    REP.check("meshes", info)
    rjlib.save_folder(guard(G_CHAR))


# ------------------------------------------------------------------ textures + material instances (jet master read-only)
def import_texture(fname, kind):
    stem = os.path.splitext(fname)[0]
    name = f"T_{stem}"
    path = f"{G_TEX}/{name}"
    t = rjlib.load(path)
    if t is None:
        import_file(f"{CH}/textures/{fname}", G_TEX, None, name=name)
        t = rjlib.load(path)
    if t is None:
        raise RuntimeError(f"texture import failed {fname}")
    if kind == "basecolor":
        setp(t, "srgb", True, REP)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT, REP)
    elif kind == "normal":
        setp(t, "srgb", False, REP)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP, REP)
        setp(t, "flip_green_channel", True, REP)
    else:
        setp(t, "srgb", False, REP)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_MASKS, REP)
    EAL.save_loaded_asset(t)
    return t


def step_mat():
    mats = json.load(open(f"{CH}/materials.json"))
    consts = mats.get("constants", {})
    slots = mats["slots"]
    master = rjlib.load(MASTER)
    if master is None:
        raise RuntimeError(f"{MASTER} missing (the jet's master material is reused, never created here)")
    tex = {slot: {k: import_texture(s[k]["file"], k) for k in ("basecolor", "normal", "mask")} for slot, s in slots.items()}
    REP.log("textures", sum(len(v) for v in tex.values()))
    mis = {}
    for slot, s in slots.items():
        name = "MI_" + slot.replace("MS_", "")
        mi, _ = ensure_asset(name, G_MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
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
    REP.check("master_parent", master.get_path_name())


# ------------------------------------------------------------------ sockets + bounds
def step_sockets():
    skel = unreal.load_asset(SKEL)
    socks = dict(json.load(open(f"{CH}/proxy_sockets.json"))["sockets"])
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


# ------------------------------------------------------------------ clips
def step_clips():
    skel = unreal.load_asset(SKEL)
    res = {}
    for j in sorted(glob.glob(f"{CH}/clips/A_*.json")):
        fbx = j[:-5] + ".fbx"
        if not os.path.exists(fbx):
            continue
        sc = json.load(open(j))
        name = sc["clip"]
        path = f"{G_ANIM}/{name}"
        try:
            before = set(EAL.list_assets(G_ANIM, recursive=False, include_folder=False)) if EAL.does_directory_exist(G_ANIM) else set()
            paths = import_file(fbx, G_ANIM, anim_pipeline(skel, name), name=name)
            seq = rjlib.load(path)
            if seq is None:
                new = [p for p in EAL.list_assets(G_ANIM, recursive=False, include_folder=False)
                       if p not in before and rjlib.asset_class(p) == "AnimSequence"]
                REP.log(name, "not at its path; new:", new, "imported:", paths)
                if new:
                    EAL.rename_asset(new[0].split(".")[0], guard(path))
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
    rjlib.fix_redirectors(guard(G_ANIM), REP)
    REP.check("clips", res)


try:
    REP.log("steps", STEPS)
    for s in STEPS:
        fn = {"fresh": step_fresh, "mesh": step_mesh, "mat": step_mat, "sockets": step_sockets, "clips": step_clips}[s]
        try:
            fn()
        except Exception as ex:
            REP.err(f"step {s}", ex)
            if s == "mesh":
                break
    REP.check("content_bytes_proxy", rjlib.folder_bytes("RobotJet/Car/Proxy"))
    REP.check("proxy_assets", sorted(EAL.list_assets(G_ROOT, recursive=True, include_folder=False)))
except Exception as ex:
    REP.err("top", ex)
REP.save()
