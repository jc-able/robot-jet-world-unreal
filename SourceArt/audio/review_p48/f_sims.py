from rv import *
rng = np.random.default_rng(7)
c = json.load(open(AU+"/cues.json")); ev = c["events"]
cache = {}
def D(p):
    if p not in cache: cache[p] = dec(p)
    return cache[p]
def cue(key, k=0, vol_db=0.0, pitch=1.0, base=W, evs=None):
    evs = evs or ev; parts = []
    for L in evs[key]:
        v = L.get("variants") or [L["wav"]]; a = D(base+v[k % len(v)])*g(L["gain_db"]+vol_db)
        if pitch != 1.0: a = resample(a, pitch)
        parts.append((max(L["delay"], 0.0), a))
    n = max(int(t*SR)+len(a) for t, a in parts); x = np.zeros(n+10)
    for t, a in parts: place(x, a, t)
    return x
def seq(key, rate, dur=2.0, vol_db=0.0, pspread=0.0, base=W, evs=None, echo_duck=False):
    times = [0.25 + j/rate for j in range(int(dur*rate))]
    y = np.zeros(int((dur+1.6)*SR))
    for j, t in enumerate(times):
        p = 1 + rng.uniform(-pspread, pspread) if pspread else 1.0
        place(y, cue(key, j, vol_db, p, base, evs), t)
    return y, times
def valleys(y, times, period):
    e, n = env(y, 2); ed = db(e); out = []
    for t in times[1:]:
        i = int(t*1000/2); pre = ed[i-int(period*1000*0.35/2):i].min(); pk = ed[i:i+int(0.02*1000/2)].max()
        out.append(pk-pre)
    return round(float(np.min(out)),1), round(float(np.median(out)),1)
R = {}
for rate in (6, 3):
    y, t = seq("blaster_fire", rate, pspread=0.03); R[f"fire {rate}/s valley min/median dB"] = valleys(y, t, 1/rate); R[f"fire {rate}/s M_max"] = ebur(y)["M_max"]
O = json.load(open(OLD+"cues_p44_guns.json"))["events"]
y, t = seq("blaster_fire", 6, base=OLD, evs=O); R["OLD fire 6/s valley"] = valleys(y, t, 1/6); R["OLD fire 6/s M_max"] = ebur(y)["M_max"]
R["OLD fire single M_max"] = ebur(cue("blaster_fire", base=OLD, evs=O))["M_max"]
for rate, vol in ((6, 0.0), (20, -4.437)):
    y, t = seq("bullet_hit_metal", rate, vol_db=vol, pspread=0.06); R[f"metal {rate}/s valley min/median"] = valleys(y, t, 1/rate); R[f"metal {rate}/s M_max"] = ebur(y)["M_max"]
    y2, t2 = seq("bullet_hit_metal", rate, vol_db=vol, pspread=0.0); R[f"metal {rate}/s no pitch valley"] = valleys(y2, t2, 1/rate)
# combined: fire 6/s with metal hits arriving 0.1 s later at -6 dB (40 m away)
y, t = seq("blaster_fire", 6, pspread=0.03); ym, tm = seq("bullet_hit_metal", 6, vol_db=-10, pspread=0.06)
z = y.copy(); place(z, ym, 0.1); R["fire+metal(-10dB) 6/s: metal-onset rise over pre (median)"] = valleys(z, [x+0.1 for x in tm], 1/6)
# singles: momentary max
singles = {}
for k in ("blaster_fire", "bullet_hit_metal", "blaster_impact", "explosion_big", "crash_land", "landing", "landing_heavy", "crash_impact", "hit_taken", "punch_hit", "missile_hit", "jet_guns_tail", "enemy_down"):
    vs = []
    nv = max(len(L.get("variants") or [1]) for L in ev[k])
    for kk in range(nv): vs.append(ebur(cue(k, kk))["M_max"])
    singles[k] = (min(vs), max(vs))
singles["gun_impact@0.5"] = tuple(ebur(cue("gun_impact", kk, -6.02))["M_max"] for kk in range(4))
lp = D(W+c["loops"]["jet_guns"]["wav"])*g(c["loops"]["jet_guns"]["gain_db"])
singles["jet_guns loop at gain (I, 3 loops)"] = ebur(np.tile(lp, 3))["I"]
singles["jet_guns loop M_max"] = ebur(np.tile(lp, 3))["M_max"]
R["singles M_max (min,max over variants)"] = singles
# phone proxy: hp 300 Hz loudness drop
ph = {}
for k in ("blaster_fire", "bullet_hit_metal", "blaster_impact", "gun_impact"):
    x = cue(k); ph[k] = round(ebur(bp(x, 300, None))["M_max"] - ebur(x)["M_max"], 1)
ph["jet_guns"] = round(ebur(bp(np.tile(lp,3), 300, None))["I"] - ebur(np.tile(lp,3))["I"], 1)
R["phone proxy hp300 - full (LU)"] = ph
print(json.dumps(R, indent=1))
