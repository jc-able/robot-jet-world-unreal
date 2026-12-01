#!/usr/bin/env python3
"""P48 listening demo: the old (P44) gun sounds against the new ones, built from cues.json alone (events, loops, rules) and,
for the old ones, SourceArt/audio/ab_p48_old/ (the P44 build's gun WAVs + their cue entries). Non-positional (mono cues in
the middle), 0.5 s of silence between sections, no voice. Master: the main demo's master gain + the -1 dBTP limiter.

  /opt/homebrew/bin/python3 Tools/audio/build_demo_p48.py
  -> SourceArt/audio/demo_p48_guns.wav, demo_p48_guns.m4a (AAC 192 kb/s, phone-playable), demo_p48_guns.txt (what plays when),
     demo_p48_report.json
"""
import json, math, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "audio")
WAV = os.path.join(OUT, "wav")
OLD = os.path.join(OUT, "ab_p48_old")
NEW = json.load(open(os.path.join(OUT, "cues.json")))
OLDC = json.load(open(os.path.join(OLD, "cues_p44_guns.json")))
RU = NEW["rules"]
GAP = 0.5
DUR = 80.0
N = int(DUR * SR)
mix = np.zeros(N)
_w = {}
SEC = []                                    # (t0, t1, label)


def wav(d, name):
    if (d, name) not in _w:
        _w[(d, name)] = A.read_wav(os.path.join(d, name))[0]
    return _w[(d, name)]


def put(x, t0, gain_db=0.0):
    x = x if x.ndim == 1 else x.mean(1)
    i = int(round(t0 * SR))
    a, b = max(0, i), min(N, i + len(x))
    if b > a:
        mix[a:b] += x[a - i:b - i] * A.undb(gain_db)


def cue(key, t, k=0, extra_db=0.0, old=False, rate=1.0, dist=None, inner=20.0):
    """every layer of a cue at t + delay (variant k), its gain + extra_db; rate = pitch; dist (m) beyond inner = distance
    loss + air low-pass (rules.air_absorption_lpf_hz)"""
    ev = (OLDC if old else NEW)["events"][key]
    d = OLD if old else WAV
    xdb = extra_db + (-20 * math.log10(max(dist, inner) / inner) if dist else 0.0)
    lp_hz = 18000 * math.exp(-dist / 350) if dist else None
    for lay in ev:
        names = lay.get("variants", [lay["wav"]])
        x = wav(d, names[k % len(names)])
        if rate != 1.0:
            x = A.resample_tv(x, np.full(int((len(x) - 2) / rate), rate))
        if lp_hz and lp_hz < 16000:
            x = A.fft_filter(x, None, lp_hz, 2)
        put(x, t + lay["delay"], lay["gain_db"] + xdb)


def loop(key, t0, t1, old=False, fi=0.04, fo=0.03, extra_db=0.0):
    lp = (OLDC if old else NEW)["loops"][key]
    x = wav(OLD if old else WAV, lp["wav"])
    n = int((t1 - t0) * SR)
    y = x[np.arange(n) % len(x)] * A.undb(lp["gain_db"] + extra_db)
    e = np.ones(n)
    a, b = int(fi * SR), int(fo * SR)
    e[:a] = np.linspace(0, 1, a); e[n - b:] = np.minimum(e[n - b:], np.linspace(1, 0, b))
    put(y * e, t0)


t = 0.5


def section(label, length):
    global t
    SEC.append((round(t, 2), round(t + length, 2), label))
    t0 = t
    t = t + length + GAP
    return t0


g = np.random.default_rng(48)
# ---- A. the arm gun: old plasma shot vs the new high-caliber shot
s = section("A1 OLD arm gun: plasma shot, single", 0.6); cue("blaster_fire", s, 0, old=True)
s = section("A2 NEW arm gun: high-caliber shot, single (with its outdoor echo)", 1.4); cue("blaster_fire", s, 0)
s = section("A3 OLD arm gun held: 6 shots/s for 2 s", 2.5)
for j in range(12):
    cue("blaster_fire", s + j / 6.0, j, old=True)
s = section("A4 NEW arm gun held: 6 shots/s for 2 s (variants rotate, pitch +-3 %)", 3.0)
for j in range(12):
    cue("blaster_fire", s + j / 6.0, j, rate=float(g.uniform(0.97, 1.03)))
s = section("A5 NEW enemy arm gun: 3 shots/s for 2 s, at -3 dB", 3.0)
for j in range(6):
    cue("blaster_fire", s + j / 3.0, j, extra_db=-3.0, rate=float(g.uniform(0.97, 1.03)))
