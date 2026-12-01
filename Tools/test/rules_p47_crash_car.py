#!/usr/bin/env python3
"""CAR COPY (Lambo finish, world role; SPEC_LAMBO 4.1 / 4.3 rule 40: "jet rules 21 and 27 (a)-(f) with car constants") of
rules_p47_crash.py, loaded by check_rules_car.py in place of rules_p47_crash (the jet's file is never edited, rule J). A crash case
whose p47i= row carries the car's car_crash_k: token (ARJCarCharacter::CrashLawToken: A, P, mu, upmax m/s, drag terminal m/s, slide
mu, slide k, A17 k, body scale s) is judged with those numbers: (a) v' = the jet law + A17's dig-in vz' = min(max(v'_z, k |v_n|),
upmax); (c) the along-wall drift <= 3 m x s and the wall-foot bound + 3 m x s; (d) > 1 m x s; (h) the slide law's mu / k; (b) per
angle over every wall case (a car hits on the ground: no 100 m height filter); (k) needs a >= 50 m fall (none for a ground crash).
Cases without the token (a jet crash in a mixed run) use the jet's numbers exactly as rules_p47_crash.py.
--- the jet file's own docstring follows ---
P47 crash physics rule for check_rules.py (p47_crash; brief docs/briefs/p47_crash.md item 8; JC P46 / P47).
Rule 27 (crash physics), per crash case (a case starts at an events token p47i=, written by ARJCharacter::BeginCrash):
  (a) the post-impact velocity matches v' = -e v_n + v_t - dv_t (e from CrashBounceA |v_n|^CrashBounceP, Coulomb dv_t =
      min(|v_t|, mu (1 + e) |v_n|)) within 10 deg / 20 % (measured: the first p47 row's velocity)
  (b) the touchdown distance from the hit point grows with the impact speed for each impact angle (0 / 30 / 60 deg from head-on)
  (c) head-on (< 5 deg): along-wall drift <= 3 m; P47-repair (check v11: the old "within 15 m" bound needed an extra horizontal
      brake that made every fall the same vertical drop): the touchdown out from the wall foot is no farther than the air-drag-only
      ballistic path from v' predicts (x 1.25 + 3 m; no extra push off the wall)
  (d) angled: the touchdown is displaced along the wall the way v_t points (> 1 m)
  (e) the emergency transform (p47u=, s after the hit stop) <= 0.30 s
  (f) >= 80 % of the airborne frames after the unfold (crash_phase 3, |v| > 5 m/s) have angle(back, v) <= 35 deg and hands + feet
      behind the torso (dot with v < 0); frames of the last 0.6 s before the touchdown on a shallow path (> 35 deg from straight
      down) are counted apart: there the back turns down so it lands first (g); on a ground / terrain hit the reference is
      (v_x, v_y, -|v_z| - tan(22 deg) |v_h| - 15 m/s) (P47-repair: the skim leans back onto its back; check v11 found it upright) and the
      last-0.6 s frames are judged too (the reference is already down); fewer than 20 judged frames = "n/j" in the summary
  (g) the back touches first: at the touchdown the back faces down (back.z <= -0.7) and no hand / foot / head joint is > 50 cm below
      the torso; face up before the get-up (chest_up > 0.5 on the last lie frame)
  (h) stability: no hand / foot speed > torso speed + 30 m/s, no NaN, no joint > 20 cm under the ground while lying, settled (speed_h
      < 0.5 m/s) <= max(3, slide time + 1.5) s after the touchdown (slide: a = 0.6 g + 0.03 v^2 /m), crash -> get-up <= 12 s
  (i) camera: the crash camera never swings > 90 deg/s (0.25 s windows) from the hit to the get-up
  (j) sounds: crash_impact at the hit, crash_land exactly once per case
  (k) P47-repair (check v11: "the crash fall still looks the same at any impact speed"): on a wall hit from >= 50 m the horizontal
      speed 2 s after the hit is >= 60 % of the air-drag-only prediction from v' (no extra braking); per angle the horizontal speed
      at +2 s, the horizontal speed at the touchdown and the slide length grow with the impact speed
p47 token (per crash frame, player, -rjlog): phase; torso xyz; vel xyz; back xyz; head xyz; HAND_L, HAND_R, FOOT_L, FOOT_R, HEAD
relative to the torso (xyz each); ground z; limb weight; unfold progress.
check(rows) -> (results {rule: str}, fails {rule: [str]}). Stand-alone: rules_p47_crash.py <csv> [...] prints the per-case table."""
import math
import sys

