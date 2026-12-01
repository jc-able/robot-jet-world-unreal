"""export_character_car.py - the car character (SPEC_LAMBO 2.7, 2.12, 5.3) from a snapshot of the car game master.

  RJ_CHAR_CONFIG=car_<tag>.json memgate.py run --need 12 -- Blender -b --factory-startup <out>/_input/car_master_p10.blend \
      --python Tools/blender/car/export/export_character_car.py [-- --notex]

Writes into SourceArt/car/export/<tag>/ (paths.out of the config):
  RJ_Character.fbx   skeleton (rj_skeleton: root, body at AIRZ, 22 group bones, one bone per part, ik_foot_l/r; rigid skin;
                     bind = robot pose; robot faces Blender -Y) + one skinned mesh per stage present (SK_CarRobot<robot>
                     leader, followers SK_CarStage<id> / SK_Car<vehicle>), slots MS_Car<id> + the graphite second section
                     (M_Graphite_Mech_<id>) + MS_CarLamp on the lamp faces
  wheels.json        2.7 schema: RUNTIME (group bone space, posed at the car hold) + CHECK-ONLY (component space, ground root
                     rule) + stage_hubs for EVERY stage present (part_hub_cm / part_axle per wheel part bone inside the
                     measured cylinder) + k_spokes (symmetry search, <= 3 mm self-map, else null)
  sockets.json       CarGun_L/_R on HOOD (rotation from the HOOD pose at the car hold), Muzzle_R on FOREARM_R, WheelHub_* debug
  textures/, materials.json   basecolor + normal (OpenGL) + mask (R rough, G metal, B coat) from the 5.3 surface classes
  verify/character_report.json  bones, triangles per stage, slots, rest checks
The master is opened read only and never saved."""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_export_lib as L                                   # sets sys.path to export_tools, loads the config
import char_config
import rj_skeleton as rj
import wheel_fit

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CFG = L.CFG
DIRS = char_config.out_dirs(CFG)
OUT, TEX = DIRS["out"], DIRS["tex"]
MATC = CFG["materials"]
CLS = MATC["classes"]
T0 = time.time()
REP = {"rj_skeleton": rj.VERSION, "config": CFG["_path"], "master": rj.MASTER, "master_sha256": L.sha256(rj.MASTER)}


def tick(n):
    REP.setdefault("timing_s", {})[n] = round(time.time() - T0, 2)
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


sc = bpy.context.scene
vl = bpy.context.view_layer
rig = L.load_car(rj)
REP["rest_mpi_fix_max"] = rig.mpi_fix_max
ao, R = rj.build_armature(rig)
EXP = ao.users_collection[0]
REP["bones"] = len(ao.data.bones)
REP["bones_expected"] = 4 + len(rig.groups) + len(rig.all)
REP["rest_roundoff_cm"] = rig.rest_roundoff
REP["groups"] = list(rig.groups)
REP["parts_per_stage"] = {s: len(rig.parts[s]) for s in rig.parts}
tick("armature")
WIN = L.clip_windows(sc)


def local_co(o):
    co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


LOCAL = {o.name: local_co(o) for o in rig.all}


def rest_verts(o):
    """bind pose, armature (root) space, cm"""
    M = np.array(rj.G_REST @ Matrix.Scale(rj.CM, 4) @ rig.M_rest[o.name])
    return LOCAL[o.name] @ M[:3, :3].T + M[:3, 3]


def pose_at(clip, key):
    """sample the master at a clip key; carrier = the master's root (RIG_WORLD location) = the clip's own carrier."""
    f = float(WIN[clip][0] + key)
    S = rj.sample(rig, [f])
    car = np.array([S["Mw"][0][:3, 3]])
    P = rj.pose_matrices(rig, S, car, R)
    P = L.apply_car_body(rj, rig, S, car, P, R)
    return S, car, P


def posed_verts(o, S, car, i=0):
    M = S["Mp"][o.name][i]
    return (LOCAL[o.name] @ M[:3, :3].T + M[:3, 3] - np.asarray(car[i])) * rj.CM


# ------------------------------------------------------------------ wheels: stage hubs (bind = each stage's fitted pose)
SEEDS = json.load(open(CFG["paths"]["wheel_seeds"]))["after"]
WSK = next(s for s in CFG["sockets"] if s["kind"] == "wheels_car")
CYL = WSK["cylinder"]
PART = {o.name: o for o in rig.all}


def cyl_coords(V, hub, axle):
    d = V - hub
    a = d @ axle
    return a, np.linalg.norm(d - np.outer(a, axle), axis=1)


def wheel_cluster(stage, g, Vfun):
    """seed parts (the chain's tyre parts) -> fit; members = every part of the stage in group g whose vertices all lie in
    the measured cylinder (r <= r_fac R, |axial| <= W/2 + add); also reports parts of OTHER groups inside it."""
    seeds = [p for p in SEEDS.get(stage, {}).get(g, {}).get("parts", []) if p in PART]
    note = None
    if not seeds:
        return None, f"no seed parts for {stage}/{g}"
    wrong = [p for p in seeds if rig.group_of[p] != g]
    if wrong:
        note = f"seed parts not in group {g}: {wrong}"
    V = np.concatenate([Vfun(PART[p]) for p in seeds])
    fw = wheel_fit.fit_wheel(V)
    hub, axle, Rr, W = fw["hub"], fw["axle"], fw["radius"], fw["width"]
    members, outside, others_in = [], [], []
    for o in rig.parts[stage]:
        a, r = cyl_coords(Vfun(o), hub, axle)
        inside = (r.max() <= CYL["r_fac"] * Rr) and (np.abs(a).max() <= W / 2 + CYL["half_w_add_cm"])
        if rig.group_of[o.name] == g:
            (members if inside else outside).append(o.name)
        elif inside:
            others_in.append(o.name)
    return dict(fit=fw, seeds=seeds, members=members, group_parts_outside=outside, other_group_parts_inside=others_in,
                note=note), None


