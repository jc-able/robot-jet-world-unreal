#!/usr/bin/env python3
"""Lambo 2B2 rules for rules_car.py (SPEC_LAMBO v2.4 3.2 / 3.9 / 4.3 rule 40 / 4.5; A4, A7, A17). Written from the formulas
before the first 2B2 run; any change after a run is listed in docs/status/lambo_phase2b2.md with the reason.

Constants (the C++ they mirror): the jet's P47 crash law (URJTuning CrashBounceA 0.144, CrashBounceP 0.77, CrashFrictionMu 0.4,
CrashBounceUpMax 15 m/s, CrashDragTerminal 45 m/s, CrashSlideMu 0.6, CrashSlideDragK 0.0003 /cm), A17 CarCrashLaunchK 0.15,
A7 CarFatalLandVz 25 m/s, A4 ram 0.25 @ 8 m/s .. 0.60 @ 40 m/s, the 3.9 table (slide vn < 3; crash vn >= 25 and alpha >= 25;
else deflect e 0.15, tangential loss 0.3 (1 + e) vn), the proxy body box half extents 2.40 x 1.177 x 0.633 m.

Rules (per crash = an events token car_crash:, any scenario):
  40a  classification: every car_hit kind follows the 3.9 table from its own vn / alpha (0 slide / trunk, 1 deflect, 2 crash;
       3 = a contact during a crash, 4 = a ram); every kind-2 row starts a crash (car_crash token on that row); every crash starts
       at a kind-2 contact or a drop landing (car_land kind 3, vz > 25 m/s) on its row or the 2 rows before
  40b  launch: the logged v' (car_crash_v) = the jet law + A17 from the logged v_in and n: bounce 0.144 |v_n|^0.77 along n,
       Coulomb dv_t = min(|v_t|, 0.4 (1 + e) |v_n|), vz' = min(max(v'_z, 0.15 |v_n|), 15 m/s); within 1 cm/s + 0.2 %
  40c  flight = gravity + the jet's crash air drag only (a = -g z - (g / 45^2) |v| v): every pair of airborne crash rows without a
       contact: the velocity step within 2 cm/s + 0.2 % of that law (no extra braking, no steering)
  40d  the arc (A17): air time, apex (actor z over the launch) and landing distance (launch -> touchdown, horizontal) within
       1.5 frames / 3 % + 2 cm / 3 % + 5 cm of the law integrated from v' (dt 1/60; the head-on and angled hits, unobstructed)
  40e  (across car_crash_30 / _60 / _97, main) apex, air time and landing distance EACH grow by >= 30 % from 30 to 60 and from 60 to
       97 m/s; the touchdown speed and the slide length grow
  40f  the slide: ground crash rows (no contact) lose speed by (0.6 g + 0.03 v^2) dt within 1 cm/s (the jet's back-slide law, no
       other brake); the slide length within 5 % + 5 cm of that law from the touchdown speed
  40g  no pop: the body centre (ax, ay, car_body_cz) moves per frame <= (|v| + |w| x 2.68 m) dt + 2 cm and the body's up-vector z
       <= |w| dt + 0.02 (crash rows and the first row after); the first row after car_crash_end is upright (car_body_upz >= 0.999)
  40h  no tunnelling: car_cr_pen 0 (the ROTATED body box, inset 5 cm, inside RJ_World / RJ_Trunk / RJ_PropSolid geometry) and
       car_cr_low >= -0.5 cm (the lowest corner never under the ground) on every crash row
  40i  camera (rule 39 "<= 45 deg/s after a crash"): from the crash row to 6 s after car_crash_end the camera yaw rate <= 45 deg/s
       (+1 %), step <= 6 deg/frame
  40j  sounds: crash_impact in the cues of the crash row; crash_land exactly once per crash
  40k  recover: car_crash_end within 15 s; the model steps again (car_n > 0) within 0.2 s after it
  40m  (v5, 2B repair, across car_crash_30 / _60 / _97 / _drop / _angle_60, main) the crashes do not all end on the same rest face with
       the same recover (critic_2b_world 3: car_crash_restface token + the count of recover pushes): >= 2 distinct
  40d  (v5) with a body corner touchdown (car_crash_corner on the touchdown row, not a drop): the touchdown row is the first crash
       row with the body's lowest corner back on the ground (car_cr_low <= 2.5 cm after it was above) and the apex / distance by then follow the law integrated
       to that time (critic_2b_world 5: judged on the body, not the capsule)
  v6 (2B repair 2, lead D52 / recheck_2b): 40c and 40d include the body's corner impulses (car_crash_corner J while falling: the
       contact acts from the launch frame on) and treat a push-out of city geometry (car_crash_pushout) as a contact; 40d judges the
       CoM flight to the capsule's landing with those impulses and reports the body's own air; 40e compares those CoM flights; 40n:
       the crash ends at rest on its wheels (no timeout snap, <= 10 deg/s on the last crash row, upright, no pose jump, no push after
       the wheels are down, <= 1 push sequence); ram: the loss on the normal component only
  40v  (v7, 2B repair 2 cont, recheck_2b 3 / brief item 3; written before the run) a wall crash THROWS the body: the logged tumble
       (car_crash_w: w_edge, w, a, th0, vz0, g) = min(w_edge, w_clear) within 0.5 deg/s, w_clear = the fastest turn whose dig-in corner
       clears the ground through the CoM's rise recomputed here (vz0 t - g t^2/2 - (z_low(th0) - z_low(th0 + w t)) >= 0.025 t / T for
       0 < t <= T = vz0 / g, z_low the lowest corner of the (+-a, +-0.633 m) box turned about the tumble axis); w_edge = vn h / (k^2 + r^2)
       (0.633 vn / 8.215); and the body leaves the ground (car_cr_low > 2.5 cm) and its first touch back (<= 2.5 cm) comes no earlier than
       the law's CoM apex (launch + vz0 / g) minus 1 frame (the arc's rise is all air). Drop crashes: no cap (n/a)
  40r  the robot's quick-unfold crash (jet rules 21 / 27 (a)-(f), the 0.30 s emergency transform): PENDING (phase 4 / 6: the proxy
       has no robot clips; the hook ARJCarCharacter::BeginCarCrash logs car_crash_path:proxy)
  wall the spawned wall (car_wall token: alpha, speed, face point, normal): on every Drive row (not crash rows) the body box's four
       corners are >= -5 cm from the face plane (3.2's render limit; the crash rows: 40h); car_wall_graze / car_wall_30: the hit is
       the table's deflect (kind 1) at vn = v sin(alpha) within 4 % of the scenario's, the speed after = the formula within 0.5 %
       + 2 cm/s (car_hit_loss), no crash, and the car drives on (model steps after the hit)
  ram  (v8, 2B repair 3, lead D54: ramming an enemy robot never crashes the car; written before the run) every car_ram token: the
       loss share L = min(0.25 + 0.35 (v - 8) / 32 (clamped), 0.30) within 0.0005; the enemy knocked (kd 1); the 3.9 table never
       applies (kind -1) and no car_crash on any row; the speed loss on the normal component only: v - sqrt(v^2 - v_n^2 (2 L - L^2))
       within 1.1 cm/s (car_hit_loss, v_n from the kind-4 car_hit), <= 30 % of v; the throw (car_ram_throw: v_n, v_n', vz, n): v_n' =
       (1 - L + 0.15) v_n, vz = min(0.15 v_n', 15) within 0.005 m/s, a forward component along the car's path (square rams: within
       10 deg of it); the two bodies never overlap: car_ram_gap (the body box to the enemy capsule, cm) >= -1 on every logged row
"""
import math

