#!/usr/bin/env python3
"""P48 measurements for gun sounds (numpy only): attack, band shares, decay, metal ring, held-fire separation, loop seams.
Used by p48_guns.py (report) and on its own to audition generated takes by numbers:

  /opt/homebrew/bin/python3 Tools/audio/p48_measure.py <file.flac|wav> [...]
"""
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR

BANDS = {"low_40_120": (40, 120), "body_120_300": (120, 300), "phone_300_7k": (300, 7000), "crack_2k_5k": (2000, 5000),
         "ring_2k_6k": (2000, 6000), "air_7k_up": (7000, None)}


def env_db(x, win_ms=1.0):
    n = max(1, int(win_ms * SR / 1000))
    k = len(x) // n
    p = (x[:k * n] ** 2).reshape(k, n).mean(1)
    return A.db(np.sqrt(p + 1e-20)), n


def band(x, lo, hi):
    return A.fft_filter(x, lo, hi, 4)


def attack_ms(x):
    """time from the first 1 ms block within 30 dB of the peak block to the peak block (ms)"""
    e, n = env_db(x, 1.0)
    pk = int(np.argmax(e))
    st = int(np.argmax(e >= e[pk] - 30))
    return round((pk - st) * n / SR * 1000, 1)


def decay_s(x, drop_db, win_ms=5.0, start=None):
    e, n = env_db(x, win_ms)
    pk = int(np.argmax(e)) if start is None else int(start * SR / n)
    ref = e[pk]
    below = np.nonzero(e[pk:] < ref - drop_db)[0]
    return round(float(below[0] * n / SR), 3) if len(below) else None


def shares(x, t0=None, t1=None):
    seg = x if t0 is None else x[int(t0 * SR):int(t1 * SR) if t1 else None]
    tot = float(np.sum(seg ** 2)) + 1e-20
    return {k: round(100 * float(np.sum(band(seg, lo, hi) ** 2)) / tot, 1) for k, (lo, hi) in BANDS.items()}


def ring_metrics(x):
    """the 2-6 kHz ring: its decay (dB/s fitted 10 ms after its peak over 150 ms, T20 = time to fall 20 dB) and its strongest
    spectral peaks (Hz) with their prominence over the local median (dB) -> inharmonic if the ratios are not integers"""
    r = band(x, 2000, 6000)
    e, n = env_db(r, 5.0)
    pk = int(np.argmax(e))
    a, b = pk + 2, min(len(e), pk + 32)
    slope = float(np.polyfit(np.arange(a, b) * n / SR, e[a:b], 1)[0]) if b - a > 4 else None
    t20 = decay_s(r, 20, 5.0)
    i0 = pk * n
    seg = x[i0:i0 + int(0.25 * SR)]
    if len(seg) < 1024:
        seg = np.pad(seg, (0, 1024 - len(seg)))
    S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=1 << 15))
    f = np.fft.rfftfreq(1 << 15, 1 / SR)
    sel = (f >= 1500) & (f <= 7000)
    Sd = A.db(S[sel] + 1e-12); fs = f[sel]
    w = 81
    med = np.array([np.median(Sd[max(0, i - w):i + w]) for i in range(0, len(Sd))])
    prom = Sd - med
    peaks = []
    for i in np.argsort(prom)[::-1]:
        if prom[i] < 6:
            break
        if all(abs(fs[i] - p) > 120 for p, _ in peaks):
            peaks.append((float(fs[i]), float(prom[i])))
        if len(peaks) >= 5:
            break
    peaks.sort()
    return {"ring_decay_db_per_s": round(slope, 0) if slope is not None else None, "ring_T20_s": t20,
            "ring_peaks_hz_prom_db": [(round(p), round(d, 1)) for p, d in peaks]}


def onsets(x, thr_db=10.0, min_gap=0.04):
    """onset times (s): 2 ms envelope rising thr_db over its value 10 ms earlier and within 30 dB of the peak"""
    e, n = env_db(x, 2.0)
    lag = 5
    rise = e[lag:] - e[:-lag]
    cand = np.nonzero((rise > thr_db) & (e[lag:] > e.max() - 30))[0] + lag
    out = []
    for c in cand:
        t = c * n / SR
        if not out or t - out[-1] > min_gap:
            out.append(t)
    return [round(t, 3) for t in out]


