from rv import *
c = json.load(open(AU+"/cues.json")); ev = c["events"]; L = ev["bullet_hit_metal"][0]
out = {}
for k, f in enumerate(L["variants"]):
    x = dec(W+f); ch = info(W+f)
    at30, _ = attack_ms(x)
    # ring: spectrum of 40-200 ms window, peaks in 1.5-8 kHz
    seg = x[int(0.04*SR):int(0.2*SR)]; N = 1 << 15
    S = np.abs(np.fft.rfft(seg*np.hanning(len(seg)), N)); fr = np.fft.rfftfreq(N, 1/SR)
    Sd = db(S/S.max()); band = (fr > 1500) & (fr < 8000)
    idx = [i for i in np.where(band)[0] if Sd[i] > -25 and Sd[i] == Sd[max(0,i-20):i+21].max()]
    pk = sorted(idx, key=lambda i: -Sd[i])[:6]; pf = sorted(fr[pk])
    # inharmonicity: best common fundamental f0 in 100-1500 Hz; mean |n - round(n)|
    best = 1.0
    for f0 in np.arange(100, 1500, 1.0):
        r = np.array(pf)/f0; dev = np.mean(np.abs(r-np.round(r))); best = min(best, dev) if np.all(np.round(r) <= 40) else best
    # ring decay: 2-6 kHz band envelope, time from peak to -20 dB, ring share
    rb = bp(x, 2000, 6000); e, n = env(rb, 5); ed = db(e); p = int(np.argmax(e))
    t20 = (np.argmax(ed[p:] < ed[p]-20))*5/1000
    # ricochet: tonal sweep in 1-9 kHz from 0.06 s to end
    sw = tonal_sweep(x, 0.06, len(x)/SR, lo=1000, hi=9000)
    out[f"v{k+1}"] = dict(fmt=ch[:3], len_s=round(len(x)/SR,3), attack_ms=round(at30,1), ring_peaks_hz=[round(v) for v in pf],
        harmonic_dev=round(best,3), ring_2_6k_share=round(share(x,2000,6000),3), low_40_120=round(share(x,40,120),3), ring_t20_s=round(t20,3), ricochet_probe=sw)
print(json.dumps(out, indent=0))
