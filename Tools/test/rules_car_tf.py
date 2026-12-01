#!/usr/bin/env python3
"""Lambo finish (transforms role, Mon Nov 30 2026): the car's transformations and its V12, rules written from SPEC_LAMBO v2.4 4.3
(rules 28-33, 39, 42, 44), 3.4 (A2 cruise-hold, A16 run-hold), 3.6, 3.7, 3.8 and the lead decisions D53 / D57 (the fold is a jump,
complete in the air) BEFORE the first run; changes after a run are listed in docs/status/lambo_transforms.md. Called by rules_car.py
for every CSV (check(scen, rows, cue_rows, o)); rows with char != car are skipped. PENDING is never a pass.

  42e  [every run with Drive rows] the V12 model (car_eng_*): (a) the master fade reaches 1 within 0.3 s + 1 frame of entering Drive
       and 0 within 0.4 s + 1 frame of leaving it; (b) the sound rpm follows the model: on steady Drive rows (the target moved < 2 %
       in the last 0.3 s, fade 1, >= 0.5 s into Drive) |car_eng_rpm - target| <= 5 % of the target, target = rpm, raised to the
       launch floor 1000 + 2800 x pedal in gear 1 / reverse with the drive pedal down (lambo_sound model step 1); (c) the louder
       band is pitched 0.85-1.18 (its recorded rpm, engine_bands.json); (d) every gear change of the `gear` column between two
       Drive rows carries a car_gear token; a token with cue 1 has gear_shift in that row's cues, one with cue 0 follows the last
       gear_shift by < 0.35 s; never two gear_shift cues within 0.35 s; (e) the squeal (car_squeal_vol > 0.05) only within 0.3 s
       after a ground row with |slip| > 8 deg or the launch wheelspin (gear 1, car_throttle > 0.9, < 6 m/s); (f) car_roll_vol > 0
       on the ground above 2 m/s with the fade at 1 (0.2 s after entering Drive), and <= 0.05 after 0.25 s in the air
  42k  [every run] the car's cue keys in Drive: a car_land:<kind> landing plays car_land_light / car_land / car_land_heavy (kind 0 /
       1 / 2) or, for the fold's own touchdown (car_fold_land token), car_fold_land, in that row or the next two (the landing runs in
       the movement's tick) and never landing / landing_light / landing_heavy; a Drive wall contact never plays wall_hit
  7    [every fold / ground unfold] the clip-end events (lambo_sound item 4): each fold (car_fold_switch) fires `lock` at or before its
       switch row with lock_ground / lock_air in that row's cues; each ground unfold (car_unfold_start) fires unfold_lock (event + cue)
       while the unfold runs
  8    [car_fold_stand] (wall) after tf_press_wall: fold_deny:blocked with `deny` in its row's cues within 4 s and no Fold (2) or Fall
       (6) row up to tf_wall_end; (slope) after tf_press_slope: fold_deny:slope_* within 0.05 s with `deny`, no Dash / Fold row up to
       tf_done; (stand) after tf_press_stand: Dash (1) -> Fold (2) -> Drive (10)
  9    [every run] car_lamp 1 on every row but Dead (9), 0 on Dead rows
  10c  [folds on the pad] cruise-hold (A2): car_cruise 1 from the switch row until car_cruise_end (by a trigger or <= 3 s + 1 frame);
       while held on the ground the speed stays within 2 % of the switch speed; a keyboard fold ends it at once (car_cruise_end:kb)
  10r  [ground unfolds above walk speed] run-hold (A16): from the first Robot row after the unfold (or the roll chain) while
       car_runhold 1, after 0.3 s: speed_h within 4 % of min(entry, run speed 16.03 m/s) and the velocity yaw within 3 deg of the car's
       heading at the press; it ends (car_runhold_end) within 2 s + 1 frame of its first row
  28   [every fold] the speed held: from the press (the last row before Fold) to the first Drive row the 0.25 s means of c_speed_h stay
       within 4 % of the entry speed; on the switch row (car_fold_switch) speed_h = the entry within 1 cm/s (+ the CSV's 0.1 rounding)
  14   [every fold that lands] A14: car_fold_land:<entry>:<after>:<vz>: after / entry within 2 %; from the switch to 0.5 s after the
       touchdown speed_h >= 98 % of the entry
  29   [every fold] the switch row's visible centroid steps <= 2 cm beyond v dt from the row before; in the first 0.2 s after the fold's
       touchdown every gap within +-8 cm (the hard landing's travel stop; +-3 cm is rule 34's on Drive rows)
  44   [every fold] D57 (the jump fold): take-off (the fold_start / takeoff event row) -> the car stage alone (stages 16) within 0.65 s
       + 1 frame (D57 "within ~0.5-0.65 s of take-off"); the literal 4.3 reading (fold_start -> the first Drive row = 0.5 s +- 1 frame)
       is reported (r9D's switch_t is the clip's end, 0.65 s after take-off)
  30   [folds, unfolds] never a row with stages 0; every swap (the visible mask losing a stage and gaining another) shows both
       stages together on >= 1 row
  31   [folds, unfolds] per swap >= 1 row with both stages visible AND both StageFade (car_fade43 / 34 / 32) at 1; on every row with
       two stages visible their fades add up to >= 1 (no see-through)
  33   [ground unfolds] the speed held from the press to the first foot strike (foot_strike event or car_unfold_roll) and, above 1.1 x
       the run speed, on to the first roll contact: 0.25 s means of speed_h within 4 % of the press speed
  32   [unfolds] the actor pitch never rises by > 0.05 deg in one frame while pitch_input is 0 from the press to the robot alone, and
       the press row's pitch step <= 0.05 deg (4.5 "MeshPivot step on the press frame <= 0.05 deg")
  39t  [folds, unfolds] the camera from the press to 1 s after the first Drive / Robot row: cam_yaw and cam_pitch steps <= 6 deg per
       60 fps frame; the camera height (cam_z) step <= 15 cm per frame beyond the body's own vertical move in its direction (the pivot follows the clip's
       centroid: its height step is cz's); reported with the worst frame
"""
import math
import re

