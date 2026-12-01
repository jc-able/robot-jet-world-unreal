#!/usr/bin/env python3
"""v9 check (independent of the fixers' rules): leg-region frame-difference POSE POP detector on the RENDERED frames of a run.

For every start, stop and reversal found in the run's CSV (move input from the in_mx / in_my columns, speed_h), it looks at the
rendered frames (Saved/Capture/frames_<tag>/<scenario>_<t>.png, a shot every 2nd 60 fps frame) around the event and measures,
for each consecutive pair of frames, how much the robot's LEGS change:
  * the robot is segmented by colour (its navy/blue paint against L_Test's tan checker floor: B - R > 12, B > 35, below the sky);
  * the two masks are aligned on the robot's upper body (top of the silhouette + centre of the top 40 %), so camera follow and
    capsule travel are taken out;
  * xor = changed leg pixels (lower 45 % of the silhouette box) / leg area;  gray = mean |dI| of the robot's leg pixels (0-255).
A pop is a pair whose xor is > POP_RATIO (2.0) x the median of its neighbours (+-4 pairs, the pair itself excluded, floored at
MED_FLOOR 0.08) AND > POP_MIN (0.25), i.e. one
frame where the legs jump much more than in the frames around it (a running cycle changes the legs every frame, steadily; the v8
stop snap was one pair at ~2-3x its neighbours). A glide (the pose sliding without stepping) shows as a near-zero xor while the
capsule moves; it is reported as 'still legs while moving'.
The onset of a step after still frames is NOT a pop: a candidate must also be > ADJ_RATIO x the mean of the 3 pairs after it.
Validated on the v8 renders (build 535f618): it flags all 3 known stop snaps of v8capC_start (4.80, 8.33, 11.87) and the stop after
the reversal in v8capC_rev (11.33); it does NOT catch v8's start snaps (those spread over 2 game frames into a steady walk), so
starts are also judged on the p46w weight steps and on 30 fps strips (seq_strip_v9.py).
Usage: pose_pop_v9.py <frames_dir> <csv> [--out report.txt] [--strips dir] [--pad 0.4]
  --strips writes one labelled strip per event (<= 1600 px wide) with the xor trace, for looking at the sequence.
Exit 0 = no pop, 1 = a pop found (or no frames)."""
import argparse, csv, glob, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw

POP_RATIO = 2.0
POP_MIN = 0.25
ADJ_RATIO = 1.4    # ... and > 1.4 x the mean of the 3 pairs after it (else it is the onset of a step)
MED_FLOOR = 0.08   # standing still the legs change ~0.01-0.03 per pair; dust / shadows give 0.1-0.2 blips
DS = 2   # analyse at half resolution (960x540)


def load_csv(p):
    rows = []
    for r in csv.DictReader(open(p)):
        try:
            rows.append(dict(t=float(r['t']), mode=int(r['mode']), lx=float(r['in_mx']), ly=float(r['in_my']),
                             v=float(r['speed_h']), vy=float(r['vel_yaw'] or 0), clip=r['clip']))
        except (ValueError, KeyError):
            pass
    return rows


def find_events(rows):
    ev = []
    mag = [math.hypot(r['lx'], r['ly']) for r in rows]
    for i in range(1, len(rows)):
        r, p = rows[i], rows[i - 1]
        if r['mode'] not in (0, 1):
            continue
        if mag[i] > 0.15 and mag[i - 1] <= 0.15 and p['v'] < 80:
            ev.append(('start', r['t']))
        elif mag[i] <= 0.15 and mag[i - 1] > 0.15 and p['v'] > 150:
            ev.append(('stop', r['t']))
        elif mag[i] > 0.5 and mag[i - 1] > 0.5:
            a = math.degrees(math.atan2(r['ly'], r['lx'])); b = math.degrees(math.atan2(p['ly'], p['lx']))
            d = abs((a - b + 180) % 360 - 180)
            if d > 120 and p['v'] > 300:
                ev.append(('reversal', r['t']))
    out = []
    for k, t in ev:   # merge duplicates within 0.3 s
        if out and out[-1][0] == k and t - out[-1][1] < 0.3:
            continue
        out.append((k, t))
    return out


