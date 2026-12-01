#!/usr/bin/env python3
"""Lambo sound (lambo_sound): the phone demo for JC's G1s checkpoint, built offline from the car's cue model (pattern:
Tools/audio/build_demo_p48.py): the engine through Tools/audio/engine_car.py's model driven by the car model
(Tools/test/car_model.py, the mirror of FRJCarModel), the tyre loops by their laws, the cues of cues_car.json and, for the robot
on foot and the guns, the jet's cues.json (the car keeps them: DA_AudioCues_Car is a full copy). Mono cues in the middle of
the stereo field (non-positional; the bullet hits 40 m away get the game's distance loss and air low-pass), no voice.

  /opt/homebrew/bin/python3 -P Tools/audio/build_demo_car.py
  -> SourceArt/car/sound/demo/lambo_sound_demo.m4a (AAC 192 kb/s, phone), lambo_sound_demo.wav, lambo_sound_demo.txt (what
     plays when), demo_report.json (loudness per section, integrated LUFS, true peak)
"""
import json, math, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR
import engine_car as E

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "test"))
import car_model as CM

SND = os.path.join(ROOT, "SourceArt", "car", "sound")
CWAV = os.path.join(SND, "wav")
JWAV = os.path.join(ROOT, "SourceArt", "audio", "wav")
OUT = os.path.join(SND, "demo")
CAR = json.load(open(os.path.join(SND, "cues_car.json")))
JET = json.load(open(os.path.join(ROOT, "SourceArt", "audio", "cues.json")))
EB = json.load(open(os.path.join(SND, "engine_bands.json")))
DUR = 92.0
N = int(DUR * SR)
mix = np.zeros(N)
SEC, EVENTS = [], []
_w = {}
RNG = np.random.default_rng(68)
DT = 1.0 / 120.0


def wav(d, name):
    if (d, name) not in _w:
        x = A.read_wav(os.path.join(d, name))[0]
        _w[(d, name)] = x if x.ndim == 1 else x.mean(1)      # mono (the jet's beds are stereo)
    return _w[(d, name)]


def put(x, t0, gain_db=0.0):
    i = int(round(t0 * SR))
    a, b = max(0, i), min(N, i + len(x))
    if b > a:
        mix[a:b] += x[a - i:b - i] * A.undb(gain_db)


def cue(key, t, k=0, extra_db=0.0, rate=1.0, dist=None, inner=25.0, label=None):
    """every layer of a cue at t + delay (variant k): the car's cue when cues_car.json has it, else the jet's (the full copy)"""
    if key in CAR["events"]:
        ev, d = CAR["events"][key], CWAV
    else:
        ev, d = JET["events"][key], JWAV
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
    EVENTS.append((round(t, 2), label or key))


def loop_env(key, t0, vols, pits, dt, d=None):
    """a loop from t0 with per-step volume (linear) and pitch arrays (step dt), read with a phase accumulator"""
    if key in CAR["loops"]:
        lp, d = CAR["loops"][key], CWAV
    else:
        lp, d = JET["loops"][key], JWAV
    x = wav(d, lp["wav"])
    n = int(len(vols) * dt * SR)
    ts = np.arange(n) / SR
    tc = np.arange(len(vols)) * dt
    v = np.interp(ts, tc, vols)
    p = np.interp(ts, tc, pits)
    pos = (np.cumsum(p) + RNG.integers(0, len(x))) % len(x)
    i = np.floor(pos).astype(int)
    fr = pos - i
    y = (x[i] * (1 - fr) + x[(i + 1) % len(x)] * fr) * v
    put(y, t0, lp["gain_db"])


def engine(t0, ctrl, fi=0.05, fo=0.08, extra_db=0.0):
    y, steps = E.render(EB, ctrl, DT)
    y = A.fades(y, fi, fo)
    put(y, t0, extra_db)
    return steps


