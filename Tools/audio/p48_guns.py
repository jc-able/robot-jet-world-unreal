#!/usr/bin/env python3
"""P48 gun sounds (JC, P48: "gunshots should sound like high caliber rounds being shot, and then when it makes contact with
the enemies ... it should sound like a bullet going and hitting metal"). Designs, from the P48 ElevenLabs takes
(SourceArt/audio/generated/el_p48_*.flac, Tools/audio/gen_p48.py) plus owned numpy synthesis, every new gun sound as one
composite per variant; build_audio.py turns them into cue layers (SYN entries `p48_*`, seed = variant index) and the
`jet_guns` loop. No library sounds.

  shot_dry(k), k = 0..5      blaster_fire layer 1: a high-caliber single shot (.50 anti-materiel rifle / heavy single-shot
                             autocannon): owned supersonic crack (N-wave + 1.5-9 kHz snap), the generated muzzle blast cut
                             short (hold 25 ms, tau 32 ms), an owned low body (85 -> 42 Hz glide, 40-120 Hz), the generated
                             action clack at +65 ms. Short on purpose: held fire is 6 shots/s.
  shot_echo(k)               blaster_fire layer 2: the outdoor slap-back + echo tail (the dry shot through an owned outdoor
                             impulse response: two facade slaps, a diffuse tail darker as it decays). A separate layer so the
                             game can fade it under the next shot (rules.p48.blaster_fire.echo_duck).
  metal_hit(k), k = 0..7     bullet_hit_metal: a heavy round on thick armour: generated hit + owned inharmonic plate ring
                             (2-6 kHz, plate-mode ratios) + owned low thud + impact snap; odd k carry a ricochet whine
                             (all generated since the P48 review: ricochet_a, _c, _e, _d for k = 1, 3, 5, 7).
  concrete_hit(k), k = 0..3  blaster_impact: a heavy bullet on concrete / ground: generated hit + owned crack, thud, debris.
  cannon_hit(k), k = 0..3    gun_impact: two 30 mm rounds 50 ms apart into concrete / ground (one cue per 0.1 s at 20 rounds/s).
  jet_guns_loop()            loop_jet_guns: 48 heavy rounds on an exact 0.05 s grid (20 rounds/s; 2.400 s), summed
                             circularly with their echo and a barrel-drive whine whose partials complete whole cycles in the
                             loop -> the wrap is the same signal as any other point (seamless by construction).
  jet_guns_tail()            jet_guns_tail: the last two rounds, the echo of the burst rolling away (the same impulse
                             response, continuing the loop's own echo), the drive whine winding down, slowing clicks.

  /opt/homebrew/bin/python3 Tools/audio/p48_guns.py <outdir>     (preview WAVs + measurements, no build)
"""
import json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR

PERIOD = 0.05            # RJTuning JetGunRate = 20 rounds/s
LOOP_ROUNDS = 48         # 2.400 s = 48 x 0.05 s (115200 samples)
GRID0 = 0.04             # the first round's onset in the loop (the game fades the loop in over 0.04 s)
PRE = 0.001              # kept before each part's onset

_cache = {}


CLIP = 32700 / 32768        # a 16-bit sample at or over this is taken as clipped (the API returns some takes clipped)
DECLIP = {}                 # name -> {"clipped": n, "of": n, "restored_peak_db": dB over full scale}


def declip(x, iters=40, lp_hz=5000.0):
    """restore flat-topped (clipped) runs of one channel: the clipped samples are unknown but beyond the clip level with the
    run's sign; iterate: low-pass the whole signal, keep the reliable samples, set each clipped one to the low-passed value
    pushed out to at least the clip level (a projected smooth extrapolation). Ends of runs stay continuous."""
    m = np.abs(x) >= CLIP
    if not m.any():
        return x, 0
    sgn = np.sign(x)
    y = x.copy()
    for _ in range(iters):
        z = A.fft_filter(y, None, lp_hz, 2)
        y[m] = sgn[m] * np.maximum(np.abs(z[m]), CLIP)
    return y, int(m.sum())


def gen(name):
    """a P48 take, mono (L+R)/2 of the declipped channels, 48 kHz"""
    if name not in _cache:
        x = A.load("gen:el_p48_%s.flac" % name, 2)
        chans, n_clip = [], 0
        for c in range(x.shape[1]):
            y, k = declip(x[:, c])
            chans.append(y); n_clip += k
        y = np.mean(chans, 0)
        DECLIP[name] = {"clipped": n_clip, "of": int(x.size), "restored_peak_db": round(A.peak_db(np.array(chans)), 2)}
        _cache[name] = y
    return _cache[name]


