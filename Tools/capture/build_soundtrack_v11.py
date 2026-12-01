#!/usr/bin/env python3
"""Offline soundtrack for rendered bot takes, P48 version (p48_audio_int, crash round, v11 takes). On top of v7 (below):
  * the game's cue log (`<take>_cues.csv` next to the take CSV, written by URJAudioComponent when -rjlog= is set: every cue of
    EVERY character + the enemies' loops every 0.1 s, with world position, distance to the listener = the player camera, volume
    dB and the trigger's random pitch). Without it the build behaves exactly as v7.
    - enemy cues (blaster_fire at -3 dB, jet_guns loop + jet_guns_tail, their metal hits on the player, punches, explosions ...)
      play at their distance: the game's ATT_RJ model (inner 25 m, then -60 dB linear in dB over 400 m) + rules.air_absorption_lpf_hz;
    - world-point cues of the player (`at`: blaster_impact, gun_impact, bullet_hit_metal, punch_hit) come from the log at their
      distance instead of the CSV `cues` column (which carries them at the player's position);
    - player cues the CSV row missed (cues played by other actors' ticks, e.g. hit_taken from an enemy's shot) come from the log;
      the v7 injections of hit_taken (HP drops) and explosion_big (kills) are then off (the log has the real triggers);
    - every trigger's logged random pitch (rules.p48.runtime.pitch_spread) is applied, one factor for all its layers;
    - echo duck (rules.p48.runtime.echo_duck_keys): a shooter's next blaster_fire fades its previous echo layer over 0.03 s;
    - the log's clock (world seconds) is aligned to the CSV `t` by the median offset of the player cues found in both.
  Usage as v7: build_soundtrack_v11.py <out.wav> --seg <take.csv> <t0> <dur> [--seg ...] [--report out.json] [--nolog]

v7 (p44_capture): Was: P41 version (p41_capture). build_soundtrack_v5.py moved to the CURRENT
SourceArt/audio/cues.json (P41: roll_repeat, the reworked sonic_boom) and to the game's own runtime mixer (P41 C++):

  * event layers: every cue key in the CSV `cues` column plays its layers at event_t + delay with gain_db plus the trigger's
    extra dB the game logged in the CSV `cue_db` column (landing impact scale, first roll speed_db, repeat dB); variants rotate
    per key as before; lock_near_ignite as before;
  * the touchdown of a landing roll (`landing` + `roll` on one row): layers on CLIP time through the logged clip_t trace (the
    roll clip runs at up to 8x from a fast touchdown), as RJCharacter::TickEvents plays them; a layer the clip never reaches
    before the chain's first jump back is dropped (the game skips the touchdown layers on a repeat);
  * `roll_repeat` (each repeated roll): layers at jump + max(delay - 0.245, 0) / 1.4 (RepeatRollT0 = LoopStart - 0.245, roll rate
    1.4; Tools/audio/rollchain.py), variant k = roll_n (the game's RollCount: 1, 2, 3, 0, ...);
  * `sonic_boom` 2D; the boom ducks EVERY loop (jet_afterburner included) by rules.sonic_boom duck_beds_db, hold, release
    (URJAudioComponent::Duck / DuckGain);
  * loops = ARJCharacter::TickLoops (P41) per CSV frame: jet_afterburner linear fades + pitch by speed 200 -> 400 m/s, jet_roar /
    jet_roar_bright lerped to 0.3 / 0.6 under it, engine_sub +3 dB by its fade, jet_idle (brake 0.9, neutral 0.35 -> 0.1 from
    cruise to 200 m/s, boost 0, fold spool 0.6, unfold wind-down, eased at 6/s), turbine_whine, whistle_high, jetbed_original,
    air_rush, wind_fall, walk_servo, robot_idle_hum, city_street (by AGL), wind_gusts_high (by height), each x the loop's
    gain_db x the boom duck; a loop starts at its file's start when it first sounds; no Doppler, no 3D attenuation (not logged);
  * several takes can be joined with hard picture cuts (--seg, as v5);
  * master: one gain to -16 LUFS integrated, then a look-ahead limiter (ceiling -2.6 dB so the AAC lands <= -1 dBTP).

Usage: build_soundtrack_v6.py <out.wav> --seg <take.csv> <t0> <dur> [--seg ...] [--report out.json]
Reads Tools/audio/audiolib.py and SourceArt/audio (never writes there)."""
import argparse, csv, json, math, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Tools", "audio"))
import audiolib as A  # noqa: E402
from audiolib import SR  # noqa: E402

