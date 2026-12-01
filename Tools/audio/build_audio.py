#!/usr/bin/env python3
"""Robot Jet World audio build (P40): game-ready one-shot cues and seamless loops from JC's original videos' own sound,
generated jet/boom/beds where the videos have none, and owned synthesis. No library (Epidemic) sounds.

  /opt/homebrew/bin/python3 Tools/audio/build_audio.py            (writes SourceArt/audio/wav/*.wav, cues.json, README.md, demo_sequence.wav,
                                                                     build_report.json, demo_report.json; about 1 min)

Sources (read only):
  vid:  the audio tracks of JC's Seedance videos (~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/video/ and video/ultra/out/),
        cut here by time window (ORIG below; the windows of ~/RobotUltraBlender/sfx_orig/index.json plus new ones: servo whines,
        the roll slide, longer tails).
  gen:  SourceArt/audio/generated/*.flac, made once with the ElevenLabs sound-effects API (prompts + credits in
        generated/SOURCES.json): the jet idle/cruise/military/afterburner loops, the afterburner bloom, the sonic-boom tail, a
        close fly-by, the free-fall wind, rooftop wind and city beds (the videos have no passage longer than 3.6 s, no pass-by).
  syn:  numpy synthesis (owned): surface crunches, water, the sonic-boom N-waves, air rush, robot idle hum.
Timing follows the v5.3 film (24 fps frame offsets to each event). Layers that replace a dropped library layer are level-matched
to it (Tools/audio/film_layer_levels.json: momentary max of the old layer at its gain); the transformation cues lead with the
originals made "full and clear" (clarity(): rumble cut, mud dip, presence and air lift, attack emphasis) and layer 2-3 original
cuts each (JC P40: "they sound like a Transformers movie").

Each layer becomes one mono 48 kHz 16-bit WAV, cut so it starts PRE (5 ms) before its onset, 5 ms fade-in, the film's fade-out,
peak-normalised to -1 dBTP; `gain_db` restores the level and `delay` puts the onset where the film put it relative to the clip
event (negative = scheduled ahead). Variants of a layer are normalised together, so one gain fits all of them.
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os, shutil, sys, time, zlib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiolib as A
from audiolib import SR

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "audio")
WAV = os.path.join(OUT, "wav")
F = 1.0 / A.FPS          # one film frame
PRE = 0.005              # pre-roll kept before each onset
PEAK = -1.0              # written peak, dBFS
LEVELS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "film_layer_levels.json")))["levels"]

# ------------------------------------------------------------------ original video windows (path under RobotTransformation_ColorMatch/)
_v, _u = "video/", "video/ultra/out/"
ORIG = {
    "transform_1": (_v + "seedance25_v14_stride_SE_720p.mp4", 1.352, 2.400),
    "transform_2": (_u + "d1_s3c.mp4", 2.268, 3.280),
    "transform_3": (_v + "seedance25_v10_stride_startframe_720p.mp4", 3.702, 4.690),
    "transform_4": (_v + "seedance25_v10_stride_startframe_720p.mp4", 5.038, 5.690),
    "transform_5": (_v + "seedance25_v2_drone_720p.mp4", 4.630, 5.280),
    "transform_6": (_u + "F_r3a_s3f_4k.mp4", 3.828, 4.990),
    "transform_7": (_u + "d1_s2c.mp4", 2.296, 3.380),
    "lock_1": (_u + "F_d2_s1c_4k.mp4", 6.596, 7.200),
    "lock_2": (_v + "seedance25_v3_ground_takeoff_720p.mp4", 4.956, 5.570),
    "lock_3": (_u + "F_r2b_s3f_4k.mp4", 5.678, 6.010),
    "lock_4": (_u + "F_d1_s3c_4k.mp4", 4.936, 5.380),
    "lock_5": (_v + "seedance25_v12_dive_SE_720p.mp4", 4.986, 5.570),
    "ignition_1": (_u + "F_d2_s1c_4k.mp4", 7.154, 9.650),
    "ignition_2": (_v + "seedance25_v2_drone_720p.mp4", 6.306, 8.960),
    "ignition_4": (_u + "F_r3a_s3f_4k.mp4", 6.208, 8.810),
    "ignition_5": (_u + "F_d1_s3c_4k.mp4", 6.198, 8.100),
    "jetpass_1": (_u + "F_d1_s3c_4k.mp4", 8.316, 9.720),
    "jetpass_2": (_u + "d1_s3f.mp4", 7.390, 8.710),
    "jetbed_1": (_v + "seedance25_v10_stride_startframe_720p.mp4", 0.300, 3.500),
    "jetbed_2": (_u + "F_r2a_s2f_4k.mp4", 0.200, 3.000),
    "jetbed_3": (_u + "d1_s2f.mp4", 0.200, 3.000),
    "climb_1": (_v + "seedance25_v9_takeoff_startframe_720p.mp4", 6.800, 9.900),
    "climb_2": (_u + "F_c1_s3f_4k.mp4", 6.900, 9.900),
    "impact_1": (_u + "F_c1_s2f_4k.mp4", 5.210, 5.840),
    "impact_2": (_u + "F_r2a_s2f_4k.mp4", 6.256, 7.820),
    "impact_3": (_u + "F_d1_s2c_4k.mp4", 4.282, 5.440),
    "impact_4": (_v + "seedance25_v11_roll_startframe_720p.mp4", 3.682, 5.170),
    "impact_5": (_v + "seedance25_v5_landing_stride_720p.mp4", 4.618, 5.330),
    "roll_1": (_u + "F_d1_s2c_4k.mp4", 5.700, 7.200),
    "roll_2": (_u + "F_c1_s2f_4k.mp4", 5.820, 7.000),
    "roll_3": (_u + "F_r2a_s2f_4k.mp4", 8.250, 9.150),
    "roll_4": (_u + "ref_jumproll.mp4", 6.260, 7.920),
    "step_1": (_u + "F_d2_s1c_4k.mp4", 1.146, 1.620),
    "step_2": (_u + "d1_s1c.mp4", 1.020, 1.770),
    "step_3": (_u + "r2a_s2f.mp4", 9.622, 9.980),
    "step_4": (_v + "seedance25_v10_stride_startframe_720p.mp4", 7.922, 8.400),
    "step_5": (_u + "F_c1_s3f_4k.mp4", 0.878, 1.320),
    "pushoff_1": (_v + "seedance25_v3_ground_takeoff_720p.mp4", 3.326, 4.190),
    "pushoff_2": (_u + "F_d2_s1c_4k.mp4", 1.996, 3.340),
    "pushoff_3": (_u + "F_r3a_s3f_4k.mp4", 2.964, 3.820),
    "pushoff_4": (_u + "F_r2b_s3f_4k.mp4", 3.952, 4.840),
    "wind_1": (_u + "r2b_s1f.mp4", 2.750, 4.150),
    "wind_2": (_v + "seedance25_v12_dive_SE_720p.mp4", 2.200, 3.800),
    "wind_4": (_v + "seedance25_v2_drone_720p.mp4", 3.250, 3.900),
    # new P40 windows (scanned here): servo whines that track the run (1.1-1.2 kHz tonal stacks), the landing slide
    "servo_run": (_u + "F_r2b_s3f_4k.mp4", 3.020, 3.710),
    "servo_dive": (_v + "seedance25_v8_dive_startframe_720p.mp4", 1.100, 1.840),
    "scrape_slide": (_v + "seedance25_v11_roll_startframe_720p.mp4", 3.900, 4.800),
    # P44 (sfx_orig/index.json windows): the steadiest original air (free fall after the leap) and the third ignition
    "wind_3": (_u + "c1_s1f.mp4", 2.620, 3.220),
    "ignition_3": (_u + "d1_s1c.mp4", 7.828, 9.720),
}
O = lambda k: "vid:" + k
G = lambda f: "gen:" + f
T1, T2, T3, T4, T5, T6, T7 = (O("transform_%d" % i) for i in range(1, 8))
L1, L2, L3, L4, L5 = (O("lock_%d" % i) for i in range(1, 6))
I1, I2, I4, I5 = O("ignition_1"), O("ignition_2"), O("ignition_4"), O("ignition_5")
IM1, IM2, IM3, IM4, IM5 = (O("impact_%d" % i) for i in range(1, 6))
R1, R2, R3, R4 = (O("roll_%d" % i) for i in range(1, 5))
STEPS_O = [O("step_1"), O("step_3"), O("step_4"), O("step_5")]
S2, S3 = O("step_2"), O("step_3")
P1, P2, P3, P4 = O("pushoff_1"), O("pushoff_2"), O("pushoff_3"), O("pushoff_4")
JP1, JP2, CL1, CL2 = O("jetpass_1"), O("jetpass_2"), O("climb_1"), O("climb_2")
WIND1, WIND2, WIND4 = O("wind_1"), O("wind_2"), O("wind_4")
SVR, SVD, SLIDE = O("servo_run"), O("servo_dive"), O("scrape_slide")
G_CRUISE, G_MIL, G_IDLE, G_WHINE = G("el_cruise_b.flac"), G("el_mil_a.flac"), G("el_idle_b.flac"), G("el_idle_a.flac")
G_AB_A, G_AB_B, G_IGN, G_BOOM, G_FLYBY = (G("el_ab_a.flac"), G("el_ab_b.flac"), G("el_ign_a.flac"), G("el_boom_b.flac"),
                                          G("el_flyby_a.flac"))
G_CRACK1, G_CRACK3 = G("el_boomcrack_1.flac"), G("el_boomcrack_3.flac")     # P41: the sonic boom's double crack (generated strikes)
# P44 generations (Tools/audio/gen_p44.py; prompts + credits in generated/SOURCES.json "p44")
GP = lambda n: G("el_p44_%s.flac" % n)
G_GLASS_A, G_GLASS_B, G_SCRAPE = GP("crash_glass_a"), GP("crash_glass_b"), GP("crash_scrape_a")
G_PWHOOSH, G_PHIT_A, G_PHIT_B = GP("punch_whoosh_a"), GP("punch_hit_a"), GP("punch_hit_b")
G_SHOT = [GP("blaster_shot_1"), GP("blaster_shot_2"), GP("blaster_shot_3")]
G_BHIT = [GP("blaster_hit_1"), GP("blaster_hit_2")]
G_VENT, G_GUNS, G_GUNS_TAIL = GP("blaster_overheat_a"), "el_p44_jet_guns_loop_a.flac", GP("jet_guns_tail_b")
G_GHIT = [GP("gun_hit_1"), GP("gun_hit_2"), GP("gun_impact_a")]
G_MISSILE, G_EXPL_A, G_EXPL_B = GP("missile_launch_a"), GP("explosion_big_a"), GP("explosion_big_b")
WIND3, I3 = O("wind_3"), O("ignition_3")
SV_SL = [0.00, 0.17, 0.34, 0.51]       # four 0.17 s slices of the run whine (servo foley, one per footstep variant)


def L(src, at=0.0, trim=0.0, dur=None, db=0.0, align="onset", fi=0.005, fo=0.15, rate=1.0, env=None, filt=None,
      tag="", var=None, match=None, match_db=0.0, rel=None, cap_db=None, var_match=False, play_peak_cap=None):
    """one layer: `at` = seconds from the event where the `align` point of the cut lands (align=None: where the cut starts);
    env = [(seconds from the event, dB)]; filt = callable on the cut; var = list of per-variant overrides;
    match = 'cue/tag' of film_layer_levels.json (or a number, LUFS): set the gain so the layer's momentary max equals it + match_db"""
    d = dict(src=src, at=at, trim=trim, dur=dur, db=db, align=align, fi=fi, fo=fo, rate=rate, env=env, filt=filt,
             tag=tag, var=var, match=match, match_db=match_db)
    if rel is not None:
        d["rel"] = rel
    if cap_db is not None:
        d["cap_db"] = cap_db                                        # inside a MIXES stack: level relative to its first layer
    if var_match:
        d["var_match"] = True                                       # P44: variants level-matched (momentary max) before the joint normalisation
    if play_peak_cap is not None:
        d["play_peak_cap"] = play_peak_cap                          # P48 review: every variant's true peak AT ITS GAIN <= this (dBFS)
    return d


# ------------------------------------------------------------------ filters (on the cut, before placement)
def bp(lo, hi):
    return lambda x: A.fft_filter(x, lo, hi, 2)


def lp(hi):
    return lambda x: A.fft_filter(x, None, hi, 2)


def hp(lo):
    return lambda x: A.fft_filter(x, lo, None, 2)


CLEAR = lambda x: A.clarity(x, presence_db=5.0, air_db=3.5, mud_db=-3.0, transient_db=6.0, drive=0.35)
CLEAR_DETAIL = lambda x: A.clarity(A.fft_filter(x, 350, None, 2), presence_db=4.0, air_db=4.0, mud_db=0.0, transient_db=8.0)
CLEAR_LOCK = lambda x: A.clarity(x, presence_db=4.0, air_db=3.0, mud_db=-2.0, transient_db=7.0, drive=0.25)
METAL = lambda x: A.clarity(A.fft_filter(x, 1200, None, 2), presence_db=3.0, air_db=4.0, mud_db=0.0, transient_db=8.0)
SERVO = lambda x: A.fft_filter(x, 650, 6000, 2)


# ------------------------------------------------------------------ synthesised (owned) layers, mono, peak 1.0
def _pk(x):
    return x / max(1e-9, float(np.abs(x).max()))


def syn_dirt(seed):           # grass/dirt: a dull low thud + a soft crunch of soil and stalks
    n = int(0.32 * SR); t = np.arange(n) / SR
    thud = A.fft_filter(A.noise(n, seed), 40, 260, 2) * np.exp(-t / 0.045)
    crunch = A.grains(0.32, 70, 500, 3500, seed + 1, decay=0.08)
    rustle = A.fft_filter(A.noise(n, seed + 2), 2500, 7000, 2) * np.exp(-t / 0.06) * 0.15
    return _pk(_pk(thud) + 0.45 * _pk(crunch) + rustle)


def syn_snow(seed):           # snow: a squeaky compressed crunch, grains 1.2-7 kHz over ~0.25 s, a soft low push
    n = int(0.42 * SR); t = np.arange(n) / SR
    crunch = A.grains(0.42, 160, 1200, 7000, seed, g_len=(0.001, 0.005), decay=0.16, density_tau=0.09)
    push = A.fft_filter(A.noise(n, seed + 1), 60, 400, 2) * np.exp(-t / 0.05)
    return _pk(_pk(crunch) + 0.5 * _pk(push))


def syn_water_step(seed):     # wading step: a slap, a band-swept splash and droplets
    n = int(0.7 * SR); t = np.arange(n) / SR
    g = np.random.default_rng(seed)
    body = A.noise(n, seed) * np.exp(-t / 0.09)
    lo = A.fft_filter(body, 400, 1800, 2); hi = A.fft_filter(body, 1500, 6000, 2)
    sw = np.clip(t / 0.15, 0, 1)
    splash = lo * (1 - sw) + hi * sw * 0.7
    slap = A.fft_filter(A.noise(n, seed + 3), 150, 900, 2) * np.exp(-t / 0.012)
    drops = A.droplets(0.7, 14, seed + 4, start=0.08, spread=0.4)
    return _pk(_pk(splash) + 0.6 * _pk(slap) + 0.25 * _pk(drops) * g.uniform(0.9, 1.1))


def syn_splash(seed):         # big landing splash: impact sheet of water, the plume falling back, a rain of droplets
    n = int(2.2 * SR); t = np.arange(n) / SR
    att = np.clip(t / 0.012, 0, 1)
    sheet = A.fft_filter(A.noise(n, seed), 180, 6500, 2) * att * np.exp(-t / 0.28)
    fall_env = np.exp(-((t - 0.75) / 0.32) ** 2)
    fall = A.fft_filter(A.noise(n, seed + 1), 700, 8000, 2) * fall_env * 0.45
    boom = A.fft_filter(A.noise(n, seed + 2), 30, 160, 2) * att * np.exp(-t / 0.18)
    drops = A.droplets(2.2, 70, seed + 3, f_lo=700, f_hi=3500, start=0.15, spread=1.3)
    return _pk(_pk(sheet) + 0.8 * _pk(boom) + 0.5 * _pk(fall) + 0.18 * _pk(drops))


def syn_boom(seed):           # the sonic boom's double N-wave (0.38 s apart), owned synthesis
    return A.sonic_boom_synth(gap_s=0.38, n_dur=0.15, seed=seed)


def _strike(x, dur=0.16):
    """the strongest 250 Hz-6 kHz onset of a hit: dur s from 1 ms before it, band-passed (no sub: the N-waves carry that)"""
    m = A.fft_filter(x, 250, 6000, 4)
    a = int(A.onset_time(m, "onset") * SR)
    return m[max(0, a - int(0.001 * SR)):a + int(dur * SR)]


def _crack_env(n, tau1=0.028, tau2=0.09, k2=0.22):
    t = np.arange(n) / SR                              # 0.6 ms shock rise, 28 ms crack, a 90 ms tail at -13 dB
    return (1 - np.exp(-t / 0.0006)) * (np.exp(-t / tau1) + k2 * np.exp(-t / tau2))


def _one_crack(imp, el, seed, amp):
    """one crack: a 0.5-5 kHz noise snap (owned) + an original impact's strike + a generated boom strike, each shaped to the
    same sharp envelope and peak-matched (1 / 0.9 / 0.8), tanh-glued, a ground reflection 5 ms later"""
    n = int(0.16 * SR)
    parts = []
    for x, g in ((A.fft_filter(A.noise(n, seed), 500, 5000, 2), 1.0), (imp, 0.9), (el, 0.8)):
        x = np.pad(x, (0, max(0, n - len(x))))[:n] * _crack_env(n)
        parts.append(g * x / float(np.abs(x).max()))
    y = sum(parts)
    y = np.tanh(BOOM_CRACK_DRIVE * y / float(np.abs(y).max())) / math.tanh(BOOM_CRACK_DRIVE)
    out = y.copy(); j = int(0.005 * SR); out[j:] += 0.35 * y[:-j]
    return amp * out / float(np.abs(out).max())


def cmp_crack(seed, gap=0.38):
    """P41 (the capture check: the boom was ~91 % sub-bass, so on a phone it read as the beds' duck): the sonic boom's sharp
    DOUBLE CRACK with its energy at 250 Hz-6 kHz, the cracks gap s apart (= the N-waves'). Crack 1 = original impact_5's strike
    + the generated el_boomcrack_3 strike; crack 2 (stronger, as heard on the ground) = original impact_1's strike + el_boomcrack_1's."""
    v = lambda k: A.video_window(*ORIG[k])
    c1 = _one_crack(_strike(v("impact_5")), _strike(A.load(G_CRACK3)), seed + 4, 0.85)
    c2 = _one_crack(_strike(v("impact_1")), _strike(A.load(G_CRACK1)), seed + 5, 1.0)
    y = np.zeros(int((gap + 0.3) * SR))
    y[:len(c1)] += c1
    i = int(gap * SR); y[i:i + len(c2)] += c2
    return y / float(np.abs(y).max())


def tick_filter(x, below=9.0):
    """acknowledgement ticks: high-pass 220 Hz (the originals are bass-heavy), then a tanh soft clip `below` dB under the
    peak so the click is loud but not peaky (else the master limiter crushes it)"""
    y = A.fft_filter(x, 220, None, 2)
    thr = float(np.abs(y).max()) * A.undb(-below)
    return thr * np.tanh(y / thr)


