#!/usr/bin/env python3
"""v10 check (after the P46 repair): per-finding numbers from a render / headless CSV.
Usage: v10_metrics.py <csv> [--t0 T --t1 T]
Prints: clip timeline around falls (FallPose holds / FallLoop), fast body turns on foot (pivots: rate, duration, speed dip,
clip), aim body-turn steps, melee camera swing rates, punch braking (speed drop per frame, clip_t holds), get-up handovers,
run torso roll, jet guns (fire frames, shots, hits, kills), HP trace (min, regen slope)."""
import csv
import math
import sys


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def wrap(a):
    while a > 180:
        a -= 360
    while a < -180:
        a += 360
    return a


args = sys.argv[1:]
t0, t1 = -1e9, 1e9
if '--t0' in args:
    t0 = float(args[args.index('--t0') + 1])
if '--t1' in args:
    t1 = float(args[args.index('--t1') + 1])
rows = [r for r in csv.DictReader(open(args[0])) if t0 <= f(r['t']) <= t1]
n = len(rows)
T = [f(r['t']) for r in rows]
M = [int(f(r['mode'])) for r in rows]
C = [r['clip'] for r in rows]
print(f"== {args[0].split('/')[-1]}  rows {n}  t {T[0]:.2f}-{T[-1]:.2f}")

# ---- clip segments (on-foot / fall / land / crash modes)
segs = []
for i in range(n):
    key = (C[i], M[i])
    if not segs or segs[-1][0] != key:
        segs.append([key, T[i], T[i]])
    else:
        segs[-1][2] = T[i]

# ---- falls: FallPose holds and FallLoop spans inside each mode-6 run
print("-- falls (mode 6 runs > 0.3 s): clip spans")
i = 0
while i < n:
    if M[i] == 6:
        j = i
        while j + 1 < n and M[j + 1] == 6:
            j += 1
        if T[j] - T[i] > 0.3:
            spans = []
            for k in range(max(0, i - 1), min(n, j + 2)):
                if not spans or spans[-1][0] != C[k]:
                    spans.append([C[k], T[k], T[k]])
                else:
                    spans[-1][2] = T[k]
            fp = max([s[2] - s[1] for s in spans if s[0] == 'A_FallPose'] or [0])
            print(f"  fall {T[i]:.2f}-{T[j]:.2f} ({T[j]-T[i]:.2f} s) longest A_FallPose {fp:.2f} s : " +
                  ' | '.join(f"{s[0]} {s[1]:.2f}-{s[2]:.2f}" for s in spans))
        i = j + 1
    else:
        i += 1

# ---- fast body turns on foot (yaw rate > 300 deg/s over >= 2 frames)
print("-- fast body turns on foot (> 300 deg/s)")
i = 1
while i < n:
    dt = max(1e-4, T[i] - T[i - 1])
    rate = abs(wrap(f(rows[i]['yaw']) - f(rows[i - 1]['yaw']))) / dt
    if M[i] in (0, 1, 7) and M[i - 1] in (0, 1, 7) and rate > 300:
        j = i
        while j + 1 < n and M[j + 1] in (0, 1, 7) and \
                abs(wrap(f(rows[j + 1]['yaw']) - f(rows[j]['yaw']))) / max(1e-4, T[j + 1] - T[j]) > 150:
            j += 1
        tot = sum(wrap(f(rows[k]['yaw']) - f(rows[k - 1]['yaw'])) for k in range(i, j + 1))
        mx = max(abs(wrap(f(rows[k]['yaw']) - f(rows[k - 1]['yaw']))) / max(1e-4, T[k] - T[k - 1]) for k in range(i, j + 1))
        spmin = min(f(rows[k]['speed_h']) for k in range(max(0, i - 15), min(n, j + 15)))
        clips = sorted(set(C[k] for k in range(i, j + 1)))
        print(f"  {T[i-1]:.2f}-{T[j]:.2f} ({T[j]-T[i-1]:.2f} s) turn {tot:+.0f} deg, peak {mx:.0f} deg/s, min speed nearby "
              f"{spmin/100:.1f} m/s, clips {','.join(clips)}")
        i = j + 1
    else:
        i += 1

# ---- aim body turn: per-frame yaw steps while aiming on foot and the camera turns
aim = [k for k in range(1, n) if f(rows[k]['aim']) > 0 and M[k] in (0, 1)]
if aim:
    steps = [abs(wrap(f(rows[k]['yaw']) - f(rows[k - 1]['yaw']))) for k in aim]
    camr = [abs(wrap(f(rows[k]['cam_yaw']) - f(rows[k - 1]['cam_yaw']))) for k in aim]
    holds = sum(1 for s, c in zip(steps, camr) if s < 0.05 and c > 1.0)
    turning = sum(1 for c in camr if c > 1.0)
    print(f"-- aim on foot: {len(aim)} frames, max body yaw step {max(steps):.1f} deg/frame, frames with the camera turning "
          f"> 1 deg/frame {turning}, of those the body held still {holds}")

