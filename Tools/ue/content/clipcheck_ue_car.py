"""CAR COPY of clipcheck_ue.py (SPEC_LAMBO 2.12) for the C7 PROXY CAR = the UE half of P5. Run after import_character_car.py;
reference from clipcheck_prep_car.py. RAW and COMPRESSED evaluation:
 1. part bones: every part bone's component-space position vs the part's area centroid in the exported clip (pass 0.1 cm),
    the visible-surface centroid vs the sidecar rows;
 2. wheels: each wheel's Blender vertices at sample 0, carried rigidly by its part bone's UE pose to every key of
    A_WheelSpinTest (121) -> distance off its circle (hub_cm, axle_ue of wheels_proxy.json; pass 0.5 cm), vs the Blender
    vertices at the 6 verify samples, and the spin angle about axle_ue vs spin_sign_ue x 360 deg x t;
 3. hubs: in A_CarPose each wheel part bone and each WheelHub_* socket (component space) vs hub_cm (pass 0.1 cm = 1 mm);
    CarGun_L/_R sockets vs their component_cm; bone count = 18.
 FIX ROUND (proxy_car_review problem 2, 4): the proxy's runtime fields are no longer trivial (rest != hold, pivots off the
 hubs, part centroids off the hubs), and they are checked THROUGH the UE bone poses: in A_CarPose, hub_bone_cm / axle_bone /
 steer_axis_bone of each group bone and part_hub_cm / part_axle of each part bone map to hub_cm / axle_ue / steer_axis_ue
 (1 mm / 0.1 deg); in A_WheelSpinTest the runtime part formula hold x T(part_hub_cm) Q(part_axle, spin_sign_ue 2 pi t/dur)
 T(-part_hub_cm) reproduces the clip's wheel vertices; 4. A_WheelSteerTest: the group hub stays within 1 mm, the axle turns
 by the keyed angle (Blender +Z = UE -Z) and the runtime group formula T(hub_bone_cm) Q(steer_axis_bone) T(-hub_bone_cm)
 reproduces the clip; A_CarPoseOffsetY: centroid y 60 cm vs the UE bone poses (section 1, the 2.12 centroid-Y check).
 Negative controls (must exceed 1 cm, else the proxy could not catch the error): the runtime formulas with the T(hub) terms
 dropped, and with the part axle's bone-space Y sign flipped.
 FIX ROUND 2 (proxy_car_review_recheck.json): CarGun_L/_R socket +X vs component +Y (car forward) and +Z vs up in A_CarPose
 (0.1 deg; the old fixed yaw-90 rotator must miss by > 1 deg); spin negative control: the group's axle_bone used in place of
 part_axle must miss by > 1 cm (the wheel part bones now have their own frames); steer sign: a positive UE steer angle turns
 the wheel front toward the car's right (component -X).
-> Tools/ue/content/_out/clipcheck_ue_car.json"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib

REP = rjlib.Report("clipcheck_ue_car")
G = "/Game/RobotJet/Car/Proxy"
APE = unreal.AnimPoseExtensions
ML = unreal.MathLibrary
STAGE = {"PX": "32"}


def V(p):
    return unreal.Vector(float(p[0]), float(p[1]), float(p[2]))


def L(v):
    return [v.x, v.y, v.z]


def sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def norm(a):
    return math.sqrt(dot(a, a))


def interp_rows(rows, t):
    if t <= rows[0][0]:
        return rows[0][1:]
    for a, b in zip(rows, rows[1:]):
        if t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            return [a[i] + u * (b[i] - a[i]) for i in (1, 2, 3)]
    return rows[-1][1:]


def opts_for(ev):
    o = unreal.AnimPoseEvaluationOptions()
    o.set_editor_property("evaluation_type", getattr(unreal.AnimDataEvalType, ev))
    return o


def rod(v, k, th):
    """Rodrigues = FQuat(Axis, Angle).RotateVector (export_character._qrot)."""
    c, sn = math.cos(th), math.sin(th)
    kv = dot(k, v); kx = cross(k, v)
    return [v[i] * c + kx[i] * sn + k[i] * kv * (1 - c) for i in range(3)]


def delta(p, hub, axis, th):
    """the runtime bone-space delta T(hub) Q(axis, th) T(-hub) applied to a bone-local point p"""
    r = rod(sub(p, hub), axis, th)
    return [r[i] + hub[i] for i in range(3)]


def ang_deg(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(a, b) / (norm(a) * norm(b))))))


def circ(v, hub, axle):
    d = sub(v, hub); a = dot(d, axle)
    r = norm([d[i] - a * axle[i] for i in range(3)])
    return a, r


try:
    ref = json.load(open(f"{rjlib.OUT}/clipcheck_ref_car.json"))
    W = ref["wheels"]
    skel = unreal.load_asset(f"{G}/SKEL_ProxyCar")
    rp = APE.get_reference_pose(skel)
    REP.check("bones", len(APE.get_bone_names(rp)))
    res = {}
    # ---------------------------------------------------------------- 1. part bones + centroid
    for clip, samples in ref["clips"].items():
        seq = rjlib.load(f"{G}/Anims/{clip}")
        side = json.load(open(f"{rjlib.SA}/car/proxy/clips/{clip}.json"))
        out = []
        for ev in ("RAW", "COMPRESSED"):
            for s in samples:
                pose = APE.get_anim_pose_at_time(seq, s["t"], opts_for(ev))
                worst, wname, A, C = 0.0, "", 0.0, [0.0, 0.0, 0.0]
                for name, (x, y, z, area) in s["parts"].items():
                    p = APE.get_bone_pose(pose, name, unreal.AnimPoseSpaces.WORLD).translation
                    d = math.sqrt((p.x - x) ** 2 + (p.y - y) ** 2 + (p.z - z) ** 2)
                    if d > worst:
                        worst, wname = d, name
                    if s["vis"].get(STAGE[name.split("_")[0]], False):
                        A += area; C = [C[0] + area * p.x, C[1] + area * p.y, C[2] + area * p.z]
                C = [c / A for c in C]
                sc = interp_rows(side["centroid"], s["t"])
                out.append({"eval": ev, "t": s["t"], "max_part_err_cm": round(worst, 4), "worst_part": wname,
                            "ue_centroid": [round(c, 3) for c in C], "sidecar_centroid": [round(c, 3) for c in sc],
                            "ue_vs_sidecar_cm": round(math.dist(C, sc), 4)})
        res[clip] = out
        REP.log(clip, "max part err", max(o["max_part_err_cm"] for o in out), "centroid vs sidecar",
                max(o["ue_vs_sidecar_cm"] for o in out))
    REP.check("clips", res)
    # ---------------------------------------------------------------- 2. wheels through the spin clip
    seq = rjlib.load(f"{G}/Anims/A_WheelSpinTest")
    samples = ref["clips"]["A_WheelSpinTest"]
    s0 = samples[0]
    nkeys = unreal.AnimationLibrary.get_num_keys(seq)
    wres = {}
    for ev in ("RAW", "COMPRESSED"):
        o = opts_for(ev)
        P0 = APE.get_anim_pose_at_time(seq, s0["t"], o)
        T0 = {}
        loc0 = {}
        for g, w in W.items():
            for pn in w["parts"]:
                T0[pn] = APE.get_bone_pose(P0, pn, unreal.AnimPoseSpaces.WORLD)
                loc0[pn] = [L(ML.inverse_transform_location(T0[pn], V(v))) for v in s0["wheel_verts"][pn]]
        per = {g: {"circle_max_cm": 0.0, "angle_err_max_deg": 0.0, "vs_blender_max_cm": 0.0, "runtime_part_formula_cm": 0.0,
                   "neg_no_hub_terms_cm": 0.0, "neg_axle_y_flipped_cm": 0.0, "neg_axle_bone_for_part_axle_cm": 0.0} for g in W}
        dur = (nkeys - 1) / 120.0
        for k in range(nkeys):
            t = k / 120.0
            Pk = APE.get_anim_pose_at_time(seq, t, o)
            sref = next((s for s in samples if abs(s["t"] - t) < 1e-6), None)
            for g, w in W.items():
                hub, axle = w["hub_cm"], w["axle_ue"]
                ss, cc = 0.0, 0.0
                for pn in w["parts"]:
                    Tk = APE.get_bone_pose(Pk, pn, unreal.AnimPoseSpaces.WORLD)
                    # fix round: the RUNTIME path. Hold pose x T(part_hub_cm) Q(part_axle, spin_sign_ue 2 pi t / dur)
                    # T(-part_hub_cm) in the part bone's own space must reproduce the clip's part bone (every wheel vertex)
                    ph = w["stage_hubs"]["32"]["parts"][pn]["part_hub_cm"]; pa = w["stage_hubs"]["32"]["parts"][pn]["part_axle"]
                    th = w["spin_sign_ue"] * 2.0 * math.pi * t / dur
                    pa_bad = [pa[0], -pa[1], pa[2]]
                    ab = w["stage_hubs"]["32"]["axle_bone"]     # fix round 2: the GROUP-space axle used in the part's space
                    for lv in loc0[pn]:
                        vr = L(ML.transform_location(T0[pn], V(delta(lv, ph, pa, th))))
                        vk = L(ML.transform_location(Tk, V(lv)))
                        per[g]["runtime_part_formula_cm"] = max(per[g]["runtime_part_formula_cm"], math.dist(vr, vk))
                        # negative controls (must be LARGE): the T(hub) terms dropped; the bone-space Y sign of the axle wrong
                        vn = L(ML.transform_location(T0[pn], V(delta(lv, [0.0, 0.0, 0.0], pa, th))))
                        per[g]["neg_no_hub_terms_cm"] = max(per[g]["neg_no_hub_terms_cm"], math.dist(vn, vk))
                        vy = L(ML.transform_location(T0[pn], V(delta(lv, ph, pa_bad, th))))
                        per[g]["neg_axle_y_flipped_cm"] = max(per[g]["neg_axle_y_flipped_cm"], math.dist(vy, vk))
                        vab = L(ML.transform_location(T0[pn], V(delta(lv, ph, ab, th))))
                        per[g]["neg_axle_bone_for_part_axle_cm"] = max(per[g]["neg_axle_bone_for_part_axle_cm"], math.dist(vab, vk))
                    for i, lv in enumerate(loc0[pn]):
                        v = L(ML.transform_location(Tk, V(lv)))
                        v0 = s0["wheel_verts"][pn][i]
                        a0, r0 = circ(v0, hub, axle); a1, r1 = circ(v, hub, axle)
                        e = math.sqrt((a1 - a0) ** 2 + (r1 - r0) ** 2)
                        per[g]["circle_max_cm"] = max(per[g]["circle_max_cm"], e)
                        if sref is not None:
                            per[g]["vs_blender_max_cm"] = max(per[g]["vs_blender_max_cm"], math.dist(v, sref["wheel_verts"][pn][i]))
                        if r0 > 1.0:
                            d0 = sub(v0, hub); d1 = sub(v, hub)
                            u0 = [d0[j] - a0 * axle[j] for j in range(3)]; u1 = [d1[j] - a1 * axle[j] for j in range(3)]
                            ss += dot(cross(u0, u1), axle) / (r0 * r1); cc += dot(u0, u1) / (r0 * r1)
                ang = math.degrees(math.atan2(ss, cc))
                want = w["spin_sign_ue"] * 360.0 * t / ((nkeys - 1) / 120.0)     # 0 -> 360 deg over the clip
                want = ((want + 180.0) % 360.0) - 180.0
                err = abs(((ang - want) + 180.0) % 360.0 - 180.0)
                per[g]["angle_err_max_deg"] = max(per[g]["angle_err_max_deg"], err)
        wres[ev] = {g: {k: round(v, 5) for k, v in d.items()} for g, d in per.items()}
        REP.log("wheels", ev, wres[ev])
    REP.check("wheel_keys", nkeys)
    REP.check("wheels_spin", wres)
    # ---------------------------------------------------------------- 3. hubs and sockets in A_CarPose
    seq = rjlib.load(f"{G}/Anims/A_CarPose")
    mesh = rjlib.load(f"{G}/SK_ProxyCar32")
    hub = {}
    for ev in ("RAW", "COMPRESSED"):
        pose = APE.get_anim_pose_at_time(seq, 0.0, opts_for(ev))
        for g, w in W.items():
            # fix round (proxy_car_review problem 2): every RUNTIME field mapped through the UE bone poses of the hold
            Tg = APE.get_bone_pose(pose, g, unreal.AnimPoseSpaces.WORLD)
            e = {"hub_bone_vs_hub_cm": round(math.dist(L(ML.transform_location(Tg, V(w["hub_bone_cm"]))), w["hub_cm"]), 5),
                 "axle_bone_vs_axle_ue_deg": round(ang_deg(L(ML.transform_direction(Tg, V(w["axle_bone"]))), w["axle_ue"]), 5),
                 "steer_axis_bone_vs_ue_deg": round(ang_deg(L(ML.transform_direction(Tg, V(w["steer_axis_bone"]))),
                                                            w["steer_axis_ue"]), 5)}
            for pn, pi in w["stage_hubs"]["32"]["parts"].items():
                Tp = APE.get_bone_pose(pose, pn, unreal.AnimPoseSpaces.WORLD)
                e[f"{pn}_part_hub_vs_hub_cm"] = round(math.dist(L(ML.transform_location(Tp, V(pi["part_hub_cm"]))), w["hub_cm"]), 5)
                e[f"{pn}_part_axle_vs_axle_ue_deg"] = round(ang_deg(L(ML.transform_direction(Tp, V(pi["part_axle"]))), w["axle_ue"]), 5)
                e[f"{pn}_head_off_hub_cm"] = round(math.dist(L(Tp.translation), w["hub_cm"]), 4)
            e["hub_bone_norm_cm"] = round(norm(w["hub_bone_cm"]), 3)
            try:
                so = mesh.find_socket(f"WheelHub_{g}")
                Tb = APE.get_bone_pose(pose, str(so.get_editor_property("bone_name")), unreal.AnimPoseSpaces.WORLD)
                sp = L(ML.transform_location(Tb, so.get_editor_property("relative_location")))
                e["socket_vs_hub_cm"] = round(math.dist(sp, w["hub_cm"]), 5)
            except Exception as ex:
                e["socket_err"] = str(ex)
            e["contact_z_cm"] = w["contact_cm"][2]
            hub[f"{ev}_{g}"] = e
        for name in ("CarGun_L", "CarGun_R"):
            try:
                so = mesh.find_socket(name)
                Tb = APE.get_bone_pose(pose, str(so.get_editor_property("bone_name")), unreal.AnimPoseSpaces.WORLD)
                sp = L(ML.transform_location(Tb, so.get_editor_property("relative_location")))
                # fix round 2: socket rotation. Socket +X (forward) must be UE component +Y (car forward) and +Z up (0.1 deg);
                # negative control: the old fixed rotator (pitch 0, yaw 90, roll 0) must miss by > 1 deg
                rr = so.get_editor_property("relative_rotation")
                fx = L(ML.transform_direction(Tb, ML.get_forward_vector(rr)))
                fz = L(ML.transform_direction(Tb, ML.get_up_vector(rr)))
                old = unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0)
                fo = L(ML.transform_direction(Tb, ML.get_forward_vector(old)))
                hub[f"{ev}_{name}"] = {"bone": str(so.get_editor_property("bone_name")), "component_cm": [round(x, 3) for x in sp],
                                       "vs_export_cm": round(math.dist(sp, ref["sockets"][name]["component_cm"]), 5),
                                       "rotator": [round(rr.pitch, 4), round(rr.yaw, 4), round(rr.roll, 4)],
                                       "fwd_component": [round(x, 6) for x in fx], "up_component": [round(x, 6) for x in fz],
                                       "fwd_vs_car_forward_deg": round(ang_deg(fx, [0.0, 1.0, 0.0]), 5),
                                       "up_vs_component_up_deg": round(ang_deg(fz, [0.0, 0.0, 1.0]), 5),
                                       "neg_fixed_yaw90_fwd_deg": round(ang_deg(fo, [0.0, 1.0, 0.0]), 3)}
            except Exception as ex:
                hub[f"{ev}_{name}"] = {"err": str(ex)}
    REP.check("hubs_carpose", hub)
    # ---------------------------------------------------------------- 4. steer sweep (fix round, 2.12 wheels row)
    st = ref["steer_test"]
    seq = rjlib.load(f"{G}/Anims/{st['clip']}")
    rows = st["rows_film_deg"]
    nk = unreal.AnimationLibrary.get_num_keys(seq)
    steer = {}
    for ev in ("RAW", "COMPRESSED"):
        o = opts_for(ev)
        P0 = APE.get_anim_pose_at_time(seq, 0.0, o)
        per = {}
        for g, w in W.items():
            Tg0 = APE.get_bone_pose(P0, g, unreal.AnimPoseSpaces.WORLD)
            pts = [L(ML.inverse_transform_location(Tg0, V(v))) for v in ref["clips"]["A_WheelSpinTest"][0]["wheel_verts"][w["parts"][0]][::6]]
            per[g] = {"hub_move_cm": 0.0, "angle_err_deg": 0.0, "runtime_group_formula_cm": 0.0, "max_angle_ue_deg": 0.0,
                      "neg_no_hub_terms_cm": 0.0, "sign_at_max": None}
            amax = 0.0
            for k in range(nk):
                t = k / 120.0
                want_b = rows[min(k, len(rows) - 1)][1] if g in st["groups"] else 0.0
                want = -want_b                      # Blender +Z rotation = UE -Z rotation (Y mirrored), UE component +Z up
                Tk = APE.get_bone_pose(APE.get_anim_pose_at_time(seq, t, o), g, unreal.AnimPoseSpaces.WORLD)
                hk = L(ML.transform_location(Tk, V(w["hub_bone_cm"])))
                per[g]["hub_move_cm"] = max(per[g]["hub_move_cm"], math.dist(hk, w["hub_cm"]))
                ak = L(ML.transform_direction(Tk, V(w["axle_bone"])))
                up = w["steer_axis_ue"]; a0 = w["axle_ue"]
                ang = math.degrees(math.atan2(dot(cross(a0, ak), up), dot(a0, ak)))
                per[g]["angle_err_deg"] = max(per[g]["angle_err_deg"], abs(ang - want))
                per[g]["max_angle_ue_deg"] = max(per[g]["max_angle_ue_deg"], abs(ang))
                if abs(ang) > amax + 1e-9 and g in st["groups"]:
                    # fix round 2 (steer sign): wheel front = up x axle; a POSITIVE UE angle must turn it toward the car's
                    # right (component -X), i.e. sign(angle) * front.x < 0
                    amax = abs(ang); fr = cross(up, ak)
                    per[g]["sign_at_max"] = {"ue_angle_deg": round(ang, 4), "front_x": round(fr[0], 5),
                                             "positive_turns_right": bool((ang > 0) == (fr[0] < 0))}
                th = math.radians(want)
                for lp in pts:                      # runtime: hold x T(hub_bone_cm) Q(steer_axis_bone, steer) T(-hub_bone_cm)
                    vr = L(ML.transform_location(Tg0, V(delta(lp, w["hub_bone_cm"], w["steer_axis_bone"], th))))
                    vk = L(ML.transform_location(Tk, V(lp)))
                    per[g]["runtime_group_formula_cm"] = max(per[g]["runtime_group_formula_cm"], math.dist(vr, vk))
                    vn = L(ML.transform_location(Tg0, V(delta(lp, [0.0, 0.0, 0.0], w["steer_axis_bone"], th))))
                    per[g]["neg_no_hub_terms_cm"] = max(per[g]["neg_no_hub_terms_cm"], math.dist(vn, vk))
        steer[ev] = {g: {k: (round(v, 5) if isinstance(v, float) else v) for k, v in d.items()} for g, d in per.items()}
        REP.log("steer", ev, steer[ev])
    REP.check("steer_keys", nk)
    REP.check("steer", steer)
    worst = {"part_err_cm": max(o["max_part_err_cm"] for c in res.values() for o in c),
             "centroid_vs_sidecar_cm": max(o["ue_vs_sidecar_cm"] for c in res.values() for o in c),
             "wheel_circle_cm": max(d["circle_max_cm"] for e in wres.values() for d in e.values()),
             "wheel_vs_blender_cm": max(d["vs_blender_max_cm"] for e in wres.values() for d in e.values()),
             "spin_angle_err_deg": max(d["angle_err_max_deg"] for e in wres.values() for d in e.values()),
             "hub_runtime_cm": max(max(x for kk, x in v.items() if kk.endswith("hub_vs_hub_cm")) for k, v in hub.items() if "WHEEL" in k),
             "axis_runtime_deg": max(max(x for kk, x in v.items() if kk.endswith("_deg")) for k, v in hub.items() if "WHEEL" in k),
             "spin_runtime_part_formula_cm": max(d["runtime_part_formula_cm"] for e in wres.values() for d in e.values()),
             "steer_hub_move_cm": max(d["hub_move_cm"] for e in steer.values() for d in e.values()),
             "steer_angle_err_deg": max(d["angle_err_deg"] for e in steer.values() for d in e.values()),
             "steer_runtime_group_formula_cm": max(d["runtime_group_formula_cm"] for e in steer.values() for d in e.values()),
             "centroid_offset_clip_y_cm": res.get("A_CarPoseOffsetY", [{}])[0].get("ue_centroid", [0, 0, 0])[1],
             "neg_spin_no_hub_terms_min_cm": min(d["neg_no_hub_terms_cm"] for e in wres.values() for d in e.values()),
             "neg_spin_axle_y_flipped_min_cm": min(d["neg_axle_y_flipped_cm"] for e in wres.values() for d in e.values()),
             "neg_steer_no_hub_terms_min_cm": min(d["neg_no_hub_terms_cm"] for e in steer.values() for g, d in e.items()
                                                  if g in st["groups"]),
             "hub_socket_cm": max((v.get("socket_vs_hub_cm", 99.0) for k, v in hub.items() if "WHEEL" in k), default=99.0),
             "cargun_cm": max((v.get("vs_export_cm", 99.0) for k, v in hub.items() if "CarGun" in k), default=99.0),
             "cargun_fwd_deg": max((v.get("fwd_vs_car_forward_deg", 99.0) for k, v in hub.items() if "CarGun" in k), default=99.0),
             "cargun_up_deg": max((v.get("up_vs_component_up_deg", 99.0) for k, v in hub.items() if "CarGun" in k), default=99.0),
             "neg_cargun_fixed_yaw90_min_deg": min((v.get("neg_fixed_yaw90_fwd_deg", 0.0) for k, v in hub.items() if "CarGun" in k),
                                                   default=0.0),
             "neg_spin_axle_bone_for_part_axle_min_cm": min(d["neg_axle_bone_for_part_axle_cm"] for e in wres.values()
                                                            for d in e.values()),
             "steer_positive_turns_right": all(d["sign_at_max"] and d["sign_at_max"]["positive_turns_right"]
                                               for e in steer.values() for g, d in e.items() if g in st["groups"])}
    REP.check("worst", worst)
    REP.check("pass", bool(worst["part_err_cm"] <= 0.1 and worst["wheel_circle_cm"] <= 0.5 and worst["hub_runtime_cm"] <= 0.1
                           and worst["axis_runtime_deg"] <= 0.1 and worst["hub_socket_cm"] <= 0.1
                           and worst["spin_angle_err_deg"] < 0.5 and worst["centroid_vs_sidecar_cm"] <= 1.0
                           and worst["steer_hub_move_cm"] <= 0.1 and worst["steer_angle_err_deg"] <= 0.5
                           and worst["spin_runtime_part_formula_cm"] <= 0.5 and worst["steer_runtime_group_formula_cm"] <= 0.1
                           and worst["neg_spin_no_hub_terms_min_cm"] > 1.0 and worst["neg_spin_axle_y_flipped_min_cm"] > 1.0
                           and worst["neg_steer_no_hub_terms_min_cm"] > 1.0 and abs(worst["centroid_offset_clip_y_cm"] - 60.0) <= 1.0
                           and worst["cargun_cm"] <= 0.1 and worst["cargun_fwd_deg"] <= 0.1 and worst["cargun_up_deg"] <= 0.1
                           and worst["neg_cargun_fixed_yaw90_min_deg"] > 1.0
                           and worst["neg_spin_axle_bone_for_part_axle_min_cm"] > 1.0 and worst["steer_positive_turns_right"]))
except Exception as ex:
    REP.err("top", ex)
REP.save()
