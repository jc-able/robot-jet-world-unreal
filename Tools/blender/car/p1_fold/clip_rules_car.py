"""P1 clip rules F1-F9 (spec 2.10) + C (continuity, review p1 problem 1) for the box-proxy ground fold, per push foot.

Reads what car_master.py read BACK from the evaluated Blender scene (SourceArt/car/p1_proxy/samples_<seg>_<variant>.npz +
master_p1_<variant>.json), the proxy rig (fold_core.Rig: robot-stage part vertices per group, wheel discs) and the stage
meshes (stage_geom.StageGeom: per stage, per group vertex hulls of tris_<s>.npz + labels_<s>.json, following the group
bones exactly as chain_mw does).

p1_fix (review p1_review.json, problem 6 "medium"): every rule reads 2.10 literally.
  - F3: support is classified PER 1/24 s SAMPLE (a tyre within 1 cm or a sole within 5 cm). A second-difference stencil
    whose 3 samples are all unsupported must be ballistic (-g +-5 %), all supported <= A20, and a stencil that straddles a
    support change is reported as such and held to the EVERY-frame rule (>= -g -5 %) and <= A20. The ballistic test runs
    over the WHOLE clip (the run lead-in too). vz at the car key and at lower_start on the 1/24 s grid (backward
    difference; the 120 fps value is reported next to it). Soles >= 5 cm from lower_start + 2 samples to the car key and
    (v2.3.1) every leg part (THIGH, SHIN, FOOT) >= 5 cm until the rear-tyre contact, both on the VISIBLE stage's
    vertices (the robot-stage proxy vertices are reported as info).
  - F4: contact = the FIRST key a tyre is within 1 cm of z 0; any later lift above 1 cm fails. Order = every front
    tyre before every rear tyre. Gap per axle (the later tyre of each pair) against the measured gap, tolerance = the
    measurement / sampling resolution (max(1 video frame = 0.145, 1 key = 0.2 shot frames)). Tyre vz at contact on the
    1/24 s grid (spec) and, reported as F4b (review), the worst tyre vz over the last 2 shot frames before contact.
  - F5: zero spin = twist about the own axle <= 0.01 deg (numeric noise).
  - F2: key 0 = A_Run at loop index k (centroid < 0.005 cm, pose <= 1 cm); key 0 -> 1 is covered by C.
  - F7: the car key against an A_CarPose key 0 built independently from poses.json '32' (not against the hold).
  - F8: every vertex of the stage(s) visible at each 120 fps key (both stages during a swap overlap) >= -2 cm.
  - C: per 120 fps key over the whole clip and across the master seam (A_Run k-1 -> window key 0 -> 1): per-group world
    rotation step <= 15 deg and hull-vertex step <= v_c/120 + 10 cm; spikes (step > 15 deg and > 2.5x the median of the
    6 neighbouring steps) reported separately.
Usage: python3 clip_rules_car.py [variant] [proxy_dir]
"""
import sys, os, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import fold_core as fc
from stage_geom import StageGeom

VARIANT = sys.argv[1] if len(sys.argv) > 1 else 'measured'
PD = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '../../../../SourceArt/car/p1_proxy')
G = fc.G; A20 = 1.5 * G; H24 = 1.0 / 24.0
rig = fc.Rig(); SG = StageGeom(rig)
meta = json.load(open(os.path.join(PD, f'master_p1_{VARIANT}.json')))
seg = {s['name']: s for s in meta['segments']}
v_c = meta['params']['v_c']
CONTACTS = meta['contacts']
GAP_TOL = max(1.0 / 6.9167, 0.2)
LEGS = ('THIGH', 'SHIN', 'FOOT')

def load(name):
    d = np.load(os.path.join(PD, f'samples_{name}_{VARIANT}.npz'), allow_pickle=True)
    Ms = [{g: d['W'][i, j] for j, g in enumerate(rig.order)} for i in range(len(d['times']))]
    return d, Ms

def rel_points(M, root):
    out = []
    for g in rig.order:
        lo, hi = rig.bbox[g]
        c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        out.append(c @ M[g][:3, :3].T + M[g][:3, 3] - root)
    return np.concatenate(out)

