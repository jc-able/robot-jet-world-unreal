"""verifier scratch: literal F3 classification per sample, tyre/sole/leg heights, hood depth, foot slide, per-shot-frame tyre speeds"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, json, math, numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/p1_fold')
import fold_core as fc
rig = fc.Rig(); G = fc.G
PD = f'{RJ_ROOT}/Tools/blender/car/p1_fold/verify/pd'
VAR = sys.argv[1] if len(sys.argv) > 1 else 'measured'
meta = json.load(open(f'{PD}/master_p1_{VAR}.json')); seg = {s['name']: s for s in meta['segments']}
legs = ['THIGH_L','THIGH_R','SHIN_L','SHIN_R','FOOT_L','FOOT_R','RWHEEL_L','RWHEEL_R']
out = {}
for W in ('W_L', 'W_R'):
    s = seg[W]; ev = s['events']
    d = np.load(f'{PD}/samples_{W}_{VAR}.npz', allow_pickle=True); t = d['times']; n = len(t)
    Ms = [{g: d['W'][i, j] for j, g in enumerate(rig.order)} for i in range(n)]
    C = np.array([rig.centroid(M) for M in Ms])
    ty = {w: np.array([rig.tyre(M, w)[2] for M in Ms]) for w in rig.wheel}
    hub = {w: np.array([rig.tyre(M, w)[0] for M in Ms]) for w in rig.wheel}
    so = np.array([[rig.lowest(M, 'FOOT_' + sd) for sd in 'LR'] for M in Ms])
    lowg = {g: np.array([rig.lowest(M, g) for M in Ms]) for g in rig.order}
    i_k = int(round(ev['car_key'] * 120)); i24 = np.arange(0, i_k + 1, 5)
    h = 1 / 24
    z = C[:, 2]
    # literal per-sample support (sample i1 only)
    rows = []
    for a in range(1, len(i24) - 1):
        i0, i1, i2 = i24[a-1], i24[a], i24[a+1]
        az = (z[i2] - 2*z[i1] + z[i0]) / h / h / G
        tmin = min(ty[w][i1] for w in ty); smin = so[i1].min()
        sup1 = tmin <= 0.01 or smin <= 0.05
        sup3 = any((min(ty[w][i] for w in ty) <= 0.01 or so[i].min() <= 0.05) for i in (i0, i1, i2))
        flag = ''
        if az < -1.05: flag += ' BELOW-g'
        if not sup1 and abs(az + 1) > 0.05: flag += ' NOT-BALLISTIC(literal)'
        if sup1 and az > 1.5: flag += ' >1.5g'
        rows.append((round(float(t[i1]), 4), round(float(az), 3), bool(sup1), bool(sup3), round(100*float(tmin), 1), round(100*float(smin), 1), flag))
    # leg parts (non-FOOT) within 5 cm before the rear contact; all leg groups
    t_rc = 0.9
    leg_low = [(round(float(t[i]),4), g, round(100*float(lowg[g][i]),1)) for i in i24 if ev['lower_start'] + 2*h < t[i] < t_rc for g in legs if lowg[g][i] < 0.05]
    # max heights of soles in window, and timing
    i_fs = int(round(ev['fold_start']*120))
    sole_max = float(so[i_fs:i_k+1].max()); i_sm = i_fs + int(np.argmax(so[i_fs:i_k+1].max(1)))
    # hood / any group lowest per shot frame
    groups_under = {}
    for i in range(0, i_k + 1):
        for g in rig.order:
            if lowg[g][i] < -0.02:
                groups_under.setdefault(g, [1e9, None])
                if lowg[g][i] < groups_under[g][0]: groups_under[g] = [round(100*float(lowg[g][i]),1), round(float(t[i]),4)]
    # per-shot-frame tyre hub speeds in the window (1/24 s differences), and max per-120fps
    tyre_v24 = {w: [] for w in ty}
    for a in range(len(i24) - 1):
        i0, i1 = i24[a], i24[a+1]
        if t[i0] < ev['fold_start'] - 1e-9: continue
        for w in ty:
            v = (hub[w][i1] - hub[w][i0]) / h - (C[i1] - C[i0]) / h * np.array([1,1,0])   # relative to the moving root (xy carrier removed)
            tyre_v24[w].append((round(float(t[i1]),4), round(float(np.linalg.norm(v)),2), round(float((ty[w][i1]-ty[w][i0])/h),2)))
    # foot slide: planted foot world xy drift while its sole <= 1 cm (clip start .. lower_start)
    slide = {}
    for sd in 'LR':
        idx = [i for i in range(n) if t[i] <= ev['lower_start'] + 1e-9 and so[i]['LR'.index(sd)] <= 0.01]
        if idx:
            P = np.array([Ms[i]['FOOT_' + sd][:3, 3] + Ms[i]['FOOT_' + sd][:3,:3] @ rig.leg[sd]['toe'] for i in idx])
            slide[sd] = dict(n=len(idx), t0=round(float(t[idx[0]]),4), t1=round(float(t[idx[-1]]),4), toe_xy_drift_cm=round(100*float(np.linalg.norm(P[:, :2] - P[0, :2], axis=1).max()),2))
    # body pitch: TORSO forward axis angle below horizontal
    pitch = []
    for i in i24:
        if t[i] < ev['fold_start'] - 1e-9: continue
        f = Ms[i]['TORSO'][:3,:3] @ np.array([0,-1.0,0]); up = Ms[i]['TORSO'][:3,:3] @ np.array([0,0,1.0])
        pitch.append((round(float(t[i]),4), round(math.degrees(math.atan2(-up[1], up[2])),1)))
    out[W] = dict(f3_rows=rows, leg_parts_within_5cm_before_rear_contact=leg_low[:20], n_leg_low=len(leg_low),
                  sole_max_in_window_cm=round(100*sole_max,1), sole_max_t=round(float(t[i_sm]),4), c_at_sole_max=round(float(z[i_sm]),3),
                  groups_under_minus2cm=groups_under, tyre_v24=tyre_v24, foot_slide=slide, torso_pitch_deg=pitch)
json.dump(out, open(f'{RJ_ROOT}/Tools/blender/car/p1_fold/verify/extra_{VAR}.json', 'w'), indent=1)
for W, o in out.items():
    print('==', W)
    for r in o['f3_rows']:
        if r[6] or r[2] != r[3]: print('  F3 row', r)
    print('  leg parts <5cm before rear contact:', o['n_leg_low'], o['leg_parts_within_5cm_before_rear_contact'][:8])
    print('  sole max in window', o['sole_max_in_window_cm'], 'at', o['sole_max_t'], 'centroid z', o['c_at_sole_max'])
    print('  groups under -2cm', o['groups_under_minus2cm'])
    print('  foot slide', o['foot_slide'])
    print('  torso pitch', o['torso_pitch_deg'])
    for w, v in o['tyre_v24'].items(): print('  ', w, v)
