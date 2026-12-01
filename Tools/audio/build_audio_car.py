#!/usr/bin/env python3
"""Lambo sound (lambo_sound): every car sound and the car's cue table, from JC's Epidemic Sound downloads
(SourceArt/car/sound/epidemic/*.flac, ids in its index.json), the jet build's original-video cuts (~/RobotUltraBlender/sfx_orig
and the jet's processed layers SourceArt/audio/wav, rebuilt by Tools/audio/build_audio.py), and the V12 of engine_car.py.

  /opt/homebrew/bin/python3 -P Tools/audio/build_audio_car.py      (about 1 min)
  -> SourceArt/car/sound/wav/*.wav (gitignored; mono 48 kHz 16-bit, each one-shot layer peak-normalised to -1 dBTP, its
     gain_db restores the level), SourceArt/car/sound/cues_car.json (the car's overrides and additions to the jet's cue asset,
     the loops, the silenced jet keys, the triggers), SourceArt/car/sound/build_report_car.json (cue loudness: M_max LUFS of
     every car cue at its gains, the phone share above 250 Hz, peaks; the loop seam checks)

The car's cue asset /Game/RobotJet/Data/Car/DA_AudioCues_Car = a FULL copy of the jet's DA_AudioCues + this file
(Tools/ue/content/import_audio_car.py). Levels: one-shot cues are set by their momentary-max loudness (M_max, 400 ms) against
the jet's own (SourceArt/audio/build_report.json cue_loudness: landing_heavy -10.5, landing -13.6, fold_ground -15.4, unfold
-14.2, ignite_ground -17.6, lock_ground -24.9), so the car sits in the jet's mix. Rule 42's order: a ramp landing (car_land_heavy)
> the fold's touchdown (car_fold_land) > wheels-down (ignite_ground) > car_land.
"""
import glob, json, math, os, sys, zlib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR
import engine_car as E

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SND = os.path.join(ROOT, "SourceArt", "car", "sound")
EPI = os.path.join(SND, "epidemic")
WAV = os.path.join(SND, "wav")
JET = os.path.join(ROOT, "SourceArt", "audio")
JWAV = os.path.join(JET, "wav")
JCUES = json.load(open(os.path.join(JET, "cues.json")))
JLOUD = json.load(open(os.path.join(JET, "build_report.json")))["cue_loudness"]
ORIG = os.path.expanduser("~/RobotUltraBlender/sfx_orig")
CAR_PITCH = 1.08          # the car robot is 4.9 m against the jet's 8 m: its parts ring a little higher (+1.3 semitones) ...
PEAK = -1.0
REPORT = {"cues": {}, "loops": {}}
# wave file names: car_<alias>_<nn>_<tag>.wav (the cue key unless aliased: the car's wheels-down cue lives under the jet's key
# ignite_ground, but none of its files is an "ignite" / "ignition" file: SPEC_LAMBO 5.1's content check)
ALIAS = {"ignite_ground": "wheels_down"}


def stem(key):
    a = ALIAS.get(key, key)
    return a if a.startswith("car_") else "car_" + a


# ------------------------------------------------------------------ sources
def epi(name):
    return A.decode(os.path.join(EPI, name + ".flac"))


def jw(name):
    return A.read_wav(os.path.join(JWAV, name))[0]


def orig(prefix):
    return A.decode(glob.glob(os.path.join(ORIG, prefix + "_*.wav"))[0])


def seg(x, t0, t1=None):
    return x[int(round(t0 * SR)):(None if t1 is None else int(round(t1 * SR)))].copy()


def rate(x, r):
    """pitch x r (and shorter by 1 / r), linear-interpolated read"""
    if abs(r - 1.0) < 1e-6:
        return x.copy()
    return A.resample_tv(x, np.full(int((len(x) - 2) / r), r))


def fade(x, fi=0.003, fo=0.05):
    return A.fades(x, fi, fo)


