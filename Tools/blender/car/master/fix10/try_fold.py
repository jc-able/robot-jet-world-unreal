import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, time, json, math, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, clip_rules_car as cr, master_core as mc
t0 = time.time()
npz = sys.argv[1]; side = sys.argv[2]; kw = {}
for a in sys.argv[3:]:
    k, v = a.split('='); kw[k] = float(v) if v.replace('.', '', 1).replace('-', '', 1).isdigit() else v
E = fj.Env(npz, f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
clip = (fj.build_fold_tuned(E, side, iters=int(kw.pop("iters")), target=0.95, **kw) if "iters" in kw else fj.build_fold(E, side, **kw))
for r_ in fj.carriers(E)[1]: print('CARRY', r_); i = clip['info']; n = clip['n']
print('off', clip['info'].get('robot_end_off_m'), clip['info'].get('steps_sum_m'), clip['info'].get('f11_feedback'))
print('built', round(time.time() - t0, 1), 's n', n, 'k_to', i['k_to'], 'meets', i['meets_k'], 't_join_leg', round(i['t_join_leg'] - i['t_to'], 3), 't_join_arm', round(i['t_join_arm'] - i['t_to'], 3), flush=True)
r = cr.step_series(E, clip, max(i['k_td'], 1), n - 1)
top = sorted([(round(float(r[k]), 2), k) for k in range(n)], reverse=True)[:8]
print('F11 worst', top, 'over1', int((r > 1).sum()), round(time.time() - t0, 1), flush=True)
P = cr.Poser(clip, C)
keys = list(range(i['k_to'], n, 3)) + [km + d for (_, _, km) in clip['meets_k'] for d in (-2, -1, 0, 1, 2)]
g = cr.comp_gate(P, E.CG, sorted(set(k for k in keys if k < n)))
fa = sorted(g['fails_all'], key=lambda f: -f['excess_cm'])
print('COMP literal fails', len(fa), round(time.time() - t0, 1))
for f in fa[:14]:
    print('  k', f['k'], 't+', round((f['k'] - i['k_to']) / 120, 3), 'L', round(float(clip['L'][f['k']]), 2), 'st', f['stage'], f['groups'], f['parts'][:4], 'gap', f['gap_cm'], 'ex', f['excess_cm'])
print('ground', cr.ground_check(P, range(n)))
agg = {}
for f in fa:
    kk = (f['stage'], tuple(f['groups']), tuple(f['parts'][:3]))
    a = agg.setdefault(kk, [0, 0, 9e9, 0]); a[0] += 1; a[1] = max(a[1], f['excess_cm']); a[2] = min(a[2], f['k']); a[3] = max(a[3], f['k'])
for kk, a in sorted(agg.items(), key=lambda x: -x[1][1]):
    print('  AGG', kk, 'n', a[0], 'worst', a[1], 'k', a[2], '-', a[3])
