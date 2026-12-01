#!/usr/bin/env python3
"""P44 listening demo built from SourceArt/audio/cues.json ALONE (events, loops, rules), non-positional, the way the game
would schedule the new combat / crash / roll cues (SPEC_V3_P44 5-9, 11.3):

  robot idle -> blaster deploy -> 12 shots at 6/s (impacts on a wall 30 m away) -> overheat -> 3-hit punch combo (jab,
  cross, hook +2.5 dB, hitmarkers) -> an enemy explodes 45 m away (+ enemy_down) -> two hits taken -> jet cruise -> guns
  2 s (+ tail) -> missile seek, lock, launch, a hit + explosion 600 m away -> CRASH into a building (impact, emergency
  unfold, face-up fall 3.5 s, back landing at 45 m/s, lie, get-up) -> a 147.5 m/s unfold landing with the typed roll chain
  (R1 | R3 R1 R2 R3 R2 R1 R3 R2) -> run.

Distance: 3D cues farther than their inner radius get -20 log10(d / inner) dB and an air-absorption low-pass
(rules.air_absorption_lpf_hz). Master: the main demo's master gain (rules.master.demo_master_gain_db) and the -1 dBTP
look-ahead limiter, so levels compare with demo_sequence.wav. Writes SourceArt/audio/demo_p44.wav + demo_p44_report.json.
  /opt/homebrew/bin/python3 Tools/audio/build_demo_p44.py
"""
import json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
import rollchain
from audiolib import SR

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "audio")
WAV = os.path.join(OUT, "wav")
CUES = json.load(open(os.path.join(OUT, "cues.json")))
EV, LP, RU = CUES["events"], CUES["loops"], CUES["rules"]
_w = {}
LOG = []


def wav(name):
    if name not in _w:
        _w[name] = A.read_wav(os.path.join(WAV, name))[0]
    return _w[name]


def put(x, t0, gain_db=0.0):
    x = x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)
    i = int(round(t0 * SR))
    a, b = max(0, i), min(N, i + len(x))
    if b > a:
        mix[a:b] += x[a - i:b - i] * A.undb(gain_db)


def dist_db(d, inner):
    return -20 * math.log10(max(d, inner) / inner)


def cue(key, t, k=0, extra_db=0.0, dist=None, inner=30.0):
    """every layer of a cue at t + delay with its gain (variant k); dist (m) beyond inner = distance loss + air low-pass"""
    lp_hz = 18000 * math.exp(-(dist or 0) / 350) if dist else None
    xdb = extra_db + (dist_db(dist, inner) if dist else 0.0)
    for lay in EV[key]:
        names = lay.get("variants", [lay["wav"]])
        x = wav(names[k % len(names)])
        if lp_hz and lp_hz < 16000:
            x = A.fft_filter(x, None, lp_hz, 2)
        put(x, t + lay["delay"], lay["gain_db"] + xdb)
    LOG.append((round(t, 3), key, round(xdb, 1)))


def loop(key, t0, t1, gain_db=0.0, fi=0.05, fo=0.1):
    x = wav(LP[key]["wav"])
    x = x if x.ndim == 2 else x[:, None]
    n = int((t1 - t0) * SR)
    idx = (np.arange(n) + int(0.37 * len(x))) % len(x)
    y = x[idx] * A.undb(LP[key]["gain_db"] + gain_db)
    e = np.ones(n)
    a, b = int(fi * SR), int(fo * SR)
    e[:a] = np.linspace(0, 1, a); e[n - b:] = np.minimum(e[n - b:], np.linspace(1, 0, b))
    put(y * e[:, None], t0)
    LOG.append((round(t0, 3), "loop " + key, round(gain_db, 1)))


DUR = 46.0
N = int(DUR * SR)
mix = np.zeros((N, 2))
inner = RU["p44"]["attenuation_inner_m_by_cue"]
SEC = {}

# ---- robot on foot: beds
loop("robot_idle_hum", 0.0, 12.0)
loop("city_street", 0.0, 13.0, -4.0, fi=0.5, fo=1.0)
# blaster
SEC["blaster"] = (0.8, 3.5)
cue("blaster_deploy", 1.0)
for j in range(12):
    ts = 1.3 + j / 6.0
    cue("blaster_fire", ts, k=j)
    cue("blaster_impact", ts + 0.05, k=j, dist=30.0, inner=inner["blaster_impact"])     # hitscan: the impact 30 m away
SEC["overheat"] = (3.3, 5.2)
cue("blaster_overheat", 1.3 + 12 / 6.0)
# punch combo
SEC["punch_combo"] = (5.4, 7.6)
for j, th in enumerate([5.8, 6.45, 7.15]):
    cue("punch_whoosh", th)
    cue("punch_hit", th, k=j, extra_db=2.5 if j == 2 else 0.0)
    cue("hitmarker", th)