def syn_hitmarker(seed):      # P44 UI hit tick (owned): a 2 ms noise click + a 2.4 kHz ping (30 ms decay) + a faint 4.8 kHz overtone
    n = int(0.07 * SR); t = np.arange(n) / SR
    click = A.fft_filter(A.noise(n, seed), 1800, 9000, 2) * np.exp(-t / 0.002)
    ping = (np.sin(2 * np.pi * 2400 * t) + 0.25 * np.sin(2 * np.pi * 4800 * t + 0.7)) * np.exp(-t / 0.03)
    return _pk(0.6 * click / (np.abs(click).max() + 1e-9) + ping)


def syn_zap(seed):            # P44 plasma "pew" (owned): a 2.6 -> 0.38 kHz falling chirp with a bitey square edge + a 2-7 kHz crackle,
    g = np.random.default_rng(seed)                  # 1 ms attack, ~60 ms decay. It carries the shot on small speakers (the
    n = int(0.17 * SR); t = np.arange(n) / SR        # generated shots are 73-97 % below 150 Hz)
    f0, f1 = 2600 + g.uniform(-300, 300), 380 + g.uniform(-60, 60)
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.35 * np.sin(2 * ph + 0.3) + 0.25 * np.tanh(4 * np.sin(ph))
    crackle = A.fft_filter(A.noise(n, seed), 2000, 7000, 2) * np.exp(-t / 0.02)
    y = (tone + 0.5 * crackle / (np.abs(crackle).max() + 1e-9)) * np.minimum(t / 0.001, 1) * np.exp(-t / 0.06)
    return _pk(y)


def syn_lock_tone(seed):      # P44 missile lock (owned): the solid lock tone, 1.25 kHz with odd harmonics (a soft square), 0.7 s
    n = int(0.7 * SR); t = np.arange(n) / SR
    y = sum(np.sin(2 * np.pi * 1250 * k * t) / k ** 1.6 for k in (1, 3, 5, 7))
    return _pk(A.fades(y, 0.005, 0.03))


# ------------------------------------------------------------------ the cue recipes (film timing; see module docstring)
WIN_ENV = lambda: [(-2 * F, 0), (14 * F, 0), (22 * F, -24)]          # the original's own tail rings past the window (wenv5)
LONG_ENV = lambda: [(-2 * F, 0), (18 * F, 0), (30 * F, -24)]         # layered fold body: rings a little longer
LOCK_ENV = lambda k: [(k * F, 0), ((k + 8) * F, -24)]               # wenv5 seen from the lock (lock at window+12 or +10)


def footstep_layers(kind):
    """kind: hard (asphalt / concrete / roof: the film's street step), soft (grass, dirt), snow, water. Every layer original or
    synthesised: the original step (4 rotating), its own weight (the same step at 0.8 speed, low-passed), the run's servo
    whine (+3 frames) and a debris rattle from the landing take (+3 frames)."""
    ov = [dict(src=s) for s in STEPS_O]
    sv = [dict(trim=t) for t in SV_SL]
    seeds = lambda base: [dict(seed=base + i * 17) for i in range(4)]
    weight = lambda f_hi: L(STEPS_O[0], 0, 0, 0.5, -10, fi=0.003, fo=0.2, rate=0.8, var=ov, filt=lp(f_hi),
                            match="footstep_hard/step sub (crackle at 0.8)", match_db=1.0, tag="step weight (original step at 0.8, low-passed)")
    if kind == "hard":
        body = [L(STEPS_O[0], 0, 0, 0.45, -6, fi=0.003, fo=0.12, var=ov, tag="step (original, 4 rotating)"),
                weight(320),
                L(IM3, 0, 0.30, 0.45, -22, fi=0.01, fo=0.2, align=None, filt=hp(500), match="footstep_hard/ground rattle",
                  tag="ground rattle (original landing debris)")]
    elif kind == "soft":
        body = [L(STEPS_O[0], 0, 0, 0.45, -7, fi=0.003, fo=0.12, var=ov, filt=lp(1600), tag="step (original, low-passed 1.6 kHz)"),
                weight(260),
                L("syn:dirt", 0, 0, None, -15, fi=0.002, fo=0.08, var=seeds(101), tag="soil crunch (synthesised)")]
    elif kind == "snow":
        body = [L(STEPS_O[0], 0, 0, 0.45, -9, fi=0.003, fo=0.12, var=ov, filt=lp(1100), tag="step (original, low-passed 1.1 kHz)"),
                weight(220),
                L("syn:snow", 0, 0, None, -13, fi=0.002, fo=0.1, var=seeds(201), tag="snow crunch (synthesised)")]
    else:
        body = [L(STEPS_O[0], 0, 0, 0.45, -11, fi=0.003, fo=0.12, var=ov, filt=lp(700), tag="step (original, low-passed 700 Hz)"),
                L("syn:water_step", 0, 0, None, -9, fi=0.002, fo=0.15, var=seeds(301), tag="wading splash (synthesised)")]
    foley = [L(SVR, 3 * F, SV_SL[0], 0.17, -20, fi=0.01, fo=0.06, align=None, var=sv, filt=SERVO,
               match="footstep_hard/body servo (+3 frames)", match_db=2.0, tag="body servo (original run whine, +3 frames)"),
             L(IM2, 3 * F, 0.55, 0.3, -24, fi=0.01, fo=0.12, align=None, filt=hp(900),
               match="footstep_hard/armour rattle (+3 frames)", tag="armour rattle (original debris, +3 frames)")]
    return body + foley


def roll_gate_env():
    """the film's roll scrape gate: open within 1.5 frames of a contact, -12 dB by 3 frames, -4 dB ramp over the roll.
    Contacts of master events.json relative to the touchdown (f471): 8-23 and 28-36 frames; roll 6-36 frames."""
    cf = list(range(8, 24)) + list(range(28, 37))
    pts = []
    for k2 in range(0, 2 * 42):
        k = k2 / 2.0
        g = float(np.interp(min(abs(k - c) for c in cf), [0, 1.5, 3.0], [0, 0, -12])) + float(np.interp(k, [6, 36], [0, -4]))
        pts.append((k * F, g))
    return pts


LANDING_STACK = [L(IM1, 0, 0, 1.4, -2, fi=0.003, fo=0.4, tag="landing impact (original impact_1)", rel=0.0),
                 L(IM3, 0, 0, 1.2, -10, fi=0.003, fo=0.4, tag="landing debris (original impact_3)", rel=-6.0),
                 L(IM2, 0, 0, 1.4, -9, fo=0.5, rate=0.8, filt=lp(160), env=[(0, 0), (6 * F, -6), (19 * F, -14)],
                   tag="sub crunch (original impact_2 at 0.8, low-passed)", rel=-5.0),
                 L(IM1, 0, 0, 1.0, -4, fo=0.45, rate=0.7, filt=lp(110), tag="sub drop (original impact_1 at 0.7, low-passed)", rel=-3.0),
                 L(IM2, 0, 0, 1.4, -8, fo=0.5, filt=hp(700), env=[(0, 0), (5 * F, -5), (20 * F, -12)], tag="debris (original impact_2, high-passed)", rel=-9.0),
                 L(P2, 9 * F, 0.35, 0.9, -14, fo=0.3, align=None, tag="debris settle (original push-off debris tail, +9 frames)", rel=-15.0)]
HEAVY_EXTRA = [L(IM2, 0, 0, 1.56, -8, fi=0.003, fo=0.5, tag="heavy impact + long debris (original impact_2)", rel=-2.0),
               L(IM3, 0, 0, 1.2, -7, fo=0.6, rate=0.6, filt=lp(90), tag="deeper sub (original impact_3 at 0.6)", rel=-4.0),
               L(IM2, 14 * F, 0.5, 1.0, -13, fo=0.5, align=None, tag="long debris settle (original impact_2 tail, +14 frames)", rel=-12.0)]

ROLL_REPEAT_DB = -1.0         # P41: a repeated roll's tumble vs the first roll's (dB); tuned by roll_chain_check
ROLL_REPEAT_SCRAPE_DB = 0.0  # its scrape vs the first roll's scrape
BOOM_NWAVE_REL_LU = -7.0     # P41: the sub N-waves vs the cracks inside the glued boom stack (momentary max, LU)
BOOM_GLUE_DB = 12.0          # the stack is tanh soft-clipped this far under its peak (P40's separate layers summed to +2.9 dBFS)
BOOM_CRACK_DRIVE = 3.0       # tanh drive of each crack (density: more energy per peak)
BOOM_CRACK_LUFS = -12.0      # the glued crack stack's momentary max at gain (tuned on the demo: each crack's 250 Hz-4 kHz energy
                             # >= +10 dB over the afterburner bed before the boom; demo_report.json boom_check)

CUES = {
    # ---- robot on foot
    "footstep_hard": footstep_layers("hard"),
    "footstep_soft": footstep_layers("soft"),
    "footstep_snow": footstep_layers("snow"),
    "footstep_water": footstep_layers("water"),
    "pushoff_ground": [L(P1, -2 * F, 0, 0.9, -8, fi=0.003, fo=0.3, tag="push-off street (original pushoff_1)"),
                       L(L5, -2 * F, 0, 0.5, -16, fo=0.2, filt=METAL, match="pushoff_ground/push stinger", tag="metal snap (original lock_5, high-passed)"),
                       L(WIND4, 4 * F, 0, 0.65, -13, fi=0.03, fo=0.3, align="rise", match="pushoff_ground/push-off whoosh (+4 frames)",
                         tag="push-off whoosh (original dive whoosh, +4 frames)")],
    "pushoff_roof": [L(P2, -2 * F, 0, 0.9, -6, fi=0.003, fo=0.3, tag="push-off roof (original pushoff_2)"),
                     L(L5, -2 * F, 0, 0.5, -16, fo=0.2, filt=METAL, match="pushoff_roof/push stinger", tag="metal snap (original lock_5, high-passed)"),
                     L(WIND4, 4 * F, 0, 0.65, -13, fi=0.03, fo=0.3, align="rise", match="pushoff_roof/push-off whoosh (+4 frames)",
                       tag="push-off whoosh (original dive whoosh, +4 frames)")],
    "jump": [L(P3, 0, 0, 0.86, -9, fi=0.003, fo=0.3, tag="jump thrust (original pushoff_3)"),
             L(L3, 0, 0, 0.33, -17, fo=0.15, filt=METAL, match="jump/stinger", tag="metal snap (original lock_3, high-passed)"),
             L(WIND4, 4 * F, 0, 0.65, -17, fi=0.03, fo=0.3, align="rise", match="jump/whoosh (+4 frames)", tag="whoosh (original dive whoosh, +4 frames)")],
    # ---- robot -> jet (the "Transformers" cues: 2-3 original cuts each, made full and clear)
    "ack_fold": [L(L5, 0, 0, 0.16, +6, fi=0.002, fo=0.06, filt=tick_filter, tag="servo tick (original lock_5 first hit, high-passed)"),
                 L(SVR, 0.01, 0.10, 0.26, -16, fo=0.08, align=None, rate=(1.0, 1.2), filt=SERVO, match="ack_fold/servo whir up",
                   tag="servo whir up (original run whine)")],
    "fold_ground": [L(T2, -F, 0, 1.192, +1, fi=0.004, fo=0.25, env=WIN_ENV(), filt=CLEAR, match="fold_ground/fold while running (original transform_2)",
                      match_db=2.0, tag="fold while running (original transform_2, clarity)"),
                    L(T6, -F, 0, 1.16, -6, fi=0.004, fo=0.3, env=LONG_ENV(), filt=CLEAR, match="fold_ground/fold while running (original transform_2)",
                      match_db=-4.0, tag="fold body that builds (original transform_6, the street fold)"),
                    L(T4, F, 0, 0.65, -8, fi=0.003, fo=0.2, filt=CLEAR_DETAIL, match="fold_ground/fold while running (original transform_2)",
                      match_db=-5.0, tag="ka-chunk-chunk detail (original transform_4, high-passed, +1 frame)")],
    "fold_air": [L(T5, -F, 0, 1.192, +4, fi=0.004, fo=0.25, env=WIN_ENV(), filt=CLEAR, match="fold_air/fold in the air (original transform_5)",
                   match_db=2.0, tag="fold in the air (original transform_5, clarity)"),
                 L(T3, -F, 0, 0.99, -6, fi=0.004, fo=0.3, env=LONG_ENV(), filt=CLEAR, match="fold_air/fold in the air (original transform_5)",
                   match_db=-4.0, tag="heavy fold body (original transform_3)"),
                 L(T4, F, 0, 0.65, -8, fi=0.003, fo=0.2, filt=CLEAR_DETAIL, match="fold_air/fold in the air (original transform_5)",
                   match_db=-5.0, tag="ka-chunk-chunk detail (original transform_4, high-passed, +1 frame)")],
    "lock_ground": [L(L3, 0, 0, 0.7, -4, fo=0.25, env=LOCK_ENV(4), filt=CLEAR_LOCK, match="lock_ground/parts lock (original lock_3)",
                      match_db=2.0, tag="parts lock (original lock_3, clarity)"),
                    L(L5, 0, 0, 0.5, -17, fo=0.25, env=LOCK_ENV(4), filt=METAL, match="lock_ground/stinger (metal on top)",
                      tag="metal ring (original lock_5, high-passed)")],
    "lock_air": [L(L1, 0, 0, 0.7, -4, fo=0.25, env=LOCK_ENV(2), filt=CLEAR_LOCK, match="lock_air/parts lock (original lock_1)",
                   match_db=2.0, tag="parts lock (original lock_1, clarity)"),
                 L(L5, 0, 0, 0.5, -17, fo=0.25, env=LOCK_ENV(2), filt=METAL, match="lock_air/stinger (metal on top)",
                   tag="metal ring (original lock_5, high-passed)")],
    "ignite_air": [L(I1, 0, 0, 2.4, -6.5, fi=0.004, fo=0.6, tag="ignition (original ignition_1)"),
                   L(I1, 0, 0, 0.8, -7.5, fo=0.5, rate=0.8, filt=lp(120), match="ignite_air/sub boom", tag="sub boom (original ignition_1 at 0.8, low-passed)"),
                   L(CL2, 0.25, 0, 2.6, -9, fi=0.15, fo=0.8, align=None, match="ignite_air/roar under", tag="roar under (original climb-away, +0.25 s)"),
                   L(G_CRUISE, 0, 6.0, 2.5, -7, fi=0.25, fo=0.8, align=None, match="ignite_air/turbine", tag="turbine (generated cruise loop)"),
                   L(G_WHINE, -8 * F, 2.0, 0.6, -11, fi=0.06, fo=0.15, rate=(0.7, 1.0), align=None, filt=hp(500),
                     match="ignite_air/spool-up whistle (8 frames early)", tag="spool-up whistle (generated idle whine, 8 frames early)")],
    "ignite_ground": [L(I4, 0, 0, 2.4, -6.5, fi=0.004, fo=0.6, tag="ignition (original ignition_4)"),
                      L(I4, 0, 0, 0.8, -7.5, fo=0.5, rate=0.8, filt=lp(120), match="ignite_ground/sub boom", tag="sub boom (original ignition_4 at 0.8, low-passed)"),
                      L(CL1, 0.25, 0, 2.6, -9, fi=0.15, fo=0.8, align=None, match="ignite_ground/roar under", tag="roar under (original climb-away, +0.25 s)"),
                      L(G_CRUISE, 0, 6.0, 2.5, -7, fi=0.25, fo=0.8, align=None, match="ignite_ground/turbine", tag="turbine (generated cruise loop)"),
                      L(G_WHINE, -8 * F, 2.0, 0.6, -11, fi=0.06, fo=0.15, rate=(0.7, 1.0), align=None, filt=hp(500),
                        match="ignite_ground/spool-up whistle (8 frames early)", tag="spool-up whistle (generated idle whine, 8 frames early)")],
    # ---- jet -> robot
    "ack_unfold": [L(L2, 0, 0, 0.18, +9, fi=0.002, fo=0.07, filt=tick_filter, tag="hydraulic tick (original lock_2 first hit, high-passed)"),
                   L(SVD, 0.01, 0.2, 0.26, -16, fo=0.08, align=None, rate=(1.1, 0.9), filt=SERVO, match="ack_unfold/servo whir down",
                     tag="servo whir down (original dive whine)")],
    "airbrake": [L(G_CRUISE, 0, 9.0, 1.0, -12, fi=0.05, fo=0.5, rate=(1.0, 0.75), align=None, match="airbrake/engine spool-down to idle",
                   tag="engine spool-down to idle (generated cruise loop)"),
                 L(WIND4, 4 * F, 0, 0.65, -16, fo=0.3, align="rise", match="airbrake/air on the flaps (+4 frames)", tag="air on the flaps (original dive whoosh, +4 frames)"),
                 L(WIND2, 0, 0, 1.6, -10, fi=0.2, fo=0.6, align=None, match="airbrake/air-brake roar (gusts)", tag="air-brake roar (original wind_2)"),
                 L(WIND1, 0.05, 0, 1.4, -2, fi=0.02, fo=0.5, align=None, tag="air rush (original wind_1)")],
    "unfold": [L(T1, -F, 0, 1.192, +1, fi=0.004, fo=0.25, env=WIN_ENV(), filt=CLEAR, match="unfold/unfold (original transform_1)", match_db=2.0,
                 tag="unfold (original transform_1, clarity)"),
               L(T7, -F, 0, 1.08, -6, fi=0.004, fo=0.3, env=LONG_ENV(), filt=CLEAR, match="unfold/unfold (original transform_1)", match_db=-4.0,
                 tag="whoosh-clank body (original transform_7)"),
               L(T3, F, 0, 0.99, -9, fi=0.003, fo=0.3, env=LONG_ENV(), filt=CLEAR_DETAIL, match="unfold/unfold (original transform_1)", match_db=-6.0,
                 tag="mechanical plateau (original transform_3, high-passed, +1 frame)"),
               L(L5, 13 * F, 0.38, 0.2, -12, fo=0.08, align=None, filt=CLEAR_LOCK, match="unfold/tuck servo (+13 frames)", match_db=3.0,
                 tag="tuck clank (original lock_5 second hit, +13 frames)")],
    "unfold_lock": [L(L4, 0, 0, 0.7, -4, fo=0.25, env=LOCK_ENV(2), filt=CLEAR_LOCK, match="unfold_lock/settle lock (original lock_4)", match_db=2.0,
                      tag="settle lock (original lock_4, clarity)"),
                    L(L2, 0, 0, 0.6, -17, fo=0.25, env=LOCK_ENV(2), filt=METAL, match="unfold_lock/stinger (metal on top)",
                      tag="metal ring (original lock_2, high-passed)"),
                    L(SVR, 0, 0.30, 0.3, -18, fo=0.12, align=None, filt=SERVO, match="unfold_lock/reach servo", tag="reach servo (original run whine)")],
    "engine_cut": [L(G_CRUISE, -F, 9.0, 0.6, -10, fi=0.02, fo=0.35, rate=(1.0, 0.6), align=None, match="engine_cut/engine spool-down (1.0 -> 0.6)",
                     tag="engine spool-down (generated cruise loop, 1.0 -> 0.6)")],
    # ---- landings
    "landing": [L("mix:landing", tag="landing stack, glued (impact_1 + impact_3 + impact_2 sub/debris + push-off settle, all original)")],
    "landing_heavy": [L("mix:landing_heavy", tag="heavy stack, glued (landing stack + impact_2, deeper sub, long settle, all original)")],
    "landing_light": [L(S2, 0, 0, 0.75, -5, fi=0.003, fo=0.2, tag="heavy plant (original step_2)"),
                      L(IM5, 0, 0, 0.71, -12, fi=0.003, fo=0.3, tag="light impact (original impact_5)"),
                      L(IM5, 0, 0, 0.6, -12, fo=0.25, rate=0.8, filt=lp(140), match="landing_light/sub (crackle at 0.8)", tag="sub (original impact_5 at 0.8, low-passed)")],
    "splash": [L("syn:splash", 0, 0, None, -4, fi=0.002, fo=0.5, var=[dict(seed=401)], tag="water splash (synthesised)"),
               L(IM1, 0, 0, 1.0, -6, fi=0.003, fo=0.4, filt=lp(450), tag="impact under water (original impact_1, low-passed)"),
               L(WIND4, 2 * F, 0, 0.65, -16, fi=0.03, fo=0.3, align="rise", match="splash/spray whoosh", tag="spray whoosh (original dive whoosh)")],
    "roll": [L(R1, 6 * F, 0, 1.7, -4, fi=0.004, fo=0.35, var=[dict(src=R1), dict(src=R3, db=-4.5), dict(src=R4, db=-1.0), dict(src=R2, db=-4.0)],
               tag="roll tumble (original roll_1 / roll_3 / roll_4 / roll_2, one per roll of a chain)"),
             L(SLIDE, 6 * F, 0, 0.9, -12, fo=0.3, align=None, env=roll_gate_env(), match="roll/roll scrape (gated to contacts)", match_db=2.0,
               tag="roll scrape (original landing slide, gated to contacts)"),
             L(R3, 7 * F, 0.25, 0.65, -10, fo=0.3, align=None, filt=hp(800), env=roll_gate_env(), match="roll/roll drag (gated to contacts)",
               match_db=-2.0, tag="spark drag (original roll_3 sparks, gated to contacts)"),
             L(IM5, 14 * F, 0, 0.7, -10, fo=0.3, align="peak", filt=lp(260), match="roll/shoulder hit (peak on contact)", tag="shoulder hit (original impact_5, low-passed, peak on contact)"),
             L(IM3, 14 * F, 0.25, 0.8, -15, fo=0.3, align=None, filt=hp(500), match="roll/shoulder debris", tag="shoulder debris (original impact_3 tail)"),
             L(S3, 8 * F, 0, 0.36, -14, fo=0.15, match="roll/hand down", tag="hand down (original step_3)"),
             L(SLIDE, 8 * F, 0.45, 0.3, -11, fo=0.12, align=None, filt=hp(600), match="roll/hand scrape", tag="hand scrape (original landing slide)")],
    # P41: each REPEATED roll of a roll chain (every ~0.28 s while the speed is high) plays this lighter subset instead of the
    # whole roll cue: a short tumble (4 original variants, rotating) + a short scrape on the hand-plant contact. Same anchor
    # and first delay as `roll` (so RepeatRollT0 = RollChainLoopStart - 0.245 still lands the tumble on the jump).
    "roll_repeat": [L(R1, 6 * F, 0, 0.36, -4 + ROLL_REPEAT_DB, fi=0.004, fo=0.14,
                      var=[dict(src=R1), dict(src=R3, db=-4.5 + ROLL_REPEAT_DB), dict(src=R4, db=-1.0 + ROLL_REPEAT_DB),
                           dict(src=R2, db=-4.0 + ROLL_REPEAT_DB)],
                      tag="roll tumble, short (first 0.36 s of original roll_1 / roll_3 / roll_4 / roll_2, one per repeat)"),
                    L(SLIDE, 6 * F + 0.117, 0.10, 0.30, -12, fi=0.01, fo=0.15, align=None, filt=hp(300),
                      match="roll/roll scrape (gated to contacts)", match_db=2.0 + ROLL_REPEAT_SCRAPE_DB,
                      tag="roll scrape, short (original landing slide, on the hand-plant contact)")],
    "roll_contact": [L(R4, 0, 0.0, 0.25, -16, fo=0.1, filt=hp(300),
                       var=[dict(trim=0.03), dict(trim=0.25), dict(trim=0.77), dict(trim=1.17)],
                       match="roll_contact/roll contact (stinger slices)", match_db=5.0, tag="roll contact (original roll_4 rattle hits)")],
    "skid_scrape": [L(SLIDE, 0, 0, 0.9, -11, fi=0.02, fo=0.3, align=None, match="skid_scrape/metal drag", tag="metal drag (original landing slide)"),
                    L(R3, 0, 0.25, 0.65, -16, fi=0.02, fo=0.3, align=None, filt=hp(800), match="skid_scrape/scrape", tag="spark scrape (original roll_3 sparks)")],
    "getup": [L(S2, 0, 0, 0.75, -9, fi=0.003, fo=0.2, tag="get-up plant (original step_2)"),
              L(SVR, -F, 0.0, 0.6, -14, fo=0.2, align=None, filt=SERVO, match="getup/get-up servo (1 frame early)", tag="get-up servo (original run whine, 1 frame early)"),
              L(S2, 0, 0, 0.6, -13, fo=0.3, rate=0.8, filt=lp(160), match="getup/plant sub", tag="plant sub (original step_2 at 0.8, low-passed)")],
    "wall_hit": [L(IM5, 0, 0, 0.71, -6, fi=0.003, fo=0.3, tag="hit (original impact_5)"),
                 L(L2, 0, 0, 0.6, -12, fo=0.3, filt=METAL, match="wall_hit/metal stinger", tag="metal clang (original lock_2, high-passed)"),
                 L(IM2, 0, 0.1, 0.8, -12, fo=0.3, align=None, filt=hp(500), env=[(0, 0), (5 * F, -5), (18 * F, -14)], match="wall_hit/debris",
                   tag="debris (original impact_2)"),
                 L(IM3, 0, 0, 0.6, -12, fo=0.25, rate=0.8, filt=lp(140), match="wall_hit/sub", tag="sub (original impact_3 at 0.8, low-passed)")],
    # ---- jet
    "flyby": [L(JP1, 0, 0, 1.4, -4, fi=0.02, fo=0.8, align="peak", tag="departure swell (original jetpass_1), peak on closest approach"),
              L(G_FLYBY, 0, 0, 5.0, -6, fi=0.05, fo=0.6, align="peak", match="flyby/turbine flyover, peak on closest approach",
                tag="close pass-by with doppler (generated), peak on closest approach"),
              L(WIND4, -F, 0, 0.65, -9, fi=0.03, fo=0.3, align="rise", match="flyby/flyby whoosh", tag="flyby whoosh (original dive whoosh)")],
    # ---- P40: afterburner stage + sonic boom
    "afterburner_ignite": [L(I5, 0, 0, 1.9, -5, fi=0.004, fo=0.5, filt=lambda x: A.clarity(x, 3.0, 2.0, -2.0, 4.0), match=-17.5,
                             tag="afterburner light-off (original ignition_5)"),
                           L(G_IGN, 0, 0.05, 3.4, -6, fi=0.01, fo=0.6, align=None, match=-19.0, tag="afterburner bloom into the roar (generated)"),
                           L(I5, 0, 0, 0.8, -7, fo=0.4, rate=0.8, filt=lp(110), match=-24.0, tag="sub kick (original ignition_5 at 0.8, low-passed)")],
    "sonic_boom": [L("mix:boom_crack", cap_db=0.0,
                     tag="double crack, glued: sharp 250 Hz-6 kHz cracks (original impact_5 / impact_1 strikes + generated strikes + "
                         "snap) over the synthesised double N-wave, 0.38 s apart"),
                   L(G_BOOM, 0.012, 0, 4.0, -6, fi=0.002, fo=1.2, match=-19.0, tag="boom body + rolling echo (generated)"),
                   L(G_BOOM, 0.392, 0.10, 3.0, -8, fi=0.01, fo=1.2, align=None, filt=lp(250), match=-22.0,
                     tag="second-boom rumble (generated, low-passed, on the 2nd crack)")],
}
MIXES = {"boom_crack": dict(layers=[L("cmp:crack", 0, 0, None, 0, fi=0.0005, fo=0.05, tag="sharp double crack (P41)", rel=0.0),
                                    L("syn:boom", 0, 0, None, 0, fi=0.0005, fo=0.2, tag="double N-wave (P40)", rel=BOOM_NWAVE_REL_LU)],
                            glue=(BOOM_GLUE_DB, 0.0), fall=[(0.0, 0.0), (1.0, 0.0)], match=BOOM_CRACK_LUFS),
         "landing": dict(layers=LANDING_STACK, glue=(12.0, 7.5), fall=[(1 * F, 0), (6 * F, -9)], match="landing/landing stack, glued (impact_1 + impact_3 originals, crackle, sub drop, junkyard, settle)"),
         "landing_heavy": dict(layers=LANDING_STACK + HEAVY_EXTRA, glue=(12.0, 7.5), fall=[(2 * F, 0), (10 * F, -7)],
                               match="landing_heavy/heavy stack, glued (landing stack + impact_2 original, deeper sub, long settle)")}
