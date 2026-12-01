#!/usr/bin/env python3
"""Lambo 2A fix: the SPEC_LAMBO 4.4 'rim strobing (35)' render check on a car_wheel_speeds render captured EVERY frame
(-rjshotevery=0.016667: the shown-rim cap divisor is 1, as in the 60 fps game). For each speed segment (car_wheel_speed:<v>)
it takes 12 consecutive frames from the middle of the segment (the side view is set by then), crops 256 px around the
rear-left hub (projected with the logged camera: car_hub_rl_*, car_cam_*), and:
  * finds the painted tyre mark (the brightest blob in the tyre annulus 0.45 .. 1.0 R; R projected from the 38 cm radius) and its
    angle about the hub, then the apparent step per frame wrapped to +-180 deg (k = 1);
  * expects the rolling direction from the car's forward axis on screen (rolling toward screen left = counter-clockwise);
  * a frame whose annulus contrast is low (max - median < 40 grey levels) counts as COVERED (the spin-blur rim is opaque there:
    the sharp rim is hidden, so it cannot strobe).
Pass per speed: every measured step turns the rolling way (never backward), none under 2 deg (standing still), or the frames
are covered by the blur rim. Also checks the logged shown angle (car_vang_rl) per frame the same way. Writes a strip
<out>/wheel_strip.jpg (4 rows x 12 crops) and <out>/wheel_crop_check.json.
Usage: wheel_crop_check.py <frames_dir> <csv> <out_dir>"""
import csv, glob, json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cam_frame

W, H, CROP, N = 1280, 720, 256, 12
R_WHEEL = 0.3804


def f(x):
    try:
        return float(x)
    except Exception:
        return float('nan')


def project(p, r):
    cam = [f(r[c]) / 100.0 for c in ('car_cam_x', 'car_cam_y', 'car_cam_z')]
    pitch, yaw, fov = f(r['car_cam_pitch']), f(r['car_cam_yaw']), f(r['car_cam_fov'])
    X, Y, Z = cam_frame.axes(pitch, yaw, 0.0)
    d = [p[i] - cam[i] for i in range(3)]
    xc = sum(a * b for a, b in zip(d, X)); yc = sum(a * b for a, b in zip(d, Y)); zc = sum(a * b for a, b in zip(d, Z))
    th = math.tan(math.radians(fov) / 2.0)
    nx = yc / (xc * th); ny = zc / (xc * th) * cam_frame.ASPECT
    return (nx + 1) / 2 * W, (1 - ny) / 2 * H, R_WHEEL / (xc * th) * W / 2


def wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def main():
    fdir, csvp, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    rows = list(csv.DictReader(open(csvp)))
    ts = np.array([f(r['t']) for r in rows])
    shots = []
    for p in sorted(glob.glob(os.path.join(fdir, '*.png'))):
        m = re.search(r'_(\d+\.\d+)\.png$', p)
        if m: shots.append((float(m.group(1)), p))
    # segments
    segs = []
    for i, r in enumerate(rows):
        for tok in r['events'].split():
            if tok.startswith('car_wheel_speed:'):
                segs.append((float(tok.split(':')[1]), i))
    ends = [i for i, r in enumerate(rows) if 'car_wheel_speed_end' in r['events'].split()]
    strip = Image.new('RGB', (CROP * N // 2, (CROP // 2 + 16) * len(segs)), (15, 15, 15))
    dr = ImageDraw.Draw(strip)
    res, ok_all = [], True
    for si, (v, i0) in enumerate(segs):
        i1 = next((e for e in ends if e > i0), len(rows) - 1)
        tm = 0.5 * (ts[i0] + ts[i1]) + 0.6          # past the 1 s camera turn
        cand = [s for s in shots if s[0] >= tm][:N]
        angs, steps, covered, contrast, logged = [], [], 0, [], []
        exp_sign = None
        for k, (t, p) in enumerate(cand):
            j = int(np.argmin(abs(ts - t)))
            r = rows[j]
            hub = [f(r[c]) / 100.0 for c in ('car_hub_rl_x', 'car_hub_rl_y', 'car_hub_rl_z')]
            cx, cy, rp = project(hub, r)
            # rolling direction on screen: the car's forward axis projected
            yaw = math.radians(f(r['yaw']))
            fx, _, _ = project([hub[0] + math.cos(yaw), hub[1] + math.sin(yaw), hub[2]], r)
            exp_sign = 1.0 if fx < cx else -1.0     # forward = screen left -> counter-clockwise (+)
            if f(r['car_vl']) < 0: exp_sign = -exp_sign
            im = Image.open(p).convert('RGB')
            box = (int(cx - CROP / 2), int(cy - CROP / 2), int(cx + CROP / 2), int(cy + CROP / 2))
            crop = im.crop(box)
            a = np.asarray(crop.convert('L'), float)
            yy, xx = np.mgrid[0:CROP, 0:CROP]
            dx, dy = xx - CROP / 2, -(yy - CROP / 2)
            rr = np.hypot(dx, dy)
            ann = (rr >= 0.45 * rp) & (rr <= 1.0 * rp)
            vals = a[ann]
            con = float(vals.max() - np.median(vals)) if vals.size else 0.0
            contrast.append(round(con, 1))
            if con < 40.0:
                covered += 1; angs.append(None)
            else:
                thr = np.median(vals) + 0.6 * con
                m = ann & (a >= thr)
                angs.append(math.degrees(math.atan2(dy[m].mean(), dx[m].mean())))
            logged.append(f(r['car_vang_rl']))
            if k < N:
                tile = crop.resize((CROP // 2, CROP // 2))
                strip.paste(tile, (k * CROP // 2, si * (CROP // 2 + 16) + 16))
        for a0, a1 in zip(angs, angs[1:]):
            if a0 is not None and a1 is not None:
                steps.append(round(wrap(a1 - a0) * (exp_sign or 1.0), 2))
        lsteps = [round(wrap(-(b - a)) , 2) for a, b in zip(logged, logged[1:])]   # spin sign -1: + = rolling forward
        back = sum(1 for x in steps if x < 0); still = sum(1 for x in steps if abs(x) < 2.0)
        lback = sum(1 for x in lsteps if x < 0); lstill = sum(1 for x in lsteps if abs(x) < 2.0)
        ok = (back == 0 and still == 0 and lback == 0 and lstill == 0) or (covered == len(cand) and lback == 0)
        ok = ok and len(cand) == N
        ok_all = ok_all and ok
        dr.text((4, si * (CROP // 2 + 16) + 2), f'{v:.0f} m/s: image steps {steps[:6]}... covered {covered}/{len(cand)} -> {"PASS" if ok else "FAIL"}', fill=(255, 255, 0))
        res.append({'speed_ms': v, 'frames': len(cand), 'image_steps_deg_forward': steps, 'covered_by_blur': covered,
                    'annulus_contrast': contrast, 'logged_shown_steps_deg_forward': lsteps, 'backward': back, 'still': still,
                    'logged_backward': lback, 'logged_still': lstill, 'pass': ok})
    strip.save(os.path.join(out, 'wheel_strip.jpg'), quality=90)
    json.dump({'segments': res, 'pass': ok_all}, open(os.path.join(out, 'wheel_crop_check.json'), 'w'), indent=1)
    for x in res:
        print(f"{x['speed_ms']:.0f} m/s: {x['frames']} frames; image steps (deg, + = rolling way) {x['image_steps_deg_forward']}; covered by the blur rim "
              f"{x['covered_by_blur']}; logged shown steps {x['logged_shown_steps_deg_forward']}; -> {'PASS' if x['pass'] else 'FAIL'}")
    print('wheel_crop_check:', 'PASS' if ok_all else 'FAIL')
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