def rs(x, rate):
    """resample by `rate` (> 1 = higher and shorter)"""
    if rate == 1.0:
        return x.copy()
    n = int((len(x) - 2) / rate)
    return A.resample_tv(x, np.full(n, rate))


def from_onset(x, pre=PRE):
    a = A.onset_time(x, "onset")
    return x[max(0, int((a - pre) * SR)):].copy()


def fit(x, n):
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def env(n, hold, tau, att=0.0004):
    t = np.arange(n) / SR
    return np.minimum(t / att, 1.0) * np.where(t < hold, 1.0, np.exp(-(t - hold) / tau))


def pk(x):
    return x / max(1e-12, float(np.abs(x).max()))


def put(y, x, t, g=1.0, circular=False):
    i = int(round(t * SR))
    if circular:
        idx = (np.arange(len(x)) + i) % len(y)
        np.add.at(y, idx, g * x)
        return y
    a, b = max(0, i), min(len(y), i + len(x))
    if b > a:
        y[a:b] += g * x[a - i:b - i]
    return y


def conv(x, h, circular=False):
    if circular:
        n = len(x)
        return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(fit(h, n)), n=n)
    n = len(x) + len(h) - 1
    m = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(h, m), m)[:n]


def bands_e(x, spec):
    return {k: float(np.sum(A.fft_filter(x, lo, hi, 4) ** 2)) for k, (lo, hi) in spec.items()}