def twist_about(R, axis):
    q = fc.q_from_R(R); v = q[1:]; p = np.dot(v, axis) * axis
    tw = np.array([q[0], *p]); n = np.linalg.norm(tw)
    if n < 1e-9: return 0.0
    tw /= n; return math.degrees(2 * math.atan2(np.dot(tw[1:], axis), tw[0]))

def visible(iv, t):
    return [s for s, (a, z) in iv.items() if a - 1e-9 <= t < z - 1e-9]

def hull_world(M, s, g):
    V, Winv = SG.sets[s][g]
    A = M[g] if Winv is None else M[g] @ Winv
    return V @ A[:3, :3].T + A[:3, 3]

def continuity(Ms, t, extra_pre=None):
    """per key: max group rotation step (deg) and max hull-vertex step (m, robot-stage hulls)"""
    seq = ([extra_pre] if extra_pre is not None else []) + Ms
    rot, vtx, who = [], [], []
    for a, b in zip(seq[:-1], seq[1:]):
        r = {g: fc.ang_deg(a[g][:3, :3].T @ b[g][:3, :3]) for g in rig.order}
        v = {g: float(np.linalg.norm(hull_world(b, '43', g) - hull_world(a, '43', g), axis=1).max()) for g in rig.order}
        gm = max(r, key=r.get); rot.append(r[gm]); who.append(gm); vtx.append(max(v.values()))
    return np.array(rot), np.array(vtx), who

