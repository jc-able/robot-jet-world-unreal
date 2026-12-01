#!/usr/bin/env python3
"""Lambo finish (world role, Mon Nov 30 2026): the car's place in the world, rules written from SPEC_LAMBO v2.4 (0.3 A5 / A9 / A15 /
A19, 3.8, 3.9, 4.3 rules 40 / 41, 4.5) before the first run; any change after a run is listed in docs/status/lambo_world.md.
Called by rules_car.py for every CSV (check(scen, rows, cue_rows, o)); growth(o) after all files (40r across car_crash_30/60/97).

  41   [car_switch] (a) every swap (char_swap:<from>:<to>:<from name>:<to name>) happens on a row of the old pawn on foot on the ground
       (mode 0 Robot or 7 Land) at the dip's darkest point (dip 1.0); the next row is the other character (char)
       (b) every probe press (sw_case:<name>:<expect>) gets its outcome within the dip (0.25 s): expect swap = a char_swap, expect
       deny:<why> = char_switch_deny:<why> on that row; the cases stand, run, air, fold, drive, unfold, after_unfold, downed, cooldown
       each present (the held-input probe of 3.9 / A15: only the allowed cases switch)
       (c) never two visible players: other_vis 0 on every row outside the load warm-up (warm 1 = behind the spawn fade)
       (d) the parked pawn never ticks: other_ticks constant while other_parked 1 between two swaps
       (e) the parked pawn writes no cues and no loops: no cue-log row owned by the parked pawn while it is parked
       (f) jet -> car -> jet x 5: switch_n reaches 10
       (g) the 5 s hint after each switch: hint_on 1 from the row after the swap for 5 s (+- 1 frame) or until the next swap
       (h) a running switch: the new robot's horizontal speed <= its run speed (car 1603.4, jet 2050 cm/s, + 1); HP copied (+- 0.5)
       (i) the first switch frame (real_ms of the first row after the first swap) <= 33 ms: gated on a rendered run (-rjshots in the
       log), reported otherwise
  19f  [car_first_launch] (A19) the start is the car robot at DA_Car.StreetStart within 1 cm (x, y, z) / 1 deg; hint_on 1 from the
       spawn (hint_start) for 5 s +- 1 frame, then 0 (until the switch); the switch's choice reaches the scratch settings file
       (fl_saved:jet) and JC's real settings file is unchanged (fl_real_md5_start == fl_real_md5_end)
  a9   [car_guns] the rounds leave from CarGun_L / _R at the car's front (each car_gun token within the body box's front 60 cm,
       |y| <= the half width, between the ground and the roof); shots and hits on the dummy (hit:), metal hits in the cue log while it
       lives and none after its kill (car_guns_kill; > 0.05 s after it), the wall's gun_impact after it, a missile (missile token);
       three hits taken -> three car_jolt tokens, |jolt_hit_p|, |jolt_hit_r| <= 1.5 deg on every row and 0 again within 0.15 s + 1 frame
  b7   [car_enemies] (a) no enemy punch on the car: no enemy-owned punch_whoosh in the cue log while the player's row is Drive (mode 10)
       (b) fist to target bone <= 1.5 m on each hit frame, both sizes (melee_fist: the car robot's punches; melee_fist_in: the enemies')
       (c) the gun lead vs the car at speed: lead_miss (the car's body box centre from the aimed line, before the aim error) <= 240 cm
       (the half length) on >= 90 % of the samples with the car above 40 m/s; >= 1 sample above 40 m/s (else PENDING)
       (d) shot + metal-hit cues: the car robot's blaster_fire and the car's guns (guns / shot tokens in Drive rows) both fire; no
       player bullet_hit_metal within 5 m of a kill's last hit in the 1 s after the kill
  40r  [car_crash_*, -rjchar=car] the real car crashes as the robot (car_crash_path:robot, never the proxy tumble: car_crash 0 on
       every row): mode 8 from the crash row, the emergency transform p47u <= 0.30 s, the launch the robot takes (p47i v') = the
       movement's car_crash_v v' within 1 cm/s, a touchdown and a get-up within 15 s; growth(): apex, air time and landing distance
       EACH grow by >= 30 % from 30 to 60 and from 60 to 97 m/s (A17)
"""
import math

