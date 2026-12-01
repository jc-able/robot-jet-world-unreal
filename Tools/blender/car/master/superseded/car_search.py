"""car_search.py (lambo_p10) - search the fold window on the REAL stages: every candidate is built (car_build) and measured
by clip_rules_car.check (COMP skipped in the search, run on the final clips). The search is NOT truncated: every grid point
is built and checked. Winner = the SHORTEST window passing every rule; if none passes, the best by (number of failed rules,
total normalised violation, window length) - reported as "no passing window on this chain".
Grid (window = fold_start -> car key): intermediate stride st (R1 stance, flight, L1 stance, flight keys) or none; SW stance
keys before the front touch d_sw; rolling half n_roll keys; lab frame at the front touch LF; key drop below f101 z_drop;
warp slope at the front touch m1f. Deterministic order."""
import os, sys, json, time, itertools
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import car_build as cb
import clip_rules_car as cr

GRID = dict(st=[(), (20, 8, 20, 6), (24, 6, 24, 6)], d_sw=[12, 18, 26], n_roll=[24, 36, 48], LF=[46.0, 52.0, 58.0],
            z_drop=[0.0, 0.2], m1f=[0.3])
QUICK = dict(st=[(20, 8, 20, 6)], d_sw=[18], n_roll=[36], LF=[52.0], z_drop=[0.2], m1f=[0.3])
RULES = ('F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'SLIDE')


def violation(R):
    v = 0.0
    v += R['F3']['n_fail'] + R['F3']['n_sole_fail'] * 0.2
    v += max(0, -2 - R['F8']['min_cm']) / 5
    v += sum((d['drift_cm'] or 50) for d in R['F10']['stances'] if (d['drift_cm'] or 50) > 2) / 10
    v += R['F11']['n_rot_over'] * 0.2 + R['F11']['n_vert_over'] * 0.05
    f4 = R['F4']
    v += sum(t['n_off'] for t in f4['tyres'].values()) * 0.2 + sum(max(0, (t['approach_vz_max'] or 9) - 2) for t in f4['tyres'].values())
    v += 0 if f4.get('order_front_first') else 3
    return v


def evaluate(E, P):
    B = cb.FoldBuilder(E, P)
    clip = cb.build_fold(B, passes=4)
    meta = cb.fold_meta(clip, E)
    R = cr.check(cb.clip_dict(clip, meta), E.CG, E.run, comp=False)
    fails = [k for k in RULES if k in R['summary'] and not R['summary'][k]]
    return dict(P={k: (list(v) if isinstance(v, tuple) else v) for k, v in P.items()}, window_s=round(B.Tw, 4), fails=fails,
                n_fail=len(fails), viol=round(violation(R), 3), peak_g=R['F3']['peak_supported_g'], F8=R['F8']['min_cm'],
                F10=[d['drift_cm'] for d in R['F10']['stances']], tyres={w: (t['contact_key'], t['n_off'], t['approach_vz_max']) for w, t in R['F4']['tyres'].items()},
                F11=(R['F11']['n_rot_over'], R['F11']['n_vert_over']), F3=(R['F3']['n_fail'], R['F3']['n_sole_fail']))


def run(npz, out, mode='full'):
    path = os.path.join(out, 'search.json')
    if mode == 'none' and os.path.exists(path):
        return json.load(open(path))
    E = cb.Env(npz)
    grid = GRID if mode == 'full' else QUICK
    keys = list(grid)
    rows = []; t0 = time.time()
    prev = {}
    if os.path.exists(path + '.partial'):
        for r in json.load(open(path + '.partial')):
            prev[json.dumps(r['P'], sort_keys=True)] = r
    for i, vals in enumerate(itertools.product(*[grid[k] for k in keys])):
        P = dict(zip(keys, vals))
        kk = json.dumps({k: (list(v) if isinstance(v, tuple) else v) for k, v in P.items()}, sort_keys=True)
        if kk in prev:
            rows.append(prev[kk]); continue
        try:
            r = evaluate(E, P)
        except Exception as e:
            r = dict(P={k: (list(v) if isinstance(v, tuple) else v) for k, v in P.items()}, error=repr(e)[:200], n_fail=99, viol=1e9, window_s=9)
        rows.append(r)
        if i % 10 == 0:
            json.dump(rows, open(path + '.partial', 'w'), default=float)
            print('search', i, round(time.time() - t0), 's', r.get('n_fail'), r.get('viol'), r.get('window_s'), flush=True)
    ok = [r for r in rows if r['n_fail'] == 0]
    best = min(ok, key=lambda r: r['window_s']) if ok else min(rows, key=lambda r: (r['n_fail'], r['viol'], r['window_s']))
    res = dict(mode=mode, n=len(rows), n_pass=len(ok), passing=bool(ok), best=best, rows=rows, seconds=round(time.time() - t0, 1))
    json.dump(res, open(path, 'w'), indent=1, default=float)
    return res


if __name__ == '__main__':
    r = run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'full')
    print(json.dumps(r['best'], default=float))
