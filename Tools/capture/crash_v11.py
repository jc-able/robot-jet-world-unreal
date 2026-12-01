#!/usr/bin/env python3
"""check_v11 (crash round): independent per-case crash numbers from a -rjlog CSV (p47= / p47i= / p47td= tokens + plain columns).
Does not reuse rules_p47_crash.py. Per case (starts at p47i=):
  impact t, v_in (m/s), angle from head-on, post-impact velocity (first p47 row), horizontal speed after 0.5 / 1 / 2 s,
  share of the airborne horizontal path done in the first 1 s, max horizontal deceleration (m/s^2) and the part of it beyond
  pure quadratic drag (terminal 45 m/s), fall time, touchdown horizontal + vertical speed, slide after touchdown (torso, m),
  time to get-up, torso position at the touchdown relative to the hit point (along the normal / along the wall),
  trailing share (hands + feet + head behind the torso along v, by the logged bone positions), head-to-torso angle vs up while
  falling, min joint height over ground while lying, largest torso position jump per frame (pops), max joint speed - torso speed.
Usage: crash_v11.py <csv> [...] [--json out.json]"""
import csv, json, math, sys


def V(a, b, c): return (a, b, c)
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def nrm(a): return math.sqrt(dot(a, a))
def unit(a):
    n = nrm(a); return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-9 else (0.0, 0.0, 0.0)


def toks(r):
    return (r.get('events') or '').split()


def tok(r, k):
    for t in toks(r):
        if t.startswith(k): return t[len(k):]
    return None


def load(p):
    with open(p, newline='') as f:
        return list(csv.DictReader(f))


