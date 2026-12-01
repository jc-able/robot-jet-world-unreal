from rv import *
c = json.load(open(AU+"/cues.json")); ev = c["events"]
L1, L2 = ev["blaster_fire"]
res = {}
for k in range(6):
    a = dec(W+L1["variants"][k]); b = dec(W+L2["variants"][k])
    ch = info(W+L1["variants"][k])
    x = np.zeros(max(len(a), len(b)+int(0.07*SR))+10); place(x, a*g(L1["gain_db"]), 0); place(x, b*g(L2["gain_db"]), 0.07)
    at30, at10 = attack_ms(a)
    e, n = env(x, 5); ed = db(e); pk = ed.max()
    # tail: time until env falls below pk-40 dB ; energy after 0.15 s share
    after = np.where(ed > pk-40)[0]; t40 = after[-1]*5/1000
    tail_share = np.sum(x[int(0.15*SR):]**2)/np.sum(x**2)
    # echo: secondary peaks in echo layer envelope (slap-back)
    eb, nb = env(b, 5); ebd = db(eb)
    pks = [i for i in range(1, len(ebd)-1) if ebd[i] > ebd[i-1] and ebd[i] >= ebd[i+1] and ebd[i] > ebd.max()-15]
    res[f"v{k+1}"] = dict(fmt=ch, len_shot=round(len(a)/SR,3), len_echo=round(len(b)/SR,3), attack_ms_30dB=round(at30,1), attack_ms_10pct=round(at10,1),
        low_40_120=round(share(x,40,120),3), crack_2_5k=round(share(x,2000,5000),3), phone_300_7k=round(share(x,300,7000),3),
        sub_20_40=round(share(x,20,40),3), t_minus40dB_s=round(t40,3), energy_after_150ms=round(float(tail_share),3),
        echo_peaks_ms=[i*5 for i in pks][:8],
        shot_sweep=tonal_sweep(a, 0, 0.4), shot_sweep_hi=tonal_sweep(a, 0, 0.4, lo=1000),
        peak_shot=round(float(db(np.abs(a).max())),2), clip_samples=int(np.sum(np.abs(a) > 0.999)))
old = {}
O = json.load(open(OLD+"cues_p44_guns.json"))["events"]["blaster_fire"]
for k in range(3):
    x = np.zeros(int(1.0*SR))
    for L in O:
        v = (L.get("variants") or [L["wav"]]); place(x, dec(OLD+v[k % len(v)])*g(L["gain_db"]), L["delay"])
    old[f"old_v{k+1}"] = dict(sweep=tonal_sweep(x, 0, 0.4), sweep_hi=tonal_sweep(x, 0, 0.4, lo=1000), low=round(share(x,40,120),3), crack=round(share(x,2000,5000),3),
        zap_layer=tonal_sweep(dec(OLD+O[1]["variants"][k]), 0, 0.4))
print(json.dumps(res, indent=1)); print(json.dumps(old, indent=1))