RULES = (27,)
BOUNCE_A, BOUNCE_P, UP_MAX = 0.144, 0.77, 1500.0   # URJTuning CrashBounceA / P (P47-repair; was 0.1825 / 0.756)
GROUND_ALIGN = 0.6    # URJTuning::CrashGroundAlignTime
GROUND_TILT = math.tan(math.radians(22.0))   # URJTuning::CrashGroundBackTiltDeg
DRAG_TERMINAL = 4500.0                        # URJTuning::CrashDragTerminal (cm/s)
CAR_BACK_SURFACE = 89.8   # cm: the car robot's TORSO back surface behind the torso pivot (r9D rest, clips' T3 evidence; ROOF 98.0)


JET_K = dict(A=BOUNCE_A, P=BOUNCE_P, mu=None, up=UP_MAX, drag=DRAG_TERMINAL, smu=0.6, sk=0.03, k=0.0, s=1.0)


def car_k(r):
    """the car's crash law constants on this row (car_crash_k token), else the jet's"""
    t = tok(r, 'car_crash_k:')
    if t is None:
        return dict(JET_K)
    p = [float(x) for x in t.split(':')]
    d = dict(A=p[0], P=p[1], mu=p[2], up=p[3] * 100.0, drag=p[4] * 100.0, smu=p[5], sk=p[6] * 100.0, k=p[7], s=1.0)
    if len(p) > 8: d['s'] = p[8]
    return d


def drag_path(v, h, t_stop=None, drag=None):
    """air-drag-only ballistic path from velocity v (cm/s) at height h (cm) above the ground: (horizontal distance at touchdown cm,
    horizontal speed at t_stop cm/s or None, horizontal speed at touchdown cm/s)"""
    k = 980.0 / (drag or DRAG_TERMINAL) ** 2
    vx, vy, vz = v; x = y = 0.0; z = h; t = 0.0; dt = 1.0 / 240.0; vh_t = None
    while z > 0.0 and t < 30.0:
        s = math.sqrt(vx * vx + vy * vy + vz * vz); f = min(k * s * dt, 0.5)
        vx -= vx * f; vy -= vy * f; vz -= vz * f; vz -= 980.0 * dt
        x += vx * dt; y += vy * dt; z += vz * dt; t += dt
        if t_stop is not None and vh_t is None and t >= t_stop: vh_t = math.hypot(vx, vy)
    return math.hypot(x, y), vh_t, math.hypot(vx, vy)


def tok(r, key):
    for t in r.get('ev', ()):
        if t.startswith(key):
            return t[len(key):]
    return None


def fl(s):
    return [float(x) for x in s.split(';')]


def v3(a, i):
    return (a[i], a[i + 1], a[i + 2])


def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def norm(a): return math.sqrt(dot(a, a))
def unit(a):
    n = norm(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-9 else (0.0, 0.0, 0.0)
def ang(a, b):
    na, nb = norm(a), norm(b)
    if na < 1e-9 or nb < 1e-9: return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(a, b) / (na * nb)))))


def expected(vin, n, mu, K=None):
    K = K or JET_K
    vn = dot(vin, n); vt = sub(vin, mul(n, vn)); vni = max(-vn, 0.0)
    b = K['A'] * (vni / 100.0) ** K['P'] * 100.0 if vni > 1 else 0.0
    e = b / vni if vni > 1 else 0.0
    dvt = min(norm(vt), mu * (1 + e) * vni)
    v = add(add(mul(n, b), vt), mul(unit(vt), -dvt))
    # A17 (the car): the nose digs in, the body is thrown up; the jet law's part capped by the pawn's cap, the dig-in by the jet's 15 m/s
    vz = max(min(v[2], K['up']), min(K['k'] * vni, JET_K['up'])) if K['k'] > 0.0 else min(v[2], K['up'])
    v = (v[0], v[1], vz)
    return v


