"""Shared audio helpers for Robot Jet World's audio build (numpy + ffmpeg only; no scipy).
Mono arrays are 1-D float64, stereo arrays are (n, 2). 48 kHz throughout."""
import json, math, os, subprocess, tempfile, wave
import numpy as np

SR = 48000
FPS = 24.0                                   # the film's frame rate (all film offsets are in 24 fps frames)
HOME = os.path.expanduser("~")
SFX_ORIG = f"{HOME}/RobotUltraBlender/sfx_orig/"    # earlier cuts from JC's original Seedance videos (read only; reference)
VIDEO = f"{HOME}/Desktop/BlenderProjects/RobotTransformation_ColorMatch/"   # JC's original Seedance videos (read only)
GEN = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "audio", "generated")) + "/"

_cache = {}


def decode(path, ch=1):
    """decode any file (wav, flac, or a video's audio track) to float64 at 48 kHz. ch=1 = (L+R)/2 (ffmpeg -ac 1).
    The Seedance videos carry 32 kHz AAC: resampled with a long windowed-sinc filter (homebrew ffmpeg has no soxr)."""
    key = (path, ch)
    if key not in _cache:
        a = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", str(ch),
                            "-af", f"aresample={SR}:filter_size=64:phase_shift=10:cutoff=0.97", "-f", "f32le", "-"],
                           capture_output=True, check=True).stdout
        x = np.frombuffer(a, np.float32).astype(np.float64)
        _cache[key] = x if ch == 1 else x.reshape(-1, ch)
    return _cache[key]


def src_path(name):
    """'vid:<path under RobotTransformation_ColorMatch>' -> the original video, 'gen:<file>' -> SourceArt/audio/generated"""
    kind, f = name.split(":", 1)
    return {"vid": VIDEO, "gen": GEN, "orig": SFX_ORIG}[kind] + f


def load(name, ch=1):
    return decode(src_path(name), ch)


def video_window(rel, t0, t1, ch=1):
    """samples [t0, t1) s of an original video's audio (decoded whole, then sliced: sample-exact)"""
    x = decode(VIDEO + rel, ch)
    return x[int(round(t0 * SR)):int(round(t1 * SR))].copy()


def read_wav(path):
    with wave.open(path, "rb") as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    assert sw == 2, f"{path}: {sw * 8}-bit"
    x = np.frombuffer(raw, np.int16).astype(np.float64) / 32768.0
    return (x if ch == 1 else x.reshape(-1, ch)), sr


def write_wav(path, x, dither=True, seed=0):
    """16-bit PCM at 48 kHz with TPDF dither. x mono (n,) or stereo (n, 2), float in [-1, 1)"""
    x = np.asarray(x, float)
    ch = 1 if x.ndim == 1 else x.shape[1]
    y = x * 32767.0
    if dither:
        g = np.random.default_rng(seed)
        y = y + (g.random(y.shape) - g.random(y.shape))
    pcm = np.clip(np.round(y), -32768, 32767).astype("<i2")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def db(v):
    return 20 * np.log10(np.maximum(np.asarray(v, float), 1e-20))


def undb(d):
    return 10 ** (np.asarray(d, float) / 20)


def rms_db(x):
    return float(db(math.sqrt(float(np.mean(np.asarray(x) ** 2)) + 1e-30)))


def true_peak(x, os_factor=4):
    """inter-sample peak estimate (linear) by FFT oversampling"""
    y = np.asarray(x, float)
    n = len(y)
    up = np.fft.irfft(np.fft.rfft(y, axis=0), n=n * os_factor, axis=0) * os_factor
    return float(np.abs(up).max())


def peak_db(x):
    return float(db(float(np.abs(x).max()) + 1e-30))


