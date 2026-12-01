import json, math, sys
D = sys.argv[1]
ue = json.load(open(f"{D}/ue_import_report.json"))
ref = json.load(open(f"{D}/blender_bone_ref_eps.json"))
def qmul(a, b):
    w1,x1,y1,z1 = a; w2,x2,y2,z2 = b
    return (w1*w2-x1*x2-y1*y2-z1*z2, w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2)
def qang(a, b):
    d = abs(sum(x*y for x, y in zip(a, b)))
    return math.degrees(2*math.acos(min(1.0, d)))
out = {}
for var, anim in (("Robot0", "/Game/Robot0/robot_scale0_Anim.robot_scale0_Anim"), ("RobotEps", "/Game/RobotEps/robot_eps0_0001_Anim.robot_eps0_0001_Anim")):
    poses = ue[var]["assets"][anim]["poses"]
    for ev in poses:
        for f in ("445", "452", "470"):
            P = poses[ev][f]; R = ref[f]
            worst_t, worst_tn, worst_r, worst_rn, n = 0, None, 0, None, 0
            vis_scale_mismatch = 0
            for name, (t_b, q_b, s_b) in R.items():
                if name not in P: continue
                t_u, q_u, s_u = P[name]
                # Blender armature space (cm) -> UE component space: mirror Y
                tb = (t_b[0], -t_b[1], t_b[2])
                e = math.dist(tb, t_u)
                if e > worst_t: worst_t, worst_tn = e, name
                qb = (q_b[0], -q_b[1], q_b[2], -q_b[3])      # mirror Y: (w, -x, y, -z)
                if min(s_b) > 0.5 and min(s_u) > 0.5:
                    a = qang(qb, q_u)
                    if a > worst_r: worst_r, worst_rn = a, name
                if (min(s_b) > 0.5) != (min(s_u) > 0.5): vis_scale_mismatch += 1
                n += 1
            out[f"{var}/{ev}/f{f}"] = {"bones": n, "max_pos_err_cm": round(worst_t, 4), "worst_pos_bone": worst_tn,
                                       "max_rot_err_deg(visible)": round(worst_r, 4), "worst_rot_bone": worst_rn,
                                       "visible_flag_mismatch": vis_scale_mismatch,
                                       "curves": P.get("__curves__", P.get("__curves_err__"))}
        sw = poses[ev]["swap_local"]
        out[f"{var}/{ev}/swap_J_000"] = {k: {"scale": v["J_000"][2][0], "rot_wxyz": v["J_000"][1]} for k, v in sw.items()}
        out[f"{var}/{ev}/swap_S34_000"] = {k: {"scale": v["S34_000"][2][0], "rot_wxyz": v["S34_000"][1]} for k, v in sw.items()}
json.dump(out, open(f"{D}/ue_vs_blender.json", "w"), indent=1)
for k, v in out.items():
    print(k, json.dumps(v)[:700])
