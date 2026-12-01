"""proxy_geom.py - the C7 proxy car's numbers (pure Python + numpy, no bpy). SPEC_LAMBO 3.10 C7 / 2.4 / 2.7.

Sizes come from the REAL car as fitted, in chain units (car chain frame: nose -Y, car left +X, up +Z), times H:
  - wheels: ~/MiamiBlueTransformer/07_chain/car/fit/car_wheels.json (hub, radius, width per wheel)
  - H = 4.891 m per chain unit (07_chain/car/configs/car.json car.H_m; NOTES_fit.md)
  - car stage bbox (ground = its min z): 07_chain/car/blockout/chain/import_report.json stages.32.chain_bbox
Proxy rules (documented choices):
  - wheels mirrored L/R: hub x = mean |x|, hub y and z = mean of the pair (Tripo noise: R radius 0.0865 vs L 0.0757);
  - radius = hub z - ground (all four tyres touch z 0 exactly; the fitted tread radii 0.076-0.087 overshoot the bbox floor
    by up to 0.009 u = 4.4 cm, which would break the +-1 cm ground rule); width = mean of the pair;
  - axles exactly +-X (the fitted axles tilt 1-6 deg: Tripo noise, not camber);
  - body = boxes inside the tracks so the wheel discs stay visible; car length = the bbox length 0.9814 u = 4.80 m."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
import json, os
import numpy as np

H = 4.891
SRC_WHEELS = f"{_RJ_HOME}/MiamiBlueTransformer/07_chain/car/fit/car_wheels.json"
CAR_BBOX = [[-0.2407, -0.4917, -0.1357], [0.2407, 0.4897, 0.1232]]      # stages.32.chain_bbox (chain units)
ZG = CAR_BBOX[0][2]                                                     # ground (lowest tyre point) in chain units
SEG = 32                                                                # wheel segments (>= 24)
MARK_SEGS = (0, 1)                                                      # painted spoke mark: segments 0-1 (tread + caps)
SLOT_SEGS = tuple(range(12, 20))                                        # fix round: cap fan tris left out (a see-through
                                                                        # slot) so the part's area centroid is off the hub
WHEEL_GROUPS = ("FWHEEL_L", "FWHEEL_R", "RWHEEL_L", "RWHEEL_R")
PART_OF_GROUP = {g: "PX_" + g for g in WHEEL_GROUPS}


def wheels():
    """{group: dict(hub (3,), radius, width)} in the car chain frame."""
    src = json.load(open(SRC_WHEELS))
    out = {}
    for ax in ("F", "R"):
        a, b = src[f"{ax}WHEEL_L"], src[f"{ax}WHEEL_R"]
        x = (abs(a["hub"][0]) + abs(b["hub"][0])) / 2.0
        y = (a["hub"][1] + b["hub"][1]) / 2.0
        z = (a["hub"][2] + b["hub"][2]) / 2.0
        w = (a["width"] + b["width"]) / 2.0
        for side, sx in (("L", 1.0), ("R", -1.0)):
            out[f"{ax}WHEEL_{side}"] = {"hub": np.array([sx * x, y, z]), "radius": z - ZG, "width": w,
                                        "fitted_radius": src[f"{ax}WHEEL_{side}"]["radius"]}
    return out


# boxes: name -> (group, min corner, max corner) in the car chain frame
Y0, Y1 = CAR_BBOX[0][1], CAR_BBOX[1][1]
BOXES = {
    "PX_CHASSIS": ("TORSO", (-0.125, Y0, ZG + 0.022), (0.125, Y1, 0.0)),        # lower body, 10.8 cm ground clearance
    "PX_CABIN": ("TORSO", (-0.100, -0.120, 0.0), (0.100, 0.220, CAR_BBOX[1][2])),  # cabin / roof (top = the car's height)
    "PX_DECK": ("TORSO", (-0.120, 0.220, 0.0), (0.120, Y1, 0.050)),             # engine cover
    "PX_HOOD": ("HOOD", (-0.125, Y0, 0.0), (0.125, -0.120, 0.025)),             # hood plate (front of the cabin)
}
HOOD_HINGE = (0.0, -0.120, 0.0)                                         # HOOD pivot: the hood's rear edge
GUNS = {"CarGun_L": (0.09, Y0 + 0.004, -0.075), "CarGun_R": (-0.09, Y0 + 0.004, -0.075)}   # front intakes (bumper, low)
GROUP_PARENT = {"TORSO": None, "HOOD": "TORSO", "FWHEEL_L": "TORSO", "FWHEEL_R": "TORSO", "RWHEEL_L": "TORSO",
                "RWHEEL_R": "TORSO"}


def box_mesh(lo, hi):
    """verts (8,3) about the box centre, quads; returns (centre, verts, faces)."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    c = (lo + hi) / 2.0
    h = (hi - lo) / 2.0
    V = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], float) * h
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return c, V, F


