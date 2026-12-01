from rv import *
import glob
c = json.load(open(AU+"/cues.json")); ev = c["events"]
files = []
for k in ["blaster_fire","bullet_hit_metal","blaster_impact","gun_impact","jet_guns_tail"]:
    for L in ev[k]: files += (L.get("variants") or [L["wav"]])
for f in files:
    x = dec(W+f); pk = np.abs(x).max()
    e, n = env(x, 2)
    print(f"{f[:58]:58s} len {len(x)/SR:.3f}s  start {db(x[0]/pk):6.1f}  first2ms {db(e[0]/pk):6.1f}  last2ms {db(e[-1]/pk):6.1f}dB  lastsample {db(x[-1]/pk):6.1f}  peak {db(pk):5.1f}")
