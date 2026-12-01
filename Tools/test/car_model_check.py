#!/usr/bin/env python3
"""Replay a car run's logged inputs through the Python mirror of FRJCarModel (Tools/test/car_model.py) and compare speed, yaw
rate and slip with the game CSV (SPEC_LAMBO 3.1 C6, 6.2 phase 2 gate).

  car_model_check.py <csv ...> [--json OUT] [--wb M] [--wheels JSON]

The CSV's model columns (written by ARJCarCharacter, appended after the 4.2 columns): car_throttle, brake, steer, handbrake (the
inputs the model step used), car_dt / car_n (that frame's step dt sum / count), car_step (total steps), car_gl / car_gt /
car_slope (floor gravity terms), car_vl / car_vt (cm/s), yaw_rate (deg/s), slip / steer_deg (deg), gear, car_shift, car_rev,
car_drift. Rows are replayed per placement segment (a new one at each `teleport` event), using only rows whose car_step grew by
exactly one (a frame with 0 or 2+ steps is counted and skipped in the one-step check; the open-loop replay splits its dt evenly).

Two checks, tolerances stated here before any run:
  ONE-STEP (line for line): the mirror starts from the previous row's logged state (VL, VT, yaw rate, steer, gear, shift timer,
     reverse, drift; RevT integrated from the logged inputs) and takes that row's step; it must reproduce the row:
     forward / lateral speed within 0.05 cm/s, yaw rate within 0.01 deg/s, slip within 0.01 deg, steer within 0.001 deg,
     gear equal. (The log prints 4 decimals; float32 C++ vs float64 Python.)
  OPEN-LOOP: the mirror starts from the segment's first Drive row and runs every later step on the logged inputs alone:
     speed within 0.2 % + 1 cm/s, yaw rate within 1 % + 0.05 deg/s, slip within 0.05 deg; every upshift on the same step
     +- 1 step (a threshold crossed one float step apart).
2B1 (collisions, kerbs, landings, water): each row also logs the state its step STARTED from (car_vl0 / car_vt0 / car_yr0: a
wall's deflect, a landing's speed loss or a kerb step rewrite Velocity between two steps; a wall's yaw kick the yaw rate) and the
environment inputs (car_water 0 / 1 / 2, car_scrape 0..1, FRJCarModel::Step's Water / Scrape). ONE-STEP starts from that logged start
state, and a contact's yaw kick (car_yawkick, added to the yaw rate after the step) is added to the mirror's after its step. OPEN-LOOP takes it over (a resync, counted) where it differs from the mirror's state by more than 0.5 cm/s (+ 0.05 %) or
0.05 deg/s; each resync must be EXPLAINED by a contact / landing / kerb-step / take-off token or a car_hit / car_land column on that
row or the 2 rows before it (an unexplained one fails: something outside the model changed the car).
Exit 1 if any check fails, 2 if a CSV has no car model rows.
2A fix: rows from `car_climb` to the end of that placement (car_slope_ramp, blocked by the refused 35 deg face) are left out:
collisions are not part of the model. v6 (2B repair 2, lead D52: slopes up to 60 deg are surfaces): no rows are left out (the
car drives the face); a crease (car_crease token: the velocity re-laid on a new floor) explains a resync like a contact.
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import csv, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_model as cm

V6_NO_CLIMB = True


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float('nan')


def wheel_params(path):
    w = json.load(open(path))
    order = ['FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R']
    return (float(w['wheelbase_cm']) / 100.0, tuple(float(w['wheels'][k]['radius_cm']) / 100.0 for k in order),
            tuple(float(w['wheels'][k]['spin_sign_ue']) for k in order))


def state_from(m, r, revt):
    m.VL = f(r['car_vl']) / 100.0; m.VT = f(r['car_vt']) / 100.0
    m.YawRate = math.radians(f(r['yaw_rate'])); m.Steer = math.radians(f(r['steer_deg']))
    m.Gear = int(f(r['gear'])); m.ShiftT = f(r['car_shift']); m.bReverse = f(r['car_rev']) > 0.5
    m.bDrift = f(r['car_drift']) > 0.5; m.RevT = revt; m.YawDeg = f(r['car_yawdeg'])


def inputs(r):
    return f(r['car_throttle']), f(r['brake']), f(r['steer']), f(r['handbrake']) > 0.5, f(r['car_gl']), f(r['car_gt']), f(r['car_slope'])


def env(r):
    """2B1: the step's Water / Scrape inputs (0 on a pre-2B1 CSV)"""
    w = f(r.get('car_water', 0)); sc = f(r.get('car_scrape', 0))
    return (0 if math.isnan(w) else int(w)), (0.0 if math.isnan(sc) else sc)


def start_of(r):
    """2B1: (VL m/s, VT m/s, yaw rate rad/s) the row's step started from, or None (pre-2B1 CSV)"""
    if 'car_vl0' not in r:
        return None
    return f(r['car_vl0']) / 100.0, f(r['car_vt0']) / 100.0, math.radians(f(r['car_yr0']))


