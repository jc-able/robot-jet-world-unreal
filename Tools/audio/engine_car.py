#!/usr/bin/env python3
"""Lambo sound (lambo_sound): the car's V12 engine, built from real recordings, and its offline model.

Epidemic Sound has no V12, V10 or Lamborghini recording (searched Nov 30: "Lamborghini", "V12", "V10", "supercar", "Ferrari",
"Aston Martin", "Audi R8", "Jaguar", "exotic sports car"; the supercar files there are track pass-bys with Doppler). Its one
complete steady-RPM set of a high-revving engine is the Mazda RX-8 Renesis series (Takes 07-15, "Onboard, Designed", idle and
1k ... 8k RPM, each a ~8-10 s loop; ids in SourceArt/car/sound/epidemic/index.json). The V12 is built from it:

  A twin-rotor Wankel fires twice per eccentric-shaft turn (fundamental f = 2 x rpm / 60, harmonics at multiples of f / 2);
  a V12 fires six times per crank turn. An n-tap comb, y(t) = (1/n) sum_k x(t + k / (n f/2)), keeps only the multiples of
  n x f/2 and cancels every other harmonic, so n = 6 turns the rotor recorded at rpm R into the six-pulses-per-turn firing
  pattern of a V12 at the SAME rpm R (its pitch 6 x R / 60), with the recording's own timbre (intake, exhaust, load). n = 4, 5,
  7, 8 give the V12 rpm 5 x n x f, used to fill gaps between the recorded rpms. A little of the dry take (DRY) keeps its grit.
  Applied in the frequency domain on a seamless loop, so the loop stays seamless (circular).

Recorded rpm of a band = 10 x (n x f / 2) / 1 = 5 n f: the V12 rpm whose firing frequency equals the band's (measured by a
harmonic-sum pitch fit over 24 harmonics of the whole take, +-0.01 Hz).

  engine_car.py build            -> SourceArt/car/sound/wav/loop_car_*.wav + SourceArt/car/sound/engine_bands.json
  engine_car.py sweep            -> the offline 0 -> 97 m/s launch through the model: sweep_report (dips at the cross-fades)
"""
import json, math, os, sys, zlib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SND = os.path.join(ROOT, "SourceArt", "car", "sound")
EPI = os.path.join(SND, "epidemic")
WAV = os.path.join(SND, "wav")
sys.path.insert(0, os.path.join(ROOT, "Tools", "test"))

TAKES = {   # take -> (FLAC, labelled rotor rpm)
    "0k": ("eng_rx8_designed_0k_idle_f08b31", 800), "1k": ("eng_rx8_designed_1k_2b5791", 1000),
    "2k": ("eng_rx8_designed_2k_82f150", 2000), "3k": ("eng_rx8_designed_3k_2c5575", 3000),
    "4k": ("eng_rx8_designed_4k_359b4d", 4000), "5k": ("eng_rx8_designed_5k_243d2c", 5000),
    "6k": ("eng_rx8_designed_6k_0e41a2", 6000), "7k": ("eng_rx8_designed_7k_814a28", 7000),
    "8k": ("eng_rx8_designed_8k_028715", 8000)}
# the bands, low -> high: (key, take, comb taps n). Adjacent recorded rpms differ by <= x1.334 (< 1.18 / 0.85 = 1.388), so every
# rpm from 823 to 9325 is covered with each loop pitched only within 0.85-1.18 (SPEC_LAMBO 5.1). The contract-2 keys car_idle /
# car_low / car_mid / car_high are four of the bands; the others fill the gaps ("a gap wider than that gets more loops, not
# more stretch", 5.1).
BANDS = [("car_idle", "1k", 6), ("car_e1291", "1k", 8), ("car_e1551", "2k", 4), ("car_e1938", "2k", 5),
         ("car_low", "2k", 6), ("car_e3095", "3k", 6), ("car_e3564", "4k", 5), ("car_mid", "4k", 6),
         ("car_e5033", "5k", 6), ("car_e6168", "6k", 6), ("car_e6998", "7k", 6), ("car_high", "8k", 6)]
