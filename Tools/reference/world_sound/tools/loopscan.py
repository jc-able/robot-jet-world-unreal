"""Scan audio files for steady (loopable) regions: 0.5 s RMS windows, spectral centroid; best window of length L with the
smallest level spread. Read-only on the sources."""
import subprocess, sys, json
import numpy as np
SR = 48000

def load(p):
    a = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(a, np.float32).astype(np.float64)

def scan(p, L=4.0, region=None):
    x = load(p)
    if region:
        a, b = int(region[0] * SR), int(min(region[1], len(x) / SR) * SR); off = region[0]; x = x[a:b]
    else:
        off = 0.0
    w = int(0.5 * SR); n = len(x) // w
    if n < 2:
        return None
    frames = x[:n * w].reshape(n, w)
    rms = 20 * np.log10(np.sqrt((frames ** 2).mean(1)) + 1e-12)
    spec = np.abs(np.fft.rfft(frames * np.hanning(w), axis=1)); f = np.fft.rfftfreq(w, 1 / SR)
    cen = (spec * f).sum(1) / (spec.sum(1) + 1e-12)
    k = max(1, int(L / 0.5))
    best = None
    for i in range(0, n - k + 1):
        seg = rms[i:i + k]
        spread = seg.max() - seg.min()
        if best is None or spread < best[0]:
            best = (spread, i)
    sp, i = best
    return {"file": p.split("/")[-1], "dur": round(len(x) / SR + 0, 2), "region_offset": off,
            "rms_db_median": round(float(np.median(rms)), 1), "rms_db_range": [round(float(rms.min()), 1), round(float(rms.max()), 1)],
            "best_window_s": [round(off + i * 0.5, 2), round(off + (i + k) * 0.5, 2)], "best_spread_db": round(float(sp), 2),
            "centroid_hz_in_best": int(np.median(cen[i:i + k])), "centroid_hz_all": [int(np.percentile(cen, 10)), int(np.percentile(cen, 90))]}

if __name__ == "__main__":
    jobs = json.loads(sys.argv[1])
    for j in jobs:
        r = scan(j["p"], j.get("L", 4.0), j.get("region"))
        print(json.dumps(r))
