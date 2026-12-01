"""export_character.py -> SourceArt/character/RJ_Character.fbx (+ textures/, materials.json, burner_sockets.json,
character_report.json). Headless on the frozen master (read only, never saved):
  memgate.py run --need 6 -- Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend \
      --python Tools/blender/char/export_character.py [-- --notex]
Skeleton = rj_skeleton (691 bones). 5 skinned stage meshes (rigid, one bone per part) at the bind pose, NoseBend shape key
(-40 deg, value = angle / -40) on SK_Robot43, material slots MS_Robot_0..7, MS_S41, MS_S42, MS_S34, MS_Jet32.
Textures: per slot basecolor + normal (copied as is) + packed mask PNG (R roughness, G metallic, B coat weight) computed per
texel from the basecolor exactly as ultra_shading's HSV node math does (on linear colour), without its object-space noise.

CONFIGURABLE COPY: every character constant comes from char_config ($RJ_CHAR_CONFIG, default configs/jet.json): output
folder, stage meshes and slot naming, the optional nose morph (object, modifier, full angle, frame), the mask HSV rules and
"skin" slots, and the sockets list (kind "burner" = the jet's FX_burner_* sockets, kind "wheels" = wheels.json for a car).

PROXY CAR COPY (RobotJetWorld/Tools/blender/car/proxy_car, lambo_proxy_car, 2026-11-28): copied from
MiamiBlueTransformer/07_chain/export_tools; the ONLY change is the new socket kind "wheels_v2" (wheel_sockets_v2 + _qrot):
the proof schema of 07_chain/proofs/wheels (axle = car's left, spin_sign_ue, steer_axis, contact) + stage_hubs with the PART
bones (checker_v22 problem 2; keys part_hub_cm / part_axle per SPEC_LAMBO 2.7 since the fix round, stage_hubs only per
wheel) + a per-socket root rule ("ground" for A_CarPose: verify_export_config problem 2 = E2), and
proxy_sockets.json (CarGun_L/_R on HOOD, WheelHub_* debug sockets). Every other line is the proven exporter unchanged."""
import bpy, json, math, os, sys, time, shutil
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rj_skeleton as rj
import char_config
import wheel_fit

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CFG = rj.CFG
DIRS = char_config.out_dirs(CFG)
OUT = DIRS["out"]
TEX = DIRS["tex"]
NOSE = CFG.get("nose")
MATC = CFG["materials"]
T0 = time.time()
REP = {"rj_skeleton": rj.VERSION}


def tick(n):
    REP.setdefault("timing_s", {})[n] = round(time.time() - T0, 2)
    print(f"[{time.time() - T0:7.1f}s] {n}", flush=True)


sc = bpy.context.scene
vl = bpy.context.view_layer
rig = rj.load()
ao, R = rj.build_armature(rig)
EXP = ao.users_collection[0]
REP["bones"] = len(ao.data.bones)
REP["rest_roundoff_cm"] = rig.rest_roundoff
tick("armature")

