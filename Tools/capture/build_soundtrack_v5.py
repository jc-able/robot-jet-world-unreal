#!/usr/bin/env python3
"""Offline soundtrack for rendered bot takes, P40 version (p40_capture). Same method as build_soundtrack.py (m2_capture),
moved to the NEW SourceArt/audio/cues.json (cues cut from JC's original videos + generated loops, P40 keys):

  * event layers: every cue key in the CSV `cues` column plays every layer of that cue (variants rotate per key, as the
    game does) at event_t + delay with its gain_db; lock_near_ignite as before; the `roll` cue gets rules.roll_chain.speed_db
    (+6*log10(clamp(v, 20, 80) / 20) dB) so every roll of a chain is a fresh variant, louder when faster;
  * `sonic_boom` ducks the beds (rules.sonic_boom duck_beds_db / hold / release), the boom itself is 2D;
  * engine loops as SourceArt/audio/build_demo.py drives them: jet_idle / jet_roar (cruise) / jet_roar_bright (military,
    by speed 80 -> 200 m/s) / jet_afterburner (CSV column `ab`, fade in rules.afterburner.fade_in_s, out fade_out_s, pitch
    rules.afterburner_pitch by speed 200 -> 400 m/s, jet_roar_bright 0.6 and jet_roar 0.3 under it, engine_sub +3 dB) /
    turbine_whine / jetbed_original / whistle_high / whistle_idle / engine_sub; engine pitch rules.engine_pitch from
    0.5 x throttle + 0.5 x speed / 200; throttle rebuilt from the logged inputs (boost -> 1, brake -> idle, else cruise);
  * beds: air_rush (rules.air_rush_speed_db; on the ground -5 dB above 12 m/s, so the roll chain slides on air), wind_fall,
    wind_gusts_high, city_street (by listener height, per-step duck), robot_idle_hum, walk_servo;
  * several takes can be joined with hard picture cuts: each --seg is (csv, t0, dur) in video order; an event's tail is
    faded out over 0.3 s after its segment ends; loop gains are re-initialised at the cut (no smoothing across it);
  * master: one gain to -16 LUFS integrated, then a look-ahead limiter (ceiling -2.6 dB so the AAC lands <= -1 dBTP).

Usage: build_soundtrack_v5.py <out.wav> --seg <take.csv> <t0> <dur> [--seg ...] [--report out.json]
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
ap.add_argument("out")
ap.add_argument("--seg", nargs=3, action="append", required=True, metavar=("CSV", "T0", "DUR"))
ap.add_argument("--report")
ap.add_argument("--ceiling", type=float, default=-2.6)
args = ap.parse_args()

# ------------------------------------------------------------------ rows of all segments on the video timeline
cols = {k: [] for k in ("t", "mode", "spd", "spd_h", "vz", "agl", "boost", "brake", "ab", "seg")}
cues_col = []
segs = []
off = 0.0
for si, (path, t0s, durs) in enumerate(args.seg):
    t0, dur = float(t0s), float(durs)
    for r in csv.DictReader(open(path)):
        tv = float(r["t"]) - t0
        if tv < -0.5 or tv > dur + 0.02:
            continue
        cols["t"].append(tv + off); cols["mode"].append(int(r["mode"]))
        cols["spd"].append(float(r["speed"]) / 100); cols["spd_h"].append(float(r["speed_h"]) / 100)
        cols["vz"].append(float(r["vz"]) / 100); cols["agl"].append(float(r["agl"]) / 100)
        cols["boost"].append(float(r["in_boost"])); cols["brake"].append(float(r["in_brake"]))
        cols["ab"].append(float(r.get("ab") or 0)); cols["seg"].append(si)
        cues_col.append(r["cues"] if 0 <= tv <= dur else "")
    segs.append((off, off + dur, path, t0))
    off += dur
for k in cols:
    cols[k] = np.array(cols[k])
t, mode, spd, spd_h, vz, agl = cols["t"], cols["mode"], cols["spd"], cols["spd_h"], cols["vz"], cols["agl"]
boost, brake, abcol, segi = cols["boost"], cols["brake"], cols["ab"], cols["seg"]
DUR = off
N = int(round(DUR * SR))
T = np.arange(N) / SR
mix = np.zeros((N, 2))
_w = {}
LOG = []


def wav(name):
    if name not in _w:
        _w[name] = A.read_wav(os.path.join(AUD, "wav", name))[0]
    return _w[name]


def put(buf, x, t0, gain_db=0.0):
    x = x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)
    i = int(round(t0 * SR))
    a, b = max(0, i), min(N, i + len(x))
    if b > a:
        buf[a:b] += x[a - i:b - i] * A.undb(gain_db)


# ------------------------------------------------------------------ event cues
events = []
for ti, c, s in zip(t, cues_col, segi):
    for key in c.replace(";", " ").split():
        events.append((float(ti), key, int(s)))
ign_times = [e[0] for e in events if e[1].startswith("ignite")]
boom_times = [e[0] for e in events if e[1] == "sonic_boom"]
unknown = set()
count = {}
segbuf = [np.zeros((N, 2)) for _ in segs]
for ti, key, s in events:
    if key not in EV:
        unknown.add(key); continue
    k = count.get(key, 0); count[key] = k + 1
    extra, skip_tag = 0.0, None
    if key.startswith("lock") and any(0 <= it - ti <= RU["lock_near_ignite"]["within_s"] for it in ign_times):
        extra = RU["lock_near_ignite"]["gain_db"]; skip_tag = RU["lock_near_ignite"]["skip_layer_tags_containing"]
    rate, d0 = 1.0, 0.0
    if key == "roll":
        vr = float(np.interp(ti, t, spd_h))
        same_row_landing = any(e[1] == "landing" and abs(e[0] - ti) < 1e-3 for e in events)
        if same_row_landing:          # the first roll (touchdown): layers on clip time from the touchdown, as before
            extra += 6 * math.log10(min(max(vr, 20), 80) / 20)
        else:                          # a roll-chain repeat (RJCharacter::TickEvents): volume clamp(v / 40, 0.7, 1); the layers
            # play on clip time from the jump back (RollChainLoopStart 0.30 -> LoopEnd 0.69 = 0.39 clip s per repeat), so they
            # are squeezed into the repeat's real period (rate = 0.39 / period)
            extra += 20 * math.log10(min(max(vr / 40.0, 0.7), 1.0))
            nxt = [e[0] for e in events if e[1] == "roll" and e[0] > ti + 1e-3]
            period = (nxt[0] - ti) if nxt else 0.28
            rate = min(max(0.39 / max(period, 1e-3), 1.0), 3.0)
            d0 = min(l["delay"] for l in EV[key])
    for lay in EV[key]:
        if skip_tag and skip_tag in lay.get("tag", ""):
            continue
        names = lay.get("variants", [lay["wav"]])
        x = wav(names[k % len(names)])
        p = lay.get("pitch", 1.0)
        if abs(p - 1.0) > 1e-3 and x.ndim == 1:
            x = A.resample_tv(x, np.full(int(len(x) / p), p))
        dl = lay["delay"] if rate == 1.0 else (lay["delay"] - d0) / rate
        put(segbuf[s], x, ti + dl, lay["gain_db"] + extra)
    LOG.append((round(ti, 3), key, round(extra, 1)))
for s, (a, b, _, _) in enumerate(segs):
    w = np.interp(T, [a - 1e-3, a, b, b + 0.3], [0, 1, 1, 0]) if s else np.interp(T, [b, b + 0.3], [1, 0])
    mix += segbuf[s] * w[:, None]

# ------------------------------------------------------------------ per-frame loop targets (dB, before the loop's gain_db)
OFF = -80.0
ground = np.isin(mode, [0, 1, 7])
jet = np.isin(mode, [3, 4])
air_robot = np.isin(mode, [2, 5, 6])
cut = np.r_[True, segi[1:] != segi[:-1]]          # first frame of each segment

thr_t = np.where(boost > 0.5, 1.0, np.where((brake > 0.5) | (mode == 4), 0.02, np.clip(0.45 + 0.35 * (spd - 20) / 60, 0.3, 0.8)))
thr = np.zeros_like(thr_t); cur = 0.25
abs_ = np.zeros_like(thr_t); ca = 0.0
fi, fo = RU["afterburner"]["fade_in_s"], RU["afterburner"]["fade_out_s"]
for i in range(len(t)):
    dt = (t[i] - t[i - 1]) if i and not cut[i] else 1 / 60
    if cut[i]:
        cur = thr_t[i] if jet[i] else 0.25
        ca = float(abcol[i] > 0.5 and jet[i])
    if jet[i]:
        cur += (thr_t[i] - cur) * (1 - math.exp(-dt / 0.6))
    else:
        cur = 0.25
    thr[i] = cur
    want = 1.0 if (abcol[i] > 0.5 and jet[i]) else 0.0
    ca = min(want, ca + dt / fi) if want > ca else max(want, ca - dt / fo)
    abs_[i] = ca
ab = abs_
p0, p1 = RU["engine_pitch"]
pitch = p0 + (p1 - p0) * np.clip(0.5 * thr + 0.5 * np.clip(spd / 200.0, 0, 1), 0, 1)
a0, a1 = RU["afterburner_pitch"]
ab_pitch = a0 + (a1 - a0) * np.clip((spd - 200) / 200, 0, 1)
mil = np.clip((spd - 80) / 120, 0, 1) * np.where(jet, 1, 0)
on = np.where(jet, 0.0, OFF)


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-6))


cam_h = np.clip(agl + 5.0, 2, 400)
hx, hy = zip(*RU["city_by_listener_height_m"])
city = np.interp(cam_h, hx, hy)
air = 40 * np.log10(np.clip(spd, 32, 140) / 80)
falling = air_robot & (vz < -3)
tg = {
    "jet_idle": on + np.interp(thr, [0.25, 0.6, 1.0], [0, -10, -30]),
    "jet_roar": on + db(np.sqrt(1 - 0.7 * mil)) + db(np.sqrt(1 - 0.7 * ab)) + np.interp(thr, [0, 1], [-14, 0]),
    "jet_roar_bright": on + db(np.sqrt(np.maximum(mil * (1 - 0.4 * ab), 0))),
    "jet_afterburner": on + db(np.sqrt(ab)),
    "turbine_whine": on + np.interp(thr, [0, 1], [-10, 0]),
    "jetbed_original": on,
    "whistle_high": on + np.interp(thr, [0, 0.5, 1], [-40, -6, 0]),
    "whistle_idle": np.where(jet & (thr < 0.3), 0.0, OFF),
    "engine_sub": on + db(np.sqrt(0.25 + 0.75 * ab)) + 3 * ab + np.where(vz < -30, 3.0, 0.0),
    "air_rush": np.where(jet | air_robot, air, np.where(ground & (spd_h > 12), air - 5.0, OFF)),
    "wind_fall": np.where(falling, np.interp(-vz, [3, 15, 40], [-24, -6, 0]), OFF),
    "wind_gusts_high": np.where(agl > 100, np.interp(agl, [100, 250], [-12, -4]), OFF),
    "city_street": city + np.where(jet, -3.0, 0.0),
    "robot_idle_hum": np.where(ground & (spd_h < 1.0), 0.0, OFF),
    "walk_servo": np.where(ground & (spd_h >= 1.0) & (spd_h < 8.0), 0.0, OFF),
}
TAU = {"default": 0.25, "city_street": 0.8, "air_rush": 0.3, "jet_roar_bright": 0.5, "wind_gusts_high": 1.0, "jet_afterburner": 0.05}


def smooth(db_arr, tau):
    g = A.undb(db_arr); out = np.empty_like(g); c = g[0]
    for i in range(len(g)):
        if cut[i]:
            c = g[i]
        dt = (t[i] - t[i - 1]) if i else 1 / 60
        c += (g[i] - c) * (1 - math.exp(-max(dt, 0) / tau)); out[i] = c
    return out


def at_samples(arr):
    return np.interp(T, t, arr)


bd = RU["beds_duck_before_ignite"]
ign_duck = np.zeros(N)
for it in ign_times:
    ign_duck += np.interp(T, [it - bd["lead_s"] - 0.08, it - bd["lead_s"], it, it + bd["release_s"]], [0, bd["db"], bd["db"], 0])
sb = RU["sonic_boom"]
boom_duck = np.zeros(N)
for bt in boom_times:
    boom_duck += np.interp(T, [bt - 0.01, bt, bt + sb["duck_hold_s"], bt + sb["duck_hold_s"] + sb["duck_release_s"]],
                           [0, sb["duck_beds_db"], sb["duck_beds_db"], 0])
sd = RU["city_step_duck"]
step_duck = np.zeros(N)
for s_ in [e[0] for e in events if e[1].startswith("footstep")]:
    step_duck += np.interp(T, [s_ - 0.04, s_, s_ + sd["hold_s"], s_ + sd["hold_s"] + sd["release_s"]], [0, sd["db"], sd["db"], 0])

PITCHED = ("jet_idle", "jet_roar", "jet_roar_bright", "turbine_whine", "whistle_high", "whistle_idle", "engine_sub")
rate_eng = at_samples(pitch)
rate_ab = at_samples(ab_pitch)
loop_peak = {}
for key, target in tg.items():
    if key not in LP:
        continue
    g = smooth(target, TAU.get(key, TAU["default"]))
    gs = at_samples(g) * A.undb(LP[key]["gain_db"])
    if key == "city_street":
        gs = gs * A.undb(step_duck + ign_duck + boom_duck)
    elif key == "jet_afterburner":
        gs = gs * A.undb(0.5 * boom_duck)
    elif key in ("jet_idle", "jet_roar", "jet_roar_bright", "turbine_whine", "jetbed_original", "whistle_high", "air_rush"):
        gs = gs * A.undb(ign_duck + boom_duck)
    if gs.max() < 1e-4:
        continue
    loop_peak[key] = round(float(A.db(gs.max())), 1)
    x = wav(LP[key]["wav"]); x = x if x.ndim == 2 else x[:, None]
    n = len(x)
    rate = rate_eng if key in PITCHED else (rate_ab if key == "jet_afterburner" else np.ones(N))
    pos = (np.concatenate([[0.0], np.cumsum(rate[:-1])]) + (hash(key) % 997) / 997 * n) % n
    i = pos.astype(np.int64); fr = (pos - i)[:, None]
    y = (x[i] * (1 - fr) + x[(i + 1) % n] * fr) * gs[:, None]
    if y.shape[1] == 1:
        y = np.repeat(y, 2, 1)
    mix += y

# ------------------------------------------------------------------ master: -16 LUFS, -1 dBTP
raw = mix.copy()
m0 = A.ebur128(raw)
target = RU["master"]["target_lufs"]
gain = target - m0["I"]
for _ in range(5):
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
frm = np.array(mf["frames"]) if mf.get("frames") else np.zeros((0, 2))
loudest = None
if len(frm):
    k = int(np.argmax(frm[:, 1])); loudest = [round(float(frm[k, 0]), 2), round(float(frm[k, 1]), 1)]
rep = {"segments": [{"csv": p, "t0": t0, "video_from": a, "video_to": b} for a, b, p, t0 in segs], "out": args.out, "dur": DUR,
       "integrated_lufs": mf["I"], "true_peak_dbtp": mf["TP"], "lra": mf["LRA"], "master_gain_db": round(gain, 2),
       "momentary_max_at": loudest, "loop_peak_gain_db": loop_peak, "events": LOG, "unknown_cue_keys": sorted(unknown)}
if args.report:
    json.dump(rep, open(args.report, "w"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k != "events"}), f"events={len(LOG)}")
