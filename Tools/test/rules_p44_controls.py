#!/usr/bin/env python3
"""P44 controls rules for check_rules.py (cpp_controls; SPEC v3 1.6, 2.3, 4.7):
  16 on-foot controls (J1): corners / reversals / start-stop times, side_hold (no camera spiral, straight path), analog bands
  17 no sway (J2): |lean_vis| <= 3 deg on foot; stick_wiggle head-bone lateral offset <= 0.5 m
  18 jet controls (J4): Standard bank <= 75 and no roll past 90, full-stick turn rate within 10 % of TurnRate(v), release ->
     wings level (< 5 deg) within 1.5 s with <= 5 deg overshoot (also from inverted), rt_hold (<= JetMaxSpeed, no afterburner),
     rt_full (afterburner after >= 0.25 s), loop camera (yaw step <= 20 deg/frame, camera up within 120 deg of the jet's up),
     mouse bank (at most one overshoot > 5 deg per aim flick), pad_mouse_noise (stays in pad mode)
check(rows) -> (results {rule: str}, fails {rule: [str]}). Rows are check_rules.load() dicts (P44 columns as strings).
The bot scenarios (Source/.../RJGameModeBotsControls.cpp) mark their phases with c_* tokens in the events column; the generic
checks (lean, corners at run speed, Standard bank) run on any log.
Standalone: rules_p44_controls.py <log.csv> [...]"""
import math, os, re, sys

RULES = (16, 17, 18)
ROBOT, DASH, FOLD, JET, BRAKE, UNFOLD, FALL, LAND = range(8)
TURN_CURVE = (60.0, 45.0, 25.0)   # URJTuning::JetTurnRateCurve (deg/s at 25-100, 200, 400 m/s)