def sub_thump(f0=55.0, dur=0.3, drop=0.6):
    """weight under an impact: a decaying sine sliding from f0 to f0 x drop (headphones; a phone cannot play it)"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (drop + (1 - drop) * np.exp(-t / 0.06))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (dur / 4)) * np.minimum(1.0, t / 0.002)


# ------------------------------------------------------------------ cue assembly (the jet's convention)
def momentary_max(x):
    m = A.ebur128(np.concatenate([x, np.zeros(int(0.5 * SR))]), keep_frames=True)
    return max((v for _, v in m["frames"]), default=-70.0), m


def render_layers(layers, k=0):
    """sum of the layers at their delays and relative gains (variant k); returns (audio, start offset s)"""
    t0 = min(l["delay"] for l in layers)
    parts = []
    for l in layers:
        x = l["variants"][k % len(l["variants"])] if l.get("variants") else l["x"]
        parts.append((int(round((l["delay"] - t0) * SR)), x * A.undb(l["rel_db"])))
    n = max(i + len(x) for i, x in parts)
    out = np.zeros(n)
    for i, x in parts:
        out[i:i + len(x)] += x
    return out, t0


def glue(y, target):
    """the stack as one sound at `target` LUFS momentary max, its peak held at -1.1 dBTP by the look-ahead limiter (as the
    jet's glued landing stacks); returns (audio, limiter gain reduction dB)"""
    g = target - momentary_max(y)[0]
    z, gr = y, 0.0
    for _ in range(6):
        z, gr = A.lookahead_limiter(y * A.undb(g), ceiling_db=-1.1, look_ms=3.0, release_ms=60.0)
        mm = momentary_max(z)[0]
        g += target - mm
        if abs(target - mm) < 0.1:
            break
    return z, gr


def cue(key, layers, target, note="", glued=False):
    """write the layers of `key` (mono WAVs at -1 dBTP; variants normalised together) with gain_db set so the whole cue's
    momentary max (400 ms) is `target` LUFS; returns the cues.json-style layer list. glued=True: the stack is mixed and
    limited into ONE layer per variant (its true peak <= -1 dBTP)"""
    nvar = max([len(l.get("variants") or [0]) for l in layers])
    if glued:
        outs, t0s, grs = [], [], []
        for k in range(nvar):
            y, t0 = render_layers(layers, k)
            z, gr = glue(y, target)
            outs.append(z); t0s.append(t0); grs.append(gr)
        names = []
        for vi, z in enumerate(outs):
            nm = f"{stem(key)}_01_stack_glued" + (f"_v{vi + 1}" if nvar > 1 else "") + ".wav"
            A.write_wav(os.path.join(WAV, nm), np.clip(z, -1, 1), seed=zlib.crc32(nm.encode()) & 0xffff)
            names.append(nm)
        e = {"wav": names[0], "delay": round(float(t0s[0]), 4), "gain_db": 0.0, "pitch": 1.0, "tag": "stack_glued",
             "src": "glued stack: " + "; ".join(f"{l['tag']} ({l['src']}) {l['rel_db']:+.1f} dB at {l['delay']:+.3f} s" for l in layers)}
        if nvar > 1:
            e["variants"] = names
        y = A.read_wav(os.path.join(WAV, names[0]))[0]
        m, _ = momentary_max(y)
        X = np.abs(np.fft.rfft(y)) ** 2
        f = np.fft.rfftfreq(len(y), 1 / SR)
        REPORT["cues"][key] = {"M_max_lufs": round(m, 1), "target_lufs": target, "true_peak_dbtp": round(A.db(A.true_peak(y)), 1),
                               "dur_s": round(len(y) / SR, 3), "starts_s": round(t0s[0], 3),
                               "above_250_share": round(float(X[f >= 250].sum() / (X.sum() + 1e-30)), 3), "variants": nvar,
                               "layers": [l["tag"] for l in layers], "glued_limiter_gr_db": [round(g, 1) for g in grs], "note": note}
        return [e]
    mm = [momentary_max(render_layers(layers, k)[0])[0] for k in range(nvar)]
    off = target - max(mm)
    entries = []
    for j, l in enumerate(layers, 1):
        xs = l.get("variants") or [l["x"]]
        tp = max(A.true_peak(x) for x in xs)
        norm = A.undb(PEAK) / max(tp, 1e-9)
        names = []
        for vi, x in enumerate(xs):
            nm = f"{stem(key)}_{j:02d}_{l['tag']}" + (f"_v{vi + 1}" if len(xs) > 1 else "") + ".wav"
            A.write_wav(os.path.join(WAV, nm), np.clip(x * norm, -1, 1), seed=zlib.crc32(nm.encode()) & 0xffff)
            names.append(nm)
        e = {"wav": names[0], "delay": round(float(l["delay"]), 4), "gain_db": round(float(l["rel_db"] + off - A.db(norm)), 2),
             "pitch": 1.0, "tag": l["tag"], "src": l["src"]}
        if len(names) > 1:
            e["variants"] = names
        entries.append(e)
    # the cue as the game plays it (variant 0): loudness, phone share, peak
    y, t0 = render_layers([dict(l, rel_db=e["gain_db"], x=A.read_wav(os.path.join(WAV, e["wav"]))[0], variants=None)
                           for l, e in zip(layers, entries)])
    m, meb = momentary_max(y)
    X = np.abs(np.fft.rfft(y)) ** 2
    f = np.fft.rfftfreq(len(y), 1 / SR)
    REPORT["cues"][key] = {"M_max_lufs": round(m, 1), "target_lufs": target, "true_peak_dbtp": round(A.db(A.true_peak(y)), 1),
                           "dur_s": round(len(y) / SR, 3), "starts_s": round(t0, 3),
                           "above_250_share": round(float(X[f >= 250].sum() / (X.sum() + 1e-30)), 3),
                           "variants": nvar, "layers": [e["tag"] for e in entries], "note": note}
    return entries


def L(x, rel_db, delay, tag, src, variants=None):
    return {"x": x, "rel_db": rel_db, "delay": delay, "tag": tag, "src": src, "variants": variants}


def jet_layers(key, pitch=CAR_PITCH, skip=(), gains=None):
    """the jet's processed layers of `key` (its original-video cuts) pitched for the car; delays scale with 1 / pitch"""
    out = []
    for i, l in enumerate(JCUES["events"][key], 1):
        if i in skip:
            continue
        x = rate(jw(l["wav"]), pitch)
        g = l["gain_db"] + (gains or {}).get(i, 0.0)
        tag = "jet_" + l["wav"].split("_", 2)[-1].rsplit(".", 1)[0][:40]
        out.append(L(x, g, l["delay"] / pitch, tag, f"jet {key} layer {i} ({l['wav']}) x{pitch}"))
    return out


# ------------------------------------------------------------------ loops
def loop_check(name):
    x, _ = A.read_wav(os.path.join(WAV, name))
    w20, w50 = int(0.02 * SR), int(0.05 * SR)
    near = np.concatenate([np.abs(np.diff(x[-w20:])), np.abs(np.diff(x[:w20]))])
    seam = abs(float(x[0] - x[-1])) / (float(np.median(near)) or 1e-9)
    lvl = A.rms_db(x[-w50:]) - A.rms_db(x[:w50])
    return {"seam_jump": round(seam, 2), "level_step_db": round(lvl, 2), "pass": bool(seam <= 4.0 and abs(lvl) <= 1.5)}


def tyre_squeal():
    """real squeals (Epidemic brake skids 04, 05, 01: their steady middles) joined with 80 ms cross-fades, closed into a loop,
    gain-ridden to a steady level (200 ms envelope), seam rotated"""
    parts = [seg(epi("tyre_squeal_brake_skid04_950508"), 0.40, 1.80), seg(epi("tyre_squeal_brake_skid05_e225c0"), 0.50, 1.62),
             seg(epi("tyre_squeal_brake_skid01_4b2086"), 0.28, 1.16)]
    C = int(0.08 * SR)
    w = 0.5 - 0.5 * np.cos(np.pi * (np.arange(C) + 0.5) / C)
    y = parts[0]
    for p in parts[1:]:
        y = np.concatenate([y[:-C], y[-C:] * np.sqrt(1 - w) + p[:C] * np.sqrt(w), p[C:]])
    # close: the head fades in from the tail (equal power: uncorrelated takes)
    z = y[:-C].copy()
    z[:C] = y[-C:] * np.sqrt(1 - w) + y[:C] * np.sqrt(w)
    # gain-ride to a steady level (a skid's own swell would pump on every repeat)
    win = int(0.2 * SR)
    zz = np.concatenate([z[-win:], z, z[:win]])
    env = np.sqrt(np.convolve(zz ** 2, np.ones(win) / win, mode="same"))[win:-win]
    z = z / np.maximum(env, 1e-6) * np.median(env)
    z, _ = E.rotate_for_seam(z)
    z = z * A.undb(-16.0 - E.lufs_loop(z))
    if A.peak_db(z) > PEAK:
        z *= A.undb(PEAK - A.peak_db(z))
    A.write_wav(os.path.join(WAV, "loop_tyre_squeal.wav"), z, seed=31)
    return z


def tyre_roll(sec=6.0, seed=11):
    """tyre roll on asphalt: a LAYERED BUILD (Epidemic has no clean exterior asphalt tyre roll: its tyre recordings are gravel,
    snow, dirt or interior), circular so the loop is seamless by construction: noise shaped like tyre / road noise (a broad hump
    700-1100 Hz, 6 dB/oct either side, a low road rumble 60-180 Hz, a little hiss), with a slow road-texture swell (0.3-3 Hz,
    +-1.5 dB)"""
    n = int(sec * SR)
    g = np.random.default_rng(seed)
    X = np.fft.rfft(g.standard_normal(n))
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1.0)
    hump = 1.0 / np.sqrt(1 + (f / 1100.0) ** 2) / np.sqrt(1 + (700.0 / f) ** 2)
    rumble = 0.5 / np.sqrt(1 + (f / 180.0) ** 4) / np.sqrt(1 + (60.0 / f) ** 4)
    hiss = 0.08 / np.sqrt(1 + (3500.0 / f) ** 2) / np.sqrt(1 + (f / 9000.0) ** 2)
    z = np.fft.irfft(X * (hump + rumble + hiss), n)
    M = np.fft.rfft(g.standard_normal(n))
    fm = np.fft.rfftfreq(n, 1 / SR)
    M[(fm < 0.3) | (fm > 3.0)] = 0
    mod = np.fft.irfft(M, n)
    mod = mod / (np.abs(mod).max() + 1e-12)
    z = z * A.undb(1.5 * mod)
    z, _ = E.rotate_for_seam(z)
    z = z * A.undb(-16.0 - E.lufs_loop(z))
    if A.peak_db(z) > PEAK:
        z *= A.undb(PEAK - A.peak_db(z))
    A.write_wav(os.path.join(WAV, "loop_tyre_roll.wav"), z, seed=32)
    return z