RUN = {'car': 1603.4, 'jet': 2050.0}
DIP = 0.25
ROBOT_CRASH = {}   # scenario -> (apex m, air s, dist m) for growth()


def f(x, d=float('nan')):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def toks(r, pre):
    return [t[len(pre):] for t in r['events'].split() if t.startswith(pre)]


def add(o, scen, rule, ok, msg, pending=False):
    o.add(scen, rule, 'PENDING' if pending else ('PASS' if ok else 'FAIL'), msg)


def check(scen, rows, cues, o):
    if not rows or 'hint_on' not in rows[0]:
        return
    if 'car_switch' in scen:
        rule41(scen, rows, cues, o)
    if 'car_first_launch' in scen:
        rule_first_launch(scen, rows, o)
    if 'car_guns' in scen:
        rule_guns(scen, rows, cues, o)
    if 'car_enemies' in scen:
        rule_enemies(scen, rows, cues, o)
    if 'car_relatch' in scen:
        rule_relatch(scen, rows, o)
    if any('car_crash_path:robot' in r['events'] or 'car_crash_path:proxy' in r['events'] for r in rows):
        rule40r(scen, rows, o)


def rule41(scen, rows, cues, o):
    n = len(rows)
    swaps = [i for i, r in enumerate(rows) if toks(r, 'char_swap:')]
    # (a)
    bad = []
    for i in swaps:
        r = rows[i]
        fr, to, _, _ = toks(r, 'char_swap:')[0].split(':')
        nxt = rows[i + 1] if i + 1 < n else None
        if r['mode'] not in ('0', '7') or abs(f(r['dip']) - 1.0) > 1e-3 or not nxt or nxt['char'] != to or r['char'] != fr:
            bad.append(f"t={r['t']} mode {r['mode']} dip {r['dip']} {fr}->{to} next char {nxt['char'] if nxt else '-'}")
    add(o, scen, '41a', swaps and not bad, f'{len(swaps)} swaps, on foot at the darkest dip frame and the next row the other robot; bad {bad[:3]}')
    # (b)
    want = {}
    badb = []
    for i, r in enumerate(rows):
        for c in toks(r, 'sw_case:'):
            name, exp = c.split(':', 1)
            t0 = f(r['t'])
            got = None
            for j in range(i, n):
                if f(rows[j]['t']) - t0 > DIP:
                    break
                if toks(rows[j], 'char_swap:'):
                    got = 'swap'; break
                d = toks(rows[j], 'char_switch_deny:')
                if d:
                    got = 'deny:' + d[0]; break
                a = toks(rows[j], 'char_switch_abort:')
                if a:
                    got = 'abort:' + a[0]; break
            want.setdefault(name, []).append((exp, got))
            if got != exp:
                badb.append(f'{name} t={t0:.2f}: want {exp}, got {got}')
    need = ['stand', 'run', 'air', 'fold', 'drive', 'unfold', 'after_unfold', 'downed', 'cooldown', 'room']
    miss = [k for k in need if k not in want]
    add(o, scen, '41b', not badb and not miss, f'probe presses {sum(len(v) for v in want.values())} ({", ".join(f"{k}:{v[0][1]}" for k, v in want.items())}); '
        f'wrong {badb[:4]}; missing cases {miss}')
    # (c)
    vis = [r['t'] for r in rows if r['warm'] == '0' and r['other_vis'] == '1']
    add(o, scen, '41c', not vis, f'rows with the other robot visible outside the warm-up: {len(vis)} (first {vis[:3]})')
    # (d)
    badd = []
    prev = None
    for i, r in enumerate(rows):
        if r['other_parked'] != '1' or r['warm'] == '1':
            prev = None; continue
        if prev is not None and r['switch_n'] == prev['switch_n'] and r['other_ticks'] != prev['other_ticks']:
            badd.append(r['t'])
        prev = r
    add(o, scen, '41d', not badd, f'rows where the parked robot ticked: {len(badd)} (first {badd[:3]})')
    # (e) parked intervals by name
    ivals = []
    if swaps:
        t_prev = -1e9
        first = toks(rows[swaps[0]], 'char_swap:')[0].split(':')
        parked = first[3]
        for i in swaps:
            fr, to, fn, tn = toks(rows[i], 'char_swap:')[0].split(':')
            ivals.append((t_prev, f(rows[i]['t']), tn))
            t_prev = f(rows[i]['t']) + 0.02
        last = toks(rows[swaps[-1]], 'char_swap:')[0].split(':')
        ivals.append((t_prev, 1e9, last[2]))
    bade = [c for c in cues for (a, b, nm) in ivals if c.get('owner') == nm and a <= f(c['t']) < b]
    add(o, scen, '41e', bool(cues) and not bade, f'cue-log rows {len(cues)}; rows of the parked robot while parked: {len(bade)} '
        f'(first {[(x["t"], x["owner"], x["key"]) for x in bade[:3]]})', pending=not cues)
    # (f)
    mx = max(int(f(r['switch_n'], 0)) for r in rows)
    add(o, scen, '41f', mx >= 10, f'swaps {mx} (want >= 10: jet -> car -> jet x 5)')
    # (g)
    badg = []
    for k, i in enumerate(swaps):
        t0 = f(rows[i]['t'])
        tend = f(rows[swaps[k + 1]]['t']) if k + 1 < len(swaps) else 1e9
        on = [r for r in rows[i + 1:] if f(r['t']) < tend and r['hint_on'] == '1']
        off_early = [r for r in rows[i + 1:] if f(r['t']) < min(tend, t0 + 5.0 - 1.5 / 60.0) and r['hint_on'] == '0']
        on_late = [r for r in rows[i + 1:] if t0 + 5.0 + 1.5 / 60.0 < f(r['t']) < tend and r['hint_on'] == '1']
        if off_early or on_late or not on:
            badg.append(f't={t0:.2f}: off early {len(off_early)}, on late {len(on_late)}')
    add(o, scen, '41g', swaps and not badg, f'the hint after {len(swaps)} swaps: {badg[:3] or "5 s each (or to the next swap)"}')
    # (h)
    badh, nrun = [], 0
    for i in swaps:
        if i + 1 >= n or i < 1:
            continue
        a, b = rows[i - 1], rows[i + 1]   # (the swap row logs the old robot already parked: its state is the row before)
        to = toks(rows[i], 'char_swap:')[0].split(':')[1]
        if f(a['speed_h']) > 300.0:
            nrun += 1
            if f(b['speed_h']) > RUN[to] + 1.0:
                badh.append(f"t={a['t']}: {f(a['speed_h']):.0f} -> {f(b['speed_h']):.0f} cm/s (run {RUN[to]})")
        if abs(f(a['hp']) - f(b['hp'])) > 0.5:
            badh.append(f"t={a['t']}: hp {a['hp']} -> {b['hp']}")
        if f(a['speed_h']) > 300.0:
            want = min(f(a['speed_h']), RUN[to])
            if abs(f(b['speed_h']) - want) > 0.03 * want + 60.0:   # (one frame of the new robot's own acceleration / braking)
                badh.append(f"t={a['t']}: {f(a['speed_h']):.0f} cm/s -> {f(b['speed_h']):.0f} (want ~{want:.0f}: the speed carried, clamped)")
    add(o, scen, '41h', nrun >= 1 and not badh, f'running swaps {nrun}, the speed carried clamped to the new run speed and HP copied; bad {badh[:3]}')
    # (k) the new robot shows only its robot stage after a swap (on foot: stages 1; the spawn pre-warm's 31 never reappears)
    badk = []
    for i in swaps:
        for r in rows[i + 1:i + 40]:
            if toks(r, 'char_swap:'):
                break
            if r['mode'] == '0' and r['stages'] != '1':
                badk.append(f"t={r['t']} stages {r['stages']}"); break
    add(o, scen, '41k', swaps and not badk, f'rows after a swap with more than the robot stage shown: {badk[:3] or "none"}')
    # (l) the camera blend between the two arm lengths (3.9: Possess + 0.4 s): the view (the camera manager's POV, pov_*) never comes closer
    #     to the robot than 0.8 x the nearer of the two arms (no view from inside it), starts where the old view was (<= 1 m from the last
    #     pre-swap view) and reaches the new robot's own camera (cam_*) within 0.4 s + 3 frames (<= 5 cm)
    badl = []
    if 'pov_x' in rows[0]:
        def P(r, k): return (f(r[k + '_x']), f(r[k + '_y']), f(r[k + '_z']))
        def A(r): return (f(r['ax']), f(r['ay']), f(r['az']))
        for i in swaps:
            if i < 2 or i + 30 >= n:
                continue
            a_old = math.dist(P(rows[i - 1], 'pov'), A(rows[i - 1]))
            seg = [r for r in rows[i + 1:] if f(r['t']) <= f(rows[i]['t']) + 0.4 + 3.5 / 60.0]
            a_new = math.dist(P(seg[-1], 'cam'), A(seg[-1])) if seg else float('nan')
            lim = 0.8 * min(a_old, a_new)
            near = min((math.dist(P(r, 'pov'), A(r)) for r in rows[i + 1:i + 30]), default=float('nan'))
            start = math.dist(P(rows[i + 2], 'pov'), P(rows[i], 'pov')) if i + 2 < n else float('nan')
            end = math.dist(P(seg[-1], 'pov'), P(seg[-1], 'cam')) if seg else float('nan')
            if not (near >= lim and start <= 100.0 + f(rows[i + 1]['speed_h']) * 0.05 and end <= 5.0):
                badl.append(f"t={rows[i]['t']}: nearest view {near:.0f} cm (>= {lim:.0f}), start step {start:.0f} cm, end {end:.1f} cm")
        add(o, scen, '41l', swaps and not badl, f'the switch camera blend over {len(swaps)} swaps: {badl[:3] or "from the old view, never inside the robot, onto the new arm in 0.4 s"}')
    # (j) A19 bAutoCarCard: the car's control card shows by itself for 5 s after the first fold of the session (car_card on the car's rows)
    i0 = next((i for i, r in enumerate(rows) if 'car_first_fold' in r['events'].split()), None)
    if i0 is not None:
        t0 = f(rows[i0]['t'])
        span = [r for r in rows[i0:] if r['char'] == 'car' and f(r['t']) < t0 + 5.0 + 0.5]
        early = [r['t'] for r in span if f(r['t']) < t0 + 5.0 - 1.5 / 60.0 and r['car_card'] != '1']
        late = [r['t'] for r in span if f(r['t']) > t0 + 5.0 + 1.5 / 60.0 and r['car_card'] == '1']
        add(o, scen, '41j', not early and not late, f'the car card from the first fold t={t0:.2f}: off early {len(early)}, on late {len(late)} (5 s +- 1 frame)')
    # (i)
    if swaps and swaps[0] + 1 < n:
        ms = f(rows[swaps[0] + 1]['real_ms'])
        rendered = any('shot' in r['events'] for r in rows[:5])
        add(o, scen, '41i', ms <= 33.0, f'the first switch frame {ms:.1f} ms (<= 33; real time of a null-RHI run, the gate is the rendered run)')


