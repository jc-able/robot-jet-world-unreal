"""CAR COPY of import_character_car.py (the proxy's import; the jet's import_character.py is never parametrized in place) for the
REAL car robot (lambo_ingame_v0): SourceArt/car/export/r8B/RJ_Character.fbx (424 bones; SK_CarRobot43 leader, SK_CarStage41,
SK_CarStage34, SK_Car32) -> /Game/RobotJet/Car/Character/SKEL_CarRobot + the 4 meshes; textures + MIs (parent = the jet's
M_RobotMaster, loaded read-only, never rebuilt or saved): MI_Car<id> per stage, MI_Graphite41 / 34 (constant graphite colour +
5.3 graphite mask, the stage's own normal atlas), MI_CarLamp (white, emissive through the master's EyeGlow); sockets from
sockets.json; bounds scale 1.5; clips r8B/clips/A_*.fbx (5 transform clips) + r8B/loco/A_*.fbx (lambo_moves: the 26 P12
on-foot clips, every non-transform jet clip retargeted; v0 had P2's 5) -> Anims/<Clip> (120 Hz). Data assets:
make_config_car.py step `car`.
lambo_moves: env RJ_CLIP_SET = all (default) | loco (only r8B/loco, e.g. after a loco re-export) | transform (only r8B/clips);
the sockets step also sets Muzzle_R's relative scale to sockets.json blaster_scale (= H / 8, spec 2.9 BlasterScale), so the
arm blaster the combat code attaches there is the car's size.
Guards: every write destination starts with /Game/RobotJet/Car/Character/ (else RuntimeError before anything is written).
Steps by env RJ_STEPS (comma list; default mesh,mat,sockets,clips; "fresh" first = delete this folder's skeleton, meshes, clips).
Role carmesh (Lambo finish round): the character comes from <tag>/patched/RJ_Character.fbx (round tyres + car glass,
Tools/blender/car/export/patch_tyres_glass.py) when that patch was made from this export; the stage meshes are the tag's own
(materials.json); the new slots MS_CarGlass / MS_CarTyre get MI_CarGlass / MI_CarTyre (made by look_car.py step carmesh).
Run: Tools/ue/run_py.sh Tools/ue/content/import_car_robot.py <tag>  -> _out/import_car_robot.json"""
import sys, os, json, glob, struct, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import EAL, MEL, setp

REP = rjlib.Report("import_car_robot")
# the export tag (lambo_moves, the wave-2 re-import): an argument (`-script="import_car_robot.py r9D"`) or RJ_CAR_TAG, default r8B.
# The character FBX + transform clips come from SourceArt/car/export/<tag>/, the on-foot clips from <loco tag>/loco/ (RJ_LOCO_TAG,
# default = the tag: export_loco_car.py with RJ_CHAR_CONFIG=car_<tag>.json writes them onto that tag's skeleton)
_ARGT = [a for a in sys.argv[1:] if __import__("re").fullmatch(r"r\d+[A-Za-z0-9]*", a)]   # an export tag like r8B / r9D
TAG = _ARGT[0] if _ARGT else os.environ.get("RJ_CAR_TAG", "r8B")
LOCO_TAG = os.environ.get("RJ_LOCO_TAG", TAG)
CH = f"{rjlib.SA}/car/export/{TAG}"
CH_LOCO = f"{rjlib.SA}/car/export/{LOCO_TAG}/loco"
ONLY = {c.strip() for c in os.environ.get("RJ_CLIPS", "").split(",") if c.strip()}     # optional clip-name filter
CONST_TEX = f"{rjlib.SA}/car/ingame_v0/textures"
G_ROOT = "/Game/RobotJet/Car/Character"
G_CHAR = G_ROOT
G_TEX = f"{G_CHAR}/Textures"
G_MAT = f"{G_CHAR}/Materials"
G_ANIM = f"{G_CHAR}/Anims"
SKEL = f"{G_CHAR}/SKEL_CarRobot"
# the stage meshes of THIS tag (r8B: 43 / 41 / 34 / 32, r9D: 43 / 34 / 32), from the export's materials.json (role carmesh)
try:
    MESHES = list(dict.fromkeys(v["mesh"] for k, v in json.load(open(f"{CH}/materials.json"))["slots"].items()
                                if k.startswith("MS_Car") and "mesh" in v and "stage" in v))
except Exception:
    MESHES = ["SK_CarRobot43", "SK_CarStage41", "SK_CarStage34", "SK_Car32"]
# role carmesh: the patched character (round tyres + glass, Tools/blender/car/export/patch_tyres_glass.py) is imported when it
# was made from THIS export (patch_report.json fbx_in_sha256 = the tag FBX's sha256); a stale patch is an error, never used
PATCHED = f"{CH}/patched/RJ_Character.fbx"
CARMESH_SLOTS = {"MS_CarGlass": "MI_CarGlass", "MS_CarTyre": "MI_CarTyre"}    # their instances: look_car.py (step carmesh)


