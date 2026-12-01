#!/usr/bin/env python3
"""Offline soundtrack for a rendered bot take (m2_capture), built from the take's per-frame CSV alone, the way the game
plays sound (non-positional: the camera follows the robot, so cues sit at the centre):

  * event layers: every cue key in the CSV `cues` column (space/';' separated) plays every layer of that cue in
    SourceArt/audio/cues.json at event_t + delay with its gain_db (variants rotate per key, as the game does);
    the lock plays 6 dB lower when the ignition follows within 0.125 s (rules.lock_near_ignite);
  * loops (cues.json loops, gain_db added): per-frame target gains from mode / speed / throttle / height, smoothed
    (one-pole, crossfades between modes), engine loops pitched 0.92-1.12 by throttle (rules.engine_pitch);
    throttle is rebuilt from the logged inputs (boost -> 1, brake / JetBrake -> idle, else cruise by speed);
    air rush by rules.air_rush_speed_db; city by listener height (rules.city_by_listener_height_m) with the per-step duck;
    beds duck before an ignition (rules.beds_duck_before_ignite);
  * master: one gain to -16 LUFS integrated, then a look-ahead limiter (ceiling -2.6 dB so the AAC lands <= -1 dBTP) (Tools/audio/audiolib, read only).

Usage: build_soundtrack.py <take.csv> <out.wav> --t0 <s> --dur <s> [--report out.json]
  t0 = CSV time of the first video frame, dur = video length.
Reads Tools/audio/audiolib.py and SourceArt/audio (never writes there)."""
import argparse, csv, json, math, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "audio"))
import audiolib as A  # noqa: E402
from audiolib import SR  # noqa: E402

AUD = os.path.join(ROOT, "SourceArt", "audio")
CUES = json.load(open(os.path.join(AUD, "cues.json")))
EV, LP, RU = CUES["events"], CUES["loops"], CUES["rules"]

ap = argparse.ArgumentParser()
ap.add_argument("csv"); ap.add_argument("out")
ap.add_argument("--t0", type=float, default=0.0); ap.add_argument("--dur", type=float, required=True)
ap.add_argument("--report")
ap.add_argument("--ceiling", type=float, default=-2.6, help="limiter ceiling dBTP (sample domain); AAC adds ~1.5 dB of overshoot, so -2.6 here = <= -1 dBTP in the AAC")
args = ap.parse_args()

rows = list(csv.DictReader(open(args.csv)))
t = np.array([float(r["t"]) for r in rows]) - args.t0
mode = np.array([int(r["mode"]) for r in rows])
spd = np.array([float(r["speed"]) for r in rows]) / 100.0          # m/s
spd_h = np.array([float(r["speed_h"]) for r in rows]) / 100.0
vz = np.array([float(r["vz"]) for r in rows]) / 100.0
agl = np.array([float(r["agl"]) for r in rows]) / 100.0
boost = np.array([float(r["in_boost"]) for r in rows])
brake = np.array([float(r["in_brake"]) for r in rows])
cues_col = [r["cues"] for r in rows]

DUR = args.dur
N = int(round(DUR * SR))
T = np.arange(N) / SR
mix = np.zeros((N, 2))
_w = {}
LOG = []


def wav(name):
    if name not in _w:
        _w[name] = A.read_wav(os.path.join(AUD, "wav", name))[0]
    return _w[name]


def put(x, t0, gain_db=0.0):
    x = x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)
    i = int(round(t0 * SR))
    a, b = max(0, i), min(N, i + len(x))
    if b > a:
        mix[a:b] += x[a - i:b - i] * A.undb(gain_db)


# ------------------------------------------------------------------ event cues
count = {}
events = []                         # (t, key)
for ti, c in zip(t, cues_col):
    for key in c.replace(";", " ").split():
        events.append((float(ti), key))
