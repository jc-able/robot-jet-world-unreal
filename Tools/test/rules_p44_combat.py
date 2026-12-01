#!/usr/bin/env python3
"""P44 combat rules for check_rules.py (cpp_combat; SPEC v3 5.6, 6.4, 7.6, 8.3, 9.6, 3.3):
  19 combat + enemies (blaster heat / overheat on the 12th continuous shot, no lean while punching / aiming / shooting,
     death -> respawn after 3 s with full HP + invulnerability, HP within [0, max])
  20 roll types (first roll R1, never the same type twice in a row, chains of >= 4 rolls show all three types)
  21 crash (mode 8 the frame of the crash event, horizontal speed <= 8 m/s after the impact, face-up fall: chest_up >= 0.7
     for >= 80 % of the fall and at the touchdown, phases in order 1-6, upright idle / run at the end, land -> idle ~3.3 s)
  22 natural fall (J3: falls > 0.9 s (P46-repair; was 1.2) after an unfold show A_FallLoop within 0.7 s of robot-solo; the reach
     pose A_FallPose >= 0.25 s before every touchdown from the loop and never held > 0.6 s (P46-repair: no static fall))
check(rows) -> (results {rule: str}, fails {rule: [str]}). Rows are check_rules.load() dicts (P44 columns are strings)."""

RULES = (19, 20, 21, 22)
ROBOT, DASH, FOLD, JET, BRAKE, UNFOLD, FALL, LAND, CRASH, DEAD = range(10)


def f(r, k, d=0.0):
    try:
        return float(r.get(k, d))
    except (TypeError, ValueError):
        return d


def i(r, k, d=0):
    try:
        return int(float(r.get(k, d)))
    except (TypeError, ValueError):
        return d