DRY = 0.12                   # the dry take's share in each band (grit; -18 dB)
LUFS_FILE = -16.0            # every band file at the same loudness; the model's gain law shapes rpm / load
PITCH = (0.85, 1.18)
GEARS = {"count": 7, "top_mps": [25.8, 38.1, 50.0, 61.5, 72.7, 85.1, 100.0], "up": 0.98, "down": 0.55,
         "shift_cut_s": 0.06, "shift_cut_mul": 0.3, "rpm_idle": 1000.0, "rpm_red": 8500.0, "vmax_mps": 97.0,
         "rev_max_mps": 8.3, "rpm_law": "rpm = RpmIdle + (RpmRed - RpmIdle) x min(max(VL, 0) / GearTop[gear], 1); reverse: x |VL| / VRevMax",
         "source": "Source/RobotJetWorld/Public/RJCarModel.h FRJCarParams defaults (DA_Car sets none of these: make_config_car.py, "
                   "docs/status/lambo_tuning_table.md)"}
# the engine model (the transforms agent copies these into C++ defaults; Tools/audio/engine_car.py Model mirrors them)
MODEL = {
    "rpm_smooth_up_s": 0.05, "rpm_smooth_down_s": 0.11,
    "load_smooth_s": 0.05,
    "launch_floor": {"rpm": 3800.0, "note": "gear 1 or reverse with the drive pedal held: rpm_sound = max(rpm, 1000 + (3800 - 1000) x Drive) "
                     "(the clutch slips at a launch; without it the V12 would crawl up from idle while the car leaps forward)"},
    "gain_on_db": {"idle": -3.0, "red": 0.0, "law": "G_on = idle + (red - idle) x clamp(log2(rpm / 1000) / log2(8.5), 0, 1)"},
    "off_db": -9.0, "off_lpf_hz": 1800.0,
    "gain_law": "G = G_off + (G_on - G_off) x L,  G_off = G_on + off_db, L = the smoothed drive pedal (0..1)",
    "offload": {"key": "car_offload", "rpm": "engine_bands.json offload.rpm", "law": "volume (1 - L) x window(rpm) x G_on, pitch clamp(rpm / offload.rpm, 0.85, 1.18)"},
    "limiter": {"key": "car_limiter", "on": "rpm_sound >= RpmRed - 100 and Drive >= 0.9", "fade_s": 0.05,
                "law": "replaces car_high (equal power over fade_s); pitch rpm_sound / rpm_lim"},
    "shift": {"cue": "gear_shift", "law": "on every gear change (C++ Gear differs from last frame): play gear_shift once (never "
              "twice within 0.35 s, rule 42); for an upshift the load target is 0 for ShiftCut (0.06 s) = a short off-load dip"},
}


def load(name):
    return A.decode(os.path.join(EPI, name + ".flac"))


def fit_f(x, lo, hi, K=24, step=0.01):
    """the firing frequency: the harmonic-sum maximum (K harmonics, log magnitude, +-2 bins) on the whole-file spectrum"""
    n = len(x)
    X = np.log10(np.abs(np.fft.rfft(x * np.hanning(n))) + 1e-9)
    df = SR / n
    best = (lo, -1e9)
    for f in np.arange(lo, hi, step):
        s = 0.0
        for k in range(1, K + 1):
            i = int(round(k * f / df))
            if i + 3 >= len(X):
                break
            s += X[max(i - 2, 0):i + 3].max()
        if s > best[1]:
            best = (f, s)
    return float(best[0])