def tyres(t0, speeds, slips=None, spin=None, airborne=None):
    v = np.array(speeds)
    on = np.ones(len(v)) if airborne is None else 1.0 - np.array(airborne)
    roll_v = np.clip((v - 1.5) / 40.0, 0, 1) ** 1.5 * on
    roll_p = np.clip(0.85 + 0.33 * v / 97.0, 0.85, 1.18)
    loop_env("tyre_roll", t0, roll_v, roll_p, DT)
    if slips is not None or spin is not None:
        s = np.abs(np.degrees(np.array(slips))) if slips is not None else np.zeros(len(v))
        sq = np.clip((s - 8.0) / 20.0, 0, 1) * np.clip(v / 10.0, 0, 1)
        if spin is not None:
            sq = np.maximum(sq, np.array(spin))
        # 0.08 s fade (one-pole)
        out, z = [], 0.0
        for q in sq:
            z += (q - z) * (1 - math.exp(-DT / 0.08)); out.append(z)
        sq_p = np.clip(0.9 + 0.006 * (s - 8.0), 0.85, 1.18)
        loop_env("tyre_squeal", t0, np.array(out) * on, sq_p, DT)
    # wind: the jet's air_rush, ~ v^2 above 30 m/s (SPEC_LAMBO 5.1)
    wv = np.clip((v - 30.0) / 67.0, 0, 1) ** 2
    if wv.max() > 0:
        loop_env("air_rush", t0, wv, np.ones(len(v)), DT)


def section(label, t0, t1):
    SEC.append((round(t0, 2), round(t1, 2), label))


def ctrl_from_model(mdl, inputs, floor=True):
    """step the car model through [(Th, Br, St, Hb, steps)]; return engine ctrl, speeds, slips, gears, shift times"""
    ctrl, v, sl, gears, shifts = [], [], [], [], []
    t = 0.0
    g0 = mdl.Gear
    for th, br, st, hb, n in inputs:
        for _ in range(n):
            mdl.Step(th, br, st, hb, DT)
            rpm = mdl.Rpm
            drive = br if mdl.bReverse else th
            if floor and (mdl.Gear == 1 or mdl.bReverse) and drive > 0:
                rpm = max(rpm, 1000.0 + (E.MODEL["launch_floor"]["rpm"] - 1000.0) * drive)
            if mdl.ShiftT > 0:
                drive = 0.0
            ctrl.append((rpm, drive))
            v.append(math.hypot(mdl.VL, mdl.VT)); sl.append(mdl.Slip); gears.append(mdl.Gear)
            if mdl.Gear != g0:
                shifts.append(t); g0 = mdl.Gear
            t += DT
    return ctrl, v, sl, gears, shifts


t = 0.6
# ---- 1. idle, two short blips
section("1 IDLE: the V12 at 1,000 rpm, two throttle blips (played +6 dB here so a phone speaker shows it; in the game the idle "
        "sits about 10 dB under full throttle)", t, t + 6.0)
idle = []
for i in range(int(6.0 / DT)):
    s = i * DT
    r, d = 1000.0, 0.0
    for b0 in (2.0, 3.6):
        if b0 <= s < b0 + 0.18:
            r, d = 1000.0 + 4200.0 * (s - b0) / 0.18, 1.0
        elif b0 + 0.18 <= s < b0 + 1.2:
            r = max(r, 1000.0 + 4200.0 * math.exp(-(s - b0 - 0.18) / 0.22))
    idle.append((r, d))
engine(t, idle, fi=0.4, extra_db=6.0)
t += 6.0 + 0.6
# ---- 2. launch through the gears to top speed (the car model: 0 -> 97 m/s in 40.6 s; shown 0 -> 6th gear, then 7th at 97)
mdl = CM.Model(CM.Params())
ctrl, v, sl, gears, shifts = ctrl_from_model(mdl, [(1.0, 0.0, 0.0, False, int(16.0 / DT))])
spin = [0.6 * max(0.0, 1.0 - vv / 6.0) for vv in v]            # wheelspin squeal at the launch
section("2 LAUNCH: full throttle from a standstill, 1st -> 6th gear (0 -> 75 m/s, 16 s of the car model)", t, t + 16.0)
engine(t, ctrl, fi=0.02, fo=0.4)
tyres(t, v, sl, spin)
for s in shifts:
    i = int(round(s / DT))
    cue("gear_shift", t + s, k=len(EVENTS), rate=float(RNG.uniform(0.96, 1.04)), label=f"gear_shift {gears[max(i - 1, 0)]} -> {gears[min(i + 1, len(gears) - 1)]}")
EVENTS.append((round(t, 2), "launch: wheelspin chirp + squeal"))
cue("tyre_chirp", t + 0.02)
t += 16.0 + 0.4
# the same run continued: 7th gear at top speed (the model from 36 s on)
mdl2 = CM.Model(CM.Params())
for _ in range(int(36.0 / DT)):
    mdl2.Step(1.0, 0.0, 0.0, False, DT)
