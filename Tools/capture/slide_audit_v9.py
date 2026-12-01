#!/usr/bin/env python3
"""v9 check: planted-foot slide on a run's CSV with NO exemptions (rule 24 reports pivots / landing / roll / punch contacts instead
of failing them; this lists every contact so the exemptions can be judged).
Feet = token p46f (world FOOT_L / FOOT_R of the evaluated pose), heights = token p46p (capsule space). A foot is down while its
capsule-space z is within 12 cm of the 3rd percentile of that foot's on-foot heights (rule 24's definition). Each down interval on
foot (modes 0, 1, 7) prints its horizontal travel (max distance from where it landed; net = end - start, rule 24's measure), the clip(s), the speed at its start and the fastest body turn inside it.
Usage: slide_audit_v9.py <csv> [--t0 --t1] [--min 15]"""
import argparse, csv, math


def tok(ev, k):
    for e in ev.split():
        if e.startswith(k + '='):
            try:
                return [float(x) for x in e.split('=', 1)[1].split(';')]
            except ValueError:
                return None
    return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('csv'); ap.add_argument('--t0', type=float, default=0)
    ap.add_argument('--t1', type=float, default=1e9); ap.add_argument('--min', type=float, default=15)
    a = ap.parse_args()
    rows = []
    for r in csv.DictReader(open(a.csv)):
        t = float(r['t'])
        if not (a.t0 <= t <= a.t1):
            continue
        rows.append(dict(t=t, mode=int(r['mode']), clip=r['clip'], v=float(r['speed_h']), yaw=float(r['yaw']),
                         P=tok(r['events'], 'p46p'), F=tok(r['events'], 'p46f'), ev=r['events']))
    out = []; worst = {'loco': (0, None), 'all': (0, None)}; n = 0
    for fi, name in ((1, 'L'), (2, 'R')):
        hs = sorted(r['P'][fi * 3 + 2] for r in rows if r['P'] and r['mode'] in (0, 1, 7))
        if not hs:
            print('no p46p tokens'); return
        ref = hs[int(0.03 * len(hs))]
        seg = None
        for i, r in enumerate(rows + [None]):
            down = r is not None and r['P'] and r['F'] and r['mode'] in (0, 1, 7) and 'teleport' not in r['ev'] \
                and r['P'][fi * 3 + 2] <= ref + 12
            if down:
                p = r['F'][fi * 3: fi * 3 + 3]
                if seg is not None and math.hypot(p[0] - seg['p1'][0], p[1] - seg['p1'][1]) > 300:
                    seg = None   # spawn / teleport inside a contact: start over
                if seg is None:
                    seg = dict(t0=r['t'], p0=p, t1=r['t'], p1=p, v=r['v'], clips={r['clip']}, turn=0.0, maxd=0.0, py=r['yaw'], pt=r['t'])
                else:
                    dy = abs((r['yaw'] - seg['py'] + 180) % 360 - 180); dt = max(r['t'] - seg['pt'], 1e-3)
                    seg['turn'] = max(seg['turn'], dy / dt); seg['py'] = r['yaw']; seg['pt'] = r['t']
                    seg['t1'] = r['t']; seg['p1'] = p; seg['clips'].add(r['clip'])
                    seg['maxd'] = max(seg['maxd'], math.hypot(p[0] - seg['p0'][0], p[1] - seg['p0'][1]))
            elif seg is not None:
                n += 1
                d = seg['maxd']
                loco = seg['clips'] <= {'A_Idle', 'A_Walk', 'A_Run'}
                for k in ('all',) + (('loco',) if loco else ()):
                    if d > worst[k][0]:
                        worst[k] = (d, f"foot {name} {seg['t0']:.2f}-{seg['t1']:.2f}")
                if d > a.min:
                    out.append((seg['t0'], f"foot {name} down {seg['t0']:6.2f}-{seg['t1']:6.2f} slid {d:5.0f} cm (net {math.hypot(seg['p1'][0] - seg['p0'][0], seg['p1'][1] - seg['p0'][1]):4.0f})  v0 {seg['v'] / 100:5.1f} m/s"
                                f"  turn<= {seg['turn']:4.0f} deg/s  {'LOCO ' if loco else ''}{'/'.join(sorted(seg['clips']))}"))
                seg = None
    for _, l in sorted(out):
        print(l)
    print(f"{n} contacts; worst locomotion {worst['loco'][0]:.1f} cm ({worst['loco'][1]}); worst any {worst['all'][0]:.1f} cm ({worst['all'][1]});"
          f" {sum(1 for _ in out)} over {a.min:.0f} cm")


if __name__ == '__main__':
    main()