def seamless(x, f1, xf_s=0.06):
    """loop length L near the end whose continuation x[L:L+C] best matches the head x[0:C] (normalised correlation, searched
    over two e-shaft turns), then the head is cross-faded (raised cosine) from that continuation: y[L-1] -> y[0] is the take's
    own x[L-1] -> x[L]"""
    C = int(xf_s * SR)
    P = int(2.0 / f1 * SR) + 2
    hi = len(x) - C - 1
    head = x[:C]
    best = (hi, -2.0)
    for L in range(hi - P, hi + 1):
        seg = x[L:L + C]
        c = float(np.dot(seg, head) / (np.linalg.norm(seg) * np.linalg.norm(head) + 1e-12))
        if c > best[1]:
            best = (L, c)
    L = best[0]
    w = 0.5 - 0.5 * np.cos(np.pi * (np.arange(C) + 0.5) / C)
    y = x[:L].copy()
    y[:C] = x[:C] * w + x[L:L + C] * (1 - w)
    return y, best[1]


def comb(y, f1, n, dry):
    """keep the multiples of n x f1 (n taps, spacing 1 / (n f1)); circular (the loop stays seamless). The dry take is added at
    `dry` x the comb output's RMS (relative: the take's own fundamental never outweighs the V12 harmonics)"""
    N = len(y)
    Y = np.fft.rfft(y)
    fr = np.fft.rfftfreq(N, 1 / SR)
    tau = 1.0 / (n * f1)
    H = sum(np.exp(2j * np.pi * fr * k * tau) for k in range(n)) / n
    z = np.fft.irfft(Y * H, N)
    return z + dry * y * (np.sqrt(np.mean(z * z)) / (np.sqrt(np.mean(y * y)) + 1e-12))


def presence(z, rpm):
    """phone presence: a smooth high shelf from 300 Hz of clip(13 - 4.5 log2(rpm / 1000), 0, 13) dB (+13 at idle, +3.6 at 4300,
    0 from 7300: a V12's low bands carry their firing fundamental under 250 Hz, which a phone speaker cannot play; continuous in
    rpm so neighbouring bands keep the same balance), and under 1500 rpm a 70 Hz high-pass (the idle's sub)"""
    gdb = float(np.clip(13.0 - 4.5 * math.log2(rpm / 1000.0), 0.0, 13.0))
    N = len(z)
    Z = np.fft.rfft(z)
    f = np.maximum(np.fft.rfftfreq(N, 1 / SR), 1.0)
    sh = 1.0 / (1.0 + (300.0 / f) ** 2)          # 0 -> 1 around 300 Hz
    H = A.undb(gdb * sh)
    if rpm < 1500:
        H = H / (1.0 + (70.0 / f) ** 4)
    return np.fft.irfft(Z * H, N)


