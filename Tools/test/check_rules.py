#!/usr/bin/env python3
"""Check SPEC 4 rules 1-8 (+ m2: 9 landing branch, 10 air wall hit, 11 corner-lean report; m3: 12 ground wall hit; m4: 13 facing step;
P40: rule 3 = speed held from the unfold press to the first roll contact, falling only during the roll; 14 afterburner + sonic boom;
P41: 15 roll-chain mix - the repeats quieter than the first roll, the landing the loudest event of its landing)
from -rjlog CSVs (ARJGameMode::LogFrame columns).
Usage: check_rules.py <log.csv> [more.csv ...] [--json out.json]
Exit 0 = every checked rule passes, 1 = a failure. Rules that need data the log lacks (e.g. TORSO rotation with placeholder
clips) are reported as N/A, not failed (rule 4 is reported, never failed, per SPEC)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import csv, json, math, os, sys

ROBOT, DASH, FOLD, JET, BRAKE, UNFOLD, FALL, LAND = range(8)
ROLL = 1


def load(path):
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            for k in ('t', 'dt', 'clip_t', 'cx', 'cy', 'cz', 'c_speed_h', 'vz', 'pitch', 'roll', 'yaw', 'agl', 'speed_h', 'speed',
                      'torso_yaw', 'torso_roll', 'ax', 'ay', 'az'):
                r[k] = float(r[k])
            for k in ('mode', 'stages', 'land', 'pitch_input', 'in_tf'):
                r[k] = int(r[k])
            r['ev'] = set(r['events'].split()) if r['events'] else set()
            r['cu'] = set(r['cues'].split()) if r['cues'] else set()
            rows.append(r)
    return rows


def windows(seg, w=0.25, key='c_speed_h'):
    """(start t, mean of key) over consecutive w-second windows"""
    out = []; k = 0
    while k < len(seg):
        t0 = seg[k]['t']; grp = []
        while k < len(seg) and seg[k]['t'] - t0 < w:
            grp.append(seg[k]); k += 1
        if len(grp) >= 3 and grp[-1]['t'] - grp[0]['t'] >= w * 0.6:
            out.append((grp[0]['t'], sum(g[key] for g in grp) / len(grp)))
    return out


RUN_SPEED = 2052.0          # A_LandRoll / A_Run carrier (cm/s)
CHAIN_SPEED = 2800.0        # URJTuning::RollChainSpeed: faster rolls carry the friction (P40)
ROLL_WIN = (0.25, 0.72)     # A_LandRoll clip s: the dive + shoulder roll (between them the body, not the feet, is on the ground)


def check(rows):
    res = {}
    fails = {i: [] for i in range(1, 16)}
    n = len(rows)

    # 1. fold (SPEC v2.1): centroid horizontal speed averaged over 0.25 s windows never > 4 % below the entry speed until
    #    ignition, and the take-off-to-ignition distance >= 98 % of entry speed x time
    i = 1; folds = 0
    while i < n:
        if rows[i]['mode'] == FOLD and rows[i - 1]['mode'] != FOLD:
            folds += 1
            entry = rows[i - 1]['speed_h']
            j = i; seg = []; tk = None; ig = None
            while j < n and rows[j]['mode'] in (FOLD, JET) and rows[j]['t'] - rows[i]['t'] < 4:
                if j > i: seg.append(rows[j])
                if 'takeoff' in rows[j]['ev'] and tk is None: tk = j
                if 'ignite' in rows[j]['ev']: ig = j; break
                j += 1
            for t0, avg in windows(seg):
                if avg < 0.96 * entry:
                    fails[1].append(f"t={t0:.3f} 0.25 s mean c_speed_h {avg:.0f} < 96% of entry {entry:.0f}"); break
            if tk is not None and ig is not None and ig > tk:
                a, b = rows[tk], rows[ig]
                dist = math.hypot(b['cx'] - a['cx'], b['cy'] - a['cy']); want = entry * (b['t'] - a['t'])
                if dist < 0.98 * want:
                    fails[1].append(f"t={a['t']:.3f} take-off->ignition distance {dist:.0f} < 98% of {want:.0f}")
            i = j
        i += 1
    res[1] = ('PASS' if not fails[1] else 'FAIL') if folds else 'N/A (no fold)'

    # 2. unfold: nose world pitch never rises between the press and the reach pose without player pitch input
    # 7. no backflip: during and after an unfold (to touchdown) backward pitch never exceeds the entry dive angle
    unf = 0
    for i in range(1, n):
        if rows[i]['mode'] in (BRAKE, UNFOLD) and rows[i - 1]['mode'] in (JET,):
            unf += 1
            p0 = rows[i - 1]['pitch']
            reached = False; j = i
            while j < n and rows[j]['mode'] in (BRAKE, UNFOLD, FALL):
                r, q = rows[j], rows[j - 1]
                if not reached and r['pitch'] > q['pitch'] + 0.05 and not r['pitch_input']:
                    fails[2].append(f"t={r['t']:.3f} pitch rose {q['pitch']:.2f} -> {r['pitch']:.2f}")
                    reached = True
                if 'reach' in r['ev']:
                    reached = True
                back = r['pitch'] - p0
                if back > max(-p0, 0.0) + 1.0:
                    fails[7].append(f"t={r['t']:.3f} backward pitch {back:.1f} > entry dive {max(-p0, 0):.1f}")
                    break
                j += 1
    res[2] = ('PASS' if not fails[2] else 'FAIL') if unf else 'N/A (no unfold)'
    res[7] = ('PASS' if not fails[7] else 'FAIL') if unf else 'N/A (no unfold)'

    # 3 (P40, replaces v2.1). Horizontal speed held (within 4 %) from the unfold press to the first roll contact; it only falls
    #    during the roll. (a) after an unfold: the 0.25 s means of the actor's speed_h from the press (the last jet frame) to the
    #    first roll contact (event roll_friction / hand_plant) stay within 4 % of the press speed (skipped across an air wall
    #    hit); (b) a roll from <= 28 m/s (no friction): the 0.25 s means of c_speed_h stay within 4 % of the touchdown speed to
    #    the end of the roll (the old rule); (c) a faster roll: held to the first contact, never rising by > 1 % from one 0.25 s
    #    window to the next after it, ending at run speed (within 5 %); (d) never a skid on the feet: after the first contact,
    #    outside the dive + shoulder roll (clip_t 0.25-0.72) speed_h <= 1.45 x 20.52 m/s (the clip's top rate x carrier)
    rolls = 0; chains = []
    for i in range(1, n):
        if rows[i]['mode'] == LAND and rows[i - 1]['mode'] != LAND and rows[i]['land'] == ROLL:
            rolls += 1
            v0 = rows[i]['speed_h']
            seg = []; j = i + 1
            while j < n and rows[j]['mode'] == LAND and rows[j]['land'] == ROLL:
                seg.append(rows[j]); j += 1
            # first roll contact
            kc = next((k for k, x in enumerate(seg) if x['ev'] & {'roll_friction', 'hand_plant'}), None)
            # (a) the unfold press before this landing (the air phase back to the last jet frame)
            a = i - 1
            while a > 0 and rows[a]['mode'] in (UNFOLD, FALL): a -= 1
            if rows[a]['mode'] in (JET, BRAKE) and a < i - 1:
                air = rows[a + 1:i]
                if not any('wall_hit' in x['ev'] or 'teleport' in x['ev'] for x in air):
                    vp = rows[a]['speed_h']
                    held = air + [rows[i]] + (seg[:kc + 1] if kc is not None else seg[:12])
                    for t0, avg in windows(held, key='speed_h'):
                        if abs(avg - vp) > 0.04 * vp:
                            fails[3].append(f"t={t0:.3f} press->first roll contact: 0.25 s mean speed_h {avg:.0f} vs press {vp:.0f}"); break
            if v0 <= CHAIN_SPEED * 1.01:
                # (b) as before: the touchdown speed kept through the whole roll
                for t0, avg in windows(seg):
                    if abs(avg - v0) > 0.04 * v0:
                        fails[3].append(f"t={t0:.3f} roll 0.25 s mean c_speed_h {avg:.0f} vs touchdown {v0:.0f}"); break
            else:
                # (c) held to the first contact, then only falling, ending at run speed
                pre = seg[:kc + 1] if kc is not None else []
                if kc is None:
                    fails[3].append(f"t={rows[i]['t']:.3f} fast roll ({v0 / 100:.1f} m/s) without a first roll contact event")
                for x in pre:
                    if abs(x['speed_h'] - v0) > 0.04 * v0:
                        fails[3].append(f"t={x['t']:.3f} speed {x['speed_h']:.0f} before the first roll contact vs touchdown {v0:.0f}"); break
                post = seg[kc:] if kc is not None else seg
                ws = windows(post, key='speed_h')
                for (ta, va), (tb, vb) in zip(ws, ws[1:]):
                    if vb > va * 1.01:
                        fails[3].append(f"t={tb:.3f} roll speed rose {va:.0f} -> {vb:.0f}"); break
                if seg and abs(seg[-1]['speed_h'] - RUN_SPEED) > 0.05 * RUN_SPEED:
                    fails[3].append(f"t={seg[-1]['t']:.3f} fast roll ended at {seg[-1]['speed_h'] / 100:.1f} m/s, not run speed")
                nch = sum(1 for x in seg if 'roll_chain' in x['ev'])
                dur = (seg[-1]['t'] - seg[kc]['t']) if (seg and kc is not None) else 0.0
                fr = [x for x in seg if x['ev'] & {'roll_friction'}]
                tf = None
                if kc is not None:
                    tf = next((x['t'] for x in seg[kc:] if x['speed_h'] <= RUN_SPEED * 1.01), None)
                chains.append(f"{v0 / 100:.0f} m/s: {nch + 1} rolls, run speed {('%.2f s' % (tf - seg[kc]['t'])) if tf else 'n/a'} after the first contact, roll {dur:.2f} s")
            # (d) feet never skid
            if kc is not None:
                for x in seg[kc:]:
                    if x['clip'] == 'A_LandRoll' and not (ROLL_WIN[0] <= x['clip_t'] <= ROLL_WIN[1]) and x['speed_h'] > 1.45 * RUN_SPEED * 1.02:
                        fails[3].append(f"t={x['t']:.3f} feet on the ground (clip_t {x['clip_t']:.3f}) at {x['speed_h'] / 100:.1f} m/s (skid)"); break
    res[3] = (('PASS' if not fails[3] else 'FAIL') + (f" (chains: {'; '.join(chains)})" if chains else '')) if rolls else 'N/A (no roll landing)'

    # 4. run core rotation (reported): TORSO yaw >= 17 and roll >= 8 deg peak per cycle at sprint
    sprint = [r for r in rows if r['mode'] == ROBOT and r['clip'] == 'A_Run' and r['speed_h'] > 1900]
    if sprint and any(abs(r['torso_yaw']) > 0.01 for r in sprint):
        ys = [r['torso_yaw'] for r in sprint]; rs = [r['torso_roll'] for r in sprint]
        py = (max(ys) - min(ys)) / 2; pr = (max(rs) - min(rs)) / 2
        res[4] = f"REPORT torso yaw peak {py:.1f} deg (>=17), roll peak {pr:.1f} deg (>=8): {'OK' if py >= 17 and pr >= 8 else 'LOW'}"
    else:
        res[4] = 'N/A (no TORSO rotation in the log: placeholder clips or no sprint)'

    # 5. original sounds: every fold_start / lock / ignite / unfold_start / reach plays its cue
    want = {'fold_start': ('fold_air', 'fold_ground'), 'lock': ('lock_air', 'lock_ground'), 'ignite': ('ignite_air', 'ignite_ground'),
            'unfold_start': ('unfold',), 'reach': ('unfold_lock',)}
    seen5 = 0
    for r in rows:
        for e, cues in want.items():
            if e in r['ev']:
                seen5 += 1
                if not any(c in r['cu'] for c in cues):
                    fails[5].append(f"t={r['t']:.3f} event {e} without cue {cues}")
    res[5] = ('PASS' if not fails[5] else 'FAIL') if seen5 else 'N/A (no transform events)'

    # test teleports (bot placements) are not motion: skip frames around them
    tele = set()
    for i in range(1, n):
        d = math.dist((rows[i]['ax'], rows[i]['ay'], rows[i]['az']), (rows[i - 1]['ax'], rows[i - 1]['ay'], rows[i - 1]['az']))
        # m3: also a short placement (scenario cases 25 m apart): a step far beyond what the speed explains
        if d > 3000 or (d > 1000 and d > 3.0 * max(rows[i - 1]['speed'], rows[i]['speed']) * max(rows[i]['dt'], 1e-3)):
            tele.update((i, i + 1, i + 2))
        # P44: a logged placement / respawn ('teleport' event, m4) is not motion either, also when it lands near the old spot
        if 'teleport' in rows[i]['ev']:
            tele.update((i, i + 1, i + 2))

    # 6. swaps: never a frame with no stage; every swap has >= 1 frame showing both
    for i in range(1, n):
        if i in tele: continue
        a, b = rows[i - 1]['stages'], rows[i]['stages']
        if b == 0:
            fails[6].append(f"t={rows[i]['t']:.3f} no stage visible")
        if rows[i]['t'] < 0.25 or a == 31:
            continue
        if a != b and (a & b) == 0 and rows[i]['mode'] == rows[i - 1]['mode'] and rows[i]['clip'] == rows[i - 1]['clip']:
            fails[6].append(f"t={rows[i]['t']:.3f} {rows[i]['clip']} swap {a} -> {b} without an overlap frame")
    res[6] = 'PASS' if not fails[6] else 'FAIL'

    # 8. continuity: the visible centroid never jumps > 2 cm at a boundary. Checked on the sidecar's 1/24 s grid (the
    #    centroid track's own resolution): the displacement over the 1/24 s window centred on the boundary may not exceed the
    #    larger of the two neighbouring 1/24 s windows' displacements by more than 2 cm. A real step shows in full in the centre
    #    window; a sub-frame velocity change (touchdown, take-off) does not.
    P = lambda r: (r['cx'], r['cy'], r['cz'])
    ts = [r['t'] for r in rows]
    import bisect
    def at(t):
        k = bisect.bisect_left(ts, t)
        if k <= 0: return P(rows[0])
        if k >= n: return P(rows[-1])
        a, b = rows[k - 1], rows[k]
        f = (t - a['t']) / max(b['t'] - a['t'], 1e-9)
        return tuple(pa + (pb - pa) * f for pa, pb in zip(P(a), P(b)))
    G = 1.0 / 24.0
    for i in range(3, n - 3):
        r, q = rows[i], rows[i - 1]
        boundary = r['mode'] != q['mode'] or r['clip'] != q['clip'] or r['ev'] & {'takeoff', 'touchdown'}
        if not boundary or r['t'] < 0.25 or any(k in tele for k in range(i - 3, i + 4)):
            continue
        tb = 0.5 * (r['t'] + q['t'])
        centre = math.dist(at(tb - G / 2), at(tb + G / 2))
        around = max(math.dist(at(tb - 1.5 * G), at(tb - G / 2)), math.dist(at(tb + G / 2), at(tb + 1.5 * G)))
        if centre - around > 2.0:
            fails[8].append(f"t={r['t']:.3f} {q['clip']}->{r['clip']} centroid moved {centre:.1f} cm in the 1/24 s across the boundary "
                            f"vs {around:.1f} cm in the neighbouring 1/24 s (frame step {math.dist(P(r), P(q)):.1f} cm)")
    res[8] = 'PASS' if not fails[8] else 'FAIL'

    # 9 (m2 brief 2). Landing branch by vertical speed first (impact = the last falling frame; 0.5 m/s margins around the
    #    thresholds). > 12 down & < 12 forward -> heavy, braked to < 0.5 m/s within 0.30 s; > 12 down & >= 12 forward -> roll
    #    (heavy only without room); <= 12 down & < 12 forward -> light; 6-12 down (or after an unfold) & >= 12 -> roll (light
    #    without room). Never light at > 12 down.
    lands = 0
    for i in range(1, n):
        r, q = rows[i], rows[i - 1]
        if r['mode'] != LAND or q['mode'] == LAND or r['land'] in (4, 5) or i in tele:
            continue
        lands += 1
        vz, vh, k = -q['vz'] / 100.0, q['speed_h'] / 100.0, r['land']
        name = {1: 'roll', 2: 'light', 3: 'heavy', 6: 'stumble'}.get(k, str(k))
        bad = None
        # m3 brief 7: > 12 down at >= 12 forward without room = the forward stumble (6), no longer the in-place heavy
        if vz > 12.5 and vh < 11.5 and k != 3: bad = 'heavy'
        elif vz > 12.5 and vh > 12.5 and k not in (1, 6): bad = 'roll (or stumble without room)'
        elif vz < 11.5 and vh < 11.5 and k != 2: bad = 'light'
        elif 6.5 < vz < 11.5 and vh > 12.5 and k not in (1, 2): bad = 'roll (or light without room)'
        if bad:
            fails[9].append(f"t={r['t']:.3f} touchdown vz {vz:.1f} vh {vh:.1f} m/s -> {name}, want {bad}")
        if k == 3:
            later = [x for x in rows[i:i + 60] if x['t'] - r['t'] >= 0.30]
            if later and later[0]['speed_h'] > 50:
                fails[9].append(f"t={r['t']:.3f} heavy landing still at {later[0]['speed_h'] / 100:.1f} m/s 0.30 s after touchdown (skid)")
        if k == 6:
            # stumble: sheds the speed gradually (never a slam stop: <= 25 m/s^2 over any 0.1 s) to <= 50 % within 1.3 s,
            # playing the walk/run locomotion (feet under the body), never an in-place clip
            seg = [x for x in rows[i:i + 120] if x['t'] - r['t'] <= 1.3 and x['mode'] in (LAND, ROBOT)]
            for a in range(len(seg)):
                b = next((c for c in range(a, len(seg)) if seg[c]['t'] - seg[a]['t'] >= 0.1), None)
                if b is None: break
                dec = (seg[a]['speed_h'] - seg[b]['speed_h']) / 100.0 / (seg[b]['t'] - seg[a]['t'])
                if dec > 25.0:
                    fails[9].append(f"t={seg[a]['t']:.3f} stumble sheds {dec:.1f} m/s^2 (> 25: a slam stop)"); break
            if seg and min(x['speed_h'] for x in seg) > 0.5 * q['speed_h']:
                fails[9].append(f"t={r['t']:.3f} stumble kept > 50 % of {vh:.1f} m/s for 1.3 s")
            bad_clip = [x for x in seg if x['mode'] == LAND and x['clip'] not in ('A_Run', 'A_Walk', 'A_Idle')]
            if bad_clip:
                fails[9].append(f"t={bad_clip[0]['t']:.3f} stumble plays {bad_clip[0]['clip']} (in place at {bad_clip[0]['speed_h'] / 100:.1f} m/s)")
    res[9] = ('PASS' if not fails[9] else 'FAIL') if lands else 'N/A (no landing)'

    # 10 (m2 brief 1). Airborne wall hit: the speed is reflected, never zeroed (>= 25 % of the impact speed kept)
    hits = 0
    for i in range(1, n - 1):
        if 'wall_hit' in rows[i]['ev'] and rows[i]['mode'] in (FOLD, UNFOLD, FALL):
            hits += 1
            before = max(rows[i - 1]['speed'] if 'speed' in rows[i - 1] else 0, 1.0)
            after = rows[i + 1]['speed']
            if after < 0.25 * before:
                fails[10].append(f"t={rows[i]['t']:.3f} air wall hit {before / 100:.1f} -> {after / 100:.1f} m/s")
    res[10] = ('PASS' if not fails[10] else 'FAIL') if hits else 'N/A (no air wall hit)'

    # report: corner lean (m2 brief 3): longest stretch with |visible lean| > 15 deg below 12 m/s (should be short)
    if rows and 'lean_vis' in rows[0]:
        best = cur = 0.0
        for i in range(1, n):
            lv = float(rows[i]['lean_vis'] or 0)
            if rows[i]['mode'] == ROBOT and abs(lv) > 15 and rows[i]['speed_h'] < 1200:
                cur += rows[i]['dt']; best = max(best, cur)
            else:
                cur = 0.0
        res[11] = f"REPORT longest |lean| > 15 deg below 12 m/s: {best:.2f} s"
    else:
        res[11] = 'N/A'

    # 12 (m3 brief 2). Ground wall hit: no dead stop (the frame after a hit at >= 6 m/s into the wall keeps >= 15 % of the
    #    speed: bounce or slide), and never pressed into a wall: no 0.5 s stretch on foot with move input, a run/walk clip
    #    and < 1 m/s
    gh = 0
    for i in range(1, n - 1):
        r = rows[i]
        if 'wall_hit' in r['ev'] and r['mode'] in (ROBOT, LAND) and r['land'] == 5:
            gh += 1
            before = max(rows[i - 1]['speed_h'], 1.0)
            after = rows[i]['speed_h'] if rows[i]['speed_h'] > 1 else rows[i + 1]['speed_h']
            if after < 0.15 * before:
                fails[12].append(f"t={r['t']:.3f} ground wall hit {before / 100:.1f} -> {after / 100:.1f} m/s (dead stop)")
    cur = 0.0
    for i in range(1, n):
        r = rows[i]
        mv = abs(float(r['in_mx'])) + abs(float(r['in_my'])) > 0.1
        if r['mode'] == ROBOT and mv and r['clip'] in ('A_Run', 'A_Walk') and r['speed_h'] < 100 and i not in tele:
            cur += r['dt']
            if cur > 0.5:
                fails[12].append(f"t={r['t']:.3f} running in place for {cur:.2f} s (pressed into a wall?)"); cur = -1e9
        else:
            cur = 0.0
    res[12] = ('PASS' if not fails[12] else 'FAIL') if gh else ('PASS (no ground wall hit)' if not fails[12] else 'FAIL')

    # 13 (m4 brief 1). The facing never steps: the body's forward vector (logged world attitude; a vector, so a gimbal flip of
    #    the Euler yaw near +-90 deg pitch is not a turn) turns <= 30 deg between frames, except walk-speed pivots (on foot,
    #    both frames < 4 m/s), test placements ('teleport' event or a position jump) and the first 0.25 s; across a switch
    #    between a clip-posed mode (on foot, fold: upright pivot) and a pivot-posed one (jet, unfold, fall) only the heading
    def fwd(r):
        p, y = math.radians(r['pitch']), math.radians(r['yaw'])
        return (math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p))
    tp = set()
    for i, r in enumerate(rows):
        if 'teleport' in r['ev']: tp.update((i, i + 1, i + 2))
    foot = (ROBOT, DASH, LAND); worst = (0.0, 0.0)
    clipbody = (ROBOT, DASH, FOLD, LAND)
    for i in range(1, n):
        r, q = rows[i], rows[i - 1]
        if i in tele or i in tp or r['t'] < 0.25: continue
        if r['mode'] in foot and q['mode'] in foot and max(r['speed_h'], q['speed_h']) < 400: continue
        if (q['mode'] in clipbody) != (r['mode'] in clipbody):
            # the body rotation moves between the clip (on foot / fold: the pivot is upright) and the pivot (jet / fall):
            # the logged pitch / roll is not the visible body's at that frame, the heading is
            d = abs((r['yaw'] - q['yaw'] + 180.0) % 360.0 - 180.0)
        else:
            a, b = fwd(q), fwd(r)
            d = math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))
        if d > worst[0]: worst = (d, r['t'])
        if d > 30.0:
            fails[13].append(f"t={r['t']:.3f} facing turned {d:.0f} deg in one frame (mode {q['mode']}->{r['mode']}, "
                             f"yaw {q['yaw']:.0f}->{r['yaw']:.0f}, {r['speed_h'] / 100:.1f} m/s{', wall_hit' if 'wall_hit' in r['ev'] else ''})")
    res[13] = ('PASS' if not fails[13] else 'FAIL') + f" (largest step {worst[0]:.1f} deg at t={worst[1]:.2f})"

    # 14 (P40). Afterburner + sonic boom: every upward crossing of 343 m/s in the jet fires exactly one sonic_boom (event + cue
    #    on that frame, none elsewhere; re-armed below 330 m/s); the jet is faster than 200 m/s only on the afterburner (ab=1)
    #    or slowing back; the afterburner is lit only with boost held; never above 440 m/s; FOV <= 88 deg
    has_ab = rows and 'ab' in rows[0] and rows[0]['ab'] not in (None, '')
    booms = 0; crossings = 0; armed = True; vmax = 0.0; t_mach = None; t_ab = None
    for i in range(1, n):
        r, q = rows[i], rows[i - 1]
        if i in tele or 'teleport' in r['ev']:
            armed = r['speed'] < 34300; continue
        boom = 'sonic_boom' in r['ev']
        if boom: booms += 1
        if r['mode'] == JET: vmax = max(vmax, r['speed'])
        cross = r['mode'] == JET and q['mode'] == JET and q['speed'] < 34300 <= r['speed']
        if cross and armed:
            crossings += 1
            if t_mach is None and t_ab is not None: t_mach = r['t'] - t_ab
            if not boom: fails[14].append(f"t={r['t']:.3f} crossed Mach 1 ({q['speed']:.0f} -> {r['speed']:.0f}) without a sonic boom")
            elif 'sonic_boom' not in r['cu']: fails[14].append(f"t={r['t']:.3f} sonic boom without its cue")
            armed = False
        elif boom:
            fails[14].append(f"t={r['t']:.3f} sonic boom without an upward Mach 1 crossing ({q['speed']:.0f} -> {r['speed']:.0f})")
        if r['speed'] < 33000: armed = True
        if has_ab:
            ab = int(float(r['ab'] or 0))
            if ab and t_ab is None: t_ab = r['t']
            if r['mode'] == JET and ab and float(r['in_boost']) < 0.5:
                fails[14].append(f"t={r['t']:.3f} afterburner lit without boost"); has_ab = False
            # (the movement ticks before the pawn reads the input: the release frame still carries the boost's last step)
            qab = int(float(q.get('ab') or 0))
            if r['mode'] == JET and q['mode'] == JET and not ab and not qab and r['speed'] > 20500 and r['speed'] > q['speed'] + 30:
                fails[14].append(f"t={r['t']:.3f} {r['speed'] / 100:.0f} m/s and accelerating without the afterburner"); has_ab = False
            if float(r.get('fov') or 0) > 88.05:
                fails[14].append(f"t={r['t']:.3f} FOV {float(r['fov']):.2f} > 88"); has_ab = False
        if r['mode'] == JET and r['speed'] > 44000:
            fails[14].append(f"t={r['t']:.3f} jet at {r['speed'] / 100:.0f} m/s (> 440)")
    if crossings or booms:
        res[14] = ('PASS' if not fails[14] else 'FAIL') + f" ({booms} boom(s), top {vmax / 100:.0f} m/s" + (f", Mach 1 {t_mach:.1f} s after the afterburner lit" if t_mach else '') + ")"
    else:
        res[14] = ('PASS' if not fails[14] else 'FAIL') + f" (no Mach 1 crossing; top jet speed {vmax / 100:.0f} m/s)"
    # 15 (P41). Roll-chain mix: per landing roll, from the cue_db column ("key@dB" = the extra gain of that trigger) and the cue
    #    loudness of SourceArt/audio/build_report.json (M_max_lufs at the layers' gain_db): level = M_max + dB. The landing
    #    moment = the touchdown cue + the FIRST roll (cues.json rules.roll_chain: "the landing (touchdown + first roll) must stay
    #    the loudest moment"; its level here = the louder of the two). Every repeat (`roll_repeat`; without its own loudness entry
    #    the full `roll` cue is used: an upper bound for the lighter subset) is >= 0.5 dB under the first roll and under the
    #    landing moment. Reported: the touchdown cue minus the first roll.
    loud = {}
    try:
        loud = {k: v['M_max_lufs'] for k, v in json.load(open(f'{RJ_ROOT}/SourceArt/audio/build_report.json'))['cue_loudness'].items()}
    except Exception:
        pass
    has_db = rows and 'cue_db' in rows[0]
    rolls15 = 0; worst_rep = None; worst_land = None; td_minus_first = None
    if has_db and loud:
        def toks(r):
            out = []
            for t in (r.get('cue_db') or '').split():
                if '@' in t:
                    k, d = t.rsplit('@', 1)
                    try: out.append((k, float(d)))
                    except ValueError: pass
            return out
        i = 1
        while i < n:
            r, q = rows[i], rows[i - 1]
            if r['mode'] == LAND and q['mode'] != LAND and r['land'] == ROLL and i not in tele:
                j = i - 2; land = None; first = None; reps = []
                while j < n and (j < i or rows[j]['mode'] == LAND):
                    for k, d in toks(rows[j]):
                        if k in ('landing', 'landing_heavy', 'landing_light') and land is None: land = (k, d)
                        elif k == 'roll' and first is None: first = d
                        elif k == 'roll_repeat': reps.append(d)
                    j += 1
                if land is not None and first is not None and land[0] in loud and 'roll' in loud:
                    rolls15 += 1
                    Td = loud[land[0]] + land[1]; F = loud['roll'] + first
                    L = max(Td, F)   # the landing moment (touchdown + first roll)
                    if td_minus_first is None or Td - F < td_minus_first: td_minus_first = Td - F
                    rep_m = loud.get('roll_repeat', loud['roll'])
                    for d in reps:
                        R = rep_m + d
                        if worst_rep is None or F - R < worst_rep: worst_rep = F - R
                        if worst_land is None or L - R < worst_land: worst_land = L - R
                        if R > F - 0.5: fails[15].append(f"t={r['t']:.3f} roll repeat {R:.1f} LUFS not >= 0.5 dB under the first roll {F:.1f}")
                        if R > L - 0.5: fails[15].append(f"t={r['t']:.3f} roll repeat {R:.1f} LUFS not >= 0.5 dB under the landing moment {L:.1f}")
                i = j
            else:
                i += 1
    if not has_db: res[15] = 'N/A (no cue_db column: a pre-P41 log)'
    elif not loud: res[15] = 'N/A (no SourceArt/audio/build_report.json cue_loudness)'
    elif not rolls15: res[15] = 'N/A (no landing roll with its cues)'
    else:
        res[15] = ('PASS' if not fails[15] else 'FAIL') + f" ({rolls15} landing roll(s); " + \
                  (f"landing moment - loudest repeat >= {worst_land:.1f} dB; first roll - loudest repeat >= {worst_rep:.1f} dB" if worst_rep is not None else 'no repeats') + \
                  f"; touchdown cue - first roll >= {td_minus_first:.1f} dB)"
    return res, fails


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    out = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    if out in args: args.remove(out)
    ok = True; report = {}
    # P44 hook (Step 0): rules 16-18 (rules_p44_controls.py, cpp_controls) and 19-22 (rules_p44_combat.py, cpp_combat),
    # each module: check(rows) -> (results {rule: str}, fails {rule: [str]}); missing modules are skipped
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    mods = []
    for name in ('rules_p44_controls', 'rules_p44_combat'):
        try:
            mods.append(__import__(name))
        except ImportError:
            pass
    # P46-cam: rules 25-26 (rules_p46_cam.py, p46_cam_ai)
    try:
        mods.append(__import__('rules_p46_cam'))
    except ImportError:
        pass
    # P46-cam end
    # P46-anim: rules 23-24 (rules_p46_anim.py, p46_anim)
    try:
        mods.append(__import__('rules_p46_anim'))
    except ImportError:
        pass
    # P46-anim end
    # P47-crash: rule 27 (rules_p47_crash.py, p47_crash)
    try:
        mods.append(__import__('rules_p47_crash'))
    except ImportError:
        pass
    # P47-crash end
    for p in args:
        rows = load(p)
        res, fails = check(rows)
        for m in mods:
            try:
                r2, f2 = m.check(rows)
            except Exception as e:   # a P44 module bug never hides rules 1-15
                r2, f2 = {f'{m.__name__}': f'ERROR {e!r}'}, {}
            res.update(r2); fails.update(f2)
        report[p] = {'result': res, 'fails': {k: v[:20] for k, v in fails.items() if v}}
        print(f"== {p}")
        for k in sorted(res, key=lambda x: (isinstance(x, str), x)):
            if k not in fails: fails[k] = []
            print(f"  rule {k}: {res[k]}")
            for f in fails.get(k, [])[:6]:
                print(f"      {f}")
            if str(res[k]).startswith(('FAIL', 'ERROR')): ok = False
    if out:
        with open(out, 'w') as f: json.dump(report, f, indent=1)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
