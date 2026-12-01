"""unfold_fall.py (fold9, Lambo finish round, Mon 2026-11-30; SPEC_LAMBO v2.4 2.11, PLAN contract 3) - A_UnfoldFall, the plain AIR
unfold: the car in the air (off a ramp or a roof) unfolds into the falling robot and the clip ends on the car robot's fall pose
(A_FallPose key 0 of the P12 retarget, SourceArt/car/p12_retarget/r8B/clips/A_FallPose.json). Derived from the hop unfold's
airborne part (unfold_hop.py): no kick, no landing, no run.

Keys at 120 fps, t = k / 120, ONE air phase. The stored (D46 bridged) centroid sits at (0, 0, AIRZ) over the root on every key
exactly (root z = centroid z - AIRZ, zero xy residual, the root never rotates: no nose-up from RIG_WORLD, the body rights itself
only through the chain). The preview path (not part of the game data) is a ballistic arc from (z0, vz0) at the carrier speed v.
  0 .. k_us        the car (A_CarPose layout, L 94), level
  k_us .. k_c      the reversed chain (L 94 -> 11) on a demand-shaped warp, unf_T long (D57 quick: the robot complete ~0.5 s in)
  legs             ride the reversed chain until the meeting INTO the robot (+ leg_post keys: every swap shows the chain's own
                   leg layout), then ONE monotone move per leg joint (hinge_slerp: the knee opens or closes once) into the fall
                   pose, reached at t_reach
  other groups     from k_b0 (that meeting + 2 + swap_wait keys: the robot alone) every group blends into the fall pose
                   (rotations on tug(x), joint offsets leading by off_lead), reached at t_reach = max(t_c, t_b0 + T_fall)
  .. n - 1         the fall pose held end_hold keys: the clip ENDS on A_FallPose key 0 (0 cm)
D46: the swap steps are bridged (car-end anchor) and the robot-end offset S (their sum) is spread over the blend into the fall
pose, so the stored track IS the robot's visible centroid at the end: the next air clip (A_FallPose / A_FallLoop) continues
without a step. Events: unfold_start, switch_t (first key with the robot alone), tuck = reach (the fall pose reached; the jet's
A_UnfoldFall has both at 0.5417 s)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import math, json, os, hashlib
import numpy as np
import master_core as mc
import fold_jump as fj
from master_core import DT, G, H

FALL_POSE_JSON = os.path.join(f'{RJ_ROOT}', 'SourceArt/car/p12_retarget/r8B/clips/A_FallPose.json')
FALL_DEFAULT = dict(hold=0.0, unf_T=0.55, swap_wait=3.0, beta=0.0, floor=0.0, boost=None, tug_ramp=0.5, move_ramp=0.3,
                    leg_post=0.0, off_lead=1.0, T_fall=0.25, end_hold=2, z0=6.0, vz0=2.0, fall_pose='', fall_key=0)


def fall_pose(E, path='', key=0):
    """A_FallPose key `key` (p12 retarget layout: [RIG_WORLD location m] + 22 local quats in `order`, loc_offsets_chain added to
    the rest offsets) as master group locals (Gt chain units, Gq w x y z); the robot's parts at rest"""
    path = path or FALL_POSE_JSON
    raw = open(path, 'rb').read(); d = json.loads(raw)
    rig = json.load(open(mc.RIG_JSON)); C = E.C
    PIV = {g: np.array(v) for g, v in rig['pivots'].items()}; PAR = rig['parent']
    Gt, Gq = E.lab_pose(11.0)[:2]
    Gt = Gt.copy(); Gq = Gq.copy()
    f = d['frames'][key]; wloc = np.array(f[0], float); LO = d.get('loc_offsets_chain') or {}
    for j, g in enumerate(d['order']):
        gi = C.gi[g]; p = PAR[g]
        Gt[gi] = PIV[g] - (PIV[p] if p else 0) + (wloc / H if p is None else 0)
        if g in LO:
            Gt[gi] = Gt[gi] + np.array(LO[g][key], float)
        Gq[gi] = np.array(f[1 + j], float)
    # no strip_spin here: a P12 wheel-group rotation is the pod rule's (not a rolling spin), and the end must be A_FallPose exactly
    meta = dict(path=path, key=int(key), sha256=hashlib.sha256(raw).hexdigest(), clip=d.get('clip'), version=d.get('version'),
                derived_from=d.get('derived_from'), its_centroid_sample_mean_cm=(d.get('centroid_sample_mean_cm') or [None])[0])
    return Gt, Gq, meta