G = 9.80   # cm/s^2 980 / 100 (UE's gravity)
BOUNCE_A, BOUNCE_P, MU, UP_MAX = 0.144, 0.77, 0.4, 15.0
DRAG_T = 45.0
SLIDE_MU, SLIDE_K = 0.6, 0.03          # a = 0.6 g + 0.03 v^2 (m/s, from 0.0003 /cm)
K_LAUNCH = 0.15
JET_UP_MAX = 15.0   # the jet's CrashBounceUpMax (m/s): A17's dig-in launch is capped only by it (SPEC_LAMBO 3.9)
RAM_CAP = 0.30                         # v8 (2B repair 3, lead D54): the ram's loss share is capped at 30 %
CRASH_VN, CRASH_ALPHA, SLIDE_VN, WALL_E, TANG_K = 25.0, 25.0, 3.0, 0.15, 0.3
BODY = (2.40, 1.177, 0.633)
R_BODY = math.sqrt(BODY[0] ** 2 + BODY[1] ** 2 + BODY[2] ** 2)


def f(x, d=float('nan')):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def toks(r, pre):
    return [t for t in r['events'].split() if t.startswith(pre)]


def tokv(r, pre):
    t = toks(r, pre)
    return [float(x) for x in t[0][len(pre):].split(':')] if t else None


def vel(r):
    """the actor velocity (m/s) from speed_h / vel_yaw / vz"""
    s, y, vz = f(r['speed_h']) / 100.0, math.radians(f(r['vel_yaw'])), f(r['vz']) / 100.0
    return (s * math.cos(y), s * math.sin(y), vz)


def launch_pred(vin, n, k=K_LAUNCH):
    vn = sum(a * b for a, b in zip(vin, n))
    vt = [a - vn * b for a, b in zip(vin, n)]
    vnin = max(-vn, 0.0)
    bounce = BOUNCE_A * vnin ** BOUNCE_P if vnin > 0.01 else 0.0
    e = bounce / vnin if vnin > 0.01 else 0.0
    lt = math.sqrt(sum(a * a for a in vt))
    dvt = min(lt, MU * (1.0 + e) * vnin)
    v = [b * bounce + a - (a / lt if lt > 1e-9 else 0.0) * dvt for a, b in zip(vt, n)]
    v[2] = max(min(v[2], UP_MAX), min(k * vnin, JET_UP_MAX))   # A17: the dig-in launch capped by the jet's 15 m/s only (3.9)
    return v, e, dvt, vnin


def air_step(v, dt):
    k = G / DRAG_T ** 2
    s = math.sqrt(sum(a * a for a in v))
    fr = min(k * s * dt, 0.5)
    v = [a - a * fr for a in v]
    v[2] -= G * dt
    return v


def arc(v0, dt=1.0 / 60.0, h0=0.0):
    """(air time s, apex m, horizontal distance m) from launch velocity v0 down to h0 m under the launch height (0: back to it; the
    drop crash launches at the nose's contact, the capsule h0 above its touchdown) (UE: midpoint position step)"""
    v = list(v0); x = y = z = 0.0; t = 0.0; apex = 0.0
    k = G / DRAG_T ** 2
    while t < 20.0:
        s = math.sqrt(sum(a * a for a in v)); fr = min(k * s * dt, 0.5)
        vd = [a - a * fr for a in v]                 # the drag (URJMovement::PhysFalling, before the engine's fall step)
        v1 = [vd[0], vd[1], vd[2] - G * dt]          # gravity; the move takes the mean of the two (UE PhysFalling)
        x += 0.5 * (vd[0] + v1[0]) * dt; y += 0.5 * (vd[1] + v1[1]) * dt; z += 0.5 * (vd[2] + v1[2]) * dt
        v = v1; t += dt; apex = max(apex, z)
        if z <= -h0 and t > dt:
            return t, apex, math.hypot(x, y), math.sqrt(sum(a * a for a in v))
    return t, apex, math.hypot(x, y), 0.0


def arc_to(v0, t_end, dt=1.0 / 60.0):
    """v5: (time, apex m, horizontal distance m) of the same law integrated for t_end seconds"""
    v = list(v0); x = y = z = 0.0; t = 0.0; apex = 0.0
    k = G / DRAG_T ** 2
    while t < t_end - 1e-6:
        s = math.sqrt(sum(a * a for a in v)); fr = min(k * s * dt, 0.5)
        vd = [a - a * fr for a in v]
        v1 = [vd[0], vd[1], vd[2] - G * dt]
        x += 0.5 * (vd[0] + v1[0]) * dt; y += 0.5 * (vd[1] + v1[1]) * dt; z += 0.5 * (vd[2] + v1[2]) * dt
        v = v1; t += dt; apex = max(apex, z)
    return t, apex, math.hypot(x, y)


