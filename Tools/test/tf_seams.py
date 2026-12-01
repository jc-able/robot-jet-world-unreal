#!/usr/bin/env python3
"""Lambo finish (transforms role, item 1): the seam step at the run <-> fold / unfold clip switches of rjlog CSVs: the visible
centroid's frame step outside the range of its two neighbouring frame steps (cm; a velocity change at the switch - the fold's hop,
the roll's touchdown - stays inside that range, a position jump does not). Usage: tf_seams.py <csv> [...]"""
import csv, math, sys
MODES = {'0': 'Robot', '2': 'Fold', '5': 'Unfold', '7': 'Land', '10': 'Drive', '6': 'Fall'}
for p in sys.argv[1:]:
    rows = list(csv.DictReader(open(p)))
    C = [(float(r['cx']), float(r['cy']), float(r['cz'])) for r in rows]
    out = []
    for i in range(2, len(rows) - 1):
        a, b = rows[i - 1], rows[i]
        if (a['mode'], b['mode']) in (('0', '2'), ('5', '0'), ('5', '7')) or (a['mode'] == b['mode'] == '5' and a['clip'] != b['clip']):
            s0 = [C[i - 1][k] - C[i - 2][k] for k in range(3)]
            s1 = [C[i][k] - C[i - 1][k] for k in range(3)]
            s2 = [C[i + 1][k] - C[i][k] for k in range(3)]
            # the step outside the range of its two neighbours (a velocity change at the switch - the hop's take-off, the roll's
            # touchdown - keeps the step inside that range; a position jump does not)
            d = math.sqrt(sum(max(0.0, s1[k] - max(s0[k], s2[k]), min(s0[k], s2[k]) - s1[k]) ** 2 for k in range(3)))
            out.append(f"t {float(b['t']):.3f} {MODES.get(a['mode'], a['mode'])}->{MODES.get(b['mode'], b['mode'])} {a['clip']}->{b['clip']} {d:.2f} cm")
    print(p.split('/')[-1], '; '.join(out) if out else 'no seams')