def tread_radius(V, hub, axle):
    """robust tread radius: the 99th percentile of the radial distance of the centre-tread vertices (|axial| <= 0.3 x the
    tyre width). The fit's radius (the largest radial distance) follows single spikes of the Tripo tyres (up to 1.5 cm on
    the round-8 car), which shifts the circle's bottom by as much (measured on the r8B hold: max 37.0-40.3 cm vs this
    36.3-38.8 cm). wheel_fit's hub / axle are kept."""
    a, r = cyl_coords(V, hub, axle)
    w = a.max() - a.min()
    c = r[np.abs(a) <= 0.3 * w]
    return float(np.percentile(c, 99)) if len(c) >= 20 else float(r.max())


def bone_space(Pbone, p_arm=None, d_arm=None):
    Bi = Pbone.inverted()
    out = []
    if p_arm is not None:
        out.append(L.ue(Bi @ Vector(np.asarray(p_arm).tolist())))
    if d_arm is not None:
        v = (Bi.to_3x3() @ Vector(np.asarray(d_arm).tolist())).normalized()
        out.append(L.ue(v, 6))
    return out


def stage_hub_entry(stage, g, ref_axle_bone=None):
    cl, err = wheel_cluster(stage, g, rest_verts)
    if err:
        return {"error": err}, None
    fw = cl["fit"]
    hub, axle = fw["hub"], fw["axle"].copy()
    hub_b, ax_b = bone_space(R[g], hub, axle)
    if ref_axle_bone is not None and np.dot(ax_b, ref_axle_bone) < 0:          # same spin sense as the car stage's wheel
        axle = -axle
        hub_b, ax_b = bone_space(R[g], hub, axle)
    parts = {}
    for p in cl["members"]:
        ph, pa = bone_space(R[p], hub, axle)
        parts[p] = {"part_hub_cm": ph, "part_axle": pa}
    Rt = tread_radius(np.concatenate([rest_verts(PART[p]) for p in cl["seeds"]]), hub, axle)
    e = {"hub_bone_cm": hub_b, "axle_bone": ax_b, "radius_cm": round(Rt, 3), "radius_max_cm": round(fw["radius"], 3),
         "width_cm": round(fw["width"], 3),
         "seed_parts": cl["seeds"], "parts": parts, "group_parts_not_spun": cl["group_parts_outside"],
         "other_group_parts_inside_cylinder": cl["other_group_parts_inside"],
         "measured": "bind pose = this stage's fitted chain pose relative to its group bones (rest), armature cm"}
    if cl["note"]:
        e["note"] = cl["note"]
    return e, (hub, axle, fw, cl)