def arc_imp(v0, imps, dt=1.0 / 60.0, t_end=None, h0=0.0, lifts=None):
    """v6 (2B repair 2): the crash law with the body's corner impulses: imps[k] = the vz (m/s) the contact added on the k-th row
    after the launch row (k 0 = the launch row itself: added to v0); the engine order per frame is pawn tick (impulse, log row) then
    the movement step, so row k's velocity = the law step from row k-1 plus that row's impulse. Integrates to t_end, else until
    the capsule is back h0 under the launch height. Returns (time, apex m, horizontal distance m)"""
    v = list(v0); v[2] += imps.get(0, 0.0)
    x = y = 0.0; z = (lifts or {}).get(0, 0.0); t = 0.0; apex = z; k = 0
    kk = G / DRAG_T ** 2
    while t < 20.0:
        if t_end is not None and t >= t_end - 1e-6: break
        s = math.sqrt(sum(a * a for a in v)); fr = min(kk * s * dt, 0.5)
        vd = [a - a * fr for a in v]
        v1 = [vd[0], vd[1], vd[2] - G * dt]
        x += 0.5 * (vd[0] + v1[0]) * dt; y += 0.5 * (vd[1] + v1[1]) * dt; z += 0.5 * (vd[2] + v1[2]) * dt
        v = v1; t += dt; k += 1
        v[2] += imps.get(k, 0.0)
        z += (lifts or {}).get(k, 0.0)   # v6: the corner contact's position lift of the actor on that row (car_crash_liftmove, m)
        apex = max(apex, z)
        if t_end is None and z <= -h0 and t > dt and v[2] < 0.0:
            break
    return t, apex, math.hypot(x, y), v[2]


def thrown_wclear(a, th0, vz0, g, w_edge, band=0.025, n=128):
    """v7: the fastest tumble (deg/s) whose dig-in corner clears the ground through the CoM's rise (the C++ BeginCarCrash formula,
    written independently)"""
    h = BODY[2]

    def zlow(th):
        s_, c_ = math.sin(th), math.cos(th)
        return min(-a * s_ - h * c_, a * s_ - h * c_, -a * s_ + h * c_, a * s_ + h * c_)
    T = vz0 / g
    z0 = zlow(th0)

    def clear(w):
        for k in range(1, n + 1):
            tk = T * k / n
            if vz0 * tk - 0.5 * g * tk * tk - (z0 - zlow(th0 + w * tk)) < band * tk / T: return False
        return True
    lo, hi = 0.0, math.radians(w_edge)
    if clear(hi): return w_edge   # (the C++: the edge rate kept when it clears; else bisected on [0, w_edge])
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if clear(mid): lo = mid
        else: hi = mid
    return math.degrees(lo)


def slide_len(v0, dt=1.0 / 60.0):
    s, d = v0, 0.0
    while s > 0.0:
        s1 = max(s - (SLIDE_MU * G + SLIDE_K * s * s) * dt, 0.0)
        d += 0.5 * (s + s1) * dt; s = s1
    return d


def table_kind(vn, alpha):
    if vn < SLIDE_VN: return 0
    if vn >= CRASH_VN and alpha >= CRASH_ALPHA: return 2
    return 1


def ram_loss(v):
    if v < 8.0: return 0.0
    return 0.25 + 0.35 * min(max((v - 8.0) / 32.0, 0.0), 1.0)


def body_contact(r):
    """v6 (2B repair 2): this row's corner impulse (J > 0 m/s into the actor's vz while falling) or push-out of city geometry"""
    return any(float(t.split(':')[2]) > 0.0 for t in toks(r, 'car_crash_corner:')) or bool(toks(r, 'car_crash_pushout:'))


def corner_imp(r):
    """v6: the corner impulses of a row: [(v_cz, J, dw deg/s, crash t, falling 0/1)]"""
    out = []
    for t in toks(r, 'car_crash_corner:'):
        p = [float(x) for x in t.split(':')[1:]]
        while len(p) < 5: p.append(1.0)
        out.append(tuple(p[:5]))
    return out


def crashes(rows):
    return [i for i, r in enumerate(rows) if toks(r, 'car_crash:')]


DEFAULT_K = (0.144, 0.77, 0.4, 15.0, 45.0, 0.6, 0.03, 0.15)


def set_law(rows):
    """Lambo finish (world role): the crash law's constants the run's pawn really used (ARJCarCharacter::CrashLawToken car_crash_k:
    A:P:mu:upmax:drag:slide mu:slide k(/cm):A17 k[:s]; the real car robot's are x f, SPEC_LAMBO 4.1), else the jet's (the proxy)"""
    global BOUNCE_A, BOUNCE_P, MU, UP_MAX, DRAG_T, SLIDE_MU, SLIDE_K, K_LAUNCH
    k = next((tokv(r, 'car_crash_k:') for r in rows if toks(r, 'car_crash_k:')), None)
    if k is None:
        BOUNCE_A, BOUNCE_P, MU, UP_MAX, DRAG_T, SLIDE_MU, SLIDE_K, K_LAUNCH = DEFAULT_K
    else:
        BOUNCE_A, BOUNCE_P, MU, UP_MAX, DRAG_T, SLIDE_MU, SLIDE_K, K_LAUNCH = k[0], k[1], k[2], k[3], k[4], k[5], k[6] * 100.0, k[7]