def rules(name):
    s = seg[name]; d, Ms = load(name); ev = s['events']; t = d['times']; n = len(t)
    t_ls, t_fs, t_k, sw = ev['lower_start'], ev['fold_start'], ev['car_key'], s['switch_t']
    iv = {k: tuple(v) for k, v in s['intervals'].items()}
    i_k = int(round(t_k * fc.FPS)); i_end = min(i_k, n - 1)
    C = np.array([rig.centroid(M) for M in Ms]); root = d['root'][:, :3, 3]
    soles_proxy = np.array([[rig.lowest(M, 'FOOT_' + sd) for sd in 'LR'] for M in Ms])
    tyres = {w: np.array([rig.tyre(M, w)[2] for M in Ms]) for w in rig.wheel}
    # visible-stage lowest per group (both stages in an overlap): {g: array}
    vis_low = {g: np.full(n, np.inf) for g in rig.order}; vis_who = [None] * n
    for i in range(n):
        worst = (np.inf, None)
        for st in visible(iv, t[i]):
            for g in SG.sets[st]:
                z = float(hull_world(Ms[i], st, g)[:, 2].min())
                vis_low[g][i] = min(vis_low[g][i], z)
                if z < worst[0]: worst = (z, f'{st}:{g}')
        vis_who[i] = worst
    soles_vis = np.array([[vis_low['FOOT_' + sd][i] for sd in 'LR'] for i in range(n)])
    out = dict(segment=name, push=s['push'], variant=VARIANT, events=ev, switch_t=sw, plan=s['plan'], c_car=s['c_car'], D=s['D'])
    R = {}
    i24 = np.arange(0, i_end + 1, 5)
    if i24[-1] != i_end: i24 = np.append(i24, i_end)
    # ---------------- F1
    sp = np.array([np.linalg.norm(C[i24[a + 6], :2] - C[i24[a], :2]) / (t[i24[a + 6]] - t[i24[a]]) for a in range(0, len(i24) - 6)])
    root_off = np.abs(C[:, :2] - root[:, :2]).max()
    R['F1'] = dict(pass_=bool(sp.min() >= 0.96 * v_c), v_c=v_c, min_speed=float(sp.min()), max_speed=float(sp.max()),
                   worst_pct_below=float(100 * (1 - sp.min() / v_c)), root_vs_centroid_xy_max_cm=float(100 * root_off))
    # ---------------- F2
    dr, Mr = load('RUN' if name == 'W_L' else 'RUN_R')
    k = s['k_index']; run_name = 'RUN' if name == 'W_L' else 'RUN_R'
    # the master plays the run segment up to its last key = loop index k of its last cycle; that key is the window's key 0
    j = len(Mr) - 1 + 0                               # samples_RUN holds n-1 keys: its last stored key is the one before
    Mrk = None
    rs = [x for x in meta['segments'] if x['name'] == run_name][0]
    # rebuild A_Run at loop index k independently of the master (fold_core run at time k/120)
    P = fc.params(rig); rb = fc.Build(rig, P, 'run', z_td=meta['z_td'], n_cycles=1); rb.T = (k + 2) / fc.FPS; rb.build()
    Mrk = rb.Ms[k]; Mrk1 = rb.Ms[k + 1]
    cr = rig.centroid(Mrk); rr = np.array([cr[0], cr[1], 0.0])
    cw = C[0] - root[0]; crr = cr - rr
    pose_d = np.abs(rel_points(Ms[0], root[0]) - rel_points(Mrk, rr)).max()
    R['F2'] = dict(pass_=bool(np.abs(cw - crr).max() < 5e-5 and pose_d <= 0.01), loop_index_k=k, k_time=k / fc.FPS,
                   centroid_diff_cm=float(100 * np.abs(cw - crr).max()), pose_diff_cm=float(100 * pose_d),
                   note='key 0 -> 1 is checked by rule C (continuity), the master seam by C.master_seam')
    # ---------------- F3
    z = C[:, 2]
    def supported(i): return bool(min(tyres[w][i] for w in tyres) <= 0.01 or soles_vis[i].min() <= 0.05)
    rows = []; viol = []; a_sup = -1e9
    for a in range(1, len(i24) - 1):
        i0, i1, i2 = i24[a - 1], i24[a], i24[a + 1]
        if i2 - i1 != 5 or i1 - i0 != 5: continue
        az = (z[i2] - 2 * z[i1] + z[i0]) / H24 / H24
        S = [supported(i) for i in (i0, i1, i2)]
        kind = 'supported' if all(S) else 'unsupported' if not any(S) else 'straddle'
        rows.append((float(t[i1]), round(float(az / G), 4), kind))
        if az < -1.05 * G: viol.append(('below -g', float(t[i1]), float(az / G), kind))
        if kind == 'unsupported' and abs(az + G) > 0.05 * G: viol.append(('not ballistic', float(t[i1]), float(az / G), kind))
        if kind != 'unsupported' and az > A20 + 1e-6: viol.append(('support > 1.5 g', float(t[i1]), float(az / G), kind))
        if kind != 'unsupported': a_sup = max(a_sup, az)
    vz_k24 = (z[i_k] - z[i_k - 5]) / H24; vz_k120 = (z[i_k] - z[i_k - 1]) * fc.FPS
    i_ls = int(round(t_ls * fc.FPS))
    vz_ls24 = (np.interp(t_ls + H24 / 2, t, z) - np.interp(t_ls - H24 / 2, t, z)) / H24
    vz_ls120 = (np.interp(t_ls + 0.5 / fc.FPS, t, z) - np.interp(t_ls - 0.5 / fc.FPS, t, z)) * fc.FPS
    t_rear = max(ev['wheel_contact'][w] for w in ('RWHEEL_L', 'RWHEEL_R')) if 'wheel_contact' in ev else ev['rear_contact']
    after = [i for i in i24 if t_ls + 2 * H24 - 1e-9 <= t[i] <= t_k + 1e-9]
    sole_bad = [(float(t[i]), round(100 * float(soles_vis[i].min()), 1)) for i in after if soles_vis[i].min() < 0.05]
    leg_bad = []
    for i in after:
        if t[i] >= t_rear - 1e-9: continue
        for sd in 'LR':
            for g in LEGS:
                v = vis_low[g + '_' + sd][i]
                if v < 0.05: leg_bad.append((float(t[i]), g + '_' + sd, round(100 * float(v), 1)))
    sole_proxy_bad = [(float(t[i]), round(100 * float(soles_proxy[i].min()), 1)) for i in after if soles_proxy[i].min() < 0.05]
    vz_ok = abs(vz_k24) <= 0.1 and abs(vz_ls24) <= 0.1
    R['F3'] = dict(pass_=bool(not viol and vz_ok and not sole_bad and not leg_bad),
                   violations=viol, a_support_max_g=float(a_sup / G), a_needed_plan_g=s['plan']['a_dec_g'],
                   a_uniform_equivalent_g=s['plan'].get('uniform_a_g'), A20_g=1.5,
                   vz_at_car_key_24=float(vz_k24), vz_at_car_key_120=float(vz_k120),
                   vz_at_lower_start_24=float(vz_ls24), vz_at_lower_start_120=float(vz_ls120),
                   c_run_at_lower_start=float(np.interp(t_ls, t, z)), c_at_fold_start=float(np.interp(t_fs, t, z)),
                   drop_D=float(np.interp(t_ls, t, z) - s['c_car']), free_fall_before_fold_start_s=float(t_fs - t_ls),
                   soles_within_5cm_visible=sole_bad, leg_parts_within_5cm_before_rear_contact=leg_bad[:20],
                   n_leg_parts_within_5cm=len(leg_bad), info_soles_within_5cm_robot_proxy=sole_proxy_bad,
                   n_straddle=sum(1 for r in rows if r[2] == 'straddle'), acc_samples_g=rows)
    # ---------------- F4
    F4 = {}; lift = []
    for w, hz in tyres.items():
        ic = next((i for i in range(n) if hz[i] <= 0.01), None)
        if ic is None: F4[w] = dict(contact_t=None); continue
        up = [i for i in range(ic, i_end + 1) if hz[i] > 0.01]
        if up: lift.append((w, float(t[up[0]]), round(100 * float(hz[up].max()), 1)))
        j24 = max(0, ic - 5); vz24 = (hz[ic] - hz[j24]) / ((ic - j24) / fc.FPS); vz120 = (hz[ic] - hz[ic - 1]) * fc.FPS
        w2 = [i for i in range(max(0, ic - 10), ic + 1)]
        v2 = min((hz[i] - hz[i - 1]) * fc.FPS for i in w2[1:])
        F4[w] = dict(contact_t=float(t[ic]), contact_shot=float((t[ic] - t_fs) * 24), vz_contact_24=float(vz24),
                     vz_contact_120=float(vz120), worst_vz_last_2_shot_frames=float(v2),
                     min_after_cm=float(100 * hz[ic:i_end + 1].min()), max_after_cm=float(100 * hz[ic:i_end + 1].max()))
    fr = [F4[w]['contact_t'] for w in ('FWHEEL_L', 'FWHEEL_R')]; rr_ = [F4[w]['contact_t'] for w in ('RWHEEL_L', 'RWHEEL_R')]
    ok_c = None not in fr + rr_
    order_ok = ok_c and max(fr) <= min(rr_)
    gap = (max(rr_) - max(fr)) * 24 if ok_c else None
    gap_ok = ok_c and abs(gap - CONTACTS['rear_minus_front_shot']) <= GAP_TOL
    vz_ok4 = all(F4[w].get('vz_contact_24') is not None and F4[w]['vz_contact_24'] >= -2.0 for w in F4)
    vz_ok4b = all(F4[w].get('worst_vz_last_2_shot_frames') is not None and F4[w]['worst_vz_last_2_shot_frames'] >= -2.0 for w in F4)
    R['F4'] = dict(pass_=bool(ok_c and order_ok and gap_ok and vz_ok4 and not lift), wheels=F4,
                   front_shot=float((max(fr) - t_fs) * 24) if ok_c else None, rear_shot=float((max(rr_) - t_fs) * 24) if ok_c else None,
                   gap_shot=gap, measured_gap_shot=CONTACTS['rear_minus_front_shot'], gap_tolerance_shot=GAP_TOL,
                   measured_front_shot=CONTACTS['front_contact_shot'], order_all_front_first=bool(order_ok),
                   vz_ok_24=bool(vz_ok4), lift_offs=lift, F4b_vz_ok_last_2_shot_frames=bool(vz_ok4b))
    # ---------------- F5
    tw = {}; i_fs = int(round(t_fs * fc.FPS))
    for w in rig.wheel:
        par = rig.parent[w]; ax = rig.wheel[w]['axle']
        vals = [twist_about((np.linalg.inv(Ms[i][par]) @ Ms[i][w])[:3, :3], ax) for i in range(i_fs, i_end + 1)]
        tw[w] = float(max(vals) - min(vals))
    R['F5'] = dict(pass_=bool(max(tw.values()) <= 0.01), spin_range_deg=tw, tolerance_deg=0.01,
                   note='wheel locals carry no twist about the own rest axle (the chain fit residual twist, <= 1.3 deg, is stripped from every key)')
    # ---------------- F6
    ov = {}
    seq = ['43', '41', '42', '34', '32']
    for a, b in zip(seq[:-1], seq[1:]): ov[f'{a}>{b}'] = float(iv[a][1] - iv[b][0])
    empty = [float(tt) for tt in t[:n] if not visible(iv, tt)]
    R['F6'] = dict(pass_=bool(abs((t_k - t_fs) - 0.5) < 1e-6 and all(abs(o - H24) < 1e-6 for o in ov.values()) and not empty),
                   window_s=float(t_k - t_fs), shot_frames=float((t_k - t_fs) * 24), overlaps_s=ov, empty_samples=empty[:5])
    # ---------------- F7: against A_CarPose key 0 built here from poses.json '32' (twist-free wheels, as the clip)
    Lc = fc.stage_locals(rig, '32'); Mc = fc.place(rig, Lc, np.array([root[i_k][0], root[i_k][1], s['c_car']]))
    Mk = Ms[i_k]
    ck = C[i_k] - root[i_k]; cc = rig.centroid(Mc) - np.array([root[i_k][0], root[i_k][1], 0])
    pose_d = np.abs(rel_points(Mk, root[i_k]) - rel_points(Mc, root[i_k])).max()
    Lraw = fc.pose_locals(rig, rig.stageW['32'])
    twist_removed = {w: abs(twist_about(Lraw[w][:3, :3], rig.wheel[w]['axle'])) for w in rig.wheel}
    fl = (tyres['FWHEEL_L'][i_k] + tyres['FWHEEL_R'][i_k]) / 2; rl = (tyres['RWHEEL_L'][i_k] + tyres['RWHEEL_R'][i_k]) / 2
    hubs = {w: rig.tyre(Mk, w)[0] for w in rig.wheel}
    wb = abs(0.5 * (hubs['FWHEEL_L'][1] + hubs['FWHEEL_R'][1]) - 0.5 * (hubs['RWHEEL_L'][1] + hubs['RWHEEL_R'][1]))
    pitch = math.degrees(math.atan2(fl - rl, wb))
    roll = math.degrees(math.atan2((tyres['FWHEEL_L'][i_k] + tyres['RWHEEL_L'][i_k]) / 2 - (tyres['FWHEEL_R'][i_k] + tyres['RWHEEL_R'][i_k]) / 2,
                                   abs(hubs['FWHEEL_L'][0] - hubs['FWHEEL_R'][0])))
    R['F7'] = dict(pass_=bool(np.abs(ck - cc).max() < 5e-5 and pose_d < 0.01 and abs(pitch) < 0.5 and abs(roll) < 0.5),
                   centroid_vs_carpose_cm=float(100 * np.abs(ck - cc).max()), pose_vs_carpose_cm=float(100 * pose_d),
                   chassis_pitch_deg=float(pitch), chassis_roll_deg=float(roll), wheelbase_m=float(wb),
                   tyre_z_at_key_cm={w: float(100 * tyres[w][i_k]) for w in tyres},
                   wheel_axle_twist_removed_from_poses32_deg=twist_removed)
    # ---------------- F8: every visible-stage vertex
    under = {}
    for i in range(0, i_end + 1):
        for g in rig.order:
            v = vis_low[g][i]
            if v < -0.02 and (g not in under or 100 * v < under[g][0]): under[g] = (round(100 * float(v), 1), float(t[i]), round(float((t[i] - t_fs) * 24), 2), visible(iv, t[i]))
    worst = min(range(i_end + 1), key=lambda i: vis_who[i][0])
    lo_sole = float(soles_proxy[:i_end + 1].min()); lo_tyre = float(min(tyres[w][:i_end + 1].min() for w in tyres))
    R['F8'] = dict(pass_=bool(not under and lo_tyre >= -0.02), groups_below_minus2cm=under,
                   lowest_visible_cm=round(100 * vis_who[worst][0], 1), lowest_visible=vis_who[worst][1], lowest_visible_t=float(t[worst]),
                   lowest_visible_shot=float((t[worst] - t_fs) * 24), lowest_tyre_cm=100 * lo_tyre,
                   info_literal_lowest_proxy_sole_cm=100 * lo_sole)
    # ---------------- F9
    ig = ev['ignite']
    R['F9'] = dict(pass_=bool(t_ls < t_fs < ig <= sw + 1e-9), lower_start=t_ls, fold_start=t_fs, ignite=ig, switch_t=sw)
    # ---------------- C: continuity over the clip and across the master seam (A_Run key k-1 -> window key 0)
    Tal = np.eye(4); Tal[:2, 3] = (root[0] - rr)[:2]                  # the rebuilt run, moved onto the window's track
    pre = {g: Tal @ rb.Ms[k - 1][g] for g in rig.order}
    rot, vtx, who = continuity(Ms[:i_end + 31], t, extra_pre=pre)
    lim_v = v_c / fc.FPS + 0.10
    tt = np.concatenate([[t[0] - 1 / fc.FPS], t[:len(rot)]])[1:]
    spikes = []
    for a in range(len(rot)):
        nb = np.concatenate([rot[max(0, a - 3):a], rot[a + 1:a + 4]])
        if rot[a] > 15 and rot[a] > 2.5 * max(1e-6, float(np.median(nb))): spikes.append((round(float(tt[a]), 4), who[a], round(float(rot[a]), 1)))
    over = [(round(float(tt[a]), 4), round(float((tt[a] - t_fs) * 24), 2), who[a], round(float(rot[a]), 1)) for a in range(len(rot)) if rot[a] > 15]
    seam = dict(run_k_minus_1_to_key0_deg=float(rot[0]), key0_to_key1_deg=float(rot[1]),
                run_k_to_k1_deg=float(max(fc.ang_deg(Mrk[g][:3, :3].T @ Mrk1[g][:3, :3]) for g in rig.order)))
    R['C'] = dict(pass_=bool(not over and vtx.max() <= lim_v), no_spikes=bool(not spikes), spikes=spikes,
                  max_rot_step_deg=float(rot.max()), max_rot_at=(float(tt[int(np.argmax(rot))]), who[int(np.argmax(rot))]),
                  n_steps_over_15deg=len(over), steps_over_15deg=over[:40], max_vertex_step_m=float(vtx.max()),
                  vertex_step_limit_m=lim_v, master_seam=seam)
    out['rules'] = R
    out['summary'] = dict(
        support_peak_g=s['plan']['a_dec_g'], uniform_equivalent_g=s['plan'].get('uniform_a_g'), A20_g=1.5,
        drop_D_m=R['F3']['drop_D'], free_fall_before_fold_start_s=float(t_fs - t_ls), body_vz_at_front_contact=float(-s['plan']['v_contact']),
        tyre_contacts_shot={w: F4[w].get('contact_shot') for w in F4}, tyre_vz_24={w: F4[w].get('vz_contact_24') for w in F4},
        lowest_sole_at_fold_start_cm=float(100 * soles_vis[i_fs].min()), channels_max_deg=s['corr_max_deg'], channel_misses=s['corr_fail'],
        key_leg_offsets_deg=s.get('key_leg_offsets_deg'), knee_fold_deg=s.get('knee_fold_deg'), lead_bump_deg=s.get('lead_bump_deg'))
    return out