def analyse(rows, i0, i1):
    r0 = rows[i0]; t0 = float(r0['t'])
    pi = [float(x) for x in tok(r0, 'p47i=').split(';')]
    vin = pi[0:3]; n = pi[3:6]; hit = pi[11:14] if len(pi) >= 14 else None
    vin_s = nrm(vin) / 100.0
    nh = unit((n[0], n[1], 0.0))
    ang = math.degrees(math.acos(max(-1.0, min(1.0, -dot(unit(vin), unit(n)))))) if nrm(n) > 0 else float('nan')
    P = []   # (t, phase, torso, vel, joints(5), ground, limbw, unfold, chest_up, crash_phase, cam_yaw)
    td = None; getup = None; unf = None
    for k in range(i0, i1):
        r = rows[k]; t = float(r['t'])
        s = tok(r, 'p47=')
        if s:
            f = [float(x) for x in s.split(';')]
            P.append(dict(t=t - t0, ph=int(f[0]), tp=f[1:4], v=f[4:7], back=f[7:10], head=f[10:13],
                          j=[f[13 + 3 * q:16 + 3 * q] for q in range(5)], gz=f[28], lw=f[29], uf=f[30],
                          chest=float(r.get('chest_up') or 'nan')))
        if td is None and tok(r, 'p47td='): td = (t - t0, [float(x) for x in tok(r, 'p47td=').split(';')])
        if unf is None and tok(r, 'p47u='): unf = float(tok(r, 'p47u='))
        if getup is None and 'getup' in (r.get('events') or '') and t - t0 > 0.5: getup = t - t0
    if not P: return None
    out = dict(t_impact=round(t0, 3), v_in=round(vin_s, 1), angle=round(ang, 1), unfold=unf)
    v1 = P[0]['v']; out['v_post'] = round(nrm(v1) / 100, 1)
    out['v_post_normal'] = round(dot(v1, nh) / 100, 1)
    wall = unit((-nh[1], nh[0], 0.0))
    out['v_post_along'] = round(dot(v1, wall) / 100, 1)
    def vh_at(tt):
        best = min(P, key=lambda p: abs(p['t'] - tt)); return round(math.hypot(best['v'][0], best['v'][1]) / 100, 1)
    for tt in (0.5, 1.0, 2.0, 3.0):
        out[f'vh_{tt}s'] = vh_at(tt)
    air = [p for p in P if p['ph'] in (1, 2, 3)]
    # horizontal path
    path = 0.0; path1 = 0.0
    for a, b in zip(air, air[1:]):
        d = math.hypot(b['tp'][0] - a['tp'][0], b['tp'][1] - a['tp'][1]) / 100
        path += d
        if b['t'] <= 1.0: path1 += d
    out['air_hpath_m'] = round(path, 1); out['air_hpath_first1s_share'] = round(path1 / path, 2) if path > 0 else None
    # deceleration beyond quadratic drag (terminal 45 m/s: k = g / 45^2)
    kq = 9.81 / 45.0 ** 2; worst = 0.0; extra = 0.0
    for a, b in zip(air, air[1:]):
        dt = b['t'] - a['t']
        if dt <= 0: continue
        va = math.hypot(a['v'][0], a['v'][1]) / 100; vb = math.hypot(b['v'][0], b['v'][1]) / 100
        sp = nrm(a['v']) / 100
        dec = (va - vb) / dt
        quad = kq * sp * va
        if dec > worst: worst = dec
        if va > 2 and dec - quad > extra: extra = dec - quad
    out['max_hdecel'] = round(worst, 1); out['max_hdecel_beyond_quad'] = round(extra, 1)
    if td:
        out['t_touchdown'] = round(td[0], 2)
        tdv = td[1]; out['td_vh'] = round(math.hypot(tdv[3], tdv[4]) / 100, 1); out['td_vz'] = round(tdv[5] / 100, 1)
        tp = tdv[0:3]
        if hit:
            rel = sub(tp, hit)
            out['td_from_hit_normal_m'] = round(dot(rel, nh) / 100, 1); out['td_from_hit_along_m'] = round(dot(rel, wall) / 100, 1)
        # slide: torso horizontal travel from touchdown to get-up (or end)
        lie = [p for p in P if p['t'] >= td[0] and (getup is None or p['t'] <= getup)]
        if lie:
            out['slide_m'] = round(math.hypot(lie[-1]['tp'][0] - lie[0]['tp'][0], lie[-1]['tp'][1] - lie[0]['tp'][1]) / 100, 2)
            out['lie_min_joint_above_ground_cm'] = round(min(min(lie[q]['tp'][2] + j[2] for j in lie[q]['j']) - lie[q]['gz'] for q in range(len(lie))), 1)
            out['chest_up_last_lie'] = lie[-1]['chest']
    out['t_getup'] = round(getup, 2) if getup else None
    # trailing: hands, feet, head behind the torso along v (falling phase 3, |v| > 5 m/s, after the unfold)
    fall = [p for p in P if p['ph'] == 3 and nrm(p['v']) > 500]
    tr = 0; tr_all = 0; headup = []
    for p in fall:
        vu = unit(p['v'])
        ds = [dot(j, vu) for j in p['j']]
        if all(d < 0 for d in ds[:4]): tr += 1
        if all(d < 0 for d in ds): tr_all += 1
    out['fall_frames'] = len(fall)
    out['limbs_trailing_share'] = round(tr / len(fall), 2) if fall else None
    out['limbs_and_head_trailing_share'] = round(tr_all / len(fall), 2) if fall else None
    # back vs v angle (logged back from the torso bone)
    if fall:
        angs = sorted(math.degrees(math.acos(max(-1, min(1, dot(unit(p['back']), unit(p['v'])))))) for p in fall)
        out['back_v_angle_median'] = round(angs[len(angs) // 2], 1); out['back_v_angle_p90'] = round(angs[int(len(angs) * 0.9)], 1)
    # pops: torso jump per frame minus velocity*dt
    pop = 0.0; jsp = 0.0
    for a, b in zip(P, P[1:]):
        dt = b['t'] - a['t']
        if dt <= 0: continue
        exp = [a['v'][q] * dt for q in range(3)]
        d = nrm(sub(sub(b['tp'], a['tp']), exp))
        if a['ph'] >= 2 and b['ph'] >= 2 and d > pop: pop = d; out['torso_pop_at'] = round(b['t'], 3)
        if a['ph'] == 3 and b['ph'] == 3:
            for q in range(4):
                ja = [a['tp'][x] + a['j'][q][x] for x in range(3)]; jb = [b['tp'][x] + b['j'][q][x] for x in range(3)]
                jsp = max(jsp, (nrm(sub(jb, ja)) - nrm(sub(b['tp'], a['tp']))) / dt / 100)
    out['torso_pop_cm'] = round(pop, 1); out['fall_joint_speed_over_torso'] = round(jsp, 1)
    return out


def main():
    a = sys.argv[1:]; js = None
    if '--json' in a: k = a.index('--json'); js = a[k + 1]; a = a[:k] + a[k + 2:]
    res = {}
    for p in a:
        rows = load(p)
        st = [i for i, r in enumerate(rows) if tok(r, 'p47i=')]
        cs = []
        for q, i0 in enumerate(st):
            i1 = st[q + 1] if q + 1 < len(st) else len(rows)
            o = analyse(rows, i0, i1)
            if o: cs.append(o)
        res[p] = cs
        print('==', p)
        for o in cs: print('  ', json.dumps(o))
    if js:
        with open(js, 'w') as f: json.dump(res, f, indent=1)


if __name__ == '__main__':
    main()