def kspokes(V, hub, axle, kmax, tol, rim_frac, Rr):
    """symmetry search on the rim (vertices with r < rim_frac R): for k = 2..kmax rotate by 360/k about the axle and take
    the max (and p95) nearest-vertex distance; accepted = the largest k whose max <= tol (cm)."""
    a, r = cyl_coords(V, hub, axle)
    Vr = V[r < rim_frac * Rr]
    if len(Vr) < 20:
        return None, {}
    kd = KDTree(len(Vr))
    for i, v in enumerate(Vr):
        kd.insert(Vector(v.tolist()), i)
    kd.balance()
    res = {}
    for k in range(2, kmax + 1):
        Q = np.array([L.qrot(v - hub, axle, 2 * math.pi / k) + hub for v in Vr[::max(1, len(Vr) // 4000)]])
        d = np.array([kd.find(Vector(q.tolist()))[2] for q in Q])
        res[k] = (round(float(d.max()), 3), round(float(np.percentile(d, 95)), 3))
    ok = [k for k, (mx, p) in res.items() if mx <= tol]
    return (max(ok) if ok else None), res


def wheels_json():
    VEH = WSK["stage"]
    S, car, P = pose_at(WSK["clip"], WSK["key"])
    if WSK.get("root") == "ground":
        assert abs(float(car[0][2]) - float(WSK.get("ground", 0.0))) < 1e-6, f"A_CarPose root z {car[0][2]} is not the ground"
    out = {"version": 3, "tag": CFG["tag"], "source": rj.MASTER, "clip": WSK["clip"], "key": WSK["key"], "stage": VEH,
           "root_rule": "ground: the root is A_CarPose's own carrier (the master's RIG_WORLD on the road under the bridged "
                        "centroid), z = 0 (SPEC_LAMBO 2.7 root rule; not the air rule centroid - body rest)",
           "space": "RUNTIME: hub_bone_cm / axle_bone / steer_axis_bone = UE bone space of the wheel GROUP bone (Blender bone "
                    "space, Y negated), posed at the car hold; stage_hubs.<stage>.hub_bone_cm / axle_bone = group bone space at "
                    "that stage's fitted pose; stage_hubs.<stage>.parts.<part bone>.part_hub_cm / part_axle = UE bone space "
                    "of that PART bone (pose independent: the runtime spins these). CHECK-ONLY: hub_cm / contact_cm / axle_ue / "
                    "steer_axis_ue = UE component space relative to root (Blender x, -y, z) in A_CarPose; *_blender = Blender "
                    "armature axes (debug)",
           "spin": "per frame: angle += spin_sign_ue * (forward speed cm/s * dt) / radius_cm; each VISIBLE stage's wheel part "
                   "bones: delta = T(part_hub_cm) Q(part_axle, angle) T(-part_hub_cm); the group bone carries steer + travel "
                   "only: T(hub_bone_cm) Q(steer_axis_bone, steer) T(-hub_bone_cm)",
           "axle_convention": "car stage: the axle points to the car's LEFT on all four wheels; other stages: the sign that "
                              "agrees (dot > 0 in group bone space) with the car stage's axle_bone of the same group",
           "steer_sign": "UE: Q(steer_axis_bone, +a) turns the front of the wheel toward the car's RIGHT; left = negative",
           "cylinder": CYL, "wheels": {}}
    sgn = int(WSK.get("spin_sign_ue", -1))
    Vfun = lambda o: posed_verts(o, S, car)
    for w in WSK["wheels"]:
        g = w["group"]
        cl, err = wheel_cluster(VEH, g, Vfun)
        if err:
            out["wheels"][w["name"]] = {"group": g, "error": err}
            continue
        fw = cl["fit"]
        hub, axle, W = fw["hub"], fw["axle"], fw["width"]
        if axle[0] < 0:
            axle = -axle
        Vt = np.concatenate([Vfun(PART[p]) for p in cl["seeds"]])
        Rr = tread_radius(Vt, hub, axle)
        up = np.array([0.0, 0.0, 1.0]) - axle * axle[2]; up /= np.linalg.norm(up)
        contact = hub - up * Rr                                      # the tread circle's lowest point (in the wheel plane)
        hub_b, ax_b = bone_space(P[g][0], hub, axle)
        up_b = bone_space(P[g][0], None, up)[0]
        hu, cu, au = np.array(L.ue(hub)), np.array(L.ue(contact)), np.array(L.ue(axle, 6))
        moved = L.qrot(cu - hu, au, sgn * 0.01) - (cu - hu)           # a forward roll moves the contact point backward (UE -Y)
        k, kres = kspokes(np.concatenate([Vfun(PART[p]) for p in cl["members"]]), hub, axle,
                          WSK["k_spokes"]["k_max"], WSK["k_spokes"]["tol_cm"], WSK["k_spokes"]["rim_r_frac"], Rr)
        out["wheels"][w["name"]] = {
            "bone": g, "group": g, "steer": bool(w.get("steer")), "parts": cl["members"], "seed_parts": cl["seeds"],
            "group_parts_not_spun": cl["group_parts_outside"], "other_group_parts_inside_cylinder": cl["other_group_parts_inside"],
            "hub_bone_cm": hub_b, "axle_bone": ax_b, "steer_axis_bone": up_b,
            "radius_cm": round(Rr, 4), "radius_max_cm": round(fw["radius"], 4), "width_cm": round(W, 4), "spin_sign_ue": sgn,
            "camber_deg": round(math.degrees(math.asin(min(1.0, abs(float(axle[2]))))), 3),
            "hub_cm": L.ue(hub), "contact_cm": L.ue(contact), "lowest_tyre_vertex_z_cm": round(float(Vt[:, 2].min()), 4),
            "axle_ue": L.ue(axle, 6), "steer_axis_ue": L.ue(up, 6),
            "hub_cm_blender": [round(float(x), 4) for x in hub], "axle_blender": [round(float(x), 6) for x in axle],
            "pca_variance_cm2": [round(float(x), 2) for x in sorted(fw["variance"])],
            "sign_check": "ok" if moved[1] < 0 else "FAIL",
            "rim_symmetry_k": k, "rim_symmetry_search_cm": {str(kk): v for kk, v in kres.items()}}
        if cl["note"]:
            out["wheels"][w["name"]]["note"] = cl["note"]
    W_ = out["wheels"]
    ks = [v.get("rim_symmetry_k") for v in W_.values()]
    out["k_spokes"] = (min(ks) if all(k is not None for k in ks) else None)
    out["rim_symmetry"] = out["k_spokes"]
    out["k_spokes_rule"] = (f"symmetry search k <= {WSK['k_spokes']['k_max']} on the car rims (r < "
                            f"{WSK['k_spokes']['rim_r_frac']} R); accepted only if the rotated rim maps onto itself within "
                            f"{WSK['k_spokes']['tol_cm'] * 10:.0f} mm (max nearest vertex); null = the runtime uses k = 40 "
                            "(SPEC_LAMBO 2.7); confirm by eye on the label sheet")
    if all("hub_cm" in W_.get(n, {}) for n in ("FWHEEL_L", "RWHEEL_L", "FWHEEL_R", "RWHEEL_R")):
        out["wheelbase_cm"] = round(W_["FWHEEL_L"]["hub_cm"][1] - W_["RWHEEL_L"]["hub_cm"][1], 3)
        out["track_front_cm"] = round(W_["FWHEEL_L"]["hub_cm"][0] - W_["FWHEEL_R"]["hub_cm"][0], 3)
        out["track_rear_cm"] = round(W_["RWHEEL_L"]["hub_cm"][0] - W_["RWHEEL_R"]["hub_cm"][0], 3)
    # stage hubs, every stage present; the car stage first (it sets the axle sense of the others)
    order = [VEH] + [s for s in CFG["stage_ids"] if s != VEH]
    fits = {}
    for w in WSK["wheels"]:
        g = w["group"]
        sh = {}
        ref = None
        for s in order:
            if s == VEH:      # the car stage: agree with the hold's axle_bone (the car's left)
                ref = np.array(W_[w["name"]]["axle_bone"]) if "axle_bone" in W_.get(w["name"], {}) else None
            e, fit = stage_hub_entry(s, g, ref)
            if s == VEH and "axle_bone" in e:
                ref = np.array(e["axle_bone"])
                hold = W_.get(w["name"], {})
                if "hub_bone_cm" in hold:   # bind (fitted local) vs hold: equal when the hold is the car stage's key
                    e["vs_hold_hub_cm"] = round(float(np.linalg.norm(np.array(e["hub_bone_cm"]) - np.array(hold["hub_bone_cm"]))), 4)
                    e["vs_hold_axle_deg"] = round(math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(e["axle_bone"], hold["axle_bone"])))))), 4)
            sh[s] = e
            fits[(s, g)] = fit
        if w["name"] in W_:
            W_[w["name"]]["stage_hubs"] = sh
    json.dump(out, open(os.path.join(OUT, WSK["file"]), "w"), indent=1)
    REP["wheels"] = {k: {"radius_cm": v.get("radius_cm"), "hub_cm": v.get("hub_cm"), "contact_cm": v.get("contact_cm"),
                         "sign": v.get("sign_check"), "k": v.get("rim_symmetry_k"),
                         "stage_hub_parts": {s: sorted(e.get("parts", {})) for s, e in v.get("stage_hubs", {}).items()}}
                     for k, v in W_.items()}
    return out, fits, (S, car, P)


