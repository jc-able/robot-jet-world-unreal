#!/usr/bin/env python3
"""Lambo 2A fix (SPEC_LAMBO 3.3, 4.4 'car fully on screen'): project the car's bounding box with a camera pose and give the
on-screen margins. Used by Tools/test/rules_car.py (rule 39f, every Drive row, from the logged camera position / rotation / FOV)
and on its own to choose the 3.3 chase values before a render:

  cam_frame.py design --arm 700 --pitch -8 --pivot-up 100 --aim -6 [--yaw-off 15] [--lag-back 0] [--fov 70]

Camera: UE FRotator(pitch, yaw, 0) (pitch + = up), horizontal FOV (UE keeps the X FOV), aspect 16:9 (the 1280x720 capture).
Car box (C7 proxy, Tools/blender/car/proxy_car/proxy_geom.py CAR_BBOX x H 4.891): 4.80 m long (+-2.40, taken +-2.45 with a margin
for the root-vs-bbox offset), 2.36 m wide (+-1.18), 0 .. 1.27 m above the root (= the ground under the car).
Margins are fractions of the frame (0 = on the edge, < 0 = outside): bottom = how far the lowest projected corner sits above the
bottom edge (3.3 tuned: >= 0.08)."""
import math, sys

CAR_HALF_L, CAR_HALF_W, CAR_H = 2.45, 1.18, 1.27     # m
C_CAR = 0.5566                                        # m, A_CarPose centroid height (proxy)
ASPECT = 16.0 / 9.0


def axes(pitch, yaw, roll):
    """UE FRotationMatrix axes (X forward, Y right, Z up) of FRotator(pitch, yaw, roll), degrees"""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    X = (cp * cy, cp * sy, sp)
    Y = (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp)
    Z = (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp)
    return X, Y, Z


def corners(root, yaw_deg, pitch=0.0, roll=0.0):
    X, Y, Z = axes(pitch, yaw_deg, roll)
    out = []
    for x in (-CAR_HALF_L, CAR_HALF_L):
        for y in (-CAR_HALF_W, CAR_HALF_W):
            for z in (0.0, CAR_H):
                out.append(tuple(root[i] + x * X[i] + y * Y[i] + z * Z[i] for i in range(3)))
    return out


def margins(root, car_yaw, cam, cam_pitch, cam_yaw, hfov, pitch=0.0, roll=0.0):
    """root / cam in metres (world, UE axes); car pitch / roll = the ground plane (UE degrees); returns dict(bottom, top, left,
    right, behind) margins as frame fractions"""
    cp, sp = math.cos(math.radians(cam_pitch)), math.sin(math.radians(cam_pitch))
    cy, sy = math.cos(math.radians(cam_yaw)), math.sin(math.radians(cam_yaw))
    fw = (cp * cy, cp * sy, sp); rt = (-sy, cy, 0.0); up = (-sp * cy, -sp * sy, cp)
    th = math.tan(math.radians(hfov) / 2.0)
    xs, ys, behind = [], [], 0
    for p in corners(root, car_yaw, pitch if math.isfinite(pitch) else 0.0, roll if math.isfinite(roll) else 0.0):
        d = (p[0] - cam[0], p[1] - cam[1], p[2] - cam[2])
        xc = sum(a * b for a, b in zip(d, fw)); yc = sum(a * b for a, b in zip(d, rt)); zc = sum(a * b for a, b in zip(d, up))
        if xc <= 0.05:
            behind += 1; continue
        xs.append(yc / (xc * th)); ys.append(zc / (xc * th) * ASPECT)
    if behind:
        return {'bottom': -1.0, 'top': -1.0, 'left': -1.0, 'right': -1.0, 'behind': behind}
    return {'bottom': (min(ys) + 1.0) / 2.0, 'top': (1.0 - max(ys)) / 2.0, 'left': (min(xs) + 1.0) / 2.0,
            'right': (1.0 - max(xs)) / 2.0, 'behind': 0}


def rig(arm_cm, pitch, pivot_up_cm, yaw_off=0.0, lag_back_cm=0.0, fov=70.0, aim=0.0):
    """the 2A fix rig at rest: pivot = root + c_car + pivot_up; camera = pivot - dir x arm (dir = the arm rotation), the lag
    offset only ever pushes the camera BACK (lag_back_cm along -dir)"""
    root = (0.0, 0.0, 0.0)
    piv = (0.0, 0.0, C_CAR + pivot_up_cm / 100.0)
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    cy, sy = math.cos(math.radians(yaw_off)), math.sin(math.radians(yaw_off))
    d = (cp * cy, cp * sy, sp)
    L = (arm_cm + lag_back_cm) / 100.0
    cam = tuple(piv[i] - d[i] * L for i in range(3))
    return margins(root, 0.0, cam, pitch + aim, yaw_off, fov)   # aim: the camera's own pitch offset below the arm


if __name__ == '__main__':
    a = sys.argv[1:]
    def opt(k, d):
        return float(a[a.index(k) + 1]) if k in a else d
    if a and a[0] == 'design':
        m = rig(opt('--arm', 650), opt('--pitch', -8), opt('--pivot-up', 100), opt('--yaw-off', 0), opt('--lag-back', 0), opt('--fov', 70), opt('--aim', 0))
        print(' '.join(f'{k} {v:.3f}' if isinstance(v, float) else f'{k} {v}' for k, v in m.items()))