# ------------------------------------------------------------------ owned synthesis
def crack(seed, n_ms=0.45, snap_tau=0.003, snap=0.6):
    """a supersonic bullet crack: an N-wave of n_ms (a linear +1 -> -1 ramp with instant edges) + a 1.5-9 kHz noise snap"""
    n = int(0.03 * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    L = max(4, int(n_ms / 1000 * SR))
    y[2:2 + L] = np.linspace(1.0, -1.0, L)
    burst = A.fft_filter(A.noise(n, seed), 1500, 9000, 2) * np.exp(-t / snap_tau)
    return pk(y + snap * pk(burst))


def thump(f_hi=85.0, f_lo=42.0, glide=0.03, tau=0.05, dur=0.3):
    """a low body: a sine gliding f_hi -> f_lo, 1.5 ms attack, exponential decay"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f_lo + (f_hi - f_lo) * np.exp(-t / glide)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + 0.15 * np.sin(2 * ph)) * (1 - np.exp(-t / 0.0015)) * np.exp(-t / tau)


def plate_ring(seed, f0, dur=0.5, tau0=0.11):
    """inharmonic thick-plate ring: partials at plate-mode ratios (not integers), higher modes decaying faster"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    ratios = [1.0, 1.47, 1.93, 2.36, 2.81]
    y = np.zeros(n)
    for i, r in enumerate(ratios):
        f = f0 * r * g.uniform(0.985, 1.015)
        if f > 7500:
            continue
        a = g.uniform(0.5, 1.0) / (1 + 0.35 * i)
        y += a * np.sin(2 * np.pi * f * t + g.uniform(0, 2 * np.pi)) * np.exp(-t / (tau0 / (1 + 0.45 * i)))
    return pk(y * (1 - np.exp(-t / 0.0005)))


def whine(seed, f0=4200.0, f1=1500.0, dur=0.45, tau=0.18, delay=0.03):
    """a ricochet whine: a tumbling round flying off: a tone gliding f0 -> f1, wobbling at 55-85 Hz (tumble), with a
    2-8 kHz whizz around it; 15 ms rise, decaying"""
    g = np.random.default_rng(seed)
    n = int((dur + delay) * SR)
    y = np.zeros(n)
    m = int(dur * SR)
    t = np.arange(m) / SR
    f = f1 + (f0 - f1) * np.exp(-t / tau)
    f *= 1 + 0.012 * np.sin(2 * np.pi * g.uniform(9, 14) * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    am = 1 + 0.45 * np.sin(2 * np.pi * g.uniform(55, 85) * t)
    e = np.minimum(t / 0.015, 1) * np.exp(-t / (dur / 3.2))
    tone = (np.sin(ph) + 0.25 * np.sin(2 * ph + 0.5)) * am * e
    whizz = A.fft_filter(A.noise(m, seed + 7), 2000, 8000, 2) * e * am
    y[int(delay * SR):] = pk(tone) + 0.25 * pk(whizz)
    return y


def drive_whine(n, freqs=(420.0, 840.0, 1260.0, 2100.0), amps=(1.0, 0.5, 0.3, 0.15)):
    """the barrel drive's whine; with n = the loop length each partial must complete whole cycles (seamless)"""
    t = np.arange(n) / SR
    return pk(sum(a * np.sin(2 * np.pi * f * t) for f, a in zip(freqs, amps)))


def outdoor_ir(seed, pre=0.07, slaps=((0.0, 1.0), (0.12, 0.6), (0.26, 0.35)), t60=1.1, dur=1.3, diffuse=0.5):
    """an outdoor impulse response without the direct sound: facade slaps (band-limited clicks, darker each time) after
    `pre`, then a diffuse tail in three bands (lows decay slowest, highs fastest: air absorption), 20 ms build-up"""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    h = np.zeros(n)
    on = (t >= pre) * (1 - np.exp(-np.maximum(t - pre, 0) / 0.02))
    for j, (lo, hi, k) in enumerate(((None, 500, 1.0), (500, 2000, 0.7), (2000, None, 0.35))):
        tau = t60 / 6.91 * k
        h += A.fft_filter(A.noise(n, seed + j), lo, hi, 2) * on * np.exp(-np.maximum(t - pre, 0) / tau)
    h = diffuse * pk(h)
    for i, (dt, gn) in enumerate(slaps):
        L = int(0.006 * SR)
        c = A.fft_filter(np.pad(A.noise(L, seed + 10 + i) * np.exp(-np.arange(L) / (L / 4)), (0, L)), 150, 3500 / (1 + i), 2)
        put(h, pk(c) * gn, pre + dt + g.uniform(-0.012, 0.012))
    return h


# ------------------------------------------------------------------ 1. the arm gun's shot (blaster_fire)
SHOT_SRC = [("shot_cannon_c", 1.0), ("shot_street_f", 1.0), ("shot_rifle_d", 1.0), ("shot_50cal_a", 1.0),
            ("shot_hmg_e", 1.0), ("shot_cannon_c", 0.93)]
BANDS = {"all": (None, None), "low_40_120": (40, 120), "crack_2k_5k": (2000, 5000), "phone_300_7k": (300, 7000)}
SHOT_T = {"low_40_120": 0.30, "crack_2k_5k": 0.10, "phone_300_7k": 0.42}   # energy-share targets of the dry shot


def shot_parts(k):
    """body (the generated blast, short), thump (owned low body), crack (owned N-wave + snap), presence (the blast's own
    1-6 kHz, 12 ms), action (the generated clack at +62 ms)"""
    name, rate = SHOT_SRC[k % len(SHOT_SRC)]
    n = int(0.34 * SR)
    raw = fit(rs(from_onset(gen(name)), rate), n)
    b = pk(A.fft_filter(raw * env(n, 0.025, 0.032), 30, None, 2))
    pres = pk(A.fft_filter(raw, 1000, 6000, 2) * env(n, 0.006, 0.012))
    c = fit(crack(100 + k, 0.45, 0.006, 0.9), n)
    th = fit(thump(85 + 4 * (k % 3), 42 + 2 * (k % 2), 0.03, 0.05), n)
    act = from_onset(A.fft_filter(gen("action_a"), 700, None, 2))
    act = fit(act, int(0.09 * SR)) * env(int(0.09 * SR), 0.045, 0.012)
    a = put(np.zeros(n), pk(act), 0.062 + 0.004 * k)
    return {"body": b, "thump": th, "crack": c, "presence": pres, "action": a}


def solve_mix(parts, fixed, free, targets, grid=np.linspace(0.0, 2.5, 26)):
    """gains of the `free` parts (the `fixed` ones at their gains) whose sum's band-energy shares come closest to `targets`
    (log error). Band energies of a sum come from per-band Gram matrices, so the search is cheap."""
    names = list(fixed) + list(free)
    X = {b: np.array([A.fft_filter(parts[nm], lo, hi, 4) for nm in names]) for b, (lo, hi) in BANDS.items()}
    Gm = {b: X[b] @ X[b].T for b in BANDS}
    g0 = np.array([fixed[nm] for nm in fixed])
    best = None
    import itertools
    for gs in itertools.product(grid, repeat=len(free)):
        g = np.concatenate([g0, gs])
        e = {b: float(g @ Gm[b] @ g) for b in BANDS}
        err = sum((math.log(max(e[b], 1e-12) / e["all"]) - math.log(v)) ** 2 for b, v in targets.items())
        if best is None or err < best[0]:
            best = (err, dict(zip(free, gs)), {b: round(100 * e[b] / e["all"], 1) for b in targets})
    return best[1], best[2], round(best[0], 3)


_shot = {}
SHOT_GLUE_DB = 6.0       # tanh soft clip this far under the peak: a gunshot's crack is one sample wide; unclipped, the shot
                         # needed +6 dB of gain (true peak +0.2 dBTP at gain) to reach its loudness (the master limiter's job)


def glue(x, below):
    thr = float(np.abs(x).max()) * A.undb(-below)
    return thr * np.tanh(x / thr)


def shot_dry(k):
    if k not in _shot:
        p = shot_parts(k)
        g, sh, err = solve_mix(p, {"body": 1.0, "action": 0.10}, ["thump", "crack", "presence"], SHOT_T)
        y = glue(pk(p["body"] + 0.10 * p["action"] + sum(g[nm] * p[nm] for nm in g)), SHOT_GLUE_DB)
        _shot[k] = (pk(y), {"gains": {nm: round(float(v), 2) for nm, v in g.items()}, "shares_pct": sh, "err": err})
    return _shot[k][0]


def shot_echo(k):
    y = conv(shot_dry(k), outdoor_ir(200 + k, pre=0.075 + 0.01 * (k % 3)))[:int(1.3 * SR)]
    return pk(A.fft_filter(y, 120, 6000, 2)) * A.fades(np.ones(len(y)), 0.0, 0.2)


# ------------------------------------------------------------------ 3. bullet on metal (bullet_hit_metal)
# (take, rate, ricochet: None / "gen" (the take's own whine) / "syn" (owned whine), plate f0, take onset search start s)
METAL_SRC = [("metal_hit_a", 1.0, None, 2300.0, 0.0), ("ricochet_a", 1.0, "gen", 2550.0, 0.0),
             ("metal_hit_b", 1.0, None, 2050.0, 0.0), ("ricochet_c", 1.0, "gen", 2700.0, 0.38),
             ("metal_hit_c", 1.0, None, 2450.0, 0.0), ("ricochet_e", 1.0, "gen", 2200.0, 0.0),
             ("metal_hit_d", 1.0, None, 2600.0, 0.0), ("ricochet_d", 1.0, "gen", 2150.0, 0.0)]
# P48 review fix (crash round, p48_audio_int item 4): variants 6 and 8 (k = 5, 7) were "syn" (ricochet_b / metal_hit_b + the owned
# whine(): two pure gliding partials on silence, the old sci-fi zap's signature). Now generated real ricochets: ricochet_e (a
# tumbling fragment: broadband flutter at the tumble rate + a short low glide) and ricochet_d (several inharmonic partials
# gliding down together over broadband noise, like ricochet_a). whine() stays for reference, unused.


def metal_hit(k):
    name, rate, ric, f0, t0 = METAL_SRC[k % len(METAL_SRC)]
    dur = 0.85 if ric else 0.5
    n = int(dur * SR)
    x = gen(name)[int(t0 * SR):]
    b = rs(from_onset(x), rate)
    if ric == "gen":
        b = fit(b, n) * env(n, 0.02, 0.25)
    else:
        b = fit(b, n) * env(n, 0.01, 0.07)
    b = pk(A.fft_filter(b, 30, None, 2))
    ring = fit(plate_ring(300 + k, f0, 0.5, 0.10), n)
    thud = fit(thump(115, 62, 0.012, 0.022, 0.2), n)
    snap = fit(crack(320 + k, 0.25, 0.002, 1.0), n)
    y = b + 0.32 * ring + 0.45 * thud + 0.35 * snap
    if ric == "syn":
        g = np.random.default_rng(340 + k)
        y = y + 0.42 * fit(whine(340 + k, g.uniform(3800, 4600), g.uniform(1300, 1800), 0.5, 0.16, 0.035), n)
    return pk(A.fades(y, 0.0005, 0.06))


# ------------------------------------------------------------------ 4. bullet on concrete (blaster_impact) and cannon rounds (gun_impact)
CONC_SRC = [("concrete_hit_b", 1.0), ("ground_hit_c", 1.0), ("concrete_hit_b", 0.86), ("ground_hit_c", 1.12)]


CONC_T = {"low_40_120": 0.22, "crack_2k_5k": 0.12, "phone_300_7k": 0.55}
_conc = {}


def concrete_hit(k, dur=0.7, targets=None):
    key = (k, dur, tuple(sorted((targets or CONC_T).items())))
    if key not in _conc:
        name, rate = CONC_SRC[k % len(CONC_SRC)]
        n = int(dur * SR)
        p = {"body": pk(A.fft_filter(fit(rs(from_onset(gen(name)), rate), n) * env(n, 0.012, 0.11), 30, None, 2)),
             "crack": fit(crack(400 + k, 0.35, 0.004, 0.8), n),
             "thump": fit(thump(95, 50, 0.015, 0.035, 0.3), n),
             "debris": pk(put(np.zeros(n), A.grains(dur - 0.05, 110, 900, 7000, 410 + k, decay=0.14, density_tau=0.12), 0.012))}
        g, sh, err = solve_mix(p, {"body": 1.0}, ["crack", "thump", "debris"], targets or CONC_T, np.linspace(0, 2.0, 21))
        _conc[key] = (pk(A.fades(p["body"] + sum(g[nm] * p[nm] for nm in g), 0.0005, 0.08)),
                      {"gains": {a: round(float(b), 2) for a, b in g.items()}, "shares_pct": sh})
    return _conc[key][0]


CANNON_HIT_T = {"low_40_120": 0.18, "crack_2k_5k": 0.12, "phone_300_7k": 0.6}   # before the 0.84 drop + thumps


def cannon_hit(k):
    n = int(0.62 * SR)
    a = concrete_hit(k, 0.55, CANNON_HIT_T)
    b = concrete_hit(k + 1, 0.55, CANNON_HIT_T)
    heavy = lambda x: rs(x, 0.84)
    y = put(np.zeros(n), heavy(a), 0.0) + put(np.zeros(n), heavy(b), PERIOD, A.undb(-2.0))
    y += 0.6 * put(np.zeros(n), thump(75, 40, 0.02, 0.06, 0.4), 0.0) + 0.5 * put(np.zeros(n), thump(72, 40, 0.02, 0.06, 0.4), PERIOD)
    return pk(A.fades(y, 0.0005, 0.1))


# ------------------------------------------------------------------ 2. the jet nose cannon (loop_jet_guns, jet_guns_tail)
ROUND_CRACK = ["shot_cannon_c", "shot_rifle_d", "shot_hmg_e", "shot_street_f", "shot_50cal_a", "shot_cannon_c"]
ROUND_BODY = ["cannon_round_b", "cannon_round_c", "cannon_round_b", "cannon_round_c", "cannon_round_a", "cannon_round_b"]


ROUND_T = {"low_40_120": 0.40, "crack_2k_5k": 0.08, "phone_300_7k": 0.35}
_round = {}


def cannon_round(k):
    """one 30 mm round, ~40 ms to -20 dB: the generated report's first ms high-passed (its crack and blast), the generated
    round's low body, owned thump + N-wave crack; gains solved for ROUND_T"""
    if k not in _round:
        n = int(0.14 * SR)
        j = k % len(ROUND_CRACK)
        p = {"report": pk(fit(A.fft_filter(from_onset(gen(ROUND_CRACK[j])), 350, None, 2), n) * env(n, 0.005, 0.016)),
             "body": pk(fit(A.fft_filter(from_onset(gen(ROUND_BODY[j])), None, 300, 2), n) * env(n, 0.006, 0.016)),
             "thump": fit(thump(95 + 3 * j, 48, 0.01, 0.02, 0.14), n),
             "crack": fit(crack(500 + k, 0.4, 0.004, 0.8), n)}
        g, sh, err = solve_mix(p, {"report": 1.0}, ["body", "thump", "crack"], ROUND_T, np.linspace(0, 2.5, 21))
        _round[k] = (pk(p["report"] + sum(g[nm] * p[nm] for nm in g)), {"gains": {a: round(float(b), 2) for a, b in g.items()},
                                                                         "shares_pct": sh})
    return _round[k][0]


def _round_seq(n_rounds, seed=48):
    g = np.random.default_rng(seed)
    seq, last = [], -1
    for _ in range(n_rounds):
        k = int(g.integers(0, len(ROUND_CRACK)))
        while k == last:
            k = int(g.integers(0, len(ROUND_CRACK)))
        seq.append((k, float(g.uniform(-0.8, 0.8)), float(g.uniform(0.98, 1.02))))
        last = k
    return seq


LOOP_ECHO_DB, LOOP_DRIVE_DB = -6.0, -24.0
TAIL_TONE_DB, TAIL_WHIR_DB = -10.0, -2.0     # P48 review fix: the tail's drive tone under the barrel whir; the whir re the old drive
GUN_IR = dict(pre=0.05, slaps=((0.0, 1.0), (0.13, 0.55), (0.29, 0.3)), t60=1.0, dur=1.1)


def jet_guns_dry(n_rounds=LOOP_ROUNDS, seed=48, circular=True, extra=0.0):
    N = int(round(n_rounds * PERIOD * SR)) + int(extra * SR)
    dry = np.zeros(N)
    for j, (k, gdb, rate) in enumerate(_round_seq(n_rounds, seed)):
        put(dry, rs(cannon_round(k), rate), GRID0 + j * PERIOD - PRE, A.undb(gdb), circular=circular)
    return dry


def jet_guns_loop(raw=False):
    """-> mono loop (peak 1; raw=True: on the rounds' own scale, as jet_guns_tail(raw=True)), exactly LOOP_ROUNDS x PERIOD
    long, rounds on the grid GRID0 + j x PERIOD"""
    dry = jet_guns_dry()
    N = len(dry)
    h = outdoor_ir(600, **GUN_IR)
    echo = conv(dry, h, circular=True)
    echo *= A.undb(LOOP_ECHO_DB) * float(np.abs(dry).max()) / float(np.abs(echo).max())
    loop_s = N / SR
    fr = [round(f * loop_s) / loop_s for f in (420.0, 840.0, 1260.0, 2100.0)]        # whole cycles in the loop
    drv = drive_whine(N, fr) * A.undb(LOOP_DRIVE_DB) * float(np.abs(dry).max())
    y = A.fft_filter(dry + echo + drv, 30, None, 2, circular=True)
    return (y if raw else pk(y)), {"rounds": LOOP_ROUNDS, "period_s": PERIOD, "grid0_s": GRID0, "drive_hz": [round(f, 3) for f in fr],
                   "echo_db": LOOP_ECHO_DB, "drive_db": LOOP_DRIVE_DB}


def jet_guns_tail(raw=False):
    """the stop: 1.2 s of firing (rounds before t = 0) only as their echo, two last rounds at 0 and 0.05 s, the echo of all
    of them from t = 0 on, the barrels spinning down (a pulsed mechanical whir over a faint 420 -> 70 Hz drive tone, tau 0.3 s),
    slowing barrel clicks"""
    lead = 1.2
    n_pre = int(round(lead / PERIOD))
    dur = 2.1
    N = int((lead + dur) * SR)
    seq = _round_seq(n_pre + 2, seed=49)
    dry_all = np.zeros(N)
    dry_last = np.zeros(N)
    for j, (k, gdb, rate) in enumerate(seq):
        t = lead - n_pre * PERIOD + j * PERIOD - PRE
        x = rs(cannon_round(k), rate) * A.undb(gdb - (1.5 if j == n_pre + 1 else 0.0))
        put(dry_all, x, t)
        if j >= n_pre:
            put(dry_last, x, t)
    h = outdoor_ir(600, **GUN_IR)
    echo = conv(dry_all, h)[:N]
    ref = float(np.abs(dry_all).max())
    echo *= A.undb(LOOP_ECHO_DB) * ref / float(np.abs(conv(jet_guns_dry(), h, circular=True)).max())
    i0 = int(lead * SR)
    m = int(dur * SR)
    t = np.arange(m) / SR
    f = 70 + 350 * np.exp(-t / 0.35)
    ph = 2 * np.pi * np.cumsum(f) / SR
    drv = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph) + 0.15 * np.sin(5 * ph)) / 1.95
    # P48 review fix: the drive's lone harmonic glide was the only sound left from 0.4 s (-37.8 dB vs the echo's -39.0) = a
    # sci-fi power-down. Now the spin-down is mechanical: the tone TAIL_TONE_DB under a whir of the rotating barrels
    # (400-2500 Hz noise pulsed at the barrel passing rate f / 6, which slows with the drive) and it dies sooner (tau 0.3 s)
    e = np.exp(-t / 0.3)
    whir = A.fft_filter(A.noise(m, 4907), 400, 2500, 2)
    whir = pk(whir * (0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(f / 6.0) / SR)) ** 2))
    drv = (A.undb(TAIL_TONE_DB) * drv + whir) * e * A.undb(LOOP_DRIVE_DB + 4 + TAIL_WHIR_DB) * ref
    clicks = np.zeros(m)
    clk = from_onset(A.fft_filter(gen("action_a"), 1500, None, 2))[:int(0.012 * SR)]
    clk = pk(clk * env(len(clk), 0.002, 0.003))
    tc, rate = 0.1, 14.0
    while tc < 1.3 and rate > 2.5:
        put(clicks, clk, tc, 0.08 * ref * math.exp(-tc / 0.8))
        tc += 1.0 / rate
        rate *= 0.86
    y = dry_last[i0:] + echo[i0:] + drv + clicks
    y = A.fades(A.fft_filter(y, 30, None, 2), 0.0005, 0.5)
    return y if raw else pk(y)


