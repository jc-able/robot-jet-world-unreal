#!/usr/bin/env python3
"""v9 check: body sway on foot. Per run CSV: max |lean_vis| (visible lean), max |mesh roll|, |torso_roll|, and the pelvis' sideways
swing in capsule space (token p46p body y, cm: peak-to-peak per 1 s window while running > 3 m/s) - JC's P44 'swaying left and
right' item. Usage: sway_v9.py <csv> [...]"""
import csv, sys
for f in sys.argv[1:]:
    rows = list(csv.DictReader(open(f)))
    lean = rl = tr = 0.0; ys = []
    for r in rows:
        if r['mode'] not in ('0', '1'): continue
        lean = max(lean, abs(float(r['lean_vis'] or 0))); rl = max(rl, abs(float(r['roll']))); tr = max(tr, abs(float(r['torso_roll'])))
        if float(r['speed_h']) > 300:
            for e in r['events'].split():
                if e.startswith('p46p='):
                    ys.append((float(r['t']), float(e[5:].split(';')[1])))
    pp = []
    k = 0
    while k < len(ys):
        t0 = ys[k][0]; w = [y for t, y in ys[k:] if t - t0 < 1.0]
        if len(w) > 40: pp.append(max(w) - min(w))
        k += max(len(w), 1)
    print(f"{f.split('/')[-1]}: lean_vis max {lean:.1f} deg, mesh roll max {rl:.1f} deg, torso_roll max {tr:.1f} deg, "
          f"pelvis sideways swing p-p per 1 s running: " + (f"median {sorted(pp)[len(pp)//2]:.1f} cm, max {max(pp):.1f} cm ({len(pp)} windows)" if pp else 'n/a'))