# enemy explodes 45 m away (inside the 60 m inner radius: full level)
SEC["explosion_45m"] = (8.0, 10.5)
cue("explosion_big", 8.2, dist=45.0, inner=inner["explosion_big"])
cue("enemy_down", 8.2)
SEC["hits_taken"] = (11.0, 12.3)
cue("hit_taken", 11.2, k=0)
cue("hit_taken", 11.7, k=1)
# ---- jet: cruise beds
loop("jet_roar", 12.5, 28.0, 0.0, fi=0.6, fo=0.25)
loop("jetbed_original", 12.5, 28.0, 0.0, fi=0.6, fo=0.25)
loop("air_rush", 12.5, 28.0, 0.0, fi=0.6, fo=0.25)
SEC["jet_cruise"] = (13.0, 14.4)
SEC["jet_guns"] = (14.5, 17.8)
loop("jet_guns", 14.6, 16.6, 0.0, fi=0.04, fo=0.03)
cue("jet_guns_tail", 16.6)
SEC["missile"] = (18.0, 21.8)
loop("missile_seek", 18.0, 19.0, fi=0.01, fo=0.01)
cue("missile_lock", 19.0)
cue("missile_launch", 19.6)
cue("missile_hit", 21.6, dist=600.0, inner=inner["missile_hit"])
cue("explosion_big", 21.6, dist=600.0, inner=inner["explosion_big"])
cue("enemy_down", 21.6)
# ---- crash (J9): impact at 24.0, the jet loops fade out over 0.25 s (they end at 28.0 above: cut them here)
t_imp = 24.0
SEC["crash_impact"] = (23.9, 24.8)
fade = np.ones(N); i0 = int(t_imp * SR); i1 = int((t_imp + 0.25) * SR)
fade[i0:i1] = np.linspace(1, 0, i1 - i0); fade[i1:] = 0.0
jet_only = mix.copy()                                   # (the beds so far are the jet loops + the robot ones before 13 s)
mix[:] = mix * np.where(np.arange(N)[:, None] >= int(12.5 * SR), fade[:, None], 1.0)
cue("crash_impact", t_imp)
cue("crash_unfold", t_imp + 0.06)
t_fall0, t_td = t_imp + 0.4, t_imp + 0.4 + 3.5
SEC["crash_fall"] = (t_fall0, t_td - 0.05)
v_fall = np.clip(np.linspace(5, 45, int(3.5 * SR)), 15, 45)
x = wav(LP["crash_fall"]["wav"]); x = x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)
n = int(3.5 * SR); y = x[np.arange(n) % len(x)] * A.undb(LP["crash_fall"]["gain_db"] + 20 * np.log10(v_fall / 45))[:, None]
e = np.ones(n); e[:int(0.3 * SR)] = np.linspace(0, 1, int(0.3 * SR)); e[-int(0.15 * SR):] = np.linspace(1, 0, int(0.15 * SR))
put(y * e[:, None], t_fall0)
SEC["crash_land"] = (t_td - 0.05, t_td + 0.9)
cue("crash_land", t_td, extra_db=20 * math.log10(45 / 45))
t_gu = t_td + 0.9 + 0.4
SEC["getup_back"] = (t_gu, t_gu + 2.1)
cue("getup_back", t_gu)
loop("robot_idle_hum", t_td + 0.5, 33.0, fi=0.5)
loop("city_street", t_imp + 0.5, DUR, -4.0, fi=1.0, fo=1.0)
# ---- the 147.5 m/s unfold landing with the typed roll chain (J8)
t_land = 34.0
cue("unfold", t_land - 34 / 24.0)
loop("wind_fall", t_land - 1.2, t_land, 0.0, fi=0.3, fo=0.05)
ROLL_EV, RS = rollchain.events(147.5, CUES, t_land)
for tt, key, lay, k, xdb in ROLL_EV:
    names = lay.get("variants", [lay["wav"]])
    put(wav(names[k % len(names)]), tt, lay["gain_db"] + xdb)
SEC["landing_147"] = (t_land - 0.05, t_land + RS["jumps"][0][0] + 0.25)            # touchdown + first roll (roll_chain_check)
SEC["roll_chain_typed"] = (t_land + RS["jumps"][1][0] + 0.4, t_land + RS["getup"] + 0.4)
t_run = t_land + RS["getup"] + 0.1
for i in range(int((DUR - 1.5 - t_run) * 2.2)):
    cue("footstep_hard", t_run + i / 2.2, k=i)
SEC["run"] = (t_run, DUR - 1.0)

# ---- master (the main demo's gain + limiter) and report
gain = RU["master"].get("demo_master_gain_db", 0.0)
out, gr = A.lookahead_limiter(mix * A.undb(gain), ceiling_db=RU["master"]["limiter_dbtp"] - 0.3)
A.write_wav(os.path.join(OUT, "demo_p44.wav"), out, seed=44)
y16, _ = A.read_wav(os.path.join(OUT, "demo_p44.wav"))
mf = A.ebur128(y16, keep_frames=True)
fr = mf["frames"]
sec = {k: {"t": [round(a, 2), round(b, 2)], "M_max_lufs": max((m for t, m in fr if a <= t - 0.2 <= b), default=None)}
       for k, (a, b) in SEC.items()}
land = sec["landing_147"]["M_max_lufs"]
player = [k for k in sec if k not in ("landing_147", "explosion_45m", "jet_cruise", "run")]
checks = {"loudest_player_section": max(((sec[k]["M_max_lufs"] or -99), k) for k in player + ["landing_147"])[1],
          "landing_minus_loudest_other_player_lu": round(land - max(sec[k]["M_max_lufs"] or -99 for k in player), 1),
          "explosion_45m_minus_landing_lu": round(sec["explosion_45m"]["M_max_lufs"] - land, 1),
          "roll_types": RS.get("types")}
checks["pass"] = bool(checks["loudest_player_section"] == "landing_147" and checks["explosion_45m_minus_landing_lu"] <= 3.0)
rep = {"duration_s": DUR, "master_gain_db": gain, "limiter_max_gain_reduction_db": round(gr, 2), "I_lufs": mf["I"],
       "true_peak_dbtp": mf["TP"], "LRA_lu": mf["LRA"], "sections": sec, "checks": checks,
       "events": [list(e) for e in LOG]}
json.dump(rep, open(os.path.join(OUT, "demo_p44_report.json"), "w"), indent=1)
print(json.dumps({k: rep[k] for k in rep if k != "events"}, indent=1))