def _ini_value(key, default):
    """a number from Config/DefaultGame.ini [RJTuning] (the P44 block sets JetMaxSpeed etc.)"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Config', 'DefaultGame.ini')
    try:
        sec = False
        for line in open(p):
            line = line.strip()
            if line.startswith('['): sec = line == '[/Script/RobotJetWorld.RJTuning]'
            elif sec and line.startswith(key + '='):
                return float(line.split('=', 1)[1])
    except OSError:
        pass
    return default


JET_MAX = _ini_value('JetMaxSpeed', 18000.0)


def turn_rate(v):
    if v <= 10000: return TURN_CURVE[0]
    if v <= 20000: return TURN_CURVE[0] + (TURN_CURVE[1] - TURN_CURVE[0]) * (v - 10000) / 10000
    return TURN_CURVE[1] + (TURN_CURVE[2] - TURN_CURVE[1]) * min(max((v - 20000) / 20000, 0.0), 1.0)


def ang(a):
    return (a + 180.0) % 360.0 - 180.0


def f(r, k, d=0.0):
    try:
        return float(r[k])
    except (KeyError, ValueError, TypeError):
        return d


def tok(r, name):
    """value of a c_<name>=<x> token in the events column (None if absent)"""
    for e in r['ev']:
        if e.startswith(name + '='):
            try: return float(e.split('=', 1)[1])
            except ValueError: return None
    return None


def segments(rows, token):
    """[(i0, i1)] index ranges of consecutive frames carrying token"""
    out = []; i = 0; n = len(rows)
    while i < n:
        if token in rows[i]['ev']:
            j = i
            while j + 1 < n and token in rows[j + 1]['ev']: j += 1
            out.append((i, j)); i = j + 1
        else:
            i += 1
    return out


def in_yaw(r):
    mx, my = f(r, 'in_mx'), f(r, 'in_my')
    if abs(mx) + abs(my) < 0.1: return None
    return ang(f(r, 'cam_yaw') + math.degrees(math.atan2(mx, my)))


def check(rows):
    res = {k: 'N/A (no P44 data)' for k in RULES}
    fails = {k: [] for k in RULES}
    if not rows or 'bank' not in rows[0]:
        return res, fails
    n = len(rows)
    tele = set()
    for i, r in enumerate(rows):
        if 'teleport' in r['ev']: tele.update(range(i, min(n, i + 3)))
    foot = (ROBOT, DASH, LAND)
    notes16, notes17, notes18 = [], [], []

    # ------------------------------------------------------------------ 16: on-foot controls
    # corners / reversals at run speed: whenever the input direction (live camera yaw + stick angle) jumps by >= 60 deg
    corners = 0
    for i in range(1, n):
        r, q = rows[i], rows[i - 1]
        if r['mode'] != ROBOT or i in tele: continue
        a, b = in_yaw(q), in_yaw(r)
        if a is None or b is None: continue
        d = abs(ang(b - a))
        if d < 60 or q['speed_h'] < 1800: continue
        corners += 1
        v0 = q['speed_h']; limit = 0.8 if d > 135 else 0.45
        t0 = r['t']; ok_t = None; vmin = v0; moved = False
        for j in range(i, n):
            s = rows[j]
            if s['t'] - t0 > 2.0: break
            if in_yaw(s) is None or abs(ang(in_yaw(s) - b)) > 5: moved = True; break   # the stick moved on (a sweep): no verdict
            if s['mode'] != ROBOT: break
            vmin = min(vmin, s['speed_h'])
            if s['speed_h'] > 100 and abs(ang(f(s, 'vel_yaw') - b)) <= 10:
                ok_t = s['t'] - t0; break
        kind = 'reversal' if d > 135 else f'{d:.0f} deg corner'
        if ok_t is None and moved: corners -= 1; continue
        if ok_t is None: fails[16].append(f"t={t0:.3f} {kind} at {v0 / 100:.1f} m/s: velocity never within 10 deg of the input")
        elif ok_t > limit: fails[16].append(f"t={t0:.3f} {kind} at {v0 / 100:.1f} m/s: heading after {ok_t:.2f} s (limit {limit})")
        if d <= 135 and vmin < 0.9 * v0 and ok_t is not None:
            fails[16].append(f"t={t0:.3f} {kind}: speed {v0 / 100:.1f} -> {vmin / 100:.1f} m/s (> 10 % loss)")
        if ok_t is not None: notes16.append(f"{kind} {ok_t:.2f}s")
    # start / stop (start_stop tokens)
    for i, r in enumerate(rows):
        if 'c_start' in r['ev']:
            # from the first frame the pawn reads the input (the token marks the bot step; the input lands a frame later)
            k0 = next((k for k in range(i, min(n, i + 6)) if abs(f(rows[k], 'in_my')) + abs(f(rows[k], 'in_mx')) > 0.1), i)
            t0 = rows[k0]['t']; hit = None
            for s in rows[i:]:
                if s['t'] - t0 > 2.0: break
                if s['speed_h'] >= 1950: hit = s['t'] - t0; break
            if hit is None or hit > 0.75: fails[16].append(f"t={t0:.3f} start: 19.5 m/s after {hit if hit is not None else '>2'} s (limit 0.75)")
            else: notes16.append(f"start {hit:.2f}s")
        if 'c_stop' in r['ev'] and rows[i - 1]['speed_h'] > 1500:
            k0 = next((k for k in range(i, min(n, i + 6)) if abs(f(rows[k], 'in_my')) + abs(f(rows[k], 'in_mx')) < 0.1), i)
            t0 = rows[k0]['t']; hit = None
            for s in rows[i:]:
                if s['t'] - t0 > 2.0: break
                if s['speed_h'] < 50: hit = s['t'] - t0; break
            if hit is None or hit > 0.6: fails[16].append(f"t={t0:.3f} stop: < 0.5 m/s after {hit if hit is not None else '>2'} s (limit 0.6)")
            else: notes16.append(f"stop {hit:.2f}s")
    # side_hold: camera yaw changes <= 15 deg over the hold, path curvature < 2 deg/s after the first second
    for i0, i1 in segments(rows, 'c_side'):
        cy0 = f(rows[i0], 'cam_yaw'); dmax = max(abs(ang(f(rows[k], 'cam_yaw') - cy0)) for k in range(i0, i1 + 1))
        if dmax > 15: fails[16].append(f"t={rows[i0]['t']:.3f} side_hold: camera yaw moved {dmax:.1f} deg (limit 15)")
        t_start = rows[i0]['t'] + 1.0
        pts = [rows[k] for k in range(i0, i1 + 1) if rows[k]['t'] >= t_start and rows[k]['speed_h'] > 500]
        worst = 0.0
        for a_, b_ in zip(pts[::30], pts[30::30]):
            dt = b_['t'] - a_['t']
            if dt > 0: worst = max(worst, abs(ang(f(b_, 'vel_yaw') - f(a_, 'vel_yaw'))) / dt)
        if worst >= 2.0: fails[16].append(f"t={rows[i0]['t']:.3f} side_hold: path curvature {worst:.1f} deg/s (limit 2)")
        notes16.append(f"side_hold cam {dmax:.1f}deg curv {worst:.2f}deg/s")
    # analog bands (the last 1.5 s of each band)
    bands = {'c_band_walk': (240, 450), 'c_band_jog': (790, 1410), 'c_band_run': (1950, 99999)}
    for tk, (lo, hi) in bands.items():
        for i0, i1 in segments(rows, tk):
            t_end = rows[i1]['t']
            vs = [rows[k]['speed_h'] for k in range(i0, i1 + 1) if rows[k]['t'] >= t_end - 1.5]
            if vs and not all(lo <= v <= hi for v in vs):
                fails[16].append(f"t={rows[i0]['t']:.3f} {tk[7:]} band: speed {min(vs) / 100:.1f}-{max(vs) / 100:.1f} m/s (want {lo / 100:.1f}-{hi / 100:.1f})")
            elif vs: notes16.append(f"{tk[7:]} {sum(vs) / len(vs) / 100:.1f}m/s")
    # feet never skid (bot tokens c_fl / c_fr = foot bone world x;y;z). REPORT ONLY: under -nullrhi the skeletal pose is not
    # refreshed every frame (a foot can ride along with the capsule for 0.3 s while its clip time advances), so a slide
    # measured there is not proof of a skid; judge planted feet on a render run (Tools/ue/run_game.sh <tag> render) or the
    # contact sheet. A foot counts as planted while it is within 4 cm of its lowest point in the surrounding 0.5 s, still
    # vertically (< 1.5 cm per frame) and visibly animated (it moved against the capsule over the last 3 frames)
    def foot_pos(r, key):
        for e in r['ev']:
            if e.startswith(key + '='):
                try: return tuple(float(x) for x in e.split('=', 1)[1].split(';'))
                except ValueError: return None
        return None
    worst_slip = (0.0, 0.0, '')
    for key in ('c_fl', 'c_fr'):
        pts = [(i, foot_pos(rows[i], key)) for i in range(n)]
        pts = [(i, p) for i, p in pts if p is not None]
        if len(pts) < 30: continue
        zs = [p[2] for _, p in pts]
        rel = [(p[0] - rows[i]['ax'], p[1] - rows[i]['ay'], p[2]) for i, p in pts]
        start = None
        for k, (i, p) in enumerate(pts):
            lo = min(zs[max(0, k - 30):k + 31])
            live = k >= 3 and max(abs(rel[k][0] - rel[k - 3][0]), abs(rel[k][1] - rel[k - 3][1]), abs(rel[k][2] - rel[k - 3][2])) > 0.5
            ok = live and p[2] <= lo + 4.0 and abs(zs[k] - zs[k - 1]) < 1.5 and rows[i]['mode'] == ROBOT and rows[i]['speed_h'] > 100 and i not in tele
            if ok and start is None: start = p
            elif ok:
                d = math.hypot(p[0] - start[0], p[1] - start[1])
                if d > worst_slip[0]: worst_slip = (d, rows[i]['t'], key)
            else: start = None
    if worst_slip[0] > 0:
        notes16.append(f"planted-foot slide max {worst_slip[0]:.1f} cm at t={worst_slip[1]:.2f} (report only)")
    measured16 = corners or notes16 or fails[16]
    res[16] = (('PASS' if not fails[16] else 'FAIL') + f" ({corners} corner(s); " + ', '.join(notes16[:8]) + ')') if measured16 else 'N/A (no run corners / control scenario)'

    # ------------------------------------------------------------------ 17: no sway
    worst = (0.0, 0.0); nfoot = 0
    for i, r in enumerate(rows):
        if r['mode'] not in foot or i in tele: continue
        nfoot += 1
        lv = abs(f(r, 'lean_vis'))
        if lv > worst[0]: worst = (lv, r['t'])
        if lv > 3.0: fails[17].append(f"t={r['t']:.3f} visible lean {lv:.1f} deg (limit 3)")
    hl = [abs(tok(r, 'c_headlat')) for r in rows if 'c_wiggle' in r['ev'] and tok(r, 'c_headlat') is not None]
    if hl:
        if max(hl) > 50: fails[17].append(f"stick_wiggle: head-bone lateral offset {max(hl):.0f} cm (limit 50)")
        notes17.append(f"wiggle head lateral max {max(hl):.0f} cm")
    res[17] = (('PASS' if not fails[17] else 'FAIL') + f" (max |lean| {worst[0]:.1f} deg at t={worst[1]:.2f}" + (', ' + ', '.join(notes17) if notes17 else '') + ')') if nfoot else 'N/A (no on-foot frames)'

    # ------------------------------------------------------------------ 18: jet controls
    jet = [i for i, r in enumerate(rows) if r['mode'] == JET and i not in tele]
    loop_frames = set(k for a_, b_ in segments(rows, 'c_loop') for k in range(a_, min(n, b_ + 240)))
    std_max = 0.0
    for i in jet:
        r = rows[i]
        if int(f(r, 'jet_scheme')) != 0 or i in loop_frames or abs(r['pitch']) > 60: continue
        b, bp = abs(f(r, 'bank')), abs(f(rows[i - 1], 'bank'))
        if (i - 1) not in tele and rows[i - 1]['mode'] == JET and bp <= 90 < b and int(f(rows[i - 1], 'jet_scheme')) == 0:
            fails[18].append(f"t={r['t']:.3f} Standard rolled past 90 deg (bank {f(r, 'bank'):.0f})")
        if b <= 90: std_max = max(std_max, b)
        if 'c_turn' in r['ev'] and b > 75.5: fails[18].append(f"t={r['t']:.3f} Standard bank {b:.1f} deg (limit 75)")
    # full-stick turn rate (after 1.5 s of the hold)
    for i0, i1 in segments(rows, 'c_turn'):
        t_s = rows[i0]['t'] + 1.5
        pts = [rows[k] for k in range(i0, i1 + 1) if rows[k]['t'] >= t_s]
        if len(pts) > 31:
            a_, b_ = pts[0], pts[-1]
            dt = b_['t'] - a_['t']
            # unwrap the velocity yaw
            tot = 0.0
            for p_, q_ in zip(pts, pts[1:]): tot += ang(f(q_, 'vel_yaw') - f(p_, 'vel_yaw'))
            rate = tot / dt; v = sum(p['speed'] for p in pts) / len(pts); want = turn_rate(v)
            if abs(rate - want) > 0.1 * want: fails[18].append(f"t={a_['t']:.3f} full-stick turn {rate:.1f} deg/s at {v / 100:.0f} m/s (TurnRate {want:.1f})")
            notes18.append(f"turn {rate:.1f}/{want:.1f} deg/s @ {v / 100:.0f} m/s")
    # release -> wings level
    for i, r in enumerate(rows):
        if 'c_release' not in r['ev']: continue
        t0 = r['t']; b0 = f(r, 'bank'); lvl = None; over = 0.0
        for s in rows[i:]:
            if s['t'] - t0 > 3.0 or s['mode'] != JET: break
            b = f(s, 'bank')
            if lvl is None and abs(b) < 5: lvl = s['t'] - t0
            if lvl is not None and b0 != 0 and math.copysign(1, b) != math.copysign(1, b0) and abs(b) < 90: over = max(over, abs(b))
        if lvl is None or lvl > 1.5: fails[18].append(f"t={t0:.3f} release from bank {b0:.0f}: level after {lvl if lvl is not None else '>3'} s (limit 1.5)")
        if over > 5: fails[18].append(f"t={t0:.3f} release from bank {b0:.0f}: overshoot {over:.1f} deg (limit 5)")
        notes18.append(f"release {b0:.0f}deg -> level {lvl if lvl is None else round(lvl, 2)}s over {over:.1f}")
    # throttle
    for i0, i1 in segments(rows, 'c_rt_hold'):
        vmax = max(rows[k]['speed'] for k in range(i0, i1 + 1)); ab = any(int(f(rows[k], 'ab')) for k in range(i0, i1 + 1))
        if vmax > JET_MAX * 1.01: fails[18].append(f"rt_hold: {vmax / 100:.0f} m/s > JetMaxSpeed {JET_MAX / 100:.0f}")
        if ab: fails[18].append("rt_hold: afterburner lit at RT 0.8")
        notes18.append(f"rt_hold top {vmax / 100:.0f} m/s ab={int(ab)}")
    for i, r in enumerate(rows):
        if 'c_rt_full' not in r['ev']: continue
        t1 = next((s['t'] for s in rows[i:] if int(f(s, 'ab'))), None)
        if t1 is None: fails[18].append(f"t={r['t']:.3f} rt_full: the afterburner never lit")
        elif t1 - r['t'] < 0.24: fails[18].append(f"t={r['t']:.3f} rt_full: afterburner after {t1 - r['t']:.2f} s (< 0.25)")
        else: notes18.append(f"rt_full ab after {t1 - r['t']:.2f}s")
    # loop camera
    lp = [i for i in range(n) if 'c_loop' in rows[i]['ev']]
    if lp:
        ystep = 0.0; cmax = 0.0
        for i in lp[1:]:
            r, q = rows[i], rows[i - 1]
            if abs(f(r, 'cam_pitch')) < 75 and abs(f(q, 'cam_pitch')) < 75:
                ystep = max(ystep, abs(ang(f(r, 'cam_yaw') - f(q, 'cam_yaw'))))
            cu = tok(r, 'c_camup')
            if cu is not None: cmax = max(cmax, cu)
        if ystep > 20: fails[18].append(f"loop: camera yaw step {ystep:.1f} deg/frame (limit 20)")
        if cmax > 120: fails[18].append(f"loop: camera up {cmax:.0f} deg from the jet's up (limit 120)")
        top = max(rows[i]['pitch'] for i in lp)
        notes18.append(f"loop cam step {ystep:.1f} camup {cmax:.0f} top pitch {top:.0f}")
    # mouse: bank overshoots per flick
    for i, r in enumerate(rows):
        if 'c_flick' not in r['ev']: continue
        seg = [s for s in rows[i:] if s['t'] - r['t'] <= 6.0 and s['mode'] == JET]
        if not seg: continue
        bs = [f(s, 'bank') for s in seg]
        pk = max(range(len(bs)), key=lambda k: abs(bs[k])); sgn = math.copysign(1, bs[pk]) if bs[pk] else 1
        overs = 0; side = sgn; armed = True
        for b in bs[pk:]:
            if math.copysign(1, b) != side and abs(b) > 5:
                overs += 1; side = -side
        if overs > 1: fails[18].append(f"t={r['t']:.3f} mouse flick: bank swung through level {overs} times (> 1 overshoot)")
        notes18.append(f"flick peak bank {bs[pk]:.0f} overshoots {overs}")
    # pad + mouse noise
    pn = [rows[k] for a_, b_ in segments(rows, 'c_padnoise') for k in range(a_, b_ + 1) if rows[k]['t'] - rows[a_]['t'] > 0.2]
    if pn:
        off = sum(1 for r in pn if int(f(r, 'pad')) != 1)
        if off: fails[18].append(f"pad_mouse_noise: {off} frame(s) left pad mode")
        notes18.append(f"pad_mouse_noise {len(pn) - off}/{len(pn)} pad frames")
    if jet:
        notes18.insert(0, f"Standard |bank| max {std_max:.0f}")
        res[18] = ('PASS' if not fails[18] else 'FAIL') + ' (' + ', '.join(notes18[:9]) + ')'
    else:
        res[18] = 'N/A (no jet frames)'
    return res, fails


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import check_rules
    bad = False
    for p in sys.argv[1:]:
        res, fails = check(check_rules.load(p))
        print(f"== {p}")
        for k in RULES:
            print(f"  rule {k}: {res[k]}")
            for m in fails[k][:8]: print(f"      {m}")
            if res[k].startswith('FAIL'): bad = True
    sys.exit(1 if bad else 0)