CMP = {"crack": cmp_crack}
import p48_guns                                             # P48 gun sounds (generated takes + owned synthesis)
SYN = {"dirt": syn_dirt, "snow": syn_snow, "water_step": syn_water_step, "splash": syn_splash, "boom": syn_boom,
       "hitmarker": syn_hitmarker, "lock_tone": syn_lock_tone, "zap": syn_zap}
SYN.update(p48_guns.SYN)                                   # p48_shot, p48_shot_echo, p48_metal, p48_concrete, p48_cannon_hit, p48_guns_tail
ANCHORS = {"roll": "each shoulder roll: the touchdown on the roll branch, and again at the start of every repeated roll of a roll chain "
                   "(layers are offset to the film's roll start +6 f, hand +8 f, shoulder +14 f; the tumble rotates 4 original variants)",
           "roll_repeat": "each REPEATED roll of a roll chain (the clip's jump back to RollChainLoopStart), instead of `roll`; "
                          "same anchor and first-layer delay as `roll` (rules.roll_chain)",
           "landing": "touchdown", "landing_heavy": "touchdown", "landing_light": "touchdown", "splash": "touchdown in water",
           "unfold_lock": "the reach event", "engine_cut": "the unfold start (A_UnfoldFall t=0)",
           "airbrake": "brake phase start (P40: no brake phase; kept for a hard brake / LT)", "ack_fold": "the press", "ack_unfold": "the press",
           "flyby": "the predicted closest approach to the camera", "jump": "take-off of a plain jump",
           "skid_scrape": "start of a scrape (wall slide, stagger); never a landing skid [P10]",
           "wall_hit": "a hit taking > 30 % of speed (stagger) or a hard wall contact",
           "afterburner_ignite": "the afterburner stage engages (boost held; P40 throttle stage 2)",
           "sonic_boom": "the speed crosses 343 m/s upward (re-arm below 330 m/s)"}


# ------------------------------------------------------------------ P44: crash, combat, enemies (SPEC_V3_P44 11.3)
# Originals first (JC's videos), generated (ElevenLabs, Tools/audio/gen_p44.py) where the videos have nothing (glass, plasma,
# guns, explosions), owned synthesis for the UI ticks and the lock tone. Levels: momentary max at gain on the SFX bus; the
# landing moment (touchdown + first roll, roll_chain_check landing_M_max -10.9..-12.2) stays the loudest player moment
# (p44_check in build_report.json); the crash's back landing sits between `landing` and that moment.
CRASH_IMPACT_STACK = [
    L(IM4, 0, 0, 1.49, 0, fi=0.003, fo=0.4, tag="crash impact + skid (original impact_4)", rel=0.0),
    L(G_GLASS_B, 0, 0, 1.6, 0, fi=0.002, fo=0.5, filt=lp(400), tag="facade body (generated, low-passed)", rel=-4.0),
    L(G_GLASS_A, 0.03, 0.72, 2.2, 0, fi=0.003, fo=0.6, filt=hp(700), tag="glass + facade crunch, shards raining (generated)", rel=-3.0),
    L(IM5, 0, 0, 0.71, 0, fi=0.003, fo=0.3, tag="wall hit (original impact_5, the wall_hit layer)", rel=-4.0),
    L(L2, 0, 0, 0.6, 0, fo=0.3, filt=METAL, tag="metal clang (original lock_2, the wall_hit layer)", rel=-9.0),
    L(IM2, 0, 0, 1.56, 0, fo=0.5, filt=hp(500), env=[(0, 0), (6 * F, -4), (24 * F, -12)], tag="debris (original impact_2)", rel=-8.0),
    L(IM1, 0, 0, 1.0, 0, fo=0.45, rate=0.7, filt=lp(110), tag="sub drop (original impact_1 at 0.7, low-passed)", rel=-4.0)]
CRASH_LAND_STACK = [
    L("mix:landing_heavy", 0, 0, None, 0, fi=0.002, fo=0.5, tag="the heavy landing stack (all original)", rel=0.0),
    L(IM1, 0, 0, 1.4, 0, fi=0.003, fo=0.4, rate=0.85, filt=lp(900), tag="back slam body (original impact_1 at 0.85)", rel=-3.0),
    L(IM3, 0.02, 0.1, 1.1, 0, fo=0.4, align=None, filt=hp(600), tag="debris (original impact_3)", rel=-8.0),
    L(G_SCRAPE, 0.04, 0, 0.9, 0, fi=0.01, fo=0.3, env=[(0, 0), (0.35, -2), (0.7, -18)],
      tag="back slide scrape (generated body scrape, gone within ~0.35 s)", rel=-4.0)]
EXPLOSION_STACK = [
    L(G_EXPL_B, 0, 0, 4.7, 0, fi=0.002, fo=1.2, tag="blast + fireball (generated)", rel=0.0),
    L(G_EXPL_A, 0, 0, 5.0, 0, fi=0.002, fo=1.5, filt=hp(120), tag="fireball roar, debris rain, echo (generated)", rel=-2.0),
    L(I2, 0.05, 0, 2.6, 0, fo=0.8, rate=0.8, tag="ignition roar layer (original ignition_2 at 0.8)", rel=-6.0),
    L(IM2, 0.1, 0, 1.56, 0, fo=0.6, filt=hp(700), tag="metal debris (original impact_2, high-passed)", rel=-7.0),
    L(IM3, 0.6, 0.2, 1.0, 0, fo=0.5, align=None, filt=hp(900), tag="debris rain (original impact_3 tail, +0.6 s)", rel=-12.0)]
MISSILE_HIT_STACK = [
    L(G_EXPL_A, 0, 0, 2.0, 0, fi=0.002, fo=0.8, tag="missile blast (generated explosion, first 2 s)", rel=0.0),
    L(IM1, 0, 0, 1.0, 0, fi=0.003, fo=0.4, tag="hit on armour (original impact_1)", rel=-3.0),
    L(IM2, 0.05, 0, 1.2, 0, fo=0.5, filt=hp(700), tag="debris (original impact_2, high-passed)", rel=-8.0)]
MIXES.update({
    "crash_impact": dict(layers=CRASH_IMPACT_STACK, glue=(10.0, 6.0), fall=[(0.1, 0), (1.5, -5)], match=-15.8),
    "crash_land": dict(layers=CRASH_LAND_STACK, glue=(12.0, 7.5), fall=[(2 * F, 0), (12 * F, -6)], match=-12.8),
    "explosion_big": dict(layers=EXPLOSION_STACK, glue=(10.0, 5.0), fall=[(0.3, 0), (4.5, -4)], match=-11.0),
    "missile_hit": dict(layers=MISSILE_HIT_STACK, glue=(10.0, 5.0), fall=[(0.2, 0), (2.0, -4)], match=-14.0)})