def rule_first_launch(scen, rows, o):
    st = next((toks(r, 'fl_start:')[0] for r in rows if toks(r, 'fl_start:')), None)
    if not st:
        add(o, scen, '19f', False, 'no fl_start token'); return
    p = st.split(':')
    ch, x, y, z, yaw, wx, wy, wz, wyaw = p[0], *map(float, p[1:9])
    why = p[9] if len(p) > 9 else ''
    d = math.sqrt((x - wx) ** 2 + (y - wy) ** 2 + (z - wz) ** 2)
    dy = abs((yaw - wyaw + 180.0) % 360.0 - 180.0)
    add(o, scen, '19f:start', ch == 'car' and d <= 1.0 and dy <= 1.0, f'start {ch} ({why}) at ({x:.1f}, {y:.1f}, {z:.1f}) yaw {yaw:.2f}; want the car at ({wx:.1f}, {wy:.1f}, {wz:.1f}) yaw {wyaw:.1f}: {d:.2f} cm, {dy:.2f} deg')
    i0 = next((i for i, r in enumerate(rows) if 'hint_start' in r['events'].split()), None)
    if i0 is None:
        add(o, scen, '19f:hint', False, 'no hint_start'); return
    t0 = f(rows[i0]['t'])
    sw = next((f(r['t']) for r in rows if toks(r, 'char_swap:')), 1e9)
    on = [f(r['t']) for r in rows[i0:] if r['hint_on'] == '1' and f(r['t']) < sw]
    dur = (max(on) - t0 + f(rows[i0]['dt'])) if on else 0.0
    gaps = [r['t'] for r in rows[i0:] if f(r['t']) < t0 + 5.0 - 1.5 / 60.0 and r['hint_on'] == '0']
    late = [r['t'] for r in rows[i0:] if t0 + 5.0 + 1.5 / 60.0 < f(r['t']) < sw and r['hint_on'] == '1']
    add(o, scen, '19f:hint', abs(dur - 5.0) <= 1.5 / 60.0 and not gaps and not late, f'hint_on from t={t0:.3f} for {dur:.3f} s (5 +- 1 frame); off early {len(gaps)}, on late {len(late)}; '
        f'spawn row t={rows[0]["t"]}')
    sv = next((toks(r, 'fl_saved:')[0] for r in rows if toks(r, 'fl_saved:')), None)
    m0 = next((toks(r, 'fl_real_md5_start:')[0] for r in rows if toks(r, 'fl_real_md5_start:')), None)
    m1 = next((toks(r, 'fl_real_md5_end:')[0] for r in rows if toks(r, 'fl_real_md5_end:')), None)
    m1h = m1.split(':')[0] if m1 else None
    add(o, scen, '19f:settings', sv == 'jet' and m0 is not None and m0 == m1h, f'the switch saved "{sv}" to the scratch settings (want jet); the real settings md5 {m0} -> {m1}')


