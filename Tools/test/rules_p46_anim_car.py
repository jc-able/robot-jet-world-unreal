#!/usr/bin/env python3
"""CAR COPY (Lambo finish, transforms role; lead 14:32, BASE.md rule J "never edit the jet's scripts in place") of rules_p46_anim.py,
loaded by check_rules_car.py in place of rules_p46_anim (the jet's file is never edited; the jet suite keeps running it). One change:
rule 24's "foot down" band on CAR ROBOT rows (char=car) is DOWN_BAND_CAR = 12 x s cm (s = 0.6114: 7.3 cm) instead of the jet's 12:
the car's feet are the jet's x s, so with 12 cm its lower swing foot entered the band 0.13 of a walk cycle before its foot_flat window
(the jet's 0.03): the foot's last approach and heel strike counted as a planted slide (clips' Job 2 evidence, docs/status/lambo_clips.md).
Jet rows keep 12 cm exactly.
--- the jet file's own docstring follows ---
P46 anim rules for check_rules.py (p46_anim; brief docs/briefs/p46.md items 1, 2, 5; v8 findings 1 + 2):
  23 pose continuity: the per-frame jump of the body (pelvis), each foot and each hand (events tokens p46p = capsule-space and
     p46f = world body, FOOT_L, FOOT_R, HAND_L, HAND_R of the evaluated pose, written by ARJCharacter::TickPose in -rjlog runs;
     judged in world space, so a capsule step the mesh pivot absorbs is not a pop) never spikes: a frame whose jump exceeds 1.5 x the larger neighbouring frame's jump by more than 12 cm + 0.5 x the
     capsule's travel that frame is a pop (the v8 stop snap: a planted foot 1.6 m in one frame), and no jump exceeds 90 cm (hands 150 cm: a
     punch) + 3 x the capsule's travel (the velocity bound). Also the locomotion weights (token p46w = Idle;Walk;Run;alpha;...) never change by
     more than 0.10 in one frame (x the locomotion layer's share of the shown pose). Deliberate cuts are skipped: teleports, crash / knockdown / death / respawn (modes 8, 9), the fold and the jet
     (modes 2-4); steps inside a roll-chain jump crossfade (<= 0.2 s after roll_chain) are reported. A frame fails only when it spikes in world AND capsule space (world-only = a capsule snap: reported).
  24 planted-foot slide (Tools/capture/foot_slide_v8.py logic on the world feet of token p46f): a foot is down while its
     capsule-space height is within 12 cm of the log's planted height (3rd percentile of the on-foot foot heights); the
     horizontal travel of each down interval on foot (modes 0, 1, 7) is the slide: FAIL > 25 cm, reported > 15 cm; a contact
     during a body turn faster than 300 deg/s (the P44 run pivot of a reversal: the capsule turns about its centre) and a contact
     inside a non-locomotion clip (landing, roll, get-up: the clip's own planted feet) are reported, not failed; P46-repair: a
     run-pivot contact from > 5 m/s FAILs above 40 cm; in-place landing contacts (A_LandHeavy / A_LandLight) are reported apart.
     Crossfade alpha rates (p46w alpha) are reported with rule 23.
check(rows) -> (results {rule: str}, fails {rule: [str]}). Rows are check_rules.load() dicts.
Standalone: rules_p46_anim.py <log.csv> [...] [--v]"""
import math
import sys

RULES = (23, 24)
CUT_MODES = (8, 9)
TRANSFORM_MODES = (2, 3, 4)   # fold, jet, jet brake: the transformation (a deliberate cut in the brief) and the jet pose
FOOT_MODES = (0, 1, 7)
LOCO_CLIPS = {'A_Idle', 'A_Walk', 'A_Run'}
PIVOT_RATE = 300.0   # deg/s: a contact inside a faster body turn (the P44 run pivot) is reported; failed > 40 cm from > 5 m/s (P46-repair)
INPLACE_LAND = {'A_LandHeavy', 'A_LandLight'}   # P46-repair: in-place landings: their contacts are reported apart (open item)
NAMES = ('body', 'foot_l', 'foot_r', 'hand_l', 'hand_r')
DOWN_BAND = 12.0                 # rule 24: a foot is down within this of the planted height (cm; the jet's)
DOWN_BAND_CAR = 12.0 * 0.6114    # (car copy) the car robot rows' band: 12 x s