ctrl2, v2, sl2, g2, sh2 = ctrl_from_model(mdl2, [(1.0, 0.0, 0.0, False, int(5.0 / DT))])
section("2b TOP SPEED: the same launch at 36-41 s, 7th gear, 92 -> 97 m/s (the hard cap)", t, t + 5.0)
engine(t, ctrl2, fi=0.3, fo=0.02)
tyres(t, v2, sl2)
t += 5.0
# ---- 3. lift-off at top speed: throttle off (filtered, quieter + the off-load burble), coasting, then hard braking with downshifts
mdl3 = mdl2
ctrl3, v3, sl3, g3, sh3 = ctrl_from_model(mdl3, [(0.0, 0.0, 0.0, False, int(4.0 / DT)), (0.0, 1.0, 0.0, False, int(4.6 / DT))])
section("3 LIFT-OFF at 97 m/s: throttle released, 4 s coasting; then 3b BRAKE hard 4.6 s (93 -> 45 m/s) with the downshifts", t, t + 8.6)
engine(t, ctrl3, fi=0.0, fo=0.6)
tyres(t, v3, sl3)
for s_ in sh3:
    cue("gear_shift", t + s_, k=len(EVENTS), rate=float(RNG.uniform(0.96, 1.04)), label=f"gear_shift (down to {g3[min(int(round(s_ / DT)) + 1, len(g3) - 1)]})")
EVENTS.append((round(t + 4.0, 2), "brake pedal"))
t += 8.6 + 0.8
# ---- 3c. reverse at full pedal: the rpm reaches the redline at 8.3 m/s: the rev limiter (the only place the model's rpm hits 8,500)
mdl3c = CM.Model(CM.Params())
ctrl3c, v3c, sl3c, g3c, sh3c = ctrl_from_model(mdl3c, [(0.0, 1.0, 0.0, False, int(4.2 / DT)), (0.0, 0.0, 0.0, False, int(0.6 / DT))])
section("3c REVERSE at full pedal: 0 -> 8.3 m/s, the rpm hits 8,500: the rev limiter, then the pedal lifts", t, t + 4.8)
engine(t, ctrl3c, fi=0.3, fo=0.5)
tyres(t, v3c, sl3c)
EVENTS.append((round(t + 0.25, 2), "reverse engaged (pedal held 0.25 s)"))
lim_t = next((i * DT for i, (r, d) in enumerate(ctrl3c) if r >= 8400 and d >= 0.9), None)
if lim_t is not None:
    EVENTS.append((round(t + lim_t, 2), "rev limiter (car_limiter)"))
t += 4.8 + 0.8
# ---- 4. a drift with squeal: 35 m/s in 2nd, handbrake + full steer 2 s, release with throttle
mdl4 = CM.Model(CM.Params()); mdl4.VL = 35.0; mdl4.Gear = 2
ctrl4, v4, sl4, g4, sh4 = ctrl_from_model(mdl4, [(0.6, 0.0, 0.0, False, int(0.8 / DT)), (0.5, 0.0, 1.0, True, int(2.0 / DT)),
                                                 (0.85, 0.0, 0.25, False, int(2.6 / DT))])
section("4 DRIFT: 35 m/s in 2nd, handbrake + full steer for 2 s, released on the throttle (squeal while slip > 8 deg)", t, t + 5.4)
engine(t, ctrl4, fi=0.3, fo=0.4)
tyres(t, v4, sl4)
for s_ in sh4:
    cue("gear_shift", t + s_, k=len(EVENTS), rate=float(RNG.uniform(0.96, 1.04)), label="gear_shift")