WHEELS, WFITS, HOLD = wheels_json()
tick("wheels")


# ------------------------------------------------------------------ sockets: CarGun_L/_R (HOOD, hold), Muzzle_R, WheelHub_*
def gun_rotator(Pb):
    """socket +X = car forward (Blender armature -Y = UE component +Y), +Z = up, from the bone's armature pose at the hold
    (proxy fix round 2: HOOD turns at the hold, a fixed yaw is wrong). Returns UE FRotator + the UE bone-space axes."""
    Rt = Pb.to_3x3().normalized().transposed()
    f = Rt @ Vector((0.0, -1.0, 0.0)); u = Rt @ Vector((0.0, 0.0, 1.0))
    X = np.array([f.x, -f.y, f.z]); Z = np.array([u.x, -u.y, u.z])
    X /= np.linalg.norm(X); Z -= X * (X @ Z); Z /= np.linalg.norm(Z)
    p = math.asin(max(-1.0, min(1.0, float(X[2])))); y = math.atan2(float(X[1]), float(X[0]))
    Y0 = np.array([-math.sin(y), math.cos(y), 0.0])
    Z0 = np.array([-math.sin(p) * math.cos(y), -math.sin(p) * math.sin(y), math.cos(p)])
    r = math.atan2(float(Z @ Y0), float(Z @ Z0))
    return ({"pitch": round(math.degrees(p), 4), "yaw": round(math.degrees(y), 4), "roll": round(math.degrees(r), 4)},
            [round(float(x), 6) for x in X], [round(float(x), 6) for x in Z])