# ------------------------------------------------------------------ the engine's one-shot: the throttle blip
def blip(eb):
    """a V12 throttle blip rendered through the engine model (Tools/audio/engine_car.py): 1000 -> 6200 rpm in 0.14 s on full
    load, then it settles toward 4200 rpm on a light pedal while it fades out over 0.9 s (the car rolls on in gear: the
    engine loops take over)"""
    dt = 1.0 / 240.0
    ctrl = []
    for i in range(int(1.3 / dt)):
        t = i * dt
        if t < 0.03:
            r, d = 1000.0, 0.0
        elif t < 0.17:
            r, d = 1000.0 + 5200.0 * (t - 0.03) / 0.14, 1.0
        else:
            r, d = 4200.0 + 2000.0 * math.exp(-(t - 0.17) / 0.14), 0.3
        ctrl.append((r, d))
    y, _ = E.render(eb, ctrl, dt, gain_db=0.0)
    n = len(y)
    env = np.ones(n)
    fo = int(0.9 * SR)
    env[-fo:] = np.linspace(1, 0, fo) ** 2         # the blip hands over to the engine loops (which fade in under it)
    return fade(y * env, 0.004, 0.02)


# ------------------------------------------------------------------ build
def build():
    os.makedirs(WAV, exist_ok=True)
    eb = json.load(open(os.path.join(SND, "engine_bands.json")))
    ev = {}
    # sources
    hatch = epi("body_car_hatchback_close_8b33e1")
    door = epi("body_car_wreck_slam_door_0243da")
    rattle = epi("susp_car_heavy_rattle_f468ed")
    chirp_src = epi("tyre_squeal_brake_skid06_171a6a")
    crash02, crash04 = epi("crash_car_heavy02_5390d6"), epi("crash_car_heavy04_9bb307")
    shifts = epi("shift_porsche911_ext_multiple_ef55e3")
    imp1, imp3 = orig("impact_1"), orig("impact_3")
    spark1, spark2 = jw("skid_scrape_02_spark_scrape.wav"), jw("roll_03_spark_drag.wav")
    oa = lambda x: int(np.argmax(np.abs(x) > 0.25 * np.abs(x).max())) / SR       # first strong sample (s)

    # shared pieces
    thunk = fade(rate(seg(hatch, max(oa(hatch) - 0.004, 0)), 0.80), 0.002, 0.12)            # car body / suspension thunk, heavier
    slam = fade(seg(door, oa(door) - 0.005, oa(door) + 0.75), 0.002, 0.3)                  # a body panel slam
    springs = fade(A.fft_filter(seg(rattle, 1.0, 1.45), 150, None), 0.01, 0.2)            # the suspension's spring rattle
    c0 = 0.40
    chirp = fade(seg(chirp_src, c0, c0 + 0.32), 0.004, 0.16)                                # a short tyre chirp
    impact = fade(seg(imp1, oa(imp1) - 0.005, oa(imp1) + 0.6), 0.002, 0.25)                # the jet film's heavy landing
    debris = fade(A.fft_filter(seg(imp3, oa(imp3), oa(imp3) + 0.7), 900, None), 0.003, 0.3)
    sp1 =fade(seg(spark1, 0.0, 0.9), 0.005, 0.35)
    sp2 = fade(seg(spark2, 0.0, 0.9), 0.005, 0.35)
    m = min(len(sp1), len(sp2))
    sparks = sp1[:m] + 0.6 * sp2[:m]
    bl = blip(eb)
    A.write_wav(os.path.join(SND, "checks", "blip_check.wav"), bl / max(np.abs(bl).max(), 1e-9) * A.undb(-1), seed=7)

    # ---- transformations (the jet's original-video cuts, pitched x1.08 for the smaller body; car-body layers for its weight)
    ev["fold_ground"] = cue("fold_ground", jet_layers("fold_ground", skip=(2,)) + [
        L(springs, -17.0, 0.12, "car_body_rattle", "Epidemic susp_car_heavy_rattle_f468ed 1.0-1.45 s, high-passed 150 Hz")],
        -15.5, "the jet's fold-while-running cut (transform_2) and its ka-chunk detail (transform_4) at x1.08; the jet's long "
               "'fold body that builds' dropped (the car's fold is 0.65 s: P61 'really fast'); a car suspension rattle under it")
    ev["fold_air"] = cue("fold_air", jet_layers("fold_air", skip=(2,)) + [
        L(springs, -17.0, 0.12, "car_body_rattle", "Epidemic susp_car_heavy_rattle_f468ed 1.0-1.45 s, high-passed 150 Hz")],
        -15.5, "air fold (A6): the jet's fold-in-the-air cut (transform_5) + detail at x1.08 + the car rattle")
    ev["lock_ground"] = cue("lock_ground", jet_layers("lock_ground") + [
        L(thunk, -6.0, 0.0, "car_body_thunk", "Epidemic body_car_hatchback_close_8b33e1 at x0.80 (a car body closing, heavier)")],
        -20.5, "the jet's lock snap (lock_3) + metal ring at x1.08 + a car body thunk: the panels close into the Lamborghini")
    ev["lock_air"] = cue("lock_air", jet_layers("lock_air") + [
        L(thunk, -6.0, 0.0, "car_body_thunk", "Epidemic body_car_hatchback_close_8b33e1 at x0.80")],
        -20.5, "air lock: the jet's lock_1 + ring at x1.08 + the car body thunk")
    ev["unfold"] = cue("unfold", jet_layers("unfold", skip=(4,)) + [
        L(springs, -18.0, 0.10, "car_body_rattle", "Epidemic susp_car_heavy_rattle_f468ed 1.0-1.45 s")],
        -14.5, "the jet's unfold cut (transform_1) + whoosh-clank + mechanical plateau at x1.08 (tuck clank dropped) + rattle")
    ev["unfold_lock"] = cue("unfold_lock", jet_layers("unfold_lock") + [
        L(thunk, -10.0, 0.0, "car_body_thunk", "Epidemic body_car_hatchback_close_8b33e1 at x0.80")],
        -20.5, "the jet's settle lock (lock_4) + ring + reach servo at x1.08 + a lighter body thunk")
    ev["crash_unfold"] = cue("crash_unfold", jet_layers("crash_unfold"), JLOUD["crash_unfold"]["M_max_lufs"],
                             "the jet's emergency unfold layers at x1.08 (the car's crash path unfolds into the falling robot)")
    # ---- wheels down (SPEC_LAMBO 5.1 ignite_ground row): impact cut + suspension thump + tyre chirp + V12 blip into the engine
    wheels = [L(impact, -9.0, 0.0, "impact_orig", "sfx_orig impact_1 (the jet film's landing), first 0.6 s"),
              L(thunk, -3.0, 0.0, "suspension_thump", "Epidemic body_car_hatchback_close_8b33e1 at x0.80"),
              L(sub_thump(52.0, 0.35), -15.0, 0.0, "sub", "synth: 52 Hz sliding sine"),
              L(chirp, -8.0, 0.01, "tyre_chirp", "Epidemic tyre_squeal_brake_skid06_171a6a 0.40-0.72 s"),
              L(springs, -16.0, 0.03, "springs", "Epidemic susp_car_heavy_rattle_f468ed 1.0-1.45 s"),
              L(bl, -3.0, 0.05, "v12_blip", "the engine model: 1000 -> 6200 -> 2600 rpm (engine_car.py loops)")]
    ev["ignite_ground"] = cue("ignite_ground", wheels, -16.0, glued=True, note=
                              "wheels down: plays at the fold clip's `ignite` event when the clip has one at wheels-down (r8B has none: "
                              "see car_fold_land)")
    ev["ignite_air"] = []
    ev["afterburner_ignite"] = []
    # ---- the fold's touchdown (P61: the car falls ~3 m and lands with sparks flying, rolling on)
    ev["car_fold_land"] = cue("car_fold_land", [
        L(impact, -7.0, 0.0, "impact_orig", "sfx_orig impact_1, first 0.6 s"),
        L(thunk, -2.0, 0.0, "suspension_thump", "Epidemic body_car_hatchback_close_8b33e1 at x0.80"),
        L(slam, -9.0, 0.005, "body_slam", "Epidemic body_car_wreck_slam_door_0243da, the slam + 0.75 s"),
        L(sub_thump(48.0, 0.4), -13.0, 0.0, "sub", "synth: 48 Hz sliding sine"),
        L(sparks, -7.0, 0.01, "sparks", "the jet's spark scrape + spark drag (skid_scrape_02, roll_03)"),
        L(chirp, -6.0, 0.02, "tyre_chirp", "Epidemic tyre_squeal_brake_skid06_171a6a 0.40-0.72 s"),
        L(debris, -14.0, 0.02, "debris", "sfx_orig impact_3, high-passed 900 Hz"),
        L(bl, -4.0, 0.12, "v12_blip", "the engine model blip, 0.12 s after the touchdown")], -15.0,
        "the Drive touchdown right after a fold (instead of car_land_*): impact + thump + slam + sparks + chirp + the V12 coming in",
        glued=True)
    # ---- Drive landings (by the touchdown's vertical speed, as RJCarCharacter's Kind 0 / 1 / 2) and wall hits
    ev["car_land_light"] = cue("car_land_light", [
        L(thunk, 0.0, 0.0, "suspension_thump", "Epidemic body_car_hatchback_close_8b33e1 at x0.80"),
        L(springs, -12.0, 0.02, "springs", "Epidemic susp_car_heavy_rattle_f468ed 1.0-1.45 s"),
        L(chirp, -12.0, 0.01, "tyre_chirp", "Epidemic tyre_squeal_brake_skid06_171a6a")], -21.0, "a kerb drop or a short hop", glued=True)
    ev["car_land"] = cue("car_land", [
        L(impact, -10.0, 0.0, "impact_orig", "sfx_orig impact_1, first 0.6 s"),
        L(A.fft_filter(thunk, 90, None), -3.0, 0.0, "suspension_thump", "Epidemic body_car_hatchback_close_8b33e1 at x0.80, high-passed 90 Hz"),
        L(slam, -9.0, 0.005, "body_slam", "Epidemic body_car_wreck_slam_door_0243da"),
        L(sub_thump(52.0, 0.35), -14.0, 0.0, "sub", "synth"),
        L(chirp, -5.0, 0.01, "tyre_chirp", "Epidemic tyre_squeal_brake_skid06_171a6a"),
        L(springs, -12.0, 0.03, "springs", "Epidemic susp_car_heavy_rattle_f468ed")], -17.0, "a jump landing on four wheels", glued=True)
    ev["car_land_heavy"] = cue("car_land_heavy", [
        L(impact, -5.0, 0.0, "impact_orig", "sfx_orig impact_1, first 0.6 s"),
        L(thunk, -1.0, 0.0, "suspension_thump", "Epidemic body_car_hatchback_close_8b33e1 at x0.80"),
        L(slam, -6.0, 0.005, "body_slam", "Epidemic body_car_wreck_slam_door_0243da"),
        L(sub_thump(46.0, 0.45), -11.0, 0.0, "sub", "synth"),
        L(sparks, -10.0, 0.01, "sparks", "the jet's spark scrape + drag"),
        L(chirp, -6.0, 0.01, "tyre_chirp", "Epidemic tyre_squeal_brake_skid06_171a6a"),
        L(debris, -12.0, 0.02, "debris", "sfx_orig impact_3, high-passed 900 Hz")], -14.0,
        "a ramp landing (rule 42: the loudest landing; above car_fold_land and ignite_ground)", glued=True)
    hit = fade(seg(crash04, oa(crash04) - 0.02, oa(crash04) + 0.9), 0.003, 0.4)
    ev["car_wall_hit"] = cue("car_wall_hit", [L(hit, 0.0, 0.0, "car_crash_short", "Epidemic crash_car_heavy04_9bb307, onset + 0.9 s"),
                                             L(thunk, -6.0, 0.0, "body_thunk", "Epidemic body_car_hatchback_close_8b33e1 at x0.80")],
                              -16.5, "Drive wall hit (instead of the robot's wall_hit)", glued=True)
    # crashes: the two heavy car crashes as variants, trimmed to the run-in + impact + debris
    v1 = fade(A.fft_filter(seg(crash02, max(oa(crash02) - 0.12, 0)), 70, None), 0.005, 0.8)
    v2 = fade(A.fft_filter(seg(crash04, max(oa(crash04) - 0.12, 0)), 70, None), 0.005, 0.8)
    ev["crash_impact"] = cue("crash_impact", [L(v1, 0.0, -0.12, "car_crash_metal", "Epidemic crash_car_heavy02_5390d6 / heavy04_9bb307", [v1, v2]),
                                              L(sub_thump(44.0, 0.5), -16.0, 0.0, "sub", "synth")], -14.0,
                             "the car hits a wall (the car crash path): a car's metal crash, 2 variants (high-passed 70 Hz)", glued=True)
    # ---- gear shifts: four single exterior shift clacks (Epidemic Porsche 911 ext shifts), + a short exhaust bark from the V12
    # the Porsche's exterior shifts are low drivetrain thunks (phone share 2-5 %): 4 thunks (variants) + its one sharp
    # mechanical click (t = 0.25 s, the only strong energy above 1 kHz) on top, + the V12 bark
    thunks = []
    for t in (0.61, 3.73, 6.20, 8.76):
        s = seg(shifts, t - 0.12, t + 0.25)
        p = int(np.argmax(np.abs(s)))
        thunks.append(fade(seg(s, max(p / SR - 0.006, 0), p / SR + 0.18), 0.002, 0.08))
    hc = A.fft_filter(shifts, 1000, None, order=2)
    s = seg(hc, 0.20, 0.32)
    p = int(np.argmax(np.abs(s)))
    click = fade(seg(s, max(p / SR - 0.004, 0), p / SR + 0.07), 0.001, 0.04)      # the click itself: high-passed 1 kHz
    mid = A.read_wav(os.path.join(WAV, "loop_car_e5033.wav"))[0]
    nb = int(0.14 * SR)
    bark = mid[:nb] * np.exp(-np.arange(nb) / SR / 0.035) * np.minimum(1, np.arange(nb) / (0.004 * SR))
    ev["gear_shift"] = cue("gear_shift", [L(thunks[0], -2.0, 0.0, "shift_thunk", "Epidemic shift_porsche911_ext_multiple_ef55e3 (drivetrain thunk)", thunks),
                                          L(click, -5.0, 0.0, "shift_click", "Epidemic shift_porsche911_ext_multiple_ef55e3 0.25 s click, high-passed 1 kHz"),
                                          L(bark, -4.0, 0.03, "exhaust_bark", "the V12's 5033 rpm band, 0.14 s decaying burst")],
                           -23.0, "every gear change (pitch +-4 % per trigger: PitchSpread gear_shift 0.04)")
    # ---- the character switch (A5) and its deny (lead, Nov 30): played by the switch code from the CAR's asset in both directions
    # (RJGameModeSwitch.cpp: PlayCue at the press, the 0.2 s dip starts then); the transformation family (servo + air), not a UI beep
    sw_whoosh = rate(jw("punch_whoosh_02_servo_whoosh.wav"), 1.15)          # servo whoosh, peak 157 ms -> 137 ms
    sw_air = seg(jw("punch_whoosh_01_swing_air.wav"), 0.0, 0.42)            # the air body, peak 70 ms
    sw_whir = rate(jw("ack_fold_02_servo_whir_up.wav"), 1.2)                # rising servo whir, peak 163 ms -> 136 ms
    sw_ring = A.fft_filter(rate(jw("lock_ground_02_metal_ring.wav"), 1.2), 2000, None)   # a thin metal shimmer
    env = lambda x, n: fade(x[:int(n * SR)], 0.004, 0.18)
    ev["char_switch"] = cue("char_switch", [
        L(env(sw_whoosh, 0.45), 0.0, 0.0, "servo_whoosh", "the jet's punch_whoosh_02 servo whoosh (sfx_orig run whine family) at x1.15"),
        L(env(sw_air, 0.42), -4.0, 0.03, "air", "the jet's punch_whoosh_01 swing air, +0.03 s"),
        L(env(sw_whir, 0.22), -6.0, 0.0, "servo_whir_up", "the jet's ack_fold_02 servo whir up at x1.2"),
        L(env(sw_ring, 0.4), -16.0, 0.0, "shimmer", "the jet's lock_ground_02 metal ring at x1.2, high-passed 2 kHz")], -18.0,
        "the character switch (Tab / D-pad Up): an energy-burst whoosh peaking ~0.1 s after the press, the middle of the 0.2 s dip",
        glued=True)
    dn_tick = fade(rate(jw("ack_unfold_01_hydraulic_tick.wav"), 0.85), 0.004, 0.06)                # a soft low hydraulic clunk
    dn_whir = fade(seg(rate(jw("ack_unfold_02_servo_whir_down.wav"), 0.85), 0.0, 0.2), 0.01, 0.08)  # a servo that winds down
    dn_body = fade(A.fft_filter(thunk, None, 1500), 0.004, 0.08)[:int(0.2 * SR)]
    ev["deny"] = cue("deny", [
        L(dn_tick, 0.0, 0.0, "soft_clunk", "the jet's ack_unfold_01 hydraulic tick at x0.85, 4 ms fade-in"),
        L(dn_whir, -6.0, 0.02, "servo_down", "the jet's ack_unfold_02 servo whir down at x0.85, first 0.2 s"),
        L(dn_body, -10.0, 0.0, "body", "Epidemic body_car_hatchback_close_8b33e1 at x0.80, low-passed 1.5 kHz")], -22.0,
        "the switch refused / the car's CanHopFold() false exit (SPEC 3.6 deny pip): short, soft, never startles", glued=True)
    ev["tyre_chirp"] = cue("tyre_chirp", [L(chirp, 0.0, 0.0, "tyre_chirp", "Epidemic tyre_squeal_brake_skid06_171a6a 0.40-0.72 s")], -21.0,
                           "optional: a launch with wheelspin, a hard brake start")
    ev["car_blip"] = cue("car_blip", [L(bl, 0.0, 0.0, "v12_blip", "the engine model blip")], -16.0,
                         "optional: the V12 blip alone (already inside ignite_ground and car_fold_land)")

    # ---- loops
    tyre_squeal(); tyre_roll()
    loops = {}
    for b in eb["bands"]:
        loops[b["key"]] = {"wav": b["wav"], "gain_db": eb["loop_gain_db"], "rpm": b["rpm"], "drive": "engine band (engine_bands.json)"}
    loops["car_limiter"] = {"wav": eb["limiter"]["wav"], "gain_db": eb["loop_gain_db"], "rpm": eb["limiter"]["rpm"], "drive": "rev limiter"}
    loops["car_offload"] = {"wav": eb["offload"]["wav"], "gain_db": eb["loop_gain_db"], "rpm": eb["offload"]["rpm"], "drive": "throttle off"}
    loops["tyre_roll"] = {"wav": "loop_tyre_roll.wav", "gain_db": -10.0,
                          "drive": "any wheel on the ground: volume clamp((v - 1.5) / 40, 0, 1)^1.5 (v in m/s), pitch clamp(0.85 + 0.33 v / 97, 0.85, 1.18)"}
    loops["tyre_squeal"] = {"wav": "loop_tyre_squeal.wav", "gain_db": -6.0,
                            "drive": "slip > 8 deg or wheelspin (rule 38 / 42): volume clamp((|slip_deg| - 8) / 20, 0, 1) x clamp(v / 10, 0, 1), "
                                     "wheelspin (gear 1, pedal > 0.9, v < 6 m/s): 0.6 x (1 - v / 6); fade 0.08 s; pitch clamp(0.9 + 0.006 (|slip_deg| - 8), 0.85, 1.18)"}
    for k, l in loops.items():
        REPORT["loops"][k] = loop_check(l["wav"])
        x, _ = A.read_wav(os.path.join(WAV, l["wav"]))
        REPORT["loops"][k].update({"seconds": round(len(x) / SR, 3), "peak_dbfs": round(A.peak_db(x), 2), "lufs_file": round(E.lufs_loop(x), 1)})
    silence_loops = ["jet_idle", "jet_roar", "jet_roar_bright", "jet_afterburner", "turbine_whine", "whistle_idle", "whistle_high",
                     "jetbed_original", "engine_sub"]
    out = {
        "about": "SourceArt/car/sound/cues_car.json (lambo_sound, Tools/audio/build_audio_car.py): DA_AudioCues_Car = a FULL copy of "
                 "the jet's DA_AudioCues (every event and loop key) with these changes. Layers as the jet's cues.json (wav, delay = s "
                 "from the event, gain_db, pitch, variants).",
        "built": __import__("time").strftime("%Y-%m-%d %H:%M"),
        "events": ev,
        "silent_events": ["ignite_air", "afterburner_ignite"],
        "loops": loops,
        "silent_loops": silence_loops,
        "pitch_spread": {"gear_shift": 0.04},
        "engine_bands": "SourceArt/car/sound/engine_bands.json",
        "triggers": {
            "fold_ground / fold_air": "clip event fold_start (CueForEvent, unchanged)",
            "lock_ground / lock_air": "clip event lock (unchanged)",
            "ignite_ground": "clip event ignite when the fold clip has one at wheels down (unchanged CueForEvent); r8B's fold has no ignite",
            "ignite_air": "silent (an empty layer list)",
            "unfold": "clip event unfold_start (unchanged)",
            "unfold_lock": "clip event reach (the car's unfold clips have none: transforms may fire it at the first foot strike)",
            "crash_unfold / crash_impact": "the crash path (unchanged keys)",
            "car_fold_land": "NEW, C++: the first Drive touchdown within 2.5 s after a fold's switch_t when no ignite_ground played in "
                             "that fold, INSTEAD of car_land_*; volume 1",
            "car_land_light / car_land / car_land_heavy": "NEW, C++: every other Drive touchdown, in place of landing_light / landing / "
                                                         "landing_heavy at RJCarCharacter.cpp:1123 (same Kind 0/1/2, same volume clamp(0.4 + Vz / 15, 0.4, 1))",
            "car_wall_hit": "NEW, C++: Drive wall hits, in place of wall_hit at RJCarCharacter.cpp:1005 (same volume)",
            "gear_shift": "NEW, C++: once per gear change of FRJCarModel (never twice within 0.35 s, rule 42)",
            "tyre_chirp / car_blip": "NEW, optional",
            "char_switch": "NEW (A5): the switch code at the press (RJGameModeSwitch.cpp, PlayCue from the CAR's asset in both directions), "
                           "peak ~0.1 s = the middle of the 0.2 s dip; C++ scale today 0.8",
            "deny": "NEW: a refused switch and the car's CanHopFold() false exit (SPEC 3.6 deny pip); C++ scale today 0.5",
            "loops": "TickVehicleLoops: the engine model of engine_bands.json + tyre_roll / tyre_squeal laws above; the jet loop keys "
                     "listed in silent_loops carry no sound (FRJLoopCue.Sound = None)"},
    }
    json.dump(out, open(os.path.join(SND, "cues_car.json"), "w"), indent=1)
    # the rule-42 order on the M_max table
    c = REPORT["cues"]
    REPORT["rule42_levels"] = {
        "car_land_heavy > car_fold_land": [c["car_land_heavy"]["M_max_lufs"], c["car_fold_land"]["M_max_lufs"],
                                           c["car_land_heavy"]["M_max_lufs"] > c["car_fold_land"]["M_max_lufs"]],
        "car_land_heavy > ignite_ground": [c["car_land_heavy"]["M_max_lufs"], c["ignite_ground"]["M_max_lufs"],
                                           c["car_land_heavy"]["M_max_lufs"] > c["ignite_ground"]["M_max_lufs"]],
        "ignite_ground > lock_ground (its 0.3 s window)": [c["ignite_ground"]["M_max_lufs"], c["lock_ground"]["M_max_lufs"],
                                                          c["ignite_ground"]["M_max_lufs"] > c["lock_ground"]["M_max_lufs"]]}
    REPORT["peaks_ok"] = all(v["true_peak_dbtp"] <= -1.0 + 0.05 for v in c.values())
    REPORT["phone_ok"] = {k: v["above_250_share"] for k, v in c.items() if v["above_250_share"] < 0.25}
    json.dump(REPORT, open(os.path.join(SND, "build_report_car.json"), "w"), indent=1)
    loudness_table()
    return out