def build_unfold_fall(E, **kw):
    P = dict(FALL_DEFAULT); P.update(kw)
    C = E.C; v = E.v; iT = E.iT
    FGt, FGq, fmeta = fall_pose(E, P.get('fall_pose') or '', int(P.get('fall_key', 0)))
    k_us = int(round(float(P['hold']) / DT)); t_us = k_us * DT
    t_c = t_us + float(P['unf_T'])
    W = fj.Warp(E, t_us, t_c, 94.0, 11.0, P['beta'], P['floor'], (11.0, 11.0), P['boost'])
    meets = [(b_, a_, L) for (a_, b_, L) in C.MEET][::-1]
    meets_k = [(a_, b_, int(round(W.t_of(Lm) / DT))) for (a_, b_, Lm) in meets]
    k43 = meets_k[-1][2]
    k_b0 = k43 + 2 + int(P['swap_wait']); t_b0 = k_b0 * DT
    t_m0 = (k43 + float(P['leg_post'])) * DT
    t_reach = max(t_c, t_b0 + float(P['T_fall']))
    k_reach = int(math.ceil(t_reach / DT - 1e-9)); t_reach = k_reach * DT
    n = k_reach + int(P['end_hold']) + 1
    clip = fj.new_clip(E, n, 'A_UnfoldFall')
    clip['stages'], clip['act'] = fj.stage_sets(n, meets_k, 32)
    fj.set_vis(E, clip)
    LEG = [b + '_' + s_ for s_ in 'LR' for b in fj.LEGS]
    Gm0, Qm0 = E.lab_pose(W(t_m0))[:2]; Qm0 = E.strip_spin(Qm0.copy())
    Pr = [a.copy() for a in E.lab_pose(11.0)[2:]]
    for k in range(n):
        t = k * DT
        L = 94.0 if k <= k_us else (W(t) if t < t_c else 11.0)
        if k >= k_reach:
            Gt, Gq = FGt.copy(), FGq.copy(); Pt, Pq, Ps = (a.copy() for a in Pr)
        else:
            Gt, Gq, Pt, Pq, Ps = E.lab_pose(L); Gq = E.strip_spin(Gq.copy())
            if t > t_b0:
                xb = (t - t_b0) / (t_reach - t_b0)
                wb = fj.tug(xb, P['tug_ramp']); wt = fj.tug(min(xb / float(P['off_lead']), 1.0), P['tug_ramp'])
                for gi in range(C.NG):
                    if gi == E.iW or C.gnames[gi] in LEG:
                        continue
                    Gq[gi] = fj.slerp(Gq[gi], FGq[gi], wb)
                    if gi != iT:
                        Gt[gi] = Gt[gi] + wt * (FGt[gi] - Gt[gi])
            if t > t_m0:
                # the legs' ONE move: the chain's own leg pose at the meeting into the robot -> the fall pose (each joint its own
                # hinge, monotone), the joint offsets with it
                wl = fj.tug((t - t_m0) / (t_reach - t_m0), P['move_ramp'])
                for g in LEG:
                    gi = C.gi[g]
                    # the knee (SHIN) on its own hinge (its angle changes once, monotone); the hip (THIGH, a ball joint) and the
                    # ankle on the geodesic slerp (their angle to the end pose falls monotonically: LEGMOVE)
                    Gq[gi] = (fj.hinge_slerp(E, g, Qm0[gi], FGq[gi], wl) if fj.bname(g) == 'SHIN' else fj.slerp(Qm0[gi], FGq[gi], wl))
                    Gt[gi] = Gm0[gi] + wl * (FGt[gi] - Gm0[gi])
        clip['Gt'][k] = Gt; clip['Gq'][k] = Gq; clip['Pt'][k] = Pt; clip['Pq'][k] = Pq; clip['Ps'][k] = Ps; clip['L'][k] = L
    for k in range(1, n):                          # quaternion sign continuity
        d_ = np.sum(clip['Gq'][k] * clip['Gq'][k - 1], -1); clip['Gq'][k][d_ < 0] *= -1
    # ---------------------------------------------------------------- the air: root and the stored (bridged) centroid
    z0, vz0 = float(P['z0']), float(P['vz0'])
    tgt = np.array([[0.0, -v * k * DT, z0 + vz0 * k * DT - 0.5 * G * (k * DT) ** 2] for k in range(n)])
    clip['root'] = tgt - np.array([0.0, 0.0, fj.AIRZ])
    cb, steps = fj.bridged_rel(E, clip, meets_k, anchor='first')
    S = np.sum(steps, axis=0) if steps else np.zeros(3)                     # chain units: robot visible = bridged + S
    ws = np.array([mc.smoothstep((k * DT - t_b0) / max(t_reach - t_b0, DT)) for k in range(n)])
    stored = cb + ws[:, None] * S[None, :]
    for k in range(n):
        fj.place_torso(E, clip, k, tgt[k], stored[k])
    # re-measure after the placement (the TORSO shift moves every part rigidly): stored world track = tgt exactly
    cb2, _ = fj.bridged_rel(E, clip, meets_k, anchor='first')
    clip['bridged'] = (cb2 + ws[:, None] * S[None, :]) * H + clip['root']
    clip['target'] = tgt; clip['meets_k'] = meets_k
    k_sw = next(k for k in range(n) if clip['stages'][k] == {43})
    clip['info'] = dict(params=P, k_us=k_us, t_us=t_us, t_c=t_c, k_b0=k_b0, t_b0=t_b0, t_m0=t_m0, k_reach=k_reach, t_reach=t_reach,
                        k_switch=k_sw, t_switch=k_sw * DT, meets_k=meets_k, fall_pose=fmeta,
                        swap_steps_cm=[(s_ * H * 100).round(2).tolist() for s_ in steps], robot_offset_cm=(S * H * 100).round(2).tolist(),
                        z0=z0, vz0=vz0, warp=dict(need_keys=W.need_keys, keys=(t_c - t_us) / DT))
    return clip


