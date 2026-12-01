#!/usr/bin/env python3
"""p12_report.py (lambo_p12) - the spec 2.9 table for every clip, PASS / FAIL computed (never typed), plus the junctions the
car must keep (the pairs the jet joins, checks/jet_junctions.json), the loop seams, and the seams to the game master's fold
and unfold (A_Run key -> A_FoldDrive_L/_R key 0, A_UnfoldRun_R/_L last key -> the nearest A_Run key).
Reads OUT/checks/<clip>_checks.json + <clip>_selfx.json and OUT/clips; writes OUT/checks/risk_table.json and risk_table.md.
  P12_CONFIG=config/r8B.json p12_report.py [--tag _x]
"""
import json, math, os, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p12cfg

C = p12cfg.load(); CC = p12cfg.car_cfg(C); S = CC["H"]
TAG = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else os.environ.get("P12_TAG", "")
CK, CL = C["dirs"]["checks"], C["dirs"]["clips"]
ORD = CC["order"]; PAR = CC["parent"]; PIV = {g: np.array(v) for g, v in CC["pivots"].items()}
REST = np.load(os.path.join(C["dirs"]["work"], "rest.npz"))
rng = np.random.default_rng(5)
VS = {g: REST["car__" + g][rng.choice(len(REST["car__" + g]), min(400, len(REST["car__" + g])), replace=False)] for g in ORD}
clips = list(p12cfg.jet_clips(C))