# ------------------------------------------------------------------ NoseBend shape (-40 deg, base pose of frame 300)
BENT = None
if NOSE:
    r001 = rig.nose_obj
    nb = rig.nose_md
    afc = [fc for fc in rj._fcs(r001) if NOSE["modifier"] in fc.data_path]
    for fc in afc:
        fc.mute = True
    nb.angle = math.radians(NOSE["full_deg"])
    sc.frame_set(NOSE["shape_frame"])
    dg = bpy.context.evaluated_depsgraph_get()
    ev = r001.evaluated_get(dg); me = ev.to_mesh()
    BENT = [v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    for fc in afc:
        fc.mute = False
    nb.angle = 0.0
    tick("nosebend shape")

# ------------------------------------------------------------------ material slot names
SLOT = {}
SLOTCFG = {st["id"]: st["slots"] for st in CFG["stages"]}
for s, col, sk in rj.STAGES:
    for o in rig.parts[s]:
        for sl in o.material_slots:
            m = sl.material
            if not m or m.name in SLOT:
                continue
            sc_ = SLOTCFG[s]
            if sc_["mode"] == "tripo_part":            # one slot per Tripo material part: <prefix><K>
                k = int(m.name.split("tripo_part_")[1].split("_")[0])
                SLOT[m.name] = f"{sc_['prefix']}{k}"
            else:                                      # "single": every material of the stage -> one slot name
                SLOT[m.name] = sc_["name"]
REP["slot_from_material"] = dict(SLOT)
MATS = {SLOT[n]: bpy.data.materials[n] for n in SLOT}
for n, new in SLOT.items():
    bpy.data.materials[n].name = new                   # in memory only (the master is never saved)

# ------------------------------------------------------------------ meshes: rigid skin, one per stage
G = rj.G_REST
STAGE_OBJS = {}
for s, col, skname in rj.STAGES:
    objs = []
    for o in rig.parts[s]:
        me = o.data.copy(); me.name = "EXP_" + o.name
        Mv = G @ Matrix.Scale(rj.CM, 4) @ rig.M_rest[o.name]
        me.transform(Mv)
        ob = bpy.data.objects.new("EXP_" + o.name, me); EXP.objects.link(ob)
        vg = ob.vertex_groups.new(name=o.name)
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        if NOSE and o.name == NOSE["object"]:
            ob.shape_key_add(name="Basis", from_mix=False)
            skk = ob.shape_key_add(name=NOSE["morph"], from_mix=False)
            for j, p in enumerate(BENT):
                skk.data[j].co = Mv @ p
        objs.append(ob)
    act_obj = next((ob for ob in objs if ob.data.shape_keys), objs[0])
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
    REP.setdefault("meshes", {})[skname] = {
        "parts": len(rig.parts[s]), "verts": len(me.vertices), "tris": int(sum(len(p.vertices) - 2 for p in me.polygons)),
        "vertex_groups": len(act_obj.vertex_groups), "slots": [m.name if m else None for m in me.materials],
        "faces_per_slot": [int(c) for c in cnt],
        "shape_keys": [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else [],
        "custom_normals": me.has_custom_normals,
        "bounds_cm": {"min": co.min(0).round(2).tolist(), "max": co.max(0).round(2).tolist()}}
tick("meshes")

# ------------------------------------------------------------------ export the character FBX (bind pose, no animation)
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
res = bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, bake_anim=False,
                               **rj.FBX_COMMON)
REP["fbx"] = {"path": fbx, "result": list(res), "seconds": round(time.time() - t, 2), "bytes": os.path.getsize(fbx)}
tick("fbx")

# ------------------------------------------------------------------ sockets (config list; jet: burner sockets at frame 300)
def _unexclude_for(obj, lc=None):
    lc = lc or vl.layer_collection
    for ch in lc.children:
        if obj.name in ch.collection.all_objects:
            ch.exclude = False
            _unexclude_for(obj, ch)


def _pose_at(frame):
    """Sample one frame; carrier = the air rule (centroid - body rest), as the held vehicle pose clip uses."""
    times = [float(frame)]
    S = rj.sample(rig, times)
    cen = rj.visible_centroid(rig, S)
    car = np.array([[cen[0][0], cen[0][1], cen[0][2] - rj.BODY_REST_Z_CM / rj.CM]])
    P = rj.pose_matrices(rig, S, car, R)
    return S, cen, car, P


def burner_sockets(sk):
    """kind "burner" (the jet): sockets from the FX_burner_<side>_root empties, on the nearest vehicle-stage part bone."""
    frame = sk["frame"]
    S, cen, car, P = _pose_at(frame)
    sockets = {"frame": frame, "space": "UE bone space of the named part bone (Blender bone space with Y negated), cm; "
                                        "rotation = UE FRotator (pitch, yaw, roll) deg of the socket, socket +X along the exhaust",
               "sockets": {}}
    jet = rig.parts[sk["stage"]]
    for side in sk["sides"]:
        _unexclude_for(bpy.data.objects[sk["root"].format(side=side)])
    sc.frame_set(frame)
    for side in sk["sides"]:
        root = bpy.data.objects[sk["root"].format(side=side)]
        Bw = rj.to_cm(rj.rigid(root.matrix_world)[0])
        Barm = Matrix.Translation(-Vector(car[0]) * rj.CM) @ Bw            # armature (root) space
        c = Bw.translation
        best = None
        for o in jet:
            co = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]) * rj.CM
            d = float(np.linalg.norm(co - np.array(c), axis=1).min())
            if best is None or d < best[0]:
                best = (d, o)
        d, o = best
        L = P[o.name][0].inverted() @ Barm
        ax = (L.to_3x3() @ Vector((0, 0, 1))).normalized()                # exhaust = burner root local +Z (Blender bone space)
        ue_loc = [round(L.translation.x, 3), round(-L.translation.y, 3), round(L.translation.z, 3)]
        ue_ax = Vector((ax.x, -ax.y, ax.z))
        pitch = math.degrees(math.asin(max(-1, min(1, ue_ax.z))))
        yaw = math.degrees(math.atan2(ue_ax.y, ue_ax.x))
        disc = bpy.data.objects.get(sk["disc"].format(side=side)) if sk.get("disc") else None
        Rn = disc.dimensions[0] / 2.0 / 0.5 if disc else None
        sockets["sockets"][sk["name"].format(side=side)] = {
            "bone": o.name, "group": rig.group_of[o.name], "dist_to_part_cm": round(d, 2), "location_cm": ue_loc,
            "rotation_deg": {"pitch": round(pitch, 3), "yaw": round(yaw, 3), "roll": 0.0},
            "exhaust_axis_ue_bone": [round(x, 4) for x in ue_ax], "nozzle_radius_m": round(Rn, 4) if Rn else None,
            "body_frame_cm_blender": [round(x, 2) for x in (P["body"][0].inverted() @ Barm).translation]}
    json.dump(sockets, open(os.path.join(OUT, sk["file"]), "w"), indent=1)
    REP["burner_sockets"] = {k: (v["bone"], v["location_cm"]) for k, v in sockets["sockets"].items()}