if __name__ == '__main__':
    res = {w: rules(w) for w in ('W_L', 'W_R')}
    json.dump(res, open(os.path.join(PD, f'rules_{VARIANT}.json'), 'w'), indent=1, default=float)
    skip = ('acc_samples_g', 'wheels', 'violations', 'soles_within_5cm_visible', 'leg_parts_within_5cm_before_rear_contact',
            'empty_samples', 'steps_over_15deg', 'spikes', 'groups_below_minus2cm', 'info_soles_within_5cm_robot_proxy')
    for w, r in res.items():
        print(f'== {w} (push {r["push"]}, variant {VARIANT})')
        for k, v in r['rules'].items():
            short = {kk: vv for kk, vv in v.items() if kk not in skip}
            print(' ', k, 'PASS' if v['pass_'] else 'FAIL', json.dumps(short, default=float)[:520])
            if k == 'F3': print('    violations', v['violations'][:6], '| soles<5cm', v['soles_within_5cm_visible'][:4], '| legs<5cm', v['leg_parts_within_5cm_before_rear_contact'][:4])
            if k == 'F4': print('    wheels', {ww: {kk: round(vv, 3) for kk, vv in d.items() if isinstance(vv, float)} for ww, d in v['wheels'].items()})
            if k == 'F8': print('    below -2 cm', v['groups_below_minus2cm'])
            if k == 'C': print('    spikes', v['spikes'][:6], '| >15', v['steps_over_15deg'][:8])
        print('  summary', json.dumps(r['summary'], default=float)[:700])