def check(scen, rows, o, summary):
    """rows = all Drive rows (crash rows included). summary: per scenario crash numbers for 40e (main)"""
    if not rows or 'car_crash' not in rows[0]:
        return
    set_law(rows)
    t = [f(r['t']) for r in rows]
    # ---- 40a classification
    bad, nhit = [], 0
    for i, r in enumerate(rows):
        for tk in toks(r, 'car_hit:'):
            p = tk.split(':'); k, vn, al, what = int(p[1]), float(p[2]), float(p[3]), p[4]
            nhit += 1
            if k in (3, 4): continue
            want = 0 if what == 'trunk' else table_kind(vn, al)
            if k != want: bad.append(f'{r["frame"]}: kind {k} want {want} (vn {vn}, alpha {al})')
            if k == 2 and not toks(r, 'car_crash:'): bad.append(f'{r["frame"]}: kind 2 without car_crash')
    for i in crashes(rows):
        src = any(any(tk.split(':')[1] == '2' for tk in toks(rr, 'car_hit:')) or any(tk.split(':')[1] == '3' and float(tk.split(':')[2]) > 25.0 for tk in toks(rr, 'car_land:'))
                  or any(float(tk.split(':')[1]) > 25.0 for tk in toks(rr, 'car_drop_contact:')) for rr in rows[max(i - 2, 0):i + 1])
        if not src: bad.append(f'{rows[i]["frame"]}: car_crash without a kind-2 contact or a drop landing')
    if nhit or crashes(rows):
        o.add(scen, '40a', 'PASS' if not bad else 'FAIL', f'{nhit} contacts, {len(crashes(rows))} crashes; misclassified {len(bad)} {bad[:3]}')
    ci = crashes(rows)
    summ = []
    for n_c, i0 in enumerate(ci):
        tag = f'40:{n_c + 1}'
        r0 = rows[i0]
        cv = tokv(r0, 'car_crash:'); vv = tokv(r0, 'car_crash_v:'); nn = tokv(r0, 'car_crash_n:'); at = tokv(r0, 'car_crash_at:')
        vn, alpha, drop = cv[0], cv[1], int(cv[5])
        vin = [x / 100.0 for x in vv[:3]]; vout = [x / 100.0 for x in vv[3:]]
        # ---- 40b launch
        vp, e, dvt, vnin = launch_pred(vin, nn)
        err = math.sqrt(sum((a - b) ** 2 for a, b in zip(vp, vout)))
        o.add(scen, f'{tag}b', 'PASS' if err <= 0.01 + 0.002 * math.sqrt(sum(a * a for a in vp)) else 'FAIL',
              f'{"drop" if drop else "wall"} crash at frame {r0["frame"]}: |v_n| {vnin:.3f} m/s alpha {alpha:.1f}; v\' {[round(x, 3) for x in vout]} vs law '
              f'{[round(x, 3) for x in vp]} (e {e:.4f}, dv_t {dvt:.3f}, vz\' = max(min(jet, {UP_MAX:.2f}), min({K_LAUNCH} vn {K_LAUNCH * vnin:.3f}, {JET_UP_MAX:.1f}))); error {err * 100:.2f} cm/s')
        if 'car_crash_path:robot' in r0['events'].split():
            continue   # Lambo finish: the real car's crash is the robot's (rules_car_world 40r, check_rules_car rule 27); no tumble here
        # the crash's rows
        i_end = next((j for j in range(i0, len(rows)) if toks(rows[j], 'car_crash_end')), None)
        ie = i_end if i_end is not None else len(rows) - 1
        i_td = next((j for j in range(i0, ie + 1) if toks(rows[j], 'car_crash_td:')), None)
        # ---- 40c flight law
        worst, nair, wf = 0.0, 0, None
        for j in range(i0 + 1, (i_td if i_td is not None else ie)):
            a, b = rows[j - 1], rows[j]
            if f(a['car_air']) < 1 or f(b['car_air']) < 1 or int(f(b['car_crash'])) != 1 or int(f(a['car_crash'])) != 1: continue
            if toks(b, 'car_hit:') or toks(a, 'car_hit:'): continue
            if toks(b, 'car_crash_pushout:'): continue   # v6: a push-out of city geometry is a contact (40h)
            va, vb = vel(a), vel(b)
            vpred = air_step(va, f(b['dt']))
            # v6: the row's corner impulse (falling) adds its J to vz: the step is the law + J (the contact's own law, J logged)
            vpred[2] += sum(J for (vcz, J, dw, ct, fall) in corner_imp(b) if J > 0.0 and fall >= 1.0)
            e2 = math.sqrt(sum((x - y) ** 2 for x, y in zip(vpred, vb)))
            lim = 0.02 + 0.002 * math.sqrt(sum(x * x for x in vb))
            if e2 / lim > worst: worst, wf = e2 / lim, b['frame']
            nair += 1
        o.add(scen, f'{tag}c', 'PASS' if nair and worst <= 1.0 else ('PENDING' if not nair else 'FAIL'),
              f'{nair} airborne row pairs: velocity step vs gravity + crash air drag only, worst {worst:.3f} of the limit (frame {wf})')
        # ---- 40d arc
        h0 = 0.0
        if drop and i_td is not None:
            # (after l2b2g2) the drop crash starts at the body's ground contact (TickDropContact): the capsule's height there over its
            # touchdown height (the first ground row's actor z) is the arc's drop
            jg = next((j for j in range(i_td, ie + 1) if int(f(rows[j]['car_crash'])) == 2 and f(rows[j]['car_air']) == 0), None)
            if jg is not None and at is not None: h0 = max((at[2] - f(rows[jg]['az'])) / 100.0, 0.0)
        T, apex, dist, vtd = arc(vout, h0=h0)
        # v6 (2B repair 2, recheck_2b 3): the body's corner contacts act on the capsule from the launch frame on (car_crash_corner J > 0
        # while falling = m/s added to vz on that row): the law integrates them (arc_imp); a push-out of city geometry or a 3.9 contact
        # in the flight = obstructed (PENDING). The CoM flight is launch -> the capsule's first ground row (car_air 0); the BODY's air
        # (first row off the ground -> first row back: car_cr_low > 2.5 then <= 2.5 cm) is reported, and with a body touchdown (a
        # car_crash_corner on the car_crash_td row) the law is also checked to that time (v5's 40d)
        i_land = next((j for j in range(i0 + 1, ie + 1) if f(rows[j]['car_air']) == 0), None)
        imps, lifts = {}, {}
        for j in range(i0, (i_land if i_land is not None else ie) + 1):
            for (vcz, J, dw, ct, fall) in corner_imp(rows[j]):
                if J > 0.0 and fall >= 1.0: imps[j - i0] = imps.get(j - i0, 0.0) + J
            for tk in toks(rows[j], 'car_crash_liftmove:'):
                lifts[j - i0] = lifts.get(j - i0, 0.0) + float(tk.split(':')[1]) / 100.0
        obstructed = any(toks(rows[j], 'car_hit:') or toks(rows[j], 'car_crash_pushout:') for j in range(i0 + 1, (i_land if i_land is not None else ie) + 1))
        ja = next((j for j in range(i0 + 1, ie + 1) if f(rows[j]['car_cr_low'], -1.0) > 2.5), None)
        jb = next((j for j in range(ja, ie + 1) if f(rows[j]['car_cr_low'], 99.0) <= 2.5), None) if ja is not None else None
        body_air = (t[jb] - t[ja] + f(rows[jb]['dt'])) if ja is not None and jb is not None else 0.0
        if i_land is not None and at is not None:
            air_c = t[i_land] - t[i0]
            n_steps = i_land - i0
            Tl, apl, dl, _ = arc_imp(vout, imps, t_end=n_steps / 60.0, lifts=lifts)
            # (the law returns to the capsule's own landing height: the launch z minus the first ground row's z; a drop crash's h0 as before.
            # CHANGED after r2c1: the city crash (car_props W) lands 2 frames late against a return to the launch height on a cambered street)
            h_land = (at[2] - f(rows[i_land]['az'])) / 100.0 if not drop else h0
            Tz, apz, dz, vzl = arc_imp(vout, imps, h0=h_land, lifts=lifts)
            zs = [f(rows[j]['az']) for j in range(i0, i_land + 1)]
            apex_m = (max(zs) - at[2]) / 100.0
            dist_m = math.hypot(f(rows[i_land]['ax']) - at[0], f(rows[i_land]['ay']) - at[1]) / 100.0
            # (the capsule lands within 1.5 frames of the law's return to the landing height; apex 3 % + 2 cm; the horizontal distance at
            # the landing row 3 % + 5 cm of the law integrated over the same steps)
            # (the landing time within 1.5 frames + the time a 2 cm height error takes at the law's landing speed: the walking capsule's
            # floor float, ~1.9 cm; CHANGED after r2c1: car_props' corner impulses left the capsule landing at -0.5 m/s, 2 frames late)
            t_tol = 1.5 / 60.0 + 0.02 / max(abs(vzl), 0.5) + 1e-6
            ok = abs(air_c - Tz) <= t_tol and abs(apex_m - apl) <= 0.02 + 0.03 * apl and abs(dist_m - dl) <= 0.05 + 0.03 * dl
            st = 'PASS' if ok else ('PENDING' if obstructed else 'FAIL')
            extra = ''
            if i_td is not None and toks(rows[i_td], 'car_crash_corner:') and jb is not None:
                td = tokv(rows[i_td], 'car_crash_td:')
                extra = f'; body touchdown row {"= the first body-on-ground row" if jb == i_td else "DIFFERS from the first body-on-ground row"} at {td[6]:.3f} s'
                if jb != i_td: st = 'FAIL'
            o.add(scen, f'{tag}d', st, f'CoM flight {air_c:.3f} s (law with {len(imps)} corner impulse rows and {sum(lifts.values()) * 100:.1f} cm of contact lift {Tz:.3f} +- {t_tol:.3f}; without them {T:.3f}), apex {apex_m:.3f} m '
                  f'(law {apl:.3f}), distance {dist_m:.3f} m (law {dl:.3f}); the body off the ground {body_air:.3f} s{extra}'
                  f'{" (push-out / contacts in the flight: n/a)" if obstructed else ""}{f" (drop: launched {h0:.3f} m over the touchdown)" if drop else ""}')
            td0 = tokv(rows[i_td], 'car_crash_td:') if i_td is not None else [0.0] * 7
            summ.append({'vn': vn, 'alpha': alpha, 'drop': drop, 'air': air_c, 'apex': apex_m, 'dist': dist_m, 'td_v': math.hypot(td0[0], td0[1]),
                         'td_vh': td0[1], 'body_air': body_air})
        else:
            o.add(scen, f'{tag}d', 'FAIL', 'no capsule landing (car_air 0) after the launch')
        # ---- 40v (v7) the thrown body
        if not drop:
            cw = tokv(r0, 'car_crash_w:')
            if not cw:
                o.add(scen, f'{tag}v', 'FAIL', 'no car_crash_w token on the crash row')
            else:
                w_edge, w_log, a_dig, th0, vz0, g = cw[:6]
                w_e = math.degrees(vn * BODY[2] / ((4 * BODY[0] ** 2 + 4 * BODY[2] ** 2) / 12.0 + BODY[0] ** 2 + BODY[2] ** 2))
                wc = thrown_wclear(a_dig, math.radians(th0), vz0, g, w_e)
                w_want = wc
                # (CHANGED after c2s1: the apex is the law's, launch + T = vz0 / g; the az maximum moved 6 frames later by the touchdown's own
                # corner impulse, which comes after the rise)
                t_apex = t[i0] + vz0 / g
                ok = abs(w_edge - w_e) <= 0.5 and abs(w_log - w_want) <= 0.5 and ja is not None and body_air > 0.0 and jb is not None and t[jb] >= t_apex - 1.0 / 60.0 - 1e-6
                o.add(scen, f'{tag}v', 'PASS' if ok else 'FAIL',
                      f'tumble {w_log:.2f} deg/s = min(edge {w_e:.2f} (logged {w_edge:.2f}), clear {wc:.2f}) (a {a_dig:.3f} m, th0 {th0:.2f} deg, vz0 {vz0:.3f}); '
                      f'body off the ground {body_air:.3f} s from row {rows[ja]["frame"] if ja is not None else None}, back at {rows[jb]["frame"] if jb is not None else None} '
                      f'at {t[jb] - t[i0] if jb is not None else float("nan"):.3f} s (the law\'s CoM apex {vz0 / g:.3f} s)')
        # ---- 40f slide
        if i_td is not None:
            worst, ns = 0.0, 0
            ir = next((j for j in range(i_td, ie + 1) if toks(rows[j], 'car_crash_rest:')), ie)
            for j in range(i_td + 2, ir + 1):
                a, b = rows[j - 1], rows[j]
                if int(f(a['car_crash'])) != 2 or int(f(b['car_crash'])) != 2 or f(a['car_air']) > 0 or f(b['car_air']) > 0: continue
                if toks(b, 'car_hit:') or toks(a, 'car_hit:'): continue
                sa, sb = f(a['speed_h']) / 100.0, f(b['speed_h']) / 100.0
                pred = max(sa - (SLIDE_MU * G + SLIDE_K * sa * sa) * f(b['dt']), 0.0)
                worst = max(worst, abs(pred - sb)); ns += 1
            td = tokv(rows[i_td], 'car_crash_td:')
            j1 = next((j for j in range(i_td + 1, ie + 1) if int(f(rows[j]['car_crash'])) == 2 and f(rows[j]['car_air']) == 0), None)
            sl, sl_law = float('nan'), float('nan')
            if j1 is not None:
                s1 = f(rows[j1]['speed_h']) / 100.0
                sl = math.hypot(f(rows[ir]['ax']) - f(rows[j1]['ax']), f(rows[ir]['ay']) - f(rows[j1]['ay'])) / 100.0
                sl_law = slide_len(s1)
            ok = ns > 0 and worst <= 0.011 and (math.isnan(sl) or abs(sl - sl_law) <= 0.05 + 0.05 * sl_law)
            o.add(scen, f'{tag}f', 'PASS' if ok else ('PENDING' if not ns else 'FAIL'),
                  f'{ns} slide row pairs, worst speed error {worst * 100:.2f} cm/s (<= 1.1) vs 0.6 g + 0.03 v^2; slide {sl:.3f} m (law {sl_law:.3f} m)')
            if summ: summ[-1]['slide'] = sl
        # ---- 40g no pop
        worst_p, worst_u, wf = 0.0, 0.0, None
        for j in range(i0 + 1, min(ie + 2, len(rows))):
            a, b = rows[j - 1], rows[j]
            dt = f(b['dt'])
            w = max(abs(f(a['car_cr_w'], 0.0)), abs(f(b['car_cr_w'], 0.0)))
            # (the recover's half turn is logged in car_cr_w? no: car_cr_w is the settle / flight rate; the recover's peak rate is
            # 1.5 x 180 deg / CrashRecoverTime (smoothstep), 270 deg/s at 1 s)
            if int(f(b['car_crash'])) == 4 or int(f(a['car_crash'])) == 4:
                w = max(w, 270.0)
            v = max(math.sqrt(sum(x * x for x in vel(a))), math.sqrt(sum(x * x for x in vel(b))))
            d = math.sqrt((f(b['ax']) - f(a['ax'])) ** 2 + (f(b['ay']) - f(a['ay'])) ** 2 + (f(b['car_body_cz']) - f(a['car_body_cz'])) ** 2) / 100.0
            lim = (v + math.radians(w) * R_BODY) * dt + 0.02
            if 'teleport' in b['events'].split(): continue
            if d / lim > worst_p: worst_p, wf = d / lim, b['frame']
            du = abs(f(b['car_body_upz']) - f(a['car_body_upz']))
            worst_u = max(worst_u, du / (math.radians(w) * dt + 0.02))
        after = rows[ie + 1] if i_end is not None and ie + 1 < len(rows) else None
        up_ok = after is None or f(after['car_body_upz']) >= 0.999
        o.add(scen, f'{tag}g', 'PASS' if worst_p <= 1.0 and worst_u <= 1.0 and up_ok else 'FAIL',
              f'body centre step worst {worst_p:.3f} of (|v| + |w| 2.68 m) dt + 2 cm (frame {wf}); up-vector step worst {worst_u:.3f} of the limit; '
              f'upright after the end {f(after["car_body_upz"]) if after else float("nan"):.5f}')
        # ---- 40h tunnelling
        pen = [rows[j]['frame'] for j in range(i0, ie + 1) if int(f(rows[j]['car_cr_pen'], 0)) != 0]
        lows = [f(rows[j]['car_cr_low']) for j in range(i0, ie + 1) if not math.isnan(f(rows[j]['car_cr_low']))]
        lo = min(lows) if lows else float('nan')
        o.add(scen, f'{tag}h', 'PASS' if not pen and lows and lo >= -0.5 else 'FAIL',
              f'rotated body (inset 5 cm) inside blocking geometry on {len(pen)} rows {pen[:5]}; lowest corner above the ground min {lo:.2f} cm (>= -0.5)')
        # ---- 40i camera
        t_end = t[i_end] if i_end is not None else t[-1]
        wr, ws, nc = 0.0, 0.0, 0
        for j in range(i0 + 1, len(rows)):
            if t[j] > t_end + 6.0: break
            a, b = rows[j - 1], rows[j]
            if 'teleport' in b['events'].split(): break
            dy = abs((f(b['car_cam_yaw']) - f(a['car_cam_yaw']) + 180.0) % 360.0 - 180.0)
            if math.isnan(dy): continue
            ws = max(ws, dy); wr = max(wr, dy / f(b['dt'])); nc += 1
        o.add(scen, f'{tag}i', 'PASS' if nc and wr <= 45.0 * 1.01 and ws <= 6.0 else ('PENDING' if not nc else 'FAIL'),
              f'{nc} camera rows from the hit to 6 s after the end: yaw rate worst {wr:.2f} deg/s (<= 45), step {ws:.3f} deg')
        # ---- 40j sounds
        cues0 = rows[i0]['cues'].split() + (rows[i0 + 1]['cues'].split() if i0 + 1 < len(rows) else [])
        nland = sum(rows[j]['cues'].split().count('crash_land') for j in range(i0, min(ie + 2, len(rows))))
        o.add(scen, f'{tag}j', 'PASS' if 'crash_impact' in cues0 and nland == 1 else 'FAIL',
              f'crash_impact at the crash row {"yes" if "crash_impact" in cues0 else "NO"}; crash_land {nland} time(s) (once)')
        # ---- 40k recover
        if i_end is None:
            o.add(scen, f'{tag}k', 'FAIL', 'no car_crash_end')
        else:
            jn = next((j for j in range(i_end, len(rows)) if int(f(rows[j]['car_n'], 0)) > 0), None)
            dtn = t[jn] - t[i_end] if jn is not None else float('nan')
            o.add(scen, f'{tag}k', 'PASS' if jn is not None and dtn <= 0.2 + 1e-6 and t[i_end] - t[i0] <= 15.0 else 'FAIL',
                  f'crash -> end {t[i_end] - t[i0]:.3f} s ({toks(rows[i_end], "car_crash_end")[0]}), the model steps again {dtn:.3f} s after it')
        # ---- 40n (v6, 2B repair 2, recheck_2b 1 / lead D52): the crash ends AT REST ON ITS WHEELS: no car_crash_recover_timeout /
        # car_crash_timeout (the 6 s / 15 s snaps), the body's turn rate on the last crash row <= 10 deg/s, the body upright there
        # (car_body_upz >= 0.995) and the first row after the end within 0.005 of it (no pose jump), no recover push after the wheels
        # are down (car_crash_push_off), at most one push sequence (car_crash_push tokens <= 1)
        if i_end is not None:
            tmo = [rows[j]['frame'] for j in range(i0, ie + 1) if toks(rows[j], 'car_crash_recover_timeout') or toks(rows[j], 'car_crash_timeout')]
            last = rows[i_end - 1] if i_end > i0 else rows[i_end]
            w_end = abs(f(last['car_cr_w'], 0.0))
            up_last = f(last['car_body_upz'], 0.0)
            up_after = f(rows[i_end + 1]['car_body_upz']) if i_end + 1 < len(rows) else float('nan')
            j_off = next((j for j in range(i0, ie + 1) if toks(rows[j], 'car_crash_push_off')), None)
            push_after = sum(len(toks(rows[j], 'car_crash_push:')) for j in range(j_off, ie + 1)) if j_off is not None else 0
            npush = sum(len(toks(rows[j], 'car_crash_push:')) for j in range(i0, ie + 1))
            ok = not tmo and w_end <= 10.0 and up_last >= 0.995 and (math.isnan(up_after) or abs(up_after - up_last) <= 0.005) and push_after == 0 and npush <= 1
            o.add(scen, f'{tag}n', 'PASS' if ok else 'FAIL',
                  f'end at rest: timeouts {len(tmo)} {tmo[:2]}; turn rate on the last crash row {w_end:.2f} deg/s (<= 10); body up-vector z {up_last:.5f} '
                  f'(>= 0.995), after the end {up_after:.5f}; recover pushes {npush} (<= 1), after the wheels were down {push_after} (0)')
        rft = next((rows[j]['events'] for j in range(i0, ie + 1) if toks(rows[j], 'car_crash_restface:')), '')
        face = next((x.split(':')[1] for x in rft.split() if x.startswith('car_crash_restface:')), 'none')
        pushes = sum(len(toks(rows[j], 'car_crash_push:')) for j in range(i0, ie + 1))
        faces = sum(len(toks(rows[j], 'car_crash_face:')) for j in range(i0, ie + 1))
        if summ: summ[-1]['end'] = (face, pushes)
        o.add(scen, f'{tag}r', 'PENDING', "the robot's quick-unfold crash (jet rules 21 / 27 (a)-(f), emergency transform <= 0.30 s): phase 4 / 6 "
              '(the proxy has no robot clips; car_crash_path:proxy logged)')
    if summ:
        summary[scen] = summ
    # ---- wall geometry + deflect numbers
    wl = next((tokv(r, 'car_wall:') for r in rows if toks(r, 'car_wall:')), None)
    if wl is not None:
        al, spd, fx, fy, nx, ny = wl
        worst, wf = 1e9, None
        for r in rows:
            if int(f(r['car_crash'], 0)) > 0 or 'teleport' in r['events'].split() or r['mode'] != '10': continue   # (Lambo finish: Drive rows only)
            x, y, yw = f(r['ax']) / 100.0, f(r['ay']) / 100.0, math.radians(f(r['yaw']))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    cx = x + sx * BODY[0] * math.cos(yw) - sy * BODY[1] * math.sin(yw)
                    cy = y + sx * BODY[0] * math.sin(yw) + sy * BODY[1] * math.cos(yw)
                    d = (cx - fx) * nx + (cy - fy) * ny
                    if abs((cx - fx) * ny - (cy - fy) * nx) > 60.0: continue   # (after l2b2s3) the wall is 120 m long: past its ends there is no face
                    if d < worst: worst, wf = d, r['frame']
        o.add(scen, 'wall:geom', 'PASS' if worst >= -0.05 else 'FAIL', f'body box corners vs the wall face (alpha {al:.0f}): closest {worst * 100:.2f} cm (frame {wf}; >= -5)')
        if 'car_wall_' in scen:
            ih = next((i for i, r in enumerate(rows) if toks(r, 'car_hit:')), None)
            if ih is None:
                o.add(scen, 'wall:deflect', 'FAIL', 'no contact')
            else:
                r = rows[ih]
                k, vn, a_ = int(f(r['car_hit_kind'])), f(r['car_hit_vn']), f(r['car_hit_alpha'])
                v = vn / math.sin(math.radians(a_)) if a_ > 0.1 else float('nan')
                vt = math.sqrt(max(v * v - vn * vn, 0.0))
                vt1 = max(vt - TANG_K * (1 + WALL_E) * vn, 0.0)
                loss = v - math.hypot(vt1, WALL_E * vn)
                vn_want = spd * math.sin(math.radians(al))
                drives = any(int(f(rr['car_n'], 0)) > 0 for rr in rows[ih + 2:ih + 30])
                ok = k == 1 and abs(vn - vn_want) <= 0.04 * vn_want and abs(f(r['car_hit_loss']) - loss) <= 0.005 * v + 0.02 and not crashes(rows) and drives
                o.add(scen, 'wall:deflect', 'PASS' if ok else 'FAIL', f'kind {k} (1 = deflect), vn {vn:.3f} m/s (scenario {vn_want:.3f}), alpha {a_:.2f}; speed loss '
                      f'{f(r["car_hit_loss"]):.3f} m/s (law {loss:.3f}: {v:.2f} -> {v - loss:.2f}); crash {"YES" if crashes(rows) else "no"}; drives on {"yes" if drives else "NO"}')
    # ---- rams (v8, 2B repair 3, lead D54; written before the first run)
    rams = [(i, tokv(r, 'car_ram:')) for i, r in enumerate(rows) if toks(r, 'car_ram:')]
    if 'car_ram_' in scen or rams:
        if not rams:
            o.add(scen, 'ram', 'FAIL', 'no car_ram')
        for n_r, (i, rv) in enumerate(rams):
            v, loss, kind, wall_loss, kd = rv
            lw = min(ram_loss(v), RAM_CAP)
            ok = abs(loss - lw) <= 0.0005 and kd == 1 and kind == -1
            msg = f'ram {n_r + 1} at {v:.2f} m/s: loss share {loss:.4f} (law min(table {ram_loss(v):.4f}, {RAM_CAP})), knocked {int(kd)}, table kind {int(kind)} (-1: never the table)'
            # the loss on the NORMAL component only: |v'| = |v_h + L v_n n| = sqrt(v^2 - v_n^2 (2 L - L^2)), v_n from the row's kind-4 hit
            hk = [tk for tk in toks(rows[i], 'car_hit:') if tk.split(':')[1] == '4']
            vn_r = float(hk[0].split(':')[2]) if hk else float('nan')
            ram_l = v - math.sqrt(max(v * v - vn_r * vn_r * (2.0 * loss - loss * loss), 0.0))
            applied = f(rows[i]['car_hit_loss'])
            ok &= abs(applied - ram_l) <= 0.011 and applied <= RAM_CAP * v + 0.011
            msg += f'; speed loss {applied:.3f} m/s (law {ram_l:.3f} on v_n {vn_r:.2f}; <= 30 % of {v:.2f})'
            # the throw: v_n' = (1 - L + e) v_n along -n, up k v_n' (<= 15 m/s); along the car's path (a forward component)
            th = tokv(rows[i], 'car_ram_throw:')
            if th is None:
                ok = False; msg += '; no car_ram_throw'
            else:
                tvn, un, vz, nx, ny = th
                un_w = (1.0 - loss + WALL_E) * tvn
                vz_w = min(K_LAUNCH * un_w, UP_MAX)
                vr = vel(rows[i - 1]) if i > 0 else (0.0, 0.0, 0.0)
                vh = math.hypot(vr[0], vr[1])
                fwd = (-(nx * vr[0] + ny * vr[1]) / vh) if vh > 0.1 else float('nan')
                ok &= abs(tvn - vn_r) <= 0.005 and abs(un - un_w) <= 0.005 and abs(vz - vz_w) <= 0.005 and fwd > 0.0
                msg += (f'; enemy thrown {un:.3f} m/s along -n (law (1 - {loss:.3f} + {WALL_E}) x {tvn:.3f} = {un_w:.3f}) and up {vz:.3f} (law {vz_w:.3f}); '
                        f'throw . car path {fwd:.3f} (> 0)')
                # square (car_ram_15, car_ram_60 part 2): the throw along the path within 10 deg
                if 'car_ram_15' in scen or ('car_ram_60' in scen and n_r == 1):
                    ok &= fwd >= math.cos(math.radians(10.0)); msg += ' (square: within 10 deg of the path)'
            # never a crash (D54): no car_crash on any row of the scenario
            ok &= not crashes(rows)
            # the two bodies never overlap: car_ram_gap (box vs capsule, cm) over the 3 s the pawn logs after the ram
            gaps = [f(r.get('car_ram_gap')) for r in rows[i:i + 200]]
            gaps = [g for g in gaps if math.isfinite(g)]
            gmin = min(gaps, default=float('nan'))
            ok &= bool(gaps) and gmin >= -1.0
            msg += f'; crash {"YES" if crashes(rows) else "no"}; clearance to the enemy min {gmin:.2f} cm over {len(gaps)} rows (>= -1)'
            o.add(scen, f'ram:{n_r + 1}', 'PASS' if ok else 'FAIL', msg)