AUD = os.path.join(ROOT, "SourceArt", "audio")
CUES = json.load(open(os.path.join(AUD, "cues.json")))
EV, LP, RU = CUES["events"], CUES["loops"], CUES["rules"]
JET_CRUISE, JET_MAX = 70.0, 180.0          # URJTuning JetCruise / JetMaxSpeed (m/s)
ROLL_RATE, REPEAT_T0_DELAY = 1.4, 0.245    # rollchain.py: RATE_ROLL, FIRST_DELAY

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--seg", nargs=3, action="append", required=True, metavar=("CSV", "T0", "DUR"))
ap.add_argument("--report")
ap.add_argument("--ceiling", type=float, default=-2.6)
ap.add_argument("--only", default="", help="diagnostics: comma list of cue keys / loop keys to keep (others muted); 'events' or 'loops' keep a whole group")
ap.add_argument("--gain", type=float, default=None, help="diagnostics: fixed master gain dB (no loudness normalisation)")
ap.add_argument("--nolog", action="store_true", help="ignore the cue logs (= v7 behaviour)")
args = ap.parse_args()
ONLY = set(k for k in args.only.split(",") if k)

# ------------------------------------------------------------------ rows of all segments on the video timeline
NUM = ("t", "mode", "spd", "spd_h", "vz", "agl", "cz", "boost", "brake", "ab", "seg", "clip_t", "roll_n", "stages", "thr", "fire", "cph")
cols = {k: [] for k in NUM}
cues_col, cuedb_col, clip_col = [], [], []
segs = []
off = 0.0
RAWCUES = []   # per segment: [(raw t, [cue keys])] of every CSV row (cue-log alignment)
for si, (path, t0s, durs) in enumerate(args.seg):
    t0, dur = float(t0s), float(durs)
    RAWCUES.append([])
    for r in csv.DictReader(open(path)):
        RAWCUES[-1].append((float(r["t"]), (r.get("cues") or "").replace(";", " ").split()))
        tv = float(r["t"]) - t0
        if tv < -1.0 or tv > dur + 0.02:
            continue
        cols["t"].append(tv + off); cols["mode"].append(int(r["mode"]))
        cols["spd"].append(float(r["speed"]) / 100); cols["spd_h"].append(float(r["speed_h"]) / 100)
        cols["vz"].append(float(r["vz"]) / 100); cols["agl"].append(float(r["agl"]) / 100); cols["cz"].append(float(r["cz"]) / 100)
        cols["boost"].append(float(r["in_boost"])); cols["brake"].append(float(r["in_brake"]))
        cols["ab"].append(float(r.get("ab") or 0)); cols["seg"].append(si)
        cols["clip_t"].append(float(r.get("clip_t") or 0)); cols["roll_n"].append(int(float(r.get("roll_n") or 0)))
        cols["stages"].append(int(float(r.get("stages") or 0)))
        cols["thr"].append(float(r["throttle"]) if r.get("throttle") not in (None, "") else -1.0)
        cols["fire"].append(float(r.get("fire") or 0)); cols["cph"].append(int(float(r.get("crash_phase") or 0)))
        clip_col.append(r.get("clip", ""))
        inside = 0 <= tv <= dur
        cues_col.append(r["cues"] if inside else "")
        cuedb_col.append(r.get("cue_db", "") if inside else "")
    segs.append((off, off + dur, path, t0))
    off += dur
for k in cols:
    cols[k] = np.array(cols[k])
t, mode, spd, spd_h, vz, agl, cz = (cols[k] for k in ("t", "mode", "spd", "spd_h", "vz", "agl", "cz"))
boost, brake, abcol, segi, clip_t, roll_n, stages = (cols[k] for k in ("boost", "brake", "ab", "seg", "clip_t", "roll_n", "stages"))
thr_col, fire_col, cph = cols["thr"], cols["fire"], cols["cph"]
DUR = off
N = int(round(DUR * SR))
T = np.arange(N) / SR
mix = np.zeros((N, 2))
_w = {}
LOG = []


def wav(name):
    if name not in _w:
        _w[name] = A.read_wav(os.path.join(AUD, "wav", name))[0]
    return _w[name]