P44_CUES = {
    # ---- J9 crash: impact -> emergency unfold -> face-up fall (loop crash_fall) -> back landing -> get-up
    "crash_impact": [L("mix:crash_impact", tag="crash stack, glued (impact_4 + impact_5/lock_2 wall hit + impact_2 debris + impact_1 sub, "
                                              "all original; generated glass/facade crunch)")],
    "crash_unfold": [L(T7, -F, 0, 1.08, +1, fi=0.004, fo=0.25, rate=1.15, env=WIN_ENV(), filt=CLEAR, match=-18.3,
                       tag="emergency unfold (original transform_7 at 1.15, clarity)"),
                     L(SVD, 0.0, 0.2, 0.3, -16, fo=0.08, align=None, rate=(1.3, 1.0), filt=SERVO, match=-29.3,
                       tag="servo whir, rushed (original dive whine)"),
                     L(L4, 0.19, 0, 0.6, -4, fo=0.25, filt=CLEAR_LOCK, match=-20.8,
                       tag="hurried lock (original lock_4, faster placement: robot solo +0.19 s)")],
    "crash_land": [L("mix:crash_land", tag="back landing stack, glued (the heavy landing stack + impact_1 body + impact_3 debris, "
                                          "all original; generated body scrape)")],
    "getup_back": [L(SVR, 0.0, 0.0, 0.6, -14, fo=0.2, align=None, rate=(0.9, 1.05), filt=SERVO, match=-28.0,
                     tag="roll-over servo (original run whine)"),
                   L(R4, 0.15, 0.25, 0.3, -16, fo=0.1, align=None, filt=hp(300), match=-29.0, tag="armour rattle on the roll (original roll_4)"),
                   L(S2, 0.55, 0, 0.75, -9, fi=0.003, fo=0.2, match=-22.0, tag="hand plant (original step_2, +0.55 s)"),
                   L(STEPS_O[0], 1.0, 0, 0.45, -9, fi=0.003, fo=0.12, filt=lp(1200), match=-24.0,
                     tag="knee plant (original step_1, low-passed, +1.0 s)"),
                   L(SVR, 1.15, 0.30, 0.6, -14, fo=0.2, align=None, rate=(1.0, 1.25), filt=SERVO, match=-27.0,
                     tag="stand-up servo (original run whine, rising, +1.15 s)"),
                   L(S2, 1.5, 0, 0.6, -13, fo=0.3, rate=0.8, filt=lp(160), match=-23.0, tag="weight on the feet (original step_2 at 0.8, low-passed, +1.5 s)"),
                   L(STEPS_O[1], 1.5, 0, 0.45, -9, fi=0.003, fo=0.12, match=-23.5, tag="foot plant (original step_3, +1.5 s)")],
    # ---- J8 roll R3 (forward tuck), a REPEAT cue like roll_repeat: same anchor and first delay (RepeatRollT0)
    "roll_tuck": [L(R2, 6 * F, 0, 0.34, -4, fi=0.004, fo=0.12, match=-26.0, tag="tuck tumble, back contact (original roll_2, first split)"),
                  L(R2, 6 * F + 0.17, 0.56, 0.30, -4, fo=0.12, align=None, match=-28.5,
                    tag="feet over (original roll_2, second split: its plants, +0.17 s)"),
                  L(R4, 6 * F + 0.06, 0.03, 0.25, -16, fo=0.1, align=None, filt=hp(300), match=-30.0, tag="armour rattle (original roll_4)")],
    # ---- J5 melee
    "punch_whoosh": [L(WIND2, -0.04, 0, 0.5, -10, fi=0.03, fo=0.12, align="peak", filt=hp(250), match=-25.0,
                       tag="swing air (original wind_2, short), peak 40 ms before the hit"),
                     L(G_PWHOOSH, -0.04, 0, 0.6, -6, fi=0.02, fo=0.15, align="peak", match=-24.0,
                       tag="servo whoosh (generated), peak 40 ms before the hit"),
                     L(SVR, -0.16, 0.1, 0.16, -16, fo=0.05, align=None, rate=(1.0, 1.3), filt=SERVO, match=-30.0,
                       tag="arm servo (original run whine, rising)")],
    "punch_hit": [L(G_PHIT_B, 0, 0, 0.9, -6, fi=0.002, fo=0.3, var=[{}, dict(src=G_PHIT_A), dict(rate=0.88)], var_match=True,
                    match=-20.5, tag="heavy metal punch (generated; variants jab / cross / hook)"),
                  L(IM5, 0, 0, 0.6, -10, fi=0.003, fo=0.25, filt=lp(2500), var=[{}, dict(rate=0.92), dict(rate=0.82)], var_match=True,
                    match=-22.0, tag="body impact (original impact_5)"),
                  L(L2, 0.005, 0, 0.5, -12, fo=0.25, filt=METAL, var=[{}, dict(rate=1.06), dict(rate=0.94)], var_match=True,
                    match=-24.5, tag="armour clank (original lock_2, high-passed)")],
    # ---- J5 arm blaster
    "blaster_deploy": [L(L3, 0, 0, 0.33, -17, fo=0.12, filt=CLEAR_LOCK, match=-24.5, tag="blaster snap (original lock_3)"),
                       L(SVR, -0.06, 0.2, 0.2, -16, fo=0.06, align=None, rate=(1.0, 1.35), filt=SERVO, match=-30.0,
                         tag="deploy servo (original run whine, rising)"),
                       L(L5, 0.08, 0.38, 0.2, -16, fo=0.08, align=None, filt=METAL, match=-30.0, tag="lock ring (original lock_5 second hit)")],
    "blaster_fire": [L("syn:p48_shot", 0, 0, None, -6, fi=0.0005, fo=0.02, var=[dict(seed=k) for k in range(6)], var_match=True,
                       match=-20.8, tag="P48 high-caliber shot: crack + blast + low body + action (generated blast, owned crack/body, 6 rotating)"),
                     L("syn:p48_shot_echo", 0.07, 0.07, None, -6, align=None, fi=0.002, fo=0.2, var=[dict(seed=k) for k in range(6)], var_match=True,
                       match=-28.5, tag="P48 outdoor slap-back + echo tail (owned outdoor IR on the shot, 6 rotating; rules.p48 echo_duck)")],
    "blaster_impact": [L("syn:p48_concrete", 0, 0, None, -6, fi=0.0005, fo=0.08, var=[dict(seed=k) for k in range(4)], var_match=True,
                         match=-23.0, tag="P48 heavy bullet on concrete / ground: crack + debris (generated hit, owned crack/thud/debris, 4 rotating)"),
                       L(IM3, 0.01, 0.25, 0.45, -18, fo=0.2, align=None, filt=hp(500), match=-30.0, tag="debris crumble (original impact_3 tail)")],
    "blaster_overheat": [L(L4, 0, 0, 0.4, -10, fo=0.15, filt=CLEAR_LOCK, match=-24.0, tag="lock-out clank (original lock_4)"),
                         L(G_VENT, 0.03, 0, 2.0, -6, fi=0.01, fo=0.5, match=-22.5, tag="steam vent hiss + cool-down ticks (generated)")],
    # ---- J6 jet guns (the firing itself is the loop `jet_guns`; enemies far away: `jet_guns_distant`)
    "jet_guns_tail": [L("syn:p48_guns_tail", 0, 0, None, -6, fi=0.0005, fo=0.4, match=-20.5,
                        tag="P48 last two 30 mm rounds + the burst's echo rolling away + barrel drive winding down (owned on generated rounds)")],
    "gun_impact": [L("syn:p48_cannon_hit", 0, 0, None, -6, fi=0.0005, fo=0.1, var=[dict(seed=k) for k in range(4)], var_match=True,
                     match=-24.0, tag="P48 two 30 mm rounds 0.05 s apart into concrete / ground (generated hits, owned thuds, 4 rotating)")],
    # ---- J6 phase 2 missiles
    "missile_launch": [L(I3, 0, 0, 1.9, -6, fi=0.004, fo=0.5, match=-19.0, tag="launch ignition (original ignition_3)"),
                       L(G_MISSILE, 0, 0, 2.48, -6, fi=0.002, fo=0.8, match=-17.5, tag="rocket motor whoosh away (generated)")],
    "missile_lock": [L("syn:lock_tone", 0, 0, None, -6, fi=0.005, fo=0.03, match=-27.0, tag="solid lock tone (synthesised)")],
    "missile_hit": [L("mix:missile_hit", tag="missile hit stack, glued (generated blast + impact_1 / impact_2 originals)")],
    # ---- J7 enemies
    "explosion_big": [L("mix:explosion_big", tag="explosion stack, glued (generated blast + fireball/debris rain, original ignition_2 "
                                                "roar + impact_2/impact_3 debris)")],
    "enemy_down": [L(G_EXPL_B, 0, 0, 1.8, -6, fi=0.002, fo=0.8, filt=lp(350), match=-24.0, tag="distant blast thump (generated explosion, low-passed)"),
                   L("syn:hitmarker", 0, 0, None, -6, fo=0.02, var=[dict(seed=7)], match=-26.0, tag="kill tick (synthesised)"),
                   L("syn:hitmarker", 0.09, 0, None, -6, fo=0.02, rate=0.8, var=[dict(seed=8)], match=-27.0,
                     tag="kill tick 2, lower (synthesised, +0.09 s)")],
    "hit_taken": [L(IM2, 0, 0, 0.3, -8, fi=0.002, fo=0.15, filt=lp(3000), var=[{}, dict(rate=0.9), dict(rate=1.1)], var_match=True,
                    match=-22.0, tag="armour hit (original impact_2, short)"),
                  L(L2, 0, 0, 0.35, -12, fo=0.15, filt=METAL, match=-26.0, tag="armour ring (original lock_2, high-passed)")],
    "hitmarker": [L("syn:hitmarker", 0, 0, None, -6, fo=0.02, var=[dict(seed=3)], match=-27.0, tag="hit tick (synthesised)")],
}
CUES.update(P44_CUES)
# P48 (JC: "... when it makes contact with the enemies ... it should sound like a bullet going and hitting metal")
P48_CUES = {
    "bullet_hit_metal": [L("syn:p48_metal", 0, 0, None, -6, fi=0.0005, fo=0.05, var=[dict(seed=k) for k in range(8)], var_match=True,
                           match=-22.5, play_peak_cap=-1.0, tag="P48 heavy round on thick armour: tang + inharmonic ring + low thud, odd variants ricochet "
                                             "(generated hits, owned plate ring/thud/whine, 8 rotating)")]}
CUES.update(P48_CUES)
ANCHORS.update({
    "crash_impact": "the jet's crash hit (mode 8 entered, phase 1 impact); 3D at the contact point",
    "crash_unfold": "the emergency unfold start (A_UnfoldFall at rate 1.8, ~0.06 s after the impact)",
    "crash_land": "the back touchdown (A_LandBack, land kind 7 Back); also the knockdown landing",
    "getup_back": "A_GetUpBack t=0 (layers at its roll-over 0, hand plant +0.55, knee +1.0, stand +1.15, feet +1.5 s; "
                  "rules.p44.getup_back_timing)",
    "roll_tuck": "a REPEATED roll of type R3 (forward tuck), instead of roll_repeat; same anchor and first-layer delay as roll_repeat",
    "punch_whoosh": "each punch's `hit` clip event (scheduled ahead: the swing peaks 40 ms before it); plays on whiffs too",
    "punch_hit": "the `hit` event when the punch connects; variant k = combo hit index 0 jab, 1 cross, 2 hook",
    "blaster_deploy": "the blaster deploys from the forearm (first aim/fire)",
    "blaster_fire": "each blaster shot (6/s; enemies 3/s); layer 1 the shot, layer 2 its echo (+0.07 s); 6 variants rotate",
    "blaster_impact": "the hitscan's impact point on the world (concrete / ground; P48: robots and jets play bullet_hit_metal), 3D there",
    "blaster_overheat": "heat reaches 100 (the 1.5 s lock-out starts)",
    "jet_guns_tail": "the jet guns stop firing (release or overheat): the loop `jet_guns` stops and this plays",
    "gun_impact": "a jet-gun impact point on the world (rate limited, rules.p44.jet_guns; P48: robots and jets play bullet_hit_metal)",
    "missile_launch": "a missile leaves its rail (3D on the shooter)",
    "missile_lock": "the lock completes (2D, the locking player only)",
    "missile_hit": "a missile detonates (hit or proximity fuse), 3D there",
    "explosion_big": "an enemy (or the player) reaches 0 HP: the explosion, 3D at the body",
    "enemy_down": "the PLAYER killed an enemy (2D confirm, with the HUD's ENEMY DOWN)",
    "hit_taken": "the player takes blaster / gun / punch damage (2D)",
    "hitmarker": "the player's shot or punch hits an enemy (2D, with the HUD hit marker)",
    "bullet_hit_metal": "P48: a blaster or jet-gun round hits a robot or a jet (any character, the player too): 3D at the impact "
                        "point, instead of blaster_impact / gun_impact for that hit (rules.p48.bullet_hit_metal)"})


# ------------------------------------------------------------------ rendering
def source_array(spec):
    s = spec["src"]
    if isinstance(s, np.ndarray):
        return s
    if s.startswith("syn:"):
        return SYN[s[4:]](spec.get("seed", 1))
    if s.startswith("mix:"):
        return render_mix(s[4:])[0]
    if s.startswith("cmp:"):
        return CMP[s[4:]](spec.get("seed", 1))
    if s.startswith("vid:"):
        rel, t0, t1 = ORIG[s[4:]]
        return A.video_window(rel, t0, t1)
    return A.load(s, 1)


def m_max(x):
    """momentary max (400 ms, ebur128) of a mono layer, LUFS"""
    pad = np.concatenate([np.zeros(int(0.5 * SR)), x, np.zeros(int(0.5 * SR))])
    fr = A.ebur128(pad, keep_frames=True)["frames"]
    return max(v for _, v in fr) if fr else -99.0


def match_target(spec):
    m = spec.get("match")
    if m is None:
        return None
    base = float(m) if isinstance(m, (int, float)) else LEVELS[m]
    return base + spec.get("match_db", 0.0)


def render_cut(spec):
    """-> (samples, delay_s): the layer cut, enveloped and faded exactly as the film placed it, trimmed to PRE before its
    align point; delay = where the written file starts relative to the event"""
    x = source_array(spec)
    a = int(spec["trim"] * SR)
    rate = spec["rate"]
    r0, r1 = (rate, rate) if np.isscalar(rate) else rate
    n_out = int(spec["dur"] * SR) if spec["dur"] is not None else int((len(x) - a) / max(r0, r1))
    raw = x[a:a + int(n_out * max(1.0, r0, r1) * 1.6) + 4]
    if r0 == r1 == 1.0:
        seg = raw[:n_out].copy()
    else:
        seg = A.resample_tv(raw, np.linspace(r0, r1, n_out))
    if spec.get("filt"):
        seg = spec["filt"](seg)
    al = spec["align"]
    a_s = A.onset_time(seg, al) if al else 0.0
    start = spec["at"] - a_s                                  # where seg[0] sits relative to the event (film placement)
    seg = A.fades(seg, spec["fi"], spec["fo"])
    if spec.get("env"):
        seg = seg * A.undb(A.env_db(start + np.arange(len(seg)) / SR, spec["env"]))
    cut = 0
    if al == "onset":                                         # drop the ambient pre-roll, keep PRE before the onset
        cut = max(0, int((a_s - PRE) * SR))
    elif al in ("rise", "peak"):                              # rise/peak points sit inside the sound: keep it from its onset
        cut = max(0, int((A.onset_time(seg, "onset") - PRE) * SR))
    if cut:
        seg = A.fades(seg[cut:], 0.005, 0.0005)
    # trailing silence (below -66 dB re peak) off, with a short fade
    lvl = np.abs(seg)
    thr = lvl.max() * A.undb(-66)
    last = int(np.nonzero(lvl > thr)[0][-1]) + int(0.01 * SR) if lvl.max() > 0 else len(seg)
    if last < len(seg):
        seg = A.fades(seg[:last], 0.0005, 0.01)
    return seg, start + cut / SR


def render_mix(name):
    """a pre-glued stack (the film soft-clipped the landing stem: tanh `below` dB under its own peak + makeup, then let it fall
    after the touchdown). -> (samples, start_s relative to the event)"""
    m = MIXES[name]
    parts = []
    lead = None
    for sp in m["layers"]:
        seg, d = render_cut(sp)
        if "rel" in sp:                                       # momentary max relative to the stack's first layer (LU)
            mm = m_max(seg)
            lead = mm if lead is None else lead
            seg = seg * A.undb(lead + sp["rel"] - mm)
        else:
            seg = seg * A.undb(sp["db"])
        parts.append((seg, d))
    t0 = min(d for _, d in parts)
    n = max(int(round((d - t0) * SR)) + len(s) for s, d in parts)
    y = np.zeros(n)
    for s, d in parts:
        i = int(round((d - t0) * SR)); y[i:i + len(s)] += s
    below, makeup = m["glue"]
    thr = np.abs(y).max() * A.undb(-below)
    y = thr * np.tanh(y / thr) * A.undb(makeup)
    y = y * A.undb(A.env_db(t0 + np.arange(n) / SR, m["fall"]))
    return y, t0


def render_layer(cue, i, spec):
    """all variants of one layer, normalised together -> list of (file, samples), delay, gain_db, info"""
    variants = spec["var"] or [{}]
    cuts = []
    for v in variants:
        sp = dict(spec); sp.update(v)
        if sp["src"].startswith("mix:"):
            seg, d = render_mix(sp["src"][4:])
            seg = A.fades(seg, 0.002, 0.02)
            sp_db = 0.0
        else:
            seg, d = render_cut(sp)
            sp_db = sp["db"]
        cuts.append((seg * A.undb(sp_db - (spec["db"] if not spec["src"].startswith("mix:") else 0.0)), d))
    if spec.get("var_match") and len(cuts) > 1:                   # P44: every rotating variant at the same momentary max
        mm = [m_max(sg) for sg, _ in cuts]
        cuts = [(sg * A.undb(max(mm) - m), d) for (sg, d), m in zip(cuts, mm)]
    def norm_gain(cuts):
        pk = max(A.true_peak(s) for s, _ in cuts)             # true-peak (4x) so the written file is <= -1 dBTP too
        k = A.undb(PEAK) / pk
        base_db = spec["db"] if not spec["src"].startswith("mix:") else 0.0
        gain_db = base_db - float(A.db(k))
        tgt = match_target(spec) if not spec["src"].startswith("mix:") else match_target(MIXES[spec["src"][4:]])
        if tgt is not None:                                   # level-match: loudest variant's momentary max at gain = target
            now = max(m_max(sg * k) for sg, _ in cuts) + gain_db
            gain_db += tgt - now
        gain_db = min(gain_db, spec.get("cap_db", 99.0))       # e.g. the boom crack: never above its -1 dBTP file level
        return k, gain_db
    k, gain_db = norm_gain(cuts)
    glued = {}
    cap = spec.get("play_peak_cap")
    for _ in range(6 if cap is not None else 0):              # P48 review: a variant whose true peak at gain is over `cap`:
        over = {j: float(A.db(A.true_peak(sg) * k)) + gain_db - cap for j, (sg, _) in enumerate(cuts)}
        bad = {j: o for j, o in over.items() if o > 0.0}      # tanh-glue that variant's transient down (its body and the
        if not bad:                                           # momentary level stay), then normalise / match again
            break
        for j, o in bad.items():
            sg, d = cuts[j]
            want = A.true_peak(sg) * A.undb(-(o + 0.3))
            lo, hi = 0.0, 24.0                                # bisect the glue depth that lands the peak on `want`
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if A.true_peak(p48_guns.glue(sg, mid)) > want else (lo, mid)
            ng = p48_guns.glue(sg, hi)
            glued[j + 1] = round(glued.get(j + 1, 0.0) + float(A.db(A.true_peak(sg) / A.true_peak(ng))), 2)
            cuts[j] = (ng, d)
        k, gain_db = norm_gain(cuts)
    d0 = min(d for _, d in cuts)                              # variants share one delay: later onsets get leading zeros
    cuts = [(np.concatenate([np.zeros(int(round((d - d0) * SR))), s]), d0) for s, d in cuts]
    delays = [d0]
    stem = f"{cue}_{i + 1:02d}_{slug(spec['tag'])}"
    files = []
    for j, (s, _) in enumerate(cuts):
        name = f"{stem}{'_v%d' % (j + 1) if len(cuts) > 1 else ''}.wav"
        files.append((name, s * k))
    src = spec["src"] if isinstance(spec["src"], str) else "array"
    info = {"source": src, "variants_src": [v.get("src", src) for v in variants] if spec["var"] else None,
            "trim_s": spec["trim"], "rate": spec["rate"], "film_db": spec["db"], "tag": spec["tag"],
            "window": source_window(spec), "match": spec.get("match"), "match_db": spec.get("match_db", 0.0),
            "target_m_max": match_target(spec) if not str(src).startswith("mix:") else match_target(MIXES[src[4:]])}
    if cap is not None:
        info["play_peak_cap_dbfs"] = cap
        info["glued_variants_db"] = glued                     # variant (1-based) -> its true-peak reduction by the tanh glue (dB)
        info["play_true_peak_dbfs"] = [round(float(A.db(A.true_peak(sg) * k)) + gain_db, 2) for sg, _ in cuts]
    return files, delays[0], gain_db, info


def source_window(spec):
    """human-readable source of a layer: video file + seconds (with trim/dur applied), generated file, or synthesis"""
    out = []
    for v in (spec["var"] or [{}]):
        sp = dict(spec); sp.update(v)
        src = sp["src"]
        if isinstance(src, str) and src.startswith("vid:"):
            rel, t0, t1 = ORIG[src[4:]]
            a = t0 + sp["trim"]
            b = min(t1, a + (sp["dur"] or 99) * (max(sp["rate"]) if not np.isscalar(sp["rate"]) else sp["rate"]))
            out.append(f"{rel.split('/')[-1]} {a:.3f}-{b:.3f} s")
        elif isinstance(src, str) and src.startswith("gen:"):
            out.append(f"{src[4:]} (generated) from {sp['trim']:.2f} s")
        elif isinstance(src, str) and src.startswith("cmp:"):
            out.append("composite: original impact_5 %.3f s+ / impact_1 %.3f s+ strikes, generated el_boomcrack_3 / el_boomcrack_1 "
                       "strikes, owned noise snap" % (ORIG["impact_5"][1], ORIG["impact_1"][1]))
        elif isinstance(src, str) and src.startswith("mix:"):
            out.append("stack: " + "; ".join(source_window(l) for l in MIXES[src[4:]]["layers"]))
        else:
            out.append(str(src))
    return " | ".join(dict.fromkeys(out))


def slug(t):
    s = "".join(c if c.isalnum() else "_" for c in t.lower().split("(")[0]).strip("_")
    while "__" in s:
        s = s.replace("__", "_")
    return s[:28].strip("_") or "layer"


