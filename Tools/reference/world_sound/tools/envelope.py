import subprocess, sys
import numpy as np
SR = 48000
def load(p):
    a = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(a, np.float32).astype(np.float64)
for p in sys.argv[1:]:
    x = load(p); w = int(0.5 * SR); n = len(x) // w
    fr = x[:n * w].reshape(n, w)
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-12)
    spec = np.abs(np.fft.rfft(fr * np.hanning(w), axis=1)); f = np.fft.rfftfreq(w, 1 / SR)
    cen = (spec * f).sum(1) / (spec.sum(1) + 1e-12)
    # dominant tonal peak 200-6000 Hz (whine pitch)
    band = (f > 200) & (f < 6000)
    pk = f[band][np.argmax(spec[:, band], axis=1)]
    print(p.split('/')[-1])
    print("  t(s):rms/centroid/peakHz  " + "  ".join(f"{i*0.5:.1f}:{rms[i]:.0f}/{cen[i]/1000:.1f}k/{pk[i]:.0f}" for i in range(n)))