def rule_guns(scen, rows, cues, o):
    hb = (240.0, 117.7, 63.3)
    bad, ng = [], 0
    for r in rows:
        for t in toks(r, 'car_gun:'):
            sock, x, y, z = t.split(':')
            x, y, z = float(x), float(y), float(z)
            yaw = math.radians(f(r['yaw']))
            dx, dy = x - f(r['ax']), y - f(r['ay'])
            lx = dx * math.cos(yaw) + dy * math.sin(yaw)
            ly = -dx * math.sin(yaw) + dy * math.cos(yaw)
            lz = z - (f(r['az']) - 86.8)   # the Drive capsule bottom = the car's ground
            ng += 1
            if not (hb[0] - 60.0 <= lx <= hb[0] + 60.0 and abs(ly) <= hb[1] and -5.0 <= lz <= 2 * hb[2] + 10.0):
                bad.append(f'{sock} local ({lx:.0f}, {ly:.0f}, {lz:.0f})')
    add(o, scen, 'a9:muzzle', ng >= 2 and not bad, f'{ng} muzzle samples at the front intakes (local x {hb[0] - 60:.0f}..{hb[0] + 60:.0f}, |y| <= {hb[1]}, z 0..{2 * hb[2]:.0f} cm); bad {bad[:3]}')
    shots = max(int(f(r['shots'], 0)) for r in rows)
    hits = sum(len(toks(r, 'hit:')) for r in rows)
    kill_t = next((f(r['t']) for r in rows if 'kill' in r['events'].split()), None)
    me = rows[0]['events']  # (owner name of the car: from the cue log, the player rows)
    mine = [c for c in cues if c.get('player') == '1']
    metal = [c for c in mine if c['key'] == 'bullet_hit_metal']
    before = [c for c in metal if kill_t is None or f(c['t']) <= kill_t + 0.05]
    after = [c for c in metal if kill_t is not None and f(c['t']) > kill_t + 0.05]
    wall = [c for c in mine if c['key'] == 'gun_impact' and kill_t is not None and f(c['t']) > kill_t]
    guns = sum(1 for r in rows if 'guns' in r['events'].split() and r['mode'] == '10')
    miss = sum(1 for r in rows if 'missile' in r['events'].split() or 'missile_locked' in r['events'].split())
    mon = any('car_guns_missiles:1' in r['events'].split() for r in rows)   # (URJTuning::bMissiles: off for the jet too)
    add(o, scen, 'a9:fire', shots > 0 and hits > 0 and kill_t is not None and before and not after and wall and guns and (miss or not mon),
        f'shots {shots}, hits {hits}, the dummy killed at {kill_t}; metal hits before {len(before)} / after the kill {len(after)} (want 0); '
        f'gun_impact on the wall after it {len(wall)}; guns loops started in Drive {guns}; missiles {miss} (bMissiles {"on" if mon else "off, as the jet"})')
    jolts = [r for r in rows if toks(r, 'car_jolt:')]
    mx = max(max(abs(f(r['jolt_hit_p'], 0)), abs(f(r['jolt_hit_r'], 0))) for r in rows)
    badj = []
    for r in jolts:
        t0 = f(r['t'])
        late = [q for q in rows if t0 + 0.15 + 1.5 / 60.0 < f(q['t']) < t0 + 0.4 and (abs(f(q['jolt_hit_p'], 0)) > 1e-3 or abs(f(q['jolt_hit_r'], 0)) > 1e-3)
                and not any(t0 < f(j['t']) <= f(q['t']) for j in jolts if j is not r)]
        if late:
            badj.append(f't={t0}: still {late[0]["jolt_hit_p"]} / {late[0]["jolt_hit_r"]} at {late[0]["t"]}')
    add(o, scen, 'a9:jolt', len(jolts) >= 3 and mx <= 1.5 + 1e-3 and not badj, f'{len(jolts)} hit jolts, max {mx:.3f} deg (<= 1.5), gone within 0.15 s: {badj[:2] or "yes"}')