def build_cues():
    os.makedirs(WAV, exist_ok=True)
    events, docs = {}, {}
    for cue, layers in CUES.items():
        out = []
        for i, spec in enumerate(layers):
            files, delay, gain_db, info = render_layer(cue, i, spec)
            for name, s in files:
                A.write_wav(os.path.join(WAV, name), s, seed=zlib.crc32(name.encode()) & 0xFFFF)
            lay = {"wav": files[0][0], "delay": round(delay, 4), "gain_db": round(gain_db, 2), "pitch": 1.0}
            if len(files) > 1:
                lay["variants"] = [n for n, _ in files]
            lay["tag"] = spec["tag"]
            out.append(lay)
            docs.setdefault(cue, []).append(dict(info, wav=[n for n, _ in files], delay=lay["delay"], gain_db=lay["gain_db"],
                                                 dur_s=round(max(len(s) for _, s in files) / SR, 3)))
        events[cue] = out
        print(f"{cue:16s} {len(out)} layers")
    return events, docs


# ------------------------------------------------------------------ loops
def xfade_loop(reg, xf_s):
    """region -> seamless loop: its last xf_s seconds equal-power crossfaded into its head (length = region - xf)"""
    n_xf = int(xf_s * SR)
    N = len(reg) - n_xf
    out = reg[n_xf:].copy()
    t = np.linspace(0, np.pi / 2, n_xf)
    if reg.ndim == 2:
        t = t[:, None]
    out[N - n_xf:] = reg[N:N + n_xf] * np.cos(t) + reg[:n_xf] * np.sin(t)
    return out


def gen_loop(files, ch=1, xf=1.0, mix_db=None, filt=None, notch=True):
    """a generated (ElevenLabs, loop mode) source -> mono/stereo loop: (L+R)/2 for the 3D engine loops, generator whistles
    removed (denotch, circular), blended if several files (RMS-matched, mix_db each), the API's own wrap replaced by a
    1 s equal-power crossfade (seam guaranteed), optional circular filter"""
    xs = []
    for i, f in enumerate(files):
        x = A.load(G(f), 2)
        x = x.mean(1) if ch == 1 else x
        x = x / (10 ** (A.rms_db(x) / 20)) * A.undb(mix_db[i] if mix_db else 0.0)
        xs.append(x)
    n = min(len(x) for x in xs)
    y = sum(x[:n] for x in xs)
    removed = 0
    if notch:
        y, removed = A.denotch(y, 2500.0, 12000.0, 8.0, circular=True)
    y = xfade_loop(y, xf)
    if filt:
        y = filt(y)
    return rotate_to_steady(y), removed


def rotate_to_steady(y):
    """circularly shift a seamless loop so its wrap point sits in its steadiest stretch (100 ms RMS of the 600 ms around it
    closest to the loop's median, smallest spread): a passing event never straddles the seam"""
    m = y if y.ndim == 1 else y.mean(1)
    w = int(0.1 * SR)
    lv = np.array([A.rms_db(m[i:i + w]) for i in range(0, len(m) - w, w)])
    med = float(np.median(lv))
    best, bi = 1e9, 0
    for i in range(3, len(lv) - 3):
        win = lv[i - 3:i + 3]
        cost = float(np.abs(win - med).max())
        if cost < best:
            best, bi = cost, i
    return np.roll(y, -bi * w, axis=0)


def loop_jetbed_chain():
    """~7 s, mono: the three steady original engine beds (jetbed_1/2/3, re-cut from the videos) joined with 0.5 s equal-power
    crossfades, tail into head (the videos' only steady jet passages: 2.8-3.2 s each)"""
    xf = int(0.5 * SR)
    segs = [source_array({"src": O(k)})[int(0.03 * SR):-int(0.09 * SR)] for k in ("jetbed_1", "jetbed_2", "jetbed_3")]
    t = np.linspace(0, np.pi / 2, xf)
    seq = segs[0]
    for sgm in segs[1:]:
        sgm = sgm * A.undb(A.rms_db(seq[-SR:]) - A.rms_db(sgm[:SR]))          # level-match each join
        seq = np.concatenate([seq[:-xf], seq[-xf:] * np.cos(t) + sgm[:xf] * np.sin(t), sgm[xf:]])
    return xfade_loop(seq, 0.5)


def loop_robot_idle_hum():
    """8 s, mono, owned: a 60 Hz electrical hum with weak harmonics, a faint 330 Hz hydraulic pump whine with a slow
    wobble and a soft fan bed. Every frequency is a multiple of 1/8 Hz and the noise is one FFT period -> seamless."""
    T = 8.0; n = int(T * SR); t = np.arange(n) / SR
    hum = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in [(60, 1.0, 0), (120, 0.45, 1.1), (180, 0.2, 2.3), (240, 0.08, 0.4)])
    wob = 1 + 0.25 * np.sin(2 * np.pi * 0.25 * t) + 0.1 * np.sin(2 * np.pi * 0.375 * t + 1)
    pump = (np.sin(2 * np.pi * 330 * t + 0.6 * np.sin(2 * np.pi * 0.5 * t)) + 0.3 * np.sin(2 * np.pi * 660 * t)) * wob * 0.12
    fan = A.pink_band(T, 180, 1400, seed=21) * 0.9
    y = hum * 0.5 + pump + fan
    return y * (A.undb(PEAK) / A.true_peak(y))


def loop_walk_servo():
    """4 s, mono: slices of the original run whine (servo_run, band-passed 650 Hz-6 kHz) on a 0.5 s step grid (2 steps/s;
    pitch it with the walk rate), alternating 1.0 / 0.94 rate, overlap-added circularly over a low 120 Hz motor tone"""
    T, step = 4.0, 0.5
    n = int(T * SR)
    y = np.zeros(n)
    sv = SERVO(source_array({"src": SVR}))
    for k in range(int(T / step)):
        a = int(SV_SL[k % 4] * SR)
        r = 1.0 if k % 2 == 0 else 0.94
        seg = A.resample_tv(sv[a:a + int(0.3 * SR)], np.full(int(0.2 * SR), r))
        seg = A.fades(seg, 0.01, 0.08)
        i0 = int((k * step + 0.05) * SR)
        idx = (i0 + np.arange(len(seg))) % n
        np.add.at(y, idx, seg)
    t = np.arange(n) / SR
    motor = np.sin(2 * np.pi * 120 * t) * (0.5 + 0.5 * np.cos(2 * np.pi * t / step)) * 0.02
    y = y + motor
    return y * (A.undb(PEAK) / A.true_peak(y))


def loop_crash_fall():
    """P44 face-up crash fall bed, stereo: the generated free-fall wind (el_wind_fall, the wind_fall loop's source) with the
    originals' air gusts (wind_1/2/3/4) laid in circularly at uneven times and levels, panned a little left/right, so the
    tumbling body seems to turn through the air (SPEC 11.3: wind_3/wind_4 + loop wind_fall)"""
    bed, _ = gen_loop(["el_wind_fall.flac"], 2, 1.0)
    n = len(bed)
    ref = A.rms_db(bed.mean(1))
    gusts = [(WIND3, 1.3, -1.0, 0.35), (WIND1, 3.9, -3.0, -0.4), (WIND4, 7.2, -2.0, 0.2), (WIND2, 9.6, 0.0, -0.2),
             (WIND3, 13.1, -4.0, -0.35), (WIND4, 15.7, -1.5, 0.45), (WIND1, 18.4, -2.5, 0.1), (WIND2, 20.6, -3.5, -0.3)]
    y = bed.copy()
    for src, t, g, pan in gusts:
        x = A.fades(source_array({"src": src}).copy(), 0.15, 0.3)
        x = x * A.undb(ref + g - A.rms_db(x))
        i0 = int(t * SR) % n
        idx = (i0 + np.arange(len(x))) % n
        for c, w in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))):
            np.add.at(y[:, c], idx, x * w * math.sqrt(2))
    return rotate_to_steady(y)


def loop_missile_seek():
    """P44 missile seeker tone (owned), 2 s, mono: 900 Hz soft-square beeps 0.12 s on / 0.13 s off (4 per second) while a
    target is inside the lock cone; whole cycles and a periodic gate -> seamless"""
    T = 2.0; n = int(T * SR); t = np.arange(n) / SR
    tone = sum(np.sin(2 * np.pi * 900 * k * t) / k ** 1.6 for k in (1, 3, 5))
    ph = (t % 0.25) / 0.25
    gate = np.clip(np.minimum(ph / 0.02, (0.48 - ph) / 0.02), 0, 1)
    y = tone * gate
    return y * (A.undb(PEAK) / A.true_peak(y))


def loop_air_rush():
    """10 s, stereo, owned: pink noise band-passed 1.5-8 kHz (the film's pink_band), one FFT period -> seamless"""
    return A.pink_band(10.0, 1500.0, 8000.0, seed=11, ch=2)


# (name, generated files, channels, mix dB per file, circular filter, what)
GEN_LOOPS = [
    ("loop_jet_idle", ["el_idle_b.flac"], 1, None, None, "jet idle: steady compressor whine over a soft exhaust rumble"),
    ("loop_jet_roar_cruise", ["el_cruise_b.flac"], 1, None, None, "jet cruise: constant turbine roar + exhaust rumble"),
    ("loop_jet_roar_bright", ["el_mil_a.flac"], 1, None, None, "jet at full military (dry) power: bright tearing roar"),
    ("loop_jet_afterburner", ["el_ab_a.flac", "el_ab_b.flac"], 1, [0.0, -2.0], None,
     "afterburner: crackling roar (ab_a) over a deep rumbling body (ab_b)"),
    ("loop_jet_whistle_idle", ["el_idle_a.flac"], 1, None, None, "tonal idle whine (1.7 / 2.3 kHz compressor tones)"),
    ("loop_jet_turbine_whine", ["el_idle_a.flac"], 1, None, lambda x: A.fft_filter(x, 900, None, 2, circular=True),
     "turbine whine: the idle whine high-passed 900 Hz"),
    ("loop_jet_whistle_high", ["el_mil_a.flac"], 1, None, lambda x: A.fft_filter(x, 2500, None, 2, circular=True),
     "turbine scream: the military-power loop high-passed 2.5 kHz"),
    ("loop_wind_fall", ["el_wind_fall.flac"], 2, None, None, "free-fall wind, steady"),
    ("loop_wind_gusts_high", ["el_wind_high.flac"], 2, None, None, "rooftop / altitude wind with soft gusts"),
    ("loop_city_street", ["el_city.flac"], 2, None, None, "distant city street bed"),
]


def pitch_test(y, rates=(0.85, 1.0, 1.15, 1.3)):
    """varispeed check for a throttle-pitched engine loop: spectral centroid scales with the rate (no artefacts piling
    up), the 100 ms level spread stays the same (no pumping), and a 4 s sweep 0.85 -> 1.3 has no level dip"""
    out = {}
    def centroid(x):                                       # whole-loop spectral centroid
        X = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / SR)
        m = f < 12000                                      # below the varispeed images of the 1.3x case
        return float((X[m] * f[m]).sum() / X[m].sum())
    c0 = centroid(y)
    for r in rates:
        n = int(len(y) / r) - 2                            # the whole loop once, at rate r
        z = A.resample_tv(np.concatenate([y, y[:4]]), np.full(n, r))
        w = int(0.1 * SR); lv = np.array([A.rms_db(z[i:i + w]) for i in range(0, len(z) - w, w)])
        out[str(r)] = {"centroid_ratio": round(centroid(z) / c0, 3), "spread_p5_p95_db": round(float(np.percentile(lv, 95) - np.percentile(lv, 5)), 2)}
    n = 4 * SR
    sw = A.resample_tv(np.concatenate([y, y, y]), np.linspace(0.85, 1.3, n))
    w = int(0.1 * SR); lv = np.array([A.rms_db(sw[i:i + w]) for i in range(0, len(sw) - w, w)])
    out["sweep_0.85_1.3"] = {"min_minus_median_db": round(float(lv.min() - np.median(lv)), 2),
                             "max_minus_median_db": round(float(lv.max() - np.median(lv)), 2)}
    return out


def build_loops():
    rep, data = {}, {}
    for name, files, ch, mdb, filt, what in GEN_LOOPS:
        y, removed = gen_loop(files, ch, 1.0, mdb, filt)
        data[name] = y * (A.undb(PEAK) / A.true_peak(y))
        rep[name] = {"made_by": "generated (ElevenLabs sound effects, loop mode): " + what, "source": " + ".join(files),
                     "channels": ch, "crossfade_s": 1.0, "whistle_notch_hz_total": removed}
    jb = loop_jetbed_chain()
    data["loop_jetbed_original"] = jb * (A.undb(PEAK) / A.true_peak(jb))
    rep["loop_jetbed_original"] = {"made_by": "original: jetbed_1+2+3 re-cut from the videos and chained", "channels": 1,
                                   "source": "; ".join(source_window({"src": O(k), "var": None, "trim": 0.0, "dur": None, "rate": 1.0})
                                                       for k in ("jetbed_1", "jetbed_2", "jetbed_3"))}
    data["loop_robot_idle_hum"] = loop_robot_idle_hum()
    data["loop_walk_servo"] = loop_walk_servo()
    air = loop_air_rush()
    air_film_rms = -12.0                                       # the film normalised its pink band to -12 dBFS RMS
    air = air * (A.undb(PEAK) / A.true_peak(air))
    data["loop_air_rush"] = air
    sub = A.fft_filter(data["loop_jet_roar_cruise"], None, 90.0, 4, circular=True)
    data["loop_engine_sub"] = sub * (A.undb(PEAK) / A.true_peak(sub))
    # P44 loops: the jet guns (generated, loop mode; no whistle notch: the buzz's harmonics are the sound), their distant
    # variant (low-passed), the crash fall bed, the missile seeker tone
    g, p48_info = p48_guns.jet_guns_loop()                     # P48: heavy 30 mm rounds on the exact 0.05 s grid (circular)
    data["loop_jet_guns"] = g * (A.undb(PEAK) / A.true_peak(g))
    gd = A.fft_filter(g, None, 2200.0, 2, circular=True)
    data["loop_jet_guns_distant"] = gd * (A.undb(PEAK) / A.true_peak(gd))
    cf = loop_crash_fall()
    data["loop_crash_fall"] = cf * (A.undb(PEAK) / A.true_peak(cf))
    data["loop_missile_seek"] = loop_missile_seek()
    rep["loop_jet_guns"] = {"made_by": "P48: 48 heavy 30 mm rounds (generated reports + rounds, owned thump/crack; Tools/audio/p48_guns.py) "
                                       "on an exact 0.05 s grid (20 rounds/s), summed circularly with their echo (owned outdoor IR) "
                                       "and a barrel-drive whine of whole cycles: seamless by construction", "channels": 1,
                            "crossfade_s": 0.0, "p48": p48_info}
    rep["loop_jet_guns_distant"] = {"made_by": "loop_jet_guns low-passed 2.2 kHz (generated): enemy guns far away (P44)", "channels": 1}
    rep["loop_crash_fall"] = {"made_by": "generated free-fall wind (el_wind_fall.flac) + original air gusts wind_1/2/3/4 (P44)",
                              "source": "el_wind_fall.flac; " + "; ".join(source_window({"src": O(k), "var": None, "trim": 0.0, "dur": None,
                                                                                       "rate": 1.0}) for k in ("wind_1", "wind_2", "wind_3", "wind_4")),
                              "channels": 2}
    rep["loop_missile_seek"] = {"made_by": "synthesised (owned): seeker beeps (P44)", "channels": 1}
    for nm, how in [("loop_robot_idle_hum", "synthesised (owned)"), ("loop_walk_servo", "original run-whine slices + synth motor"),
                    ("loop_air_rush", "synthesised (owned)"), ("loop_engine_sub", "90 Hz low-pass of loop_jet_roar_cruise (generated)")]:
        rep[nm] = {"made_by": how, "channels": 1 if data[nm].ndim == 1 else 2}
    for nm, y in data.items():
        A.write_wav(os.path.join(WAV, nm + ".wav"), y, seed=zlib.crc32(nm.encode()) & 0xFFFF)
        y16, _ = A.read_wav(os.path.join(WAV, nm + ".wav"))            # check the WRITTEN file
        sc = A.seam_check(y16)
        tiles = np.concatenate([y16] * max(2, int(math.ceil(12.0 / (len(y16) / SR)))))
        m = A.ebur128(tiles)
        mono = y16 if y16.ndim == 1 else y16.mean(1)
        w = int(0.1 * SR); lv = np.array([A.rms_db(mono[i:i + w]) for i in range(0, len(mono) - w, w)])
        rep[nm].update({"length_s": round(len(y16) / SR, 3), "seam": sc, "lufs_I": m["I"], "true_peak_dbtp": m["TP"],
                        "sample_peak_dbfs": round(A.peak_db(y16), 2),
                        "level_spread_p5_p95_db": round(float(np.percentile(lv, 95) - np.percentile(lv, 5)), 2)})
        if nm.startswith("loop_jet") or nm == "loop_engine_sub":
            rep[nm]["pitch_test"] = pitch_test(mono)
        print(f"{nm:24s} {rep[nm]['length_s']:7.2f} s  seam {'ok ' if sc['pass'] else 'BAD'} I {m['I']}  TP {m['TP']}  spread {rep[nm]['level_spread_p5_p95_db']}")
    air_written_rms = A.rms_db(data["loop_air_rush"])
    lufs = {k: rep[k]["lufs_I"] for k in rep}
    lv = lambda k: LEVELS["loop/" + k]
    # (key, file, LUFS at gain, drive)
    spec = [
        ("jet_roar", "loop_jet_roar_cruise", lv("jet_roar"), "cruise layer (generated): throttle pitch rules.engine_pitch; the main flight bed"),
        ("jet_roar_bright", "loop_jet_roar_bright", lv("jet_roar_bright"), "military power (generated): crossfade in from cruise with throttle/speed toward 200 m/s"),
        ("jet_afterburner", "loop_jet_afterburner", -22.0, "P40 afterburner stage (boost held above cruise): fade in over 0.35 s with afterburner_ignite, "
                                                              "pitch rules.afterburner_pitch by speed 200 -> 400 m/s, fade out 0.6 s when boost ends; keep jet_roar_bright under it"),
        ("jet_idle", "loop_jet_idle", -33.0, "idle throttle (generated): engine at low throttle / LT brake, and on the ground"),
        ("turbine_whine", "loop_jet_turbine_whine", lv("turbine_whine"), "under the roar, same pitch"),
        ("whistle_idle", "loop_jet_whistle_idle", lv("whistle_idle"), "idle / brake whine (generated)"),
        ("whistle_high", "loop_jet_whistle_high", lv("whistle_high"), "turbine scream with throttle (generated)"),
        ("jetbed_original", "loop_jetbed_original", lv("jetbed_original"), "always under the roar in flight (original video texture)"),
        ("engine_sub", "loop_engine_sub", lv("engine_sub"), "dives and pulls; more with the afterburner"),
        ("air_rush", "loop_air_rush", None, "rules.air_rush_speed_db(v), jet and fall; street run -5 dB"),
        ("wind_fall", "loop_wind_fall", lv("wind_fall"), "free fall and dives, 2D, swell with speed (generated)"),
        ("wind_gusts_high", "loop_wind_gusts_high", lv("wind_gusts_high"), "roofs and altitude, 2D (generated)"),
        ("city_street", "loop_city_street", lv("city_street"), "2D bed, rules.city_by_listener_height_m + step duck (generated)"),
        ("robot_idle_hum", "loop_robot_idle_hum", -40.0, "robot standing / walking (fades out above walk speed), 3D on the robot"),
        ("walk_servo", "loop_walk_servo", -36.0, "walking: pitch = steps_per_s / 2.0, fades out in the run (original run whine)"),
        # P44
        ("jet_guns", "loop_jet_guns", JET_GUNS_LUFS, "P44 jet guns firing (pad X / LMB held): start with a 0.04 s fade-in after the 0.12 s "
                                             "spin-up, stop with a 0.03 s fade-out + the jet_guns_tail cue; 3D on the shooter, pitch x doppler"),
        ("jet_guns_distant", "loop_jet_guns_distant", -30.0, "P44 an enemy's guns beyond 300 m: crossfade from jet_guns over 200-400 m "
                                                             "(equal power), same start/stop"),
        ("crash_fall", "loop_crash_fall", -29.0, "P44 crash phase 3 (face-up fall): fade in 0.3 s at the fall start, + "
                                                 "20*log10(clamp(speed_mps, 15, 45) / 45) dB, fade out 0.15 s at the back touchdown; 2D"),
        ("missile_seek", "loop_missile_seek", -31.0, "P44 phase 2: while an enemy is inside the lock cone and the lock is not yet "
                                                     "complete; 2D, the locking player only; stops at the lock (missile_lock) or lost target"),
    ]
    loops = {}
    for key, f, tgt, drive in spec:
        if key == "air_rush":
            g = -14.0 - 6.0 + air_film_rms - air_written_rms
        else:
            g = tgt - lufs[f]
        loops[key] = {"wav": f + ".wav", "gain_db": round(g, 2), "drive": drive, "lufs_file": lufs[f],
                      "lufs_at_gain": round(lufs[f] + g, 1)}
    return loops, rep