def tail_vs_loop_lu():
    """momentary max of the tail minus the loop's (tiled 4 s), both on the rounds' own scale: build_audio.py sets the tail's
    gain from the loop's with it, so the last rounds sound as loud as the firing they end"""
    lp = jet_guns_loop(raw=True)[0]
    mm = lambda x: max(m for _, m in A.ebur128(np.concatenate([np.zeros(SR // 2), x, np.zeros(SR // 2)]) * 0.25, keep_frames=True)["frames"])
    return round(mm(jet_guns_tail(raw=True)) - mm(np.tile(lp, 2)[:4 * SR]), 2)


# ------------------------------------------------------------------ build_audio.py hooks (SYN: seed = variant index)
SYN = {"p48_shot": lambda s: shot_dry(s), "p48_shot_echo": lambda s: shot_echo(s), "p48_metal": lambda s: metal_hit(s),
       "p48_concrete": lambda s: concrete_hit(s), "p48_cannon_hit": lambda s: cannon_hit(s),
       "p48_guns_tail": lambda s: jet_guns_tail()}


def preview(out):
    import p48_measure as M
    os.makedirs(out, exist_ok=True)
    rep = {}
    def w(name, x):
        A.write_wav(os.path.join(out, name + ".wav"), x * A.undb(-1.0))
        rep[name] = M.summary(x)
    for k in range(6):
        w(f"shot_{k}", shot_dry(k)); rep[f"shot_{k}"]["gains"] = _shot[k][1]["gains"]
        w(f"shot_echo_{k}", shot_echo(k))
    for k in range(8):
        w(f"metal_{k}", metal_hit(k))
    for k in range(4):
        w(f"concrete_{k}", concrete_hit(k)); w(f"cannon_hit_{k}", cannon_hit(k))
    for k in range(6):
        w(f"round_{k}", cannon_round(k))
    lp, info = jet_guns_loop()
    w("loop_jet_guns", lp)
    rep["loop_jet_guns"].update({"seam": M.seam(lp, PERIOD), "mod": M.mod_depth(lp, PERIOD), "info": info})
    w("jet_guns_tail", jet_guns_tail())
    json.dump(rep, open(os.path.join(out, "preview.json"), "w"), indent=1)
    return rep


if __name__ == "__main__":
    r = preview(sys.argv[1])
    for k, v in r.items():
        s = v["shares_pct"]
        print(f"{k:16s} dur {v['dur_s']:5.2f} act {v['active_s_-40dB']:5.2f} att {v['attack_ms']:5.1f} d20 {v['decay_-20dB_s']} "
              f"lo {s['low_40_120']:5.1f} ph {s['phone_300_7k']:5.1f} cr {s['crack_2k_5k']:5.1f} ringT20 {v['ring_T20_s']} "
              f"peaks {v['ring_peaks_hz_prom_db'][:3]} {v.get('gains', '')} {v.get('seam', '')} {v.get('mod', '')}")
