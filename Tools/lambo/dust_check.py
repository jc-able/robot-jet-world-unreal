#!/usr/bin/env python3
"""Lambo 2B repair 2 / 3 (lead D52: crash dust never hides the car for more than ~0.5 s): an IMAGE check on a rendered crash run.

v2 (2B repair 3, recheck_2b2 problem 5: crash_30 read 0.59 s 'hidden' with the car in plain view in every frame):
  * the body colour covers the LIT faces too: the proxy's Miami blue in any light is a cyan hue, b - r > 45, g - r > 30, g > 90 and
    b > 100 (v1's g > 120, b > 120, r < 90 missed the sunlit top face, r ~ 100-140, of the raised body); the L_Test / L_World sky
    (grey-blue, g - r < 25), the dust (beige), the ground and the HUD (white, lime) all fail it;
  * the count is taken per unit of the camera's view of the car: pixels x (d / 10 m)^2, d = the logged camera (car_cam_x/y/z) to
    the car centre (cx, cy, cz) on the row nearest the frame (a body twice as far covers a quarter of the pixels);
  * the reference is the body LEVEL: the median over the 0.5 s before the crash hit (the car_crash token's row: the car drives
    on its wheels at the chase camera). A level car seen from behind shows its smallest face (2.4 x 1.3 m against 4.8 x 2.4 m from
    above or 4.8 x 1.3 m from the side), so a tumbling body in view never reads lower than it would level;
  * a frame under 30 % of the reference is HIDDEN; the longest hidden stretch after the first touchdown (car_crash_td) must be
    <= 0.5 s. Exit 0 pass, 1 fail (the gate uses it), 2 = no crash / no frames.
Writes <out>/<tag>_dust.json. Usage: dust_check.py <frames_dir> <csv> <out_dir>"""
import csv, glob, json, math, os, re, sys
import numpy as np
from PIL import Image


def body_px(path):
    a = np.asarray(Image.open(path).convert('RGB')).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return int(((b - r > 45) & (g - r > 30) & (g > 90) & (b > 100)).sum())


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float('nan')


def main():
    fdir, csvp, out = sys.argv[1], sys.argv[2], sys.argv[3]
    rows = list(csv.DictReader(open(csvp)))
    tag = os.path.basename(csvp)[:-4]
    tc = [f(r['t']) for r in rows if 'car_crash:' in r['events']]
    ttd = [f(r['t']) for r in rows if 'car_crash_td:' in r['events']]
    tend = [f(r['t']) for r in rows if 'car_crash_end:' in r['events']]
    if not tc or not ttd:
        print(f'{tag}: no crash'); return 2
    ts = np.array([f(r['t']) for r in rows])

    def dist_at(t):
        r = rows[int(np.argmin(np.abs(ts - t)))]
        c = (f(r.get('car_cam_x')), f(r.get('car_cam_y')), f(r.get('car_cam_z')))
        p = (f(r.get('cx')), f(r.get('cy')), f(r.get('cz')))
        d = math.dist(c, p) / 100.0
        return d if math.isfinite(d) and d > 0.5 else float('nan')

    shots = []
    for p in sorted(glob.glob(os.path.join(fdir, '*.png'))):
        m = re.search(r'_(\d+\.\d+)\.png$', p)
        if m: shots.append((float(m.group(1)), p))
    if not shots:
        print(f'{tag}: no frames'); return 2
    t0, t1 = tc[0] - 0.6, (tend[0] + 1.0 if tend else 1e9)
    cnt = []
    for t, p in shots:
        if t < t0 or t > t1: continue
        n = body_px(p); d = dist_at(t)
        cnt.append((round(t, 3), n, round(d, 3), n * (d / 10.0) ** 2 if math.isfinite(d) else float('nan')))
    ref = [c[3] for c in cnt if tc[0] - 0.5 <= c[0] < tc[0] and math.isfinite(c[3])]
    refm = float(np.median(ref)) if ref else float('nan')
    longest, run0, hid = 0.0, None, []
    for t, n, d, nn in cnt:
        if t < ttd[0]: continue
        h = (not math.isfinite(nn)) or nn < 0.3 * refm
        if h:
            hid.append(t)
            if run0 is None: run0 = t
            longest = max(longest, t - run0)
        else:
            run0 = None
    step = float(np.median(np.diff([c[0] for c in cnt]))) if len(cnt) > 1 else 0.0
    longest = longest + step if hid else 0.0
    ok = math.isfinite(refm) and longest <= 0.5
    json.dump({'version': 2, 'ref_norm_px': refm, 'ref_rows': len(ref), 'hit_t': tc[0], 'touchdown_t': ttd[0], 'longest_hidden_s': longest,
               'hidden_frames': hid, 'counts_t_px_dist_norm': cnt, 'pass': ok}, open(os.path.join(out, f'{tag}_dust.json'), 'w'))
    print(f'{tag}: dust v2: reference {refm:.0f} body px x (d / 10 m)^2 (level, the 0.5 s before the hit {tc[0]:.2f} s, {len(ref)} frames); '
          f'frames under 30 % after the touchdown {ttd[0]:.2f} s: {len(hid)}; longest hidden stretch {longest:.2f} s (<= 0.5) -> {"PASS" if ok else "FAIL"}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