# ------------------------------------------------------------------ cues.json, measurements, README
JET_GUNS_LUFS = -19.0      # P48: the heavy cannon loop's integrated loudness at gain (P44 buzz: -19.5)
RULES = {
    "engine_pitch": [0.92, 1.12],
    "attenuation_inner_m": {"robot": 25, "jet": 25},
    "attenuation_inner_m_by_cue": {"footstep_*": 20, "getup": 20, "ignite_* (non-jet layers)": 60, "flyby": 20, "default": 30},
    "attenuation_floor_db": {"robot": -32, "jet": -26},
    "air_absorption_lpf_hz": "18000 * exp(-distance_m / 350)",
    "doppler": ["ignite_air", "ignite_ground", "afterburner_ignite", "flyby", "airbrake", "engine_cut",
                "loops: jet_roar, jet_roar_bright, jet_afterburner, jet_idle, turbine_whine, whistle_*, engine_sub"],
    "afterburner_pitch": [0.96, 1.08],
    "afterburner": {"cue": "afterburner_ignite", "loop": "jet_afterburner", "fade_in_s": 0.35, "fade_out_s": 0.6,
                    "pitch": "lerp(afterburner_pitch, clamp((v - 200) / 200, 0, 1)) x doppler",
                    "under_it": "jet_roar_bright at 0.6, jet_roar at 0.3, engine_sub +3 dB",
                    "retrigger_s": 1.5, "note": "the cue fires when the afterburner stage engages; not again within retrigger_s"},
    "sonic_boom": {"cue": "sonic_boom", "fire": "speed crosses 343 m/s upward", "rearm_below_mps": 330, "duck_beds_db": -8.0,
                   "duck_hold_s": 0.5, "duck_release_s": 1.0, "duck_applies_to": "every bed and engine loop, jet_afterburner included "
                   "(P41: the afterburner was ducked only half in the P40 demo)", "attenuation": "2D (non-spatialised) at the crossing; the boom is "
                   "the world's event, not a point on the jet", "note": "the two cracks are 0.38 s apart inside the cue"},
    "roll_chain": {"cue": "roll", "fire": "the FIRST roll (the touchdown on the roll branch): the whole roll cue, full",
                   "speed_db": "+ 6*log10(clamp(v_mps, 20, 40) / 20) dB on the first roll's cue (faster rolls are louder, max +1.8 dB; P41: "
                               "was max +3.6 dB at 80 m/s, which lifted the first roll's 1.4 s tail over the landing)",
                   "repeat_cue": "roll_repeat",
                   "repeat_fire": "each REPEATED roll of a chain (the jump back to RollChainLoopStart): play `roll_repeat` INSTEAD of "
                                  "`roll` (a lighter subset: short tumble + short scrape), on clip time from RepeatRollT0 as now",
                   "repeat_speed_db": "+ 6*log10(clamp(v_mps, 20, 80) / 80) dB on each repeat (0 dB at >= 80 m/s, -3.6 dB at 20 m/s); "
                                      "no other volume factor (replaces clamp(v/40, 0.7, 1))",
                   "repeat_variants": "rotate k = 1,2,3,0,... per repeat (the tumble has 4 original variants)",
                   "repeat_fallback": "if roll_repeat is missing: layers 0 (tumble) and 1 (scrape) of `roll` only, at -9 dB",
                   "roll_contact": "as before, per contact",
                   "why": "P41 capture check: repeats every ~0.28 s of the whole 1.4 s roll cue summed ~3 dB over the landing; "
                          "the landing (touchdown + first roll) must stay the loudest moment (build_report.json roll_chain_check)"},
    "city_by_listener_height_m": [[2, -4.0], [40, -10.0], [120, -15.0], [260, -18.0]],
    "city_step_duck": {"db": -4.0, "hold_s": 0.333, "release_s": 0.083},
    "air_rush_speed_db": "loops.air_rush.gain_db + 40*log10(clamp(v_mps, 32, 140)/80)",
    "air_rush_note": "film formula -14 + 40*log10(max(v,32)/80); the game flies to 200 m/s, so the speed term is capped at "
                     "140 m/s (+9.7 dB) and the base is 6 dB under the film's (it plays for minutes, not seconds)",
    "beds_duck_before_ignite": {"db": -6.0, "lead_s": 0.25, "release_s": 0.083},
    "lock_near_ignite": {"within_s": 0.125, "gain_db": -6.0, "skip_layer_tags_containing": "stinger",
                         "why": "film: when the ignition follows the lock within 3 frames, the lock plays 6 dB lower without its stinger"},
    "variants": "a layer with 'variants' plays one of them per trigger; footsteps rotate k = 0,1,2,3 and use variant k of every "
                "layer of that cue (the film paired step k with slice k)",
    "delay": "layers play at event_t + delay on clip time; negative delays are scheduled ahead (clamped at the clip start)",
    "levels": "gain_db is the film's level on the SFX bus (v5.3 mix, pre-master) after undoing each file's normalisation to "
              "-1 dBTP. Mono cues assume 0 dB at the centre (the film placed mono sources as L = R): if the spatialiser's centre "
              "is -3 dB, raise the 3D SFX by 3 dB or lower the 2D stereo beds by 3 dB.",
    "landing_loudest": "the landing must stay the loudest moment (film rule); see cue_loudness in build_report.json",
    "master": {"limiter_dbtp": -1.0, "target_lufs": -16.0},
    # ---- P44 (SPEC_V3_P44 11.3): crash, combat, enemies. Values are defaults for C++ (URJAudioCues / URJAudioComponent);
    # ue_content may copy them, nothing breaks if a key or cue is missing (silent).
    "p44": {
        "space": {"2d": ["hit_taken", "hitmarker", "enemy_down", "missile_lock", "loops: crash_fall, missile_seek"],
                  "3d": ["crash_impact", "crash_unfold", "crash_land", "getup_back", "roll_tuck", "punch_whoosh", "punch_hit",
                         "blaster_deploy", "blaster_fire", "blaster_impact", "blaster_overheat", "jet_guns_tail", "gun_impact",
                         "missile_launch", "missile_hit", "explosion_big", "loops: jet_guns, jet_guns_distant"],
                  "note": "2D = the local player's feedback, never played for enemies; 3D cues of enemies use the same keys"},
        "attenuation_inner_m_by_cue": {"explosion_big": 60, "missile_hit": 40, "crash_*": 30, "jet_guns*": 40, "gun_impact": 20,
                                       "blaster_impact": 20, "blaster_*": 25, "punch_*": 20, "getup_back": 20},
        "explosion_big": {"floor_db": -36, "max_m": 3000, "note": "3D at the body; distance attenuation + air absorption as other "
                          "cues; within 50 m it is the full cue: <= the landing moment + 3 dB (build_report.json p44_check)",
                          "with": "enemy_down (2D) only when the player made the kill; the HUD's ENEMY DOWN"},
        "crash": {"impact": "crash_impact at phase 1 (impact); every jet loop (jet_roar, jet_roar_bright, jet_afterburner, jet_idle, "
                            "turbine_whine, whistle_*, engine_sub, jetbed_original) fades out over 0.25 s from the impact (the jet "
                            "is gone), the 2D beds duck -6 dB (hold 0.3 s, release 0.8 s)",
                  "unfold": "crash_unfold at the emergency unfold start (phase 2)",
                  "fall": "loop crash_fall in phase 3 (see loops.crash_fall.drive); wind_fall and air_rush stay off during a crash",
                  "land": "crash_land at the back touchdown (phase 4) + `20*log10(clamp(vz_mps, 10, 45) / 45)` dB (a 4 m drop is "
                          "~-9 dB, terminal 45 m/s full); the 2D beds duck -4 dB hold 0.2 s release 0.5 s",
                  "getup": "getup_back at A_GetUpBack t=0 (phase 6); its old `getup` cue is not played on this path",
                  "knockdown": "an enemy's knockdown: A_KnockBack plays `hit_taken` + `punch_hit` (variant 2) at the hit, then "
                               "crash_land at -6 dB on the back touchdown and getup_back"},
        "getup_back_timing": {"roll_over_s": 0.0, "hand_plant_s": 0.55, "knee_s": 1.0, "stand_servo_s": 1.15, "feet_s": 1.5,
                              "note": "layer delays assume A_GetUpBack at 1.0x of ~2.0 s; if the clip's sidecar events differ, "
                                      "C++ may scale the delays by clip rate (layers are on clip time like every cue)"},
        "roll_types": {"R1": "roll (first) / roll_repeat (repeats), as rules.roll_chain",
                       "R2": "roll_repeat (mirror roll: the same short tumble variants rotating)",
                       "R3": "roll_tuck instead of roll_repeat, same repeat_speed_db and RepeatRollT0 anchor",
                       "check": "build_report.json roll_chain_check renders the chain with types R1 | bag{R1,R2,R3}, no type twice in "
                                "a row (rollchain.roll_types); the landing stays the loudest moment, repeats >= 6 LU under it"},
        "punch": {"whoosh": "punch_whoosh on every swing (whiffs too), anchored on the clip's `hit` event (scheduled ahead)",
                  "hit": "punch_hit only when the hit connects: variant k = combo index (0 jab, 1 cross, 2 hook); the hook (hit 3, "
                         "knockdown) +2.5 dB; on the enemy's body (3D)",
                  "feedback": "the player's connect also plays hitmarker (2D)"},
        "blaster": {"deploy": "blaster_deploy once per deploy (not again while it stays out)",
                    "fire": "blaster_fire per shot, variants rotate k = 0..5 (P48: 6, two layers, rules.p48); pitch x U(0.97, 1.03); enemy shots -3 dB",
                    "impact": "blaster_impact at the hit point (3D), variants rotate; max one per 0.05 s per shooter (P48: world hits only; robots / jets: bullet_hit_metal)",
                    "overheat": "blaster_overheat at heat 100; no blaster_fire during the 1.5 s lock-out"},
        "jet_guns": {"loop": "jet_guns while firing (see loops.jet_guns.drive); enemies beyond 300 m: jet_guns_distant",
                     "tail": "jet_guns_tail when the firing stops (release or the 2 s overheat)",
                     "impact": "gun_impact at the impact point, variants rotate, at most one per 0.1 s per shooter (20 rounds/s "
                               "would be a buzz)"},
        "missiles": {"launch": "missile_launch at the rail (3D on the shooter)", "seek": "loop missile_seek (2D) while locking",
                     "lock": "missile_lock (2D) when the lock completes; the seek loop stops",
                     "hit": "missile_hit at detonation (3D); a kill also plays explosion_big"},
        "player_feedback": {"hit_taken": "2D, at most once per 0.25 s; not during knockdown/crash (invulnerable)",
                            "hitmarker": "2D on each player hit of an enemy, at most once per 0.08 s",
                            "enemy_down": "2D on the player's kill, replaces that hit's hitmarker"},
        "loudness": "the landing moment (touchdown + first roll) stays the loudest player moment: every P44 player cue's momentary "
                    "max <= the landing moment (the crash moment <= it - 0.5 LU; crash_land between `landing` and it; explosion_big within 50 m <= "
                    "landing moment + 3 dB; sustained blaster fire and the jet guns loop >= 3 LU under it); build_report.json p44_check",
    },
    "p48": {
        "what": "P48 (JC: high-caliber gunshots; a bullet hitting metal on robots / jets). New sounds under the P44 keys + one new key "
                "`bullet_hit_metal`; build_report.json p48_check measures every pick",
        "blaster_fire": {"layers": "layer 1 = the shot (6 variants), layer 2 = its outdoor slap-back + echo (6 variants, delay +0.07 s, its first slap 5-25 ms into the file; "
                                   "scheduled like every positive delay)",
                         "variants": "both layers rotate together k = 0..5 (same count, Pick() keeps them paired); pitch x U(0.97, 1.03) "
                                     "as rules.p44.blaster, the same factor on both layers; enemy shots -3 dB",
                         "echo_duck": "when the same shooter fires again while its previous echo voice plays, that echo voice fades "
                                      "out over 0.03 s (held fire keeps only the newest echo; C++ since the crash round: URJAudioCues "
                                      "EchoDuckKeys / EchoDuckFade); the held-fire check passes with and without it (p48_check held_fire)"},
        "bullet_hit_metal": {"fire": "a blaster or jet-gun round hitting a robot or a jet (any character, the player too, also while "
                                     "invulnerable: the round still hits metal), 3D at the impact point, INSTEAD of blaster_impact / "
                                     "gun_impact for that hit",
                             "variants": "rotate k = 0..7 (odd k carry a ricochet whine; all four generated real ricochets since the "
                                         "P48 review: k = 5, 7 were owned synthetic glides)", "pitch": "x U(0.94, 1.06) per hit",
                             "rate": "at most one per 0.05 s per shooter (the jet guns' 20 rounds/s); the arm gun 6/s, enemies 3/s",
                             "volume": "jet-gun hits 0.6 (-4.4 dB: 20/s sums up), arm-gun hits 1.0; enemy shooters -3 dB as their shots",
                             "with": "hitmarker (the player's hits, 2D) and hit_taken (the player hit, 2D) unchanged",
                             "attenuation_inner_m": 20},
        "blaster_impact": "world hits only (concrete / ground / buildings): a heavy bullet impact, 4 variants rotate; max one per 0.05 s per shooter",
        "gun_impact": "world hits only: two 30 mm rounds 0.05 s apart (one cue per 0.1 s of firing, as rules.p44.jet_guns), 4 variants, "
                      "played at 0.5 as now",
        "jet_guns": {"loop": "loop_jet_guns: 48 rounds on an exact 0.05 s grid (2.400 s = 115200 samples), the first round at 0.04 s "
                             "(right where the 0.04 s fade-in ends); start / stop / doppler as loops.jet_guns.drive",
                     "tail": "jet_guns_tail at the stop: the last two rounds (0 and +0.05 s), the burst's echo, the drive winding down; its "
                             "gain is set from the loop's (build_report p48_check tail_vs_loop)"},
        "levels": "blaster_fire under explosion_big, crash_land and the landing moment; bullet_hit_metal, blaster_impact and gun_impact "
                  "(at 0.5) under blaster_fire; the sustained 6/s fire and the loop >= 3 LU under the landing moment (p44_check); "
                  "every bullet_hit_metal variant's true peak at its gain <= -1 dBFS (build_report cues.bullet_hit_metal play_true_peak_dbfs)",
        "runtime": {"what": "machine-readable copy of the rules above for Tools/ue/content/import_audio.py -> DA_AudioCues (URJAudioCues "
                            "P48 fields; RJAudioComponent / RJCombatComponent)",
                    "pitch_spread": {"blaster_fire": 0.03, "bullet_hit_metal": 0.06},
                    "echo_duck_keys": ["blaster_fire"], "echo_duck_fade_s": 0.03,
                    "metal_hit_jet_gun_volume": 0.6, "metal_hit_min_gap_s": 0.05, "enemy_shot_db": -3.0}},
}


def render_cue_mono(layers, wav_dir, variant=0):
    """sum of a cue's layers at their delays and gains (variant k) -> (samples, t0)"""
    parts = []
    for lay in layers:
        name = lay.get("variants", [lay["wav"]])[variant % len(lay.get("variants", [lay["wav"]]))]
        x, _ = A.read_wav(os.path.join(wav_dir, name))
        parts.append((x * A.undb(lay["gain_db"]), lay["delay"]))
    t0 = min(d for _, d in parts)
    n = max(int(round((d - t0) * SR)) + len(s) for s, d in parts)
    y = np.zeros(n)
    for s, d in parts:
        i = int(round((d - t0) * SR)); y[i:i + len(s)] += s
    return y, t0


def cue_loudness(events):
    out = {}
    for cue, layers in events.items():
        y, t0 = render_cue_mono(layers, WAV)
        pad = np.concatenate([np.zeros(int(0.5 * SR)), y, np.zeros(int(0.5 * SR))])
        m = A.ebur128(pad, keep_frames=True)
        mmax = max((v for _, v in m["frames"]), default=None)
        out[cue] = {"dur_s": round(len(y) / SR, 3), "starts_s": round(t0, 3), "M_max_lufs": mmax,
                    "true_peak_dbtp": m["TP"], "sample_peak_dbfs": round(A.peak_db(y), 2)}
    return out


def roll_chain_check(cues, speeds=(147.5, 80.0, 40.0)):
    """P41: the touchdown + roll chain as the game schedules it (rollchain.py), rendered from cues.json alone (mono, no beds,
    momentary loudness, 400 ms windows). Pass: the loudest moment is the landing (a window ending before the first repeat
    + 0.25 s: the touchdown and the first roll), the repeats alone peak >= 6 LU under it, and every moment from the second
    repeat on is >= 3 LU under it (P40 capture: the whole roll cue every ~0.28 s summed ~3 dB OVER the landing)."""
    import rollchain

    def render(v0, keys):
        evs, s = rollchain.events(v0, cues)
        y = np.zeros(int((s["getup"] + 2.5) * SR))
        for t, key, lay, k, xdb in evs:
            if key not in keys:
                continue
            names = lay.get("variants", [lay["wav"]])
            x, _ = A.read_wav(os.path.join(WAV, names[k % len(names)]))
            i = int(round((t + 0.25) * SR))
            seg = x[:max(0, min(len(x), len(y) - i))]
            y[i:i + len(seg)] += seg * A.undb(lay["gain_db"] + xdb)
        return [(t - 0.25, m) for t, m in A.ebur128(y, keep_frames=True)["frames"]], s

    out = {}
    for v0 in speeds:
        fr, s = render(v0, ("landing", "roll", "roll_repeat", "roll_tuck", "roll_contact", "getup"))
        rep_only, _ = render(v0, ("roll_repeat", "roll_tuck"))
        j = [t for t, _ in s["jumps"]]
        t_max, m_max = max(fr, key=lambda q: q[1])
        land_end = (j[0] + 0.25) if j else 0.9
        land = max(m for t, m in fr if 0.0 <= t <= land_end)
        reps = max((m for t, m in rep_only), default=-99.0) if j else None
        after2 = max((m for t, m in fr if t >= j[1] + 0.4 and t <= s["getup"] + 0.4), default=None) if len(j) > 1 else None
        ok = t_max <= land_end and (reps is None or reps <= land - 6.0) and (after2 is None or after2 <= land - 3.0)
        out[f"{v0:g}"] = {"repeats": len(j), "jumps_s": [round(t, 3) for t in j], "speeds_mps": [round(v, 1) for _, v in s["jumps"]],
                          "getup_s": round(s["getup"], 3), "loudest_at_s": round(t_max, 2), "landing_M_max": land,
                          "repeats_only_M_max": reps, "from_2nd_repeat_M_max": after2,
                          "landing_minus_repeats_lu": round(land - reps, 1) if reps is not None else None,
                          "landing_minus_from_2nd_lu": round(land - after2, 1) if after2 is not None else None,
                          "roll_types": s.get("types"), "pass": bool(ok)}
    return out