RUN = 1603.4      # the car robot's run speed (cm/s: 20.5 m/s x f, f = sqrt(4.891 / 8))
WALK = 273.7      # 3.5 m/s x f
BANDS = [968.1, 1290.8, 1550.6, 1938.2, 2325.9, 3095.1, 3563.8, 4276.5, 5032.5, 6168.3, 6997.8, 7903.5]
ROBOT, DASH, FOLD, JET, BRAKE, UNFOLD, FALL, LAND, CRASH, DEAD, DRIVE = range(11)


def f(x, d=float('nan')):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def ev(r):
    return r['events'].split()


def cues(r):
    return r['cues'].split()


def add(o, scen, rule, ok, msg, pending=False):
    o.add(scen, rule, 'PENDING' if pending else ('PASS' if ok else 'FAIL'), msg)


def tokp(r, pre):
    return [t[len(pre):] for t in ev(r) if t.startswith(pre)]


def means(rows, key, i0, i1, w=0.25):
    """0.25 s window means of a column over rows[i0:i1] (consecutive windows)"""
    out = []
    j = i0
    while j < i1:
        t0 = f(rows[j]['t']); vals = []
        while j < i1 and f(rows[j]['t']) < t0 + w:
            vals.append(f(rows[j][key])); j += 1
        if vals:
            out.append((t0, sum(vals) / len(vals)))
    return out


def run_def(path):
    """the def the run's pawn used, from the game log next to the CSV (`def DA_Car:` / `def DA_CarProxy:`), else None"""
    if not path:
        return None
    lg = path[:-4] + '.log'
    try:
        with open(lg, errors='ignore') as fh:
            head = fh.read(400000)
    except OSError:
        return None
    m = re.search(r'LogRJ: Display: def (DA_\w+):', head)
    return m.group(1) if m else None


