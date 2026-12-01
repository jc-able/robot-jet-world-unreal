"""UE 5.9 headless check (UnrealEditor-Cmd -run=pythonscript) of the Blender FBX exports:
 - robot_scale0.fbx   -> /Game/Robot0   (Interchange, CombineSkeletalMeshes = DoNotCombine: one SK per stage, one skeleton)
 - robot_eps0.0001.fbx -> /Game/RobotEps (Interchange default BySkeleton: one combined SK)
Prints/writes ue_import_report.json: skeleton bone count/root, ref pose, mesh bounds/verts/morphs, anim length/frames/curves,
every bone's component-space pose at frames 445/452/470 and the J_000/S34_000 tracks around the 445/446 swap."""
import unreal, json, os, math, traceback

HERE = os.path.dirname(os.path.abspath(__file__))  # public copy: this folder
REP = {"log": []}


def log(*a):
    s = " ".join(str(x) for x in a)
    REP["log"].append(s)
    unreal.log_warning("CHARTEST " + s)


def setp(obj, name, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception as ex:
        log("setp fail", name, ex)
        return False


def make_pipeline(combine):
    p = unreal.InterchangeGenericAssetsPipeline()
    mp = p.get_editor_property("mesh_pipeline")
    setp(mp, "combine_skeletal_meshes_behavior", combine)
    setp(mp, "import_morph_targets", True)
    setp(mp, "create_physics_asset", False)
    mat = p.get_editor_property("material_pipeline")
    setp(mat, "import_materials", False)
    try:
        tex = mat.get_editor_property("texture_pipeline")
        setp(tex, "import_textures", False)
    except Exception as ex:
        log("no texture_pipeline", ex)
    cm = p.get_editor_property("common_meshes_properties")
    setp(cm, "recompute_normals", False)
    an = p.get_editor_property("animation_pipeline")
    setp(an, "import_animations", True)
    return p


def do_import(fbx, dest, combine):
    mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
    src = unreal.InterchangeManager.create_source_data(fbx)
    params = unreal.ImportAssetParameters()
    params.set_editor_property("is_automated", True)
    params.set_editor_property("replace_existing", True)
    pipe = make_pipeline(combine)
    ops = params.get_editor_property("override_pipelines")
    ops.append(unreal.SoftObjectPath(pipe.get_path_name()))
    params.set_editor_property("override_pipelines", ops)
    r = mgr.import_asset(dest, src, params)
    log("import", fbx, "->", dest, "result", r if not isinstance(r, tuple) else (r[0], [o.get_path_name() for o in r[1]]))
    return pipe


def vec(v):
    return [round(v.x, 4), round(v.y, 4), round(v.z, 4)]


def quat(q):
    return [round(q.w, 6), round(q.x, 6), round(q.y, 6), round(q.z, 6)]


def analyse(dest):
    out = {"assets": {}}
    for path in unreal.EditorAssetLibrary.list_assets(dest, recursive=True, include_folder=False):
        a = unreal.EditorAssetLibrary.load_asset(path)
        cls = a.get_class().get_name()
        info = {"class": cls}
        if cls == "SkeletalMesh":
            sk = a.get_editor_property("skeleton")
            info["skeleton"] = sk.get_path_name() if sk else None
            b = a.get_bounds()
            info["bounds_origin"] = vec(b.origin); info["bounds_extent"] = vec(b.box_extent)
            try:
                ib = a.get_imported_bounds(); info["imported_extent"] = vec(ib.box_extent); info["imported_origin"] = vec(ib.origin)
            except Exception as ex:
                info["imported_bounds_err"] = str(ex)
            try:
                info["morphs"] = [str(n) for n in a.get_all_morph_target_names()]
            except Exception as ex:
                info["morphs_err"] = str(ex)
            try:
                sme = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
                info["lod0_verts"] = sme.get_num_verts(a, 0)
                info["lods"] = sme.get_lod_count(a)
            except Exception as ex:
                info["verts_err"] = str(ex)
            info["material_slots"] = len(a.get_editor_property("materials"))
        if cls == "Skeleton":
            rp = unreal.AnimPoseExtensions.get_reference_pose(a)
            names = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(rp)]
            info["bones"] = len(names); info["first_bones"] = names[:4]
            refp = {}
            for n in ("root", "TORSO", "FOOT_L", "HEAD", "R_000", "J_000"):
                if n in names:
                    t = unreal.AnimPoseExtensions.get_ref_bone_pose(rp, n, unreal.AnimPoseSpaces.WORLD)
                    refp[n] = [vec(t.translation), quat(t.rotation), vec(t.scale3d)]
            info["ref_pose_cs"] = refp
            mins = [1e9] * 3; maxs = [-1e9] * 3
            for n in names:
                t = unreal.AnimPoseExtensions.get_ref_bone_pose(rp, n, unreal.AnimPoseSpaces.WORLD)
                for i, c in enumerate((t.translation.x, t.translation.y, t.translation.z)):
                    mins[i] = min(mins[i], c); maxs[i] = max(maxs[i], c)
            info["ref_bone_cs_min"] = [round(x, 2) for x in mins]; info["ref_bone_cs_max"] = [round(x, 2) for x in maxs]
        if cls == "AnimSequence":
            info["play_length"] = a.get_play_length()
            for fn in ("get_num_frames", "get_num_keys"):
                try:
                    info[fn] = getattr(unreal.AnimationLibrary, fn)(a)
                except Exception as ex:
                    info[fn + "_err"] = str(ex)
            try:
                info["frame_rate"] = str(unreal.AnimationLibrary.get_frame_rate(a))
            except Exception as ex:
                info["frame_rate_err"] = str(ex)
            try:
                info["float_curves"] = [str(n) for n in unreal.AnimationLibrary.get_animation_curve_names(a, unreal.RawCurveTrackTypes.RCT_FLOAT)]
            except Exception as ex:
                info["curves_err"] = str(ex)
            for prop in ("enable_root_motion", "interpolation", "root_motion_root_lock", "force_root_lock"):
                try:
                    info[prop] = str(a.get_editor_property(prop))
                except Exception as ex:
                    pass
            skel = a.get_editor_property("skeleton")
            names = [str(n) for n in unreal.AnimPoseExtensions.get_bone_names(unreal.AnimPoseExtensions.get_reference_pose(skel))]
            poses = {}
            for evname in ("RAW", "COMPRESSED"):
                opts = unreal.AnimPoseEvaluationOptions()
                try:
                    opts.set_editor_property("evaluation_type", getattr(unreal.AnimDataEvalType, evname))
                except Exception as ex:
                    log("eval type", evname, ex)
                    continue
                pe = {}
                for f in (445, 452, 470):
                    pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(a, (f - 440) / 24.0, opts)
                    pe[str(f)] = {n: [vec(t.translation), quat(t.rotation), vec(t.scale3d)] for n in names
                                  for t in [unreal.AnimPoseExtensions.get_bone_pose(pose, n, unreal.AnimPoseSpaces.WORLD)]}
                    try:
                        pe[str(f)]["__curves__"] = {str(c): unreal.AnimPoseExtensions.get_curve_weight(pose, c)
                                                    for c in unreal.AnimPoseExtensions.get_curve_names(pose)}
                    except Exception as ex:
                        pe[str(f)]["__curves_err__"] = str(ex)
                # the swap 445 -> 446 (jet hides, #34 already in) at sub-frame times, local space
                sw = {}
                for k in range(0, 9):
                    f = 444.0 + k * 0.25
                    pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(a, (f - 440) / 24.0, opts)
                    row = {}
                    for n in ("J_000", "S34_000", "R_000"):
                        t = unreal.AnimPoseExtensions.get_bone_pose(pose, n, unreal.AnimPoseSpaces.LOCAL)
                        row[n] = [vec(t.translation), quat(t.rotation), vec(t.scale3d)]
                    sw[str(f)] = row
                pe["swap_local"] = sw
                poses[evname] = pe
            info["poses"] = poses
        out["assets"][path] = info
    return out


try:
    pipes = []
    pipes.append(do_import(f"{HERE}/robot_scale0.fbx", "/Game/Robot0", unreal.InterchangeCombineSkeletalMeshesBehavior.DO_NOT_COMBINE))
    REP["Robot0"] = analyse("/Game/Robot0")
    pipes.append(do_import(f"{HERE}/robot_eps0.0001.fbx", "/Game/RobotEps", unreal.InterchangeCombineSkeletalMeshesBehavior.BY_SKELETON))
    REP["RobotEps"] = analyse("/Game/RobotEps")
except Exception:
    REP["error"] = traceback.format_exc()
    log("ERROR", REP["error"])
json.dump(REP, open(f"{HERE}/ue_import_report.json", "w"), indent=1, default=str)
log("CHARTEST_DONE")