EVENTS.append((round(t + 0.8, 2), f"drift: handbrake on, max slip {max(abs(math.degrees(x)) for x in sl4):.0f} deg"))
t += 5.4 + 0.8
# ---- 4b. a ramp jump: 40 m/s in 3rd, 1.1 s in the air (wheels off: no tyre roll), the ramp landing (car_land_heavy, rule 42's loudest)
mdl4b = CM.Model(CM.Params()); mdl4b.VL = 40.0; mdl4b.Gear = 3
ctrl4b, v4b, sl4b, g4b, sh4b = ctrl_from_model(mdl4b, [(0.8, 0.0, 0.0, False, int(4.0 / DT))])
section("4b RAMP JUMP: 40 m/s, 1.1 s airborne, the ramp landing (car_land_heavy), drives on", t, t + 4.0)
engine(t, ctrl4b, fi=0.3, fo=0.5)
air_b = [1.0 if 0.8 <= i * DT < 1.9 else 0.0 for i in range(len(v4b))]
tyres(t, v4b, sl4b, airborne=air_b)
cue("car_land_heavy", t + 1.9, extra_db=float(A.db(0.9)), label="car_land_heavy (ramp landing, volume 0.9)")
t += 4.0 + 0.8
# ---- 5. the fold: the robot runs, jumps, folds in the air, the Lamborghini falls ~3 m and lands with sparks, rolls on
t5 = t
rate = 1.12                                  # the fold clip's rate at run speed (lambo_ingame_v0 smoke run)
for j in range(4):                           # the run's footsteps (A_Run at 16 m/s, ~0.38 s apart)
    cue("footstep_hard", t + 0.25 + 0.38 * j, k=j, label="footstep_hard (robot run)")
press = t + 0.25 + 0.38 * 4 - 0.14
EVENTS.append((round(press, 2), "transform pressed (F / Y)"))
cue("footstep_hard", press + 0.15833 / rate, k=4, label="footstep_hard (fold clip)")
cue("pushoff_ground", press + 0.35 / rate, label="pushoff_ground (take-off)")
cue("fold_ground", press + 0.35 / rate, label="fold_ground (car: fold_start)")
cue("lock_ground", press + 1.0 / rate, label="lock_ground (car: lock, the car is whole, in the air)")
land = press + 0.35 / rate + 1.30             # D57: fold complete 0.65 s after take-off, the car falls 0.65 s
cue("car_fold_land", land, label="car_fold_land (touchdown: impact, thump, slam, sparks, chirp, V12 blip)")
# the engine from the switch (in the air, the pedal still held from the run: gear 1 at 16 m/s), loops in over 0.3 s, then on
mdl5 = CM.Model(CM.Params()); mdl5.VL = 16.0
air = int((land - (press + 1.0 / rate)) / DT)
ctrl5, v5, sl5, g5, sh5 = ctrl_from_model(mdl5, [(0.6, 0.0, 0.0, False, air), (1.0, 0.0, 0.0, False, int(3.2 / DT))])
engine(press + 1.0 / rate, ctrl5, fi=0.3, fo=0.5)
tyres(press + 1.0 / rate, v5, sl5, airborne=[1.0] * air + [0.0] * (len(v5) - air))
for s_ in sh5:
    cue("gear_shift", press + 1.0 / rate + s_, k=len(EVENTS), rate=float(RNG.uniform(0.96, 1.04)), label="gear_shift")
t = land + 3.2
section("5 FOLD: robot run (16 m/s) -> jump -> fold in the air -> lock -> the car falls ~3 m, lands with sparks -> engine, rolls on", t5, t)
t += 0.8
# ---- 6. the unfold: driving at 15 m/s, press: the car kicks up and unfolds, the robot lands running
t6 = t
mdl6 = CM.Model(CM.Params()); mdl6.VL = 15.0
ctrl6, v6, sl6, g6, sh6 = ctrl_from_model(mdl6, [(0.5, 0.0, 0.0, False, int(1.5 / DT))])
pr = t + 1.5
EVENTS.append((round(pr, 2), "transform pressed (F / Y) in Drive"))
# the engine winds down through the unfold (loops out over 0.4 s after the press, as the car stage hides)
wind = [(max(1000.0, ctrl6[-1][0] - 6000.0 * i * DT), 0.0) for i in range(int(0.5 / DT))]
engine(t, ctrl6 + wind, fi=0.3, fo=0.4)
tyres(t, v6 + [15.0] * len(wind), sl6 + [0.0] * len(wind))
cue("unfold", pr + 0.04167, label="unfold (car: unfold_start)")
for j in range(4):
    cue("footstep_hard", pr + 1.38333 + 0.383 * j, k=j, label="footstep_hard (robot running)")