def sockets_json():
    socks = {"space": "UE bone space of the named bone (Blender bone space with Y negated), cm; rotation = UE FRotator "
                      "(pitch, yaw, roll) deg; socket +X = the firing direction", "tag": CFG["tag"], "sockets": {}}
    for sk in CFG["sockets"]:
        if sk["kind"] == "car_guns":
            S, car, P = HOLD if (sk["clip"], sk["key"]) == (WSK["clip"], WSK["key"]) else pose_at(sk["clip"], sk["key"])
            V = np.concatenate([posed_verts(o, S, car) for o in rig.parts[CFG["vehicle_stage"]]])
            hw = (V[:, 0].max() - V[:, 0].min()) / 2.0; zt = V[:, 2].max()
            pl = sk["place"]
            Pb = P[sk["bone"]][0]
            rot, fx, fz = gun_rotator(Pb)
            for name, side in sk["guns"].items():
                xs, zs = side * pl["x_frac"] * hw, pl["z_frac"] * zt
                m = (np.abs(V[:, 0] - xs) < pl["window_cm"]) & (np.abs(V[:, 2] - zs) < pl["window_cm"])
                front = V[m][np.argmin(V[m][:, 1])]
                pt = np.array([xs, front[1] - pl["ahead_cm"], zs])
                loc = bone_space(Pb, pt)[0]
                socks["sockets"][name] = {"bone": sk["bone"], "location_cm": loc, "rotation_deg": rot, "component_cm": L.ue(pt),
                                          "forward_ue_bone": fx, "up_ue_bone": fz, "clip": sk["clip"], "key": sk["key"],
                                          "check": "A_CarPose: socket +X = component +Y (car forward), +Z = up, within 0.1 deg "
                                                   "(clipcheck_ue_car)", "placement": pl["note"]}
        elif sk["kind"] == "muzzle":
            s8 = rj.S8 / sk["jet"]["H_m"]
            fa, hd = sk["bone"], sk["hand"]
            e = np.array(R[fa].translation); h = np.array(R[hd].translation)
            d = (h - e) / np.linalg.norm(h - e)
            Vh = np.concatenate([rest_verts(o) for o in rig.parts[CFG["robot_stage"]] if rig.group_of[o.name] == hd])
            fist = float(((Vh - e) @ d).max())
            right = np.array([-1.0, 0.0, 0.0]); right -= d * (d @ right); right /= np.linalg.norm(right)
            pt = e + d * (fist + sk["jet"]["past_fist_cm"] * s8) + right * sk["jet"]["outside_cm"] * s8
            loc = bone_space(R[fa], pt)[0]
            X = np.array([d[0], -d[1], d[2]])
            rot = {"pitch": round(math.degrees(math.asin(max(-1, min(1, X[2])))), 3),
                   "yaw": round(math.degrees(math.atan2(X[1], X[0])), 3), "roll": 0.0}
            socks["sockets"][sk["name"]] = {"bone": fa, "location_cm": loc, "rotation_deg": rot,
                                            "firing_axis_ue_bone": [round(float(x), 4) for x in X],
                                            "fist_end_cm_from_elbow": round(fist, 2), "scale_vs_jet": round(s8, 5),
                                            "blaster_scale": round(s8, 5), "notes": sk["note"]}
    for k, v in WHEELS["wheels"].items():
        if "hub_bone_cm" in v:
            socks["sockets"][f"WheelHub_{k}"] = {"bone": v["bone"], "location_cm": v["hub_bone_cm"],
                                                 "rotation_deg": {"pitch": 0.0, "yaw": 0.0, "roll": 0.0},
                                                 "component_cm": v["hub_cm"], "debug": True}
    json.dump(socks, open(os.path.join(OUT, "sockets.json"), "w"), indent=1)
    REP["sockets"] = {k: (v["bone"], v["location_cm"]) for k, v in socks["sockets"].items()}


sockets_json()
tick("sockets")

# ------------------------------------------------------------------ material slots + lamp faces
SLOTMAP = MATC["slot_of_material"]
LAMP = CLS["lamp"]
LAMP_SLOT = MATC["lamp_slot"]
IMG_CACHE = {}


def srgb_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.max(rgb, -1); mn = np.min(rgb, -1); d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-12), 0.0)
    dd = np.maximum(d, 1e-12)
    rc, gc, bc = (mx - r) / dd, (mx - g) / dd, (mx - b) / dd
    h = np.where(r == mx, bc - gc, np.where(g == mx, 2.0 + rc - bc, 4.0 + gc - rc))
    h = np.where(d > 0, (h / 6.0) % 1.0, 0.0)
    return h, s, mx


def base_image(mat):
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.image.name.startswith("Color_"):
            return n.image
    return None


def pixels(im):
    if im.name not in IMG_CACHE:
        w, h = im.size
        px = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(px)
        IMG_CACHE[im.name] = px.reshape(h, w, 4)[..., :3]
    return IMG_CACHE[im.name]


def face_uv(o):
    me = o.data
    uv = me.uv_layers.active.data
    nl = len(me.loops)
    luv = np.empty(nl * 2, np.float32); uv.foreach_get("uv", luv); luv = luv.reshape(-1, 2)
    ls = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_start", ls)
    lt = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_total", lt)
    return luv, ls, lt


def sample_px(px, uv):
    h, w = px.shape[:2]
    x = np.clip((np.mod(uv[:, 0], 1.0) * w).astype(np.int64), 0, w - 1)
    y = np.clip((np.mod(uv[:, 1], 1.0) * h).astype(np.int64), 0, h - 1)
    return px[y, x]


CAR_POSE_V = {o.name: posed_verts(o, HOLD[0], HOLD[1]) for o in rig.parts[CFG["vehicle_stage"]]}
_cv = np.concatenate(list(CAR_POSE_V.values()))
CAR_YMIN, CAR_YMAX = float(_cv[:, 1].min()), float(_cv[:, 1].max())


