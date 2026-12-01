"""Proof-of-concept seamless game loops cut from the film's own sound sources (read-only on the sources).
Each loop = region [a, b] with its last `xf` seconds equal-power crossfaded into its head, so the file repeats gaplessly.
Writes 48 kHz 16-bit WAV (UE imports 16-bit natively) + a JSON report with seam checks."""
import subprocess, json, sys, os
import numpy as np
SR = 48000
OUT = sys.argv[1]
S = os.path.expanduser("~/RobotUltraBlender/sfx/"); O = os.path.expanduser("~/RobotUltraBlender/sfx_orig/")
JOBS = [  # name, source, a, b, crossfade s, channels (1 = mono for 3D sources, 2 = stereo beds)
    ("loop_jet_roar_cruise", S + "jet_pass_overhead_9abfc3.mp3", 13.65, 23.4, 0.75, 1),
    ("loop_jet_roar_bright", S + "jet_pass_overhead_9abfc3.mp3", 6.5, 11.0, 0.5, 1),
    ("loop_jet_turbine_whine", S + "jet_turbine_flyover02_7a6998.mp3", 2.0, 5.0, 0.4, 1),
    ("loop_jet_whistle_idle", S + "jet_engine_whistle_spool_fd40b5.mp3", 0.0, 4.5, 0.5, 1),
    ("loop_jet_whistle_high", S + "jet_engine_whistle_spool_fd40b5.mp3", 6.0, 11.5, 0.5, 1),
    ("loop_jetbed_original", O + "jetbed_2_r2a_s2f-4k_0.20.wav", 0.0, 2.8, 0.4, 1),
    ("loop_wind_fall", S + "wind_freefall_soft_to_heavy_f158c5.mp3", 47.0, 60.0, 1.0, 2),
    ("loop_wind_gusts_high", S + "wind_mountain_gusts_1fdfcb.mp3", 21.45, 31.0, 1.0, 2),
    ("loop_city_street", S + "city_street_traffic_horns_7151db.mp3", 14.0, 162.0, 2.0, 2),
]

def load(p, ch):
    a = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    return np.frombuffer(a, np.float32).astype(np.float64).reshape(-1, ch)

def rms_db(x):
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)

rep = {}
for name, src, a, b, xf, ch in JOBS:
    x = load(src, ch)
    reg = x[int(a * SR):int(b * SR)]
    n_xf = int(xf * SR)
    N = len(reg) - n_xf
    out = reg[n_xf:].copy()                     # length N
    t = np.linspace(0, np.pi / 2, n_xf)[:, None]
    out[N - n_xf:] = reg[N:N + n_xf] * np.cos(t) + reg[:n_xf] * np.sin(t)
    # seam checks on two tiled copies
    tile = np.concatenate([out, out])
    w = int(0.1 * SR)
    seam = tile[N - w:N + w]
    k = len(tile) // w
    wins = np.array([rms_db(tile[i * w:(i + 1) * w]) for i in range(k)])
    jump = float(np.abs(out[0] - out[-1]).max())
    typ = float(np.percentile(np.abs(np.diff(out, axis=0)), 99))
    peak = float(np.abs(out).max())
    g = min(1.0, 10 ** (-1.0 / 20) / peak) if peak > 0 else 1.0   # keep <= -1 dBFS sample peak, else untouched
    pcm = np.clip(out * g * 32767, -32768, 32767).astype(np.int16)
    path = os.path.join(OUT, name + ".wav")
    raw = pcm.tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", str(ch), "-i", "-", "-c:a", "pcm_s16le", path],
                   input=raw, check=True)
    lufs = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = next((l.split()[1] for l in lufs.splitlines() if l.strip().startswith("I:")), None)
    TP = next((l.split()[1] for l in lufs.splitlines() if l.strip().startswith("Peak:")), None)
    rep[name] = {"source": os.path.basename(src), "region_s": [a, b], "crossfade_s": xf, "channels": ch,
                 "length_s": round(N / SR, 3), "gain_applied_db": round(20 * np.log10(g), 2),
                 "seam_sample_jump": round(jump, 4), "p99_sample_step": round(typ, 4),
                 "seam_100ms_rms_db": [round(rms_db(seam[:w]), 1), round(rms_db(seam[w:]), 1)],
                 "window_rms_db_median": round(float(np.median(wins)), 1), "window_rms_db_p5_p95": [round(float(np.percentile(wins, 5)), 1), round(float(np.percentile(wins, 95)), 1)],
                 "lufs_I": I, "true_peak_dbtp": TP, "file": path}
    print(name, json.dumps(rep[name]))
json.dump(rep, open(os.path.join(OUT, "loops_report.json"), "w"), indent=1)
