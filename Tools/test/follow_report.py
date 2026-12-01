#!/usr/bin/env python3
"""Drone-follow report for held-input probes (brief m1fix 1): per held-input segment, the camera-to-velocity yaw angle
over time and the time until the camera is behind the velocity (|angle| <= 15 deg and staying there).
Usage: follow_report.py <probe.csv> [--json out.json]   (needs the cam_yaw / vel_yaw columns of the v2 log)"""
import csv, json, math, sys

def norm(a):
    return (a + 180.0) % 360.0 - 180.0

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    out = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    if out in args: args.remove(out)
    rows = list(csv.DictReader(open(args[0])))
    for r in rows:
        for k in ('t', 'speed_h', 'cam_yaw', 'vel_yaw', 'in_mx', 'in_my', 'in_lx', 'in_ly', 'lean_vis'):
            r[k] = float(r.get(k) or 0.0)
        r['mode'] = int(r['mode'])
    # segments: consecutive frames with the same (rounded) stick input and the same form (robot modes vs jet)
    segs = []; cur = None
    for r in rows:
        form = 'jet' if r['mode'] in (3, 4) else 'robot'
        key = (form, round(r['in_mx'], 1), round(r['in_my'], 1), abs(r['in_lx']) > 0.01)
        if cur is None or key != cur['key'] or r['t'] - cur['rows'][-1]['t'] > 0.1:
            cur = {'key': key, 'rows': []}; segs.append(cur)
        cur['rows'].append(r)
    report = []
    print(f"{'t0':>6} {'form':5} {'input':>12} {'dur':>5}  angle(cam - velocity) at 0/0.5/1/1.5/2/3/4 s       behind@  max|lean|")
    for s in segs:
        rs = s['rows']; t0 = rs[0]['t']; dur = rs[-1]['t'] - t0
        form, mx, my, look = s['key']
        if dur < 1.0 or (mx == 0 and my == 0 and not look): continue
        def ang_at(dt):
            best = min(rs, key=lambda r: abs(r['t'] - t0 - dt))
            if abs(best['t'] - t0 - dt) > 0.05: return None
            return norm(best['cam_yaw'] - best['vel_yaw']) if best['speed_h'] > 200 or form == 'jet' else None
        samples = [ang_at(d) for d in (0, 0.5, 1, 1.5, 2, 3, 4)]
        behind = None
        for k, r in enumerate(rs):
            if (r['speed_h'] > 200 or form == 'jet') and all(abs(norm(x['cam_yaw'] - x['vel_yaw'])) <= 15 for x in rs[k:] if x['speed_h'] > 200 or form == 'jet'):
                behind = r['t'] - t0; break
        lean = max(abs(r['lean_vis']) for r in rs)
        fmt = lambda v: '   -  ' if v is None else f"{v:6.1f}"
        print(f"{t0:6.2f} {form:5} {('look' if look else f'({mx:+.1f},{my:+.1f})'):>12} {dur:5.1f}  " + ' '.join(fmt(v) for v in samples)
              + f"   {('%.2f s' % behind) if behind is not None else 'never':>7}  {lean:5.1f}")
        report.append({'t0': t0, 'form': form, 'input': [mx, my], 'look': look, 'dur': dur, 'angle_at': dict(zip(['0', '0.5', '1', '1.5', '2', '3', '4'], samples)),
                       'behind_after_s': behind, 'max_lean_vis': lean})
    if out: json.dump(report, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main()