ign_times = [e[0] for e in events if e[1].startswith("ignite")]
unknown = set()
for ti, key in events:
    if key not in EV:
        unknown.add(key); continue
    k = count.get(key, 0); count[key] = k + 1
    extra = 0.0
    skip_tag = None
    if key.startswith("lock") and any(0 <= it - ti <= RU["lock_near_ignite"]["within_s"] for it in ign_times):
        extra = RU["lock_near_ignite"]["gain_db"]; skip_tag = RU["lock_near_ignite"]["skip_layer_tags_containing"]
    for lay in EV[key]:
        if skip_tag and skip_tag in lay.get("tag", ""):
            continue
        names = lay.get("variants", [lay["wav"]])
        x = wav(names[k % len(names)])
        p = lay.get("pitch", 1.0)
        if abs(p - 1.0) > 1e-3:
            x = A.resample_tv(x, np.full(int(len(x) / p), p)) if x.ndim == 1 else x
        put(x, ti + lay["delay"], lay["gain_db"] + extra)
    LOG.append((round(ti, 3), key))

# ------------------------------------------------------------------ per-frame loop targets (dB, before the loop's gain_db)
OFF = -80.0
ground = np.isin(mode, [0, 1, 7])            # Robot, Dash, Land
jet = np.isin(mode, [3, 4])                  # Jet, JetBrake
air_robot = np.isin(mode, [2, 5, 6])         # Fold, Unfold, Fall

# throttle rebuilt from inputs: boost -> 1, brake / JetBrake -> idle, else neutral = cruise by speed (eases to 80 m/s)
thr_t = np.where(boost > 0.5, 1.0, np.where((brake > 0.5) | (mode == 4), 0.02,
                 np.clip(0.45 + 0.35 * (spd - 20) / 60, 0.3, 0.8)))
thr = np.zeros_like(thr_t); cur = 0.25
for i in range(len(t)):
    dt = (t[i] - t[i - 1]) if i else 1 / 60
    if jet[i]:
        cur += (thr_t[i] - cur) * (1 - math.exp(-dt / 0.6))
    else:
        cur = 0.25                             # ignition starts at 0.25 (film)
    thr[i] = cur
p0, p1 = RU["engine_pitch"]
pitch = p0 + (p1 - p0) * thr

eng_on = np.where(jet, 0.0, OFF)
cam_h = np.clip(agl + 5.0, 2, 400)
hx, hy = zip(*RU["city_by_listener_height_m"])
city = np.interp(cam_h, hx, hy)
air = 40 * np.log10(np.clip(spd, 32, 140) / 80)
falling = air_robot & (vz < -3)
tg = {
    "jet_roar": eng_on + np.interp(thr, [0, 1], [-14, 0]) + np.where(boost > 0.5, -6.0, 0.0),
    "jet_roar_bright": np.where(jet & (boost > 0.5), 0.0, OFF),
    "turbine_whine": eng_on + np.interp(thr, [0, 1], [-10, 0]),
    "jetbed_original": eng_on,
    "whistle_high": eng_on + np.interp(thr, [0, 0.5, 1], [-40, -6, 0]),
    "whistle_idle": np.where(jet & (thr < 0.3), 0.0, OFF),
    "engine_sub": np.where(jet & (vz < -30), 0.0, OFF),
    "air_rush": np.where(jet | air_robot, air, np.where(ground & (spd_h > 12), air - 5.0, OFF)),
    "wind_fall": np.where(falling, np.interp(-vz, [3, 15, 40], [-24, -6, 0]), OFF),
    "wind_gusts_high": np.where(agl > 100, np.interp(agl, [100, 250], [-12, -4]), OFF),
    "city_street": city + np.where(jet, -3.0, 0.0),
    "robot_idle_hum": np.where(ground & (spd_h < 1.0), 0.0, OFF),
    "walk_servo": np.where(ground & (spd_h >= 1.0) & (spd_h < 8.0), 0.0, OFF),
}

# smoothing (one-pole on linear amplitude, per frame) = the crossfades between modes
TAU = {"default": 0.25, "city_street": 0.8, "air_rush": 0.3, "jet_roar_bright": 0.5, "wind_gusts_high": 1.0}