def summary(x):
    x = np.asarray(x, float)
    if x.ndim == 2:
        x = x.mean(1)
    pk = A.peak_db(x)
    e, n = env_db(x, 5.0)
    act = np.nonzero(e > e.max() - 40)[0]
    out = {"dur_s": round(len(x) / SR, 3), "peak_dbfs": round(pk, 1),
           "active_s_-40dB": round(float((act[-1] - act[0]) * n / SR), 3) if len(act) else 0,
           "attack_ms": attack_ms(x), "decay_-20dB_s": decay_s(x, 20), "decay_-40dB_s": decay_s(x, 40),
           "onsets_s": onsets(x)[:12], "shares_pct": shares(x)}
    out.update(ring_metrics(x))
    return out


def held_fire(y, t_shots, period):
    """per-shot separation of a rendered held-fire sequence: in each gap between shots the 5 ms envelope's minimum (the valley
    just before the next shot, last 20 % of the period) against that shot's peak (dB); min/median over the shots"""
    e, n = env_db(y, 5.0)
    seps = []
    for t in t_shots[:-1]:
        a, b = int(t * SR / n), int((t + period) * SR / n)
        pk = e[a:a + max(1, int(0.03 * SR / n))].max()
        v = e[b - max(1, int(0.2 * period * SR / n)):b].min()
        seps.append(float(pk - v))
    return {"valley_depth_db_min": round(min(seps), 1), "valley_depth_db_median": round(float(np.median(seps)), 1),
            "n_shots": len(t_shots)}


def mod_depth(y, period, t0=0.0, t1=None):
    """periodicity of a loop at the round rate: the 2 ms envelope folded on `period` -> peak minus valley (dB) of the mean
    cycle, and per-cycle min / median of peak - valley"""
    y = y if y.ndim == 1 else y.mean(1)
    seg = y[int(t0 * SR):int(t1 * SR) if t1 else None]
    P = int(round(period * SR))
    k = len(seg) // P
    cyc = seg[:k * P].reshape(k, P)
    w = int(0.002 * SR)
    ce = A.db(np.sqrt(np.array([[np.mean(c[i:i + w] ** 2) for i in range(0, P - w, w)] for c in cyc]) + 1e-20))
    per = ce.max(1) - ce.min(1)
    mean_c = A.db(np.sqrt(np.mean(10 ** (ce / 10), 0)))
    return {"cycles": k, "mean_cycle_depth_db": round(float(mean_c.max() - mean_c.min()), 1),
            "per_cycle_depth_db_min": round(float(per.min()), 1), "per_cycle_depth_db_median": round(float(np.median(per)), 1)}


def seam(y, period):
    """loop seam: the sample step across the wrap vs the typical sample step; the 50 ms RMS level just before vs just after
    the wrap, against the same step at every other `period` boundary of the (circular) loop (a seam is fine when its step is
    no bigger than the round-to-round steps inside the loop); the length's error against a whole number of periods"""
    m = y if y.ndim == 1 else y.mean(1)
    d = np.abs(np.diff(m))
    wrap = abs(m[0] - m[-1])
    w = int(0.05 * SR)
    P = int(round(period * SR))
    tile = np.concatenate([m, m])
    steps = [abs(A.rms_db(tile[len(m) + i - w:len(m) + i]) - A.rms_db(tile[len(m) + i:len(m) + i + w])) for i in range(P, len(m), P)]
    step = A.rms_db(m[-w:]) - A.rms_db(m[:w])
    n_p = len(m) / (period * SR)
    return {"length_s": round(len(m) / SR, 6), "periods": round(n_p, 4), "period_error_samples": round((n_p - round(n_p)) * period * SR, 2),
            "wrap_sample_diff": round(float(wrap), 5), "median_sample_diff": round(float(np.median(d)), 5),
            "p99_sample_diff": round(float(np.percentile(d, 99)), 5), "level_step_db_50ms": round(step, 2),
            "inner_steps_db_median_p95_max": [round(float(np.median(steps)), 2), round(float(np.percentile(steps, 95)), 2), round(float(max(steps)), 2)],
            "pass": bool(wrap <= float(np.percentile(d, 99)) and abs(step) <= float(np.percentile(steps, 95)) + 0.1
                         and abs(n_p - round(n_p)) * period * SR < 0.5)}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        x = A.decode(os.path.abspath(p), 1)
        print(os.path.basename(p), json.dumps(summary(x)))