def lamp_faces(o, s):
    """face indices of lamp faces (config lamp rule); robot: head groups only; vehicle: head groups or the car's rear."""
    if s not in LAMP["stages"] or not o.material_slots or not o.material_slots[0].material:
        return np.zeros(0, np.int64)
    im = base_image(o.material_slots[0].material)
    if im is None:
        return np.zeros(0, np.int64)
    px = pixels(im)
    luv, ls, lt = face_uv(o)
    nf = len(ls)
    hits = np.zeros(nf, np.int64); cnt = np.zeros(nf, np.int64)
    cen = np.zeros((nf, 2))
    for k in range(4):                                   # first 3 corners + centroid
        idx = ls + np.minimum(k, lt - 1)
        u = luv[idx]
        cen += u / 3.0 if k < 3 else 0.0
        if k < 3:
            _, ss, vv = srgb_hsv(sample_px(px, u))
            hits += (vv >= LAMP["v_min"]) & (ss <= LAMP["s_max"]); cnt += 1
    _, ss, vv = srgb_hsv(sample_px(px, cen))
    hits += (vv >= LAMP["v_min"]) & (ss <= LAMP["s_max"]); cnt += 1
    col = hits >= 3
    g = rig.group_of[o.name]
    if g in LAMP["head_groups"]:
        return np.where(col)[0]
    if s == CFG["vehicle_stage"]:
        V = CAR_POSE_V[o.name]
        me = o.data
        vi = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", vi)
        fy = np.array([V[vi[ls[f]:ls[f] + lt[f]], 1].mean() for f in range(nf)])
        rear = fy >= CAR_YMAX - LAMP["tail_rear_frac"] * (CAR_YMAX - CAR_YMIN)
        return np.where(col & rear)[0]
    return np.zeros(0, np.int64)


LAMP_MAT = bpy.data.materials.new(LAMP_SLOT)
LAMPS = {}
for s, col, sk in rj.STAGES:
    for o in rig.parts[s]:
        f = lamp_faces(o, s)
        if len(f):
            LAMPS[o.name] = f
REP["lamp_faces"] = {s: {o.name: int(len(LAMPS[o.name])) for o in rig.parts[s] if o.name in LAMPS} for s in rig.parts}
REP["lamp_parts"] = {o: {"stage": rig.stage_of[o], "group": rig.group_of[o],
                         "where_ue_cm": (L.ue(CAR_POSE_V[o].mean(0), 1) if o in CAR_POSE_V else L.ue(rest_verts(PART[o]).mean(0), 1)),
                         "pose": "A_CarPose" if o in CAR_POSE_V else "bind"} for o in LAMPS}
IMG_CACHE.clear()
tick("lamp faces")
for m, new in SLOTMAP.items():
    if m in bpy.data.materials and m != new:
        bpy.data.materials[m].name = new                  # in memory only (never saved)
MATS = {new: bpy.data.materials[new] for new in SLOTMAP.values() if new in bpy.data.materials}