def character_fbx():
    import hashlib
    src = f"{CH}/RJ_Character.fbx"
    if not os.path.exists(PATCHED):
        REP.check("character_fbx", {"path": src, "patched": False, "why": "no patched/RJ_Character.fbx"})
        return src
    rp = json.load(open(f"{CH}/patched/patch_report.json"))
    sha = hashlib.sha256(open(src, "rb").read()).hexdigest()
    if rp.get("fbx_in_sha256") != sha:
        REP.err("stale patch", RuntimeError(f"patched/ was made from {rp.get('fbx_in_sha256')}, the export is {sha}: "
                                            "run Tools/blender/car/export/patch_tyres_glass.py (reimport_car.sh step patch)"))
        REP.check("character_fbx", {"path": src, "patched": False, "why": "stale patch"})
        return src
    REP.check("character_fbx", {"path": PATCHED, "patched": True, "fbx_in_sha256": sha[:16],
                                "tris": {k: v.get("tris_after") for k, v in rp.get("stages", {}).items()}})
    return PATCHED
MASTER = "/Game/RobotJet/Character/Materials/M_RobotMaster"     # the jet's master: READ ONLY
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


def step_fresh():
    gone = []
    for cls in ("AnimSequence", "SkeletalMesh", "Skeleton"):
        if not EAL.does_directory_exist(G_ROOT):
            break
        for p_ in EAL.list_assets(G_ROOT, recursive=True, include_folder=False):
            if rjlib.asset_class(p_) == cls:
                guard(p_.rsplit("/", 1)[0])
                if EAL.delete_asset(p_.split(".")[0]):
                    gone.append(p_.split(".")[0])
    REP.check("fresh_deleted", gone)


# ------------------------------------------------------------------ meshes + skeleton
def step_mesh():
    skel = rjlib.load(SKEL)
    REP.log("mesh import; existing skeleton:", skel is not None)
    paths = import_file(character_fbx(), G_CHAR, mesh_pipeline(skel))   # the stage meshes: named by their nodes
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
        info[m] = {"skeleton": msk.get_path_name() if msk else None,
                   "verts": sme.get_num_verts(mesh, 0), "lods": sme.get_lod_count(mesh),
                   "slots": [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("materials")],
                   "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)]}
    REP.check("meshes", info)
    REP.check("folder_assets", sorted(EAL.list_assets(G_CHAR, recursive=False, include_folder=False)))
    rjlib.save_folder(guard(G_CHAR))


# ------------------------------------------------------------------ textures + material instances (jet master read-only)
def _png(path, rgb, n=4):
    """a tiny solid-colour 8-bit RGB PNG (no PIL in the editor's Python)"""
    raw = b"".join(b"\x00" + bytes(rgb) * n for _ in range(n))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(data)


def _srgb(c):
    return int(round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)))


def import_texture(src, kind):
    stem = os.path.splitext(os.path.basename(src))[0]
    name = stem if stem.startswith("T_") else f"T_{stem}"
    path = f"{G_TEX}/{name}"
    t = rjlib.load(path)
    if t is None:
        import_file(src, G_TEX, None, name=name)
        t = rjlib.load(path)
    if t is None:
        raise RuntimeError(f"texture import failed {src}")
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