def qm(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def pts(Mg):
    return np.concatenate([(VS[g] - PIV[g]) @ Mg[g][:3, :3].T + Mg[g][:3, 3] for g in ORD])


def car_pts(clip, k):
    d = json.load(open(os.path.join(CL, clip + TAG + ".json"))); k = k if k >= 0 else d["keys"] + k
    fr = d["frames"][k]; LO = d.get("loc_offsets_chain") or {}
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = fr[0]
    for j, g in enumerate(ORD):
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qm(fr[1 + j]); L[:3, 3] = PIV[g] - (PIV[p] if p else 0)
        if g in LO:
            L[:3, 3] += np.array(LO[g][k])
        M[g] = (root if p is None else M[p]) @ L
    return pts(M)


JRIG = json.load(open(C["jet"]["rig_json"])); JPIV = {g: np.array(v) for g, v in JRIG["pivots"].items()}; JPAR = JRIG["parent"]
JORD = ["TORSO", "CANOPY", "HEAD", "WING_L", "WING_R", "UPPERARM_L", "FOREARM_L", "HAND_L", "UPPERARM_R", "FOREARM_R", "HAND_R",
        "THIGH_L", "SHIN_L", "FOOT_L", "THIGH_R", "SHIN_R", "FOOT_R"]
JVS = {g: REST["jet__" + g][rng.choice(len(REST["jet__" + g]), min(400, len(REST["jet__" + g])), replace=False)] for g in JORD}


def jet_pts(clip, k):
    """the jet's own pose (work/jet_<clip>.npz), same sampling idea as car_pts"""
    z = np.load(os.path.join(C["dirs"]["work"], f"jet_{clip}.npz")); k = k if k >= 0 else len(z["t"]) + k
    M = {}; root = np.eye(4); root[:3, :3] *= 8.0; root[:3, 3] = z["wloc"][k]; out = []
    for j, g in enumerate(JORD):
        p = JPAR[g]; L = np.eye(4); L[:3, :3] = qm(z["q"][k, j]); L[:3, 3] = JPIV[g] - (JPIV[p] if p else 0)
        M[g] = (root if p is None else M[p]) @ L
        out.append((JVS[g] - JPIV[g]) @ M[g][:3, :3].T + M[g][:3, 3])
    return np.concatenate(out)


SPIKE_PTS = ("FOOT_L", "FOOT_R", "HAND_L", "HAND_R")


def spike_60fps(track):
    """clips (lambo_clips): rule 23's one-frame test on a clip sampled at 60 fps (every 2nd 120 fps key, both alignments): per point
    the worst jump - 1.5 x the larger neighbouring jump (the game's limit: 12 cm + 0.5 x the capsule's travel; in place = 12).
    track: keys x 5 points x 3 (cm: the body origin, FOOT_L, FOOT_R, HAND_L, HAND_R). Returns (value cm, point, key)."""
    best = (0.0, None, None)
    names = ("body",) + SPIKE_PTS
    for off in (0, 1):
        sm = track[off::2]
        J = np.linalg.norm(np.diff(sm, axis=0), axis=2)
        for i in range(1, len(J) - 1):
            for p in range(J.shape[1]):
                v = float(J[i, p] - 1.5 * max(J[i - 1, p], J[i + 1, p]))
                if v > best[0]:
                    best = (round(v, 2), names[p], off + 2 * (i + 1))
    return best


def car_track(clip):
    d = json.load(open(os.path.join(CL, clip + TAG + ".json"))); LO = d.get("loc_offsets_chain") or {}; out = []
    for k in range(d["keys"]):
        fr = d["frames"][k]; M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = fr[0]
        for j, g in enumerate(ORD):
            p = PAR[g]; L_ = np.eye(4); L_[:3, :3] = qm(fr[1 + j]); L_[:3, 3] = PIV[g] - (PIV[p] if p else 0)
            if g in LO:
                L_[:3, 3] += np.array(LO[g][k])
            M[g] = (root if p is None else M[p]) @ L_
        out.append([np.array(fr[0]) * 100] + [M[g][:3, 3] * 100 for g in SPIKE_PTS])
    return np.array(out)


def jet_track(clip):
    z = np.load(os.path.join(C["dirs"]["work"], f"jet_{clip}.npz")); out = []
    for k in range(len(z["t"])):
        M = {}; root = np.eye(4); root[:3, :3] *= 8.0; root[:3, 3] = z["wloc"][k]
        for j, g in enumerate(JORD):
            p = JPAR[g]; L_ = np.eye(4); L_[:3, :3] = qm(z["q"][k, j]); L_[:3, 3] = JPIV[g] - (JPIV[p] if p else 0)
            M[g] = (root if p is None else M[p]) @ L_
        out.append([z["wloc"][k] * 100] + [M[g][:3, 3] * 100 for g in SPIKE_PTS])
    return np.array(out)


def key_of(clip_json_keys, phase):
    return int(round(float(phase) * (clip_json_keys - 1))) if phase else 0


def jdist(a, b, free_xy=False):
    t = np.zeros(3)
    if free_xy:
        t = (a - b).mean(0); t[2] = 0
    return round(float(np.linalg.norm(a - b - t, axis=1).max()) * 100, 3)


# ------------------------------------------------------------------ the master's group order (chain dump order, saved with the clip npz)
GN = None
# moves: --master <master dir> measures the run <-> fold / unfold seams against another fold round's game master (its
# clips/A_FoldDrive_*.npz, A_UnfoldRun_*.npz and work/chain.npz group names), e.g. fold9's round 9 before the game takes it
MASTER_DIR = sys.argv[sys.argv.index("--master") + 1] if "--master" in sys.argv else None
gp = os.path.join(C["snap"]["master"], "gnames.json")
if MASTER_DIR:
    _cn = next(p_ for p_ in (os.path.join(MASTER_DIR, "work", "chain.npz"), os.path.join(MASTER_DIR, "clips", "chain.npz"))
               if os.path.exists(p_))
    GN = [str(x) for x in np.load(_cn, allow_pickle=True)["gnames"]]
elif os.path.exists(gp):
    GN = json.load(open(gp))


def master_group_pts(npz, k):
    z = np.load(npz); k = k if k >= 0 else len(z["root"]) + k
    Gt, Gq = z["Gt"][k], z["Gq"][k]; gi = {g: i for i, g in enumerate(GN)}
    M = {}; root = np.eye(4); root[:3, :3] *= S; root[:3, 3] = z["root"][k] - z["root"][k] * np.array([1, 1, 0])  # root-relative xy
    for g in ORD:
        p = PAR[g]; L = np.eye(4); L[:3, :3] = qm(Gq[gi[g]]); L[:3, 3] = Gt[gi[g]]
        M[g] = (root if p is None else M[p]) @ L
    return pts(M)


rows = {}
for c in clips:
    pk = os.path.join(CK, c + TAG + "_checks.json"); px = os.path.join(CK, c + TAG + "_selfx.json")
    if not os.path.exists(pk):
        continue
    k = json.load(open(pk)); x = json.load(open(px)) if os.path.exists(px) else None
    r = {}
    ground = k["ground_keys"] > 0
    r["arm_dir_deg"] = {"value": k["arm_dir_max_deg_outside_fix_and_pod_correction"], "limit": 3.0,
                        "pass": k["arm_dir_max_deg_outside_fix_and_pod_correction"] <= 3.0,
                        "with_arm_correction_deg": k["arm_dir_max_deg_outside_fix"],
                        "arm_correction_keys": {s: (k["pods"] or {}).get(s, {}).get("arm_correction_keys", 0) for s in "LR"}}
    r["arm_dir_deg"]["pass_incl_correction"] = k["arm_dir_max_deg_outside_fix"] <= 3.0
    fs = k["foot_slide_cm"]
    r["foot_slide_lock_cm"] = {"value": [fs["L"], fs["R"]], "limit": 2.0, "pass": max(fs.values()) <= 2.0}
    r["foot_slide_5cm_rule_cm"] = {"value": [k["foot_slide_cm_5cm_only"]["L"], k["foot_slide_cm_5cm_only"]["R"]],
                                   "jet_5cm_rule_cm": [k["jet_foot_slide_cm_5cm_rule"]["L"], k["jet_foot_slide_cm_5cm_rule"]["R"]], "pass": None}
    r["lowest_sole_cm"] = {"value": k["lowest_sole_cm"], "limit": -2.0, "pass": (k["lowest_sole_cm"] >= -2.0) if ground else None}
    r["lowest_vertex_ground_cm"] = {"value": k["lowest_vertex_cm"], "t": k.get("lowest_vertex_t"), "limit": -2.0,
                                    "pass": (k["lowest_vertex_cm"] >= -2.0) if ground else None}
    gc = k["ground_contact"]
    r["contact_kept"] = {"jet_touch_keys": gc["jet_touch_keys"], "keys_airborne_pm1key": gc["keys_airborne_pm1key"],
                         "float_max_cm_strict": gc["car_float_max_cm"], "pass": gc["keys_airborne_pm1key"] == 0 if gc["jet_touch_keys"] else None}
    if x:
        pr = x["pairs"]; worst = x["worst"]
        r["selfx_cm"] = {"value": pr[worst]["deep_new_cm"], "worst": worst, "dir": pr[worst]["dir"], "t": pr[worst]["t"], "limit": 3.0,
                         "pass": pr[worst]["deep_new_cm"] <= 3.0, "pairs_over": {p: pr[p]["deep_new_cm"] for p in x["pairs_over_limit"]},
                         "keys_over_3cm": {p: pr[p]["keys_over_3cm"] for p in x["pairs_over_limit"]}}
        cw = pr.get("RWHEEL_L|RWHEEL_R", {}).get("deep_new_cm", 0.0)
        r["calf_wheels_cm"] = {"value": cw, "limit": 3.0, "pass": cw <= 3.0}
    else:
        r["selfx_cm"] = {"value": None, "pass": None}
    if "punch" in k:
        r["punch_reach"] = {"value": k["punch"]["ratio_vs_expected"], "reach_m": k["punch"]["hit_reach_m_car"],
                            "expected_m": k["punch"]["expected_car_reach_m"], "hit_t": k["punch"]["hit_t_car"], "pass": None}
    if k.get("hand_plants"):
        hp = k["hand_plants"]
        r["hand_plant_cm"] = {"value": [h["hand_low_cm_car"] for h in hp], "jet_x_sr": [h["hand_low_cm_jet_x_sr"] for h in hp],
                              "min_pm0.1s": [h["hand_low_cm_car_min_pm0.1s"] for h in hp], "limit": 5.0,
                              "pass": all(abs(h["hand_low_cm_car_min_pm0.1s"]) <= 5.0 or abs(h["hand_low_cm_jet_x_sr"]) > 5.0 for h in hp)}
    if "blaster" in k:
        b = k["blaster"]
        # the literal row (axis within 2 deg of forward at frame 0) and the car vs the jet's own barrel (moves: the jet's own frame-0
        # barrel is 12.0 deg off forward too, so the literal row fails on the jet; the car aims exactly where the jet aims)
        r["blaster_axis_deg"] = {"value": b["axis_dev_deg_frame0_car"], "jet": b["axis_dev_deg_frame0_jet"], "max_over_clip": b["axis_dev_deg_max_car"],
                                 "limit": 2.0, "pass": b["axis_dev_deg_frame0_car"] <= 2.0, "BlasterScale": b["BlasterScale"],
                                 "car_minus_jet_deg": round(abs(b["axis_dev_deg_frame0_car"] - b["axis_dev_deg_frame0_jet"]), 3),
                                 "fails_on_the_jet_too": b["axis_dev_deg_frame0_jet"] > 2.0}
    if "supine_rows" in k:
        sp = k["supine_rows"]
        ok = sp["roof_low_cm_where_jet_trunk_rests"] is not None
        r["supine_roof_on_ground"] = {"roof_low_cm_range": sp["roof_low_cm_where_jet_trunk_rests"], "keys": sp["jet_trunk_on_plane_keys"],
                                      "roof_lowest_keys": sp["roof_is_lowest_trunk_group_keys"], "lowest_groups": sp["lowest_trunk_groups"],
                                      "pass": (ok and sp["roof_low_cm_where_jet_trunk_rests"][0] >= -2.0 and sp["roof_low_cm_where_jet_trunk_rests"][1] <= 2.0)
                                      if ok else None}
    if "turn" in k:
        r["turn_yaw"] = dict(k["turn"], pass_=abs(k["turn"]["car_end_yaw_deg"] - k["turn"]["jet_end_yaw_deg"]) < 0.5)
    if k.get("loop_seam_cm"):
        r["loop_seam_cm"] = {"value": k["loop_seam_cm"]["car"], "jet": k["loop_seam_cm"]["jet"], "limit": 1.0, "pass": k["loop_seam_cm"]["car"] <= 1.0}
    kn = k["knee_continuity"]
    r["knee"] = {"kink_cm": [kn[s]["kink_max_cm"] for s in "LR"], "jet_kink_cm": [kn[s]["jet_kink_max_cm"] for s in "LR"],
                 "turn_dps": [kn[s]["turn_rate_max_dps"] for s in "LR"], "jet_turn_dps": [kn[s]["jet_turn_rate_max_dps"] for s in "LR"],
                 "pass": all(kn[s]["kink_max_cm"] <= max(1.5 * kn[s]["jet_kink_max_cm"], 2.0) and
                             kn[s]["turn_rate_max_dps"] <= max(1.25 * kn[s]["jet_turn_rate_max_dps"], 60.0) for s in "LR")}
    r["ik"] = {"clamps": k["ik_clamps"], "ankle_err_mm": k["ik_err_max_mm"], "pass": k["ik_clamps"] == 0 and k["ik_err_max_mm"] < 5.0}
    r["pods"] = {s: {kk_: (k["pods"] or {}).get(s, {}).get(kk_) for kk_ in ("hinge_max_deg", "slide_max_cm", "abduct_max_deg", "flex_max_abs_deg",
                                                                          "solver_residual_max_cm")} for s in "LR"} if k["pods"] else None
    r["keys"] = [k["keys_jet"], k["keys_car"]]; r["dur"] = [k["dur_jet"], k["dur_car"]]
    r["lift_max_cm"] = k["lift_max_cm"]; r["reach_drop_max_cm"] = k["reach_drop_max_cm"]
    if k.get("air_hold"):
        ah = k["air_hold"]
        r["air_hold_cm"] = {"value": ah["centroid_z_cm_range"], "target": ah["air_centroid_cm"],
                            "pass": max(abs(z - ah["air_centroid_cm"]) for z in ah["centroid_z_cm_range"]) <= 0.5}
    if k.get("pods_off"):
        r["pods_off"] = k["pods_off"]
    try:                                                        # clips (lambo_clips): rule 23 on the clip itself
        sc_, sj_ = spike_60fps(car_track(c)), spike_60fps(jet_track(c))
        r["pose_spike_60fps"] = {"value": sc_[0], "point": sc_[1], "key": sc_[2], "jet": sj_[0], "jet_point": sj_[1], "limit": 12.0,
                                 "pass": sc_[0] <= 12.0}
    except (OSError, KeyError) as e_:
        r["pose_spike_60fps"] = {"value": None, "pass": None, "error": str(e_)}
    fails = [n for n, v in r.items() if isinstance(v, dict) and v.get("pass") is False]
    r["fails"] = fails
    rows[c] = r

# ------------------------------------------------------------------ junctions (the pairs the jet joins), with the jet's numbers
JJ = json.load(open(os.path.join(CK, "jet_junctions.json")))
junc = {}
free = {("A_LandHeavy", "A_Idle"), ("A_LandLight", "A_Idle")}
pairs = [(a, b) for a, b in C.get("junctions", {}).items()] + [(b, a) for a, b in C.get("junctions_start", {}).items()]
pairs += [("A_GetUpBack", "A_KnockBack")]
jet_join = {(j["end"], j["start"]): j["jet_cm"] for j in JJ["joins"]}
for a, b in sorted(set(pairs)):
    bn, bph = b.partition("@")[0::2]                              # moves: "A_Run@0.5" = A_Run's key at that phase
    if not (os.path.exists(os.path.join(CL, a + TAG + ".json")) and os.path.exists(os.path.join(CL, bn + TAG + ".json"))):
        continue
    kb = key_of(json.load(open(os.path.join(CL, bn + TAG + ".json")))["keys"], bph)
    v = jdist(car_pts(a, -1), car_pts(bn, kb), (a, b) in free)
    jv = jet_join.get((a, b))
    if jv is None and bph:                                         # the jet's own value at the same phase
        kj = key_of(len(np.load(os.path.join(C["dirs"]["work"], f"jet_{bn}.npz"))["t"]), bph)
        jv = round(jdist(jet_pts(a, -1), jet_pts(bn, kj), (a, b) in free), 3)
    junc[f"{a}.end->{bn}.{'key %d' % kb if bph else 'start'}"] = {
        "car_cm": v, "jet_cm": jv, "xy_free": (a, b) in free,
        "pass": (v <= 1.0) if (jv is not None and jv <= 1.0) else (v <= max(1.0, (jv or 0) * 1.05) if jv is not None else None)}
# seams to the game master (fold / unfold built from P2's A_Run)
master = {}
mdir = os.path.join(MASTER_DIR, "clips") if MASTER_DIR else os.path.join(C["snap"]["master"])
if GN and os.path.exists(os.path.join(CL, "A_Run" + TAG + ".json")):
    run = json.load(open(os.path.join(CL, "A_Run" + TAG + ".json")))
    for side, rk in (("L", 80), ("R", 34)):
        npz = os.path.join(mdir, f"A_FoldDrive_{side}.npz")
        if os.path.exists(npz):
            f0 = master_group_pts(npz, 0)
            best = min((jdist(car_pts("A_Run", k_), f0), k_) for k_ in range(run["keys"]))
            master[f"A_Run key {rk} -> A_FoldDrive_{side} key 0"] = {"car_cm": jdist(car_pts("A_Run", rk), f0),
                                                                      "nearest_run_key": best[1], "nearest_cm": best[0],
                                                                      "master": mdir,
                                                                      "note": "the r8B master starts its fold on P2's A_Run key verbatim"}
    for side in "RL":
        npz = os.path.join(mdir, f"A_UnfoldRun_{side}.npz")
        if os.path.exists(npz):
            e = master_group_pts(npz, -1)
            best = min((jdist(e, car_pts("A_Run", k_)), k_) for k_ in range(run["keys"]))
            master[f"A_UnfoldRun_{side} last key -> A_Run"] = {"car_cm": best[0], "nearest_run_key": best[1], "master": mdir}
if MASTER_DIR:                                              # a seam check against another master writes only its own file
    json.dump({"master": MASTER_DIR, "master_seams": master}, open(os.path.join(CK, f"master_seams_{os.path.basename(MASTER_DIR.rstrip('/'))}.json"), "w"), indent=1)
    print(json.dumps(master, indent=1)); sys.exit(0)
out = {"version": C["version"], "tag": TAG, "clips": rows, "junctions": junc, "master_seams": master,
       "fails_by_clip": {c: r["fails"] for c, r in rows.items()}}
json.dump(out, open(os.path.join(CK, f"risk_table{TAG}.json"), "w"), indent=1)


# ------------------------------------------------------------------ markdown table
def f(v, nd=2):
    if v is None:
        return "-"
    if isinstance(v, (list, tuple)):
        return "/".join(f(x, nd) for x in v)
    return f"{v:.{nd}f}" if isinstance(v, float) else str(v)


L = [f"| clip | keys jet>car | arm dir deg (corr.) | foot slide L/R | sole / body low | contact | self-x cm (worst pair) | other rows | pods hinge / slide / arm | fails |",
     "|---|---|---|---|---|---|---|---|---|---|"]
for c, r in rows.items():
    other = []
    for n in ("punch_reach", "hand_plant_cm", "blaster_axis_deg", "supine_roof_on_ground", "turn_yaw", "loop_seam_cm", "air_hold_cm",
              "pose_spike_60fps"):
        if n in r:
            v = r[n]
            if n == "punch_reach":
                other.append(f"reach {f(v['value'], 3)}")
            elif n == "hand_plant_cm":
                other.append(f"plant {f(v['min_pm0.1s'])}")
            elif n == "blaster_axis_deg":
                other.append(f"blaster {f(v['value'])} deg")
            elif n == "supine_roof_on_ground":
                other.append(f"ROOF z {f(v['roof_low_cm_range'])}")
            elif n == "turn_yaw":
                other.append(f"yaw {f(v['car_end_yaw_deg'], 1)}")
            elif n == "loop_seam_cm":
                other.append(f"seam {f(v['value'], 3)}")
            elif n == "air_hold_cm":
                other.append(f"air centroid {f(v['value'])}")
            elif n == "pose_spike_60fps" and v.get("value") is not None:
                other.append(f"spike {f(v['value'], 1)} (jet {f(v['jet'], 1)})")
    p = r["pods"] or {}
    pods_s = " ; ".join(f"{s} {f(p[s]['hinge_max_deg'], 0)}/{f(p[s]['slide_max_cm'], 0)}/{f(p[s]['abduct_max_deg'], 0)}" for s in "LR") if p else "-"
    sx = r["selfx_cm"]
    L.append(f"| {c} | {r['keys'][0]}>{r['keys'][1]} | {f(r['arm_dir_deg']['value'])} ({f(r['arm_dir_deg']['with_arm_correction_deg'])}) | "
             f"{f(r['foot_slide_lock_cm']['value'], 3)} | {f(r['lowest_sole_cm']['value'])} / {f(r['lowest_vertex_ground_cm']['value'])} | "
             f"{r['contact_kept']['keys_airborne_pm1key'] if r['contact_kept']['jet_touch_keys'] else '-'} | "
             f"{f(sx['value'])} ({sx.get('worst', '-')}) | {'; '.join(other) or '-'} | {pods_s} | {', '.join(r['fails']) or 'none'} |")
L += ["", "| junction | car cm | jet cm | pass |", "|---|---|---|---|"]
for n, v in junc.items():
    L.append(f"| {n}{' (xy free)' if v['xy_free'] else ''} | {f(v['car_cm'], 3)} | {f(v['jet_cm'], 3)} | {v['pass']} |")
for n, v in master.items():
    L.append(f"| {n} | {f(v['car_cm'], 3)} | - | (seam to the master) |")
open(os.path.join(CK, f"risk_table{TAG}.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
print("FAILS", json.dumps(out["fails_by_clip"]))