def wheel_sockets(sk):
    """kind "wheels" (a car): one entry per wheel group, measured at sk["frame"] on the parts of stage sk["stage"] that belong
    to the group. wheel_fit.fit_wheel: axle = least-variance direction refined on the tread cylinder (sign: pointing
    outward, away from x = 0), hub = the box centre, radius = the largest distance from the axle line, width = extent along
    the axle, contact = the lowest point of the tyre circle (hub + radius * (-Z made perpendicular to the axle)).
    Spaces: "bone" = UE bone space of the wheel GROUP bone (Blender bone space with Y negated; the runtime spins this bone
    about axle_ue_bone through hub_ue_bone_cm), "component" = UE component space relative to root (Blender x, -y, z) in the
    measured pose. steer = yaw about the up axis through the hub (front wheels)."""
    frame = sk["frame"]
    S, cen, car, P = _pose_at(frame)
    C = np.asarray(car[0]) * rj.CM
    out = {"frame": frame, "stage": sk["stage"],
           "space": "bone = UE bone space of the wheel group bone (Blender bone space, Y negated), cm; component = UE "
                    "component space relative to root (Blender x, -y, z), cm, in the measured pose",
           "spin": "angle += v * dt / radius about axle (right-hand rule, + = rolling forward is decided at runtime)",
           "wheels": {}}
    ue = lambda v: [round(float(v[0]), 3), round(float(-v[1]), 3), round(float(v[2]), 3)]
    for w in sk["wheels"]:
        g = w["group"]
        parts = [o for o in rig.parts[sk["stage"]] if rig.group_of[o.name] == g]
        if not parts:
            out["wheels"][w["name"]] = {"group": g, "error": f"no parts of stage {sk['stage']} in group {g}"}
            continue
        V = []
        for o in parts:
            M = S["Mp"][o.name][0]
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            V.append((co @ M[:3, :3].T + M[:3, 3]) * rj.CM - C)
        V = np.concatenate(V)
        fw = wheel_fit.fit_wheel(V)                    # PCA + tread-cylinder refinement (wheel_fit.py, self-tested)
        hub, axle, radius, width, contact, ev_ = fw["hub"], fw["axle"], fw["radius"], fw["width"], fw["contact"], fw["variance"]
        Gb = P[g][0].inverted()                            # armature (root) space -> group bone space
        hub_b = Gb @ Vector(hub.tolist()); ax_b = (Gb.to_3x3() @ Vector(axle.tolist())).normalized()
        out["wheels"][w["name"]] = {
            "group": g, "steer": bool(w.get("steer", False)), "parts": [o.name for o in parts],
            "radius_cm": round(radius, 3), "width_cm": round(width, 3),
            "pca_variance_cm2": [round(float(x), 2) for x in sorted(ev_)],
            "hub_ue_bone_cm": ue(hub_b), "axle_ue_bone": [round(float(ax_b.x), 5), round(float(-ax_b.y), 5), round(float(ax_b.z), 5)],
            "hub_component_cm": ue(hub), "axle_component": [round(float(axle[0]), 5), round(float(-axle[1]), 5), round(float(axle[2]), 5)],
            "contact_component_cm": ue(contact) if contact is not None else None}
    json.dump(out, open(os.path.join(OUT, sk["file"]), "w"), indent=1)
    REP.setdefault("wheels", {})[sk["file"]] = {k: (v.get("radius_cm"), v.get("hub_component_cm")) for k, v in out["wheels"].items()}


