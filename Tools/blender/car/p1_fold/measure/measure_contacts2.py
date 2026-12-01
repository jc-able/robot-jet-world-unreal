"""P1 tyre contact read on fold_a_ground (side panel). The clip has no floor (subject centred), so 'contact' is read
relative to the silhouette: FRONT contact = first frame from which the front tyre's bottom (silhouette bottom in the
tyre's columns) is the lowest point of the body ahead of the trailing legs AND stays within TOL px of the final
front-rear support line; REAR contact = first frame from which the rear tyre bottom stays within TOL px of the front tyre
bottom (the car's own axle line). Tyre x tracked from the dark-blob table (measure_contacts.py) and the frames by eye."""
import numpy as np, json, sys
S = np.load(sys.argv[1])['side']; blobs = json.load(open(sys.argv[2])); OUT = sys.argv[3]
TOL = 3
def track(lo, hi, wmin, wmax, default):
    xs = {}
    last = default
    for f in range(130, 194):
        c = [b for b in blobs.get(str(f), {}).get('blobs', []) if lo <= b['x'] <= hi and wmin <= b['w'] <= wmax and b['fill'] >= 0.44]
        if c: last = c[0]['x']
        xs[f] = last
    return xs
FX = {f: 510 + (527 - 510) * min(max((f - 138) / (175 - 138), 0), 1) for f in range(130, 194)}   # front hub x (eye + final blob 527)
RX = track(660, 770, 60, 115, 700.0)
rows = []
for f in range(130, 194):
    m = S[f-1]
    def bot(x): 
        cols = m[:, int(x) - 12:int(x) + 13]
        return int(np.nonzero(cols.any(1))[0].max())
    fb, rb = bot(FX[f]), bot(RX[f]); sb = int(np.nonzero(m.any(1))[0].max())
    # lowest point of the body ahead of the rear hub (excludes the trailing legs behind the rear wheel)
    ahead = m[:, :int(RX[f]) + 45]
    sb_ahead = int(np.nonzero(ahead.any(1))[0].max())
    rows.append(dict(f=f, t=round((f - 1) / 24, 4), fx=round(FX[f]), rx=round(RX[f]), front_bot=fb, rear_bot=rb, sil_bot=sb, sil_bot_ahead=sb_ahead, rear_minus_front=rb - fb))
def first_stays(cond):
    for i, r in enumerate(rows):
        if all(cond(q) for q in rows[i:]): return r['f']
front = first_stays(lambda r: r['sil_bot_ahead'] - r['front_bot'] <= TOL)
rear = first_stays(lambda r: abs(r['rear_bot'] - r['front_bot']) <= TOL)
res = dict(rule=__doc__, tol_px=TOL, px_per_m=392.5 / 4.891, front_contact_frame_1based=front, rear_contact_frame_1based=rear,
           front_t=(front - 1) / 24, rear_t=(rear - 1) / 24, gap_frames=rear - front, gap_s=(rear - front) / 24, rows=rows)
json.dump(res, open(OUT, 'w'), indent=1)
for r in rows: print(r)
print('FRONT', front, 'REAR', rear, 'gap', rear - front)
