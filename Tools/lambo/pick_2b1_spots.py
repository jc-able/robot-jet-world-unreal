#!/usr/bin/env python3
"""Lambo 2B1 (SPEC_LAMBO 4.5 car_props / car_kerbs [W]): pick the L_World spots of the car bots offline from the city's own
instance list (SourceArt/world/city/city_instances.json, UE metres; world = M local + t, local +X = a car's long axis / a lamp's
arm over the road). Every pick is the FIRST candidate (sorted by distance to the Street start) whose stated strip holds no other
instance with collision (cars, lamps, signals, trees, furniture), so the bots meet only the prop they are written for.

  pick_2b1_spots.py [--json OUT]

Picks (all distances in m; u = along the street, w = across it, + toward the road):
  sedan  : a parked car_sedan with its own lane clear 2.4..40 m behind it (|lateral| < 2.3 m): the car is placed in that lane
           behind it and drives into its tail (15 and 40 m/s).
  bus    : a parked car_bus with the lane beside it (centre 3.6 m off the bus's axis, the side with no kerb props) clear over
           -60..+40 m (|lateral| < 2.2 m): the car passes it with the camera turned to it.
  lamps  : >= 3 streetlights in a row on one kerb (spacing 35..45 m, the same line within 0.3 m) with the sidewalk strip behind
           them (w -3.2..+0.1 from the lamp line) clear from 30 m before the first to 10 m after the last: the graze.
  kerb   : the middle of two lamps of that kind of row (one kerb, 40 m apart), with the road w 0..+8 m from the kerb clear over
           u -12..+12 and the sidewalk strip w -3.5..0 clear: the 45 deg kerb crossing.
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, math, os, sys

SRC = f'{RJ_ROOT}/SourceArt/world/city/city_instances.json'
START = (7.8, -913.0)


def load():
    obs, protos = [], {}
    for e in json.load(open(SRC)):
        if e['collision'] in (None, 'None'):
            continue
        for r in e['transforms']:
            if r[11] > 3.0:       # roofs (roof props): not street level
                continue
            fx, fy = r[0], r[4]   # local X in the world (first column)
            n = math.hypot(fx, fy) or 1.0
            o = {'proto': e['proto'], 'group': e['group'], 'x': r[3], 'y': r[7], 'z': r[11], 'f': (fx / n, fy / n)}
            obs.append(o)
            protos.setdefault(e['proto'], []).append(o)
    return obs, protos


def frame(o, f):
    """(u, w) of every obstacle in the frame at o with axis f (w = left of f, the UE right-handed-in-plan convention not needed:
    w is the signed lateral distance)"""
    lx, ly = -f[1], f[0]
    return lambda p: ((p['x'] - o[0]) * f[0] + (p['y'] - o[1]) * f[1], (p['x'] - o[0]) * lx + (p['y'] - o[1]) * ly)


def clear(obs, o, f, u0, u1, w0, w1, skip=()):
    fr = frame(o, f)
    for p in obs:
        if id(p) in skip:
            continue
        u, w = fr(p)
        if u0 <= u <= u1 and w0 <= w <= w1:
            return False
    return True


TOWER = (-40.0, 40.0, -1036.0, -930.0)   # the launch tower's footprint (README: X -33..33, Y -1029..-937) + 7 m: not a street


def off_street(o, f, u0, u1, w=1.2):
    """the strip from u0 to u1 along f at o (half width w) crosses the tower footprint"""
    for k in range(0, 41):
        u = u0 + (u1 - u0) * k / 40.0
        for ww in (-w, 0.0, w):
            x, y = o[0] + f[0] * u - f[1] * ww, o[1] + f[1] * u + f[0] * ww
            if TOWER[0] <= x <= TOWER[1] and TOWER[2] <= y <= TOWER[3]:
                return True
    return False


def dist(p):
    return math.hypot(p['x'] - START[0], p['y'] - START[1])


def main(argv):
    obs, protos = load()
    out = {'source': SRC, 'start': START}
    # sedan
    for s in sorted(protos['car_sedan'], key=dist):
        if 'parked' not in s['group']:
            continue                                  # a parked one (not the film's stopped traffic)
        for sg in (1, -1):
            f = (s['f'][0] * sg, s['f'][1] * sg)     # the car drives along +f into the sedan's end
            if clear(obs, (s['x'], s['y']), f, -40.0, -2.4, -2.3, 2.3, skip={id(s)}) and not off_street((s['x'], s['y']), f, -45.0, 0.0):
                out['sedan'] = {'x': s['x'], 'y': s['y'], 'z': s['z'], 'yaw': math.degrees(math.atan2(f[1], f[0])), 'group': s['group']}
                break
        if 'sedan' in out:
            break
    # bus
    for b in sorted(protos['car_bus'], key=dist):
        if 'parked' not in b['group']:
            continue
        for sg in (1, -1):
            lat = (-b['f'][1] * 3.6 * sg, b['f'][0] * 3.6 * sg)
            c = (b['x'] + lat[0], b['y'] + lat[1])
            if clear(obs, c, b['f'], -60.0, 40.0, -2.2, 2.2, skip={id(b)}) and not off_street(c, b['f'], -60.0, 40.0):
                out['bus'] = {'x': b['x'], 'y': b['y'], 'z': b['z'], 'lane_x': c[0], 'lane_y': c[1],
                              'yaw': math.degrees(math.atan2(b['f'][1], b['f'][0])), 'side_sign': sg, 'group': b['group']}
                break
        if 'bus' in out:
            break
    # lamp rows (one kerb): the line direction is across the arm
    lamps = protos['streetlight']
    rows = []
    for L in lamps:
        d = (-L['f'][1], L['f'][0])
        fr = frame((L['x'], L['y']), d)
        line = sorted([(fr(p)[0], p) for p in lamps if abs(fr(p)[1]) < 0.3 and (p['f'][0] * L['f'][0] + p['f'][1] * L['f'][1]) > 0.99], key=lambda t: t[0])
        k = next(i for i, (u, p) in enumerate(line) if p is L)
        run = [line[k]]
        for u, p in line[k + 1:]:
            if 35.0 <= u - run[-1][0] <= 45.0:
                run.append((u, p))
            else:
                break
        if len(run) >= 3:
            rows.append((L, d, run))
    rows.sort(key=lambda t: dist(t[0]))
    for L, d, run in rows:
        # the sidewalk side is -arm: in the (d, w) frame the arm points to w = sign(arm . left(d))
        arm_w = (L['f'][0] * -d[1] + L['f'][1] * d[0])     # + if the arm is on the w+ side
        side = -1.0 if arm_w > 0 else 1.0                   # w sign of the sidewalk
        ids = {id(p) for _, p in run}
        u_last = run[-1][0]
        w0, w1 = (-3.2, 0.1) if side < 0 else (-0.1, 3.2)
        if clear(obs, (L['x'], L['y']), d, -30.0, u_last + 10.0, w0, w1, skip=ids):
            out['lamps'] = {'x': L['x'], 'y': L['y'], 'z': L['z'], 'yaw': math.degrees(math.atan2(d[1], d[0])), 'n': len(run),
                            'u_last': u_last, 'sidewalk_w_sign': side, 'arm_yaw': math.degrees(math.atan2(L['f'][1], L['f'][0]))}
            break
    for L, d, run in rows:
        arm_w = (L['f'][0] * -d[1] + L['f'][1] * d[0])
        road = 1.0 if arm_w > 0 else -1.0
        um = 0.5 * (run[0][0] + run[1][0])
        o = (L['x'] + d[0] * um, L['y'] + d[1] * um)
        # the kerb line is 0.6 m from the lamp line toward the road
        k = (o[0] + (-d[1]) * 0.6 * road, o[1] + d[0] * 0.6 * road)
        rw0, rw1 = (0.0, 8.0) if road > 0 else (-8.0, 0.0)
        sw0, sw1 = (-3.5, 0.0) if road > 0 else (0.0, 3.5)
        if clear(obs, k, d, -12.0, 12.0, rw0, rw1) and clear(obs, k, d, -12.0, 12.0, sw0, sw1):
            out['kerb'] = {'x': k[0], 'y': k[1], 'z': L['z'], 'yaw': math.degrees(math.atan2(d[1], d[0])), 'road_w_sign': road,
                           'lamp_x': L['x'], 'lamp_y': L['y']}
            break
    print(json.dumps(out, indent=1))
    if '--json' in argv:
        json.dump(out, open(argv[argv.index('--json') + 1], 'w'), indent=1)
    return 0 if all(k in out for k in ('sedan', 'bus', 'lamps', 'kerb')) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