def _tok(r, key):
    for e in r['ev']:
        if e.startswith(key + '='):
            try:
                return [float(x) for x in e.split('=', 1)[1].split(';')]
            except ValueError:
                return None
    return None


def check(rows):
    res = {k: 'N/A' for k in RULES}
    fails = {k: [] for k in RULES}
    n = len(rows)
    if n < 3:
        return res, fails
    P = [_tok(r, 'p46p') for r in rows]
    F = [_tok(r, 'p46f') for r in rows]
    W = [_tok(r, 'p46w') for r in rows]
    if not any(p for p in P):
        res[23] = 'N/A (no p46p pose log: an older build or not the player)'
        res[24] = 'N/A (no p46f foot log)'
        return res, fails
    # frames near a deliberate cut (teleport, crash / death / respawn) are not judged
    skip = [False] * n
    for i, r in enumerate(rows):
        cut = 'teleport' in r['ev'] or 'respawn' in r['ev'] or r['mode'] in CUT_MODES or r['t'] < 0.3 \
            or (i > 0 and rows[i - 1]['mode'] in CUT_MODES) or r['mode'] in TRANSFORM_MODES \
            or (i > 0 and rows[i - 1]['mode'] in TRANSFORM_MODES and r['mode'] != rows[i - 1]['mode'])
        if cut:
            for k in range(max(0, i - 2), min(n, i + 3)):
                skip[k] = True

    def travel(i):
        return max(rows[i]['speed'], 0.0) * max(rows[i]['dt'], 1 / 60)

    # ------------------------------------------------------------------ 23 pose continuity
    # per-frame jump of each point in WORLD space (what is seen: a capsule step that the mesh pivot absorbs is no pop); older
    # logs with only the two world feet fall back to the capsule-space jump
    # a POSE snap shows in both spaces: a capsule step the mesh pivot absorbs jumps only relative to the capsule (no pop), a
    # capsule snap the pivot does not absorb jumps only in world (a movement issue, reported) -> a frame fails when it spikes in
    # both (world = what is seen, capsule space = the pose)
    J = [None] * n; JL = [None] * n
    for i in range(1, n):
        a, b = F[i - 1], F[i]
        if P[i - 1] and P[i] and len(P[i - 1]) >= 15 and len(P[i]) >= 15:
            JL[i] = [math.dist(P[i - 1][3 * k:3 * k + 3], P[i][3 * k:3 * k + 3]) for k in range(5)]
        if a and b and len(a) >= 15 and len(b) >= 15:
            J[i] = [math.dist(a[3 * k:3 * k + 3], b[3 * k:3 * k + 3]) for k in range(5)]
        else:
            J[i] = JL[i]
    world_only = []
    # the roll chain's jump to the next roll type (a 0.10-0.16 s crossfade between two roll clips by design) is reported
    chain = [False] * n; last_chain = -9.0
    for i, r in enumerate(rows):
        if 'roll_chain' in r['ev']: last_chain = r['t']
        chain[i] = r['t'] - last_chain <= 0.2
    chain_pops = []
    worst_spike = (0.0, 0, '')
    worst_jump = (0.0, 0, '')
    pops = 0
    for i in range(1, n - 1):
        if J[i] is None or skip[i]:
            continue
        tr = travel(i)
        for k in range(5):
            prev = J[i - 1][k] if J[i - 1] else J[i][k]
            nxt = J[i + 1][k] if J[i + 1] else J[i][k]
            spike = J[i][k] - 1.5 * max(prev, nxt)
            lim_s = 12.0 + 0.5 * tr
            lim_j = (150.0 if k >= 3 else 90.0) + 3.0 * tr   # hands: a punch fist reaches ~80 m/s
            if spike > worst_spike[0]: worst_spike = (spike, i, NAMES[k])
            if J[i][k] > worst_jump[0]: worst_jump = (J[i][k], i, NAMES[k])
            if spike > lim_s or J[i][k] > lim_j:
                if JL[i] is not None and JL[i - 1] is not None and JL[i + 1] is not None:
                    sl = JL[i][k] - 1.5 * max(JL[i - 1][k], JL[i + 1][k])
                    if sl <= lim_s and JL[i][k] <= lim_j:
                        world_only.append(f"t={rows[i]['t']:.2f} {NAMES[k]} {J[i][k]:.0f} cm")
                        continue
                if chain[i]:
                    chain_pops.append(f"t={rows[i]['t']:.2f} {NAMES[k]} {J[i][k]:.0f} cm")
                    continue
                pops += 1
                if len(fails[23]) < 30:
                    r = rows[i]
                    fails[23].append(f"t={r['t']:.3f} {NAMES[k]} jumped {J[i][k]:.0f} cm in one frame (neighbours {prev:.0f} / "
                                     f"{nxt:.0f}, limits spike {lim_s:.0f} / jump {lim_j:.0f}; mode {r['mode']} {r['clip']} "
                                     f"{rows[i - 1]['clip']}->{r['clip']})")
    # locomotion weights: <= 0.10 per frame
    worst_w = (0.0, 0)
    alpha_rates = []
    for i in range(1, n):
        a, b = W[i - 1], W[i]
        if not a or not b or skip[i]:
            continue
        if a[0] >= 0 and b[0] >= 0:
            # the visible change = the step x the share of the locomotion layer in the shown pose (a snap under a crossfade
            # from another clip, alpha ~0, is hidden by that clip)
            d = max(abs(b[k] - a[k]) for k in range(3)) * max(0.0, min(1.0, b[3]))
            if d > worst_w[0]: worst_w = (d, i)
            if d > 0.101 and len(fails[23]) < 40:
                fails[23].append(f"t={rows[i]['t']:.3f} locomotion weight changed {d:.3f} in one frame "
                                 f"({a[0]:.2f}/{a[1]:.2f}/{a[2]:.2f} -> {b[0]:.2f}/{b[1]:.2f}/{b[2]:.2f})")
        if 0 < b[3] < 1 and 0 <= a[3] < b[3]:
            alpha_rates.append((b[3] - a[3], rows[i]['t'], rows[i]['clip']))
    judged = sum(1 for i in range(n) if J[i] is not None and not skip[i])
    fast_fades = [x for x in alpha_rates if x[0] > 0.101]
    note = (f"{judged} frames; max spike {worst_spike[0]:.1f} cm ({worst_spike[2]} t={rows[worst_spike[1]]['t']:.2f}), "
            f"max jump {worst_jump[0]:.0f} cm ({worst_jump[2]} t={rows[worst_jump[1]]['t']:.2f}), "
            f"max loco weight step {worst_w[0]:.3f}")
    if fast_fades:
        mx = max(fast_fades)
        note += f"; crossfades > 10 %/frame: {len(fast_fades)} frames (max {mx[0]:.2f} at t={mx[1]:.2f} into {mx[2]}, report)"
    if chain_pops:
        note += f"; REPORT {len(chain_pops)} step(s) inside a roll-chain jump crossfade: " + ', '.join(chain_pops[:3])
    if world_only:
        note += f"; REPORT {len(world_only)} world-only step(s) (the capsule moved, not the pose): " + ', '.join(world_only[:3])
    res[23] = ('PASS' if not fails[23] else 'FAIL') + f" ({note})"

    # ------------------------------------------------------------------ 24 planted-foot slide
    zs = []
    for i in range(n):
        if P[i] and rows[i]['mode'] in FOOT_MODES and not skip[i]:
            zs += [P[i][5], P[i][8]]
    if len(zs) < 30 or not any(f for f in F):
        res[24] = 'N/A (no on-foot frames with the foot log)'
        return res, fails
    zs.sort()
    floor = zs[int(len(zs) * 0.03)]
    contacts = 0; worst = (0.0, 0.0, ''); reported = []; pivots = []; landing = []; inplace_rep = []
    for k, side in ((0, 'L'), (1, 'R')):
        seg = None
        for i in range(n + 1):
            down = False
            if i < n and P[i] and F[i] and not skip[i] and rows[i]['mode'] in FOOT_MODES:
                band = DOWN_BAND_CAR if rows[i].get('char') == 'car' else DOWN_BAND   # (car copy)
                down = P[i][5 + 3 * k] <= floor + band
            if down:
                w = F[i][3 + 3 * k:6 + 3 * k] if len(F[i]) >= 15 else F[i][3 * k:3 * k + 3]
                if seg is None:
                    seg = [i, w, i, w, rows[i]['speed_h'], set()]
                    if W[i] and 0 <= W[i][3] < 1: seg[5].add('landing crossfade')   # it touches down inside a landing's crossfade
                else: seg[2], seg[3] = i, w
                seg[5].add(rows[i]['clip'])
                try:
                    if float(rows[i].get('melee_step') or 0) > 0: seg[5].add('punch')   # the punch clips' own footwork
                except ValueError:
                    pass
            elif seg is not None:
                if seg[2] - seg[0] >= 2:
                    contacts += 1
                    d = math.hypot(seg[3][0] - seg[1][0], seg[3][1] - seg[1][1])
                    t0, t1 = rows[seg[0]]['t'], rows[seg[2]]['t']
                    msg = f"foot {side} down {t0:.2f}-{t1:.2f} slid {d:.0f} cm (speed at start {seg[4] / 100:.1f} m/s)"
                    yr = max((abs(((rows[j]['yaw'] - rows[j - 1]['yaw'] + 180) % 360) - 180) / max(rows[j]['dt'], 1e-3)
                              for j in range(max(seg[0], 1), seg[2] + 1)), default=0.0)
                    # P46-repair (v9 check: run pivots skidded 1.2-1.4 m and heavy landings 0.9-2.7 m, both only reported): a contact in
                    # a run pivot that starts above 5 m/s FAILs above 40 cm (the foot turning on its ball under a 400-700 deg/s body turn moves
                    # the FOOT bone ~30 cm; v9: 116-141 cm); a contact in an in-place landing (A_LandHeavy / A_LandLight, no roll, no
                    # punch) is counted and reported on its own (open item); other pivots / clips stay reported
                    inplace = (seg[5] - LOCO_CLIPS - {'landing crossfade'}) and (seg[5] - LOCO_CLIPS - {'landing crossfade'}) <= INPLACE_LAND
                    if yr > PIVOT_RATE and d > 15.0:
                        pivots.append(msg + f" during a {yr:.0f} deg/s run pivot")
                        if d > 40.0 and seg[4] > 500.0: fails[24].append(msg + f" during a {yr:.0f} deg/s run pivot")
                    elif inplace:
                        # (counted and named; still report-only: the reach foot's step back under the body in the touchdown
                        # crossfade is an open P46-repair item, see cpp_interfaces "P46 repair")
                        if d > 15.0: inplace_rep.append(msg + ' (' + '/'.join(sorted(seg[5] - LOCO_CLIPS)) + ')')
                    elif not seg[5] <= LOCO_CLIPS:
                        if d > 15.0: landing.append(msg + ' (' + '/'.join(sorted(seg[5] - LOCO_CLIPS)) + ')')
                    else:
                        if d > worst[0]: worst = (d, t0, side)
                        if d > 25.0: fails[24].append(msg)
                        elif d > 15.0: reported.append(msg)
                seg = None
    if contacts == 0:
        res[24] = 'N/A (no planted contacts on foot)'
        return res, fails
    res[24] = ('PASS' if not fails[24] else 'FAIL') + \
        f" ({contacts} contacts; worst slide {worst[0]:.1f} cm (foot {worst[2]} t={worst[1]:.2f}); {len(reported)} over 15 cm" + \
        (': ' + '; '.join(reported[:4]) if reported else '') + \
        (f"; REPORT {len(pivots)} contact(s) in a run pivot (the body turns > {PIVOT_RATE:.0f} deg/s about the capsule, the planted "
         f"foot skids): " + '; '.join(pivots[:3]) if pivots else '') + \
        (f"; REPORT {len(inplace_rep)} IN-PLACE LANDING contact(s) over 15 cm (open): " + '; '.join(inplace_rep[:3]) if inplace_rep else '') + \
        (f"; REPORT {len(landing)} landing / roll / combat-clip contact(s) over 15 cm (not the locomotion): " + '; '.join(landing[:3]) if landing else '') + ')'
    return res, fails


if __name__ == '__main__':
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from check_rules import load
    verbose = '--v' in sys.argv
    bad = False
    for p in [a for a in sys.argv[1:] if not a.startswith('--')]:
        res, fails = check(load(p))
        print(f"== {p}")
        for k in RULES:
            print(f"  rule {k}: {res[k]}")
            for f in fails[k][:(40 if verbose else 6)]:
                print(f"      {f}")
            if str(res[k]).startswith('FAIL'): bad = True
    sys.exit(1 if bad else 0)
