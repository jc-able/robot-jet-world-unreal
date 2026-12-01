from rv import *
c = json.load(open(AU+"/cues.json"))
x = dec(W+c["loops"]["jet_guns"]["wav"]); n = len(x)
for lo in (None, 200, 1000):
    e, m = env(bp(x, lo, None) if lo else x, 1.0); ed = db(e); ed2 = np.concatenate([ed, ed])
    rows = []
    for i in range(48):
        c0 = 40 + i*50   # expected onset ms
        win = ed2[c0-15+2400 if c0-15 < 0 else c0-15: c0+25]
        pre = ed2[(c0-8) % 2400: (c0-8) % 2400 + 8].min() if c0 >= 8 else ed2[2400+c0-8:2400+c0].min()
        j = int(np.argmax(ed2[c0-5:c0+15])) - 5; pk = ed2[c0-5:c0+15].max()
        rows.append((i, j, round(pk,1), round(pk-pre,1)))
    offs = [r[1] for r in rows]; rise = [r[3] for r in rows]
    print("hp", lo, "peak offset vs grid ms: min", min(offs), "max", max(offs), "| rise over pre-onset valley dB: min", min(rise), "median", np.median(rise), "rounds with rise < 6 dB:", [r[0] for r in rows if r[3] < 6])
e, m = env(bp(x, 200, None), 1.0); ed = db(e)
print("ms 0-60:", [round(v) for v in ed[:60]])
print("ms 2340-2400:", [round(v) for v in ed[2340:]])
