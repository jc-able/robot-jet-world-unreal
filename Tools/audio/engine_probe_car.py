#!/usr/bin/env python3
"""Lambo sound (lambo_sound): measure engine recordings, because nobody on the agent side can hear them.

  /opt/homebrew/bin/python3 -I Tools/audio/engine_probe_car.py FILE [FILE ...] [--track] [--json OUT]

For each file (any format ffmpeg decodes; mono mix at 48 kHz):
  dur_s, lufs_like (RMS dBFS), the strongest spectral peak in 60-1500 Hz, the comb spacing by cepstrum (20-400 Hz), and an
  f0 by subharmonic summation (SHS, 60-1000 Hz), each over the whole file (a steady-RPM loop) and, with --track, per 0.25 s
  (a rev / an acceleration: the pitch track).
Engine pitch: a 4-stroke engine fires cyl/2 times per crank revolution, so the firing frequency f = rpm x cyl / 120; a
V12 fires 6 times per revolution: rpm_V12 = 10 x f. `rpm_v12_equiv` is the V12 rpm whose firing frequency equals the measured
f0 (what the game's pitch law needs, whatever engine was recorded).
Band shares (energy) <120 / 120-1000 / 1-4k / >4k Hz, and the share above 250 Hz (phone speakers).
"""
import json, subprocess, sys
import numpy as np

SR = 48000


def decode(path):
    a = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    return np.frombuffer(a, np.float32).astype(np.float64)


def spectrum(x, nfft=16384):
    if len(x) < nfft:
        x = np.pad(x, (0, nfft - len(x)))
    hop = nfft // 4
    w = np.hanning(nfft)
    acc = np.zeros(nfft // 2 + 1)
    n = 0
    for i in range(0, len(x) - nfft + 1, hop):
        acc += np.abs(np.fft.rfft(x[i:i + nfft] * w)) ** 2
        n += 1
    return np.fft.rfftfreq(nfft, 1 / SR), acc / max(n, 1)


def shs_f0(f, p, lo=60.0, hi=1000.0, K=8):
    """subharmonic summation on the log-compressed spectrum; returns (f0, score curve peak ratio)"""
    lp = np.log10(p + 1e-12)
    lp = lp - np.median(lp)
    lp = np.clip(lp, 0, None)
    cands = np.arange(lo, hi, 0.5)
    sc = np.zeros(len(cands))
    df = f[1] - f[0]
    for j, c in enumerate(cands):
        s = 0.0
        for k in range(1, K + 1):
            fk = k * c
            if fk > 6000:
                break
            i = int(round(fk / df))
            s += (0.86 ** (k - 1)) * lp[max(i - 1, 0):i + 2].max()
        sc[j] = s
    j = int(np.argmax(sc))
    return float(cands[j]), float(sc[j])


def cepstrum_comb(x, lo=20.0, hi=400.0, nfft=16384):
    f, p = spectrum(x, nfft)
    c = np.fft.irfft(np.log(p + 1e-12))
    q = np.arange(len(c)) / SR
    m = (q >= 1 / hi) & (q <= 1 / lo)
    i = np.argmax(c[m])
    return float(1.0 / q[m][i])


def peak(f, p, lo=60.0, hi=1500.0):
    m = (f >= lo) & (f <= hi)
    i = np.argmax(p[m])
    return float(f[m][i])


def bands(f, p):
    tot = p.sum() + 1e-30
    sh = lambda a, b: float(p[(f >= a) & (f < b)].sum() / tot)
    return {"sub_lt120": round(sh(0, 120), 3), "body_120_1k": round(sh(120, 1000), 3), "mid_1k_4k": round(sh(1000, 4000), 3),
            "high_gt4k": round(sh(4000, 24000), 3), "above_250": round(sh(250, 24000), 3)}


def probe(path, track=False):
    x = decode(path)
    f, p = spectrum(x)
    f0, s = shs_f0(f, p)
    out = {"file": path, "dur_s": round(len(x) / SR, 2), "rms_dbfs": round(20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-12), 1),
           "peak_hz": round(peak(f, p), 1), "comb_hz": round(cepstrum_comb(x), 1), "shs_f0_hz": round(f0, 1),
           "rpm_v12_equiv": int(round(10 * f0)), "bands": bands(f, p)}
    if track:
        tr = []
        w = int(0.25 * SR)
        for i in range(0, len(x) - w, w):
            seg = x[i:i + w]
            r = 20 * np.log10(np.sqrt(np.mean(seg * seg)) + 1e-12)
            fs, ps = spectrum(seg, 8192)
            g, _ = shs_f0(fs, ps)
            tr.append((round(i / SR, 2), round(r, 1), round(g, 1)))
        out["track"] = tr
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    js = None
    if "--json" in args:
        k = args.index("--json"); js = args[k + 1]; del args[k:k + 2]
    track = "--track" in args
    files = [a for a in args if a != "--track"]
    res = [probe(a, track) for a in files]
    for r in res:
        print(json.dumps({k: v for k, v in r.items() if k != "track"}))
        if "track" in r:
            print("   track (t, rms, f0):", " ".join(f"{t}:{rr}:{g}" for t, rr, g in r["track"]))
    if js:
        json.dump(res, open(js, "w"), indent=1)