def make_mi(name, master, bc, mk, nm, consts, glow=None):
    mi, _ = ensure_asset(name, G_MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc)
    MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", mk)
    MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", nm)
    MEL.set_material_instance_scalar_parameter_value(mi, "NormalStrength", 0.45)
    MEL.set_material_instance_scalar_parameter_value(mi, "Specular", float(consts.get("specular", 0.5)))
    MEL.set_material_instance_scalar_parameter_value(mi, "CoatRoughness", float(consts.get("paint_coat_roughness", 0.14)))
    if glow is not None:
        MEL.set_material_instance_vector_parameter_value(mi, "EyeGlow", unreal.LinearColor(*glow))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def step_mat():
    mats = json.load(open(f"{CH}/materials.json"))
    consts = mats.get("constants", {})
    slots = mats["slots"]
    master = rjlib.load(MASTER)
    if master is None:
        raise RuntimeError(f"{MASTER} missing (the jet's master material is reused, never created here)")
    mis, tex = {}, {}
    for slot, s in slots.items():                                       # the 4 stage slots
        if not slot.startswith("MS_Car") or "basecolor" not in s:
            continue
        tex[s["stage"]] = {k: import_texture(f"{CH}/textures/{s[k]['file']}", k) for k in ("basecolor", "normal", "mask")}
        mis[slot] = make_mi("MI_" + slot.replace("MS_", ""), master, tex[s["stage"]]["basecolor"], tex[s["stage"]]["mask"],
                            tex[s["stage"]]["normal"], consts)
    # constant-colour textures for the graphite and lamp slots (4x4 PNG)
    gs = next((s for k, s in slots.items() if k.startswith("M_Graphite")), None)
    glin = gs["basecolor_linear"] if gs else [0.214, 0.2234, 0.2429]
    gmask = gs["mask_constant"] if gs else [0.5, 0.7, 0.1]
    lmask = slots.get("MS_CarLamp", {}).get("mask_constant", [0.1, 0.0, 1.0])
    _png(f"{CONST_TEX}/T_CarGraphite_basecolor.png", [_srgb(c) for c in glin])
    _png(f"{CONST_TEX}/T_CarGraphite_mask.png", [int(round(255 * c)) for c in gmask])
    _png(f"{CONST_TEX}/T_CarLamp_basecolor.png", [245, 245, 240])
    _png(f"{CONST_TEX}/T_CarLamp_mask.png", [int(round(255 * c)) for c in lmask])
    g_bc = import_texture(f"{CONST_TEX}/T_CarGraphite_basecolor.png", "basecolor")
    g_mk = import_texture(f"{CONST_TEX}/T_CarGraphite_mask.png", "mask")
    l_bc = import_texture(f"{CONST_TEX}/T_CarLamp_basecolor.png", "basecolor")
    l_mk = import_texture(f"{CONST_TEX}/T_CarLamp_mask.png", "mask")
    for slot, s in slots.items():
        if slot.startswith("M_Graphite"):
            mis[slot] = make_mi(f"MI_Graphite{s['stage']}", master, g_bc, g_mk, tex[s["stage"]]["normal"], consts)
    mis["MS_CarLamp"] = make_mi("MI_CarLamp", master, l_bc, l_mk, tex[sorted(tex)[-1]]["normal"], consts, glow=(6.0, 6.0, 5.6, 1.0))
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
            cms = next((k for k in CARMESH_SLOTS if sn.startswith(k) or isn.startswith(k)), None)
            if cms:                                                      # role carmesh: glass / tyre (look_car.py makes them)
                mi = rjlib.load(f"{G_MAT}/{CARMESH_SLOTS[cms]}")
                if mi is not None:
                    sm.set_editor_property("material_interface", mi)
                names.append([sn, mi.get_name() if mi else "(look_car.py step carmesh)"])
                continue
            mi = mis.get(sn) or mis.get(isn)
            if mi is None:                                               # Interchange may suffix the slot name
                k = next((k for k in sorted(mis, key=len, reverse=True) if sn.startswith(k) or isn.startswith(k)), None)
                mi = mis.get(k) if k else None
            if mi is None:
                REP.err(f"{m} slot {sn}/{isn} has no instance", RuntimeError("unmatched slot"))
            else:
                sm.set_editor_property("material_interface", mi)
            names.append([sn, mi.get_name() if mi else None])
        mesh.set_editor_property("materials", arr)
        EAL.save_loaded_asset(mesh)
        assigned[m] = names
    REP.check("material_slots", assigned)


# ------------------------------------------------------------------ sockets + bounds
def step_sockets():
    skel = unreal.load_asset(SKEL)
    socks = dict(json.load(open(f"{CH}/sockets.json"))["sockets"])
    res = {}
    for name, s in socks.items():
        loc = unreal.Vector(*[float(v) for v in s["location_cm"]])
        r = s.get("rotation_deg") or {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}
        rot = unreal.Rotator(roll=float(r["roll"]), pitch=float(r["pitch"]), yaw=float(r["yaw"]))
        res[name] = bool(unreal.RJEditorLib.add_skeleton_socket(skel, name, s["bone"], loc, rot))
    # lambo_moves: the blaster socket carries the car's blaster scale (AddSkeletonSocket resets every socket's scale to 1)
    scaled = {}
    lead = rjlib.load(f"{G_CHAR}/{MESHES[0]}")
    for name, s in socks.items():
        bs = s.get("blaster_scale")
        if bs and lead is not None:
            so = lead.find_socket(name)
            if so is not None:
                so.set_editor_property("relative_scale", unreal.Vector(float(bs), float(bs), float(bs)))
                scaled[name] = [float(bs), str(so.get_editor_property("relative_scale"))]
    EAL.save_loaded_asset(skel)
    REP.check("sockets_added", res)
    REP.check("socket_scales", scaled)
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


# ------------------------------------------------------------------ clips (transform clips + P2's on-foot clips)
def step_clips():
    skel = unreal.load_asset(SKEL)
    res = {}
    sel = os.environ.get("RJ_CLIP_SET", "all")
    js = (sorted(glob.glob(f"{CH}/clips/A_*.json")) if sel in ("all", "transform") else []) + \
         (sorted(glob.glob(f"{CH_LOCO}/A_*.json")) if sel in ("all", "loco") else [])
    if ONLY:
        js = [j for j in js if os.path.basename(j)[:-5] in ONLY]
    REP.log("clip sources", {"tag": TAG, "loco": CH_LOCO, "set": sel, "only": sorted(ONLY), "n": len(js)})
    for j in js:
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
    REP.check("content_bytes_car_character", rjlib.folder_bytes("RobotJet/Car/Character"))
    REP.check("car_character_assets", sorted(EAL.list_assets(G_ROOT, recursive=True, include_folder=False)))
except Exception as ex:
    REP.err("top", ex)
REP.save()