t = pr + 1.38333 + 0.383 * 4
section("6 UNFOLD: Drive at 15 m/s, transform: the car unfolds, the robot lands running", t6, t)
t += 0.6
# ---- 7. the car's guns (A9: the jet's vehicle guns on X, P48 sounds): a 2 s burst at 30 m/s, metal hits on a robot 40 m away
section("7 CAR GUNS: driving at 30 m/s in 2nd, a 2 s burst of the guns (P48 30 mm, 20 rounds/s) + its tail, metal hits on a robot 40 m away", t, t + 4.6)
mdl7 = CM.Model(CM.Params()); mdl7.VL = 30.0; mdl7.Gear = 2
ctrl7, v7, sl7, g7, sh7 = ctrl_from_model(mdl7, [(0.6, 0.0, 0.0, False, int(4.6 / DT))])
engine(t, ctrl7, fi=0.3, fo=0.6)
tyres(t, v7, sl7)
g0 = t + 0.8 + 0.12                              # P44 rules: fire after the 0.12 s spin-up, loop in over 0.04 s, out 0.03 s + tail
nl = int(2.0 / DT)
vols = [min(1.0, i * DT / 0.04) * (1.0 if i < nl - int(0.03 / DT) else max(0.0, (nl - i) * DT / 0.03)) for i in range(nl)]
loop_env("jet_guns", g0, vols, [1.0] * nl, DT)
cue("jet_guns_tail", g0 + 2.0, label="jet_guns_tail")
for j in range(40):                               # a metal hit per round at 0.6 (rules.p48), 40 m away
    cue("bullet_hit_metal", g0 + 0.04 + j / 20.0, k=j, extra_db=float(A.db(0.6)), rate=float(RNG.uniform(0.94, 1.06)), dist=40.0)
EVENTS[:] = [e for e in EVENTS if e[1] != "bullet_hit_metal"] + [(round(g0, 2), "jet_guns burst 2 s (20 rounds/s) + bullet_hit_metal x40 at 40 m")]
t += 4.6 + 0.5
end = t
y = mix[:int(end * SR)]

# ---- master: -16 LUFS integrated, -1 dBTP (look-ahead limiter at -1.3 so the AAC encode stays under -1)
st = np.repeat(y[:, None], 2, 1)
g = 0.0
for _ in range(5):
    out, gr = A.lookahead_limiter(st * A.undb(g), ceiling_db=-1.3)
    I = A.ebur128(out)["I"]
    g += -16.0 - I
    if abs(-16.0 - I) < 0.1:
        break
os.makedirs(OUT, exist_ok=True)
p_wav = os.path.join(OUT, "lambo_sound_demo.wav")
A.write_wav(p_wav, out, seed=68)
p_m4a = os.path.join(OUT, "lambo_sound_demo.m4a")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p_wav, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", p_m4a], check=True)
dec = A.decode(p_m4a, 2)
mf = A.ebur128(dec, keep_frames=True)
fr = mf["frames"]
secs = [{"t": [a, b], "what": lab, "M_max_lufs": max((m for tt, m in fr if a <= tt - 0.2 <= b + 0.2), default=None)} for a, b, lab in SEC]
rep = {"duration_s": round(end, 2), "master_gain_db": round(g, 2), "limiter_max_gain_reduction_db": round(gr, 2),
       "m4a": {"I_lufs": mf["I"], "true_peak_dbtp": mf["TP"], "LRA": mf["LRA"], "bytes": os.path.getsize(p_m4a)},
       "sections": secs, "events": sorted(EVENTS)}
json.dump(rep, open(os.path.join(OUT, "demo_report.json"), "w"), indent=1)
with open(os.path.join(OUT, "lambo_sound_demo.txt"), "w") as f:
    f.write("lambo_sound_demo.m4a: the Lamborghini's sounds for JC's G1s check (lambo_sound, Tools/audio/build_demo_car.py).\n"
            "Built offline from the game's cue model (engine_bands.json + cues_car.json + the jet's cues for the robot and guns); "
            "no voice; mono cues in the middle.\n"
            f"{rep['duration_s']} s, {mf['I']} LUFS integrated, true peak {mf['TP']} dBTP, {os.path.getsize(p_m4a) / 1e6:.2f} MB.\n\n")
    for sc in secs:
        a, b = sc["t"]
        f.write(f"{int(a // 60)}:{a % 60:05.2f} - {int(b // 60)}:{b % 60:05.2f}  {sc['what']}  (momentary max {sc['M_max_lufs']} LUFS)\n")
    f.write("\nEvents:\n")
    for tt, lab in sorted(EVENTS):
        f.write(f"  {int(tt // 60)}:{tt % 60:05.2f}  {lab}\n")
print(json.dumps({k: rep[k] for k in rep if k not in ("sections", "events")}))
for sc in secs:
    print(sc["t"], sc["M_max_lufs"], sc["what"])
