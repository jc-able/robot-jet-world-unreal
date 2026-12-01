#!/usr/bin/env python3
"""Lambo 2A fix: an IMAGE check of the chase framing on a rendered car run (beside rule 39f, which projects the car's box from the
logged camera). Every 5th captured frame after the first second: the lowest row of the proxy's cyan (Miami blue) body, as a
fraction of the frame height above the bottom edge; a frame whose body touches the bottom edge (within 3 px) is CUT (check_2a's
edge_check.py criterion). Prints the worst margin with the speed at that frame and writes <out>/<tag>_edge.json.
Usage: frame_edge_check.py <frames_dir> <csv> <out_dir>"""
import csv, glob, json, os, re, sys
import numpy as np
from PIL import Image


def main():
    fdir, csvp, out = sys.argv[1], sys.argv[2], sys.argv[3]
    rows = list(csv.DictReader(open(csvp)))
    ts = np.array([float(r['t']) for r in rows])
    shots = []
    for p in sorted(glob.glob(os.path.join(fdir, '*.png'))):
        m = re.search(r'_(\d+\.\d+)\.png$', p)
        if m: shots.append((float(m.group(1)), p))
    res, cut, worst = [], 0, (9.0, None, None)
    for k, (t, p) in enumerate(shots):
        if k % 5 or t < 1.0:
            continue
        a = np.asarray(Image.open(p).convert('RGB')).astype(int)
        H = a.shape[0]
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        cyan = (g > 120) & (b > 120) & (r < 90)
        rc = np.where(cyan.sum(1) > 20)[0]
        if not len(rc):
            continue
        low = int(rc.max())
        marg = (H - 1 - low) / H
        j = int(np.argmin(abs(ts - t)))
        v = float(rows[j]['speed_h']) / 100.0
        if low >= H - 3: cut += 1
        if marg < worst[0]: worst = (marg, round(t, 2), round(v, 2))
        res.append((round(t, 2), round(v, 2), round(marg, 4)))
    tag = os.path.basename(csvp)[:-4]
    json.dump({'frames': len(res), 'cut': cut, 'worst_margin': worst[0], 'worst_t': worst[1], 'worst_speed_ms': worst[2], 'samples': res},
              open(os.path.join(out, f'{tag}_edge.json'), 'w'))
    print(f'{tag}: {len(res)} sampled frames; body touching the bottom edge: {cut}; lowest body row worst {worst[0]:.3f} of the frame '
          f'height above the bottom (t {worst[1]} s, {worst[2]} m/s)')
    return 0 if cut == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
