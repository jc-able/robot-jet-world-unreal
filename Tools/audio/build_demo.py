#!/usr/bin/env python3
"""Listening demo built from SourceArt/audio/cues.json ALONE (its events, loops, rules and the WAVs it names), the way the
game would play them, non-positional (mono cues centred, stereo beds as they are):

  idle -> run (footsteps 2.2/s, city ducked per step) -> ack_fold + push-off + fold + lock + ignition (beds duck before it)
  -> flight (cruise 80 m/s, military boost toward 200) -> AFTERBURNER (afterburner_ignite + jet_afterburner, 200 -> 400 m/s)
  -> SONIC BOOM at the 343 m/s crossing (beds ducked) -> afterburner off, back to cruise -> ack_unfold + engine_cut + unfold +
  unfold_lock AT SPEED (P40: no brake) -> fall -> landing + ROLL CHAIN at 120 m/s as the game schedules it (P41, rollchain.py:
  the first roll = the whole roll cue, each repeat ~0.28 s later = roll_repeat, friction 30 + 0.25 v m/s^2 down to 28 m/s)
  -> get-up -> run -> fade.

Mastered with one gain to -16 LUFS and a -1 dBTP look-ahead limiter; writes SourceArt/audio/demo_sequence.wav and
demo_report.json (integrated loudness, true peak, LRA, momentary max per section) and records the master gain in
cues.json rules.master.demo_master_gain_db.
  /opt/homebrew/bin/python3 Tools/audio/build_demo.py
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
if os.environ.get("RJ_DEMO_OUT"):                               # test hook: write the demo + report elsewhere, leave cues.json
    OUT = os.environ["RJ_DEMO_OUT"]
EV, LP, RU = CUES["events"], CUES["loops"], CUES["rules"]
F = 1 / 24.0
_w = {}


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


LOG = []


def cue(key, t, k=0, extra_db=0.0):
    """play every layer of a cue at t + delay with its gain (variant k)"""
    if key in os.environ.get("RJ_DEMO_SKIP", "").split(","):      # test hook: render without this cue
        return
    for lay in EV[key]:
        names = lay.get("variants", [lay["wav"]])
        put(wav(names[k % len(names)]), t + lay["delay"], lay["gain_db"] + extra_db)
    LOG.append((round(t, 3), key))


def loop(key, gain_curve_db, rate_curve=None):
    """a loop from cues.json played over the whole demo with per-sample gain (dB, loop gain_db added) and rate"""
    x = wav(LP[key]["wav"])
    x = x if x.ndim == 2 else x[:, None]
    n = len(x)
    rate = np.ones(N) if rate_curve is None else rate_curve
    pos = (np.concatenate([[0.0], np.cumsum(rate[:-1])]) + 0.37 * n) % n          # random-ish start offset
    i = pos.astype(np.int64); fr = (pos - i)[:, None]
    y = x[i] * (1 - fr) + x[(i + 1) % n] * fr
    g = A.undb(gain_curve_db + LP[key]["gain_db"])
    y = y * g[:, None]
    if y.shape[1] == 1:
        y = np.repeat(y, 2, 1)
    mix[:] += y


def curve(points, floor=-120.0):
    """piecewise-linear dB curve over the demo; outside the points: floor"""
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    c = np.interp(T, xs, ys)
    c[T < xs[0]] = floor; c[T > xs[-1]] = floor
    return c


# ------------------------------------------------------------------ the sequence (seconds)
STEP = 1 / 2.2
t_run0 = 1.6
steps1 = [t_run0 + i * STEP for i in range(9)]          # 9 steps of the run (2.2/s)
t_press = steps1[-1] + 0.12                             # F pressed mid-stance
t_push = steps1[-1] + STEP                              # the push-off (next push foot)
t_fold = t_push + 3 * F                                 # film W3: fold 3 frames after the push
t_lock = t_fold + 10 * F                                # running fold locks at window + 10
t_ign = t_fold + 17 * F                                 # ignition at window + 17 (film f584.24)
t_boost0 = 12.5                                         # boost held: military power toward 200 m/s
t_ab = 15.5                                             # P40: afterburner stage engages (afterburner_ignite)
V_AB0, ACC_AB = 200.0, 32.0                             # afterburner acceleration 200 -> 400 m/s
t_mach = t_ab + (343.0 - V_AB0) / ACC_AB                # sonic boom when crossing 343 m/s upward
t_top = t_ab + (400.0 - V_AB0) / ACC_AB
t_ab_off = t_top + 2.5                                  # boost released: afterburner out, back to cruise
t_ack_u = t_ab_off + 4.0                                # F pressed in the jet (P40: no brake; unfold at speed)
V_UNFOLD = 120.0
t_unfold = t_ack_u + 0.05
t_reach = t_unfold + 21 * F
t_td = t_unfold + 34 * F                                # touchdown (speed held through the fall)
ROLL_EV, RS = rollchain.events(V_UNFOLD, CUES, t_td)    # P41: the game's roll chain (landing, roll, roll_repeat, contacts, get-up)
rolls = [t_td] + [t_td + tj for tj, _ in RS["jumps"]]
t_getup = t_td + RS["getup"]
t_run_speed = t_getup
DUR = max(48.0, t_getup + 6.0)
N = int(DUR * SR)
T = np.arange(N) / SR
mix = np.zeros((N, 2))
steps2 = [t_getup + 2 * F + i * STEP for i in range(int((DUR - 2.5 - (t_getup + 2 * F)) / STEP))]

# ---- speed (m/s) over the demo: run 20, jet 22 -> 80 cruise -> boost 200 -> afterburner 400 -> cruise 120 -> unfold at 120,
#      held through the fall, falling only during the roll chain (P40), then the run at 20
v = np.interp(T, [0, t_push, t_ign, t_ign + 5, t_boost0, t_ab, t_top, t_ab_off, t_ab_off + 3.5, t_unfold, t_td + RS["t_hp"]]
              + [t_td + tj for tj, _ in RS["jumps"]] + [t_getup, t_getup + 0.3, DUR],
              [0, 20, 22, 80, 80, 200, 400, 400, 120, 120, 120] + [vj for _, vj in RS["jumps"]] + [26, 20.5, 20.5])

# ---- one-shots
for k, tt in enumerate(steps1):
    cue("footstep_hard", tt, k)
cue("ack_fold", t_press)
cue("pushoff_ground", t_push)
cue("fold_ground", t_fold)
lock_db = RU["lock_near_ignite"]["gain_db"] if t_ign - t_lock <= RU["lock_near_ignite"]["within_s"] else 0.0
cue("lock_ground", t_lock, extra_db=lock_db)
cue("ignite_ground", t_ign)
cue("afterburner_ignite", t_ab)
cue("sonic_boom", t_mach)
cue("ack_unfold", t_ack_u)
cue("engine_cut", t_unfold)
cue("unfold", t_unfold)
cue("unfold_lock", t_reach)
for tt, key, lay, k, xdb in ROLL_EV:                    # landing + first roll + repeats + contacts + get-up, layer by layer
    names = lay.get("variants", [lay["wav"]])
    put(wav(names[k % len(names)]), tt, lay["gain_db"] + xdb)
    if lay is CUES["events"][key][0]:
        LOG.append((round(tt, 3), key))
for k, tt in enumerate(steps2):
    cue("footstep_hard", tt, k + 1)

# ---- beds
all_steps = np.array(steps1 + steps2)
d = RU["city_step_duck"]
step_duck = np.zeros(N)
for s_ in all_steps:
    step_duck += np.interp(T, [s_ - 0.04, s_, s_ + d["hold_s"], s_ + d["hold_s"] + d["release_s"]], [0, d["db"], d["db"], 0])
bd = RU["beds_duck_before_ignite"]
ign_duck = np.interp(T, [t_ign - bd["lead_s"] - 0.08, t_ign - bd["lead_s"], t_ign, t_ign + bd["release_s"]], [0, bd["db"], bd["db"], 0])
sb = RU["sonic_boom"]
boom_duck = np.interp(T, [t_mach - 0.01, t_mach, t_mach + sb["duck_hold_s"], t_mach + sb["duck_hold_s"] + sb["duck_release_s"]],
                      [0, sb["duck_beds_db"], sb["duck_beds_db"], 0])

height = np.interp(T, [0, t_push, t_ign + 1, t_ign + 6, t_ab, t_top, t_ab_off + 2, t_ack_u, t_td, DUR], [2, 2, 25, 200, 260, 300, 120, 40, 2, 2])
hx, hy = zip(*RU["city_by_listener_height_m"])
city_db = np.interp(height, hx, hy)
loop("city_street", np.interp(T, [0, 1.0, DUR - 2.5, DUR], [-30, 0, 0, -30]) + city_db + step_duck + ign_duck + boom_duck)
loop("robot_idle_hum", curve([(0, -30), (0.6, 0), (t_run0, 0), (t_run0 + 0.8, -30)]))

# engine: throttle 0.25 at ignition -> 1.0 cruise by +5 s; boost (military) from t_boost0; afterburner t_ab -> t_ab_off;
# cut at the unfold (P40: the press goes straight to the unfold, no brake)
thr = np.interp(T, [t_ign, t_ign + 5, t_boost0, t_ab_off, t_ab_off + 1.5, t_ack_u], [0.25, 0.8, 1.0, 1.0, 0.8, 0.8])
p0, p1 = RU["engine_pitch"]
pitch = p0 + (p1 - p0) * np.clip(0.5 * thr + 0.5 * np.clip(v / 200.0, 0, 1), 0, 1)
on = curve([(t_ign - 0.05, -40), (t_ign + 0.25, 0), (t_unfold - 0.05, 0), (t_unfold + 0.12, -60)])
mil = np.interp(T, [t_boost0, t_boost0 + 1.5, t_ab_off, t_ab_off + 1.5], [0, 1, 1, 0])
abf = RU["afterburner"]
ab = np.interp(T, [t_ab, t_ab + abf["fade_in_s"], t_ab_off, t_ab_off + abf["fade_out_s"]], [0, 1, 1, 0])
ab[T < t_ab] = 0; ab[T > t_ab_off + abf["fade_out_s"]] = 0
a0, a1 = RU["afterburner_pitch"]
ab_pitch = a0 + (a1 - a0) * np.clip((v - 200) / 200, 0, 1)
cruise_db = on + ign_duck + A.db(np.sqrt(1 - 0.7 * mil) + 1e-9) + A.db(np.sqrt(1 - 0.5 * ab) + 1e-9) + np.interp(thr, [0, 1], [-14, 0])
loop("jet_idle", on + ign_duck + np.interp(thr, [0.25, 0.6, 1.0], [0, -10, -30]), pitch)
loop("jet_roar", cruise_db, pitch)
loop("jet_roar_bright", on + ign_duck + A.db(np.sqrt(np.maximum(mil * (1 - 0.4 * ab), 0)) + 1e-9), pitch)
loop("jet_afterburner", on + A.db(np.sqrt(ab) + 1e-9) + boom_duck, ab_pitch)
loop("turbine_whine", on + ign_duck + np.interp(thr, [0, 1], [-10, 0]) + boom_duck, pitch)
loop("jetbed_original", on + ign_duck + boom_duck, np.ones(N))
loop("whistle_high", on + np.interp(thr, [0, 0.5, 1], [-40, -6, 0]) + boom_duck, pitch)
loop("engine_sub", on + A.db(np.sqrt(0.25 + 0.75 * ab) + 1e-9) + 3 * ab, pitch)

air_db = 40 * np.log10(np.clip(v, 32, 140) / 80)
air_on = curve([(t_push, -30), (t_push + 0.4, 0), (t_td - 0.1, 0), (t_td + 0.05, -40)])
loop("air_rush", air_db + air_on + ign_duck + boom_duck)
loop("air_rush", curve([(t_run_speed, -30), (t_run_speed + 0.8, -5), (DUR - 2.5, -5), (DUR, -40)]) - 5)
loop("wind_fall", curve([(t_unfold + 0.1, -24), (t_td - 0.33, -1), (t_td - 0.08, -14), (t_td, -40)]))
loop("wind_gusts_high", curve([(t_ign + 5, -30), (t_ign + 7, -4), (t_ab, -4), (t_ab + 1, -30)]))

# ------------------------------------------------------------------ master
raw = mix.copy()
m0 = A.ebur128(raw)
target = RU["master"]["target_lufs"]
gain = target - m0["I"]
for it in range(4):
    out, gr = A.lookahead_limiter(raw * A.undb(gain), ceiling_db=RU["master"]["limiter_dbtp"] - 0.3)
    m = A.ebur128(out, keep_frames=True)
    if abs(m["I"] - target) <= 0.15:
        break
    gain += target - m["I"]
fade = np.interp(T, [0, 0.3, DUR - 1.5, DUR], [0, 1, 1, 0])
out = out * fade[:, None]
A.write_wav(os.path.join(OUT, "demo_sequence.wav"), out, seed=5)
y16, _ = A.read_wav(os.path.join(OUT, "demo_sequence.wav"))
mf = A.ebur128(y16, keep_frames=True)
fr = np.array(mf["frames"])
sections = [("idle", 0, t_run0), ("run", t_run0, t_press), ("ack_push_fold_lock", t_press, t_ign), ("ignition", t_ign, t_ign + 2.5),
            ("flight_cruise", t_ign + 2.5, t_boost0), ("military_boost", t_boost0, t_ab), ("afterburner_ignite", t_ab, t_ab + 1.2),
            ("afterburner", t_ab + 1.2, t_mach - 0.05), ("sonic_boom", t_mach - 0.05, t_mach + 1.0), ("afterburner_mach1.2", t_mach + 1.0, t_ab_off),
            ("back_to_cruise", t_ab_off, t_ack_u), ("ack_unfold_fall", t_ack_u, t_td),
            ("landing", t_td, t_td + 0.6), ("roll_chain", t_td + 0.6, t_getup), ("getup_run", t_getup, DUR)]
sec = {}
for name, a, b in sections:
    # M at t covers [t-0.4, t]: take the frames whose window is mostly inside the section
    lo, hi = (a + 0.4, b) if b - a >= 0.8 else (a + 0.2, b + 0.2)      # long sections: windows fully inside
    sel = fr[(fr[:, 0] > lo) & (fr[:, 0] <= hi)] if len(fr) else np.zeros((0, 2))
    sec[name] = {"t": [round(a, 2), round(b, 2)], "M_max_lufs": round(float(sel[:, 1].max()), 1) if len(sel) else None}
loudest = max(sec.items(), key=lambda kv: kv[1]["M_max_lufs"] or -99)[0]
gdb = A.db(A.lookahead_limiter.last_gain)                      # where the limiter worked (> 1 dB), per 100 ms
lim = []
for i in range(0, N, SR // 10):
    g = float(gdb[i:i + SR // 10].min())
    if g < -1.0:
        lim.append([round(i / SR, 1), round(g, 1)])
# P41 boom check (the capture: on a phone the P40 boom was mostly the beds' duck): each crack's 250 Hz-4 kHz energy (160 ms)
# vs the afterburner bed's in the second before the boom, and a phone-speaker proxy (high-pass 300 Hz, 4th order): momentary
# max of the boom vs the afterburner before it
mono = y16.mean(1)
mid = A.fft_filter(mono, 250, 4000, 4)
edb = lambda a, b: round(float(10 * np.log10(np.mean(mid[int(a * SR):int(b * SR)] ** 2) + 1e-20)), 1)
bed = edb(t_mach - 1.0, t_mach - 0.05)
phone = A.ebur128(np.repeat(A.fft_filter(mono, 300, None, 4)[:, None], 2, 1), keep_frames=True)["frames"]
pm = lambda a, b: round(max(m for t, m in phone if a < t <= b), 1)
boom_check = {"bed_250_4k_db": bed, "crack1_250_4k_over_bed_db": round(edb(t_mach - 0.01, t_mach + 0.15) - bed, 1),
              "crack2_250_4k_over_bed_db": round(edb(t_mach + 0.37, t_mach + 0.53) - bed, 1),
              "phone_hp300_boom_M_max": pm(t_mach, t_mach + 0.9), "phone_hp300_afterburner_M_max": pm(t_ab + 1.6, t_mach - 0.05)}
boom_check["phone_boom_over_afterburner_lu"] = round(boom_check["phone_hp300_boom_M_max"] - boom_check["phone_hp300_afterburner_M_max"], 1)
rep = {"file": "demo_sequence.wav", "boom_check": boom_check, "duration_s": round(len(y16) / SR, 2), "sample_rate": SR, "channels": 2,
       "pre_master_I_lufs": m0["I"], "pre_master_TP_dbtp": m0["TP"], "master_gain_db": round(gain, 2),
       "limiter_max_gain_reduction_db": round(gr, 2), "I_lufs": mf["I"], "true_peak_dbtp": mf["TP"], "LRA_lu": mf["LRA"],
       "sample_peak_dbfs": round(A.peak_db(y16), 2), "sections": sec, "loudest_section": loudest,
       "limiter_over_1db_at_s": lim,
       "events": LOG, "built_from": "cues.json events + loops + rules only",
       "timeline_s": {"press_fold": round(t_press, 2), "ignite": round(t_ign, 2), "afterburner": round(t_ab, 2), "mach1_sonic_boom": round(t_mach, 2),
                      "top_400": round(t_top, 2), "afterburner_off": round(t_ab_off, 2), "press_unfold": round(t_ack_u, 2),
                      "touchdown": round(t_td, 2), "rolls": [round(x, 2) for x in rolls], "getup": round(t_getup, 2), "run_speed_at": round(t_run_speed, 2)},
       "roll_chain": {"v0_mps": V_UNFOLD, "repeats": len(RS["jumps"]), "repeat_speeds_mps": [round(vj, 1) for _, vj in RS["jumps"]],
                      "repeat_cue": "roll_repeat" if "roll_repeat" in CUES["events"] else "roll"}}
json.dump(rep, open(os.path.join(OUT, "demo_report.json"), "w"), indent=1)
CUES["rules"]["master"]["demo_master_gain_db"] = round(gain, 2)
CUES["rules"]["master"]["note"] = ("the gain the demo applied to the raw SFX-bus mix (cues + loops at their gain_db) before the "
                                   "-1 dBTP limiter to reach -16 LUFS; a starting value for the master submix")
if not os.environ.get("RJ_DEMO_OUT"):
    json.dump(CUES, open(os.path.join(OUT, "cues.json"), "w"), indent=1)
print(json.dumps({k: rep[k] for k in rep if k not in ("events",)}, indent=1))