def put(buf, x, t0, gain_db=0.0):
    x = x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)
    i = int(round(t0 * SR))
    a, b = max(0, i), min(N, i + len(x))
    if b > a:
        buf[a:b] += x[a - i:b - i] * A.undb(gain_db)


def clip_onset(row, target):
    """world time at which the clip of `row` reaches clip time `target` (same clip instance: same clip name, clip_t never
    jumping back), interpolated between rows; None if it never does (the chain jumped back or the clip changed first)"""
    i0 = row
    while i0 > 0 and clip_col[i0 - 1] == clip_col[row] and clip_t[i0 - 1] <= clip_t[i0] + 1e-6 and segi[i0 - 1] == segi[row]:
        i0 -= 1
    if target <= clip_t[i0]:
        return float(t[i0])
    i = i0
    while i + 1 < len(t) and clip_col[i + 1] == clip_col[row] and clip_t[i + 1] >= clip_t[i] - 1e-6 and segi[i + 1] == segi[row]:
        if clip_t[i + 1] >= target:
            a, b = clip_t[i], clip_t[i + 1]
            f = (target - a) / (b - a) if b > a else 1.0
            return float(t[i] + f * (t[i + 1] - t[i]))
        i += 1
    return None


# ------------------------------------------------------------------ event cues
events = []   # (t, key, seg, row, extra_db_from_game)
for ri, (ti, c, cd, s) in enumerate(zip(t, cues_col, cuedb_col, segi)):
    dbs = {}
    for tok in cd.split():
        if "@" in tok:
            k_, v_ = tok.rsplit("@", 1)
            dbs.setdefault(k_, []).append(float(v_))
    used = {}
    for key in c.replace(";", " ").split():
        j = used.get(key, 0); used[key] = j + 1
        lst = dbs.get(key, [])
        events.append((float(ti), key, int(s), ri, lst[j] if j < len(lst) else 0.0, 1.0, None, "player"))
# ------------------------------------------------------------------ P48: the game's cue log (<take>_cues.csv)
P48RT = RU.get("p48", {}).get("runtime", {})
AT_KEYS = {"blaster_impact", "gun_impact", "bullet_hit_metal", "punch_hit"}   # PlayCueAt keys (world points)
ATT_INNER_M, ATT_FALLOFF_M, ATT_MAX_DB = 25.0, 400.0, -60.0                  # ATT_RJ (import_audio.py; UE NaturalSound default)


def att_db(dist):
    """ATT_RJ: 0 dB inside 25 m, then linear in dB to -60 dB at 25 + 400 m (EAttenuationDistanceModel::NaturalSound)"""
    return ATT_MAX_DB * min(max((dist - ATT_INNER_M) / ATT_FALLOFF_M, 0.0), 1.0)


def nearest_row(tv):
    return int(min(max(np.searchsorted(t, tv), 0), len(t) - 1))