def rule_enemies(scen, rows, cues, o):
    # (a) no enemy punch on the car in Drive
    drive_t = [(f(r['t']), r['mode'] == '10') for r in rows]
    def mode_at(t):
        lo, hi = 0, len(drive_t) - 1
        while lo < hi:
            m = (lo + hi + 1) // 2
            if drive_t[m][0] <= t: lo = m
            else: hi = m - 1
        return drive_t[lo][1]
    punches = [c for c in cues if c.get('player') == '0' and c['key'] == 'punch_whoosh']
    bad = [c['t'] for c in punches if mode_at(f(c['t']))]
    ndrive = sum(1 for _, d in drive_t if d)
    add(o, scen, 'b7:nomelee', ndrive > 0 and not bad, f'enemy punches {len(punches)}, during the player\'s Drive rows ({ndrive}): {len(bad)} (want 0)')
    # (b) fist to target bone: melee_fist[_in]:<fist to the nearest bone segment>:<dz>:<ratio>:<nearest joint>:<capsules dh>:<fist ahead>:
    #     <fist above the target's feet>:<side> (a bone = its joint -> child joint: pelvis-torso, torso-head, upper arms, thighs)
    out = [[float(x) for x in t.split(':')] for r in rows for t in toks(r, 'melee_fist:')]
    inn = [[float(x) for x in t.split(':')] for r in rows for t in toks(r, 'melee_fist_in:')]
    worst = max(v[0] for v in out + inn) if out + inn else float('nan')
    def desc(v):
        if not v:
            return 'none'
        w = max(v, key=lambda x: x[0])
        tail = f'; worst at capsules {w[4]:.0f} cm apart, fist {w[5]:.0f} ahead / {w[6]:.0f} up' if len(w) >= 8 else ''
        return f'{len(v)} (worst {w[0]:.0f} cm, median {sorted(x[0] for x in v)[len(v) // 2]:.0f}{tail})'
    add(o, scen, 'b7:fist', bool(out) and bool(inn) and worst <= 150.0, f'fist to the target bone on the hit frames: the car robot\'s {desc(out)}, '
        f'the enemies\' {desc(inn)}; <= 150 cm, both sizes', pending=not out or not inn)
    # (c) lead
    s = [(float(a), float(b), float(c)) for r in rows for t in toks(r, 'lead_miss:') for a, b, c in [t.split(':')]]
    fast = [m for m, v, d in s if v > 4000.0]
    ok = sum(1 for m in fast if m <= 240.0)
    add(o, scen, 'b7:lead', bool(fast) and ok >= 0.9 * len(fast), f'aimed-line miss of the car body at > 40 m/s: {ok}/{len(fast)} within 240 cm '
        f'(median {sorted(fast)[len(fast) // 2] if fast else float("nan"):.0f} cm; max speed {max([v for _, v, _ in s] or [0]) / 100:.1f} m/s; all samples {len(s)})', pending=not fast)
    # (d) cues
    mine = [c for c in cues if c.get('player') == '1']
    blaster = sum(1 for c in mine if c['key'] == 'blaster_fire')
    metal = [c for c in mine if c['key'] == 'bullet_hit_metal']
    guns = sum(1 for r in rows if r['mode'] == '10' and ('guns' in r['events'].split() or 'shot' in r['events'].split()))
    bad = []
    for i, r in enumerate(rows):
        if 'kill' in r['events'].split():
            tk = f(r['t'])
            pre = [c for c in metal if f(c['t']) <= tk + 1e-6]
            if not pre:
                continue
            last = pre[-1]
            for c in metal:
                if tk + 0.05 < f(c['t']) < tk + 1.0 and math.dist((f(c['x']), f(c['y']), f(c['z'])), (f(last['x']), f(last['y']), f(last['z']))) < 500.0:
                    bad.append(c['t'])
    add(o, scen, 'b7:cues', blaster > 0 and guns > 0 and metal and not bad, f'the car robot\'s blaster shots {blaster}, the car\'s gun rows {guns}, metal hits {len(metal)}; '
        f'metal hits at a killed target after its kill {len(bad)} (want 0)')