def _qrot(v, k, th):
    """Rodrigues = what UE's FQuat(Axis, Angle).RotateVector computes (right-hand rule)."""
    v, k = np.asarray(v, float), np.asarray(k, float)
    return v * math.cos(th) + np.cross(k, v) * math.sin(th) + k * (k @ v) * (1 - math.cos(th))


def _gun_rotator(Pb):
    """FIX ROUND 2 (proxy_car_review_recheck.json minor 2): the CarGun socket rotation from the bone's pose AT THE HOLD (HOOD
    turns at the hold, so a fixed yaw 90 is wrong). Pb = the bone's armature-space pose (Blender). Socket +X = car forward
    (Blender armature -Y = UE component +Y), socket +Z = up. Bone-space Blender vectors -> UE bone space (Y negated) ->
    FRotator: pitch = asin(X.z), yaw = atan2(X.y, X.x), roll from the up vector with UE's FRotationMatrix
    (Z(roll) = cos(roll) Z0 + sin(roll) Y0, Z0 / Y0 = the Z / Y axes at roll 0)."""
    Rt = Pb.to_3x3().normalized().transposed()
    f = Rt @ Vector((0.0, -1.0, 0.0)); u = Rt @ Vector((0.0, 0.0, 1.0))
    X = np.array([f.x, -f.y, f.z]); Z = np.array([u.x, -u.y, u.z])
    X /= np.linalg.norm(X); Z -= X * (X @ Z); Z /= np.linalg.norm(Z)
    p = math.asin(max(-1.0, min(1.0, float(X[2])))); y = math.atan2(float(X[1]), float(X[0]))
    Y0 = np.array([-math.sin(y), math.cos(y), 0.0])
    Z0 = np.array([-math.sin(p) * math.cos(y), -math.sin(p) * math.sin(y), math.cos(p)])
    r = math.atan2(float(Z @ Y0), float(Z @ Z0))
    rot = {"pitch": round(math.degrees(p), 4), "yaw": round(math.degrees(y), 4), "roll": round(math.degrees(r), 4)}
    return rot, [round(float(x), 6) for x in X], [round(float(x), 6) for x in Z]