# ------------------------------------------------------------------ the film's onset rules (build_sound.onset_time)
def _env(x, w):
    n = max(1, int(w * SR)); k = max(1, len(x) // n)
    p = (x[:k * n] ** 2).mean(1) if x.ndim == 2 else x[:k * n] ** 2
    return db(np.sqrt(p[:k * n].reshape(k, n).mean(1) + 1e-20)), n


def onset_time(x, mode="onset"):
    """'onset': first 5 ms block within 12 dB of the loudest 5 ms block; 'rise': first 50 ms block within 4 dB of the
    loudest 50 ms block; 'peak': the loudest 50 ms block (centre). Seconds from the start of x."""
    if mode == "onset":
        e, n = _env(x, 0.005); return float(np.argmax(e >= e.max() - 12) * n / SR)
    e, n = _env(x, 0.05)
    if mode == "rise":
        return float(np.argmax(e >= e.max() - 4) * n / SR)
    return float((np.argmax(e) + 0.5) * n / SR)


# ------------------------------------------------------------------ dsp
def resample_tv(x, rates):
    """time-varying resample (the film's): output sample i reads input position sum(rates[:i])"""
    p = np.concatenate([[0.0], np.cumsum(rates[:-1])])
    p = p[p <= len(x) - 2]
    i = p.astype(np.int64); fr = p - i
    if x.ndim == 2:
        fr = fr[:, None]
    return x[i] * (1 - fr) + x[i + 1] * fr


def fft_filter(x, lo=None, hi=None, order=2, circular=False):
    """zero-phase magnitude filter: high-pass at lo, low-pass at hi (Butterworth-like magnitude of `order`).
    circular=True filters a loop in place (keeps it seamless); otherwise pads to avoid wrap-around."""
    x = np.asarray(x, float)
    n = len(x)
    pad = 0 if circular else min(SR, n)
    xp = np.concatenate([x, np.zeros((pad,) + x.shape[1:])]) if pad else x
    X = np.fft.rfft(xp, axis=0)
    f = np.maximum(np.fft.rfftfreq(len(xp), 1 / SR), 1e-3)
    m = np.ones_like(f)
    if lo:
        m /= np.sqrt(1 + (lo / f) ** (2 * order))
    if hi:
        m /= np.sqrt(1 + (f / hi) ** (2 * order))
    X *= m if x.ndim == 1 else m[:, None]
    return np.fft.irfft(X, n=len(xp), axis=0)[:n]


def fades(x, fi=0.005, fo=0.05):
    x = np.array(x, float)
    n = len(x)
    nfi, nfo = max(1, min(n, int(fi * SR))), max(1, min(n, int(fo * SR)))
    g = np.ones(n)
    g[:nfi] *= np.linspace(0, 1, nfi)
    g[-nfo:] *= np.linspace(1, 0, nfo)
    return x * (g if x.ndim == 1 else g[:, None])


def env_db(times, points):
    """piecewise-linear dB envelope; points [(t, dB), ...] (clamped at the ends)"""
    pts = sorted(points)
    return np.interp(times, [p[0] for p in pts], [p[1] for p in pts])


# ------------------------------------------------------------------ synthesis (owned sounds)
def noise(n, seed, ch=1):
    g = np.random.default_rng(seed)
    return g.standard_normal(n if ch == 1 else (n, ch))


def pink_band(sec, lo, hi, seed, ch=1, circular=True):
    """pink noise band-passed lo-hi (4th-order skirts), built in the frequency domain of one period -> seamless loop.
    Normalised to -12 dBFS RMS (the film's pink_band)."""
    n = int(round(sec * SR))
    X = np.fft.rfft(noise(n, seed, ch), axis=0)
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1.0)
    m = 1 / np.sqrt(f) / np.sqrt(1 + (lo / f) ** 4) / np.sqrt(1 + (f / hi) ** 4)
    X *= m if ch == 1 else m[:, None]
    y = np.fft.irfft(X, n=n, axis=0)
    return y * (undb(-12) / math.sqrt(float(np.mean(y ** 2))))