def rule_relatch(scen, rows, o):
    """a15 [car_relatch] (3.8 / A15 bTriggerRelatch; the real pad path): RT held from firing through the fold is no throttle until
    released (car_throttle 0 from rl_rt_held to rl_rt_release); pressed again it throttles (>= 0.9 from rl_rt_again + 0.15 s); RT held
    through the unfold does not fire on foot (fire 0 from rl_foot_held to rl_release2); pressed again it fires; the pad's D-pad Up switches"""
    def t_of(tok):
        return next((f(r['t']) for r in rows if tok in r['events'].split()), None)
    th, tr, ta, tu, tf, t2, tfa, tfe, tsw = (t_of(k) for k in ('rl_rt_held', 'rl_rt_release', 'rl_rt_again', 'rl_unfold', 'rl_foot_held', 'rl_release2', 'rl_fire_again', 'rl_fire_end', 'rl_pad_switch'))
    if None in (th, tr, ta, tu, tf, t2, tfa, tfe):
        add(o, scen, 'a15', False, f'scenario incomplete: {(th, tr, ta, tu, tf, t2, tfa, tfe)}'); return
    # (Lambo finish, transforms: since the fold's cruise-hold (A2) the car's own throttle holds the speed after a pad fold until a trigger
    # press or 3 s: on those rows (car_cruise 1) the pedal is the cruise's, not RT's. The latched RT is judged on the input itself
    # (in_boost 0 on every held row) and on the pedal of the rows without the cruise-hold)
    hrows = [r for r in rows if th <= f(r['t']) < tr and r['mode'] == '10']
    held = [f(r['in_boost']) for r in hrows] + [f(r['car_throttle']) for r in hrows if f(r.get('car_cruise', 0) or 0) < 0.5]
    ncruise = sum(1 for r in hrows if f(r.get('car_cruise', 0) or 0) >= 0.5)
    again = [f(r['car_throttle']) for r in rows if ta + 0.15 <= f(r['t']) < tu and r['mode'] == '10']
    foot = [f(r['fire']) for r in rows if tf <= f(r['t']) < t2]
    fire2 = [f(r['fire']) for r in rows if tfa + 0.1 <= f(r['t']) < tfe]
    ok = held and max(held) == 0.0 and again and min(again) >= 0.9 and foot and max(foot) == 0.0 and fire2 and min(fire2) > 0.5
    add(o, scen, 'a15', ok, f'RT held through the fold: RT input / throttle max {max(held) if held else float("nan"):.3f} over {len(hrows)} Drive rows (0; {ncruise} rows under the cruise-hold A2: its own pedal); pressed again: '
        f'min {min(again) if again else float("nan"):.3f} (>= 0.9); held through the unfold: fire max {max(foot) if foot else float("nan"):.2f} over {len(foot)} rows (0); '
        f'pressed again: fire min {min(fire2) if fire2 else float("nan"):.2f} (> 0.5)')
    sw = tsw is not None and any(toks(r, 'char_swap:') and tsw <= f(r['t']) <= tsw + 0.5 for r in rows)
    add(o, scen, 'a15:pad_switch', sw, f'the pad\'s D-pad Up at {tsw}: a swap within 0.5 s {"yes" if sw else "NO"}')