def check(scen, rows, cue_rows, o, path=None):
    if not rows or 'car_eng_rpm' not in rows[0]:
        return
    # the proxy car (-rjchar=carproxy, DA_CarProxy: the world role's Drive-model pawn) has no car cue asset, so no V12 and no car cue
    # keys: 42e / 42k judge the real car (DA_Car) only; the proxy's rows say so
    if run_def(path) == 'DA_CarProxy':
        o.add(scen, '42e', 'N/A', '(the proxy car DA_CarProxy: no car cue asset, no V12; judged on the real car, DA_Car)')
        o.add(scen, '42k', 'N/A', '(the proxy car DA_CarProxy: no car cue asset)')
        proxy = True
    else:
        proxy = False
    R = [r for r in rows if r.get('char') == 'car']
    if not R:
        return
    for r in R:
        r['_m'] = int(f(r['mode'], -1)); r['_t'] = f(r['t'])
    n = len(R)
    dt0 = 1.0 / 60.0 + 1e-3
    # ------------------------------------------------------------------ 42e the V12
    drive = [i for i in range(n) if R[i]['_m'] == DRIVE] if not proxy else []
    if drive:
        fails = []; info = {}
        # (a) the master fade
        for i in range(1, n):
            if R[i]['_m'] == DRIVE and R[i - 1]['_m'] != DRIVE and 'teleport' not in ev(R[i]):
                t0 = R[i]['_t']; ok = False
                for j in range(i, n):
                    if R[j]['_t'] > t0 + 0.3 + dt0: break
                    if f(R[j]['car_eng_fade']) >= 0.999: ok = True; break
                    if R[j]['_m'] != DRIVE: ok = True; break
                if not ok: fails.append(f"(a) t={t0:.3f} fade not 1 within 0.3 s of entering Drive")
            if R[i]['_m'] != DRIVE and R[i - 1]['_m'] == DRIVE:
                t0 = R[i]['_t']; ok = False
                for j in range(i, n):
                    if R[j]['_t'] > t0 + 0.4 + dt0: break
                    if f(R[j]['car_eng_fade']) <= 1e-4 or R[j]['_m'] == DRIVE: ok = True; break
                if not ok: fails.append(f"(a) t={t0:.3f} fade not 0 within 0.4 s of leaving Drive")
        # (b) rpm tracking, (c) the band's pitch
        enter = None; worst = (0.0, 0.0); nb = 0
        hist = []
        for i in range(n):
            r = R[i]
            if r['_m'] != DRIVE:
                enter = None; hist = []; continue
            if enter is None or 'teleport' in ev(r): enter = r['_t']; hist = []
            def target(q):
                th = f(q['car_throttle'], 0.0); br = f(q['brake'], 0.0); rev = int(f(q.get('car_rev', 0), 0))
                gear = int(f(q['gear'], 0)); rpm = f(q['rpm'])
                pedal = br if rev else th
                tg = rpm
                if (gear == 1 or rev) and pedal > 0.0: tg = max(tg, 1000.0 + 2800.0 * pedal)
                return tg
            # (the CSV's pedals / rpm are the model's LAST step, which ran in the movement before this frame's input: the engine reads
            # this frame's pedal, one row ahead of them: the steady window includes the next row's target)
            tgt = target(r)
            hist.append((r['_t'], tgt))
            if i + 1 < n and R[i + 1]['_m'] == DRIVE: hist.append((r['_t'], target(R[i + 1])))
            while hist and hist[0][0] < r['_t'] - 0.3: hist.pop(0)
            eng = f(r['car_eng_rpm']); fade = f(r['car_eng_fade'])
            b = int(f(r['car_eng_band'], -1))
            if fade > 0.0 and 0 <= b < len(BANDS):
                p = eng / BANDS[b]
                if not (0.85 - 1e-3 <= p <= 1.18 + 1e-3) and not (b == 0 and eng < BANDS[0]) and not (b == len(BANDS) - 1 and eng > BANDS[-1]):
                    fails.append(f"(c) t={r['_t']:.3f} band {b} pitched {p:.3f}")
            if r['_t'] - enter < 0.5 or fade < 0.999 or int(f(r['car_air'], 0)) == 1: continue
            lo = min(x for _, x in hist); hi = max(x for _, x in hist)
            if hi > 1.02 * lo: continue
            nb += 1
            err = abs(eng - tgt) / max(tgt, 1.0)
            if err > worst[0]: worst = (err, r['_t'])
        info['rpm'] = f"{nb} steady rows, worst |eng - target| {100 * worst[0]:.2f} % at t={worst[1]:.2f}"
        if worst[0] > 0.05: fails.append(f"(b) the sound rpm off the model by {100 * worst[0]:.1f} % at t={worst[1]:.3f}")
        # (d) gear changes and gear_shift
        shift_t = [R[i]['_t'] for i in range(n) if 'gear_shift' in cues(R[i])]
        for a, b2 in zip(shift_t, shift_t[1:]):
            if b2 - a < 0.35 - 1e-4: fails.append(f"(d) two gear_shift cues {b2 - a:.3f} s apart at t={b2:.3f}")
        ngear = 0
        for i in range(1, n):
            if R[i]['_m'] == DRIVE and R[i - 1]['_m'] == DRIVE and R[i]['gear'] != R[i - 1]['gear'] and 'teleport' not in ev(R[i]):
                ngear += 1
                toks = tokp(R[i], 'car_gear:')
                if not toks: fails.append(f"(d) t={R[i]['_t']:.3f} gear {R[i - 1]['gear']} -> {R[i]['gear']} without a car_gear token"); continue
                cue = toks[0].split(':')[-1]
                if cue == '1' and 'gear_shift' not in cues(R[i]): fails.append(f"(d) t={R[i]['_t']:.3f} car_gear cue 1 without gear_shift in the cues")
                if cue == '0':
                    prev = [t for t in shift_t if t <= R[i]['_t']]
                    if not prev or R[i]['_t'] - prev[-1] >= 0.35: fails.append(f"(d) t={R[i]['_t']:.3f} a gear change skipped its cue {R[i]['_t'] - prev[-1] if prev else -1:.3f} s after the last")
        info['gear'] = f"{ngear} gear changes, {len(shift_t)} gear_shift cues"
        # (e) the squeal, (f) the tyre roll
        last_slip = -10.0; nsq = 0; air_t = None
        for i in range(n):
            r = R[i]
            if r['_m'] != DRIVE: air_t = None; continue
            s = abs(f(r['slip'], 0.0)); v = f(r['speed_h'], 0.0) / 100.0
            ground = int(f(r['car_air'], 0)) == 0
            thn = max(f(r['car_throttle'], 0.0), f(R[i + 1]['car_throttle'], 0.0) if i + 1 < n else 0.0)   # (the pedal one row ahead, as (b))
            spin = int(f(r['gear'], 0)) == 1 and thn > 0.9 and v < 6.0
            if ground and (s > 8.0 or spin): last_slip = r['_t']
            sq = f(r['car_squeal_vol'], 0.0)
            if sq > 0.05:
                nsq += 1
                if r['_t'] - last_slip > 0.3: fails.append(f"(e) t={r['_t']:.3f} squeal {sq:.2f} {r['_t'] - last_slip:.2f} s after the last slip > 8 deg / wheelspin")
            rv = f(r['car_roll_vol'], 0.0)
            if not ground:
                air_t = r['_t'] if air_t is None else air_t
                if r['_t'] - air_t > 0.25 and rv > 0.05: fails.append(f"(f) t={r['_t']:.3f} tyre roll {rv:.2f} in the air")
            else:
                air_t = None
                # (a test placement's frame - 'teleport', TestPlaceVehicle at speed - starts the one-pole from 0: judged from the next row)
                if v > 2.0 and f(r['car_eng_fade']) >= 0.999 and rv <= 0.0 and 'teleport' not in ev(r): fails.append(f"(f) t={r['_t']:.3f} no tyre roll at {v:.1f} m/s")
        info['squeal'] = f"{nsq} squeal rows"
        fails = sorted(set(fails), key=lambda x: x)
        add(o, scen, '42e', not fails, f"(V12: {info.get('rpm')}; {info.get('gear')}; {info.get('squeal')})" + ('' if not fails else ' ' + '; '.join(fails[:6]) + (f' (+{len(fails) - 6})' if len(fails) > 6 else '')))
    # ------------------------------------------------------------------ 42k the car's cue keys
    fails = []; nland = 0
    for i in range(n):
        for tk in tokp(R[i], 'car_land:'):
            nland += 1
            kind = int(tk.split(':')[0])
            fold = any(t.startswith('car_fold_land:') for t in ev(R[i]))
            want = 'car_fold_land' if fold else ('car_land_light', 'car_land', 'car_land_heavy')[min(kind, 2)]
            got = [c for j in range(i, min(i + 3, n)) for c in cues(R[j])]
            if want not in got: fails.append(f"t={R[i]['_t']:.3f} landing kind {kind}{' (fold)' if fold else ''}: no {want} in the cues {got[:6]}")
    for i in range(n):
        if R[i]['_m'] == DRIVE:
            bad = [c for c in cues(R[i]) if c in ('landing', 'landing_light', 'landing_heavy', 'wall_hit')]
            if bad: fails.append(f"t={R[i]['_t']:.3f} a robot cue in Drive: {bad}")
    if (nland or drive) and not proxy:
        add(o, scen, '42k', not fails, f"({nland} Drive landings)" + ('' if not fails else ' ' + '; '.join(fails[:5])))
    # ------------------------------------------------------------------ 7 clip-end events
    fails = []; nf = nu = 0
    for i in range(n):
        if tokp(R[i], 'car_fold_switch:'):
            nf += 1
            j = i
            while j > 0 and R[j - 1]['_m'] == FOLD: j -= 1
            seg = R[j:i + 1]
            lk = [r for r in seg if 'lock' in ev(r)]
            if not lk: fails.append(f"fold switch t={R[i]['_t']:.3f}: no lock event"); continue
            if not any(c in ('lock_ground', 'lock_air') for c in cues(lk[-1])): fails.append(f"fold switch t={R[i]['_t']:.3f}: lock without its cue ({cues(lk[-1])})")
        if tokp(R[i], 'car_unfold_start:'):
            nu += 1
            ok_e = ok_c = False
            for j in range(i, n):
                if j > i and R[j]['_m'] not in (UNFOLD,): break
                if 'unfold_lock' in ev(R[j]): ok_e = True
                if 'unfold_lock' in cues(R[j]): ok_c = True
            if not (ok_e and ok_c): fails.append(f"ground unfold t={R[i]['_t']:.3f}: unfold_lock event {ok_e} cue {ok_c}")
    if nf or nu:
        add(o, scen, '7', not fails, f"({nf} folds, {nu} ground unfolds)" + ('' if not fails else ' ' + '; '.join(fails[:4])))
    # ------------------------------------------------------------------ 8 deny (car_fold_stand)
    if scen.startswith('tf') and 'car_fold_stand' in scen or 'car_fold_stand' in scen:
        fails = []
        iw = next((i for i in range(n) if 'tf_press_wall' in ev(R[i])), None)
        ie = next((i for i in range(n) if 'tf_wall_end' in ev(R[i])), None)
        if iw is None or ie is None: fails.append('no wall case')
        else:
            dn = [i for i in range(iw, ie + 1) if tokp(R[i], 'fold_deny:blocked')] or [i for i in range(iw, ie + 1) if any(t == 'fold_deny:blocked' for t in ev(R[i]))]
            if not dn: fails.append('wall: no fold_deny:blocked')
            elif 'deny' not in cues(R[dn[0]]): fails.append(f"wall: no deny cue ({cues(R[dn[0]])})")
            elif R[dn[0]]['_t'] - R[iw]['_t'] > 4.0: fails.append('wall: the deny > 4 s after the press')
            bad = [R[i]['_t'] for i in range(iw, ie + 1) if R[i]['_m'] in (FOLD, FALL)]
            if bad: fails.append(f"wall: Fold / Fall rows at t={bad[0]:.3f} ({len(bad)})")
        isl = next((i for i in range(n) if 'tf_press_slope' in ev(R[i])), None)
        idn = next((i for i in range(n) if 'tf_done' in ev(R[i])), n - 1)
        if isl is None: fails.append('no slope case')
        else:
            dn = [i for i in range(isl, idn + 1) if any(t.startswith('fold_deny:slope') for t in ev(R[i]))]
            if not dn: fails.append('slope: no fold_deny:slope')
            elif 'deny' not in cues(R[dn[0]]): fails.append(f"slope: no deny cue ({cues(R[dn[0]])})")
            elif R[dn[0]]['_t'] - R[isl]['_t'] > 0.05: fails.append('slope: the deny later than the press frame')
            bad = [R[i]['_t'] for i in range(isl, idn + 1) if R[i]['_m'] in (DASH, FOLD)]
            if bad: fails.append(f"slope: Dash / Fold rows at t={bad[0]:.3f}")
        ist = next((i for i in range(n) if 'tf_press_stand' in ev(R[i])), None)
        if ist is None: fails.append('no standing case')
        else:
            seq = []
            for r in R[ist:]:
                if not seq or seq[-1] != r['_m']: seq.append(r['_m'])
                if r['_m'] == DRIVE: break
            if not (DASH in seq and FOLD in seq and DRIVE in seq and seq.index(DASH) < seq.index(FOLD) < seq.index(DRIVE)):
                fails.append(f"stand: modes {seq[:8]} (want Dash -> Fold -> Drive)")
        add(o, scen, '8', not fails, '; '.join(fails) if fails else '(blocked dash and slope denied with the deny cue; standstill dash -> fold -> Drive)')
    # ------------------------------------------------------------------ 9 lamps
    bad = [r['_t'] for r in R if (f(r['car_lamp'], 1.0) != (0.0 if r['_m'] == DEAD else 1.0))]
    add(o, scen, '9', not bad, f"(LampOn per row: 1, 0 only when Dead)" + ('' if not bad else f" wrong at t={bad[0]:.3f} ({len(bad)} rows)"))
    # ------------------------------------------------------------------ folds: 28, 14, 29, 44, cruise
    fails28, fails14, fails29, fails44, fails10c, rep44 = [], [], [], [], [], []
    nfold = 0
    for i in range(n):
        if not tokp(R[i], 'car_fold_switch:'): continue
        nfold += 1
        j = i
        while j > 0 and R[j - 1]['_m'] in (FOLD,): j -= 1
        ip = max(j - 1, 0)   # the press / the last row before the fold
        # (the entry speed = the one StartFold locks: its frame's speed, the first Fold row's; the row before it can be a dash still
        # accelerating by 50 cm/s per frame)
        ventry = f(R[j]['speed_h'])
        # 28
        for t, m in means(R, 'c_speed_h', j, i + 1):
            if abs(m - ventry) > 0.04 * ventry: fails28.append(f"fold t={R[j]['_t']:.2f}: 0.25 s mean {m:.0f} vs entry {ventry:.0f} at t={t:.2f}"); break
        vsw = f(R[i]['speed_h'])
        if abs(vsw - ventry) > 1.0 + 0.1: fails28.append(f"fold t={R[j]['_t']:.2f}: switch-row speed {vsw:.1f} vs entry {ventry:.1f}")
        # 44 (D57): take-off -> the car stage alone
        it = next((k for k in range(j, i + 1) if 'fold_start' in ev(R[k]) or 'takeoff' in ev(R[k])), None)
        ic = next((k for k in range(j, min(i + 60, n)) if int(f(R[k]['stages'], 0)) == 16), None)
        if it is not None and ic is not None:
            d = R[ic]['_t'] - R[it]['_t']
            rep44.append(f"{d:.3f}")
            if d > 0.65 + dt0: fails44.append(f"fold t={R[j]['_t']:.2f}: take-off -> car alone {d:.3f} s (> 0.65)")
            rep44[-1] += f"/switch {R[i]['_t'] - R[it]['_t']:.3f}"
        else: fails44.append(f"fold t={R[j]['_t']:.2f}: no take-off event or no car-alone row")
        # 29: the switch row's centroid step
        if i > 0:
            c0 = [f(R[i - 1][k]) for k in ('cx', 'cy', 'cz')]; c1 = [f(R[i][k]) for k in ('cx', 'cy', 'cz')]
            d3 = math.dist(c0, c1); vdt = f(R[i]['speed']) * f(R[i]['dt'], 1 / 60)
            if d3 > vdt + 2.0: fails29.append(f"fold switch t={R[i]['_t']:.3f}: centroid moved {d3:.1f} cm vs v dt {vdt:.1f}")
        # 14 + 29 gaps: the touchdown
        il = next((k for k in range(i, min(i + 240, n)) if tokp(R[k], 'car_fold_land:')), None)
        if il is None:
            fails14.append(f"fold switch t={R[i]['_t']:.2f}: no car_fold_land within 4 s")
        else:
            e, a, vz = (f(x) for x in tokp(R[il], 'car_fold_land:')[0].split(':')[:3])
            if abs(a - e) > 0.02 * e: fails14.append(f"t={R[il]['_t']:.2f}: touchdown keeps {a:.2f} of {e:.2f} m/s")
            # (held on: with the pad's cruise-hold or a throttle held; without either the engine brake slows a real car)
            held = [k for k in range(i, min(il + 31, n)) if R[k]['_m'] == DRIVE and (int(f(R[k]['car_cruise'], 0)) == 1 or f(R[k]['car_throttle'], 0.0) > 0.3)]
            if len(held) >= 0.8 * (min(il + 31, n) - i):
                low = min(f(R[k]['speed_h']) for k in held)
                if low < 0.98 * ventry: fails14.append(f"t={R[il]['_t']:.2f}: speed fell to {low:.0f} of {ventry:.0f} cm/s by 0.5 s after the touchdown")
            for k in range(il, n):
                if R[k]['_t'] > R[il]['_t'] + 0.2: break
                g = [f(R[k][c]) for c in ('gap_fl', 'gap_fr', 'gap_rl', 'gap_rr')]
                if any(abs(x) > 8.0 for x in g if not math.isnan(x)): fails29.append(f"t={R[k]['_t']:.3f}: a gap {max(g, key=abs):.1f} cm after the fold's touchdown"); break
        # 10c cruise-hold
        if int(f(R[i]['pad'], 0)) == 1:
            ie = next((k for k in range(i, n) if tokp(R[k], 'car_cruise_end:')), None)
            if ie is None: fails10c.append(f"fold t={R[i]['_t']:.2f} (pad): no car_cruise_end")
            else:
                why = tokp(R[ie], 'car_cruise_end:')[0].split(':')[0]
                if why == 'time' and R[ie]['_t'] - R[i]['_t'] > 3.0 + dt0: fails10c.append(f"cruise ended at {R[ie]['_t'] - R[i]['_t']:.3f} s (> 3)")
                held = [k for k in range(i, ie) if int(f(R[k]['car_cruise'], 0)) == 1 and int(f(R[k]['car_air'], 1)) == 0]
                vs = f(R[i]['speed_h'])
                bad = [k for k in held if abs(f(R[k]['speed_h']) - vs) > 0.02 * vs]
                if bad: fails10c.append(f"cruise t={R[bad[0]]['_t']:.2f}: speed {f(R[bad[0]]['speed_h']):.0f} vs {vs:.0f} (2 %)")
                if not held: fails10c.append(f"fold t={R[i]['_t']:.2f} (pad): no held ground row ({why})")
    if nfold:
        add(o, scen, '28', not fails28, f"({nfold} folds)" + ('' if not fails28 else ' ' + '; '.join(fails28[:3])))
        add(o, scen, '14', not fails14, f"(A14: the fold's touchdown keeps the speed)" + ('' if not fails14 else ' ' + '; '.join(fails14[:3])))
        add(o, scen, '29', not fails29, '' if not fails29 else '; '.join(fails29[:3]))
        add(o, scen, '44', not fails44, f"(D57 take-off -> car alone / -> the first Drive row, s: {', '.join(rep44)})" + ('' if not fails44 else ' ' + '; '.join(fails44[:3])))
        if any(int(f(R[k]['pad'], 0)) == 1 for k in range(n) if tokp(R[k], 'car_fold_switch:')):
            add(o, scen, '10c', not fails10c, '(cruise-hold A2)' + ('' if not fails10c else ' ' + '; '.join(fails10c[:3])))
    # ------------------------------------------------------------------ 30 / 31 swaps
    fails30, fails31 = [], []; nsw = 0
    tf_rows = [k for k in range(n) if R[k]['_m'] in (FOLD, UNFOLD) or (R[k]['_m'] == CRASH and int(f(R[k]['stages'], 1)) != 1)]
    for k in tf_rows:
        if int(f(R[k]['stages'], 0)) == 0: fails30.append(f"t={R[k]['_t']:.3f} no stage")
    BIT = {1: 'car_fade43', 8: 'car_fade34', 16: 'car_fade32'}
    for k in range(1, n):
        a, b = int(f(R[k - 1]['stages'], 0)), int(f(R[k]['stages'], 0))
        if a == b or 'teleport' in ev(R[k]) or 'teleport' in ev(R[k - 1]): continue
        lost = a & ~b; gained = b & ~a
        if not lost or not gained:
            continue
        # a direct swap (no row with both): rule 30
        nsw += 1
        fails30.append(f"t={R[k]['_t']:.3f} stages {a} -> {b} with no overlap row")
    # overlap windows: rows with two stage bits
    k = 0
    while k < n:
        b = int(f(R[k]['stages'], 0))
        if bin(b).count('1') >= 2 and R[k]['_m'] in (FOLD, UNFOLD, DRIVE, CRASH):
            k0 = k
            while k < n and int(f(R[k]['stages'], 0)) == b: k += 1
            nsw += 1
            bits = [x for x in BIT if b & x]
            solid = [r for r in R[k0:k] if all(f(r[BIT[x]], 1.0) >= 0.999 for x in bits)]
            if not solid: fails31.append(f"swap {b} at t={R[k0]['_t']:.3f}: no row with both stages opaque ({[[round(f(r[BIT[x]]), 2) for x in bits] for r in R[k0:k]]})")
            for r in R[k0:k]:
                s = sum(f(r[BIT[x]], 1.0) for x in bits)
                if s < 1.0 - 1e-3: fails31.append(f"t={r['_t']:.3f} stage fades add up to {s:.2f}"); break
        else: k += 1
    if tf_rows:
        add(o, scen, '30', not fails30, f"({len(tf_rows)} transform rows)" + ('' if not fails30 else ' ' + '; '.join(fails30[:3])))
        add(o, scen, '31', not fails31, f"({nsw} overlap windows)" + ('' if not fails31 else ' ' + '; '.join(fails31[:3])))
    # ------------------------------------------------------------------ unfolds: 33, 32, run-hold
    fails33, fails32, fails10r, rep33, cut10r = [], [], [], [], []
    nun = 0
    for i in range(n):
        tk = tokp(R[i], 'car_unfold_start:')
        if not tk: continue
        nun += 1
        parts = tk[0].split(':')
        v0 = f(parts[1]); roll = parts[2] == '1'
        # the end of the held stretch: the foot strike (foot_strike event / car_unfold_roll), then the first roll contact if roll
        iend = None
        for k in range(i, min(i + 600, n)):
            if 'foot_strike' in ev(R[k]) or tokp(R[k], 'car_unfold_roll:'):
                iend = k; break
        if iend is not None and roll:
            for k in range(iend, min(iend + 300, n)):
                if 'hand_plant' in ev(R[k]) or 'roll_friction' in ev(R[k]) or 'roll_contact' in ev(R[k]) or 'shoulder_hit' in ev(R[k]):
                    iend = k; break
        if iend is None: fails33.append(f"unfold t={R[i]['_t']:.2f}: no foot strike"); continue
        worst = 0.0
        for t, m in means(R, 'speed_h', i, iend + 1):
            worst = max(worst, abs(m - v0) / max(v0, 1.0))
        rep33.append(f"{v0 / 100:.1f} m/s {100 * worst:.1f} %")
        if worst > 0.04: fails33.append(f"unfold t={R[i]['_t']:.2f} at {v0:.0f}: a 0.25 s mean {100 * worst:.1f} % off the press speed")
        # 32: the pitch from the row before the press to the robot alone
        ip = max(i - 1, 0)
        for k in range(i, min(i + 240, n)):
            if R[k]['_m'] not in (UNFOLD,) and k > i: break
            dp = f(R[k]['pitch']) - f(R[k - 1]['pitch'])
            if dp > 0.05 + 1e-3 and int(f(R[k]['pitch_input'], 0)) == 0: fails32.append(f"t={R[k]['_t']:.3f} pitch rose {dp:.3f} deg"); break
            if int(f(R[k]['stages'], 0)) == 1: break
        # 10r run-hold
        if v0 > WALK:
            ir = next((k for k in range(i, min(i + 900, n)) if R[k]['_m'] == ROBOT), None)
            if ir is None: fails10r.append(f"unfold t={R[i]['_t']:.2f}: no robot row"); continue
            hd = f(R[i - 1]['yaw']) if i > 0 else f(R[i]['yaw'])
            want = min(v0, RUN)
            ie = next((k for k in range(ir, min(ir + 300, n)) if tokp(R[k], 'car_runhold_end:')), None)
            if ie is None and R[n - 1]['_t'] < R[ir]['_t'] + 2.0 + 0.25:
                # the log (a short rendered run) ends inside the 2 s hold: judge the rows it has, the end is not judged
                cut10r.append(f"unfold t={R[i]['_t']:.2f} cut by the log end at {R[n - 1]['_t']:.2f}"); ie = n
            elif ie is None: fails10r.append(f"unfold t={R[i]['_t']:.2f}: no car_runhold_end within 5 s"); continue
            elif R[ie]['_t'] - R[ir]['_t'] > 2.0 + dt0: fails10r.append(f"run-hold {R[ie]['_t'] - R[ir]['_t']:.2f} s (> 2)")
            for k in range(ir, ie):
                if R[k]['_t'] < R[ir]['_t'] + 0.3 or int(f(R[k]['car_runhold'], 0)) != 1: continue
                vh = f(R[k]['speed_h']); vy = f(R[k]['vel_yaw'])
                dy = abs((vy - hd + 180.0) % 360.0 - 180.0)
                if abs(vh - want) > 0.04 * want: fails10r.append(f"t={R[k]['_t']:.2f} run-hold speed {vh:.0f} vs {want:.0f}"); break
                if dy > 3.0: fails10r.append(f"t={R[k]['_t']:.2f} run-hold heading {dy:.1f} deg off the car's"); break
    if nun:
        add(o, scen, '33', not fails33, f"(press speed held: {', '.join(rep33)})" + ('' if not fails33 else ' ' + '; '.join(fails33[:3])))
        add(o, scen, '32', not fails32, '' if not fails32 else '; '.join(fails32[:3]))
        add(o, scen, '10r', not fails10r, '(run-hold A16)' + ('' if not cut10r else ' [' + '; '.join(cut10r) + ']') + ('' if not fails10r else ' ' + '; '.join(fails10r[:3])))
    # ------------------------------------------------------------------ 39t the transform camera
    fails39, worst39 = [], (0.0, 0.0, 0.0, 0.0)
    win = []
    for i in range(1, n):
        if R[i]['_m'] in (FOLD, UNFOLD) and R[i - 1]['_m'] not in (FOLD, UNFOLD):
            j = i
            while j < n and R[j]['_m'] in (FOLD, UNFOLD): j += 1
            if j < n:
                t1 = R[j]['_t'] + 1.0
                while j < n and R[j]['_t'] < t1: j += 1
            win.append((i - 1, min(j, n - 1)))
    for a, b in win:
        for k in range(a + 1, b + 1):
            if 'teleport' in ev(R[k]): break
            # (the transform camera's own frames: its blend (car_tfcam_w in 0..1) and the frame after it ends (the hand-over to the chase
            # rig or back to the robot rig); outside it the rigs are the jet's (rule 39 of the jet suite) and the chase rig (rules 39 / 39f)
            wk = f(R[k].get('car_tfcam_w', '-1'), -1.0); wp = f(R[k - 1].get('car_tfcam_w', '-1'), -1.0)
            if wk < 0.0 and (wp < 0.0 or R[k]['_m'] != DRIVE): continue   # (the frame after a blend: only the fold's hand-over to the chase rig)
            dy = abs((f(R[k]['cam_yaw']) - f(R[k - 1]['cam_yaw']) + 180.0) % 360.0 - 180.0)
            dp = abs(f(R[k]['cam_pitch']) - f(R[k - 1]['cam_pitch']))
            # the camera's own height step beyond the body's vertical move the same way (a camera that eases while the body hops - the
            # fold's take-off: the body +13.7 cm, the camera -1.6 cm in that frame - is no camera step; tg2 / tf12 t 19.50)
            dc, db = f(R[k]['cam_z']) - f(R[k - 1]['cam_z']), f(R[k]['cz']) - f(R[k - 1]['cz'])
            dz = max(abs(dc) - abs(db), 0.0) if dc * db > 0.0 else abs(dc)
            sc = (1.0 / 60.0) / max(f(R[k]['dt'], 1 / 60), 1e-4)
            if max(dy, dp) * sc > worst39[0]: worst39 = (max(dy, dp) * sc, R[k]['_t'], worst39[2], worst39[3])
            if dz * sc > worst39[2]: worst39 = (worst39[0], worst39[1], dz * sc, R[k]['_t'])
            if max(dy, dp) * sc > 6.0: fails39.append(f"t={R[k]['_t']:.3f} camera turned {max(dy, dp):.1f} deg in a frame")
            if dz * sc > 15.0: fails39.append(f"t={R[k]['_t']:.3f} camera height stepped {dz:.1f} cm beyond the body's")
    if win:
        add(o, scen, '39t', not fails39, f"({len(win)} transforms; worst turn {worst39[0]:.2f} deg/frame t={worst39[1]:.2f}, height step {worst39[2]:.1f} cm t={worst39[3]:.2f})"
            + ('' if not fails39 else ' ' + '; '.join(fails39[:3])))