HAVE_LOG = []
LOGSTAT = []
ENEMY_LOOPS = []   # (owner, key, [(t_video, vol_db, pitch, dist_m)])
for si, (path, t0s, durs) in enumerate(args.seg):
    t0, dur = float(t0s), float(durs)
    a_, b_ = segs[si][0], segs[si][1]
    lp_ = os.path.splitext(path)[0] + "_cues.csv"
    if args.nolog or not os.path.exists(lp_):
        HAVE_LOG.append(False); LOGSTAT.append({"seg": si, "cue_log": None}); continue
    HAVE_LOG.append(True)
    rows = [r for r in csv.DictReader(open(lp_))]
    # clock: CSV t (game mode) - log t (world seconds), median over the player's cues found in both
    diffs = []
    csv_by_key = {}
    for tr, ks in RAWCUES[si]:
        for k_ in ks:
            csv_by_key.setdefault(k_, []).append(tr)
    for r in rows:
        if r["player"] == "1" and r["src"] in ("self", "2d", "in") and r["key"] in csv_by_key:
            ts = float(r["t"]); arr = np.array(csv_by_key[r["key"]])
            d_ = arr - ts; j_ = int(np.argmin(np.abs(d_)))
            if abs(d_[j_]) < 0.5:
                diffs.append(float(d_[j_]))
    clk = float(np.median(diffs)) if diffs else 0.0
    # the player's CSV events of this segment (for matching) and its world-point keys (from the log instead)
    seg_ev = [i for i, e in enumerate(events) if e[2] == si]
    drop = set(i for i in seg_ev if events[i][1] in AT_KEYS)
    used_ev = set()
    added = {"enemy": 0, "player_at": 0, "player_missed": 0, "pitched": 0}
    loops_ = {}
    for r in rows:
        key, src = r["key"], r["src"]
        tv = float(r["t"]) + clk - t0 + a_
        if not (a_ <= tv <= b_):
            continue
        vdb, pf, dist = float(r["vol_db"]), float(r["pitch"]), float(r["dist_m"])
        player = r["player"] == "1"
        if src == "loop":
            if not player:
                loops_.setdefault((r["owner"], key), []).append((tv, vdb, pf, dist))
            continue
        if player and src != "at":
            # a player cue: the CSV has it (take its pitch) or the CSV row missed it (add it)
            best, bd = None, 0.06
            for i in seg_ev:
                e = events[i]
                if i not in used_ev and i not in drop and e[1] == key and abs(e[0] - tv) < bd:
                    best, bd = i, abs(e[0] - tv)
            if best is not None:
                used_ev.add(best)
                e = events[best]
                events[best] = (e[0], e[1], e[2], e[3], e[4], pf, None, "player"); added["pitched"] += 1
            else:
                events.append((tv, key, si, nearest_row(tv), vdb, pf, None, "player")); added["player_missed"] += 1
            continue
        # enemy cues and every world-point cue: at their distance from the listener
        lp_hz = 18000.0 * math.exp(-dist / 350.0)
        events.append((tv, key, si, nearest_row(tv), vdb + att_db(dist), pf, lp_hz if lp_hz < 16000 else None,
                       "player" if player else r["owner"]))
        added["player_at" if player else "enemy"] += 1
    events[:] = [e for i, e in enumerate(events) if i not in drop]
    for (ow, key), lst in loops_.items():
        ENEMY_LOOPS.append((ow, key, lst))
    LOGSTAT.append({"seg": si, "cue_log": lp_, "rows": len(rows), "clock_offset_s": round(clk, 4), "clock_pairs": len(diffs),
                    "csv_at_events_dropped": len(drop), **added, "enemy_loops": {f"{o}:{k}": len(l) for (o, k), l in loops_.items()}})
# P44: the crash touchdown (RJCharacterCrash.cpp CrashTouchdown) calls PlayCueKey("crash_land") but a building crash's CSV
# row does not carry the cue (the knockdown's does): inject crash_land at the first phase-4 row after phase 3 when no
# crash_land is logged within 0.3 s, at rules.p44.crash.land's 20*log10(clamp(vz, 10, 45) / 45) dB (vz from the last fall row)
INJECTED = []
for ri in range(1, len(t)):
    if cph[ri] == 4 and cph[ri - 1] == 3 and segi[ri] == segi[ri - 1] and cues_col[ri] is not None:
        if not any(e[1] == "crash_land" and abs(e[0] - t[ri]) < 0.3 for e in events) and 0 <= t[ri] - segs[segi[ri]][0] <= segs[segi[ri]][1] - segs[segi[ri]][0]:
            vzf = abs(float(vz[ri - 1]))
            events.append((float(t[ri]), "crash_land", int(segi[ri]), ri, 20 * math.log10(min(max(vzf, 10.0), 45.0) / 45.0), 1.0, None, "player"))
            INJECTED.append(round(float(t[ri]), 3))
# P44 cues the game plays WITHOUT a CSV cue entry (RJCombatComponent.cpp: Audio->PlayCue("hit_taken", 0.8) on the player;
# the dying enemy's PlayCueKey("explosion_big") is on the enemy, which has no CSV row): hit_taken at every HP drop
# (0.8 -> -1.9 dB, at most one per 0.1 s), explosion_big at every logged `kill` (distance not logged: -6 dB on foot,
# -14 dB when the player is a jet, i.e. a kill hundreds of metres away)
hp_col = []
for path, t0s, durs in args.seg:
    t0_, dur_ = float(t0s), float(durs)
    for r in csv.DictReader(open(path)):
        tv = float(r["t"]) - t0_
        if -1.0 <= tv <= dur_ + 0.02:
            hp_col.append((float(r.get("hp") or 0), "kill" in (r.get("events") or "").split()))