def wheel_mesh(radius, width, seg=SEG):
    """disc about the local origin, axle = local +X. verts: ring at -w/2 (0..seg-1), ring at +w/2 (seg..2seg-1), cap
    centres (2seg, 2seg+1). faces: seg tread quads, then seg fan tris per cap. Returns (verts, faces, mark face indices)."""
    th = 2 * np.pi * np.arange(seg) / seg
    ring = np.stack([np.zeros(seg), radius * np.sin(th), -radius * np.cos(th)], 1)   # segment 0 starts at the bottom
    A = ring + [-width / 2, 0, 0]
    B = ring + [width / 2, 0, 0]
    V = np.concatenate([A, B, [[-width / 2, 0, 0], [width / 2, 0, 0]]])
    F, mark = [], []
    for i in range(seg):
        j = (i + 1) % seg
        if i in MARK_SEGS:
            mark.append(len(F))
        F.append((i, j, seg + j, seg + i))                        # tread
    for i in range(seg):                                          # inner cap (-x), fan
        j = (i + 1) % seg
        if i in SLOT_SEGS:
            continue
        if i in MARK_SEGS:
            mark.append(len(F))
        F.append((2 * seg, j, i))
    for i in range(seg):                                          # outer cap (+x), fan
        j = (i + 1) % seg
        if i in SLOT_SEGS:
            continue
        if i in MARK_SEGS:
            mark.append(len(F))
        F.append((2 * seg + 1, seg + i, seg + j))
    return V, F, mark


def area_centroid(V, F):
    A, C = 0.0, np.zeros(3)
    for f in F:
        for k in range(1, len(f) - 1):
            a, b, c = V[f[0]], V[f[k]], V[f[k + 1]]
            ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a))
            A += ar; C += ar * (a + b + c) / 3.0
    return A, C / A


def parts():
    """[(name, group, origin (3,) car chain frame, verts local (n,3), faces, mark face idx)] sorted by name."""
    out = []
    for n, (g, lo, hi) in BOXES.items():
        c, V, F = box_mesh(lo, hi)
        out.append((n, g, c, V, F, []))
    for g, w in wheels().items():
        V, F, mark = wheel_mesh(w["radius"], w["width"])
        out.append((PART_OF_GROUP[g], g, w["hub"], V, F, mark))
    return sorted(out, key=lambda p: p[0])


def centroid():
    """area-weighted surface centroid of the whole proxy (car chain frame) = RIG_WORLD's origin."""
    A, C = 0.0, np.zeros(3)
    for n, g, o, V, F, _ in parts():
        a, c = area_centroid(V, F)
        A += a; C += a * (c + o)
    return C / A


def pivots():
    """{group: pivot AT THE CAR HOLD} in the car chain frame (TORSO = the centroid; HOOD = its hinge; wheel groups = the hub
    + PIVOT_OFF, so the group bone is not at the hub, as on the real rig)."""
    W = wheels()
    p = {"TORSO": centroid(), "HOOD": np.array(HOOD_HINGE, float)}
    for g in WHEEL_GROUPS:
        p[g] = W[g]["hub"] + np.array(PIVOT_OFF[g], float)
    return p


# ------------------------------------------------------------------ fix round (proxy_car_review.json problem 2)
# The real rig's runtime fields are never trivial: group bones rest at the ROBOT stage pivots, TORSO turns ~90 deg between
# robot and car, and the wheel group bones are not at the car hubs. The proxy now does the same, so phase 2's gate can catch
# a dropped T(hub) term, a wrong bone-space axis conversion or a wrong centroid-Y sign:
#   rest (bind) pose: every group bone at REST pivot = hold pivot + REST_OFF, identity rotation (rj_skeleton rule);
#   car hold (frame 0): group g at its hold pivot, rotated by HOLD_ROT_DEG[g] (RIG_WORLD axes, Euler XYZ) from its rest;
#   parts: object rotation identity in their group (the rj_skeleton part bones keep identity orientation at rest), their
#   mesh vertices carry R_g^-1 so the car hold is exactly the old car shape.
HOLD_ROT_DEG = {"TORSO": (90.0, 0.0, 8.0), "HOOD": (75.0, -12.0, 20.0),
                "FWHEEL_L": (30.0, -50.0, 75.0), "FWHEEL_R": (-35.0, 40.0, -70.0),
                "RWHEEL_L": (60.0, 20.0, -110.0), "RWHEEL_R": (-55.0, -25.0, 100.0)}
