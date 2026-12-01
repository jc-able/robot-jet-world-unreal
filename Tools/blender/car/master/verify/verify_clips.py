"""P10 checker scratch: re-run clip_rules_car.check on the DELIVERED clips (npz on disk) and re-derive the physics and
the tuck/run numbers independently from the geometry (visible vertices, bridged centroid recomputed from visibility).

    python3 verify_clips.py <clips_dir> <chain_npz> <out_json> [--no-comp]
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, os, json, math
sys.dont_write_bytecode = True
MASTER = f'{RJ_ROOT}/Tools/blender/car/master'
sys.path.insert(0, MASTER)
import numpy as np
import fold_jump as fj
import clip_rules_car as cr
import master_core as mc
import chainlib as cl

G = cl.G; H = cl.H; DT = 1.0 / 120
clips_dir, npz, out_json = sys.argv[1:4]
COMP = '--no-comp' not in sys.argv
JET = f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'
E = fj.Env(npz, JET)
C = E.C


def load(name):
    d = np.load(os.path.join(clips_dir, name + '.npz'), allow_pickle=False)
    c = {k: d[k] for k in d.files if k != 'meta'}
    m = json.loads(str(d['meta']))
    c['name'] = m['name']; c['info'] = m['info']; c['meets_k'] = [tuple(x) for x in m['meets_k']]
    c['n'] = len(c['root'])
    c['stages'] = [set(C.stage[np.where(c['vis'][k])[0]].tolist()) for k in range(c['n'])]
    for k in ('Pt', 'Pq', 'Ps'):
        c[k] = c[k].astype(float)
    return c


def jround(o):
    if isinstance(o, dict):
        return {str(k): jround(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jround(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return round(float(o), 4)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return jround(o.tolist())
    return o


def group_low(P, k, gname, sub=2):
    idx = np.array([j for j in P.vis_idx(k) if C.gnames[C.pg[j]] == gname], int)
    if len(idx) == 0:
        return None
    vs = P.verts(k, idx, sub)
    V = np.concatenate(vs)
    return V


def limb_dirs(c, k):
    R, p = mc.group_world(C, c['Gt'][k], c['Gq'][k])
    out = {}
    for s in 'LR':
        th = R[C.gi['THIGH_' + s]] @ (c['Gt'][k, C.gi['SHIN_' + s]] / np.linalg.norm(c['Gt'][k, C.gi['SHIN_' + s]]))
        sh = R[C.gi['SHIN_' + s]] @ (c['Gt'][k, C.gi['FOOT_' + s]] / np.linalg.norm(c['Gt'][k, C.gi['FOOT_' + s]]))
        ua = R[C.gi['UPPERARM_' + s]] @ (c['Gt'][k, C.gi['FOREARM_' + s]] / np.linalg.norm(c['Gt'][k, C.gi['FOREARM_' + s]]))
        fa = R[C.gi['FOREARM_' + s]] @ (c['Gt'][k, C.gi['HAND_' + s]] / np.linalg.norm(c['Gt'][k, C.gi['HAND_' + s]]))
        RT = R[C.gi['TORSO']]
        out[s] = dict(knee=math.degrees(math.acos(np.clip(th @ sh, -1, 1))),
                      elbow=math.degrees(math.acos(np.clip(ua @ fa, -1, 1))),
                      thigh_T=RT.T @ th, uarm_T=RT.T @ ua)
    return out, R


def analyse(name, kind):
    c = load(name); n = c['n']; P = cr.Poser(c, C)
    res = dict(name=name, n=n, dur_s=(n - 1) * DT)
    # 1. bridged centroid recomputed from visibility (rules' own bridged()) vs stored
    cb2, ov, steps, act = cr.bridged(P)
    res['bridged_recomputed_vs_stored_max_cm'] = float(np.abs(cb2 - c['bridged']).max() * 100)
    res['swaps'] = [dict(old=a, new=b, k_on=k0, k_off=k1, k_meet=km, t_meet=km * DT,
                         raw_centroid_step_cm=np.round(s * 100, 1).tolist(), raw_step_norm_cm=float(np.linalg.norm(s) * 100))
                    for (a, b, k0, k1, km), s in zip(ov, steps)]
    cb = c['bridged']
    # 2. rules re-run in process
    R = cr.check(E, c, kind, comp=COMP)
    res['rules_summary'] = R['summary']
    res['rules'] = {k: ({a: b for a, b in v.items() if a not in ('fails_all', 'design')} if isinstance(v, dict) else v)
                    for k, v in R.items() if k != 'summary'}
    # 3. per key geometry
    lowest = np.zeros(n); footL = np.zeros(n); footR = np.zeros(n); fyL = np.zeros(n); fyR = np.zeros(n)
    wheel_low = np.full(n, np.nan)
    for k in range(n):
        idx = P.vis_idx(k)
        vs = P.verts(k, idx, 3)
        lowest[k] = min(v[:, 2].min() for v in vs)
        for s, arr, ay in (('L', footL, fyL), ('R', footR, fyR)):
            V = group_low(P, k, 'FOOT_' + s, 3)
            arr[k] = V[:, 2].min() if V is not None else np.nan
            ay[k] = (-(V[:, 1].mean() - cb[k, 1])) if V is not None else np.nan      # forward (+) of the centroid, m
        ws = [group_low(P, k, w, 3) for w in fj.WHEELS]
        ws = [w for w in ws if w is not None]
        if ws:
            wheel_low[k] = min(w[:, 2].min() for w in ws)
    res['lowest_vertex_min_cm'] = float(lowest.min() * 100)
    vb = np.diff(cb, axis=0) / DT
    az = np.diff(cb, 2, axis=0)[:, 2] / DT ** 2
    res['root_speed'] = float(np.linalg.norm(np.diff(c['root'][:, :2], axis=0), axis=1).mean() / DT)
    res['centroid_hspeed_min_max'] = [float(np.linalg.norm(vb[:, :2], axis=1).min()), float(np.linalg.norm(vb[:, :2], axis=1).max())]
    # per key F11 ratio series
    ser = cr.step_series(E, c, 1, n - 1)
    res['f11_series_top'] = sorted([(round(float(ser[k]), 3), k, round(k * DT, 3)) for k in range(n)], reverse=True)[:12]
    res['f11_keys_over_1'] = int((ser > 1.0).sum())
    # limb kinematics
    kin = [limb_dirs(c, k)[0] for k in range(n)]
    if kind == 'fold':
        i = c['info']; side = i['side']; o = 'R' if side == 'L' else 'L'
        push = footL if side == 'L' else footR
        # toe-off from geometry: last key the push foot is within 2 cm of the road, after its touchdown
        on = np.where(push < 0.02)[0]
        k_to_geo = int(on.max()) if len(on) else -1
        k_td_geo = int(on.min()) if len(on) else -1
        res['toeoff_geo'] = dict(k_td=k_td_geo, k_to=k_to_geo, t_to=k_to_geo * DT, declared_k_to=i['k_to'], declared_t_to=i['t_to'])
        k_to = i['k_to']
        # stance accelerations (bridged centroid)
        Fst = az[k_td_geo:k_to] + G
        res['push'] = dict(stance_s=(k_to - k_td_geo) * DT, peak_ground_g=float(Fst.max() / G), mean_ground_g=float(Fst.mean() / G),
                           min_ground_g=float(Fst.min() / G), vz_takeoff=float((cb[k_to + 1, 2] - cb[k_to - 1, 2]) / (2 * DT)))
        # air: fit a parabola to the bridged centroid z over the air keys
        ka = np.arange(k_to, n); t = ka * DT
        A = np.vstack([t * t, t, np.ones_like(t)]).T
        coef, *_ = np.linalg.lstsq(A, cb[ka, 2], rcond=None)
        g_fit = -2 * coef[0]
        t_ap = -coef[1] / (2 * coef[0]); z_ap = np.polyval(coef, t_ap)
        # touchdown: tyre bottoms reach z 0; centroid-to-tyre-bottom offset at the last key (car complete, rigid)
        off = cb[-1, 2] - wheel_low[-1]
        disc = coef[1] ** 2 - 4 * coef[0] * (coef[2] - off)
        t_td = (-coef[1] - math.sqrt(disc)) / (2 * coef[0])
        vz_td = 2 * coef[0] * t_td + coef[1]
        res['air'] = dict(g_fit=float(g_fit), apex_t=float(t_ap), apex_centroid_m=float(z_ap), centroid_on_wheels_m=float(off),
                          drop_apex_to_landing_m=float(z_ap - off), touchdown_t=float(t_td), airtime_s=float(t_td - k_to_geo * DT),
                          landing_vz=float(-vz_td), switch_t=(n - 1) * DT, margin_s=float(t_td - (n - 1) * DT),
                          margin_frames24=float((t_td - (n - 1) * DT) * 24), tyre_bottom_at_switch_m=float(wheel_low[-1]),
                          apex_tyre_bottom_m=float(z_ap - off))
        # tuck: knee / elbow / thigh angles over time from toe-off
        rows = []
        for k in list(range(max(k_to - 12, 0), min(k_to + 61, n), 3)) + [n - 1]:
            kk = kin[k]
            rows.append(dict(k=k, t_after_to=round((k - k_to) * DT, 3),
                             kneeL=round(kk['L']['knee'], 1), kneeR=round(kk['R']['knee'], 1),
                             elbowL=round(kk['L']['elbow'], 1), elbowR=round(kk['R']['elbow'], 1),
                             thighL_fwd=round(float(-kk['L']['thigh_T'][1]), 2), thighR_fwd=round(float(-kk['R']['thigh_T'][1]), 2),
                             thighL_T=np.round(kk['L']['thigh_T'], 2).tolist(), thighR_T=np.round(kk['R']['thigh_T'], 2).tolist(),
                             uarmL_T=np.round(kk['L']['uarm_T'], 2).tolist(), uarmR_T=np.round(kk['R']['uarm_T'], 2).tolist(),
                             footL_z_cm=round(float(footL[k] * 100), 1), footR_z_cm=round(float(footR[k] * 100), 1),
                             footL_fwd_m=round(float(fyL[k]), 2), footR_fwd_m=round(float(fyR[k]), 2)))
        res['tuck_table'] = rows
        # limb angular speeds relative to the torso per key after toe-off: when do they settle?
        Rs = [mc.group_world(C, c['Gt'][k], c['Gq'][k])[0] for k in range(n)]
        sp = {}
        for g in ('THIGH_L', 'SHIN_L', 'THIGH_R', 'SHIN_R', 'UPPERARM_L', 'FOREARM_L', 'UPPERARM_R', 'FOREARM_R'):
            gi = C.gi[g]; iT = C.gi['TORSO']
            rel = [Rs[k][iT].T @ Rs[k][gi] for k in range(n)]
            w = np.array([0] + [cl.rot_angle_deg(rel[k - 1], rel[k]) for k in range(1, n)])     # deg per key
            tot = np.array([cl.rot_angle_deg(rel[k_to], rel[k]) for k in range(n)])
            sp[g] = dict(deg_per_key_max_after_to=float(w[k_to:].max()), k_max=int(k_to + np.argmax(w[k_to:])),
                         angle_from_toeoff_at=[(round((k - k_to) * DT, 3), round(float(tot[k]), 1)) for k in
                                               range(k_to, min(n, k_to + 73), 6)],
                         total_deg_path_after_02s=float(w[k_to + 24:].sum()))
        res['limb_rel_torso'] = sp
        # feet fore-aft swing after toe-off (running = alternating fore/aft)
        res['feet_fwd_after_to'] = [(round((k - k_to) * DT, 3), round(float(fyL[k]), 2), round(float(fyR[k]), 2),
                                     round(float(footL[k]), 2), round(float(footR[k]), 2)) for k in range(k_to, n, 6)]
    else:
        i = c['info']
        res['unfold'] = dict(lowest_vertex_series=[(round(k * DT, 3), round(float(lowest[k] * 100), 1)) for k in range(0, n, 6)],
                             az_g_series=[(round((k + 1) * DT, 3), round(float(az[k] / G), 2)) for k in range(0, n - 2, 6)],
                             wheel_low=[(round(k * DT, 3), round(float(wheel_low[k] * 100), 1)) for k in range(0, n, 6) if not np.isnan(wheel_low[k])],
                             feet=[(round(k * DT, 3), round(float(footL[k] * 100), 1), round(float(footR[k] * 100), 1)) for k in range(0, n, 6)],
                             centroid_z=[(round(k * DT, 3), round(float(cb[k, 2]), 3)) for k in range(0, n, 6)])
    return res


out = {}
names = [a for a in sys.argv[4:] if not a.startswith('--')] or ['A_FoldDrive_L', 'A_FoldDrive_R', 'A_UnfoldRun_R', 'A_UnfoldRun_L']
for nm in names:
    kind = 'fold' if 'Fold' in nm else 'unfold'
    print('==', nm, flush=True)
    out[nm] = analyse(nm, kind)
    print(json.dumps(jround(out[nm]['rules_summary'])), flush=True)
    json.dump(jround(out), open(out_json, 'w'), indent=1)
print('DONE')