END_RAMP = 6     # keys over which the COMP closing moves fade out before the fall pose (the end stays A_FallPose key 0 exactly)


def protect_end(clip, Pt0, Pq0, ramp=END_RAMP):
    """after tidy_mid.comp_close: the part tracks from k_reach on are put back to the fall pose's own (exactly A_FallPose key 0,
    whatever its own small gaps: they belong to the P12 clip that plays next), the closing moves fading out over the `ramp` keys
    before it (no step). Pt0 / Pq0 = the part tracks before the closing"""
    kr = int(clip['info']['k_reach']); n = clip['n']
    for k in range(max(kr - ramp, 0), n):
        w = 1.0 if k >= kr else float(mc.smoothstep((k - (kr - ramp)) / float(ramp)))
        q0 = Pq0[k]; q1 = clip['Pq'][k]
        d_ = np.sum(q0 * q1, -1); q0 = np.where(d_[:, None] < 0, -q0, q0)
        q = (1 - w) * q1 + w * q0; q /= np.linalg.norm(q, axis=1, keepdims=True)
        clip['Pq'][k] = q; clip['Pt'][k] = (1 - w) * clip['Pt'][k] + w * Pt0[k]
    clip['info']['end_protect'] = dict(k_from=int(max(kr - ramp, 0)), k_exact=kr, ramp=ramp)


def build_unfold_fall_tuned(E, iters=20, target=0.95, **kw):
    """the warp tuned on the built clip's F11 ratios (as unfold_hop.build_unfold_tuned), over the warp's own range"""
    import clip_rules_car as cr
    Ls = E.effort(11.0, 11.0)[0]
    boost = np.ones(len(Ls)); best = None; hist = []
    for it in range(iters + 1):
        clip = build_unfold_fall(E, **dict(kw, boost=boost.copy()))
        i = clip['info']; k_c = int(math.ceil(i['t_c'] / DT))
        r = cr.step_series(E, clip, 1, clip['n'] - 1)
        worst = float(r[i['k_us'] + 1:k_c + 1].max()); hist.append(round(worst, 3))
        if best is None or worst < best[0]:
            best = (worst, clip)
        if worst <= target or it == iters:
            break
        for k in range(i['k_us'] + 1, k_c + 1):
            if r[k] > target:
                La, Lb = clip['L'][k - 1], clip['L'][k]
                if np.isnan(La) or np.isnan(Lb):
                    continue
                m = (Ls > min(La, Lb) - 0.25) & (Ls <= max(La, Lb) + 0.25)
                boost[m] *= min((r[k] / target) ** 0.7, 1.3)
    best[1]['info']['f11_feedback'] = dict(worst_per_iter=hist, kept=round(best[0], 3))
    best[1]['info']['params'] = dict(best[1]['info']['params'], boost='F11 feedback warp (f11_feedback)')
    return best[1]
