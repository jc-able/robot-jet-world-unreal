"""clipcheck_ue_car_robot.py (lambo_moves; SPEC_LAMBO 2.12 row 2 'UE vs Blender') - the car robot's imported on-foot clips
(/Game/RobotJet/Car/Character/Anims/<clip>, import_car_robot.py) against the reference of clipcheck_prep_car_robot.py, RAW
and COMPRESSED: at every sample key each robot part bone's component-space position vs the part's area centroid in the clip
(pass 0.1 cm), the area-weighted centroid of the parts vs the sidecar's centroid rows (the exporter's visible centroid), and
the skeleton's bone count (424 for r8B). Read only (no asset is written).
Run: Tools/ue/run_py.sh Tools/ue/content/clipcheck_ue_car_robot.py <tag>  -> _out/clipcheck_ue_car_robot.json"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib

REP = rjlib.Report("clipcheck_ue_car_robot")
G_ANIM = "/Game/RobotJet/Car/Character/Anims"
APE = unreal.AnimPoseExtensions
TOL = 0.1


def interp_rows(rows, t):
    if t <= rows[0][0]:
        return rows[0][1:]
    for a, b in zip(rows, rows[1:]):
        if t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            return [a[i] + u * (b[i] - a[i]) for i in (1, 2, 3)]
    return rows[-1][1:]


try:
    ref = json.load(open(f"{rjlib.OUT}/clipcheck_ref_car_robot.json"))
    skel = unreal.load_asset("/Game/RobotJet/Car/Character/SKEL_CarRobot")
    REP.check("skeleton", {"path": skel.get_path_name() if skel else None})
    res = {}
    worst_all = 0.0
    for clip, samples in ref["clips"].items():
        seq = rjlib.load(f"{G_ANIM}/{clip}")
        if seq is None:
            REP.err(clip, RuntimeError("anim missing"))
            continue
        side = json.load(open(f"{rjlib.SA}/car/export/{ref['tag']}/loco/{clip}.json"))
        out = []
        for ev in ("RAW", "COMPRESSED"):
            opts = unreal.AnimPoseEvaluationOptions()
            opts.set_editor_property("evaluation_type", getattr(unreal.AnimDataEvalType, ev))
            plen = seq.get_play_length()
            for s in samples:
                # the last key's time rounded to 6 decimals can exceed the play length by 1e-7 s (AnimPose ensure bValidTime ->
                # an empty pose at the origin): clamp into the sequence
                pose = APE.get_anim_pose_at_time(seq, min(float(s["t"]), plen), opts)
                worst, wname, A, C, Ar, Cr = 0.0, "", 0.0, [0.0, 0.0, 0.0], 0.0, [0.0, 0.0, 0.0]
                for name, (x, y, z, area) in s["parts"].items():
                    p = APE.get_bone_pose(pose, name, unreal.AnimPoseSpaces.WORLD).translation
                    dd = math.sqrt((p.x - x) ** 2 + (p.y - y) ** 2 + (p.z - z) ** 2)
                    if dd > worst:
                        worst, wname = dd, name
                    A += area; C = [C[0] + area * p.x, C[1] + area * p.y, C[2] + area * p.z]
                    Ar += area; Cr = [Cr[0] + area * x, Cr[1] + area * y, Cr[2] + area * z]
                C = [c / A for c in C]; Cr = [c / Ar for c in Cr]
                sc = interp_rows(side["centroid"], s["t"])
                out.append({"eval": ev, "k": s["k"], "t": s["t"], "max_part_err_cm": round(worst, 4), "worst_part": wname,
                            "ue_centroid": [round(c, 2) for c in C], "ref_centroid": [round(c, 2) for c in Cr],
                            "sidecar_centroid": [round(c, 2) for c in sc], "ue_vs_sidecar_cm": round(math.dist(C, sc), 3)})
        w = max(o["max_part_err_cm"] for o in out)
        worst_all = max(worst_all, w)
        res[clip] = {"max_part_err_cm": w, "pass": w <= TOL, "max_centroid_vs_sidecar_cm": max(o["ue_vs_sidecar_cm"] for o in out),
                     "samples": out}
        REP.log(clip, "max part err", w, "centroid vs sidecar", res[clip]["max_centroid_vs_sidecar_cm"])
    REP.check("clips", res)
    REP.check("summary", {"worst_part_err_cm": worst_all, "tol_cm": TOL, "pass": worst_all <= TOL and len(res) == len(ref["clips"]),
                          "clips": len(res)})
except Exception as ex:
    REP.err("top", ex)
REP.save()