def loudness_table():
    """build_report_car.json `cue_loudness`: the jet report's table format (SourceArt/audio/build_report.json, read by the jet's
    rule 15) for EVERY event key of DA_AudioCues_Car: the car's cues from this build, the unchanged jet cues from the jet's report,
    the silent ones as None; so a rule-42 checker reads one table (level = M_max_lufs + the trigger's cue_db)"""
    rp = os.path.join(SND, "build_report_car.json")
    rep = json.load(open(rp))
    car = json.load(open(os.path.join(SND, "cues_car.json")))
    tab = {}
    for k in sorted(set(JCUES["events"]) | set(car["events"])):
        if k in car.get("silent_events", []):
            tab[k] = None
        elif k in rep["cues"]:
            c = rep["cues"][k]
            tab[k] = {"dur_s": c["dur_s"], "starts_s": c["starts_s"], "M_max_lufs": c["M_max_lufs"], "true_peak_dbtp": c["true_peak_dbtp"],
                      "from": "car"}
        elif k in JLOUD:
            tab[k] = dict(JLOUD[k], **{"from": "jet"})
    rep["cue_loudness"] = tab
    json.dump(rep, open(rp, "w"), indent=1)
    return tab


if __name__ == "__main__":
    if sys.argv[1:] == ["report"]:            # only the loudness table (no wave is written)
        t = loudness_table()
        print(len(t), "keys;", sum(1 for v in t.values() if v and v["from"] == "car"), "car,", sum(1 for v in t.values() if v and v["from"] == "jet"),
              "jet,", sum(1 for v in t.values() if v is None), "silent")
        sys.exit(0)
    os.makedirs(os.path.join(SND, "checks"), exist_ok=True)
    build()
    for k, v in REPORT["cues"].items():
        print(f"{k:18s} M_max {v['M_max_lufs']:6.1f} (target {v['target_lufs']}) TP {v['true_peak_dbtp']:5.1f} >250 {v['above_250_share']:.2f} {v['dur_s']} s")
    for k, v in REPORT["loops"].items():
        print(f"loop {k:14s} {v}")
    print("rule42", REPORT["rule42_levels"])
    print("peaks_ok", REPORT["peaks_ok"], "phone (<0.25 above 250 Hz):", REPORT["phone_ok"])