PIVOT_OFF = {"FWHEEL_L": (-0.030, 0.025, 0.045), "FWHEEL_R": (0.030, 0.025, 0.045),      # hold pivot - hub (chain units)
             "RWHEEL_L": (-0.035, -0.020, 0.040), "RWHEEL_R": (0.035, -0.020, 0.040)}
REST_OFF = {"TORSO": (0.0, 0.0, 0.06), "HOOD": (0.0, 0.05, 0.12),                           # rest pivot - hold pivot
            "FWHEEL_L": (0.08, 0.15, 0.20), "FWHEEL_R": (-0.08, 0.15, 0.20),
            "RWHEEL_L": (0.04, -0.10, -0.05), "RWHEEL_R": (-0.04, -0.10, -0.05)}
# A_WheelSteerTest (2.12 wheels row): the front group bones steer about the vertical through their HUB,
# angle(f) = amp sin(2 pi (f - f0) / (f1 - f0)) deg about +Z (Blender; + = toward the car's left), keyed every 0.2 film frame
STEER = {"clip": "A_WheelSteerTest", "f0": 30, "f1": 78, "amp_deg": 28.0, "groups": ["FWHEEL_L", "FWHEEL_R"]}


# fix round 2 (proxy_car_review_recheck.json minor 3): each wheel PART bone gets its own turn relative to its group bone
# (otherwise part_axle == axle_bone and an axle_bone / part_axle mix-up in phase 2 would pass every proxy check).
# PART_REL[part] = (angle deg, hint): the part's rotation relative to its group, about n = unit(axle_g x hint), where
# axle_g = the axle (car's left) in the group frame at the hold; n is perpendicular to the axle, so the turn is never a
# spin about the axle. The part mesh carries (R_group R_part_rel)^-1 so the car shape at the hold is unchanged.
PART_REL = {"PX_FWHEEL_L": (18.0, (0.0, 0.0, 1.0)), "PX_FWHEEL_R": (22.0, (0.0, 1.0, 0.0)),
            "PX_RWHEEL_L": (16.0, (1.0, 1.0, 0.0)), "PX_RWHEEL_R": (25.0, (0.0, 1.0, 1.0))}


def axis_angle_mat(n, deg):
    n = np.asarray(n, float); n = n / np.linalg.norm(n)
    K = np.array([[0, -n[2], n[1]], [n[2], 0, -n[0]], [-n[1], n[0], 0]])
    a = np.radians(deg)
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def part_rel(name, g):
    """3x3: the part's rotation relative to its group frame at the hold (identity for the body parts)."""
    if name not in PART_REL:
        return np.eye(3)
    deg, hint = PART_REL[name]
    a_g = hold_rot(g).T @ np.array([1.0, 0.0, 0.0])
    n = np.cross(a_g, np.asarray(hint, float))
    return axis_angle_mat(n, deg)


def rot_xyz(deg):
    """3x3 of a Blender Euler XYZ (= Rz @ Ry @ Rx), degrees."""
    x, y, z = np.radians(deg)
    Rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    Ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    Rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def hold_rot(g):
    return rot_xyz(HOLD_ROT_DEG[g])


def rest_pivots():
    """{group: REST pivot} in the car chain frame (= rig json "pivots" after subtracting the centroid)."""
    return {g: p + np.array(REST_OFF[g], float) for g, p in pivots().items()}


def steer_deg(f):
    f0, f1 = STEER["f0"], STEER["f1"]
    if f <= f0 or f >= f1:
        return 0.0
    return float(STEER["amp_deg"] * np.sin(2 * np.pi * (f - f0) / (f1 - f0)))


if __name__ == "__main__":
    W = wheels(); c = centroid()
    print("centroid chain", c.round(5), "c_car m", round((c[2] - ZG) * H, 4))
    for g, w in W.items():
        print(g, "hub cm", (w["hub"] * H * 100).round(2), "r cm", round(w["radius"] * H * 100, 2), "w cm", round(w["width"] * H * 100, 2),
              "fitted r cm", round(w["fitted_radius"] * H * 100, 2))
    print("length m", round((Y1 - Y0) * H, 3), "wheelbase m", round((W["RWHEEL_L"]["hub"][1] - W["FWHEEL_L"]["hub"][1]) * H, 3),
          "height m", round((CAR_BBOX[1][2] - ZG) * H, 3))