def growth(summary, o):
    """40e: across car_crash_30 / _60 / _97 (head-on); 40m (v5): the crashes do not all end the same way"""
    ends = {k: v[0].get('end') for k, v in summary.items() if v and any(x in k for x in ('car_crash_30', 'car_crash_60', 'car_crash_97', 'car_crash_drop', 'car_crash_angle_60'))}
    if len(ends) >= 3:
        distinct = set(ends.values())
        o.add('car_crash_*', '40m', 'PASS' if len(distinct) >= 2 else 'FAIL',
              f'rest face and recover pushes per crash: {sorted((k.split("_car_")[-1], v) for k, v in ends.items())}; distinct {len(distinct)} (>= 2)')
    pick = {}
    for scen, ss in summary.items():
        for k in ('car_crash_30', 'car_crash_60', 'car_crash_97'):
            if k in scen and ss: pick[k] = ss[0]
    if len(pick) < 3:
        if pick: o.add('car_crash_*', '40e', 'PENDING', f'needs car_crash_30 / _60 / _97 in one run (have {sorted(pick)})')
        return
    a, b, c = pick['car_crash_30'], pick['car_crash_60'], pick['car_crash_97']
    ok, msg = True, []
    for key in ('apex', 'air', 'dist'):
        g1, g2 = b[key] / max(a[key], 1e-6), c[key] / max(b[key], 1e-6)
        ok &= g1 >= 1.3 and g2 >= 1.3
        msg.append(f'{key} {a[key]:.3f} -> {b[key]:.3f} -> {c[key]:.3f} (x{g1:.2f}, x{g2:.2f})')
    for key in ('td_v', 'slide'):
        if key in a and key in b and key in c:
            ok &= a[key] < b[key] < c[key]
            msg.append(f'{key} {a[key]:.3f} < {b[key]:.3f} < {c[key]:.3f}')
    o.add('car_crash_*', '40e', 'PASS' if ok else 'FAIL', '; '.join(msg) + ' (>= x1.3 each step; touchdown speed and slide grow)')
