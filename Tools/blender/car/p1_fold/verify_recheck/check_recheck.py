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
FD = f'{RJ_ROOT}/Tools/blender/car/p1_fold'; sys.path.insert(0, FD)
import numpy as np, fold_core as fc
from stage_geom import StageGeom
VAR = sys.argv[1] if len(sys.argv) > 1 else 'measured'
PD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pd')
rig = fc.Rig(); SG = StageGeom(rig); G = fc.G
meta = json.load(open(os.path.join(PD, f'master_p1_{VAR}.json'))); seg = {s['name']: s for s in meta['segments']}
out = {}
for name in ('W_L', 'W_R'):
    s = seg[name]; ev = s['events']; d = np.load(os.path.join(PD, f'samples_{name}_{VAR}.npz'), allow_pickle=True)
    t = d['times']; n = len(t); Ms = [{g: d['W'][i, j] for j, g in enumerate(rig.order)} for i in range(n)]
    iv = {k: tuple(v) for k, v in s['intervals'].items()}
    vis = lambda tt: [st for st, (a, z) in iv.items() if a - 1e-9 <= tt < z - 1e-9]
    i_k = int(round(ev['car_key'] * 120)); t_fs = ev['fold_start']
    C = np.array([rig.centroid(M) for M in Ms]); z = C[:, 2]
    def low(M, st, g):
        V, Winv = SG.sets[st][g]; A = M[g] if Winv is None else M[g] @ Winv
        return float((V @ A[:3, :3].T + A[:3, 3])[:, 2].min())
    tyre = {w: np.array([rig.tyre(M, w)[2] for M in Ms]) for w in rig.wheel}
    # per key: visible-stage wheel-group lowest, sole lowest, per stage
    rows = []
    for i in range(0, min(n, i_k + 13)):
        st = vis(t[i]); r = dict(i=i, t=round(float(t[i]), 4), shot=round(float((t[i] - t_fs) * 24), 2), vis=st, cz=round(float(z[i]), 4))
        for w in rig.wheel:
            r['proxy_' + w] = round(100 * float(tyre[w][i]), 1)
            r['vis_' + w] = round(100 * min(low(Ms[i], x, w) for x in st if w in SG.sets[x]), 1) if any(w in SG.sets[x] for x in st) else None
        for sd in 'LR':
            r['sole_' + sd] = round(100 * min(low(Ms[i], x, 'FOOT_' + sd) for x in st if 'FOOT_' + sd in SG.sets[x]), 1) if any('FOOT_' + sd in SG.sets[x] for x in st) else None
        lows = {(x, g): low(Ms[i], x, g) for x in st for g in SG.sets[x]}
        kk = min(lows, key=lows.get); r['lowest'] = (kk[0] + ':' + kk[1], round(100 * lows[kk], 1))
        if '34' in SG.sets and 'UPPERARM_L' in SG.sets['34']: r['s34_UPPERARM_L'] = round(100 * low(Ms[i], '34', 'UPPERARM_L'), 1)
        rows.append(r)
    # car key: stage 32 alone
    lk = {g: round(100 * low(Ms[i_k], '32', g), 2) for g in SG.sets['32']}
    # F3 literal rule (2): 120 fps second differences, per-key class (stance sole <=5cm or tyre <=1cm, visible stage)
    sup = []
    for r in rows:
        tz = min(v for k, v in r.items() if k.startswith('vis_') and v is not None) if any(k.startswith('vis_') and v is not None for k, v in r.items()) else 1e9
        pz = min(r['proxy_' + w] for w in rig.wheel)
        sz = min(v for v in (r['sole_L'], r['sole_R']) if v is not None)
        sup.append(dict(t=r['t'], shot=r['shot'], sole_cm=sz, tyre_proxy_cm=pz, tyre_vis_cm=tz, supported=bool(sz <= 5 or pz <= 1)))
    az120 = [(round(float(t[i]), 4), round(float((z[i + 1] - 2 * z[i] + z[i - 1]) * 120 * 120 / G), 3)) for i in range(1, min(n - 1, i_k + 1))]
    vz120 = [(round(float(t[i]), 4), round(float((z[i + 1] - z[i - 1]) * 60), 3)) for i in range(1, min(n - 1, i_k + 1))]
    # unsupported keys whose 3 points are all unsupported must be ballistic
    cls = [x['supported'] for x in sup]
    bad_ball = [(az120[i - 1][0], az120[i - 1][1]) for i in range(1, min(len(cls) - 1, i_k)) if not (cls[i - 1] or cls[i] or cls[i + 1]) and abs(az120[i - 1][1] + 1) > 0.05]
    over = [(az120[i - 1][0], az120[i - 1][1]) for i in range(1, min(len(cls) - 1, i_k)) if (cls[i - 1] and cls[i] and cls[i + 1]) and az120[i - 1][1] > 1.5]
    below = [a for a in az120 if a[1] < -1.05]
    # body pitch of TORSO (forward dive) per 1/24
    out[name] = dict(events=ev, switch_t=s['switch_t'], intervals=iv, car_key_stage32_group_lowest_cm=lk,
                     rows=rows[::5], rows_contacts=[r for r in rows if 0.55 <= r['t'] <= 0.95],
                     support=sup[::5], az120_unsup_not_ballistic=bad_ball[:30], n_unsup_not_ballistic=len(bad_ball),
                     az120_sup_over_A20=over[:30], n_over=len(over), az120_below_minus_g=below[:20],
                     az120=az120[::2], vz120=vz120[::5])
json.dump(out, open(f'recheck_{VAR}.json', 'w'), indent=1, default=float)
print('ok')