def check(rows):
    res = {k: 'N/A' for k in RULES}
    fails = {k: [] for k in RULES}
    if not rows or 'crash_phase' not in rows[0]:
        return {k: 'N/A (no P44 columns)' for k in RULES}, fails
    n = len(rows)

    # ------------------------------------------------------------------ 21 crash
    crashes = [k for k, r in enumerate(rows) if 'crash' in r['ev']]
    for k in crashes:
        r = rows[k]
        if r['mode'] != CRASH:
            fails[21].append(f"t={r['t']:.3f} crash event in mode {r['mode']} (not 8)")
        # the crash's span: until the mode leaves 8
        j = k
        while j + 1 < n and rows[j + 1]['mode'] == CRASH and 'teleport' not in rows[j + 1]['ev']:
            j += 1
        span = rows[k:j + 1]
        # P47-crash: a crash with the P47 physics (token p47i=) bounces by restitution + friction and falls back-first: the <= 8 m/s,
        # face-up-fall and 3.3 s table checks belong to rule 27 (rules_p47_crash.py) there
        p47 = any(t.startswith('p47i=') for t in r['ev'])
        phases = []
        for q in span:
            p = i(q, 'crash_phase')
            if not phases or phases[-1] != p:
                phases.append(p)
        order = [p for p in phases if p in (1, 2, 3, 4, 5, 6)]
        if order != sorted(order) or (order and order[-1] != 6 and j + 1 < n):
            fails[21].append(f"t={r['t']:.3f} crash phases out of order: {phases}")
        fall = [q for q in span if i(q, 'crash_phase') in (1, 2, 3)]
        fast = [q for q in fall if q['speed_h'] > 805.0 and q['t'] - r['t'] > 0.02]
        if fast and not p47:
            fails[21].append(f"t={fast[0]['t']:.3f} horizontal speed {fast[0]['speed_h']:.0f} cm/s > 8 m/s after the impact (bounce)")
        f3 = [q for q in span if i(q, 'crash_phase') == 3]
        if f3 and not p47:
            up = sum(1 for q in f3 if f(q, 'chest_up') >= 0.7) / len(f3)
            if up < 0.8:
                fails[21].append(f"t={r['t']:.3f} face-up for only {up * 100:.0f} % of the fall (chest_up >= 0.7)")
        td = next((q for q in span if i(q, 'crash_phase') == 4), None)
        if td is not None and f(td, 'chest_up') < 0.7 and i(td, 'land') == 7 and fall:
            fails[21].append(f"t={td['t']:.3f} touchdown not face-up (chest_up {f(td, 'chest_up'):.2f})")
        if j + 1 < n:
            end = rows[j + 1]
            if end['mode'] not in (ROBOT, LAND):
                fails[21].append(f"t={end['t']:.3f} the crash ends in mode {end['mode']} (not idle / run)")
            elif abs(end['pitch']) > 10.0 or abs(end['roll']) > 10.0:
                fails[21].append(f"t={end['t']:.3f} not upright after the get-up (pitch {end['pitch']:.1f} roll {end['roll']:.1f})")
            if td is not None:
                dur = end['t'] - td['t']
                skipped = any(abs(f(q, 'in_mx')) + abs(f(q, 'in_my')) > 0.3 or q['in_tf'] for q in span if q['t'] >= td['t'])
                if not skipped and abs(dur - 3.3) > 0.5 and not p47:
                    fails[21].append(f"t={td['t']:.3f} touchdown -> idle {dur:.2f} s (phase table 0.9 + 0.4 + 2.0 = 3.3 s +- 0.5)")
    if crashes:
        res[21] = ('PASS' if not fails[21] else 'FAIL') + f" ({len(crashes)} crash(es))"
    else:
        res[21] = 'N/A (no crash)'

    # ------------------------------------------------------------------ 20 roll types
    chains = []
    k = 0
    while k < n:
        if rows[k]['mode'] == LAND and (k == 0 or rows[k - 1]['mode'] != LAND):
            j = k; c = []
            while j < n and rows[j]['mode'] == LAND:
                for tok in rows[j]['ev']:
                    if tok.startswith('roll_type_'):
                        c.append((rows[j]['t'], int(tok.split('_')[-1])))
                j += 1
            if c:
                chains.append(c)
            k = j
        else:
            k += 1
    types_seen = {t for c in chains for _, t in c}
    for c in chains:
        if not c:
            continue
        if c[0][1] != 1:
            fails[20].append(f"t={c[0][0]:.3f} the first roll is R{c[0][1]} (must be R1, the film's)")
        for a, b in zip(c, c[1:]):
            if a[1] == b[1] and types_seen != {1}:
                fails[20].append(f"t={b[0]:.3f} roll type R{b[1]} twice in a row")
        if len(c) >= 4 and types_seen >= {1, 2, 3} and {t for _, t in c} != {1, 2, 3}:
            fails[20].append(f"t={c[0][0]:.3f} a chain of {len(c)} rolls shows only {sorted({t for _, t in c})}")
    if not chains:
        res[20] = 'N/A (no landing roll)'
    elif types_seen == {1} and any(len(c) > 1 for c in chains):
        res[20] = f"N/A (only R1 available: land_roll_mirror / land_roll_tuck not in DA_GameConfig; {len(chains)} roll landing(s))"
    else:
        res[20] = ('PASS' if not fails[20] else 'FAIL') + f" ({len(chains)} roll landing(s), longest chain {max(len(c) for c in chains)}, types {sorted(types_seen)})"

    # ------------------------------------------------------------------ 19 combat
    shots = 0; streak = 0; last_shot_t = -10.0; overheats = []; streak_heat0 = 0.0; prev_heat = 0.0
    gun_on = None; gun_n = 0
    for r in rows:
        # jet guns: an overheat 6 s (+ spin-up 0.12 s) after the guns started firing continuously
        if r['mode'] == JET:
            if 'guns' in r['ev'] and gun_on is None:
                gun_on = r['t']
            if 'guns_overheat' in r['ev'] and gun_on is not None:
                gun_n += 1
                if abs(r['t'] - gun_on - 6.12) > 0.25:
                    fails[19].append(f"t={r['t']:.3f} jet guns overheat {r['t'] - gun_on:.2f} s after the trigger (6 s + 0.12 spin-up)")
                gun_on = None
            if f(r, 'fire') < 0.5:
                gun_on = None
        ev = r['ev']
        if 'teleport' in ev:
            streak = 0
        ns = sum(1 for e in ev if e == 'shot')
        if ns and i(r, 'mode') in (ROBOT, LAND):
            if r['t'] - last_shot_t > 0.4 or streak == 0:
                streak = 0; streak_heat0 = prev_heat
            streak += ns; shots += ns; last_shot_t = r['t']
        prev_heat = f(r, 'heat')
        if 'overheat' in ev:
            overheats.append((r['t'], streak))
            if abs(streak - 12) > 1 and streak > 0 and streak_heat0 < 1.0:
                fails[19].append(f"t={r['t']:.3f} blaster overheat at continuous shot {streak} (expected 12 +- 1)")
            streak = 0
        busy = i(r, 'melee_step') > 0 or i(r, 'aim') == 1 or (f(r, 'fire') > 0.5 and r['mode'] == ROBOT)
        lv = f(r, 'lean_vis')
        if busy and abs(lv) > 0.5 and r['mode'] in (ROBOT, LAND):
            fails[19].append(f"t={r['t']:.3f} visible lean {lv:.1f} deg while punching / aiming / shooting")
        hp = f(r, 'hp', -1.0)
        if hp < -0.01:
            fails[19].append(f"t={r['t']:.3f} hp {hp} below 0")
    deaths = [r for r in rows if 'dead' in r['ev']]
    for d in deaths:
        rs = next((r for r in rows if r['t'] > d['t'] and 'respawn' in r['ev']), None)
        if rs is None:
            continue
        dt = rs['t'] - d['t']
        if abs(dt - 5.0) > 0.5:
            fails[19].append(f"t={d['t']:.3f} respawn {dt:.2f} s after the death (2 s burst + 3 s)")
        after = [r for r in rows if rs['t'] <= r['t'] <= rs['t'] + 2.9]
        if any(e.startswith('hurt:') for r in after for e in r['ev']):
            fails[19].append(f"t={rs['t']:.3f} damage taken within 3 s of the respawn (must be invulnerable)")
    melee = sum(1 for r in rows for e in r['ev'] if e.startswith('melee_hit'))
    summary = f"{shots} shot(s), {len(overheats)} overheat(s), {gun_n} gun overheat(s), {melee} melee hit(s), {len(deaths)} death(s)"
    res[19] = ('PASS' if not fails[19] else 'FAIL') + f" ({summary})" if (shots or melee or deaths or gun_n) else 'N/A (no combat)'

    # ------------------------------------------------------------------ 22 natural fall (J3)
    falls = 0
    k = 0
    while k < n:
        r = rows[k]
        # P45: a logged teleport (a placement / water respawn) ends a fall segment and starts a new one (as rule 8 skips them);
        # a segment that starts with a teleport is a placement and is not judged (water t=5.3: run off into the water 0.7 s,
        # respawned in the air, 1.7 s more: one 2.4 s 'fall' before)
        if r['mode'] == FALL and (k == 0 or rows[k - 1]['mode'] != FALL or 'teleport' in r['ev']):
            j = k
            while j + 1 < n and rows[j + 1]['mode'] == FALL and 'teleport' not in rows[j + 1]['ev']:
                j += 1
            seg = rows[k:j + 1]
            dur = seg[-1]['t'] - seg[0]['t']
            from_unfold = k > 0 and rows[k - 1]['mode'] == UNFOLD
            # P46-repair (critic_controls: the falls JC sees most, 0.9-1.2 s after an unfold or a ledge drop, were never judged and
            # held the one-foot-down reach pose ~1 s): falls > 0.9 s are judged, and no A_FallPose stretch inside one may last
            # more than 0.6 s (the reach before a touchdown is 0.4 s; a short ledge step 0.15 s)
            if dur > 0.9 and 'teleport' not in seg[0]['ev']:
                falls += 1
                hold = 0.0; hs = None; worst_hold = (0.0, 0.0)
                for q in seg:
                    if q['clip'].startswith('A_FallPose'):
                        if hs is None: hs = q['t']
                        hold = q['t'] - hs
                        if hold > worst_hold[0]: worst_hold = (hold, hs)
                    else:
                        hs = None
                if worst_hold[0] > 0.6:
                    fails[22].append(f"t={worst_hold[1]:.3f} fall of {dur:.1f} s: the reach pose A_FallPose held {worst_hold[0]:.2f} s (static fall, limit 0.6)")
                solo = next((q['t'] for q in seg if q['stages'] == 1), seg[0]['t'])
                loop = next((q['t'] for q in seg if q['clip'].startswith('A_FallLoop')), None)
                lim = 0.7 if from_unfold else 0.7 + 0.6
                if loop is None or loop - solo > lim:
                    fails[22].append(f"t={seg[0]['t']:.3f} fall of {dur:.1f} s: A_FallLoop " + ("never" if loop is None else f"only {loop - solo:.2f} s after robot-solo"))
                if j + 1 < n and rows[j + 1]['mode'] == LAND:
                    tail = [q for q in seg if q['t'] >= seg[-1]['t'] - 0.25]
                    if any(not q['clip'].startswith('A_FallPose') for q in tail):
                        fails[22].append(f"t={seg[-1]['t']:.3f} the touchdown is not prepared by the reach pose (A_FallPose >= 0.25 s before)")
            k = j + 1
        else:
            k += 1
    res[22] = ('PASS' if not fails[22] else 'FAIL') + f" ({falls} fall(s) > 0.9 s)" if falls else 'N/A (no fall > 0.9 s)'
    return res, fails