P44_NOT_PLAYER = ("explosion_big", "missile_hit", "gun_impact", "blaster_impact")   # world sounds (3D, usually at a distance)


def p44_check(cues, loud, rcc, loops_wav):
    """P44 loudness rules (SPEC_V3_P44 11.3): the landing moment (touchdown + first roll; the QUIETEST of roll_chain_check's
    speeds) stays the loudest player moment. Every P44 player cue's momentary max <= it (the punch hook with its +2.5 dB);
    the crash moment (crash_impact + crash_unfold 0.06 s later) <= it - 0.5; crash_land (a heavy back slam) between `landing`
    and it; explosion_big within 50 m (= the full cue, inside its 60 m inner radius)
    <= it + 3 dB; 2 s of blaster fire at 6 shots/s (variants rotating) and the jet guns loop at gain >= 3 LU under it;
    roll_tuck within 1.5 LU of roll_repeat (a repeat cue: rule 15's repeats-under-the-first-roll)."""
    land = min(v["landing_M_max"] for v in rcc.values())
    M = lambda k: loud[k]["M_max_lufs"]
    out = {"landing_moment_M_max": land, "items": {}}
    def item(name, val, lim, ok):
        out["items"][name] = {"value": round(val, 1), "limit": lim, "pass": bool(ok)}
    for k in P44_CUES:
        if k in P44_NOT_PLAYER or k == "crash_land":
            continue
        v = M(k) + (2.5 if k == "punch_hit" else 0.0)
        item(k + (" (hook +2.5 dB)" if k == "punch_hit" else ""), v, f"<= {land}", v <= land)
    # the crash moment: crash_impact + crash_unfold 0.06 s later (they overlap) <= the landing moment - 0.5
    a, ta = render_cue_mono(cues["events"]["crash_impact"], WAV)
    b, tb = render_cue_mono(cues["events"]["crash_unfold"], WAV)
    off = int(round((0.06 + tb - ta) * SR))
    z = np.zeros(max(len(a), off + len(b)) + SR); z[:len(a)] += a; z[off:off + len(b)] += b
    cm = max(m for _, m in A.ebur128(np.concatenate([np.zeros(SR // 2), z]), keep_frames=True)["frames"])
    item("crash moment (impact + unfold at +0.06 s)", cm, f"<= {round(land - 0.5, 1)}", cm <= land - 0.5)
    v = M("crash_land")
    item("crash_land", v, f"{M('landing')} .. {land}", M("landing") <= v <= land)
    item("explosion_big (<= 50 m)", M("explosion_big"), f"<= {round(land + 3, 1)}", M("explosion_big") <= land + 3)
    item("missile_hit (<= 40 m)", M("missile_hit"), f"<= {round(land + 3, 1)}", M("missile_hit") <= land + 3)
    # sustained blaster: 12 shots at 1/6 s (the overheat point), variants k = 0,1,2,...
    ev = cues["events"]["blaster_fire"]
    y = np.zeros(int(3.0 * SR))
    for j in range(12):
        for lay in ev:
            names = lay.get("variants", [lay["wav"]])
            x, _ = A.read_wav(os.path.join(WAV, names[j % len(names)]))
            i = int(round((0.25 + j / 6.0 + lay["delay"]) * SR))
            y[i:i + len(x)] += x[:max(0, len(y) - i)] * A.undb(lay["gain_db"])
    bl = max(m for _, m in A.ebur128(y, keep_frames=True)["frames"])
    item("blaster sustained 6/s (2 s)", bl, f"<= {round(land - 3, 1)}", bl <= land - 3)
    lp_ = cues["loops"]["jet_guns"]
    g, _ = A.read_wav(os.path.join(WAV, lp_["wav"]))
    gl = max(m for _, m in A.ebur128(np.tile(g, 2)[:int(4 * SR)] * A.undb(lp_["gain_db"]), keep_frames=True)["frames"])
    item("jet_guns loop at gain", gl, f"<= {round(land - 3, 1)}", gl <= land - 3)
    # phone proxy (high-pass 300 Hz, the P41 boom lesson): a weapon must not be sub-only
    for k in ("blaster_fire", "punch_hit", "explosion_big", "crash_impact", "gun_impact"):
        yk, _ = render_cue_mono(cues["events"][k], WAV)
        ph = max(m for _, m in A.ebur128(np.concatenate([np.zeros(SR // 2), A.fft_filter(yk, 300, None, 4), np.zeros(SR // 2)]),
                                         keep_frames=True)["frames"])
        item(f"{k} phone proxy hp300 - full (LU)", ph - M(k), ">= -6", ph - M(k) >= -6.0)
    d = M("roll_tuck") - M("roll_repeat")
    item("roll_tuck - roll_repeat (LU)", d, "within +-1.5", abs(d) <= 1.5)
    out["pass"] = all(v["pass"] for v in out["items"].values())
    return out


# ------------------------------------------------------------------ P48 checks (gun sounds)
def p48_tail_gain(events, loops):
    """jet_guns_tail's gain from the loop's: the tail's momentary max at gain = the loop's at gain + p48_guns.tail_vs_loop_lu()
    (both designed on the rounds' own scale), so the last rounds are as loud as the firing they end"""
    lay = events["jet_guns_tail"][0]
    x, _ = A.read_wav(os.path.join(WAV, lay["wav"]))
    g, _ = A.read_wav(os.path.join(WAV, loops["jet_guns"]["wav"]))
    mm = lambda y: max(m for _, m in A.ebur128(np.concatenate([np.zeros(SR // 2), y, np.zeros(SR // 2)]), keep_frames=True)["frames"])
    m_loop = mm(np.tile(g, 2)[:4 * SR] * A.undb(loops["jet_guns"]["gain_db"]))
    d = p48_guns.tail_vs_loop_lu()
    now = mm(x * A.undb(lay["gain_db"]))
    old = lay["gain_db"]
    lay["gain_db"] = round(old + (m_loop + d) - now, 2)
    return {"loop_M_max_at_gain": round(m_loop, 1), "tail_minus_loop_lu": d, "tail_gain_db_was": old, "tail_gain_db": lay["gain_db"]}


def _seq(cue_layers, times, ks, gains_db=None, rates=None, duck_layer=None, dur=None):
    """a cue fired at `times` (variant ks[j], extra gain, pitch rate) from the written WAVs; duck_layer: that layer's voice is
    faded out over 0.03 s when the next shot fires (rules.p48.blaster_fire.echo_duck)"""
    n = int(((dur or (times[-1] + 1.5)) + 0.5) * SR)
    y = np.zeros(n)
    for j, t in enumerate(times):
        for li, lay in enumerate(cue_layers):
            names = lay.get("variants", [lay["wav"]])
            x, _ = A.read_wav(os.path.join(WAV, names[ks[j] % len(names)]))
            if rates is not None and rates[j] != 1.0:
                x = p48_guns.rs(x, rates[j])
            x = x * A.undb(lay["gain_db"] + (gains_db[j] if gains_db is not None else 0.0))
            t0 = t + lay["delay"]
            if duck_layer == li and j + 1 < len(times):
                m = int((times[j + 1] - t0) * SR)
                if 0 < m < len(x):
                    f = int(0.03 * SR)
                    x = x[:m + f].copy(); x[m:m + f] *= np.linspace(1, 0, len(x) - m)
            i = int(round(t0 * SR))
            seg = x[:max(0, min(len(x), n - i))]
            y[i:i + len(seg)] += seg
    return y


def _mmax(y):
    return max(m for _, m in A.ebur128(np.concatenate([np.zeros(SR // 2), y, np.zeros(SR // 2)]), keep_frames=True)["frames"])


def p48_check(cues, loud, rcc, tailfix):
    """P48 gun sounds: every pick measured (attack, 40-120 Hz / 2-5 kHz / 300 Hz-7 kHz energy shares, decay, the metal ring),
    held fire at 6/s and 3/s (as now: every layer; and with the recommended echo duck), metal hits at 20/s (jet guns, 0.6,
    pitch U(0.94, 1.06)) and 6/s, the loop's seam and round separation, the level hierarchy and the phone proxy"""
    import p48_measure as M
    ev = cues["events"]
    land = min(v["landing_M_max"] for v in rcc.values())
    Mx = lambda k: loud[k]["M_max_lufs"]
    out = {"landing_moment_M_max": land, "items": {}, "picks": {}, "held_fire": {}, "metal_rate": {}, "loop": {}, "tail": tailfix}

    def item(name, val, lim, ok):
        out["items"][name] = {"value": round(val, 1) if isinstance(val, float) else val, "limit": lim, "pass": bool(ok)}
    # the picks
    for cue in ("blaster_fire", "bullet_hit_metal", "blaster_impact", "gun_impact", "jet_guns_tail"):
        for li, lay in enumerate(ev[cue]):
            if "P48" not in lay["tag"]:
                continue
            for nm in lay.get("variants", [lay["wav"]]):
                x, _ = A.read_wav(os.path.join(WAV, nm))
                sm = M.summary(x)
                out["picks"][nm] = {k: sm[k] for k in ("dur_s", "attack_ms", "decay_-20dB_s", "decay_-40dB_s", "shares_pct",
                                                      "ring_T20_s", "ring_decay_db_per_s", "ring_peaks_hz_prom_db")}
    # hierarchy
    bf = Mx("blaster_fire")
    item("blaster_fire under explosion_big, crash_land, landing moment", bf, f"< {min(Mx('explosion_big'), Mx('crash_land'), land)}",
         bf < min(Mx("explosion_big"), Mx("crash_land"), land))
    for k, vol in (("bullet_hit_metal", 1.0), ("blaster_impact", 1.0), ("gun_impact", 0.5)):
        v = Mx(k) + float(A.db(vol))
        item(f"{k}{' at 0.5' if vol != 1.0 else ''} under blaster_fire", v, f"< {bf}", v < bf)
    # held fire (2 s): every layer (the game as now) and with the echo duck
    for rate in (6.0, 3.0):
        times = [0.25 + j / rate for j in range(int(2 * rate))]
        ks = list(range(len(times)))
        for mode, duck in (("all_layers", None), ("echo_duck", 1)):
            y = _seq(ev["blaster_fire"], times, ks, duck_layer=duck, dur=2.6)
            hf = M.held_fire(y, times, 1 / rate)
            hf["M_max"] = round(_mmax(y), 1)
            out["held_fire"][f"{rate:g}/s {mode}"] = hf
    h6 = out["held_fire"]["6/s all_layers"]
    item("held fire 6/s, every layer: valley before the next shot (median / min dB)",
         f"{h6['valley_depth_db_median']} / {h6['valley_depth_db_min']}", ">= 10 / >= 6",
         h6["valley_depth_db_median"] >= 10 and h6["valley_depth_db_min"] >= 6)
    h3 = out["held_fire"]["3/s all_layers"]
    item("held fire 3/s, every layer: valley (median dB)", h3["valley_depth_db_median"], ">= 15", h3["valley_depth_db_median"] >= 15)
    # metal hits: 20/s from the jet guns (0.6, pitch spread, rotating) and 6/s from the arm gun
    g = np.random.default_rng(48)
    for rate, vol in ((20.0, 0.6), (6.0, 1.0)):
        times = [0.25 + j / rate for j in range(int(2 * rate))]
        rates = [float(g.uniform(0.94, 1.06)) for _ in times]
        y = _seq(ev["bullet_hit_metal"], times, list(range(len(times))), [float(A.db(vol))] * len(times), rates, dur=2.6)
        hf = M.held_fire(y, times, 1 / rate)
        hf["M_max"] = round(_mmax(y), 1)
        out["metal_rate"][f"{rate:g}/s at {vol}"] = hf
    m20, m6 = out["metal_rate"]["20/s at 0.6"], out["metal_rate"]["6/s at 1.0"]
    item("metal hits 20/s (0.6, pitch +-6 %): valley before the next hit (median dB)", m20["valley_depth_db_median"], ">= 4",
         m20["valley_depth_db_median"] >= 4)
    item("metal hits 6/s: valley (median dB)", m6["valley_depth_db_median"], ">= 10", m6["valley_depth_db_median"] >= 10)
    # the loop
    lw = cues["loops"]["jet_guns"]
    gl, _ = A.read_wav(os.path.join(WAV, lw["wav"]))
    out["loop"] = {"seam": M.seam(gl, p48_guns.PERIOD), "rounds": M.mod_depth(gl, p48_guns.PERIOD), "shares_pct": M.shares(gl),
                   "M_max_at_gain": round(_mmax(np.tile(gl, 2)[:4 * SR] * A.undb(lw["gain_db"])), 1)}
    sm = out["loop"]["seam"]
    item("jet_guns loop seam (wrap diff / p99 step, level step dB, period error samples)",
         f"{sm['wrap_sample_diff']} / {sm['p99_sample_diff']}, {sm['level_step_db_50ms']}, {sm['period_error_samples']}",
         "wrap <= p99; |step| <= inner p95; error < 0.5", sm["pass"])
    rd = out["loop"]["rounds"]
    item("jet_guns loop: each round distinct (per-cycle peak - valley, median / min dB)",
         f"{rd['per_cycle_depth_db_median']} / {rd['per_cycle_depth_db_min']}", ">= 10 / >= 6",
         rd["per_cycle_depth_db_median"] >= 10 and rd["per_cycle_depth_db_min"] >= 6)
    m20["minus_loop_lu"] = round(m20["M_max"] - out["loop"]["M_max_at_gain"], 1)
    item("metal hits 20/s at 0.6, sustained, minus the jet_guns loop at gain (LU; both at the shooter: hits are farther away)",
         m20["minus_loop_lu"], "<= +3", m20["minus_loop_lu"] <= 3.0)
    # phone proxy (high-pass 300 Hz) for the new cues
    for k in ("blaster_fire", "bullet_hit_metal", "blaster_impact", "gun_impact", "jet_guns_tail"):
        yk, _ = render_cue_mono(ev[k], WAV)
        ph = _mmax(A.fft_filter(yk, 300, None, 4))
        item(f"{k} phone proxy hp300 - full (LU)", ph - Mx(k), ">= -6", ph - Mx(k) >= -6.0)
    gw = np.tile(gl, 2)[:4 * SR]
    ph = _mmax(A.fft_filter(gw, 300, None, 4)) - _mmax(gw)
    item("jet_guns loop phone proxy hp300 - full (LU)", ph, ">= -6", ph >= -6.0)
    out["pass"] = all(v["pass"] for v in out["items"].values())
    return out


def main():
    t_start = time.time()
    if os.path.isdir(WAV):                                     # clean rebuild of our own output folder only
        for f in os.listdir(WAV):
            if f.endswith(".wav"):
                os.remove(os.path.join(WAV, f))
    events, docs = build_cues()
    missing = [k for k in CUE_KEYS if k not in events]
    assert not missing, f"missing cue keys {missing}"
    loops, loop_rep = build_loops()
    tailfix = p48_tail_gain(events, loops)                     # P48: jet_guns_tail's gain from the loop's
    for d in docs["jet_guns_tail"]:
        d["gain_db"] = events["jet_guns_tail"][0]["gain_db"]
    loud = cue_loudness(events)
    cues = {"version": 1, "built": time.strftime("%Y-%m-%d %H:%M"), "sample_rate": SR,
            "events": {k: events[k] for k in CUE_KEYS}, "loops": loops, "rules": RULES, "anchors": ANCHORS}
    json.dump(cues, open(os.path.join(OUT, "cues.json"), "w"), indent=1)
    y_boom, _ = render_cue_mono(events["sonic_boom"], WAV)
    E_ = lambda z: float(np.sum(z ** 2))
    boom_bands = {k: round(100 * E_(A.fft_filter(y_boom, lo, hi, 4)) / E_(y_boom), 1)
                  for k, (lo, hi) in {"sub_below_250_pct": (None, 250), "mid_250_4k_pct": (250, 4000), "high_above_4k_pct": (4000, None)}.items()}
    rcc = roll_chain_check(cues)
    rep = {"cues": docs, "cue_loudness": loud, "loops": loop_rep, "roll_chain_check": rcc, "sonic_boom_bands": boom_bands,
           "p44_check": p44_check(cues, loud, rcc, WAV), "p48_check": p48_check(cues, loud, rcc, tailfix),
           "build_s": round(time.time() - t_start, 1)}
    print("p44 check:", rep["p44_check"]["pass"], {k: (v["value"], v["pass"]) for k, v in rep["p44_check"]["items"].items()
                                                    if not v["pass"]})
    print("p48 check:", rep["p48_check"]["pass"], {k: (v["value"], v["pass"]) for k, v in rep["p48_check"]["items"].items()})
    print("roll chain check:", {k: (v["repeats"], v["loudest_at_s"], v["landing_minus_repeats_lu"], v["landing_minus_from_2nd_lu"], v["pass"])
                                for k, v in rep["roll_chain_check"].items()})
    # checks on every written file
    bad = []
    for f in sorted(os.listdir(WAV)):
        x, sr = A.read_wav(os.path.join(WAV, f))
        if sr != SR or A.peak_db(x) > PEAK + 0.05:
            bad.append((f, sr, round(A.peak_db(x), 2)))
    rep["file_check"] = {"n_files": len(os.listdir(WAV)), "bad": bad}
    json.dump(rep, open(os.path.join(OUT, "build_report.json"), "w"), indent=1)
    libs = [d["source"] for c in docs.values() for d in c if str(d["source"]).startswith("lib:")]
    assert not libs, f"library sources left: {libs}"
    if os.environ.get("RJ_NO_DEMO"):
        print("RJ_NO_DEMO: stop before the demo"); return
    import subprocess
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_demo.py")], check=True,
                   stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_demo_p44.py")], check=True,
                   stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_demo_p48.py")], check=True,
                   stdout=subprocess.DEVNULL)
    demo = json.load(open(os.path.join(OUT, "demo_report.json")))
    write_readme(json.load(open(os.path.join(OUT, "cues.json"))), rep, demo)
    lm = sorted(((v["M_max_lufs"] or -99, k) for k, v in loud.items()), reverse=True)
    print("loudest cues (M max at gain):", lm[:6])
    print(f"files {rep['file_check']['n_files']}, bad {bad}, {rep['build_s']} s")


def klass(src):
    return {"vid": "original", "orig": "original", "gen": "generated", "syn": "synthesised", "mix": "stack",
            "cmp": "original + generated"}.get(str(src).split(":")[0], "?")


def write_readme(cues, rep, demo):
    L_ = []
    w = L_.append
    w("# Robot Jet World audio (`SourceArt/audio`)\n")
    w("Built by `Tools/audio/build_audio.py` (then `Tools/audio/build_demo.py`, run by it). Rebuild: "
      "`/opt/homebrew/bin/python3 Tools/audio/build_audio.py` (about 15 s; deterministic). Everything except `generated/` is "
      f"regenerated from read-only sources; WAVs are git-ignored. Import: `Tools/ue/run_py.sh {RJ_ROOT}/Tools/ue/content/import_audio.py <tag>`.\n")
    w(f"- `wav/` - {rep['file_check']['n_files']} files, 48 kHz 16-bit PCM, mono one-shots and 3D loops (stereo only for the "
      "wind/city/air beds), each cut 5 ms before its onset, 5 ms fade-in, the film's fade-out, peak-normalised to <= -1 dBTP.")
    w("- `cues.json` - every cue key of INTERFACES E plus P40's `afterburner_ignite` and `sonic_boom`, P41's `roll_repeat` and the "
      "20 P44 combat/crash keys (section P44 below): layers `{wav, delay, gain_db, pitch}` "
      "(+ `variants`, `tag`), the loops (P40: `jet_afterburner`, `jet_idle`; P44: `jet_guns`, `jet_guns_distant`, `crash_fall`, "
      "`missile_seek`), `rules` (P44: `rules.p44`; P48: `rules.p48`, new key `bullet_hit_metal`) and `anchors`.")
    w("- `generated/` - the ElevenLabs sound-effect generations used (FLAC, as received, 48 kHz stereo) + `SOURCES.json` "
      "(prompt, length, loop mode, prompt influence, credits). Kept in git: they cannot be re-made identically.")
    w("- `demo_sequence.wav` - a listening demo built from cues.json alone; `demo_report.json` its measurements. P44: "
      "`demo_p44.wav` + `demo_p44_report.json` (`Tools/audio/build_demo_p44.py`): the combat, crash and typed-roll cues. P48: "
      "`demo_p48_guns.m4a` / `.wav` + `demo_p48_guns.txt` + `demo_p48_report.json` (`Tools/audio/build_demo_p48.py`): old vs new "
      "gun sounds (the old ones from `ab_p48_old/`).")
    w("- `build_report.json` - per-layer sources (video + seconds), per-cue loudness, loop seam and varispeed tests.\n")
    w("## Sources (P40: no library sounds)\n")
    w("- **original** = cut here from the audio of JC's original Seedance 2.5 videos (`~/Desktop/BlenderProjects/"
      "RobotTransformation_ColorMatch/video/*.mp4` and `video/ultra/out/*.mp4`, 32 kHz AAC, read only) by time window; the windows "
      "are those of `~/RobotUltraBlender/sfx_orig/index.json` plus new ones (two servo whines that track the run and the dive, the "
      "landing slide). Every footstep, push-off, impact, landing, roll, scrape, lock, fold/unfold and ignition is original; the "
      "Epidemic layers of the previous build (servo, stinger, crackle, junkyard, scrape, drag, whoosh, turbine, whistle, jet pass, "
      "wind, city) are gone. Layers that replaced one are level-matched to it (`Tools/audio/film_layer_levels.json`).")
    w("- **generated** = ElevenLabs sound-effects API (`eleven_text_to_sound_v2`, loop mode for the beds) where the videos have "
      "nothing long or fitting: their longest steady jet passage is 3.2 s and there is no pass-by, free-fall bed or city bed. Jet idle, "
      "cruise, military and afterburner loops; the afterburner bloom; the sonic boom's body and echo; a close fly-by; wind and city beds.")
    w("- **synthesised** = numpy (owned): the sonic-boom double N-wave, surface crunches, water, air rush, robot idle hum.")
    w("- **original + generated** (P41) = the sonic boom's sharp double crack: each crack = an original impact's strike "
      "(impact_5, impact_1) + a generated boom strike (el_boomcrack_3, el_boomcrack_1) + an owned noise snap, shaped to a 0.6 ms "
      "rise and a ~30 ms crack, glued with the N-waves into one stack.")
    w("- **stack** = a pre-glued mix of original layers (the film soft-clipped the landing stem as one).\n")
    w("Transformation cues (P40, \"they sound like a Transformers movie\"): each fold/unfold layers three original cuts (the "
      "scenario's own cut + a heavy body + the 'ka-chunk-chunk' detail of transform_4 or transform_3) and each lock adds a high-passed "
      "original metal ring. `clarity()` makes them full and clear: rumble cut at 28 Hz, -3 dB at 230 Hz, +5 dB presence around 2.8 kHz, "
      "+3.5 dB air shelf, attack emphasis, light tanh density. Presence (2-6 kHz) went from 2-4 % of the energy to 10-13 %, and the "
      "cues sit 2-4 LU louder than before (the landing stays the loudest moment).\n")
    bc = demo.get("boom_check", {}) if demo else {}
    rc = rep.get("roll_chain_check", {})
    w("## P41 fixes (the P40 capture check)\n")
    w("- **Sonic boom on a phone.** The P40 boom was ~91 % sub-bass: above 250 Hz it was no louder than the afterburner bed. "
      "It now leads with a sharp double crack (250 Hz-6 kHz, 0.38 s apart) glued with the N-waves into one stack "
      "(P40's separate layers summed to +2.9 dBFS and the limiter cut the crack); the boom body/rumble sit 2 dB lower and the "
      f"boom ducks every bed including the afterburner. The cue is now {rep.get('sonic_boom_bands', {}).get('sub_below_250_pct')} % "
      f"sub / {rep.get('sonic_boom_bands', {}).get('mid_250_4k_pct')} % 250 Hz-4 kHz / "
      f"{rep.get('sonic_boom_bands', {}).get('high_above_4k_pct')} % above 4 kHz. In the demo each crack's 250 Hz-4 kHz energy "
      f"is **{bc.get('crack1_250_4k_over_bed_db')} / {bc.get('crack2_250_4k_over_bed_db')} dB over the afterburner bed** before the "
      f"boom (P40: +2.2 / +0.3 dB); phone proxy (high-pass 300 Hz): boom {bc.get('phone_hp300_boom_M_max')} vs afterburner "
      f"{bc.get('phone_hp300_afterburner_M_max')} LUFS momentary max (P40: -18.4 vs -15.1, the boom was quieter than the bed).")
    w("- **Roll chain.** The first roll plays the whole `roll` cue (speed term now max +1.8 dB); every REPEATED roll plays "
      "`roll_repeat` (a short tumble, 4 original variants rotating, + a short scrape on the hand-plant contact) at "
      "+6 log10(clamp(v, 20, 80) / 80) dB (rules.roll_chain). Check on the game's schedule (`Tools/audio/rollchain.py`, "
      "build_report.json `roll_chain_check`): " + "; ".join(
          f"{k} m/s: {v['repeats']} repeats, loudest moment at {v['loudest_at_s']} s (the landing), repeats "
          f"{v['landing_minus_repeats_lu']} LU under it" + (f", from the 2nd repeat on {v['landing_minus_from_2nd_lu']} LU under"
                                                              if v.get('landing_minus_from_2nd_lu') is not None else "")
          + (" PASS" if v["pass"] else " FAIL") for k, v in rc.items()) + ".\n")
    p4 = rep.get("p44_check", {})
    src44 = json.load(open(os.path.join(OUT, "generated", "SOURCES.json"))).get("p44", {})
    d44 = json.load(open(os.path.join(OUT, "demo_p44_report.json"))) if os.path.exists(os.path.join(OUT, "demo_p44_report.json")) else {}
    w("## P44 (SPEC_V3_P44 11.3: crash, punches, blaster, jet guns, missiles, enemies, roll R3)\n")
    w("- **Keys.** Crash (J9): `crash_impact`, `crash_unfold`, loop `crash_fall`, `crash_land`, `getup_back`. Rolls (J8): "
      "`roll_tuck` (R3, a repeat cue like `roll_repeat`; R2 mirror rolls use `roll_repeat`). Melee (J5): `punch_whoosh`, "
      "`punch_hit` (variants jab / cross / hook). Blaster (J5): `blaster_deploy`, `blaster_fire` (3 rotating), `blaster_impact`, "
      "`blaster_overheat`. Jet guns (J6): loops `jet_guns` / `jet_guns_distant`, `jet_guns_tail`, `gun_impact`. Missiles (J6 phase 2): "
      "`missile_launch`, loop `missile_seek`, `missile_lock`, `missile_hit`. Enemies (J7): `explosion_big`, `enemy_down`, "
      "`hit_taken`, `hitmarker`. When and how each plays (2D/3D, rotation, rate limits, ducks, the crash phases): `rules.p44`.")
    w("- **Sources, originals first.** Every impact, clank, scrape, servo, plant, roll and the launch ignition is cut from JC's "
      "videos (impact_1-5, lock_2-5, roll_2/4, wind_1-4, step_1-3, ignition_2/3, transform_7, the run/dive servo whines; wind_3 and "
      "ignition_3 are new windows from sfx_orig/index.json). Generated (ElevenLabs, `Tools/audio/gen_p44.py`) only where the videos "
      "have nothing: facade glass, the body scrape, punch whoosh/impact, plasma shots and hits, the vent hiss, the rotary cannon "
      f"loop/tail and impacts, the missile whoosh, explosions: {sum(1 for v in src44.get('generations', {}).values() if v.get('file'))} "
      f"takes used of {len(src44.get('generations', {}))} made, **{src44.get('credits_total')} credits** (prompts, credits, which "
      "layer uses each: `generated/SOURCES.json` \"p44\"). Owned synthesis: the plasma zap (a falling chirp that carries each shot on "
      "a phone: the generated shots are 73-97 % below 150 Hz), the hit/kill ticks, the lock and seeker tones.")
    w("- **Levels** (the landing moment stays the loudest player moment): " + "; ".join(
        f"{k} {v['value']} ({v['limit']}) {'PASS' if v['pass'] else 'FAIL'}" for k, v in p4.get("items", {}).items()) +
      f". Landing moment = {p4.get('landing_moment_M_max')} LUFS (the quietest of roll_chain_check's three speeds). "
      f"**p44_check {'PASS' if p4.get('pass') else 'FAIL'}.**")
    if d44:
        c = d44.get("checks", {})
        w(f"- **Demo** `demo_p44.wav` ({d44['duration_s']} s, the main demo's master gain + limiter, I {d44['I_lufs']} LUFS, TP "
          f"{d44['true_peak_dbtp']} dBTP): momentary max per section " + ", ".join(f"{k} {v['M_max_lufs']}" for k, v in d44["sections"].items())
          + f". Loudest player section: **{c.get('loudest_player_section')}** ({c.get('landing_minus_loudest_other_player_lu')} LU over "
          f"the next); the explosion 45 m away is {c.get('explosion_45m_minus_landing_lu')} LU over the landing (limit +3); roll types "
          f"{c.get('roll_types')} (1 = R1, 2 = R2 mirror, 3 = R3 tuck). {'PASS' if c.get('pass') else 'FAIL'}.")
    w("")
    p8 = rep.get("p48_check", {})
    src48 = json.load(open(os.path.join(OUT, "generated", "SOURCES.json"))).get("p48", {})
    d48 = json.load(open(os.path.join(OUT, "demo_p48_report.json"))) if os.path.exists(os.path.join(OUT, "demo_p48_report.json")) else {}
    w("## P48 (gun sounds: high-caliber shots, a heavy cannon, bullets hitting metal)\n")
    w("- **JC (P48):** \"gunshots should sound like high caliber rounds being shot, and then when it makes contact with the enemies, "
      "with the target of humanoid robots, it should sound like a bullet going and hitting metal.\"")
    w("- **Keys.** `blaster_fire` (the arm gun: a .50-cal / heavy single-shot cannon report, 6 variants; layer 2 = its outdoor "
      "slap-back + echo, a separate voice the game may fade under the next shot), loop `jet_guns` (a 30 mm-style cannon: 48 rounds "
      "on an exact 0.05 s grid = 20 rounds/s, 2.400 s) + `jet_guns_distant`, `jet_guns_tail` (last two rounds, echo, drive winding "
      "down), NEW `bullet_hit_metal` (a round on robot / jet armour: tang + inharmonic ring + low thud, odd variants ricochet; 8), "
      "`blaster_impact` (now a heavy bullet on concrete / ground; 4) and `gun_impact` (two 30 mm rounds into concrete; 4). "
      "When and how: `rules.p48`. Unchanged: `hit_taken`, `hitmarker`, `enemy_down`, `punch_*`, every movement / transformation cue.")
    used = [k for k, v in src48.get("generations", {}).items() if v.get("file")]
    w(f"- **Sources.** ElevenLabs (`Tools/audio/gen_p48.py`): {len(used)} takes used of {len(src48.get('generations', {}))} made, "
      f"**{src48.get('credits_total')} credits** (prompts, credits, use: `generated/SOURCES.json` \"p48\"); clipped runs in the takes "
      "restored first (p48_guns.declip). Owned synthesis (`Tools/audio/p48_guns.py`): the supersonic crack (N-wave + snap), the low "
      "bodies, the plate ring, the ricochet glide, the outdoor impulse response, the barrel drive, the debris grains. Mix gains per "
      "pick are solved for band-energy targets; measurements of every pick: build_report.json `p48_check.picks`.")
    if p8:
        w("- **Checks:** " + "; ".join(f"{k} {v['value']} ({v['limit']}) {'PASS' if v['pass'] else 'FAIL'}"
                                    for k, v in p8.get("items", {}).items()) + f". **p48_check {'PASS' if p8.get('pass') else 'FAIL'}.**")
    if d48:
        w(f"- **Demo** `demo_p48_guns.m4a` / `.wav` ({d48['duration_s']} s, I {d48['I_lufs']} LUFS, TP {d48['true_peak_dbtp']} dBTP), "
          "timetable `demo_p48_guns.txt`: " + "; ".join(f"{sc['t'][0]}-{sc['t'][1]} s {sc['what']}" for sc in d48["sections"]))
    w("")
    w("## Cues (key -> layers)\n")
    w("| cue | anchor | layer | file(s) | source (video + seconds, or generator) | class | delay s | gain dB | dur s |")
    w("|---|---|---|---|---|---|---|---|---|")
    for cue in CUE_KEYS:
        for j, (lay, d) in enumerate(zip(cues["events"][cue], rep["cues"][cue])):
            files = lay["wav"] if "variants" not in lay else f"{lay['variants'][0]} (+{len(lay['variants']) - 1} variants)"
            src = d.get("window") or d["source"]
            if klass(d["source"]) == "stack":
                src = "stack (see tag; layers in build_report.json)"
            anchor = (ANCHORS.get(cue, "its clip event (INTERFACES E)") if j == 0 else "")
            w(f"| {cue if j == 0 else ''} | {anchor} | {lay['tag']} | `{files}` | {src} | {klass(d['source'])} | "
              f"{lay['delay']:+.3f} | {lay['gain_db']:+.1f} | {d['dur_s']:.2f} |")
    w("\n## Cue loudness at gain (SFX bus, before the master)\n")
    w("| cue | momentary max LUFS | true peak dBTP | length s |")
    w("|---|---|---|---|")
    for cue, v in sorted(rep["cue_loudness"].items(), key=lambda kv: -(kv[1]["M_max_lufs"] or -99)):
        w(f"| {cue} | {v['M_max_lufs']} | {v['true_peak_dbtp']} | {v['dur_s']} |")
    w("\nThe landing is the loudest landing cue (film rule) and landing_heavy about 3 LU above it; the sonic boom sits between them.\n")
    w("## Loops\n")
    w("| key | file | length s | ch | made from | LUFS (file) | gain dB | LUFS at gain | level spread dB | seam | drive |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for k, v in cues["loops"].items():
        r = rep["loops"][v["wav"][:-4]]
        src = r.get("made_by", "") + (f" ({r['source']})" if r.get("source") else "")
        w(f"| {k} | `{v['wav']}` | {r['length_s']} | {r['channels']} | {src} | {v['lufs_file']} | {v['gain_db']:+.1f} | "
          f"{v['lufs_at_gain']} | {r.get('level_spread_p5_p95_db')} | {'pass' if r['seam']['pass'] else 'FAIL'} | {v['drive']} |")
    n_pass = sum(1 for r in rep["loops"].values() if r["seam"]["pass"])
    w(f"\nSeam test (on the written 16-bit file, two tiled copies): wrap sample jump <= the loop's 99th-percentile sample step, "
      "2nd difference at the seam <= its 99.9th percentile (no click), 100 ms RMS either side of the seam inside the loop's "
      f"p5-p95 window band +-1 dB (no level dip). {n_pass} of {len(rep['loops'])} pass. Generated loops: the API's own wrap is replaced "
      "by a 1 s equal-power crossfade, narrow generator whistles (2.5-12 kHz, > 8 dB over the local median) are notched circularly, "
      "and each loop is rotated so its seam sits in its steadiest stretch. Varispeed test (`pitch_test` in build_report.json): every "
      "jet loop played at 0.85 / 1.0 / 1.15 / 1.3x keeps its level spread, and a 4 s sweep 0.85 -> 1.3 stays within about +-1 dB "
      "of its median (afterburner +-2 dB: its crackle).\n")
    w("## Rules for cpp / ue_content (cues.json `rules`)\n")
    for k, v in cues["rules"].items():
        w(f"- `{k}`: {json.dumps(v) if not isinstance(v, str) else v}")
    if demo:
        tl = demo.get("timeline_s", {})
        w("\n## Demo (`demo_sequence.wav`, built from cues.json alone)\n")
        w(f"{demo['duration_s']} s stereo: idle, run, ack + push-off + fold + lock + ignition ({tl.get('ignite')} s), cruise, military "
          f"boost, AFTERBURNER ({tl.get('afterburner')} s, 200 -> 400 m/s), SONIC BOOM at Mach 1 ({tl.get('mach1_sonic_boom')} s), "
          f"afterburner off, cruise, the unfold at 120 m/s with no brake ({tl.get('press_unfold')} s), fall, landing + a ROLL CHAIN of "
          f"{len(tl.get('rolls', []))} rolls ({tl.get('rolls')}), get-up ({tl.get('getup')} s), run.\n")
        w(f"- Integrated **{demo['I_lufs']} LUFS**, true peak **{demo['true_peak_dbtp']} dBTP**, LRA {demo['LRA_lu']} LU, "
          f"sample peak {demo['sample_peak_dbfs']} dBFS; master gain {demo['master_gain_db']:+.1f} dB into a -1.3 dBTP "
          f"look-ahead limiter (max reduction {abs(demo['limiter_max_gain_reduction_db']):.1f} dB).")
        w(f"- Loudest section: **{demo['loudest_section']}**.\n")
        w("| section | t s | momentary max LUFS |")
        w("|---|---|---|")
        for k, v in demo["sections"].items():
            w(f"| {k} | {v['t'][0]}-{v['t'][1]} | {v['M_max_lufs']} |")
    open(os.path.join(OUT, "README.md"), "w").write("\n".join(L_) + "\n")


CUE_KEYS = ["footstep_hard", "footstep_soft", "footstep_snow", "footstep_water", "pushoff_ground", "pushoff_roof", "jump",
            "ack_fold", "fold_ground", "fold_air", "lock_ground", "lock_air", "ignite_ground", "ignite_air", "ack_unfold",
            "airbrake", "unfold", "unfold_lock", "engine_cut", "landing", "landing_heavy", "landing_light", "splash", "roll",
            "roll_repeat", "roll_contact", "skid_scrape", "getup", "wall_hit", "flyby", "afterburner_ignite", "sonic_boom"]
CUE_KEYS += list(P44_CUES)                                  # P44 (SPEC_V3_P44 11.3)
CUE_KEYS += list(P48_CUES)                                  # P48 (bullet_hit_metal)

if __name__ == "__main__":
    main()