def cases(rows):
    starts = [i for i, r in enumerate(rows) if tok(r, 'p47i=')]
    out = []
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(rows)
        out.append(rows[s:e])
    return out


def analyse(seg):
    d = {}
    p = fl(tok(seg[0], 'p47i='))
    vin, n, vout, e, mu, hit = v3(p, 0), v3(p, 3), v3(p, 6), p[9], p[10], v3(p, 11)
    d.update(vin=vin, n=n, vout=vout, e=e, mu=mu, hit=hit, t0=seg[0]['t'])
    K = car_k(seg[0]); d['K'] = K; d['car'] = K['k'] > 0.0
    # (Lambo finish) v0's car config played A_LandRoll as the crash's fall / back landing / get-up (CrashFallBack / LandBack /
    # GetupBack) until moves imported the P12 clips (9772d1c). The pose rules (g) and the limb-speed / settle part of (h) judge those
    # clips' shapes (phases >= 3): a case still on that stand-in reports them PENDING, never a pass. The emergency unfold (UnfoldFall,
    # still v0's A_UnfoldRun_* until fold9's A_UnfoldFall) plays in phases 1-2, which (g) / (h) do not judge (rule 6 reports it)
    clips = {r.get('clip', '') for r in seg if int(r.get('mode', 0)) == 8}
    d['standin'] = d['car'] and 'A_LandRoll' in clips
    nh = unit((n[0], n[1], 0.0)); d['wall'] = abs(n[2]) < 0.7
    vinh = (vin[0], vin[1], 0.0)
    d['speed'] = norm(vin) / 100.0
    d['angle'] = ang(vinh, mul(nh, -1.0)) if d['wall'] else -1.0
    th = unit(sub(vinh, mul(nh, dot(vinh, nh)))) if d['wall'] else (0.0, 0.0, 0.0)
    if norm(th) < 0.5: th = (-nh[1], nh[0], 0.0)
    d['th'] = th; d['nh'] = nh
    pr = [(r, fl(tok(r, 'p47='))) for r in seg if tok(r, 'p47=')]
    d['p47'] = pr
    d['first_v'] = v3(pr[0][1], 4) if pr else None
    d['exp_v'] = expected(vin, n, mu, K)
    u = [r for r in seg if tok(r, 'p47u=')]
    d['unfold'] = float(tok(u[0], 'p47u=')) if u else None
    td = [r for r in seg if tok(r, 'p47td=')]
    gu = [r for r in seg if 'crash_ground' in r['ev']]
    d['ground_unfold'] = bool(gu)
    if td:
        q = fl(tok(td[0], 'p47td='))
        d['td_t'] = td[0]['t']; d['td_p'] = v3(q, 0); d['td_v'] = v3(q, 3)
    elif gu:
        d['td_t'] = gu[0]['t']; d['td_p'] = (gu[0]['cx'], gu[0]['cy'], gu[0]['cz']); d['td_v'] = None
    else:
        d['td_t'] = None
    if d['td_t'] is not None:
        rel = sub(d['td_p'], d['hit'])
        d['wall_dist'] = dot(rel, nh) / 100.0
        d['drift'] = dot(rel, th) / 100.0
        d['td_dist'] = math.hypot(rel[0], rel[1]) / 100.0
    gt = [r for r in seg if 'getup' in r['ev']]
    d['getup_t'] = gt[0]['t'] if gt else None
    # P47-repair: height of the fall, horizontal speed 2 s after the hit, slide length (capsule, touchdown -> settled)
    d['height'] = (pr[0][1][3] - pr[0][1][28]) if pr else None
    late = [p for r, p in pr if r['t'] - d['t0'] >= 2.0 and int(p[0]) <= 3]
    d['vh2'] = math.hypot(late[0][4], late[0][5]) if late else None
    d['slide'] = None
    if d['td_t'] is not None and not d['ground_unfold']:
        tdr = [r for r in seg if r['t'] >= d['td_t'] - 1e-6]
        if tdr:
            st = next((r for r in tdr if r['t'] > d['td_t'] + 0.05 and r['speed_h'] < 50.0), None)
            if st is not None: d['slide'] = math.hypot(st['cx'] - tdr[0]['cx'], st['cy'] - tdr[0]['cy']) / 100.0
    d['vh_td'] = math.hypot(d['td_v'][0], d['td_v'][1]) if d['td_t'] is not None and d.get('td_v') else None
    d['pred'] = drag_path(d['first_v'], d['height'], 2.0, K['drag']) if d['first_v'] is not None and d['height'] and d['height'] > 500.0 else None
    if d['car'] and d['pred'] is None and d['first_v'] is not None and d['height'] is not None:
        d['pred'] = drag_path(d['first_v'], max(d['height'], 1.0), 2.0, K['drag'])   # a ground crash: from the torso's height
    d['seg'] = seg
    return d