def frames(d):
    fs = []
    for f in glob.glob(os.path.join(d, '*.png')):
        m = re.search(r'_(\d+\.\d+)\.png$', f)
        if m:
            fs.append((float(m.group(1)), f))
    return sorted(fs)


def mask_of(img):
    a = np.asarray(img.convert('RGB').reduce(DS)).astype(np.int16)
    R, B = a[..., 0], a[..., 2]
    m = (B - R > 12) & (B > 35)
    m[: int(0.10 * m.shape[0])] = False   # sky / far buildings
    g = a.mean(axis=2)
    return m, g


def box(m):
    ys, xs = np.nonzero(m)
    if len(ys) < 400:
        return None
    y0, y1 = np.percentile(ys, 0.5), np.percentile(ys, 99.5)
    x0, x1 = np.percentile(xs, 0.5), np.percentile(xs, 99.5)
    top = ys < y0 + 0.4 * (y1 - y0)
    cx = xs[top].mean() if top.any() else (x0 + x1) / 2
    return int(x0), int(y0), int(x1), int(y1), float(cx)


def pair_metric(A, B):
    (ma, ga), (mb, gb) = A, B
    ba, bb = box(ma), box(mb)
    if not ba or not bb:
        return None
    dx = int(round(bb[4] - ba[4])); dy = int(bb[1] - ba[1])
    mb2 = np.roll(np.roll(mb, -dy, axis=0), -dx, axis=1)
    gb2 = np.roll(np.roll(gb, -dy, axis=0), -dx, axis=1)
    x0, y0, x1, y1 = ba[0], ba[1], ba[2], ba[3]
    ly0 = int(y0 + 0.55 * (y1 - y0))
    la = ma[ly0:y1 + 1, x0:x1 + 1]; lb = mb2[ly0:y1 + 1, x0:x1 + 1]
    area = max(la.sum(), lb.sum(), 1)
    xor = float((la ^ lb).sum()) / area
    u = la | lb
    gray = float(np.abs(ga[ly0:y1 + 1, x0:x1 + 1] - gb2[ly0:y1 + 1, x0:x1 + 1])[u].mean()) if u.any() else 0.0
    return xor, gray, (x0, ly0, x1, y1)


def analyse(fr, t0, t1):
    sel = [(t, f) for t, f in fr if t0 <= t <= t1]
    data = [(t, f, mask_of(Image.open(f))) for t, f in sel]
    out = []
    for i in range(1, len(data)):
        m = pair_metric(data[i - 1][2], data[i][2])
        out.append((data[i - 1][0], data[i][0], m, data[i][1]))
    return out, [d[:2] for d in data]


def score(pairs):
    xs = [p[2][0] if p[2] else None for p in pairs]
    res = []
    for i, p in enumerate(pairs):
        if xs[i] is None:
            res.append(None); continue
        nb = [xs[k] for k in range(max(0, i - 4), min(len(xs), i + 5)) if k != i and xs[k] is not None]
        med = float(np.median(nb)) if nb else xs[i]
        fol = [xs[k] for k in range(i + 1, min(len(xs), i + 4)) if xs[k] is not None]
        r = xs[i] / max(med, MED_FLOOR)
        # the onset of sustained motion after still frames is not a pop: a pop also stands out from the 3 pairs AFTER it
        if fol and xs[i] <= ADJ_RATIO * (sum(fol) / len(fol)):
            r = min(r, POP_RATIO * 0.999)
        res.append((xs[i], med, r))
    return res