def rotate_for_seam(z, seam_max=4.0, level_max=1.5):
    """the loop is seamless everywhere (circular), so put its start where the skill's loop_seam_check reads it best: the
    smallest sample step against the local median step, with the 50 ms either side at the same level"""
    N = len(z)
    w20, w50 = int(0.02 * SR), int(0.05 * SR)
    zz = np.concatenate([z, z])
    d = np.abs(np.diff(zz))
    best = (0, 1e9)
    for r in range(w50, N + w50, max(1, N // 4000)):
        typ = np.median(np.concatenate([d[r - w20:r - 1], d[r:r + w20 - 1]])) + 1e-12
        seam = abs(zz[r] - zz[r - 1]) / typ
        a = np.sqrt(np.mean(zz[r - w50:r] ** 2)) + 1e-12
        b = np.sqrt(np.mean(zz[r:r + w50] ** 2)) + 1e-12
        lv = abs(20 * np.log10(a / b))
        score = max(seam / seam_max, lv / level_max)
        if score < best[1]:
            best = (r, score)
    r = best[0] % N
    return np.concatenate([z[r:], z[:r]]), r


def lufs_loop(x):
    return A.ebur128(np.concatenate([x, x]))["I"]


def build():
    os.makedirs(WAV, exist_ok=True)
    takes = {}
    for t, (name, rpm_lab) in TAKES.items():
        x = load(name)
        f_lab = rpm_lab * 2 / 60.0
        f = fit_f(x, f_lab * 0.75, f_lab * 1.3)
        y, corr = seamless(x, f / 2)
        takes[t] = {"x": y, "f": f, "rotor_rpm": f * 30.0, "splice_corr": corr, "name": name}
    bands = []
    for key, t, n in BANDS:
        tk = takes[t]
        f1 = tk["f"] / 2
        rpm = 10.0 * n * f1
        z = presence(comb(tk["x"], f1, n, DRY), rpm)
        z, rot = rotate_for_seam(z)
        g = LUFS_FILE - lufs_loop(z)
        z = z * A.undb(g)
        pk = A.peak_db(z)
        if pk > -1.0:
            z = z * A.undb(-1.0 - pk)
        fn = f"loop_{key}.wav"
        A.write_wav(os.path.join(WAV, fn), z, seed=zlib.crc32(key.encode()) & 0xffff)
        # the pitch track of the built loop: the harmonic-sum fit (12 harmonics) around its firing frequency, whole loop and per
        # 1 s window (the rpm it plays at pitch 1.0)
        zf = fit_f(z, n * f1 * 0.88, n * f1 * 1.12, K=12, step=0.02)
        win = [fit_f(z[i:i + SR], zf * 0.95, zf * 1.05, K=12, step=0.05) for i in range(0, len(z) - SR + 1, SR // 2)]
        bands.append({"key": key, "rpm": round(rpm, 1), "rpm_pitch_track": round(10.0 * zf, 1),
                      "rpm_track_1s_sd_pct": round(100.0 * float(np.std(win)) / float(np.mean(win)), 2),
                      "wav": fn, "take": t, "source": tk["name"], "comb_taps": n,
                      "rotor_rpm": round(tk["rotor_rpm"], 1), "firing_hz": round(n * f1, 2), "seconds": round(len(z) / SR, 4),
                      "splice_corr": round(tk["splice_corr"], 3), "start_rotation_s": round(rot / SR, 4), "peak_dbfs": round(A.peak_db(z), 2), "lufs": round(lufs_loop(z), 2)})
        print(key, bands[-1])
    # throttle-off layer: the 2k take's low burble (dry, uncombed), low-passed, quieter (-6 dB under the bands' loudness)
    tk = takes["2k"]
    z = A.fft_filter(tk["x"], 40, 700, order=2, circular=True)
    z, _ = rotate_for_seam(z)
    z = z * A.undb(LUFS_FILE - 9.0 - lufs_loop(z))
    A.write_wav(os.path.join(WAV, "loop_car_offload.wav"), z, seed=101)
    off = {"key": "car_offload", "rpm": 3500.0, "wav": "loop_car_offload.wav", "take": "2k", "source": tk["name"], "comb_taps": None,
           "seconds": round(len(z) / SR, 4), "peak_dbfs": round(A.peak_db(z), 2), "lufs": round(lufs_loop(z), 2),
           "what": "throttle off: the 2k take's own low burble (no comb), 40-700 Hz, 9 dB under the bands; an undertone of the "
                   "filtered, quieter bands (the main off-load sound is the bands at off_db with the off_lpf_hz low-pass)",
           "window_rpm": [2200.0, 2975.0, 4130.0, 5500.0],
           "window_law": "weight 0 below 2200, linear to 1 at 2975, 1 to 4130 (where its pitch rpm / 3500 stays in 0.85-1.18), "
                         "linear to 0 at 5500, 0 above (its pitch is clamped outside 2975-4130, so it only fades there)"}
    # rev limiter: the top band with a 12 Hz fuel-cut bounce (an integer count of cuts in the loop: seamless)
    top = [b for b in bands if b["key"] == "car_high"][0]
    z0, _ = A.read_wav(os.path.join(WAV, top["wav"]))
    N = len(z0)
    cuts = max(1, int(round(N / SR * 12.0)))
    per = N / cuts
    ph = (np.arange(N) % per) / per                      # 0..1 within each cut cycle
    # amplitude: on for 62 % of the cycle, -14 dB in the cut, 4 ms raised-cosine edges
    edge = 0.004 * SR / per
    def ramp(a, b):
        return np.clip((ph - a) / edge, 0, 1) * np.clip((b - ph) / edge, 0, 1)
    on = ramp(0.0, 0.62)
    amp = A.undb(-14.0) + (1 - A.undb(-14.0)) * on
    # pitch: the rpm sags 3 % through the cut and recovers (rate around 1, integrated phase stays inside the loop)
    sag = 1.0 - 0.03 * np.sin(np.pi * np.clip((ph - 0.62) / 0.38, 0, 1))
    pos = np.cumsum(sag)
    pos = pos * (N / pos[-1])                            # exactly one pass over the loop per loop: seamless
    zz = np.concatenate([z0, z0[:4]])
    i = np.floor(pos).astype(int) % N
    fr = pos - np.floor(pos)
    zl = (zz[i] * (1 - fr) + zz[i + 1] * fr) * amp
    zl, _ = rotate_for_seam(zl)
    zl = zl * A.undb(LUFS_FILE - lufs_loop(zl))
    if A.peak_db(zl) > -1.0:
        zl = zl * A.undb(-1.0 - A.peak_db(zl))
    A.write_wav(os.path.join(WAV, "loop_car_limiter.wav"), zl, seed=102)
    lim = {"key": "car_limiter", "rpm": top["rpm"], "wav": "loop_car_limiter.wav", "take": "8k", "source": top["source"],
           "comb_taps": 6, "seconds": round(N / SR, 4), "cuts_per_s": round(cuts / (N / SR), 3), "peak_dbfs": round(A.peak_db(zl), 2),
           "lufs": round(lufs_loop(zl), 2), "what": "car_high with a fuel-cut bounce: on 62 %, -14 dB cut, rpm sags 3 % in each cut"}
    out = {"about": "SourceArt/car/sound/engine_bands.json (lambo_sound, Tools/audio/engine_car.py): the car's V12 engine loops at "
                    "their recorded rpm, the gear table, and the proposed engine model. Contract 2 of docs/briefs/lambo_finish/PLAN.md.",
           "engine": "V12 built from the Epidemic Mazda RX-8 Renesis RPM takes with a firing comb (see Tools/audio/engine_car.py): "
                     "Epidemic has no V12 / V10 / Lamborghini recording",
           "pitch_range": list(PITCH), "bands": bands, "offload": off, "limiter": lim, "gears": GEARS, "model": MODEL,
           "loop_gain_db": -8.0, "loop_gain_note": "FRJLoopCue.GainDb of every engine loop in DA_AudioCues_Car (files at -16 LUFS -> "
                                                    "-24 LUFS at volume 1, the jet's roar sits at -27 LUFS)"}
    json.dump(out, open(os.path.join(SND, "engine_bands.json"), "w"), indent=1)
    return out


# ------------------------------------------------------------------ the engine model (mirror of the proposed C++)
class Model:
    """per control step: rpm_sound, load -> {key: (volume_linear, pitch)} for every engine loop"""

    def __init__(self, eb):
        self.eb = eb
        self.bands = eb["bands"]
        self.R = [b["rpm"] for b in self.bands]
        self.rpm = 1000.0
        self.L = 0.0
        self.lim = 0.0

    def band_weights(self, rpm):
        """equal-power cross-fade between the two bands around rpm, inside the window where both pitches stay in range"""
        R, lo_p, hi_p = self.R, PITCH[0], PITCH[1]
        w = [0.0] * len(R)
        if rpm <= R[0]:
            w[0] = 1.0
            return w
        if rpm >= R[-1]:
            w[-1] = 1.0
            return w
        i = max(j for j in range(len(R)) if R[j] <= rpm)
        a, b = R[i], R[i + 1]
        lo = max(a, b * lo_p)
        hi = min(b, a * hi_p)
        x = (math.log(rpm) - math.log(lo)) / max(math.log(hi) - math.log(lo), 1e-9)
        x = min(max(x, 0.0), 1.0)
        w[i] = math.cos(x * math.pi / 2)
        w[i + 1] = math.sin(x * math.pi / 2)
        return w

    def step(self, rpm_target, drive, dt, limiter_ok=True):
        tau = MODEL["rpm_smooth_up_s"] if rpm_target > self.rpm else MODEL["rpm_smooth_down_s"]
        self.rpm += (rpm_target - self.rpm) * (1 - math.exp(-dt / tau))
        self.L += (drive - self.L) * (1 - math.exp(-dt / MODEL["load_smooth_s"]))
        rpm = self.rpm
        g = MODEL["gain_on_db"]
        g_on = g["idle"] + (g["red"] - g["idle"]) * min(max(math.log2(max(rpm, 1.0) / 1000.0) / math.log2(8.5), 0.0), 1.0)
        g_off = g_on + MODEL["off_db"]
        gdb = g_off + (g_on - g_off) * self.L
        out = {}
        w = self.band_weights(rpm)
        want_lim = 1.0 if (limiter_ok and rpm >= GEARS["rpm_red"] - 100 and drive >= 0.9) else 0.0
        self.lim += (want_lim - self.lim) * min(dt / MODEL["limiter"]["fade_s"], 1.0)
        for b, wi in zip(self.bands, w):
            p = min(max(rpm / b["rpm"], PITCH[0]), PITCH[1])
            v = wi * A.undb(gdb)
            if b["key"] == "car_high":
                v *= math.sqrt(max(1.0 - self.lim, 0.0))
            out[b["key"]] = (v, p)
        lm = self.eb["limiter"]
        out["car_limiter"] = (math.sqrt(self.lim) * A.undb(gdb) if self.lim > 0 else 0.0,
                              min(max(rpm / lm["rpm"], PITCH[0]), PITCH[1]))
        of = self.eb["offload"]
        x0, x1, x2, x3 = of["window_rpm"]
        win = 0.0 if rpm < x0 else (rpm - x0) / (x1 - x0) if rpm < x1 else 1.0 if rpm < x2 else max(0.0, 1.0 - (rpm - x2) / (x3 - x2))
        out["car_offload"] = ((1.0 - self.L) * win * A.undb(g_on), min(max(rpm / of["rpm"], PITCH[0]), PITCH[1]))
        self.lpf = MODEL["off_lpf_hz"] + (20000.0 - MODEL["off_lpf_hz"]) * self.L ** 2
        return out


def render(eb, ctrl, dt, gain_db=None, lpf=True):
    """offline render: ctrl = [(rpm_target, drive)] per control step dt -> mono audio of the engine loops through the model
    (each loop read at its own pitch with a phase accumulator, volumes and pitches interpolated per sample); the off-load
    low-pass is a per-block one-pole on the summed bands (the C++ can set it on each band's UAudioComponent)"""
    gain_db = eb["loop_gain_db"] if gain_db is None else gain_db
    m = Model(eb)
    keys = [b["key"] for b in eb["bands"]] + ["car_limiter", "car_offload"]
    files = {b["key"]: b["wav"] for b in eb["bands"]}
    files["car_limiter"] = eb["limiter"]["wav"]; files["car_offload"] = eb["offload"]["wav"]
    loops = {k: A.read_wav(os.path.join(WAV, files[k]))[0] for k in keys}
    steps = [m.step(r, d, dt) for r, d in ctrl]
    loads = []
    m2 = Model(eb)
    for r, d in ctrl:
        m2.step(r, d, dt); loads.append(m2.L)
    n = int(len(ctrl) * dt * SR)
    t_ctrl = np.arange(len(ctrl)) * dt
    ts = np.arange(n) / SR
    bands_sum = np.zeros(n)
    off_sum = np.zeros(n)
    for k in keys:
        vol = np.interp(ts, t_ctrl, [s[k][0] for s in steps])
        if vol.max() < 1e-5:
            continue
        pit = np.interp(ts, t_ctrl, [s[k][1] for s in steps])
        x = loops[k]
        N = len(x)
        pos = np.cumsum(pit) % N
        i = np.floor(pos).astype(int)
        fr = pos - i
        y = (x[i] * (1 - fr) + x[(i + 1) % N] * fr) * vol
        if k == "car_offload":
            off_sum += y
        else:
            bands_sum += y
    if lpf:
        # the off-load low-pass on the bands (C++: each band's UAudioComponent low-pass at lerp(off_lpf_hz, 20000, L^2)):
        # offline as a blend of the dry bands and the bands low-passed at off_lpf_hz, weighted by the smoothed load
        lw = np.interp(ts, t_ctrl, loads) ** 2
        bands_lp = A.fft_filter(bands_sum, None, MODEL["off_lpf_hz"], order=1)
        bands_sum = bands_sum * lw + bands_lp * (1 - lw)
    return (bands_sum + off_sum) * A.undb(gain_db), steps


def launch_ctrl(dt=1.0 / 120.0, t_end=45.0):
    """0 -> 97 m/s, full throttle, through the car model (Tools/test/car_model.py, the mirror of FRJCarModel)"""
    import car_model as CM
    p = CM.Params()
    mdl = CM.Model(p)
    ctrl, info = [], []
    t = 0.0
    gear = mdl.Gear
    while t < t_end:
        mdl.Step(1.0, 0.0, 0.0, False, dt)
        rpm = mdl.Rpm
        if mdl.Gear == 1:
            rpm = max(rpm, 1000.0 + (MODEL["launch_floor"]["rpm"] - 1000.0) * 1.0)
        drive = 0.0 if mdl.ShiftT > 0 else 1.0
        ctrl.append((rpm, drive))
        info.append((t, mdl.VL, mdl.Gear, mdl.Rpm, mdl.Gear != gear))
        gear = mdl.Gear
        t += dt
    return ctrl, info


def _xf_windows(eb):
    out = []
    for i in range(len(eb["bands"]) - 1):
        a, b = eb["bands"][i]["rpm"], eb["bands"][i + 1]["rpm"]
        out.append((eb["bands"][i]["key"], eb["bands"][i + 1]["key"], max(a, b * PITCH[0]), min(b, a * PITCH[1])))
    return out


def _level(y, w_s=0.1):
    w = int(w_s * SR)
    lev = np.array([A.rms_db(y[i:i + w]) for i in range(0, len(y) - w + 1, w)])
    return lev, np.arange(len(lev)) * w_s + w_s / 2


def _dips(eb, y, rpm_of_t, ts_ctrl, skip_t=()):
    """per cross-fade window: the mean 100 ms level inside the window against the mean of equally long spans just before and
    after it (dip = reference - inside, + = quieter inside); spans that touch a gear shift (+-0.4 s) are skipped"""
    lev, tl = _level(y)
    res = []
    for ka, kb, lo, hi in _xf_windows(eb):
        inside = (rpm_of_t >= lo) & (rpm_of_t <= hi)
        idx = np.where(inside)[0]
        passes = []
        if len(idx):
            runs, s0 = [], idx[0]
            for j in range(1, len(idx)):
                if idx[j] != idx[j - 1] + 1:
                    runs.append((s0, idx[j - 1])); s0 = idx[j]
            runs.append((s0, idx[-1]))
            for j0, j1 in runs:
                t0, t1 = ts_ctrl[j0], ts_ctrl[j1]
                d = max(t1 - t0, 0.2)
                if any(t0 - d - 0.4 <= st <= t1 + d + 0.4 for st in skip_t):
                    continue
                mi = lev[(tl >= t0) & (tl <= t1)]
                pre = lev[(tl >= t0 - d) & (tl < t0)]
                post = lev[(tl > t1) & (tl <= t1 + d)]
                if len(mi) == 0 or len(pre) == 0 or len(post) == 0:
                    continue
                ref = 0.5 * (pre.mean() + post.mean())
                passes.append({"t": [round(float(t0), 2), round(float(t1), 2)], "inside_db": round(float(mi.mean()), 2),
                               "ref_db": round(float(ref), 2), "dip_db": round(float(ref - mi.mean()), 2)})
        res.append({"pair": [ka, kb], "window_rpm": [round(lo), round(hi)], "passes": passes,
                    "max_dip_db": max([q["dip_db"] for q in passes], default=None)})
    return res


def sweep():
    eb = json.load(open(os.path.join(SND, "engine_bands.json")))
    dt = 1.0 / 120.0
    os.makedirs(os.path.join(SND, "checks"), exist_ok=True)
    # 1. the 0 -> 97 m/s launch through the car model (full throttle, the launch floor, the shift cuts)
    ctrl, info = launch_ctrl(dt)
    y, steps = render(eb, ctrl, dt)
    sm = Model(eb)
    rs = np.array([sm.step(r, d, dt) and sm.rpm for r, d in ctrl])
    ts = np.arange(len(ctrl)) * dt
    shift_t = [t for (t, v, g, r, sh) in info if sh]
    launch = _dips(eb, y, rs, ts, shift_t)
    A.write_wav(os.path.join(SND, "checks", "sweep_launch_0_97.wav"), y / max(1e-9, np.abs(y).max()) * A.undb(-1.0), seed=5)
    # 2. a slow on-load ramp 900 -> 8500 rpm (76 s, ~3 %/s, no shifts, no limiter): every cross-fade, slowly
    n = int(76.0 / dt)
    ramp = [(900.0 * (8500.0 / 900.0) ** (i / (n - 1)), 1.0) for i in range(n)]
    y2, _ = render(eb, ramp, dt)
    sm = Model(eb)
    rs2 = np.array([sm.step(r, d, dt, limiter_ok=False) and sm.rpm for r, d in ramp])
    slow = _dips(eb, y2, rs2, np.arange(n) * dt)
    A.write_wav(os.path.join(SND, "checks", "sweep_ramp_900_8500.wav"), y2 / max(1e-9, np.abs(y2).max()) * A.undb(-1.0), seed=6)
    used = [p for s in steps for k, (v, p) in s.items() if v > 1e-4]
    worst = lambda r: max([x["max_dip_db"] for x in r if x["max_dip_db"] is not None], default=None)
    rep = {"rule": "no dip > 2 dB at a cross-fade (SPEC_LAMBO 5.1); dip = mean level of the 100 ms RMS inside the window vs "
                   "the mean of equal spans before and after (positive = quieter inside)",
           "launch_0_97": {"t_0_97_s": next((round(t, 2) for (t, v, g, r, sh) in info if v >= 96.99), None),
                           "shifts_t": [round(s, 2) for s in shift_t], "crossfades": launch, "max_dip_db": worst(launch)},
           "ramp_900_8500": {"crossfades": slow, "max_dip_db": worst(slow)},
           "pitch_range_used": [round(min(used), 4), round(max(used), 4)]}
    rep["pass"] = all(v is None or v <= 2.0 for v in (rep["launch_0_97"]["max_dip_db"], rep["ramp_900_8500"]["max_dip_db"])) and \
        PITCH[0] - 1e-6 <= rep["pitch_range_used"][0] and rep["pitch_range_used"][1] <= PITCH[1] + 1e-6
    json.dump(rep, open(os.path.join(SND, "checks", "sweep_report.json"), "w"), indent=1)
    return rep


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    elif cmd == "sweep":
        r = sweep()
        for k in ("launch_0_97", "ramp_900_8500"):
            print(k, "max dip", r[k]["max_dip_db"], "dB")
            for x in r[k]["crossfades"]:
                print("   ", x["pair"], x["window_rpm"], [(q["t"], q["dip_db"]) for q in x["passes"]])
        print("pitch used", r["pitch_range_used"], "PASS" if r["pass"] else "FAIL")