def check(rows):
    res = {27: 'N/A'}
    fails = {27: []}
    cs = [analyse(s) for s in cases(rows)]
    if not cs:
        res[27] = 'N/A (no P47 crash)'
        return res, fails
    F = fails[27]
    notes = []
    for k, d in enumerate(cs):
        tag = f"case {k} ({d['speed']:.0f} m/s, {d['angle']:.0f} deg from head-on)" if d['wall'] else f"case {k} (terrain, {d['speed']:.0f} m/s)"
        # (a)
        if d['first_v'] is not None:
            ex, me = d['exp_v'], d['first_v']
            a = ang(ex, me); rel = abs(norm(me) - norm(ex)) / max(norm(ex), 1.0)
            if (a > 10.0 and norm(ex) > 300) or rel > 0.2:
                F.append(f"(a) {tag}: post-impact v {norm(me) / 100:.1f} m/s vs formula {norm(ex) / 100:.1f} m/s, {a:.1f} deg apart")
        # (e)
        if d['unfold'] is not None and d['unfold'] > 0.30:
            F.append(f"(e) {tag}: transform {d['unfold']:.3f} s > 0.30 s")
        if d['unfold'] is None and not d['ground_unfold']:
            F.append(f"(e) {tag}: no p47u (the unfold never finished in the air)")
        # (c) / (d)
        if d['td_t'] is None:
            F.append(f"{tag}: no touchdown")
        elif d['wall'] and d['angle'] < 5.0:
            # (from where the torso starts after the impact: the capsule is moved clear of the wall at the hit)
            w0 = dot(sub(v3(d['p47'][0][1], 1), d['hit']), d['nh']) / 100.0 if d['p47'] else 0.0
            S = d['K']['s']
            lim = max(w0, 0.0) + (d['pred'][0] / 100.0) * 1.25 + 3.0 * S if d['pred'] else 15.0
            if d['wall_dist'] > lim or abs(d['drift']) > 3.0 * S:
                F.append(f"(c) {tag}: touchdown {d['wall_dist']:.1f} m from the wall foot, drift {d['drift']:.1f} m (want <= {lim:.1f} / <= {3.0 * S:.2f})")
        elif d['wall']:
            if d['drift'] < 1.0 * d['K']['s']:
                F.append(f"(d) {tag}: along-wall displacement {d['drift']:.1f} m (want > {d['K']['s']:.2f} m along v_t)")
        # (f)
        good = tot = 0
        for r, p in d['p47']:
            if int(p[0]) != 3 or p[-1] < 0.999: continue
            v = v3(p, 4)
            if norm(v) < 500.0: continue
            if not d['wall']:
                # a ground / terrain hit: the back follows the travel but always toward the ground (CrashP47Air): the reference
                # direction is (v_x, v_y, -|v_z| - 15 m/s)
                v = (v[0], v[1], -abs(v[2]) - GROUND_TILT * math.hypot(v[0], v[1]) - 1500.0)
            if r['ev'] & {'crash_land', 'touchdown'}: continue
            # the last GROUND_ALIGN s before the touchdown the back turns down (g wins) when the path is shallow (> 35 deg from down)
            # (P47-repair: a ground hit's reference is already tilted down: judged)
            if d['wall'] and d['td_t'] is not None and d['td_t'] - r['t'] < GROUND_ALIGN and ang(v, (0.0, 0.0, -1.0)) > 35.0:
                d.setdefault('aligned', 0); d['aligned'] += 1
                continue
            tot += 1
            back = v3(p, 7)
            ok = ang(back, v) <= 35.0 and all(dot(v3(p, 13 + 3 * j), v) < 0.0 for j in range(4))
            good += ok
        d['f'] = (good, tot)
        if tot >= 20 and good < 0.8 * tot:
            F.append(f"(f) {tag}: back-first + limbs trailing on {good}/{tot} airborne frames ({100 * good / tot:.0f} % < 80 %)")
        # (g)
        if d['td_t'] is not None and not d['ground_unfold']:
            pre = [(r, p) for r, p in d['p47'] if r['t'] <= d['td_t'] + 1e-6 and int(p[0]) <= 3]
            if pre:
                r, p = pre[-1]
                back = v3(p, 7)
                low = min(p[15], p[18], p[21], p[24], p[27])
                head_ok = True
                if d['car']:
                    # (Lambo finish, transforms; clips' T3 evidence, lead 14:25) the car's HEAD joint is rigid in the TORSO frame and sits
                    # 49.6 cm BEHIND (157 cm above) the torso pivot (the jet's 35.7 cm in front): flat on its back it is always ~50-55 cm
                    # "below the torso" while the TORSO's back surface (89.8 cm behind the pivot; ROOF 98.0) is 35-40 cm lower still. The
                    # car's head row is judged against that back surface (the back must touch first: the head joint no lower than the
                    # back surface's z = 89.8 cm x back.z); the 4 limb rows keep the jet's 50 cm below the torso pivot
                    low = min(p[15], p[18], p[21], p[24])
                    head_ref = CAR_BACK_SURFACE * back[2]
                    head_ok = p[27] >= head_ref
                    d['g_head'] = (p[27], head_ref)
                d['g'] = (back[2], low)
                if (back[2] > -0.7 or low < -50.0 or not head_ok) and not d['standin']:
                    if d['car']:
                        F.append(f"(g) {tag}: at the touchdown back.z {back[2]:.2f} (want <= -0.7), lowest limb joint {low:.0f} cm vs the torso "
                                 f"(want >= -50), head joint {p[27]:.0f} cm vs the back surface {head_ref:.0f} cm (want >=)")
                    else:
                        F.append(f"(g) {tag}: at the touchdown back.z {back[2]:.2f} (want <= -0.7), lowest limb joint {low:.0f} cm vs the torso")
        lie = [r for r in d['seg'] if str(r.get('crash_phase', '')).strip() == '5']
        if lie:
            cu = float(lie[-1].get('chest_up', 0) or 0)
            if cu < 0.5 and not d['standin']: F.append(f"(g) {tag}: chest_up {cu:.2f} on the last lie frame (want face up > 0.5)")
        # (h)
        spike = 0.0; nan = False; pen = 0.0
        prev = None
        for r, p in d['p47']:
            if any(math.isnan(x) for x in p): nan = True; continue
            tp = v3(p, 1)
            parts = [add(tp, v3(p, 13 + 3 * j)) for j in range(4)]
            # (the emergency unfold, phases 1-2, is the film's clip at x3 turning 90 deg in 0.26 s by JC's "very quick": reported, not judged)
            if prev is not None and r['dt'] > 0.004 and int(p[0]) == int(prev[2][0]) and int(p[0]) >= 3:
                dt = r['t'] - prev[0]
                if dt > 0.004:
                    vt = norm(sub(tp, prev[1])) / dt
                    for j in range(4):
                        vs = norm(sub(parts[j], prev[3][j])) / dt
                        spike = max(spike, (vs - vt) / 100.0)
            prev = (r['t'], tp, p, parts)
            if int(p[0]) == 5:
                g = p[28]
                for z in [tp[2]] + [q[2] for q in parts] + [tp[2] + p[27]]:
                    pen = max(pen, g - z)
        if nan: F.append(f"(h) {tag}: NaN in the p47 log")
        if spike > 30.0 and not d['standin']: F.append(f"(h) {tag}: a hand / foot moved {spike:.1f} m/s faster than the torso")
        if pen > 20.0: F.append(f"(h) {tag}: a joint {pen:.0f} cm under the ground while lying")
        d['h'] = (spike, pen)
        if d['td_t'] is not None:
            st = None
            for r in d['seg']:
                if r['t'] > d['td_t'] + 0.05 and r['speed_h'] < 50.0:
                    st = r['t'] - d['td_t']; break
            d['settle'] = st
            a0, kk = d['K']['smu'] * 9.8, d['K']['sk']; v0 = (d['vh_td'] or 0.0) / 100.0
            slim = max(3.0, math.atan(v0 * math.sqrt(kk / a0)) / math.sqrt(a0 * kk) + 1.5)
            if (st is None or st > slim) and not d['standin']: F.append(f"(h) {tag}: settled {st} s after the touchdown (want <= {slim:.1f} s)")
        if d['getup_t'] is None: F.append(f"(h) {tag}: no get-up")
        elif d['getup_t'] - d['t0'] > 12.0: F.append(f"(h) {tag}: crash -> get-up {d['getup_t'] - d['t0']:.1f} s > 12 s")
        # (i) camera swing
        cams = [(r['t'], float(r['cam_yaw']), float(r['cam_pitch'])) for r in d['seg'] if d['getup_t'] is None or r['t'] <= d['getup_t']]
        mx = 0.0
        j = 0
        for i in range(len(cams)):
            while j < len(cams) and cams[j][0] - cams[i][0] < 0.25: j += 1
            if j >= len(cams): break
            dy = (cams[j][1] - cams[i][1] + 540.0) % 360.0 - 180.0
            dp = cams[j][2] - cams[i][2]
            mx = max(mx, math.hypot(dy * math.cos(math.radians(cams[i][2])), dp) / (cams[j][0] - cams[i][0]))
        d['cam'] = mx
        if mx > 90.0: F.append(f"(i) {tag}: the crash camera swung {mx:.0f} deg/s (> 90)")
        # (j) sounds
        hitcues = set().union(*[r['cu'] for r in d['seg'][:3]]) if d['seg'] else set()
        if not any(c.startswith('crash_impact') or c.startswith('wall_hit') for c in hitcues):
            F.append(f"(j) {tag}: no crash_impact cue at the hit")
        nland = sum(1 for r in d['seg'] if any(c.startswith('crash_land') for c in r['cu']))
        if not d['ground_unfold'] and nland != 1: F.append(f"(j) {tag}: crash_land played {nland} times (want 1)")
    # (k) the speed shows in the fall: no extra horizontal braking; per angle the late / touchdown speeds and the slide grow
    for d in cs:
        if d['wall'] and d['pred'] and d['height'] >= 5000.0 and d['vh2'] is not None and d['pred'][1]:
            if d['vh2'] < 0.6 * d['pred'][1]:
                F.append(f"(k) case {d['speed']:.0f} m/s {d['angle']:.0f} deg: horizontal speed at +2 s {d['vh2'] / 100:.1f} m/s < 60 % of the air-drag "
                         f"prediction {d['pred'][1] / 100:.1f} m/s (extra braking)")
    groups = {}
    for d in cs:
        if d['wall'] and d['td_t'] is not None and not d['ground_unfold'] and d['height'] and d['height'] >= 5000.0:
            groups.setdefault(int(round(d['angle'] / 15.0)) * 15, []).append(d)
    for a, g in sorted(groups.items()):
        g.sort(key=lambda d: d['speed'])
        for key, name in (('vh2', 'horizontal speed at +2 s'), ('vh_td', 'horizontal speed at the touchdown'), ('slide', 'slide')):
            xs = [d[key] for d in g]
            if None in xs or len(xs) < 2: continue
            if any(xs[i + 1] <= xs[i] for i in range(len(xs) - 1)):
                F.append(f"(k) {a} deg from head-on: {name} not growing with the speed: " + ", ".join(f"{d['speed']:.0f} m/s {d[key] / (100.0 if key != 'slide' else 1.0):.1f}" for d in g))
    # (b) per angle: touchdown distance grows with the speed
    groups = {}
    for d in cs:
        if d['wall'] and d['td_t'] is not None and not d['ground_unfold'] and (abs(d['hit'][2] - 10000.0) < 2000.0 or d['car']):
            groups.setdefault(int(round(d['angle'] / 15.0)) * 15, []).append(d)
    for a, g in sorted(groups.items()):
        g.sort(key=lambda d: d['speed'])
        ds = [d['td_dist'] for d in g]
        if any(ds[i + 1] <= ds[i] for i in range(len(ds) - 1)):
            F.append(f"(b) {a} deg from head-on: touchdown distance not growing with the speed: " + ", ".join(f"{d['speed']:.0f} m/s {d['td_dist']:.1f} m" for d in g))
    summ = []
    for d in cs:
        f = d.get('f', (0, 0))
        bf = f"{f[0]}/{f[1]}" + (" n/j" if f[1] < 20 else "")
        ex = ""
        if d.get('vh2') is not None: ex += f" vh+2s {d['vh2'] / 100:.1f}"
        if d.get('vh_td') is not None: ex += f" vh_td {d['vh_td'] / 100:.1f}"
        if d.get('slide') is not None: ex += f" slide {d['slide']:.1f} m"
        summ.append(f"{d['speed']:.0f}m/s@{d['angle']:.0f}: wall {d.get('wall_dist', float('nan')):.1f} m drift {d.get('drift', float('nan')):.1f} m "
                    f"unfold {d['unfold'] if d['unfold'] is not None else float('nan'):.2f}s backfirst {bf}{ex}")
    pend = [d for d in cs if d.get('standin')]
    st = 'FAIL' if F else ('PENDING' if pend else 'PASS')
    res[27] = st + f" ({len(cs)} crash case(s): " + "; ".join(summ) + ")" + (f" [{len(pend)} car case(s) on v0's stand-in clips: (g) and the (h) limb / settle checks PENDING]" if pend else '')
    return res, fails


def table(path):
    sys.path.insert(0, __file__.rsplit('/', 1)[0])
    import check_rules
    rows = check_rules.load(path)
    for k, s in enumerate(cases(rows)):
        d = analyse(s)
        ex = d['exp_v']; me = d['first_v'] or (0, 0, 0)
        f = d.get('f', None)
        print(f"case {k}: {d['speed']:.0f} m/s {d['angle']:.0f} deg | v' formula {norm(ex) / 100:.1f} m/s measured {norm(me) / 100:.1f} m/s "
              f"({ang(ex, me):.1f} deg) e={d['e']:.3f} | unfold {d['unfold']} | td {'-' if d['td_t'] is None else f'{d['td_t'] - d['t0']:.2f}s'} "
              f"wall {d.get('wall_dist', float('nan')):.1f} m drift {d.get('drift', float('nan')):.1f} m dist {d.get('td_dist', float('nan')):.1f} m | "
              f"getup {'-' if d['getup_t'] is None else f'{d['getup_t'] - d['t0']:.2f}s'}")
    res, fails = check(rows)
    print('rule 27:', res[27])
    for x in fails[27]: print('   ', x)


if __name__ == '__main__':
    for p in sys.argv[1:]:
        print('==', p); table(p)