def wheel_sockets_v2(sk):
    """kind "wheels_v2" (PROXY CAR, SPEC_LAMBO 2.7 schema of 07_chain/proofs/wheels): measured on the parts of stage sk["stage"]
    at sk["frame"] with the ROOT RULE of the hold clip (sk["root"] "ground": root z = sk["ground"] under the visible centroid
    = A_CarPose's carrier; E2 fix; "air" = the old centroid - body rest rule). Axle sign: the car's LEFT (+X) on all four.
    RUNTIME fields in UE bone space of the wheel GROUP bone (posed at the hold): hub_bone_cm, axle_bone, steer_axis_bone;
    stage_hubs = {stage: hub_bone_cm, axle_bone, parts {part bone: part_hub_cm, part_axle}} (SPEC_LAMBO 2.7 / 3.1 names; the
    runtime spins the PART bones
    about their own hub); CHECK-ONLY fields in UE component space: hub_cm, contact_cm, axle_ue, steer_axis_ue.
    Also writes sk["sockets_file"]: CarGun_L/_R (rig json "sockets", +X = forward) + WheelHub_<group> debug sockets."""
    frame = sk["frame"]
    S = rj.sample(rig, [float(frame)])
    cen = rj.visible_centroid(rig, S)
    if sk.get("root", "air") == "ground":
        car = np.array([[cen[0][0], cen[0][1], float(sk.get("ground", 0.0))]])
    else:
        car = np.array([[cen[0][0], cen[0][1], cen[0][2] - rj.BODY_REST_Z_CM / rj.CM]])
    P = rj.pose_matrices(rig, S, car, R)
    C = np.asarray(car[0]) * rj.CM
    ue = lambda v: [round(float(v[0]), 4), round(float(-v[1]), 4), round(float(v[2]), 4)]
    uev = lambda v: [round(float(v[0]), 6), round(float(-v[1]), 6), round(float(v[2]), 6)]
    sgn = int(sk.get("spin_sign_ue", -1))
    out = {"version": 2, "source": os.path.basename(rj.MASTER), "tag": CFG["name"], "frame": frame, "stage": sk["stage"],
           "root_rule": f"{sk.get('root', 'air')}: root under the visible centroid, z = "
                        + ("the ground (A_CarPose is a GROUND hold)" if sk.get("root") == "ground" else "centroid - body rest"),
           "space": "hub_cm / contact_cm / axle_ue / steer_axis_ue: UE component space relative to root (Blender x, -y, z), cm, "
                    "in the hold pose (CHECK-ONLY); *_bone: UE bone space of the wheel group bone (Blender bone space, Y negated), "
                    "posed at the hold (RUNTIME); stage_hubs.<stage>.parts.<part>: UE bone space of that part bone (RUNTIME)",
           "spin": "per frame: angle_rad += spin_sign_ue * (forward speed cm/s * dt) / radius_cm; group bone delta = "
                   "T(hub_bone_cm) Qsteer(steer_axis_bone, steer) T(-hub_bone_cm); part bone delta = T(part_hub_cm) "
                   "Qspin(part_axle, angle) T(-part_hub_cm) from stage_hubs (SPEC_LAMBO 2.7, 3.1)",
           "axle_convention": "axle points to the car's LEFT on all four wheels (one sign for all)",
           "steer_sign": "UE: Qsteer(steer_axis_bone, +a) turns the FRONT of the wheel toward the car's RIGHT (component -X); "
                         "steer toward the car's LEFT is a NEGATIVE angle (steer_axis_bone maps to UE component +Z, up; "
                         "FQuat right-hand math on UE's left-handed axes). Blender check keys (+ = left) enter UE negated.",
           "k_spokes_note": sk.get("k_note", "painted spoke mark: one per wheel (the 32-gon disc has no geometric spokes)"),
           "wheels": {}}
    for w in sk["wheels"]:
        g = w["group"]
        parts = [o for o in rig.parts[sk["stage"]] if rig.group_of[o.name] == g]
        V = []
        for o in parts:
            M = S["Mp"][o.name][0]
            co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            V.append((co @ M[:3, :3].T + M[:3, 3]) * rj.CM - C)
        V = np.concatenate(V)
        fw = wheel_fit.fit_wheel(V)
        hub, axle, radius, width, contact = fw["hub"], fw["axle"], fw["radius"], fw["width"], fw["contact"]
        if axle[0] < 0:
            axle = -axle
        up = np.array([0.0, 0.0, 1.0]) - axle * axle[2]; up /= np.linalg.norm(up)
        Gb = P[g][0].inverted()
        hub_b = Gb @ Vector(hub.tolist()); ax_b = (Gb.to_3x3() @ Vector(axle.tolist())).normalized()
        up_b = (Gb.to_3x3() @ Vector(up.tolist())).normalized()
        # sign check (UE numbers): a forward roll moves the contact point toward UE -Y (backward)
        hu, cu, au = np.array(ue(hub)), np.array(ue(contact)), np.array(uev(axle))
        moved = _qrot(cu - hu, au, sgn * 0.01) - (cu - hu)
        pinfo = {}
        for o in parts:
            Pp = P[o.name][0].inverted()
            hp = Pp @ Vector(hub.tolist()); ap = (Pp.to_3x3() @ Vector(axle.tolist())).normalized()
            pinfo[o.name] = {"part_hub_cm": ue(hp), "part_axle": uev(ap),
                             "part_axle_vs_axle_bone_deg": round(math.degrees(ap.angle(ax_b)), 4)}   # != 0: own part frame
        out["wheels"][w["name"]] = {
            "bone": g, "group": g, "steer": bool(w.get("steer", False)), "parts": [o.name for o in parts],
            "steer_sign_ue": "+a = front of the wheel toward the car's right; left = negative",
            "hub_bone_cm": ue(hub_b), "axle_bone": uev(ax_b), "steer_axis_bone": uev(up_b),
            "radius_cm": round(radius, 4), "width_cm": round(width, 4), "spin_sign_ue": sgn,
            "k_spokes": sk.get("k_spokes"), "rim_symmetry": sk.get("k_spokes"), "k_spokes_scope": "proxy only, never copied to DA_Car",
            "stage_hubs": {sk["stage"]: {"hub_bone_cm": ue(hub_b), "axle_bone": uev(ax_b), "parts": pinfo}},
            "hub_cm": ue(hub), "contact_cm": ue(contact), "axle_ue": uev(axle), "steer_axis_ue": uev(up),
            "hub_cm_blender": [round(float(x), 4) for x in hub], "axle_blender": [round(float(x), 6) for x in axle],
            "pca_variance_cm2": [round(float(x), 2) for x in sorted(fw["variance"])],
            "sign_check": "ok" if moved[1] < 0 else "FAIL"}
    W_ = out["wheels"]
    out["wheelbase_cm"] = round(W_["FWHEEL_L"]["hub_cm"][1] - W_["RWHEEL_L"]["hub_cm"][1], 3)
    out["track_front_cm"] = round(W_["FWHEEL_L"]["hub_cm"][0] - W_["FWHEEL_R"]["hub_cm"][0], 3)
    out["track_rear_cm"] = round(W_["RWHEEL_L"]["hub_cm"][0] - W_["RWHEEL_R"]["hub_cm"][0], 3)
    json.dump(out, open(os.path.join(OUT, sk["file"]), "w"), indent=1)
    # sockets (burner_sockets.json format): CarGun_L/_R on HOOD (+X = car forward AT THE HOLD: _gun_rotator), WheelHub_<group>
    socks = {"space": "UE bone space of the named bone (Blender bone space with Y negated), cm; rotation = UE FRotator "
                      "(pitch, yaw, roll) deg; CarGun +X = the firing direction (car forward in A_CarPose, from the HOOD pose at the "
                      "hold), +Z = up; WheelHub_* = debug sockets at "
                      "each hub (check: component location in A_CarPose = wheels hub_cm within 1 mm)",
             "frame": frame, "sockets": {}}
    rj_json = json.load(open(rj.RIG_JSON))
    Wm = rig.W.matrix_world
    for name, s_ in rj_json.get("sockets", {}).items():
        pw = Vector(np.array(Wm @ Vector(s_["point"])) .tolist())
        parm = Vector((np.array(pw) * rj.CM - C).tolist())
        L = P[s_["bone"]][0].inverted() @ parm
        rot, fwd_ue, up_ue = _gun_rotator(P[s_["bone"]][0])
        socks["sockets"][name] = {"bone": s_["bone"], "location_cm": ue(L), "rotation_deg": rot,
                                  "component_cm": ue(parm), "forward_ue_bone": fwd_ue, "up_ue_bone": up_ue,
                                  "check": "A_CarPose: socket +X = UE component +Y (car forward), socket +Z = component +Z "
                                           "(up), each within 0.1 deg (clipcheck_ue_car)"}
    for k, v in W_.items():
        socks["sockets"][f"WheelHub_{k}"] = {"bone": v["bone"], "location_cm": v["hub_bone_cm"],
                                             "rotation_deg": {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}, "component_cm": v["hub_cm"]}
    json.dump(socks, open(os.path.join(OUT, sk["sockets_file"]), "w"), indent=1)
    REP.setdefault("wheels", {})[sk["file"]] = {k: (v["radius_cm"], v["hub_cm"], v["contact_cm"], v["sign_check"]) for k, v in W_.items()}