def smooth(db_arr, tau):
    g = A.undb(db_arr); out = np.empty_like(g); cur = g[0]
    for i in range(len(g)):
        dt = (t[i] - t[i - 1]) if i else 1 / 60
        cur += (g[i] - cur) * (1 - math.exp(-dt / tau)); out[i] = cur
    return out


# engine cut: the engine loops end over 0.12 s at the unfold (the engine_cut cue carries the tail)
duck_frames = np.zeros(len(t))
bd = RU["beds_duck_before_ignite"]
step_t = [e[0] for e in events if e[1].startswith("footstep")]
sd = RU["city_step_duck"]


def at_samples(arr):
    return np.interp(T, t, arr)


ign_duck = np.zeros(N)
for it in ign_times:
    ign_duck += np.interp(T, [it - bd["lead_s"] - 0.08, it - bd["lead_s"], it, it + bd["release_s"]], [0, bd["db"], bd["db"], 0])
step_duck = np.zeros(N)
for s in step_t:
    step_duck += np.interp(T, [s - 0.04, s, s + sd["hold_s"], s + sd["hold_s"] + sd["release_s"]], [0, sd["db"], sd["db"], 0])

rate_s = at_samples(pitch)
for key, target in tg.items():
    if key not in LP:
        continue
    g = smooth(target, TAU.get(key, TAU["default"]))
    gs = at_samples(g) * A.undb(LP[key]["gain_db"])
    if key in ("city_street",):
        gs = gs * A.undb(step_duck + ign_duck)
    elif key in ("jet_roar", "jet_roar_bright", "turbine_whine", "jetbed_original", "air_rush"):
        gs = gs * A.undb(ign_duck)
    if gs.max() < 1e-4:
        continue
    x = wav(LP[key]["wav"]); x = x if x.ndim == 2 else x[:, None]
    n = len(x)
    rate = rate_s if key in ("jet_roar", "jet_roar_bright", "turbine_whine", "whistle_high", "whistle_idle", "engine_sub") else np.ones(N)
    pos = (np.concatenate([[0.0], np.cumsum(rate[:-1])]) + (hash(key) % 997) / 997 * n) % n
    i = pos.astype(np.int64); fr = (pos - i)[:, None]
    y = x[i] * (1 - fr) + x[(i + 1) % n] * fr
    y = y * gs[:, None]
    if y.shape[1] == 1:
        y = np.repeat(y, 2, 1)
    mix += y

# ------------------------------------------------------------------ master: -16 LUFS, -1 dBTP
raw = mix.copy()
m0 = A.ebur128(raw)
target = RU["master"]["target_lufs"]
gain = target - m0["I"]
for it in range(5):
    out, gr = A.lookahead_limiter(raw * A.undb(gain), ceiling_db=args.ceiling)
    m = A.ebur128(out)
    if abs(m["I"] - target) <= 0.15:
        break
    gain += target - m["I"]
fade = np.interp(T, [0, 0.3, DUR - 1.0, DUR], [0, 1, 1, 0])
out = out * fade[:, None]
A.write_wav(args.out, out, seed=7)
y16, _ = A.read_wav(args.out)
mf = A.ebur128(y16, keep_frames=True)
fr = np.array(mf["frames"]) if mf.get("frames") else np.zeros((0, 2))
loudest = None
if len(fr):
    k = int(np.argmax(fr[:, 1])); loudest = [round(float(fr[k, 0]), 2), round(float(fr[k, 1]), 1)]
rep = {"csv": args.csv, "out": args.out, "t0": args.t0, "dur": DUR, "integrated_lufs": mf["I"], "true_peak_dbtp": mf["TP"],
       "lra": mf["LRA"], "master_gain_db": round(gain, 2), "momentary_max_at": loudest, "events": LOG,
       "unknown_cue_keys": sorted(unknown)}
if args.report:
    json.dump(rep, open(args.report, "w"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k != "events"}), f"events={len(LOG)}")