# ------------------------------------------------------------------ meshes: rigid skin, one per stage
G = rj.G_REST
STAGE_OBJS = {}
for s, col, skname in rj.STAGES:
    objs = []
    for o in rig.parts[s]:
        me = o.data.copy(); me.name = "EXP_" + o.name
        Mv = G @ Matrix.Scale(rj.CM, 4) @ rig.M_rest[o.name]
        me.transform(Mv)
        if o.name in LAMPS:
            me.materials.append(LAMP_MAT)
            li = len(me.materials) - 1
            mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi)
            mi[LAMPS[o.name]] = li
            me.polygons.foreach_set("material_index", mi)
        ob = bpy.data.objects.new("EXP_" + o.name, me); EXP.objects.link(ob)
        vg = ob.vertex_groups.new(name=o.name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        objs.append(ob)
    act_obj = objs[0]
    for o in vl.objects:
        o.select_set(False)
    for ob in objs:
        ob.select_set(True)
    vl.objects.active = act_obj
    with bpy.context.temp_override(active_object=act_obj, object=act_obj, selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    act_obj.name = skname; act_obj.data.name = skname
    act_obj.parent = ao
    md = act_obj.modifiers.new("Armature", "ARMATURE"); md.object = ao
    STAGE_OBJS[s] = act_obj
    me = act_obj.data
    mi = np.empty(len(me.polygons), dtype=np.int32); me.polygons.foreach_get("material_index", mi)
    cnt = np.bincount(mi, minlength=len(me.materials))
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    me.calc_loop_triangles()
    REP.setdefault("meshes", {})[skname] = {
        "stage": s, "parts": len(rig.parts[s]), "verts": len(me.vertices), "tris": len(me.loop_triangles),
        "vertex_groups": len(act_obj.vertex_groups), "slots": [m.name if m else None for m in me.materials],
        "faces_per_slot": [int(c) for c in cnt], "bounds_cm": {"min": co.min(0).round(2).tolist(), "max": co.max(0).round(2).tolist()}}
REP["tris_per_stage"] = {REP["meshes"][m]["stage"]: REP["meshes"][m]["tris"] for m in REP["meshes"]}
REP["tris_total"] = sum(REP["tris_per_stage"].values())
tick("meshes")

# ------------------------------------------------------------------ character FBX (bind pose, no animation)
rj.set_scene_fps(120)
sc.frame_start, sc.frame_end = 0, 1
for o in vl.objects:
    o.select_set(False)
ao.select_set(True)
for ob in STAGE_OBJS.values():
    ob.select_set(True)
vl.objects.active = ao
fbx = os.path.join(OUT, "RJ_Character.fbx")
t = time.time()
res = bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, bake_anim=False, **rj.FBX_COMMON)
REP["fbx"] = {"path": fbx, "result": list(res), "seconds": round(time.time() - t, 2), "bytes": os.path.getsize(fbx)}
# facing: robot front (min y of the robot mesh at bind) must be Blender -Y; the car nose at its key = -Y (A_CarPose)
rv = np.concatenate([rest_verts(o) for o in rig.parts[CFG["robot_stage"]] if rig.group_of[o.name] in ("HEAD", "HOOD")])
REP["facing"] = {"robot_head_hood_mean_y_cm": round(float(rv[:, 1].mean()), 2),
                 "car_nose": "A_CarPose: front wheels at UE +Y (forward) = Blender -Y, see wheels.json hub_cm"}
tick("fbx")


# ------------------------------------------------------------------ textures + materials.json (5.3 surface classes)
def raster(tris, W, H):
    """boolean (H, W) coverage of UV triangles (n,3,2) in [0,1) (mod 1), pixel centres; Blender pixel rows start at the
    bottom (v = 0)."""
    m = np.zeros((H, W), bool)
    T = np.mod(tris, 1.0) * np.array([W, H])
    for t in T:
        x0, y0 = np.floor(t.min(0) - 0.5).astype(int); x1, y1 = np.ceil(t.max(0) + 0.5).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = t
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        l3 = 1 - l1 - l2
        e = -1e-6
        m[y0:y1 + 1, x0:x1 + 1] |= (l1 >= e) & (l2 >= e) & (l3 >= e)
    return m


def face_tris_uv(o, faces=None):
    me = o.data
    me.calc_loop_triangles()
    uv = me.uv_layers.active.data
    luv = np.empty(len(me.loops) * 2, np.float32); uv.foreach_get("uv", luv); luv = luv.reshape(-1, 2)
    lt = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("loops", lt); lt = lt.reshape(-1, 3)
    pi = np.empty(len(me.loop_triangles), np.int64); me.loop_triangles.foreach_get("polygon_index", pi)
    vt = np.empty(len(me.loop_triangles) * 3, np.int64); me.loop_triangles.foreach_get("vertices", vt); vt = vt.reshape(-1, 3)
    return luv[lt], pi, vt


def stage_masks(s, im, Wm, Hm):
    """wheel tyre / rim and greenhouse (ROOF) coverage for stage s on the (Hm, Wm) mask grid."""
    tyre = np.zeros((Hm, Wm), bool); rim = np.zeros((Hm, Wm), bool); roof = np.zeros((Hm, Wm), bool)
    for w in WSK["wheels"]:
        fit = WFITS.get((s, w["group"]))
        if not fit:
            continue
        hub, axle, fw, cl = fit
        for p in cl["members"]:
            o = PART[p]
            if not o.material_slots or base_image(o.material_slots[0].material) is not im:
                continue
            tuv, pi, vt = face_tris_uv(o)
            V = rest_verts(o)
            _, r = cyl_coords(V, hub, axle)
            is_t = (r[vt] > CLS["tyre"]["r_frac"] * fw["radius"]).all(1)
            if is_t.any():
                tyre |= raster(tuv[is_t], Wm, Hm)
            if (~is_t).any():
                rim |= raster(tuv[~is_t], Wm, Hm)
    for o in rig.parts[s]:
        if rig.group_of[o.name] == "ROOF" and o.material_slots and base_image(o.material_slots[0].material) is im:
            tuv, pi, vt = face_tris_uv(o)
            roof |= raster(tuv, Wm, Hm)
    return tyre, rim & ~tyre, roof


def orm_image(mat):
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.image.name.startswith("ORM_"):
            return n.image
    return None


def normal_image(mat):
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.image.name.startswith("NormalGL_"):
            return n.image
    return None


def save_source(im, base):
    """write the image's own bytes (packed in the master: Tripo's JPEG / PNG), extension from the magic number, no
    re-encoding; returns the path"""
    if im.packed_file:
        data = bytes(im.packed_file.data)
    else:
        data = open(bpy.path.abspath(im.filepath, library=im.library), "rb").read()
    ext = ".jpg" if data[:3] == b"\xff\xd8\xff" else (".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".bin")
    path = base + ext
    with open(path, "wb") as fh:
        fh.write(data)
    return path


mats_json = {"normal_convention": "OpenGL (+Y green) as authored by Tripo (NormalGL); UE expects DirectX: flip green at import",
             "mask": "R roughness, G metallic, B coat weight (linear, 8-bit PNG), from the SPEC_LAMBO 5.3 surface classes; "
                     "texels no class claims keep the Tripo ORM roughness / metallic with coat 0",
             "classes": CLS, "slots": {}}
PAINT_HUE = None
if "--notex" not in ARGV:
    # the paint hue: median hue of the vehicle stage's saturated texels (the master stage of 5.3)
    pxv = pixels(base_image(MATS[f"MS_Car{CLS['paint']['hue_stage']}"]))
    hh, ss, vv = srgb_hsv(pxv[::8, ::8].reshape(-1, 3))
    sat = (ss > 0.5) & (vv > 0.3)
    PAINT_HUE = float(np.median(hh[sat]))
    mats_json["paint_hue"] = round(PAINT_HUE, 4)
    for s, col, skname in rj.STAGES:
        slot = f"MS_Car{s}"
        m = MATS[slot]
        base, orm, nrm = base_image(m), orm_image(m), normal_image(m)
        entry = {"mesh": skname, "stage": s}
        for kind, im in (("basecolor", base), ("normal", nrm)):
            dst = save_source(im, os.path.join(TEX, f"T_{slot}_{kind}"))
            entry[kind] = {"file": os.path.basename(dst), "size": list(im.size), "colorspace": im.colorspace_settings.name,
                           "sha256": L.sha256(dst)}
        # mask (5.3 classes) at max_mask resolution
        px = pixels(base)
        w, h = base.size
        f = max(1, w // MATC["max_mask"])
        Wm, Hm = w // f, h // f
        pxd = px.reshape(Hm, f, Wm, f, 3).mean((1, 3)) if f > 1 else px
        H_, S_, V_ = srgb_hsv(pxd)
        po = np.empty(w * h * 4, np.float32); orm.pixels.foreach_get(po)
        po = po.reshape(h, w, 4)[..., :3]
        po = po.reshape(Hm, f, Wm, f, 3).mean((1, 3)) if f > 1 else po
        R_ = po[..., 1].copy(); G_ = po[..., 2].copy(); B_ = np.zeros_like(R_)
        cls = np.zeros((Hm, Wm), np.int8)                 # 0 orm, 1 paint, 2 glass, 3 graphite, 4 rim, 5 tyre
        CP = CLS["paint"]
        band = np.abs(((H_ - PAINT_HUE + 0.5) % 1.0) - 0.5) <= CP["hue_halfwidth"]
        sat_ref = S_[band & (S_ >= CP.get("ref_s_min", 0.0)) & (V_ >= CP.get("ref_v_min", 0.0))]
        sat_min = float(np.percentile(sat_ref, CP["sat_pct"])) if sat_ref.size else 1.0
        paint = band & (S_ >= sat_min) & (V_ >= CP.get("v_min", 0.0))
        graph = (S_ <= CLS["graphite"]["s_max"]) & (V_ >= CLS["graphite"]["v_min"]) & (V_ <= CLS["graphite"]["v_max"])
        tyre, rim, roof = stage_masks(s, base, Wm, Hm)
        glass = roof & (V_ <= CLS["glass"]["v_max"]) & (S_ <= CLS["glass"]["s_max"])
        rimc = rim & (V_ < CLS["rim"]["v_max"])
        for cid, msk, key in ((3, graph, "graphite"), (1, paint, "paint"), (2, glass, "glass"), (4, rimc, "rim"), (5, tyre, "tyre")):
            cls[msk] = cid
            R_[msk], G_[msk], B_[msk] = CLS[key]["mask"]
        mask = np.stack([R_, G_, B_, np.ones_like(R_)], -1).astype(np.float32)
        mi = bpy.data.images.new(f"T_{slot}_mask", Wm, Hm, alpha=False, float_buffer=False)
        mi.colorspace_settings.name = "Non-Color"
        mi.pixels.foreach_set(mask.ravel())
        mp = os.path.join(TEX, f"T_{slot}_mask.png")
        mi.filepath_raw = mp; mi.file_format = "PNG"; mi.save()
        bpy.data.images.remove(mi)
        names = ["orm", "paint", "glass", "graphite", "rim", "tyre"]
        entry["mask"] = {"file": os.path.basename(mp), "size": [Wm, Hm], "colorspace": "Non-Color",
                         "class_pct": {names[c]: round(float((cls == c).mean() * 100), 2) for c in range(6)},
                         "paint_sat_min": round(sat_min, 4), "mean_rgb": [round(float(x), 4) for x in mask[..., :3].reshape(-1, 3).mean(0)]}
        mats_json["slots"][slot] = entry
        IMG_CACHE.pop(base.name, None)
        tick(f"tex {slot}")
    for gname in [n for n in SLOTMAP.values() if n.startswith("M_Graphite_Mech")]:
        m = MATS[gname]
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        s = gname.rsplit("_", 1)[1]
        mats_json["slots"][gname] = {
            "mesh": CFG["stage_mesh"][s], "stage": s, "second_section_of": f"MS_Car{s}",
            "basecolor_linear": [round(float(x), 4) for x in bsdf.inputs["Base Color"].default_value[:3]],
            "master_roughness": round(float(bsdf.inputs["Roughness"].default_value), 4),
            "master_metallic": round(float(bsdf.inputs["Metallic"].default_value), 4),
            "mask_constant": CLS["graphite"]["mask"], "normal": {"file": mats_json["slots"][f"MS_Car{s}"]["normal"]["file"], "shared_with": f"MS_Car{s}"},
            "ue": "MI_Graphite (lambo_p10 round-7 item 5): constant colour, the stage's own normal atlas"}
    mats_json["slots"][LAMP_SLOT] = {"meshes": sorted({CFG["stage_mesh"][rig.stage_of[p]] for p in LAMPS}),
                                     "faces": {CFG["stage_mesh"][s]: int(sum(len(LAMPS[o.name]) for o in rig.parts[s] if o.name in LAMPS))
                                               for s in rig.parts},
                                     "ue": "M_CarLamp: emissive through a dynamic instance (SPEC 5.3); keeps the stage's UVs, "
                                           "so it may sample T_MS_Car<id>_basecolor", "mask_constant": CLS["lamp"]["mask"]}
    json.dump(mats_json, open(os.path.join(OUT, "materials.json"), "w"), indent=1)
REP["total_s"] = round(time.time() - T0, 1)
json.dump(REP, open(os.path.join(DIRS["verify"], "character_report.json"), "w"), indent=1, default=str)
print("CHARACTER_DONE", json.dumps(REP["fbx"]), REP["bones"], REP["tris_per_stage"])
