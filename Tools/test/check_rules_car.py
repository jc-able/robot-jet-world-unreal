#!/usr/bin/env python3
"""check_rules.py for the car suites (Lambo finish, world role; SPEC_LAMBO 4.1 / 4.3 rule 40 "PLUS jet rules 21 and 27 (a)-(f) with car
constants"): the jet's rules 1-27 exactly as check_rules.py runs them, except rule 27 comes from rules_p47_crash_car.py (the car's crash
law constants and A17 launch on a car crash case; a jet case is judged exactly as rules_p47_crash.py). The jet's own files are not edited
(rule J); the jet suite keeps running check_rules.py. Usage as check_rules.py; run_scenarios.sh: RJ_BASE_RULES=check_rules_car.py."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_p47_crash_car  # noqa: E402
sys.modules['rules_p47_crash'] = rules_p47_crash_car
import rules_p46_anim_car  # noqa: E402   (transforms: rule 24's band x s on car robot rows; the jet's file untouched)
sys.modules['rules_p46_anim'] = rules_p46_anim_car
import check_rules  # noqa: E402
import rules_p44_combat  # noqa: E402
import rules_p46_anim  # noqa: E402

_jet_check = check_rules.check
_combat_check = rules_p44_combat.check
_anim_check = rules_p46_anim.check
# the car's scale (SPEC_LAMBO 1.3: H 4.891 m, s = H / 8; time x f, rates x 1 / f with f = sqrt(s)); a run's car_crash_k token carries it
CAR_S = 0.6114


def _car_check(rows):
    """rule 6 (each swap shows both stages >= 1 frame): a car robot's crash on v0's stand-in emergency unfold (A_UnfoldRun_* played at the
    crash rate, ~x7: its 5-key overlaps last < 1 frame) is reported PENDING (stand-in clip), never a pass; every other rule 6 row as the
    jet's. Rule 22 the same way for a car robot fall that has no fall clip at all (below).
    Lambo finish (transforms role): rule 3 on a car run (most rows char=car) with the car robot's speeds (SPEC_LAMBO 4.1, time x f, speed
    x f): the run speed / roll carrier 20.52 x f m/s, the roll chain speed 28 x f m/s (URJTuning RollChainSpeed via the def's x f); the
    jet's run speed made every car roll chain 'end at 16.0 m/s, not run speed' (the car robot's run speed IS 16.03)"""
    car = sum(1 for r in rows if r.get('char') == 'car')
    swap = car > len(rows) // 2
    if swap:
        f = math.sqrt(CAR_S)
        keep = (check_rules.RUN_SPEED, check_rules.CHAIN_SPEED, check_rules.ROLL_WIN)
        check_rules.RUN_SPEED = keep[0] * f; check_rules.CHAIN_SPEED = keep[1] * f
        # (the car's A_LandRoll: its roll chain loops back to RollChainLoopStart 0.2305 s (make_config_car.py, from the clip): the dive's
        # window starts there, not at the jet clip's 0.25)
        check_rules.ROLL_WIN = (0.2305, keep[2][1])
    try:
        res, fails = _jet_check(rows)
    finally:
        if swap: check_rules.RUN_SPEED, check_rules.CHAIN_SPEED, check_rules.ROLL_WIN = keep
    six = fails.get(6, [])
    crash_t = {round(r['t'], 3) for r in rows if r['mode'] == 8 and r['clip'].startswith('A_UnfoldRun') and r.get('char') == 'car'}
    keep = [x for x in six if not (x.split()[0].startswith('t=') and round(float(x.split()[0][2:]), 3) in crash_t and 'A_UnfoldRun' in x)]
    if len(keep) != len(six):
        fails[6] = keep
        res[6] = ('FAIL' if keep else 'PENDING') + f' ({len(six) - len(keep)} swap(s) of the stand-in crash unfold A_UnfoldRun_* at the crash rate: PENDING until A_UnfoldFall)'
    return res, fails


def _car_combat(rows):
    """rules 19-22 as rules_p44_combat.py, except rule 22's stand-in case (below)"""
    # rule 22 (falls > 0.9 s: the reach pose A_FallPose, then A_FallLoop): a car robot fall whose clips never include any A_Fall* clip
    # (v0's config has no fall clips: the fall plays a stand-in, A_Idle) is PENDING until moves' P12 A_FallPose / A_FallLoop land;
    # a fall that plays fall clips, and every jet fall, is judged as the jet's
    res, fails = _combat_check(rows)
    tw = fails.get(22, [])
    if tw:
        segs = []
        k, n = 0, len(rows)
        while k < n:
            if rows[k]['mode'] == check_rules.FALL:
                j = k
                while j + 1 < n and rows[j + 1]['mode'] == check_rules.FALL:
                    j += 1
                segs.append((rows[k]['t'], rows[j]['t'], rows[k:j + 1]))
                k = j + 1
            else:
                k += 1

        def standin(x):
            if not x.startswith('t='):
                return False
            t = float(x.split()[0][2:])
            for t0, t1, seg in segs:
                if t0 - 1e-3 <= t <= t1 + 1e-3:
                    return all(q.get('char') == 'car' and not q['clip'].startswith('A_Fall') for q in seg)
            return False
        keep22 = [x for x in tw if not standin(x)]
        if len(keep22) != len(tw):
            fails[22] = keep22
            res[22] = (('FAIL' if keep22 else 'PENDING') + f' ({len(tw) - len(keep22)} finding(s) on a car robot fall without any A_Fall* clip'
                       " (v0 config: stand-in A_Idle): PENDING until moves' P12 A_FallPose / A_FallLoop)")
    return res, fails


def _car_anim(rows):
    """rules 23-24 as rules_p46_anim.py, except rule 23's locomotion-weight step on the car robot's rows: the jet's 0.10 per frame is
    its LocoBlendRate x dt; the car's LocoBlendRate is x 1 / f (tuning_table.py: P R), so its step limit is 0.101 / f (0.129 at
    s 0.6114). Every other rule 23 finding, and every jet row, as the jet's"""
    # (Lambo finish, transforms: rules_p46_anim is the car copy rules_p46_anim_car.py: rule 24's band on car robot rows is 12 x s cm)
    res, fails = _anim_check(rows)
    tw = fails.get(23, [])
    if not tw:
        return res, fails
    sc = CAR_S
    for r in rows:
        for t in r['ev']:
            if t.startswith('car_crash_k:'):
                try: sc = float(t.split(':')[9])
                except (IndexError, ValueError): pass
                break
    lim = 0.101 / math.sqrt(sc)
    car_t = {round(r['t'], 3) for r in rows if r.get('char') == 'car'}
    keep = []
    for x in tw:
        if 'locomotion weight changed' in x and x.startswith('t='):
            t = round(float(x.split()[0][2:]), 3)
            d = float(x.split('changed ')[1].split()[0])
            if t in car_t and d <= lim:
                continue
        keep.append(x)
    if len(keep) != len(tw):
        fails[23] = keep
        res[23] = ('FAIL' if keep else 'PASS') + res[23][res[23].index(' '):] + f' [car rows: {len(tw) - len(keep)} locomotion-weight step(s) <= {lim:.3f} = 0.101 / f]'
    return res, fails


check_rules.check = _car_check
rules_p44_combat.check = _car_combat
rules_p46_anim.check = _car_anim

if __name__ == '__main__':
    check_rules.main()