def grains(dur, n_grains, lo, hi, seed, g_len=(0.002, 0.007), decay=0.06, density_tau=None):
    """crunch: n short band-passed noise grains with exponential envelopes, onsets denser at the start"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    out = np.zeros(n)
    tau = density_tau or dur / 3
    for _ in range(n_grains):
        t0 = min(dur * 0.95, g.exponential(tau))
        L = int(g.uniform(*g_len) * SR)
        s = int(t0 * SR)
        if s + L >= n:
            continue
        burst = g.standard_normal(L) * np.exp(-np.arange(L) / (L / 3))
        out[s:s + L] += burst * g.uniform(0.3, 1.0) * math.exp(-t0 / decay)
    return fft_filter(out, lo, hi, 2)


def droplets(dur, count, seed, f_lo=900.0, f_hi=3200.0, start=0.03, spread=None):
    """water droplets: short rising sine chirps (bubble 'plinks') scattered over dur"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    out = np.zeros(n)
    spread = spread or dur * 0.6
    for _ in range(count):
        t0 = start + abs(g.normal(0, spread / 2))
        if t0 > dur - 0.06:
            continue
        L = int(g.uniform(0.012, 0.04) * SR)
        f0 = g.uniform(f_lo, f_hi)
        tt = np.arange(L) / SR
        f = f0 * (1 + 0.9 * tt / tt[-1])                      # bubbles chirp upward
        ph = 2 * math.pi * np.cumsum(f) / SR
        s = int(t0 * SR)
        out[s:s + L] += np.sin(ph) * np.exp(-tt / (L / SR / 4)) * g.uniform(0.2, 1.0) * math.exp(-t0 / (dur / 2))
    return out


