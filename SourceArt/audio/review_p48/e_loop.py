from rv import *
c = json.load(open(AU+"/cues.json"))
lp = c["loops"]["jet_guns"]; x = dec(W+lp["wav"]); ch = info(W+lp["wav"])
n = len(x); print("fmt", ch, "len", n, n/SR, "multiple of 2400:", n % 2400 == 0, n/2400)
# onset detection: envelope (1 ms) of >200 Hz content; peaks per 0.05 s cell
e, m = env(bp(x, 200, None), 1.0); ed = db(e)
cells = int(round(n/SR/0.05)); pk_t, pk_v, val_v = [], [], []
for i in range(cells):
    a, b = i*50, (i+1)*50
    seg = ed[a:b]; j = int(np.argmax(seg)); pk_t.append((a+j)/1000); pk_v.append(seg[j])
pk_t = np.array(pk_t); pk_v = np.array(pk_v)
ph = (pk_t % 0.05)*1000
print("peak phase within 50 ms cell (ms): min %.1f med %.1f max %.1f  std %.2f" % (ph.min(), np.median(ph), ph.max(), ph.std()))
# peak-to-valley per round: peak vs min in the 50 ms after peak (wrapping)
ed2 = np.concatenate([ed, ed])
p2v = [pk_v[i] - ed2[int(pk_t[i]*1000):int(pk_t[i]*1000)+45].min() for i in range(cells)]
print("per-round peak-to-valley dB: min %.1f median %.1f max %.1f" % (min(p2v), np.median(p2v), max(p2v)))
print("peak level spread dB: min %.1f max %.1f std %.2f" % (pk_v.min(), pk_v.max(), pk_v.std()))
# envelope modulation spectrum: energy at 20 Hz vs neighbours
E = e - e.mean(); F = np.abs(np.fft.rfft(np.tile(E, 4))); fr = np.fft.rfftfreq(len(E)*4, 1/1000)
def at(f): return F[np.argmin(np.abs(fr-f))]
print("env mod spectrum: 20Hz %.1f, 40Hz %.1f, 10Hz %.1f, 13.3Hz %.1f, median(5-100) %.1f" % (at(20), at(40), at(10), at(13.333), np.median(F[(fr>5)&(fr<100)])))
# seam: wrap jump vs distribution of sample diffs; level step
d = np.abs(np.diff(x)); wrap = abs(x[0]-x[-1])
print("wrap jump %.4f, p50 %.4f p99 %.4f max %.4f, percentile of wrap %.1f" % (wrap, np.median(d), np.percentile(d, 99), d.max(), (d < wrap).mean()*100))
# level step: RMS of last 25 ms vs first 25 ms; compare with all 25 ms consecutive steps
w = int(0.025*SR); r = [np.sqrt(np.mean(x[i:i+w]**2)) for i in range(0, n-w+1, w)]
steps = np.abs(np.diff(db(np.array(r)))); wstep = abs(db(r[0]) - db(r[-1]))
print("level step at wrap (25 ms RMS) %.2f dB; inside: median %.2f p95 %.2f" % (wstep, np.median(steps), np.percentile(steps, 95)))
# looped 3x: round interval across the seam
y = np.tile(x, 3); e3, _ = env(bp(y, 200, None), 1.0); ed3 = db(e3)
t3 = [ (i*50 + int(np.argmax(ed3[i*50:(i+1)*50]))) for i in range(3*cells)]
iv = np.diff(t3); print("intervals across 3 loops (ms): min %d max %d; at seams %s" % (iv.min(), iv.max(), [iv[cells-1], iv[2*cells-1]]))
print("first round peak at %.3f s" % pk_t[0])
print("bands: low40-120 %.3f crack2-5k %.3f phone %.3f" % (share(x,40,120), share(x,2000,5000), share(x,300,7000)))
print("tonal probe", tonal_sweep(x, 0, 2.4, lo=150))
# old loop for comparison
xo = dec(OLD+"loop_jet_guns.wav"); eo, _ = env(bp(xo, 200, None), 1.0); edo = db(eo); co = int(len(xo)/SR/0.05)
print("old loop len", len(xo), len(xo)/SR, "multiple", len(xo) % 2400)
po = [edo[i*50:(i+1)*50].max() - edo[i*50:(i+1)*50].min() for i in range(co)]
print("old: max-min in each 50ms cell median %.1f" % np.median(po))
pn = [ed[i*50:(i+1)*50].max() - ed[i*50:(i+1)*50].min() for i in range(cells)]
print("new: max-min in each 50ms cell median %.1f min %.1f" % (np.median(pn), min(pn)))
# tail
t = dec(W+c["events"]["jet_guns_tail"][0]["wav"]); et, _ = env(bp(t,200,None), 1.0); edt = db(et)
pks = [i for i in range(1,len(edt)-1) if edt[i]==edt[max(0,i-20):i+21].max() and edt[i] > edt.max()-12]
print("tail len %.3f s, onsets (ms, within 12 dB of max): %s" % (len(t)/SR, pks[:10]))
print("tail t to -40 dB: %.3f s" % (np.where(edt > edt.max()-40)[0][-1]/1000))
