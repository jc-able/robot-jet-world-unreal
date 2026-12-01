"""Quick self-test of rj_skeleton on the master (headless, never saved): bone count, rest round-off, sampling speed,
centroid vs tracks.json body, sole points, and a 2-frame action + clip export round trip size."""
import bpy, sys, os, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rj_skeleton as rj
import char_config

CFG = rj.CFG
ST = CFG["selftest"]
OUT = char_config.out_dirs(CFG)["run"]                 # configurable copy: the config's run_dir (never the tools folder)
t0 = time.time()
rig = rj.load()
rep = {"version": rj.VERSION, "groups": rig.groups, "parts": len(rig.all), "sole_rest_cm": {k: list(v) for k, v in rig.sole_rest.items()}}
ao, R = rj.build_armature(rig)
rep["bones"] = len(ao.data.bones)
rep["rest_roundoff"] = rig.rest_roundoff
ts = time.time()
times = rj.film_times(ST["frames"][0], ST["frames"][1], 120)
S = rj.sample(rig, times)
rep["sample_s_per_frame"] = (time.time() - ts) / len(times)
cen = rj.visible_centroid(rig, S)
tp = CFG["paths"].get("tracks_json")
if tp and os.path.exists(tp):                          # the film's body track (the car's game master may have none)
    tracks = json.load(open(tp))
    rep["centroid_vs_tracks_m"] = [float(np.linalg.norm(cen[k] - np.array(tracks["body"][int(times[k]) - 1]))) for k in (0, 5, 10)]
else:
    rep["centroid_vs_tracks_m"] = None
car = np.array([[cen[0][0], cen[0][1] - ST["v"] * (t - times[0]) / 24.0, ST["ground"]] for t in times])
P = rj.pose_matrices(rig, S, car, R)
sp = rj.sole_points(rig, P, R)
rep["sole_z_cm_f1_3"] = {k: [round(float(v), 2) for v in sp[k][:, 2]] for k in sp}
act = rj.write_action(ao, R, P, "selftest")
rep["nonrigid"] = act["rj_nonrigid"]
rep["export"] = rj.export_clip(ao, act, os.path.join(OUT, "selftest_clip.fbx"), len(times))
rep["total_s"] = time.time() - t0
rep["config"] = CFG["_path"]
rep["expect_bones"] = ST.get("expect_bones")
rep["bones_ok"] = ST.get("expect_bones") in (None, rep["bones"])
rep["blend"] = bpy.data.filepath
json.dump(rep, open(os.path.join(OUT, "selftest.json"), "w"), indent=1, default=str)
print("SELFTEST", json.dumps({k: rep[k] for k in ("bones", "rest_roundoff", "sample_s_per_frame", "centroid_vs_tracks_m", "sole_z_cm_f1_3", "total_s")}, default=str))
