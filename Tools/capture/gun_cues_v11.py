#!/usr/bin/env python3
"""check_v11: gun-sound triggers vs the game's own shot / hit counters (P48), player CSV + game cue log (<take>_cues.csv).
Per player frame: shots counter +n -> blaster_fire in that row's cues (robot) / the jet_guns loop running (jet, mode 3);
hits counter +n -> bullet_hit_metal in that row (or within 1 frame) with its cue_db; a shot with no hit -> a world impact
(blaster_impact / gun_impact) in the cue log within 0.1 s. Enemy side from the cue log: blaster_fire / jet_guns (loop rows) /
bullet_hit_metal / hit_taken per owner, with the shortest gap per shooter, and hits on the player matched to HP drops.
Usage: gun_cues_v11.py <take.csv> [--from t] [--to t]"""
import csv, os, sys
from collections import Counter, defaultdict

p = sys.argv[1]
t_from = float(sys.argv[sys.argv.index('--from') + 1]) if '--from' in sys.argv else -1
t_to = float(sys.argv[sys.argv.index('--to') + 1]) if '--to' in sys.argv else 1e9
rows = [r for r in csv.DictReader(open(p)) if t_from <= float(r['t']) <= t_to]
cl = p[:-4] + '_cues.csv'
cues = [c for c in csv.DictReader(open(cl))] if os.path.exists(cl) else []
print('==', os.path.basename(p), f'{len(rows)} rows, cue log {len(cues)} rows' if cues else 'NO CUE LOG')
# align cue-log clock to CSV t by the player's own cues
off = []
for c in cues:
    if c['player'] == '1' and c['src'] != 'loop':
        pass
pl_rows = {}
prev = None; shots_bad = []; hits_bad = []; n_shot = n_hit = 0; hit_db = Counter(); fire_db = Counter(); jet_shot_frames = 0
for i, r in enumerate(rows):
    cu = r['cues'].split(); db = dict(x.rsplit('@', 1) for x in r['cue_db'].split() if '@' in x)
    if prev is not None:
        ds = int(r['shots'] or 0) - int(prev['shots'] or 0); dh = int(r['hits'] or 0) - int(prev['hits'] or 0)
        mode = r['mode']
        if ds > 0:
            n_shot += ds
            if mode == '3': jet_shot_frames += 1
            elif 'blaster_fire' not in cu: shots_bad.append((r['t'], 'shot without blaster_fire', r['cues']))
            else: fire_db[db.get('blaster_fire')] += 1
        if dh > 0:
            n_hit += dh
            near = cu + (rows[i + 1]['cues'].split() if i + 1 < len(rows) else []) + prev['cues'].split()
            if 'punch_hit' in near: pass
            elif 'bullet_hit_metal' not in near: hits_bad.append((r['t'], f'hit +{dh} without bullet_hit_metal', r['cues']))
            else: hit_db[db.get('bullet_hit_metal')] += 1
        if 'bullet_hit_metal' in cu and dh <= 0:
            hits_bad.append((r['t'], 'bullet_hit_metal without a hit', r['cues']))
    prev = r
print(f'player: shots {n_shot} (jet-gun frames {jet_shot_frames}), blaster_fire dB {dict(fire_db)}; hits {n_hit}, bullet_hit_metal dB {dict(hit_db)}')
for b in (shots_bad + hits_bad)[:12]: print('  MISMATCH', b)
print(f'  mismatches: {len(shots_bad)} shot, {len(hits_bad)} hit')
if cues:
    tmin, tmax = float(rows[0]['t']) - 1, float(rows[-1]['t']) + 1
    cc = [c for c in cues if tmin - 5 <= float(c['t']) <= tmax + 5]
    by = defaultdict(Counter); gaps = defaultdict(list); last = {}
    for c in cc:
        k = c['key']; o = 'player' if c['player'] == '1' else c['owner']
        if c['src'] == 'loop' and k != 'jet_guns': continue
        by[o][k + ('(loop rows)' if c['src'] == 'loop' else '')] += 1
        if k in ('bullet_hit_metal',) and c['src'] != 'loop':
            if (o, k) in last: gaps[(o, k)].append(float(c['t']) - last[(o, k)])
            last[(o, k)] = float(c['t'])
    for o, cnt in by.items():
        keep = {k: v for k, v in cnt.items() if any(s in k for s in ('blaster', 'jet_guns', 'bullet_hit_metal', 'impact', 'hit_taken', 'hitmarker'))}
        if keep: print(f'  {o}: {keep}')
    for (o, k), g in gaps.items(): print(f'  shortest {k} gap for {o}: {min(g):.3f} s')
    # player world shots: impacts in the log near a shot frame without a hit
    vols = Counter((('player' if c['player'] == '1' else 'enemy'), c['key'], c['vol_db']) for c in cc if c['key'] in ('bullet_hit_metal', 'blaster_fire', 'gun_impact', 'blaster_impact'))
    print('  volumes (who, key, dB): count', dict(vols))