last_ht = -9.0
for ri in range(1, len(t)):
    if segi[ri] != segi[ri - 1] or not (segs[segi[ri]][0] <= t[ri] <= segs[segi[ri]][1]):
        continue
    if hp_col[ri][0] < hp_col[ri - 1][0] - 0.5 and t[ri] - last_ht > 0.1:
        if not HAVE_LOG[segi[ri]]:
            events.append((float(t[ri]), "hit_taken", int(segi[ri]), ri, -1.9, 1.0, None, "player")); INJECTED.append(("hit_taken", round(float(t[ri]), 3))); last_ht = t[ri]
    if hp_col[ri][1]:
        if not HAVE_LOG[segi[ri]]:
            events.append((float(t[ri]), "explosion_big", int(segi[ri]), ri, -14.0 if mode[ri] in (3, 4) else -6.0, 1.0, None, "player")); INJECTED.append(("explosion_big", round(float(t[ri]), 3)))
events.sort(key=lambda e: e[0])
ign_times = [e[0] for e in events if e[1].startswith("ignite")]
boom_times = [e[0] for e in events if e[1] == "sonic_boom"]
unknown = set()
count = {}
dropped = []
segbuf = [np.zeros((N, 2)) for _ in segs]
ECHO_KEYS = set(P48RT.get("echo_duck_keys", [])) if any(HAVE_LOG) else set()
ECHO_FADE = float(P48RT.get("echo_duck_fade_s", 0.03))
next_same = {}   # event index -> the time of the same owner's next trigger of the same key (echo duck)
_last = {}
for i_ in range(len(events) - 1, -1, -1):
    e = events[i_]
    if e[1] in ECHO_KEYS:
        next_same[i_] = _last.get((e[7], e[1]))
        _last[(e[7], e[1])] = e[0]
for ei, (ti, key, s, ri, gdb, pf, lp_hz, owner) in enumerate(events):
    if key not in EV:
        unknown.add(key); continue
    if ONLY and key not in ONLY and "events" not in ONLY:
        continue
    k = count.get(key, 0); count[key] = k + 1
    extra, skip_tag = gdb, None
    if key.startswith("lock") and any(0 <= it - ti <= RU["lock_near_ignite"]["within_s"] for it in ign_times):
        extra += RU["lock_near_ignite"]["gain_db"]; skip_tag = RU["lock_near_ignite"]["skip_layer_tags_containing"]
    row_keys = cues_col[ri].split()
    on_clip = mode[ri] == 7 and key in ("landing", "landing_heavy", "landing_light", "roll") and "roll" in row_keys
    for lay in EV[key]:
        if skip_tag and skip_tag in lay.get("tag", ""):
            continue
        names = lay.get("variants", [lay["wav"]])
        kk = int(roll_n[ri]) if key in ("roll_repeat", "roll_tuck") else k
        x = wav(names[kk % len(names)])
        p = lay.get("pitch", 1.0) * pf
        if abs(p - 1.0) > 1e-3 and x.ndim == 1:
            x = A.resample_tv(x, np.full(int((len(x) - 2) / p), p))
        if lp_hz:
            x = A.fft_filter(x, None, lp_hz, 2)
        if key in ("roll_repeat", "roll_tuck"):
            at = ti + max(lay["delay"] - REPEAT_T0_DELAY, 0.0) / ROLL_RATE
        elif on_clip:
            at = clip_onset(ri, max(clip_t[ri] + lay["delay"], 0.0))
            if at is None:
                dropped.append((round(ti, 3), key, lay.get("tag", "")[:40])); continue
        else:
            at = ti + lay["delay"]
        nx = next_same.get(ei)
        if lay["delay"] > 0 and nx is not None and nx < at + len(x) / SR:      # P48 echo duck: faded by the next trigger
            x = x.copy(); i0 = max(int((nx - at) * SR), 0); nf = max(int(ECHO_FADE * SR), 1)
            x[i0:i0 + nf] *= np.linspace(1, 0, len(x[i0:i0 + nf])); x[i0 + nf:] = 0
        put(segbuf[s], x, at, lay["gain_db"] + extra)
    LOG.append((round(ti, 3), key, round(extra, 1), round(pf, 4), owner))
for s, (a, b, _, _) in enumerate(segs):
    w = np.interp(T, [a - 1e-3, a, b, b + 0.3], [0, 1, 1, 0]) if s else np.interp(T, [b, b + 0.3], [1, 0])
    mix += segbuf[s] * w[:, None]