# ---- melee camera swing
mel = [k for k in range(1, n) if f(rows[k]['melee_step']) > 0]
if mel:
    a, b = max(1, mel[0] - 30), min(n - 1, mel[-1] + 120)
    rates = [(abs(wrap(f(rows[k]['cam_yaw']) - f(rows[k - 1]['cam_yaw']))) / max(1e-4, T[k] - T[k - 1]), T[k])
             for k in range(a, b + 1)]
    pk = max(rates)
    print(f"-- melee {T[mel[0]]:.2f}-{T[mel[-1]]:.2f}: camera yaw peak {pk[0]:.0f} deg/s at {pk[1]:.2f} (window "
          f"{T[a]:.2f}-{T[b]:.2f})")
    # running punch braking
    k0 = mel[0]
    drops = [(f(rows[k - 1]['speed_h']) - f(rows[k]['speed_h']), T[k]) for k in range(max(1, k0 - 10), min(n, k0 + 40))]
    print(f"   speed at melee start {f(rows[k0]['speed_h'])/100:.1f} m/s (prev 10 frames max "
          f"{max(f(rows[k]['speed_h']) for k in range(max(0, k0-10), k0+1))/100:.1f}), max drop per frame "
          f"{max(drops)[0]:.0f} cm/s at {max(drops)[1]:.2f}")
    # melee step changes
    ch = [(T[k], rows[k - 1]['melee_step'], rows[k]['melee_step']) for k in range(1, n) if rows[k]['melee_step'] != rows[k - 1]['melee_step']]
    print("   melee_step changes: " + ' '.join(f"{t:.2f}:{x}->{y}" for t, x, y in ch[:20]))

# ---- clip_t holds on locomotion clips while moving > 3 m/s (frozen run)
hold = []
k = 1
while k < n:
    if C[k] in ('A_Run', 'A_Walk') and C[k] == C[k - 1] and f(rows[k]['clip_t']) == f(rows[k - 1]['clip_t']):
        j = k
        while j + 1 < n and C[j + 1] == C[k] and f(rows[j + 1]['clip_t']) == f(rows[k]['clip_t']):
            j += 1
        if T[j] - T[k - 1] >= 0.1:
            hold.append((T[k - 1], T[j], C[k], f(rows[k]['clip_t'])))
        k = j + 1
    else:
        k += 1
if hold:
    print("-- locomotion clip_t frozen >= 0.1 s: " + '; '.join(f"{a:.2f}-{b:.2f} {c} @{d:.2f}" for a, b, c, d in hold[:10]))

# ---- get-up handovers
for k in range(1, n):
    if C[k - 1].startswith('A_GetUp') and not C[k].startswith('A_GetUp'):
        w = [abs(wrap(f(rows[j]['yaw']) - f(rows[j - 1]['yaw']))) / max(1e-4, T[j] - T[j - 1]) for j in range(k, min(n, k + 40))]
        pw = rows[k]['events']
        import re
        m = re.search(r'p46w=([^ ]+)', pw)
        print(f"-- get-up handover {T[k]:.2f}: {C[k-1]} (ct {f(rows[k-1]['clip_t']):.2f}) -> {C[k]} (ct {f(rows[k]['clip_t']):.2f}),"
              f" yaw rate peak next 0.67 s {max(w):.0f} deg/s, mode {M[k-1]}->{M[k]}, p46w {m.group(1) if m else '-'}")

# ---- run torso roll
tr = [f(rows[k]['torso_roll']) for k in range(n) if C[k] == 'A_Run' and M[k] in (0, 1) and f(rows[k]['speed_h']) > 800]
if tr:
    print(f"-- A_Run torso_roll ({len(tr)} frames > 8 m/s): min {min(tr):.1f} max {max(tr):.1f} deg; lean_vis max "
          f"{max(abs(f(rows[k]['lean_vis'])) for k in range(n)):.1f}")

# ---- jet guns, combat
jet = [k for k in range(n) if M[k] in (3, 4)]
if 'fire' in rows[0]:
    fire_jet = sum(1 for k in jet if f(rows[k]['fire']) > 0)
    first_fire = next((T[k] for k in jet if f(rows[k]['fire']) > 0), None)
    print(f"-- jet rows {len(jet)}, jet firing frames {fire_jet}, first jet fire {first_fire}, shots end {rows[-1]['shots']}, "
          f"hits end {rows[-1]['hits']}, kills end {rows[-1]['kills']}, enemies_alive min "
          f"{min(int(f(r['enemies_alive'])) for r in rows)}")
    hp = [f(r['hp']) for r in rows]
    kmin = hp.index(min(hp))
    print(f"-- HP start {hp[0]:.0f} min {hp[kmin]:.0f} at {T[kmin]:.2f} end {hp[-1]:.0f}; HP drops "
          f"{sum(1 for k in range(1, n) if hp[k] < hp[k-1] - 0.5)}")
    # regen slope: longest rising run
    best = (0, 0, 0)
    k = 1
    while k < n:
        if hp[k] > hp[k - 1] + 1e-3:
            j = k
            while j + 1 < n and hp[j + 1] > hp[j] + 1e-3:
                j += 1
            if T[j] - T[k - 1] > best[0]:
                best = (T[j] - T[k - 1], T[k - 1], (hp[j] - hp[k - 1]) / max(1e-3, T[j] - T[k - 1]))
            k = j + 1
        else:
            k += 1
    if best[0] > 0:
        print(f"   longest regen run {best[1]:.2f} for {best[0]:.2f} s at {best[2]:.1f} HP/s")
    # jet hp drops (for the "falling apart" frames)
    drops = [T[k] for k in jet if k > 0 and hp[k] < hp[k - 1] - 0.5]
    if drops:
        print("   HP drops while a jet: " + ' '.join(f"{t:.2f}" for t in drops[:30]))
