"""Spot-check of the imported clips against char_export's data (run after import_character.py; reference from
clipcheck_prep.py). For each sample: every part bone's component-space position vs the part's area centroid in the exported
chain (rigid parts: bone head = area centroid), and the area-weighted visible-surface centroid vs the sidecar centroid rows.
-> _out/clipcheck_ue.json"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib

REP = rjlib.Report("clipcheck_ue")
STAGE = {"R": "43", "S41": "41", "S42": "42", "S34": "34", "J": "32"}
APE = unreal.AnimPoseExtensions


def interp_rows(rows, t):
    if t <= rows[0][0]:
        return rows[0][1:]
    for a, b in zip(rows, rows[1:]):
        if t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            return [a[i] + u * (b[i] - a[i]) for i in (1, 2, 3)]
    return rows[-1][1:]


try:
    ref = json.load(open(f"{rjlib.OUT}/clipcheck_ref.json"))
    res = {}
    for clip, samples in ref.items():
        seq = rjlib.load(f"/Game/RobotJet/Character/Anims/{clip}")
        side = json.load(open(f"{rjlib.SA}/character/clips/{clip}.json"))
        out = []
        for ev in ("RAW", "COMPRESSED"):
            opts = unreal.AnimPoseEvaluationOptions()
            opts.set_editor_property("evaluation_type", getattr(unreal.AnimDataEvalType, ev))
            for s in samples:
                pose = APE.get_anim_pose_at_time(seq, s["t"], opts)
                worst, wname, A, C = 0.0, "", 0.0, [0.0, 0.0, 0.0]
                Ar, Cr = 0.0, [0.0, 0.0, 0.0]
                for name, (x, y, z, area) in s["parts"].items():
                    p = APE.get_bone_pose(pose, name, unreal.AnimPoseSpaces.WORLD).translation
                    if name != "R_001":   # nose part carries the NoseBend morph (not a bone motion)
                        d = math.sqrt((p.x - x) ** 2 + (p.y - y) ** 2 + (p.z - z) ** 2)
                        if d > worst:
                            worst, wname = d, name
                    if s["vis"].get(STAGE[name.split("_")[0]], False):
                        A += area; C = [C[0] + area * p.x, C[1] + area * p.y, C[2] + area * p.z]
                        Ar += area; Cr = [Cr[0] + area * x, Cr[1] + area * y, Cr[2] + area * z]
                C = [c / A for c in C]; Cr = [c / Ar for c in Cr]
                sc = interp_rows(side["centroid"], s["t"])
                out.append({"eval": ev, "t": s["t"], "max_part_err_cm": round(worst, 3), "worst_part": wname,
                            "ue_centroid": [round(c, 2) for c in C], "ref_centroid": [round(c, 2) for c in Cr],
                            "sidecar_centroid": [round(c, 2) for c in sc],
                            "ue_vs_sidecar_cm": round(math.dist(C, sc), 3)})
        res[clip] = out
        REP.log(clip, "max part err", max(o["max_part_err_cm"] for o in out), "max centroid vs sidecar",
                max(o["ue_vs_sidecar_cm"] for o in out))
    REP.check("clips", res)
except Exception as ex:
    REP.err("top", ex)
REP.save()