# ------------------------------------------------------------------ loops: ARJCharacter::TickLoops per CSV frame (linear volumes)
cut = np.r_[True, segi[1:] != segi[:-1]]
nR = len(t)
throttle_live = np.zeros(nR, bool)   # Fold: after the ignition (FoldIgniteT); Jet: always
live = False
for i in range(nR):
    if cut[i]:
        live = mode[i] in (3, 4)
    if mode[i] == 2:
        if any(k.startswith("ignite") for k in cues_col[i].split()):
            live = True
    elif mode[i] in (3, 4):
        live = True
    else:
        live = False
    throttle_live[i] = live
bJet = np.isin(mode, [3, 4]) | ((mode == 2) & throttle_live)
bFall = np.isin(mode, [5, 6])
Thr = np.where(thr_col >= 0, np.clip(thr_col, 0, 1), np.where(boost > 0.5, 1.0, np.where(brake > 0.5, 0.15, 0.5)))
V = spd
ab_vol = np.zeros(nR); jet_idle = np.zeros(nR)
fi, fo = max(RU["afterburner"]["fade_in_s"], 0.01), max(RU["afterburner"]["fade_out_s"], 0.01)
av = 0.0; iv = 0.0
jet_visible = (stages & 16) > 0
for i in range(nR):
    dt = (t[i] - t[i - 1]) if i and not cut[i] else 1 / 60
    if cut[i]:
        av = float(bJet[i] and abcol[i] > 0.5)
    av = min(av + dt / fi, 1.0) if (bJet[i] and abcol[i] > 0.5) else max(av - dt / fo, 0.0)
    ab_vol[i] = av
    tgt = 0.0
    if mode[i] == 3 and throttle_live[i]:
        tgt = 0.9 if brake[i] > 0.5 else (0.0 if boost[i] > 0.5 else float(np.interp(V[i], [JET_CRUISE, JET_MAX], [0.35, 0.1])))
    elif mode[i] == 4:
        tgt = 0.9
    elif mode[i] == 2 and not throttle_live[i] and jet_visible[i]:
        tgt = 0.6
    elif mode[i] == 5 and jet_visible[i]:
        tgt = 0.7 * 0.5   # winding down through the unfold (0.7 x (1 - ModeTime / UnfoldSoloT), mean over the solo time)
    if cut[i]:
        iv = tgt
    iv += (tgt - iv) * min(dt * 6.0, 1.0)
    jet_idle[i] = iv
p0, p1 = RU["engine_pitch"]
pitch = p0 + (p1 - p0) * np.clip(0.5 * Thr + 0.5 * V / JET_MAX, 0, 1)
a0, a1 = RU["afterburner_pitch"]
ab_pitch = a0 + (a1 - a0) * np.clip((V - 200) / 200, 0, 1)
roarN = np.where(bJet, 0.6 + 0.4 * Thr, 0.0)
brightN = np.where(bJet, np.clip((V - JET_CRUISE) / (JET_MAX - JET_CRUISE), 0, 1), 0.0)
vg = spd_h
crashing = (mode == 8) & np.isin(cph, [1, 2, 3])
robot = ~bJet & ~bFall & ~crashing & (mode != 9)
# jet_guns: the jet fires (fire column) after the 0.12 s spin-up
guns = np.zeros(nR); gt = 0.0
for i in range(nR):
    dt = (t[i] - t[i - 1]) if i and not cut[i] else 1 / 60
    gt = gt + dt if (fire_col[i] > 0.05 and mode[i] in (3, 4)) else 0.0
    guns[i] = 1.0 if gt >= 0.12 else 0.0