def kick_of(r):
    """2B1: the yaw kick (rad/s) a 3.9 contact added to the model's yaw rate after that row's step (car_yawkick, deg/s)"""
    k = f(r.get('car_yawkick', 0))
    return 0.0 if math.isnan(k) else math.radians(k)


EXPLAIN = ('car_hit:', 'car_land:', 'car_step:', 'car_takeoff:', 'teleport', 'car_crash_end', 'car_crease:')   # 2B2: the crash end resets the model; v6 (2B repair 2): a crease re-lays the velocity on the new floor (rules_car crease)


def explained(rows, j):
    """a contact / landing / kerb-step / take-off on row j or the 2 rows before it"""
    for r in rows[max(j - 2, 0):j + 1]:
        if f(r.get('car_hit_kind', -1)) >= 0 or f(r.get('car_land_kind', -1)) >= 0 or f(r.get('car_air', 0)) > 0:
            return True
        if any(tok.startswith(EXPLAIN) for tok in r['events'].split()):
            return True
    return False


def check(path, wb, radius, sign, res):
    name = os.path.basename(path)[:-4]
    # 2B2: crash rows (car_crash > 0: no model step, the crash's own law, rules_car_crash.py) are left out
    rows = [r for r in csv.DictReader(open(path)) if r.get('char') == 'car' and r.get('mode') == '10' and 'car_step' in r and not f(r.get('car_crash', 0)) > 0]
    if not rows:
        res.append({'scenario': name, 'status': 'NO_ROWS'}); print(f'{name}: no car Drive rows with model columns'); return 2
    p = cm.Params(WB=wb)
    # 2A fix: collisions are not in the model (the capsule's blocking hit rewrites Velocity between two steps): car_slope_ramp's
    # push against the refused 35 deg face, from `car_climb` to the end of that placement, is left out (counted)
    segs, cur, climb, nclimb = [], [], False, 0
    for r in rows:
        ev = r['events'].split()
        if 'teleport' in ev or any(t.startswith('car_crash_end') for t in ev):   # 2B2: a crash end resets the model like a placement
            climb = False
            if cur:
                segs.append(cur); cur = []
        if 'car_climb' in ev and not V6_NO_CLIMB: climb = True   # v6 (2B repair 2, lead D52): the 35 deg face is driven on: no rows left out
        if climb:
            nclimb += 1; continue
        cur.append(r)
    segs.append(cur)
    one = {'n': 0, 'skipped': 0, 'speed': 0.0, 'yaw': 0.0, 'slip': 0.0, 'steer': 0.0, 'gear': 0, 'fail': 0, 'worst_frame': None}
    opn = {'n': 0, 'speed': 0.0, 'yaw': 0.0, 'slip': 0.0, 'shift_off': 0, 'fail': 0, 'worst_frame': None}
    for seg in segs:
        seg = [r for r in seg if int(f(r['car_n'])) > 0]
        if len(seg) < 2:
            continue
        # ---- one-step
        mo = cm.Model(p); state_from(mo, seg[0], 0.0); revt = 0.0
        for a, b in zip(seg, seg[1:]):
            dn = int(f(b['car_step']) - f(a['car_step']))
            m = cm.Model(p); state_from(m, a, revt)
            th, br, st, hb, gl, gt, sl = inputs(b)
            wa, sc = env(b)
            s0 = start_of(b)
            if dn != 1:
                one['skipped'] += 1
                for _ in range(max(dn, 0)):
                    m.Step(th, br, st, hb, f(b['car_dt']) / max(dn, 1), gl, gt, sl, radius, sign, wa, sc)
                revt = m.RevT; continue
            if s0 is not None:
                m.VL, m.VT, m.YawRate = s0   # 2B1: what the step really started from
            m.Step(th, br, st, hb, f(b['car_dt']), gl, gt, sl, radius, sign, wa, sc)
            m.YawRate += kick_of(b)   # 2B1: a 3.9 contact's yaw kick after the step (logged in the same row)
            revt = m.RevT
            es = math.hypot(m.VL * 100 - f(b['car_vl']), m.VT * 100 - f(b['car_vt']))
            ey = abs(math.degrees(m.YawRate) - f(b['yaw_rate']))
            esl = abs(math.degrees(m.Slip) - f(b['slip']))
            est = abs(math.degrees(m.Steer) - f(b['steer_deg']))
            eg = m.Gear != int(f(b['gear']))
            one['n'] += 1
            bad = es > 0.05 or ey > 0.01 or esl > 0.01 or est > 0.001 or eg
            if es > one['speed']: one['speed'] = es; one['worst_frame'] = b['frame']
            one['yaw'] = max(one['yaw'], ey); one['slip'] = max(one['slip'], esl); one['steer'] = max(one['steer'], est)
            one['gear'] += int(eg); one['fail'] += int(bad)
        # ---- open loop
        m = cm.Model(p); state_from(m, seg[0], 0.0)
        shifts_game = [int(f(r['car_step'])) for a, r in zip(seg, seg[1:]) if int(f(r['gear'])) > int(f(a['gear']))]
        shifts_mir = []
        for j, (a, b) in enumerate(zip(seg, seg[1:])):
            dn = max(int(f(b['car_step']) - f(a['car_step'])), 1)
            th, br, st, hb, gl, gt, sl = inputs(b)
            wa, sc = env(b)
            s0 = start_of(b)
            if s0 is not None and dn == 1:
                dv = math.hypot(s0[0] - m.VL, s0[1] - m.VT) * 100.0
                dy = abs(math.degrees(s0[2] - m.YawRate))
                if dv > 0.5 + 0.0005 * 100.0 * math.hypot(m.VL, m.VT) or dy > 0.05:
                    # 2B1: something outside the model rewrote the car between two steps: take the logged start over
                    opn['resync'] = opn.get('resync', 0) + 1
                    if not explained(seg, j + 1):
                        opn['unexplained'] = opn.get('unexplained', 0) + 1; opn['fail'] += 1
                        opn.setdefault('unexplained_frames', []).append(b['frame'])
                    m.VL, m.VT, m.YawRate = s0
            g0 = m.Gear
            for _ in range(dn):
                m.Step(th, br, st, hb, f(b['car_dt']) / dn, gl, gt, sl, radius, sign, wa, sc)
            m.YawRate += kick_of(b)
            if m.Gear > g0:
                shifts_mir.append(int(f(b['car_step'])))
            vg = math.hypot(f(b['car_vl']), f(b['car_vt']))
            vm = 100 * math.hypot(m.VL, m.VT)
            es = abs(vm - vg); ey = abs(math.degrees(m.YawRate) - f(b['yaw_rate'])); esl = abs(math.degrees(m.Slip) - f(b['slip']))
            opn['n'] += 1
            bad = es > 0.002 * vg + 1.0 or ey > 0.01 * abs(f(b['yaw_rate'])) + 0.05 or esl > 0.05
            if es > opn['speed']: opn['speed'] = es; opn['worst_frame'] = b['frame']
            opn['yaw'] = max(opn['yaw'], ey); opn['slip'] = max(opn['slip'], esl); opn['fail'] += int(bad)
        off = 0
        for sg in shifts_game:
            if not any(abs(sg - sm) <= 1 for sm in shifts_mir):
                off += 1
        off += abs(len(shifts_game) - len(shifts_mir))
        opn['shift_off'] += off; opn['fail'] += int(off > 0)
        opn.setdefault('shifts', []).append({'game': shifts_game, 'mirror': shifts_mir})
    ok = one['fail'] == 0 and opn['fail'] == 0 and one['n'] > 0
    print(f'{name}: ONE-STEP {one["n"]} steps ({one["skipped"]} rows with 0 / 2+ steps skipped): worst speed {one["speed"]:.5f} cm/s '
          f'(<= 0.05; frame {one["worst_frame"]}), yaw rate {one["yaw"]:.5f} deg/s (<= 0.01), slip {one["slip"]:.5f} deg (<= 0.01), '
          f'steer {one["steer"]:.6f} deg (<= 0.001), gear mismatches {one["gear"]}; failing steps {one["fail"]}')
    print(f'{name}: OPEN-LOOP {opn["n"]} steps in {len(segs)} segments: worst speed {opn["speed"]:.4f} cm/s (<= 0.2 % + 1; frame '
          f'{opn["worst_frame"]}), yaw rate {opn["yaw"]:.5f} deg/s, slip {opn["slip"]:.5f} deg; upshifts off by > 1 step {opn["shift_off"]}; '
          f'failing steps {opn["fail"]}{f"; climb rows left out {nclimb}" if nclimb else ""}; external rewrites resynced '
          f'{opn.get("resync", 0)} (unexplained {opn.get("unexplained", 0)}{(" frames " + str(opn["unexplained_frames"][:5])) if opn.get("unexplained") else ""})'
          f'  -> {"PASS" if ok else "FAIL"}')
    res.append({'scenario': name, 'status': 'PASS' if ok else 'FAIL', 'one_step': one, 'open_loop': opn})
    return 0 if ok else 1


def main(argv):
    out, wb, wheels, paths = None, None, None, []
    i = 0
    while i < len(argv):
        if argv[i] == '--json': out = argv[i + 1]; i += 2; continue
        if argv[i] == '--wb': wb = float(argv[i + 1]); i += 2; continue
        if argv[i] == '--wheels': wheels = argv[i + 1]; i += 2; continue
        paths.append(argv[i]); i += 1
    wb0, radius, sign = wheel_params(wheels or f'{RJ_ROOT}/SourceArt/car/proxy/wheels_proxy.json')
    wb = wb if wb is not None else wb0
    res, rc = [], 0
    for pth in paths:
        rc = max(rc, check(pth, wb, radius, sign, res))
    if out:
        json.dump({'results': res, 'wb_m': wb}, open(out, 'w'), indent=1)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