# ---- B. the jet nose guns: old buzz vs the new heavy cannon
s = section("B1 OLD jet guns: 2 s burst + tail", 3.6); loop("jet_guns", s, s + 2.0, old=True); cue("jet_guns_tail", s + 2.0, old=True)
s = section("B2 NEW jet guns: 2 s burst (20 rounds/s) + tail", 4.2); loop("jet_guns", s, s + 2.0); cue("jet_guns_tail", s + 2.0)
# ---- C. a bullet hitting metal (robots, jets)
s = section("C1 NEW bullet on metal, single hits: plain, ricochet, plain, ricochet", 4.0)
for j in range(4):
    cue("bullet_hit_metal", s + j * 1.0, j)
s = section("C2 NEW bullet on metal at 6 hits/s (arm gun), 2 s", 2.8)
for j in range(12):
    cue("bullet_hit_metal", s + j / 6.0, j, rate=float(g.uniform(0.94, 1.06)))
s = section("C3 NEW bullet on metal at 20 hits/s (jet guns, at 0.6), 2 s", 2.8)
for j in range(40):
    cue("bullet_hit_metal", s + j / 20.0, j, extra_db=float(A.db(0.6)), rate=float(g.uniform(0.94, 1.06)))
# ---- D. world impacts
s = section("D1 OLD arm-gun impact on a wall: plasma bolt, 3 singles", 2.4)
for j in range(3):
    cue("blaster_impact", s + j * 0.8, j, old=True)
s = section("D2 NEW arm-gun impact on concrete / ground: 4 singles", 3.2)
for j in range(4):
    cue("blaster_impact", s + j * 0.8, j)
s = section("D3 OLD jet-gun impacts on the world (at the game's 0.5): 4 singles", 3.2)
for j in range(4):
    cue("gun_impact", s + j * 0.8, j, extra_db=-6.0, old=True)
s = section("D4 NEW jet-gun impacts on the world, two 30 mm rounds each (at the game's 0.5): 4 singles", 3.2)
for j in range(4):
    cue("gun_impact", s + j * 0.8, j, extra_db=-6.0)
# ---- E. in context
s = section("E1 NEW in context: arm gun 6/s for 2 s, hitting a robot 40 m away (metal hits there, 3D loss + air)", 3.2)
for j in range(12):
    r = float(g.uniform(0.97, 1.03))
    cue("blaster_fire", s + j / 6.0, j, rate=r)
    cue("bullet_hit_metal", s + j / 6.0 + 0.02, j, rate=float(g.uniform(0.94, 1.06)), dist=40.0)
s = section("E2 NEW in context: jet guns 2 s on an enemy jet 150 m away (a metal hit every round at 0.6) + tail", 4.4)
loop("jet_guns", s, s + 2.0); cue("jet_guns_tail", s + 2.0)
for j in range(40):
    cue("bullet_hit_metal", s + 0.04 + 0.45 + j / 20.0, j, extra_db=float(A.db(0.6)), rate=float(g.uniform(0.94, 1.06)), dist=150.0)
end = t + 0.5
mix = mix[:int(end * SR)]

# ---- master + files
gain = RU["master"].get("demo_master_gain_db", 0.0)
st = np.repeat(mix[:, None], 2, 1) * A.undb(gain)
out, gr = A.lookahead_limiter(st, ceiling_db=RU["master"]["limiter_dbtp"] - 0.3)
p_wav = os.path.join(OUT, "demo_p48_guns.wav")
A.write_wav(p_wav, out, seed=48)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p_wav, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                os.path.join(OUT, "demo_p48_guns.m4a")], check=True)
y16, _ = A.read_wav(p_wav)
mf = A.ebur128(y16, keep_frames=True)
fr = mf["frames"]
secs = [{"t": [a, b], "what": lab, "M_max_lufs": max((m for tt, m in fr if a <= tt - 0.2 <= b + 0.2), default=None)}
        for a, b, lab in SEC]
rep = {"duration_s": round(end, 2), "master_gain_db": gain, "limiter_max_gain_reduction_db": round(gr, 2), "I_lufs": mf["I"],
       "true_peak_dbtp": mf["TP"], "sections": secs}
json.dump(rep, open(os.path.join(OUT, "demo_p48_report.json"), "w"), indent=1)
with open(os.path.join(OUT, "demo_p48_guns.txt"), "w") as f:
    f.write("demo_p48_guns.m4a / .wav: P48 gun sounds, old (P44) against new. No voice; 0.5 s of silence between sections.\n"
            "Mono cues in the middle of the stereo field, the game's levels (cues.json gains), the main demo's master gain and\n"
            f"-1 dBTP limiter. {rep['duration_s']} s, integrated {mf['I']} LUFS, true peak {mf['TP']} dBTP.\n\n")
    for sc in secs:
        a, b = sc["t"]
        f.write(f"{int(a // 60)}:{a % 60:05.2f} - {int(b // 60)}:{b % 60:05.2f}  {sc['what']}  (momentary max {sc['M_max_lufs']} LUFS)\n")
print(json.dumps({k: rep[k] for k in rep if k != "sections"}))
for sc in secs:
    print(sc["t"], sc["M_max_lufs"], sc["what"])