# ------------------------------------------------------------------ measurement (ffmpeg ebur128 is the reference meter)
def ebur128(x, keep_frames=False):
    """integrated LUFS, true peak dBTP, LRA, and (optionally) the 100 ms momentary log [(t, M)]"""
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "m.wav")
        write_wav(p, np.clip(x, -1, 1 - 1 / 32768), dither=False)
        r = subprocess.run(["ffmpeg", "-nostats"] + (["-v", "verbose"] if keep_frames else []) +
                           ["-i", p, "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    out = {"I": None, "TP": None, "LRA": None}
    frames = []
    sect = None
    for line in r.splitlines():
        s = line.strip()
        if "Summary:" in s:
            sect = "sum"
        if sect == "sum":
            if s.startswith("I:"):
                out["I"] = float(s.split()[1])
            elif s.startswith("LRA:"):
                out["LRA"] = float(s.split()[1])
            elif s.startswith("Peak:"):
                out["TP"] = float(s.split()[1])
        elif keep_frames and " M:" in s and "t:" in s:
            try:
                t = float(s.split("t:")[1].split()[0]); m = float(s.split("M:")[1].split()[0])
                frames.append((t, m))
            except (ValueError, IndexError):
                pass
    if keep_frames:
        out["frames"] = frames
    return out


def seam_check(x):
    """loop seam test on two tiled copies: wrap jump vs the 99th-percentile sample step, the 2nd difference at the seam
    vs its 99.9th percentile (click detector), and the 100 ms RMS either side of the seam vs the p5-p95 window band"""
    y = x if x.ndim == 2 else x[:, None]
    jump = float(np.abs(y[0] - y[-1]).max())
    step99 = float(np.percentile(np.abs(np.diff(y, axis=0)), 99))
    tile = np.concatenate([y, y])
    N = len(y)
    d2 = np.abs(np.diff(tile, 2, axis=0)).max(1)
    d2_seam = float(d2[N - 6:N + 4].max())
    d2_p999 = float(np.percentile(d2, 99.9))
    w = int(0.1 * SR)
    wins = np.array([rms_db(tile[i * w:(i + 1) * w]) for i in range(len(tile) // w)])
    a, b = rms_db(tile[N - w:N]), rms_db(tile[N:N + w])
    p5, p95 = float(np.percentile(wins, 5)), float(np.percentile(wins, 95))
    ok = jump <= step99 and d2_seam <= d2_p999 * 1.0 + 1e-9 and p5 - 1.0 <= a <= p95 + 1.0 and p5 - 1.0 <= b <= p95 + 1.0
    return {"wrap_jump": round(jump, 5), "p99_step": round(step99, 5), "seam_d2": round(d2_seam, 5),
            "p999_d2": round(d2_p999, 5), "seam_rms_db": [round(a, 1), round(b, 1)],
            "rms_p5_p95_db": [round(p5, 1), round(p95, 1)], "pass": bool(ok)}


def lookahead_limiter(x, ceiling_db=-1.2, look_ms=5.0, release_ms=80.0, os_factor=4):
    """brick-wall look-ahead limiter on the oversampled (true-peak estimate) envelope. x (n, 2)"""
    y = x if x.ndim == 2 else x[:, None]
    n = len(y)
    # true-peak estimate: FFT oversampling, abs max over channels, back to per-sample peaks
    X = np.fft.rfft(y, axis=0)
    up = np.fft.irfft(X, n=n * os_factor, axis=0) * os_factor
    pk = np.abs(up).max(1).reshape(n, os_factor).max(1)
    ceil = undb(ceiling_db)
    need = np.minimum(1.0, ceil / np.maximum(pk, 1e-12))
    L = max(1, int(look_ms / 1000 * SR))
    # block-min over the look-ahead window (backwards running min), then smooth release
    blk = L
    nb = (n + blk - 1) // blk
    padn = nb * blk - n
    nb_min = np.concatenate([need, np.ones(padn)]).reshape(nb, blk).min(1)
    nb_min = np.minimum(nb_min, np.concatenate([nb_min[1:], [1.0]]))           # look one block ahead
    rel = math.exp(-blk / (release_ms / 1000 * SR))
    g = np.empty(nb); cur = 1.0
    for i in range(nb):
        cur = nb_min[i] if nb_min[i] < cur else nb_min[i] + (cur - nb_min[i]) * rel
        g[i] = cur
    gs = np.interp(np.arange(n), np.arange(nb) * blk + blk / 2, g)
    gs = np.minimum(gs, np.concatenate([need, []]))                             # never above the sample need
    out = y * gs[:, None]
    lookahead_limiter.last_gain = gs                                           # per-sample gain of the last call (reports)
    return out if x.ndim == 2 else out[:, 0], float(db(gs.min()))


# ------------------------------------------------------------------ P40: clarity, cleanup, sonic boom
def eq_curve(f, bells=(), lo=None, hi=None, shelf=None):
    """magnitude curve: bells [(f0 Hz, gain dB, Q)], high-pass lo / low-pass hi (2nd order), shelf (f0, dB) high shelf"""
    g = np.zeros_like(f)
    lf = np.log2(np.maximum(f, 1.0))
    for f0, gd, q in bells:
        bw = 1.0 / q                                   # bandwidth in octaves (approx.)
        g += gd * np.exp(-0.5 * ((lf - math.log2(f0)) / (bw / 2.355 * 2)) ** 2)
    if shelf:
        f0, gd = shelf
        g += gd / (1 + (f0 / np.maximum(f, 1.0)) ** 2)
    m = undb(g)
    if lo:
        m = m / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        m = m / np.sqrt(1 + (np.maximum(f, 1e-3) / hi) ** 4)
    return m


def fft_eq(x, circular=False, **kw):
    x = np.asarray(x, float)
    n = len(x)
    pad = 0 if circular else min(SR, n)
    xp = np.concatenate([x, np.zeros((pad,) + x.shape[1:])]) if pad else x
    X = np.fft.rfft(xp, axis=0)
    m = eq_curve(np.fft.rfftfreq(len(xp), 1 / SR), **kw)
    X *= m if x.ndim == 1 else m[:, None]
    return np.fft.irfft(X, n=len(xp), axis=0)[:n]


def _follow(x, att_ms, rel_ms):
    a = math.exp(-1 / (att_ms / 1000 * SR)); r = math.exp(-1 / (rel_ms / 1000 * SR))
    e = np.abs(x); out = np.empty_like(e); c = 0.0
    # block-wise python loop is slow for long files; transforms are <= 2 s, fine
    for i, v in enumerate(e):
        c = (a if v > c else r) * (c - v) + v
        out[i] = c
    return out


def transient_shape(x, amount_db=6.0):
    """attack emphasis: gain = (fast env / slow env) ^ k, capped at +amount_db; makes clanks and hits read clearly"""
    fast, slow = _follow(x, 0.5, 15.0), _follow(x, 20.0, 120.0)
    ratio = np.clip(fast / np.maximum(slow, 1e-9), 1.0, 8.0)
    g = np.minimum(ratio ** 0.6, undb(amount_db))
    k = int(0.002 * SR)                                # 2 ms smoothing of the gain
    g = np.convolve(g, np.ones(k) / k, "same")
    return x * g


def clarity(x, presence_db=5.0, air_db=3.0, mud_db=-3.0, transient_db=6.0, drive=0.0):
    """'full and clear' for the bass-heavy 32 kHz Seedance transformation sounds: rumble cut (28 Hz), mud dip at 230 Hz,
    presence lift around 2.8 kHz, an air shelf above 7 kHz, attack emphasis, optional tanh density"""
    y = fft_eq(x, lo=28.0, bells=[(230.0, mud_db, 0.9), (2800.0, presence_db, 0.7)], shelf=(7000.0, air_db))
    if transient_db:
        y = transient_shape(y, transient_db)
    if drive:
        pk = float(np.abs(y).max()) + 1e-12
        y = np.tanh(y / pk * (1 + drive)) * pk / math.tanh(1 + drive)
    return y


def denotch(x, lo=2500.0, hi=12000.0, thr_db=7.0, circular=True):
    """remove narrow tonal artefacts (generator whistles) between lo and hi: FFT bins whose 5 Hz-smoothed level exceeds the
    500 Hz running median by more than thr_db are pulled down to it. circular=True keeps a loop seamless."""
    x = np.asarray(x, float)
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    P = np.abs(X) ** 2 if x.ndim == 1 else (np.abs(X) ** 2).mean(1)
    df = f[1] - f[0]
    k5 = max(1, int(5.0 / df)); k500 = max(3, int(500.0 / df))
    sm = np.convolve(P, np.ones(k5) / k5, "same")
    dec = max(1, k5)                                   # median on a decimated grid (speed)
    smd = sm[::dec]
    w = max(3, k500 // dec) | 1
    from numpy.lib.stride_tricks import sliding_window_view
    med = np.median(sliding_window_view(np.pad(smd, w // 2, mode="edge"), w), axis=1)
    med = np.interp(np.arange(len(sm)), np.arange(len(smd)) * dec, med)
    over = 10 * np.log10(sm / np.maximum(med, 1e-30))
    m = (f >= lo) & (f <= hi) & (over > thr_db)
    gain = np.ones_like(f)
    gain[m] = undb(thr_db - over[m])                 # power down to thr_db over the median
    X *= gain if x.ndim == 1 else gain[:, None]
    return np.fft.irfft(X, n=len(x), axis=0), int(m.sum() * df)


def n_wave(dur, rise_ms=1.5, seed=0):
    """one sonic-boom N-wave: a shock rise (rise_ms), a linear fall to the negative peak, a second shock back to 0; a little
    turbulence on the ramp (real signatures are never clean)"""
    n = int(dur * SR); r = max(2, int(rise_ms / 1000 * SR))
    t = np.linspace(1.0, -1.0, n)
    g = np.random.default_rng(seed)
    turb = fft_filter(g.standard_normal(n), 300, 4000, 2) * 0.06
    y = t + turb
    y[:r] *= np.linspace(0, 1, r) ** 0.7
    tail = np.linspace(1, 0, r) ** 0.7
    return np.concatenate([y, y[-1] * tail])


def sonic_boom_synth(gap_s=0.38, n_dur=0.15, seed=7):
    """the double 'ba-BOOM' of a fighter: bow and tail shocks gap_s apart (the second slightly stronger, as heard on the
    ground), each an N-wave; ground reflection 6 ms later; a sub 'push' under each; returned peak 1.0, mono"""
    total = int((gap_s + n_dur + 0.6) * SR)
    y = np.zeros(total)
    for k, (t0, a) in enumerate([(0.0, 0.85), (gap_s, 1.0)]):
        nw = n_wave(n_dur * (1.0 + 0.06 * k), seed=seed + k) * a
        i = int(t0 * SR)
        y[i:i + len(nw)] += nw
        j = i + int(0.006 * SR)
        y[j:j + len(nw)] += 0.45 * nw                  # ground reflection
        tt = np.arange(int(0.35 * SR)) / SR
        sub = np.sin(2 * math.pi * 38 * tt) * np.exp(-tt / 0.09) * a * 0.55
        y[i:i + len(sub)] += sub[:max(0, min(len(sub), total - i))]
    y = fft_filter(y, 18.0, 9000.0, 2)
    y = y / float(np.abs(y).max())
    return np.tanh(2.2 * y) / math.tanh(2.2)          # drive: more weight per peak (a boom is loud, not just peaky)