crash_fall_v = np.where((mode == 8) & (cph == 3), np.clip(V, 15, 45) / 45.0, 0.0)
vol = {
    "jet_afterburner": ab_vol,
    "jet_roar": roarN + (np.where(bJet, 0.3, 0.0) - roarN) * ab_vol,
    "jet_roar_bright": brightN + (np.where(bJet, 0.6, 0.0) - brightN) * ab_vol,
    "jet_idle": jet_idle,
    "turbine_whine": np.where(bJet, 0.5, np.where(mode == 4, 0.3, 0.0)),
    "whistle_idle": np.where(mode == 4, 0.7, 0.0),
    "wind_fall": np.where(bFall, np.clip(V / 30.0, 0, 1), 0.0),
    "air_rush": np.where(bJet, np.clip((V - 30.0) / 150.0, 0, 1), 0.0),
    "whistle_high": np.where(bJet, np.clip((V - 60.0) / 100.0, 0, 1) * 0.6, 0.0),
    "engine_sub": np.where(bJet, 0.5 + 0.5 * Thr, 0.0) * 10 ** (3.0 * ab_vol / 20),
    "jetbed_original": np.where(bJet, 0.35, 0.0),
    "walk_servo": np.where((mode == 0) & (vg > 0.5) & (vg < 9.0), 0.5, 0.0),
    "robot_idle_hum": np.where(robot, 0.4, 0.0),
    "city_street": np.clip(1 - agl / 150.0, 0, 1) * 0.5,
    "wind_gusts_high": np.clip((cz - 300.0) / 600.0, 0, 1),
    "jet_guns": guns,
    "crash_fall": crash_fall_v,
}
# rules.p44.crash: every jet loop fades out over 0.25 s from the impact (linear), crash_fall fades in 0.3 s / out 0.15 s
JETLOOPS = ("jet_afterburner", "jet_roar", "jet_roar_bright", "jet_idle", "turbine_whine", "whistle_high", "whistle_idle", "engine_sub", "jetbed_original", "air_rush", "jet_guns")
for key in JETLOOPS:
    v = vol[key].astype(float).copy()
    for i in range(1, nR):
        if mode[i] == 8 and not cut[i]:
            v[i] = max(v[i], v[i - 1] - (t[i] - t[i - 1]) / 0.25)
    vol[key] = v
v = vol["crash_fall"].copy(); s_ = 0.0
for i in range(nR):
    dt = (t[i] - t[i - 1]) if i and not cut[i] else 1 / 60
    s_ = min(s_ + dt / 0.3, 1.0) if v[i] > 0 else max(s_ - dt / 0.15, 0.0)
    v[i] = s_ * (v[i] if v[i] > 0 else (v[i - 1] if i else 0))
vol["crash_fall"] = v
rates = {k: pitch for k in ("jet_roar", "jet_roar_bright", "turbine_whine", "whistle_high", "engine_sub", "jetbed_original")}
rates["jet_afterburner"] = ab_pitch
rates["jet_idle"] = np.full(nR, p0)
rates["wind_fall"] = 0.9 + V / 200.0
sb = RU["sonic_boom"]
duck_db = np.zeros(N)
for bt in boom_times:
    d = np.interp(T, [bt - 1e-3, bt, bt + sb["duck_hold_s"], bt + sb["duck_hold_s"] + sb["duck_release_s"]],
                  [0, sb["duck_beds_db"], sb["duck_beds_db"], 0])
    duck_db = np.minimum(duck_db, d)
for et, ek, *_ in events:
    if ek in ("crash_impact", "crash_land"):
        dd, h, r_ = (-6.0, 0.3, 0.8) if ek == "crash_impact" else (-4.0, 0.2, 0.5)
        duck_db = np.minimum(duck_db, np.interp(T, [et - 1e-3, et, et + h, et + h + r_], [0, dd, dd, 0]))
duck = A.undb(duck_db)
loop_peak = {}
for key, v in vol.items():
    if key not in LP or v.max() < 1e-3 or (ONLY and key not in ONLY and "loops" not in ONLY):
        continue
    gs = np.interp(T, t, v) * A.undb(LP[key]["gain_db"]) * duck
    loop_peak[key] = round(float(A.db(gs.max())), 1)
    x = wav(LP[key]["wav"]); x = x if x.ndim == 2 else x[:, None]
    n = len(x)
    rate = np.interp(T, t, np.clip(rates.get(key, np.ones(nR)), 0.2, 4.0))
    first = int(np.argmax(np.interp(T, t, (v > 1e-3).astype(float)) > 0.5))
    rate[:first] = 0.0                       # the loop starts at its file's start when it first sounds (SetLoop -> Play)
    pos = np.concatenate([[0.0], np.cumsum(rate[:-1])]) % n
    i = pos.astype(np.int64); fr = (pos - i)[:, None]
    y = (x[i] * (1 - fr) + x[(i + 1) % n] * fr) * gs[:, None]
    if y.shape[1] == 1:
        y = np.repeat(y, 2, 1)
    mix += y