SOCKET_KINDS = {"burner": burner_sockets, "wheels": wheel_sockets, "wheels_v2": wheel_sockets_v2}
for sk in CFG.get("sockets", []):
    SOCKET_KINDS[sk["kind"]](sk)
tick("sockets")

# ------------------------------------------------------------------ textures + materials.json
def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def rgb_to_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.max(rgb, -1); mn = np.min(rgb, -1); d = mx - mn
    v = mx
    s = np.where(mx > 0, d / np.maximum(mx, 1e-12), 0.0)
    h = np.zeros_like(mx)
    dd = np.maximum(d, 1e-12)
    rc, gc, bc = (mx - r) / dd, (mx - g) / dd, (mx - b) / dd
    h = np.where(r == mx, bc - gc, np.where(g == mx, 2.0 + rc - bc, 4.0 + gc - rc))
    h = np.where(d > 0, (h / 6.0) % 1.0, 0.0)
    return h, s, v


def mr(x, a, b, c, d):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return c + (d - c) * t


MK = MATC["mask"]                                    # the film's HSV rules (jet values in configs/jet.json)


def mask_from_basecolor(px_srgb, jetskin):
    """metal = low saturation, mid value; accent ("orange" on the jet = the glossy canopy) = a hue band with saturation."""
    lin = srgb_to_lin(px_srgb)
    H, Sat, V = rgb_to_hsv(lin)
    metal = (mr(Sat, MK["metal_sat"][0], MK["metal_sat"][1], 1.0, 0.0) * mr(V, MK["metal_v_lo"][0], MK["metal_v_lo"][1], 0.0, 1.0)
             * mr(V, MK["metal_v_hi"][0], MK["metal_v_hi"][1], 1.0, 0.0) * MK["metal_weight"])
    orange = (mr(H, MK["accent_hue_in"][0], MK["accent_hue_in"][1], 0.0, 1.0) * mr(H, MK["accent_hue_out"][0], MK["accent_hue_out"][1], 1.0, 0.0)
              * mr(Sat, MK["accent_sat"][0], MK["accent_sat"][1], 0.0, 1.0))
    paint = MK["skin_paint_rough"] if jetskin else MK["paint_rough"]
    rough = paint + (MK["metal_rough"] - paint) * metal
    rough = rough + (MK["accent_rough"] - rough) * orange
    coat_a = MK["skin_coat"] if jetskin else MK["coat"]
    coat = (coat_a + (1.0 - coat_a) * orange) * (1.0 - metal)
    return rough, metal, coat, orange


