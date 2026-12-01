#!/usr/bin/env python3
"""p46 capture check (v8): planted-foot slide on a RENDER run's CSV (bot tokens c_fl / c_fr = foot bone world x;y;z; only
control scenarios log them). A foot counts as down while its z is within 12 cm of its lowest z in [t0, t1]; prints every
down interval whose horizontal travel exceeds 15 cm (heel-to-toe roll gives ~20-50 cm at a 20 m/s run contact).
Usage: foot_slide_v8.py <csv> <t0> <t1>      (headless -nullrhi poses are not refreshed every frame: use render runs)"""
import csv, math, sys
f, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
rows = list(csv.DictReader(open(f)))
def fp(r, k):
    for e in r['events'].split():
        if e.startswith(k + '='):
            try: return [float(x) for x in e.split('=')[1].split(';')]
            except ValueError: return None
for k in ('c_fl', 'c_fr'):
    pts = [(float(r['t']), fp(r, k), float(r['speed_h'])) for r in rows if t0 <= float(r['t']) <= t1]
    pts = [p for p in pts if p[1]]
    if not pts: print(k, 'no foot tokens'); continue
    zmin = min(p[1][2] for p in pts); seg = None
    for t, p, v in pts + [(None, None, 0)]:
        down = p is not None and p[2] <= zmin + 12
        if down and seg is None: seg = [t, p, t, p, v]
        elif down: seg[2], seg[3] = t, p
        elif seg is not None:
            d = math.hypot(seg[3][0] - seg[1][0], seg[3][1] - seg[1][1])
            if d > 15: print(f"{k} down {seg[0]:.2f}-{seg[2]:.2f} slid {d:.0f} cm (speed at start {seg[4] / 100:.1f} m/s)")
            seg = None