def strip(path, kind, tev, data, pairs, sc, maxw=1600):
    sel = [d for d in data if tev - 0.2 <= d[0] <= tev + 1.6][::2][:12]
    if not sel:
        return
    tw = maxw // 6; th = int(tw * 1.25)
    rows = math.ceil(len(sel) / 6)
    img = Image.new('RGB', (maxw, rows * (th + 18) + 90), (20, 20, 20))
    dr = ImageDraw.Draw(img)
    for k, (t, f) in enumerate(sel):
        im = Image.open(f).convert('RGB')
        m, _ = mask_of(im); b = box(m)
        if b:
            x0, y0, x1, y1 = [v * DS for v in b[:4]]
            cxp = (x0 + x1) // 2; h = (y1 - y0) * 1.15; w = h / 1.25
            crop = im.crop((int(cxp - w / 2), int(y0 - 0.07 * h), int(cxp + w / 2), int(y0 + h)))
        else:
            crop = im
        crop = crop.resize((tw, th))
        x = (k % 6) * tw; y = (k // 6) * (th + 18)
        img.paste(crop, (x, y)); dr.text((x + 4, y + th + 2), f"t {t:.2f}", fill=(255, 255, 0))
    # xor trace
    y0 = rows * (th + 18) + 8; H = 70
    ts = [(p[1], s) for p, s in zip(pairs, sc) if s and tev - 0.4 <= p[1] <= tev + 2.2]
    if ts:
        tmin, tmax = ts[0][0], ts[-1][0]
        vmax = max(0.3, max(s[0] for _, s in ts))
        for t, s in ts:
            x = int(10 + (t - tmin) / max(tmax - tmin, 0.01) * (maxw - 20))
            hh = int(s[0] / vmax * H)
            col = (255, 60, 60) if s[2] > POP_RATIO and s[0] > POP_MIN else (120, 200, 255)
            dr.line([(x, y0 + H), (x, y0 + H - hh)], fill=col, width=3)
        dr.text((10, y0 - 2), f"{kind} @ {tev:.2f}: leg xor per frame pair (red = pop), max {vmax:.2f}", fill=(255, 255, 255))
    img.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('frames'); ap.add_argument('csv')
    ap.add_argument('--out'); ap.add_argument('--strips'); ap.add_argument('--pad', type=float, default=0.4)
    ap.add_argument('--events', help='override: kind@t,kind@t')
    a = ap.parse_args()
    fr = frames(a.frames)
    rows = load_csv(a.csv)
    evs = [(e.split('@')[0], float(e.split('@')[1])) for e in a.events.split(',')] if a.events else find_events(rows)
    lines = [f"pose_pop_v9 {a.frames} ({len(fr)} frames) csv {os.path.basename(a.csv)}: {len(evs)} events"]
    if not fr:
        lines.append('NO FRAMES'); print('\n'.join(lines)); return 1
    bad = 0
    for kind, t in evs:
        span = {'start': (a.pad, 1.6), 'stop': (a.pad, 2.4), 'reversal': (a.pad, 1.8)}.get(kind, (a.pad, 2.0))
        pairs, data = analyse(fr, t - span[0], t + span[1])
        sc = score(pairs)
        pops = [(p[1], s) for p, s in zip(pairs, sc) if s and s[2] > POP_RATIO and s[0] > POP_MIN]
        vals = [s for s in sc if s]
        mx = max(vals, key=lambda s: s[2]) if vals else None
        # glide: legs nearly still while the capsule moves > 1 m/s
        rv = {round(r['t'], 2): r['v'] for r in rows}
        glide = [p[1] for p, s in zip(pairs, sc) if s and s[0] < 0.015 and rv.get(round(p[1], 2), 0) > 100]
        tag = 'POP' if pops else 'ok'
        bad += bool(pops)
        lines.append(f"  {kind:8s} t={t:6.2f}: {len(pairs)} pairs, max ratio {mx[2]:.2f} (xor {mx[0]:.3f} vs median {mx[1]:.3f})"
                     f" -> {tag}" + (" " + ", ".join(f"{tt:.2f} (xor {s[0]:.2f} = {s[2]:.1f}x)" for tt, s in pops) if pops else '')
                     + (f"; still legs while moving at {len(glide)} pairs" if glide else '') if mx else f"  {kind} t={t:.2f}: no robot found")
        if a.strips:
            os.makedirs(a.strips, exist_ok=True)
            strip(os.path.join(a.strips, f"{os.path.basename(a.csv)[:-4]}_{kind}_{t:.2f}.png"), kind, t, data, pairs, sc)
    lines.append(f"RESULT {'POP FOUND' if bad else 'no pop'} ({bad} of {len(evs)} events)")
    txt = '\n'.join(lines); print(txt)
    if a.out:
        open(a.out, 'a').write(txt + '\n')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
