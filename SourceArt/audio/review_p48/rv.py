import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# p48_review: independent measurements (numpy + ffmpeg only)
import subprocess, json, os, sys, wave
import numpy as np
SR = 48000
AU = f"{RJ_ROOT}/SourceArt/audio"
W = AU + "/wav/"; OLD = AU + "/ab_p48_old/"
def dec(p, sr=SR):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).astype(np.float64)
def info(p):
    with wave.open(p) as w: return w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
def db(x): return 20*np.log10(np.maximum(np.abs(x), 1e-12))
def bp(x, lo, hi):
    n = len(x); N = 1 << int(np.ceil(np.log2(n + 1)))
    X = np.fft.rfft(x, N); f = np.fft.rfftfreq(N, 1/SR)
    m = np.ones_like(f)
    if lo: m *= 1/np.sqrt(1+(lo/np.maximum(f,1e-3))**8)
    if hi: m *= 1/np.sqrt(1+(f/hi)**8)
    return np.fft.irfft(X*m, N)[:n]
def share(x, lo, hi):
    tot = np.sum(bp(x, 20, None)**2) + 1e-20
    return np.sum(bp(x, lo, hi)**2)/tot
def env(x, ms=1.0):
    n = max(1, int(ms*SR/1000)); k = len(x)//n
    return np.sqrt((x[:k*n]**2).reshape(k, n).mean(1)+1e-20), n
def attack_ms(x):
    e, n = env(x, 0.5); ed = db(e); pk = int(np.argmax(e))
    first = int(np.argmax(ed > ed[pk]-30))
    first10 = int(np.argmax(e > 0.1*e[pk]))
    return (pk-first)*n/SR*1000, (pk-first10)*n/SR*1000
def spec(x, nfft=2048, hop=256):
    win = np.hanning(nfft); fr = []
    for i in range(0, max(1, len(x)-nfft), hop): fr.append(np.abs(np.fft.rfft(x[i:i+nfft]*win)))
    return np.array(fr), np.fft.rfftfreq(nfft, 1/SR), hop/SR
def tonal_sweep(x, t0=0.0, t1=0.4, lo=150, hi=12000):
    """strongest-peak track over frames with energy within 30 dB of max: tonality (peak/median ratio dB) and sweep (octaves)"""
    S, f, dt = spec(x[int(t0*SR):int(t1*SR)])
    if len(S) == 0: return None
    band = (f >= lo) & (f <= hi); Sb = S[:, band]; fb = f[band]
    E = (Sb**2).sum(1); keep = E > E.max()*1e-3
    pkf = fb[np.argmax(Sb, 1)]; ton = 20*np.log10(Sb.max(1)/(np.median(Sb, 1)+1e-12))
    pkf, ton = pkf[keep], ton[keep]
    tonal = ton > 25   # clear tonal line
    sweep = np.log2(pkf[tonal].max()/pkf[tonal].min()) if tonal.sum() >= 3 else 0.0
    # monotone sweep strength: correlation of log f with time over tonal frames
    if tonal.sum() >= 4:
        t = np.arange(len(pkf))[tonal]; r = np.corrcoef(t, np.log2(pkf[tonal]))[0, 1]
    else: r = 0.0
    flat = np.exp(np.mean(np.log(Sb[keep]**2+1e-20), 1))/np.mean(Sb[keep]**2, 1)
    return dict(frames=int(keep.sum()), tonal_frac=round(float(tonal.mean()), 2), median_tonality_db=round(float(np.median(ton)), 1),
                sweep_oct=round(float(sweep), 2), sweep_corr=round(float(r), 2), median_flatness=round(float(np.median(flat)), 3))
def ebur(x, extra_tp=True):
    p = "/tmp/__rv_tmp.wav"
    p = os.path.join(os.path.dirname(__file__), "_tmp.wav")
    x = np.concatenate([np.zeros(SR//2), x, np.zeros(SR//2)]); y = (np.clip(x, -1, 1)*32767).astype(np.int16)
    with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
    return ebur_file(p)
def ebur_file(p, dual_mono=True):
    r = subprocess.run(["ffmpeg", "-nostats", "-v", "verbose", "-i", p, "-af", "ebur128=peak=true:framelog=verbose" + (":dualmono=true" if dual_mono else ""), "-f", "null", "-"], capture_output=True, text=True).stderr
    M = []
    for line in r.splitlines():
        if " M:" in line and "TARGET" in line or (" M:" in line and " S:" in line):
            try: M.append(float(line.split(" M:")[1].split()[0]))
            except: pass
    I = float(r.split("Integrated loudness:")[1].split("I:")[1].split()[0])
    tp = float(r.split("True peak:")[1].split("Peak:")[1].split()[0])
    return dict(M_max=round(max(M), 1) if M else None, I=I, TP=tp)
def g(dbv): return 10**(dbv/20)
def resample(x, ratio):  # play at pitch ratio (faster = higher)
    n = int(len(x)/ratio); t = np.arange(n)*ratio
    return np.interp(t, np.arange(len(x)), x)
def place(dst, x, t):
    i = int(round(t*SR)); m = min(len(x), len(dst)-i)
    if m > 0: dst[i:i+m] += x[:m]
