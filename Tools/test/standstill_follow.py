#!/usr/bin/env python3
"""m2: camera follow after inputs started from (near) rest: time until the camera yaw is within 15 deg of the velocity.
Usage: standstill_follow.py <probe.csv>"""
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1])))
prev = None
for i, r in enumerate(rows):
    m = (float(r['in_mx']), float(r['in_my']))
    if prev == (0.0, 0.0) and m != (0.0, 0.0) and float(r['speed_h']) < 400 and float(r['t']) > 1:
        t0 = float(r['t']); turn = abs((float(r['cam_yaw']) + {(0.0, -1.0): 180, (-1.0, 0.0): -90, (1.0, 0.0): 90}.get(m, 0) - float(r['vel_yaw']) + 540) % 360 - 180)
        res = None
        for rr in rows[i + 18:i + 600]:
            d = abs((float(rr['cam_yaw']) - float(rr['vel_yaw']) + 540) % 360 - 180)
            if d < 15 and float(rr['speed_h']) > 300: res = float(rr['t']) - t0; break
        print(f"t={t0:.2f} input {m} (turn {turn:.0f} deg from facing): camera behind within 15 deg after {res if res is None else round(res, 2)} s")
    prev = m