MAX_MASK = MATC["max_mask"]
mats_json = {"normal_convention": "OpenGL (+Y green) as authored; UE expects DirectX: flip green (verify on one stage under raking light)",
             "mask": "R roughness, G metallic, B coat weight (linear, 8-bit PNG); object-space roughness noise of ultra_shading NOT baked",
             "constants": dict(MATC["constants"]),
             "slots": {}}
if "--notex" not in ARGV:
    for slot, m in sorted(MATS.items()):
        nt = m.node_tree
        imgs = [n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image]
        base = next((i for i in imgs if i.colorspace_settings.name.lower().startswith("srgb")), None)
        nrm = next((i for i in imgs if i is not base), None)
        jetskin = slot in MATC["skin_slots"]
        entry = {"mesh": next(sk for s, c, sk in rj.STAGES if any(slot == x for x in REP["meshes"][sk]["slots"])),
                 MATC["skin_key"]: jetskin, "paint_roughness": MK["skin_paint_rough"] if jetskin else MK["paint_rough"],
                 "paint_coat": MK["skin_coat"] if jetskin else MK["coat"],
                 "normal_strength": MK["skin_normal_strength"] if jetskin else MK["normal_strength"]}
        for kind, im in (("basecolor", base), ("normal", nrm)):
            if im is None:
                entry[kind] = None
                continue
            src = bpy.path.abspath(im.filepath, library=im.library)
            ext = os.path.splitext(src)[1].lower()
            if not os.path.exists(src):
                ext = ".png"
            dst = os.path.join(TEX, f"{slot}_{kind}{ext}")
            if os.path.exists(src):
                shutil.copyfile(src, dst)
            else:
                im.save_render(dst)
            entry[kind] = {"file": os.path.basename(dst), "size": list(im.size), "colorspace": im.colorspace_settings.name}
        # mask
        w, h = base.size
        px = np.empty(w * h * 4, dtype=np.float32); base.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)[..., :3].astype(np.float64)
        rough, metal, coat, orange = mask_from_basecolor(px, jetskin)
        f = max(1, w // MAX_MASK)
        def ds(a):
            return a.reshape(h // f, f, w // f, f).mean((1, 3)) if f > 1 else a
        mask = np.stack([ds(rough), ds(metal), ds(coat), np.ones((h // f, w // f))], -1).astype(np.float32)
        mi = bpy.data.images.new(f"{slot}_mask", w // f, h // f, alpha=False, float_buffer=False)
        mi.colorspace_settings.name = "Non-Color"
        mi.pixels.foreach_set(mask.ravel())
        mp = os.path.join(TEX, f"{slot}_mask.png")
        mi.filepath_raw = mp; mi.file_format = "PNG"; mi.save()
        entry["mask"] = {"file": os.path.basename(mp), "size": [w // f, h // f], "colorspace": "Non-Color",
                         "mean_rgb": [round(float(x), 4) for x in mask[..., :3].reshape(-1, 3).mean(0)],
                         "metal_texels_pct": round(float((metal > 0.35).mean() * 100), 2),
                         f"{MATC['accent_name']}_texels_pct": round(float((orange > 0.5).mean() * 100), 2)}
        mats_json["slots"][slot] = entry
        tick(f"tex {slot}")
    json.dump(mats_json, open(os.path.join(OUT, "materials.json"), "w"), indent=1)
REP["total_s"] = round(time.time() - T0, 1)
REP["config"] = CFG["_path"]
json.dump(REP, open(os.path.join(DIRS["verify"], "character_report.json"), "w"), indent=1, default=str)
print("CHARACTER_DONE", json.dumps(REP["fbx"]), REP["bones"])
