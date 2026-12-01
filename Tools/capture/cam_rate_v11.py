#!/usr/bin/env python3
"""check_v11: crash camera angular speed (yaw + pitch, 0.25 s windows) from each p47i= hit to the get-up end (crash_phase back to 0).
Usage: cam_rate_v11.py <csv> [...]"""
import csv, math, sys
for p in sys.argv[1:]:
    rows = list(csv.DictReader(open(p)))
    st = [i for i, r in enumerate(rows) if 'p47i=' in r['events']]
    for i0 in st:
        t0 = float(rows[i0]['t']); seg = []
        for r in rows[i0:]:
            t = float(r['t'])
            if t - t0 > 0.5 and str(r['crash_phase']).strip() in ('0', ''): break
            seg.append((t, float(r['cam_yaw']), float(r['cam_pitch'])))
        worst = (0, 0)
        for k, (t, y, pz) in enumerate(seg):
            for m in range(k + 1, len(seg)):
                if seg[m][0] - t >= 0.25:
                    dy = (seg[m][1] - y + 540) % 360 - 180; dp = seg[m][2] - pz
                    w = math.hypot(dy, dp) / (seg[m][0] - t)
                    if w > worst[0]: worst = (w, t - t0)
                    break
        print(f"{p.split('/')[-1]} hit t={t0:.2f}: max camera turn {worst[0]:.0f} deg/s at +{worst[1]:.2f} s (to +{seg[-1][0]-t0:.1f} s)")