def rule40r(scen, rows, o):
    paths = [t for r in rows for t in toks(r, 'car_crash_path:')]
    rob = [i for i, r in enumerate(rows) if 'car_crash_path:robot' in r['events'].split()]
    if not rob:
        if 'proxy' in paths:
            add(o, scen, '40r', True, 'proxy crash (no robot clips): the tumble (rules 40a-40v)', pending=True)
        return
    tumble = sum(1 for r in rows if int(f(r.get('car_crash', 0), 0)) > 0)
    for i in rob:
        r = rows[i]
        t0 = f(r['t'])
        seg = rows[i:]
        crash_mode = r['mode'] == '8'
        p47u = next((float(t) for q in seg for t in toks(q, 'p47u=')), None)
        p47i = next((t for t in toks(r, 'p47i=')), None)
        cv = next((t for t in toks(r, 'car_crash_v:')), None)
        err = float('nan')
        if p47i and cv:
            a = [float(x) for x in p47i.split(';')]
            b = [float(x) for x in cv.split(':')]
            err = math.dist(a[6:9], b[3:6])   # both cm/s (p47i rounds to 1 cm/s: <= 1 is the same launch)
        td = next((q for q in seg if toks(q, 'p47td=') or 'crash_ground' in q['events'].split()), None)
        gu = next((q for q in seg if 'getup' in q['events'].split()), None)
        z0 = f(r['az'])
        air = [q for q in seg if td is None or f(q['t']) <= f(td['t'])]
        apex = (max(f(q['az']) for q in air) - z0) / 100.0 if air else float('nan')
        airt = f(td['t']) - t0 if td else float('nan')
        dist = math.hypot(f(td['ax']) - f(r['ax']), f(td['ay']) - f(r['ay'])) / 100.0 if td else float('nan')
        ok = crash_mode and tumble == 0 and p47u is not None and p47u <= 0.30 and err <= 1.0 and td is not None and gu is not None and f(gu['t']) - t0 <= 15.0
        add(o, scen, '40r', ok, f't={t0:.2f}: mode {r["mode"]} (8), tumble rows {tumble} (0), emergency transform {p47u} s (<= 0.30), launch p47i vs car_crash_v {err:.2f} cm/s (<= 1), '
            f'touchdown {"-" if td is None else f"{airt:.3f} s"}, get-up {"-" if gu is None else f"{f(gu["t"]) - t0:.2f} s"} (<= 15); apex {apex:.2f} m, landing {dist:.2f} m')
        for k in ('car_crash_30', 'car_crash_60', 'car_crash_97'):
            if k in scen:
                ROBOT_CRASH[k] = (apex, airt, dist)


def growth(o):
    ks = ['car_crash_30', 'car_crash_60', 'car_crash_97']
    if not all(k in ROBOT_CRASH for k in ks):
        if ROBOT_CRASH:
            o.add('car_crash_*', '40r:growth', 'PENDING', f'robot crashes seen: {sorted(ROBOT_CRASH)} (all of 30 / 60 / 97 needed)')
        return
    v = [ROBOT_CRASH[k] for k in ks]
    ok = all(v[i + 1][j] >= 1.3 * v[i][j] for i in range(2) for j in range(3))
    o.add('car_crash_*', '40r:growth', 'PASS' if ok else 'FAIL', 'apex ' + ' -> '.join(f'{x[0]:.2f}' for x in v) + ' m; air ' + ' -> '.join(f'{x[1]:.3f}' for x in v)
          + ' s; landing ' + ' -> '.join(f'{x[2]:.2f}' for x in v) + ' m (each >= x1.3 per step, A17)')