# ------------------------------------------------------------------ P48: the enemies' loops from the cue log (rows every 0.1 s)
ENEMY_LOOP_REP = []
for ow, key, lst in ENEMY_LOOPS:
    if key not in LP or (ONLY and key not in ONLY and "loops" not in ONLY):
        continue
    lst.sort()
    runs, cur = [], [lst[0]]
    for row in lst[1:]:
        if row[0] - cur[-1][0] <= 0.25:
            cur.append(row)
        else:
            runs.append(cur)
            cur = [row]
    runs.append(cur)
    x = wav(LP[key]["wav"]); x = x if x.ndim == 1 else x.mean(1)
    for run in runs:
        ta, tb = run[0][0], run[-1][0] + 0.1
        n = int((tb - ta) * SR)
        if n <= 0:
            continue
        tt = ta + np.arange(n) / SR
        g = np.interp(tt, [r_[0] for r_ in run], [r_[1] + att_db(r_[3]) for r_ in run]) + LP[key]["gain_db"]
        rate = float(np.clip(np.median([r_[2] for r_ in run]), 0.2, 4.0))
        pos = (np.arange(n) * rate) % len(x)
        y = x[pos.astype(np.int64)] * A.undb(g)
        dmed = float(np.median([r_[3] for r_ in run]))
        lpf = 18000.0 * math.exp(-dmed / 350.0)
        if lpf < 16000:
            y = A.fft_filter(y, None, lpf, 2)
        e_ = np.ones(n); fi_, fo_ = min(int(0.04 * SR), n), min(int(0.03 * SR), n)
        e_[:fi_] = np.linspace(0, 1, fi_); e_[n - fo_:] *= np.linspace(1, 0, fo_)
        put(mix, y * e_, ta)
        ENEMY_LOOP_REP.append({"owner": ow, "key": key, "from": round(ta, 2), "to": round(tb, 2), "median_dist_m": round(dmed, 1),
                               "peak_gain_db": round(float(g.max()), 1)})

# ------------------------------------------------------------------ master: -16 LUFS, -1 dBTP
raw = mix.copy()
m0 = A.ebur128(raw)
target = RU["master"]["target_lufs"]
gain = target - m0["I"] if args.gain is None else args.gain
for _ in range(5):
    out, gr = A.lookahead_limiter(raw * A.undb(gain), ceiling_db=args.ceiling)
    m = A.ebur128(out)
    if args.gain is not None or abs(m["I"] - target) <= 0.15:
        break
    gain += target - m["I"]
fade = np.interp(T, [0, 0.3, DUR - 1.0, DUR], [0, 1, 1, 0])
out = out * fade[:, None]
A.write_wav(args.out, out, seed=7)
y16, _ = A.read_wav(args.out)
mf = A.ebur128(y16, keep_frames=True)
frm = np.array(mf["frames"]) if mf.get("frames") else np.zeros((0, 2))
loudest = None
if len(frm):
    k = int(np.argmax(frm[:, 1])); loudest = [round(float(frm[k, 0]), 2), round(float(frm[k, 1]), 1)]
rep = {"segments": [{"csv": p, "t0": t0, "video_from": a, "video_to": b} for a, b, p, t0 in segs], "out": args.out, "dur": DUR,
       "integrated_lufs": mf["I"], "true_peak_dbtp": mf["TP"], "lra": mf["LRA"], "master_gain_db": round(gain, 2),
       "momentary_max_at": loudest, "loop_peak_gain_db": loop_peak, "events": LOG, "unknown_cue_keys": sorted(unknown), "injected": INJECTED, "dropped_layers": dropped,
       "cue_logs": LOGSTAT, "enemy_loops": ENEMY_LOOP_REP,
       "event_counts": {k_: sum(1 for e in LOG if e[1] == k_) for k_ in sorted(set(e[1] for e in LOG))},
       "enemy_event_counts": {k_: sum(1 for e in LOG if e[1] == k_ and e[4] != "player") for k_ in sorted(set(e[1] for e in LOG if e[4] != "player"))}}
if args.report:
    json.dump(rep, open(args.report, "w"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k not in ("events", "enemy_loops")}), f"events={len(LOG)}", f"enemy_loop_runs={len(ENEMY_LOOP_REP)}")
