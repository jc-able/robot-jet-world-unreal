"""car_master.py (lambo_p10, redone for JC P61 / lead decision 18 = D53) - the car GAME master + JC's landing preview, one command:

    /opt/homebrew/bin/python3 car_master.py <chain_dir> [--out DIR] [--no-render] [--renders fold,landing,unfold,unfoldL,sheet] [--tag T]
                                            [--fold k=v,...] [--unfold k=v,...] [--f11 2.0] [--rules-only | --render-only]
                                            [--tidy SPEC] [--close N] [--fall k=v,...|default]

fix11 (D53 / D55 / D56): --out keeps runs on different chains apart (default .../SourceArt/car/master/<tag>, tag = the chain dir's
name); the cached chain dump is re-extracted whenever the chain's lab blend differs from the one it was dumped from
(work/chain_src.json: path, size, mtime), so one --out can never mix two chains. Works on 4- or 5-stage chains (mid2 dropped).

<chain_dir> = a chain round (07_chain/car/fix4, fix5, ...) holding plan_final/TransformerChain_car_lab_p3.blend (+ plan_timing.json).
Deterministic (fixed parameters, fixed-seed sparks). Writes into --out (default SourceArt/car/master/<chain dir name>/):
 work/chain.npz            the chain dump (extract_chain.py, Blender -b under the RAM gate; re-extracted when the blend is newer)
 clips/<clip>.npz/.json    A_FoldDrive_L/_R, A_CarPose, A_UnfoldRun_R/_L (numpy pose tracks + jet-schema sidecars)
 clips/<clip>_rules.json   clip_rules_car.py on each clip (a failing rule = exit 1, every file still written)
 car_master_p10.blend      the GAME master (RIG_WORLD + RIG_<group>, Stage_<id>, constant fade keys, one marker per clip)
 car_preview_p10.blend     the PREVIEW (run -> fold jump -> fall -> landing with sparks -> roll on -> unfold -> run), wheels spin
 review/*.mp4              EEVEE 960x540 renders, motion blur on (fold / landing / unfold: the 3/4 chase at real speed, chase + side
                           at quarter speed; the chase follows the body's height) + review/sheet_fold_chase_side_every8.jpg
 D57 (lead decision 22): the fold is complete ~0.65 s after take-off, the complete car falls the rest (~0.65 s) and lands with
 sparks; the unfold mirrors it; F11 = 2.0 x the jet's steps (--f11 to override)
 Round 7 (recheck7): the swaps CROSS-FADE (timeline / master `fade` ramps over each 5-key overlap, sidecar `stage_fade`), the
 chase camera holds its height over the falls (work/cam_track.json `fall`), glowing sparks, body clusters hung on a tucked limb
 ride with it (fold_jump.ORPHANS)
 Round 8 (recheck7_b): the swap fade is a HAND-OVER (car_master.fade_weights: the incoming stage fades in under a still opaque
 outgoing one, both opaque on exactly one key, then the outgoing fades out; opacities add up to >= 1, no see-through ghost
 frames; P10_SWAP_FADE=cross = round 7), the fall camera aims down toward the landing height (P10_FALL_AIM, the shadow shows
 early), review/sheet_fold_mid_chase_side_every4.jpg (the fold's swaps, every 4th key); fold options arm_join=meet<i>,
 arm_end=meet<i> (tested, not used: see docs/status/lambo_p10.md round 8)
 Round 8b: --tidy SPEC (env P10_TIDY, tidy_mid.tidy) moves named part clusters while their stage shows ALONE (zero on every
 swap-overlap key: mid1's shoulder wheels in, mid3's door blade folded up along the side, the robot's forearms in during the tug)
 and --close N (env P10_CLOSE, tidy_mid.comp_close) slides every detached cluster back to <= 1.2 cm over its key gap (COMP);
 fold option fa_roll (tested, not used)
 fold9 (Lambo finish round, contract 3): --fall k=v,... (or --fall default) adds A_UnfoldFall, the plain AIR unfold (unfold_fall.py,
 SPEC 2.11): the car in the air unfolds and the clip ends on the car robot's A_FallPose key 0; it joins the game master (marker,
 sidecar, rules kind 'unfoldfall') and the preview (CARFALL -> UNFOLD_FALL -> FALLHOLD; renders 'unfoldfall': chase + side)
 p10_result.json           every number of the run
Parameters: fold_jump.FOLD_DEFAULT / unfold_hop.UNFOLD_DEFAULT (overridable with --fold k=v,... and --unfold k=v,...). The folds and
the unfolds are built with a feedback warp (build_fold_tuned / build_unfold_tuned: the F11 ratios fed back into the chain warp).
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, os, json, time, subprocess, shutil, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import fold_jump as fj, tidy_mid as tm
import unfold_hop as uh
import unfold_fall as uf
import master_core as mc
import clip_rules_car as cr
from master_core import DT, G, H

BL = '/Applications/Blender.app/Contents/MacOS/Blender'
MEMGATE = ['/bin/bash', f'{RJ_ROOT}/Tools/memgate_opt.sh', 'run', '--need']
RJW = f'{RJ_ROOT}'
JET_JSON = os.path.join(RJW, 'SourceArt/car/master/jet_fold_steps.json')
FFMPEG = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
CAM_FALL_LEASH = 1.6       # round 7: the chase camera's height leash (m) while the complete car (fold) / robot (unfold) falls
CAM_AFTER_OMEGA = 4.0      # round 7: the spring that settles the camera after touchdown (rad/s; 9 elsewhere)


def _jdef(o):
    """json fallback: numpy arrays / scalars (the tuned builders keep their warp boost array in params)"""
    if isinstance(o, np.ndarray):
        return o.round(4).tolist() if o.dtype.kind == 'f' else o.tolist()
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return float(o)


def blender(args, need, log):
    with open(log, 'w') as fh:
        r = subprocess.run(MEMGATE + [str(need), '--', BL, '-b', '--factory-startup'] + args, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise SystemExit(f'blender failed ({r.returncode}), see {log}')


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def kv(s):
    out = {}
    for it in (s or '').split(','):
        if '=' in it:
            k, v = it.split('=')
            try:
                out[k] = float(v)
            except ValueError:          # fix6B round 6: string options (leg_end=premeet, chain_legs=LR)
                out[k] = v
    return out


# ------------------------------------------------------------------------------------------------ sidecars (jet schema)
def stage_intervals(E, clip):
    out = {}; n = clip['n']
    for s in E.C.stages:
        on = np.array([s in clip['stages'][k] for k in range(n)])
        iv = []; k = 0
        while k < n:
            if on[k]:
                k0 = k
                while k < n and on[k]:
                    k += 1
                iv.append([round(max(k0 - 0.5, 0) * DT, 5), round(min(k - 0.5, n - 1) * DT, 5)])
            else:
                k += 1
        if iv:
            out[str(s)] = iv
    return out


def centroid_track(clip, cb):
    rel = cb - clip['root']
    return [[round(k * DT, 5), round(float(rel[k, 0]) * 100, 2), round(float(-rel[k, 1]) * 100, 2), round(float(rel[k, 2]) * 100, 2)]
            for k in range(0, clip['n'], 5)] + ([[round((clip['n'] - 1) * DT, 5), round(float(rel[-1, 0]) * 100, 2),
                                                  round(float(-rel[-1, 1]) * 100, 2), round(float(rel[-1, 2]) * 100, 2)]]
                                                if (clip['n'] - 1) % 5 else [])


def end_body(E, clip):
    """car pitch / roll from the four tyre bottoms of the last key (degrees, + pitch = nose up)"""
    C = E.C; k = clip['n'] - 1
    pts = {}
    for w in fj.WHEELS:
        ids = [j for j in np.where(clip['vis'][k])[0] if C.gnames[C.pg[j]] == w]
        if not ids:
            return None
        R, p, Rw, pw = E.world(clip['Gt'][k], clip['Gq'][k], clip['Pt'][k], clip['Pq'][k], clip['Ps'][k], ids)
        V = np.concatenate(mc.verts_of(C, Rw, pw, ids)); pts[w] = V[np.argmin(V[:, 2])] * H
    fz = (pts['FWHEEL_L'][2] + pts['FWHEEL_R'][2]) / 2; rz = (pts['RWHEEL_L'][2] + pts['RWHEEL_R'][2]) / 2
    fy = (pts['FWHEEL_L'][1] + pts['FWHEEL_R'][1]) / 2; ry = (pts['RWHEEL_L'][1] + pts['RWHEEL_R'][1]) / 2
    lz = (pts['FWHEEL_L'][2] + pts['RWHEEL_L'][2]) / 2; rz2 = (pts['FWHEEL_R'][2] + pts['RWHEEL_R'][2]) / 2
    lx = (pts['FWHEEL_L'][0] + pts['RWHEEL_L'][0]) / 2; rx = (pts['FWHEEL_R'][0] + pts['RWHEEL_R'][0]) / 2
    pitch = math.degrees(math.atan2(fz - rz, abs(ry - fy)))
    roll = math.degrees(math.atan2(lz - rz2, abs(lx - rx)))
    return dict(pitch_deg=round(pitch, 3), roll_deg=round(roll, 3), yaw_deg=0.0,
                convention='UE FRotator of the actor (forward +X, + pitch = nose up), from the four tyre bottoms')


def fold_sidecar(E, clip, R):
    i = clip['info']; n = clip['n']; side = i['side']; o = 'R' if side == 'L' else 'L'
    cb = clip['bridged']
    t_to = round(i['t_to'], 5); dur = round((n - 1) * DT, 5)
    ev = [dict(t=round(i['k_td'] * DT, 5), name='footstep', side=side),
          dict(t=t_to, name='pushoff', side=side), dict(t=t_to, name='takeoff'),
          dict(t=t_to, name='tuck'),
          dict(t=round(R['TUCK']['k_tuck'] * DT if 'k_tuck' in R.get('TUCK', {}) else i['t_tuck_end'], 5), name='tuck_done'),
          dict(t=round(i['limb_windows']['leg']['move0'], 5), name='legs_unfold'), dict(t=round(i['limb_windows']['arm']['move0'], 5), name='arms_unfold'),
          dict(t=round(i['t_fs'], 5), name='fold_start'), dict(t=dur, name='lock'), dict(t=dur, name='switch_t')]
    # an A_Run footstep of the other foot inside the lead-in
    ka0 = i['ka0']; ff = E.ff[o][0]
    kk = (ff - ka0) % E.nrun
    if kk < i['k_td']:
        ev.insert(0, dict(t=round(kk * DT, 5), name='footstep', side=o))
    rel_to = cb[i['k_to']] - clip['root'][i['k_to']]
    sc = dict(clip=clip['name'], char='car', fps=120, duration=dur, keys=n, carrier_speed=round(E.v, 4), loop=False,
              push_foot=side, takeoff_time=t_to, switch_t=dur,
              phases=[dict(t0=0.0, t1=t_to, kind='ground'), dict(t0=t_to, t1=dur, kind='air')],
              boundaries=[dict(t=t_to, kind='takeoff', centroid_above_root_cm=[round(float(rel_to[2]) * 100, 2), round(fj.AIRZ * 100, 2)])],
              end_body=end_body(E, clip), stages=stage_intervals(E, clip), stage_fade=stage_fade_sidecar(E, clip),
              events=sorted(ev, key=lambda e: e['t']), morph={},
              centroid=centroid_track(clip, cb),
              centroid_space='cm relative to root, UE component space (Blender x, -y, z); D46 bridged visible-surface centroid, anchored at the car end',
              foot_flat={side: [[round(i['k_td'] * DT, 5), t_to]], o: []}, ground_cm=0.0,
              takeoff_vz_cms=round(i['push']['vz_to'] * 100, 2), air=dict(
                  airtime_s=round(i['T_air'], 4), apex_above_takeoff_m=round(i['apex'] - i['push']['z_to'], 3),
                  drop_apex_to_landing_m=round(i['drop'], 3), landing_vz_ms=round(i['vz_land'], 3),
                  touchdown_t=round(i['t_land'], 5), switch_margin_s=round(i['margin_s'], 4), car_centroid_on_wheels_cm=round(i['c_land'] * 100, 2),
                  camera=dict(fall_t0=dur, fall_t1=round(i['t_land'], 5), height='hold', leash_m=CAM_FALL_LEASH, after_omega=CAM_AFTER_OMEGA,
                              note='round 7 (recheck7: the 10 ft fall barely read in the chase): from switch_t to touchdown_t the '
                                   'chase camera HOLDS its height (it follows the car down only once the car is leash_m below '
                                   'it) while its look target stays on the body, so the car drops through the frame and the '
                                   'ground rises; after touchdown a softer spring (after_omega rad/s) settles it back'),
                  fold_end_after_takeoff_s=round(dur - i['t_to'], 4), car_fall_s=round(i['t_land'] - dur, 4),
                  note='D57: after take-off the actor flies ballistic (g, horizontal speed constant); the fold (tug + chain) is '
                       'complete at switch_t, fold_end_after_takeoff_s after take-off (around the apex); the clip ends there and the '
                       'complete car (A_CarPose, level) falls the rest of the airtime (car_fall_s) in the Drive state and lands at '
                       'touchdown_t (vz = landing_vz_ms) with the landing sparks'),
              swap_steps_cm=i['swap_steps_cm'], fixes=[], derived_from=None,
              notes=("JC P61 (D53): take-off at the push foot's toe-off; the game must give the car's FoldTakeoff the vertical speed "
                     "takeoff_vz_cms (the jet's TakeoffVzLevel is 452); root keyed identity in the FBX; air phase root z = centroid - "
                     f"{round(fj.AIRZ * 100, 1)} cm (AIRZ_CM = 50 x H)."),
              rules=R.get('summary'))
    return sc


def unfold_sidecar(E, clip, R):
    """A_UnfoldRun_<strike> (lambo_p10_cont: the hop unfold, unfold_hop.py)"""
    i = clip['info']; n = clip['n']; dur = round((n - 1) * DT, 5); strike = i['strike']; o = 'L' if strike == 'R' else 'R'
    cb = clip['bridged']
    sw = next(k for k in range(n) if clip['stages'][k] == {43})
    r5 = lambda x: round(float(x), 5)
    ev = [dict(t=r5(i['t_us']), name='unfold_start'), dict(t=r5(i['k_sq'] * DT), name='kick'),
          dict(t=r5(i['t_lo']), name='liftoff'), dict(t=r5(sw * DT), name='switch_t'),
          dict(t=r5(i['t_td']), name='foot_strike', side=strike), dict(t=r5(i['t_td']), name='footstep', side=strike),
          dict(t=r5(i['k_td2'] * DT), name='footstep', side=o), dict(t=r5(i['t_to']), name='run_ok')]
    ff = {strike: [[r5(i['t_td']), r5(i['k_to1'] * DT)]], o: [[r5(i['k_td2'] * DT), r5(i['t_to'])]]}
    return dict(clip=clip['name'], char='car', fps=120, duration=dur, keys=n, carrier_speed=round(E.v, 4), loop=False, push_foot=None,
                takeoff_time=-1, switch_t=r5(sw * DT), phases=[dict(t0=0.0, t1=dur, kind='ground')], boundaries=[],
                hop=dict(liftoff_t=r5(i['t_lo']), touchdown_t=r5(i['t_td']), liftoff_vz_cms=round(i['v_lo'] * 100, 2),
                         apex_cm=round(i['apex'] * 100, 1), touchdown_vz_cms=round(i['vz_land'] * 100, 2),
                         kick_pitch_deg=round(i['theta_max_deg'], 2),
                         note='the root stays on the road (ground phase, MOVE_Walking as UnfoldOnGround); the centroid track carries '
                              'the hop: the car kicks up off its rear tyres at liftoff_t, unfolds in a ballistic flight and the robot '
                              'strikes running at touchdown_t (phase-4 seam: capsule / camera over the hop)'),
                end_body=dict(pitch_deg=0.0, roll_deg=0.0, yaw_deg=0.0), stages=stage_intervals(E, clip),
                stage_fade=stage_fade_sidecar(E, clip), events=sorted(ev, key=lambda e: e['t']), morph={}, centroid=centroid_track(clip, cb),
                centroid_space='cm relative to root, UE component space (Blender x, -y, z); D46 bridged visible-surface centroid, anchored at the car end (the swap steps spread over the landing stance, so it ends on A_Run\'s own)',
                foot_flat=ff, ground_cm=0.0, anchor='run_end: the last key = A_Run key %d (one A_Run cycle after the junction)' % i['k_j_run'],
                swap_steps_cm=i['swap_steps_cm'], rules=R.get('summary'))


def carpose_sidecar(E, clip, R):
    n = clip['n']; cb = clip['bridged']
    return dict(clip='A_CarPose', char='car', fps=120, duration=round((n - 1) * DT, 5), keys=n, carrier_speed=round(E.v, 4), loop=True,
                push_foot=None, takeoff_time=-1, switch_t=-1, phases=[dict(t0=0.0, t1=round((n - 1) * DT, 5), kind='ground')],
                boundaries=[], end_body=end_body(E, clip), stages={'32': [[0.0, round((n - 1) * DT, 5)]]}, events=[], morph={},
                centroid=centroid_track(clip, cb), centroid_space='cm relative to root, UE component space (Blender x, -y, z)',
                foot_flat={'L': [], 'R': []}, ground_cm=0.0, rules=R.get('summary'))


def unfoldfall_sidecar(E, clip, R):
    """fold9 (SPEC_LAMBO 2.11, contract 3): A_UnfoldFall, the plain air unfold (unfold_fall.py)"""
    i = clip['info']; n = clip['n']; dur = round((n - 1) * DT, 5); r5 = lambda x: round(float(x), 5)
    cb = clip['bridged']; c_car = E.car['c_car']
    ev = [dict(t=r5(i['t_us']), name='unfold_start'), dict(t=r5(i['t_switch']), name='switch_t'),
          dict(t=r5(i['t_reach']), name='tuck'), dict(t=r5(i['t_reach']), name='reach')]
    fp = i['fall_pose']
    return dict(clip=clip['name'], char='car', fps=120, duration=dur, keys=n, carrier_speed=round(E.v, 4), loop=False, push_foot=None,
                takeoff_time=None, switch_t=r5(i['t_switch']), phases=[dict(t0=0.0, t1=dur, kind='air')],
                boundaries=[dict(t=0.0, kind='takeoff', centroid_above_root_cm=[round(c_car * 100, 2), round(fj.AIRZ * 100, 2)])],
                end_body=dict(pitch_deg=0.0, roll_deg=0.0, yaw_deg=0.0,
                              convention='UE FRotator of the actor (forward +X, + pitch = nose up): the root never rotates; the body '
                                         'rights itself through the chain'),
                stages=stage_intervals(E, clip), stage_fade=stage_fade_sidecar(E, clip), events=sorted(ev, key=lambda e: e['t']),
                morph={}, centroid=centroid_track(clip, cb),
                centroid_space='cm relative to root, UE component space (Blender x, -y, z); the stored D46 track: bridged at the swaps '
                               '(car-end anchor), the robot-end offset spread over the blend into the fall pose, so it is the robot\'s '
                               'visible-surface centroid at the end; held at (0, 0, AIRZ_CM) on every key',
                foot_flat={'L': [], 'R': []}, ground_cm=None,
                end_pose=dict(clip=fp.get('clip'), key=fp.get('key'), source=fp.get('path'), sha256=fp.get('sha256'),
                              version=fp.get('version'), match_cm=R.get('F2', {}).get('last_vs_fallpose_cm'),
                              note='the last key IS this pose (group locals); rebuild A_UnfoldFall (car_master --fall) whenever the '
                                   'P12 retarget changes A_FallPose'),
                swap_steps_cm=i['swap_steps_cm'], robot_offset_cm=i['robot_offset_cm'],
                notes=('fold9: the car in the air (off a ramp or a roof) unfolds and the clip ends on A_FallPose key 0; one air phase, '
                       f'root z = centroid - {round(fj.AIRZ * 100, 2)} cm (AIRZ_CM = 50 x H), the relative centroid held exactly; the '
                       'boundary at t 0 hands over from A_CarPose (a ground clip, centroid c_car over the root). Events: tuck = reach '
                       '= the fall pose reached (the jet\'s A_UnfoldFall has both at 0.5417 s)'),
                rules=R.get('summary'))


SIDECAR = dict(fold=fold_sidecar, unfold=unfold_sidecar, carpose=carpose_sidecar, unfoldfall=unfoldfall_sidecar)


def fall_preview_pieces(E, UF, t_car=0.3, t_hold=0.35):
    """fold9 preview only: CARFALL = the complete car flying level on UF's own arc for t_car s before it (A_CarPose layout, its
    ground root convention: root = centroid - c_car), FALLHOLD = UF's last key (the fall pose) on the same arc for t_hold s"""
    i = UF['info']; g = lambda t: i['z0'] + i['vz0'] * t - 0.5 * G * t * t
    nc = int(round(t_car / DT)); CF = fj.build_carpose(E, nc)
    for k in range(nc):
        t = (k - nc) * DT
        CF['root'][k] = [0.0, -E.v * t, g(t) - E.car['c_car']]
    nh = int(round(t_hold / DT)); FH = fj.new_clip(E, nh, 'FALLHOLD'); last = UF['n'] - 1
    for a in ('Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis'):
        FH[a][:] = UF[a][last]
    FH['L'][:] = UF['L'][last]; FH['stages'] = [set(UF['stages'][last]) for _ in range(nh)]
    t_end = last * DT
    for k in range(nh):
        t = t_end + (k + 1) * DT
        FH['root'][k] = [0.0, -E.v * t, g(t) - fj.AIRZ]
    return CF, FH


def save_clip(out, E, clip, side, R):
    d = os.path.join(out, 'clips')
    np.savez_compressed(os.path.join(d, clip['name'] + '.npz'), root=clip['root'], Gt=clip['Gt'], Gq=clip['Gq'],
                        Pt=clip['Pt'].astype(np.float32), Pq=clip['Pq'].astype(np.float32), Ps=clip['Ps'].astype(np.float32),
                        vis=clip['vis'], L=clip['L'], bridged=clip['bridged'],
                        meta=json.dumps(dict(name=clip['name'], info=clip['info'], meets_k=clip['meets_k']), default=_jdef))
    json.dump(side, open(os.path.join(d, clip['name'] + '.json'), 'w'), indent=1, default=_jdef)
    json.dump(R, open(os.path.join(d, clip['name'] + '_rules.json'), 'w'), indent=1, default=_jdef)


# ------------------------------------------------------------------------------------------------ swap cross-fade
SWAP_FADE = os.environ.get('P10_SWAP_FADE', 'handover')     # round 8: 'handover' (asymmetric, opacities add up to >= 1) | 'cross' (round 7)


def fade_weights(m, mode=None):
    """per-key opacities (out_i, inc_i), i = 0 .. m-1, over an m-key swap overlap.
    round 8 (recheck7_b major 2, 'ghost frames'): 'handover' = the incoming stage fades IN while the outgoing one stays fully
    opaque, both are fully opaque on exactly ONE key (the middle key c = (m - 1) // 2: the one solid overlap frame), then the
    outgoing one fades OUT under the opaque incoming one; out + inc >= 1 on every key, so the road never shows through the model.
    m 5: inc 1/3, 2/3, 1, 1, 1; out 1, 1, 1, 2/3, 1/3. 'cross' = round 7's symmetric linear cross-fade (both 1/2 at the middle)."""
    mode = mode or SWAP_FADE
    if mode == 'cross':
        u = [(i + 1) / (m + 1) for i in range(m)]
        return [1.0 - x for x in u], u
    c = (m - 1) // 2
    inc = [min(1.0, (i + 1) / (c + 1)) for i in range(m)]
    out = [min(1.0, (m - i) / (m - c)) for i in range(m)]
    return out, inc


def swap_fades(stage_of, vis):
    """round 7 (recheck7 major 2, 'every swap snaps visibly'): an opacity fade over each swap overlap instead of both stages
    fully shown together; round 8: the hand-over form (fade_weights). vis (n, NP) bool, stage_of (NP,) -> (fade (n, NP) float32
    in [0, 1], windows). An overlap window = a run of keys showing two stages; the outgoing stage is the one shown before it, the
    incoming one the one shown after it. The materials' FADE_MIX (Transparent / Principled on the object's `fade`, dithered
    render method) draw it; in UE a masked material with a DitherTemporalAA opacity mask on the same per-stage parameter
    (sidecar `stage_fade`)."""
    n = len(vis); fade = vis.astype(np.float32).copy(); wins = []
    stg = np.unique(stage_of)
    shown = np.array([[bool(vis[k, stage_of == s].any()) for s in stg] for k in range(n)])
    k = 0
    while k < n:
        if shown[k].sum() >= 2:
            k0 = k
            while k < n and shown[k].sum() >= 2:
                k += 1
            k1 = k - 1; m = k1 - k0 + 1
            both = shown[k0:k1 + 1].all(0)
            before = shown[k0 - 1] if k0 > 0 else np.zeros(len(stg), bool)
            after = shown[k1 + 1] if k1 + 1 < n else np.zeros(len(stg), bool)
            outs = [stg[i] for i in range(len(stg)) if both[i] and before[i] and not after[i]]
            ins = [stg[i] for i in range(len(stg)) if both[i] and after[i] and not before[i]]
            if len(outs) == 1 and len(ins) == 1:
                wo, wi = fade_weights(m)
                for i in range(m):
                    fade[k0 + i, stage_of == outs[0]] *= wo[i]
                    fade[k0 + i, stage_of == ins[0]] *= wi[i]
                solid = [k0 + i for i in range(m) if wo[i] >= 1.0 and wi[i] >= 1.0]
                wins.append(dict(k0=int(k0), k1=int(k1), out=int(outs[0]), inc=int(ins[0]), solid=[int(x) for x in solid],
                                 min_sum=round(float(min(a + b for a, b in zip(wo, wi))), 4), mode=SWAP_FADE))
        else:
            k += 1
    return fade, wins


def stage_fade_sidecar(E, clip):
    """per stage: [[t0, opacity0, t1, opacity1], ...] linear opacity ramps over the swap overlaps (outside them 1 while shown).
    round 8 hand-over: incoming [t(k0 - 1), 0 -> t(solid key), 1], outgoing [t(solid key), 1 -> t(k1 + 1), 0]"""
    _, wins = swap_fades(E.C.stage, clip['vis'])
    out = {}
    for w in wins:
        t0 = round((w['k0'] - 1) * DT, 5); t1 = round((w['k1'] + 1) * DT, 5)
        if w.get('mode') == 'cross' or not w.get('solid'):
            out.setdefault(str(w['out']), []).append([t0, 1.0, t1, 0.0])
            out.setdefault(str(w['inc']), []).append([t0, 0.0, t1, 1.0])
        else:
            ts = round(w['solid'][0] * DT, 5)
            out.setdefault(str(w['inc']), []).append([t0, 0.0, ts, 1.0])
            out.setdefault(str(w['out']), []).append([ts, 1.0, t1, 0.0])
    solid = {f"{w['out']}>{w['inc']}": [round(k * DT, 5) for k in w.get('solid', [])] for w in wins}
    return dict(ramps=out, solid_keys_t=solid, blend='dithered opacity (UE: masked material, DitherTemporalAA on a per-stage scalar parameter)',
                note='round 8 (recheck7_b, ghost frames): hand-over fade. Over each swap overlap the incoming stage fades 0 -> 1 '
                     'while the outgoing one stays opaque; both are opaque on exactly one key (solid_keys_t); then the outgoing '
                     'one fades 1 -> 0 under it. The two opacities add up to >= 1 at every time, so the model never goes see-through')


# ------------------------------------------------------------------------------------------------ timelines
def write_timeline(out, name, pieces, E, extra):
    tl, markers = fj.concat(pieces)
    fade, wins = swap_fades(E.C.stage, tl['vis'])
    meta = dict(H=H, markers=markers, v_c=E.v, swap_fade_windows=wins, **extra)
    p = os.path.join(out, 'work', name + '.npz')
    np.savez_compressed(p, root=tl['root'], Gt=tl['Gt'], Gq=tl['Gq'], Pt=tl['Pt'].astype(np.float32), Pq=tl['Pq'].astype(np.float32),
                        Ps=tl['Ps'].astype(np.float32), vis=tl['vis'], fade=fade, spin=tl['spin'], gnames=np.array(E.C.gnames),
                        pnames=np.array(E.C.pnames), meta=json.dumps(meta, default=_jdef))
    return p, tl, markers


def spark_tracks(tl, f0, sparks, n_frames):
    """world spark keys per 120 fps frame: [frame, x, y, z, vx, vy, vz] (ballistic + air drag, a bounce on the road)"""
    out = []
    for s in sparks:
        fb = f0 + s['kb']; fi = int(math.ceil(fb))
        r0 = tl['root'][min(max(int(round(fb)), 0), n_frames - 1)]
        p = np.array([r0[0], r0[1], 0.0]) + np.array(s['p0_rel']); v = np.array(s['v0'], float)
        t = fi - fb
        keys = []
        tt = 0.0; dt = DT / 4
        p = p + v * t * DT
        life_f = s['life'] * 120
        f = fi
        while f - fb <= life_f and f < n_frames:
            keys.append([int(f)] + np.round(p, 4).tolist() + np.round(v, 3).tolist())
            for _ in range(4):
                v = v + np.array([0, 0, -G]) * dt - 2.2 * v * dt
                p = p + v * dt
                if p[2] < 0.005:
                    p[2] = 0.005; v[2] = -0.35 * v[2]; v[:2] *= 0.8
            f += 1
        out.append(dict(size=s['size'], life_f=life_f, keys=keys))
    return out


def encode(frames_dir, mp4, fps):
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(frames_dir, '%05d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', '-preset', 'medium', '-movflags', '+faststart', mp4], check=True)


def render(out, blend, tag, f0, f1, cams, step, fps, sparks_json=''):
    fr = os.path.join(out, 'review', '_frames')
    log = os.path.join(out, 'logs', f'render_{tag}.log')
    blender([blend, '--python', os.path.join(HERE, 'render_review.py'), '--', fr, tag, str(f0), str(f1), ','.join(cams), str(step),
             sparks_json], 8, log)
    mp4s = []
    for c in cams:
        d = os.path.join(fr, f'{tag}_{c}')
        mp4 = os.path.join(out, 'review', f'{tag}_{c}.mp4'); encode(d, mp4, fps); mp4s.append(mp4)
        shutil.rmtree(d)
    return mp4s


# ------------------------------------------------------------------------------------------------ main
def main():
    t0 = time.time()
    chain_dir = os.path.abspath(sys.argv[1])
    tag = arg('--tag', os.path.basename(chain_dir.rstrip('/')))
    out = os.path.abspath(arg('--out', os.path.join(RJW, 'SourceArt/car/master', tag)))
    for d in ('work', 'clips', 'review', 'logs'):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    lab = os.path.join(chain_dir, 'plan_final', 'TransformerChain_car_lab_p3.blend')
    assert os.path.exists(lab), lab
    if '--rules-only' in sys.argv:          # re-judge the saved clips with the current rules (no rebuild, no renders)
        rules_only(out); print('DONE rules', round(time.time() - t0, 1), 's', flush=True)
        return
    if '--render-only' in sys.argv:          # re-render from the existing preview blend (no rebuild)
        res = json.load(open(os.path.join(out, 'p10_result.json')))
        cam_track(out)
        do_renders(out, res['markers_preview'], os.path.join(out, 'car_preview_p10.blend'), os.path.join(out, 'work', 'sparks.json'))
        print('DONE renders', round(time.time() - t0, 1), 's', flush=True)
        return
    npz = os.path.join(out, 'work', 'chain.npz')
    src_json = os.path.join(out, 'work', 'chain_src.json')
    st = os.stat(lab); src = dict(lab=os.path.realpath(lab), size=st.st_size, mtime=round(st.st_mtime, 3))
    old = json.load(open(src_json)) if os.path.exists(src_json) else None
    if not os.path.exists(npz) or old != src:
        print('[1] extract', lab, '(cache was', 'empty' if old is None else old.get('lab'), ')', flush=True)
        if os.path.exists(npz):
            os.remove(npz)
        blender([lab, '--python', os.path.join(HERE, 'extract_chain.py'), '--', npz], 6, os.path.join(out, 'logs', 'extract.log'))
        json.dump(src, open(src_json, 'w'), indent=1)
    E = fj.Env(npz, JET_JSON, f11_fac=float(arg('--f11', fj.F11_FAC)))
    fkw = kv(arg('--fold')); ukw = kv(arg('--unfold'))
    print('[2] build clips', flush=True)
    FL = fj.build_fold_tuned(E, 'L', iters=20, target=0.95, **fkw); FR = fj.build_fold_tuned(E, 'R', iters=20, target=0.95, **fkw)
    CP = fj.build_carpose(E)
    CP['bridged'] = np.array([E.centroid(CP['Gt'][k], CP['Gq'][k], CP['Pt'][k], CP['Pq'][k], CP['Ps'][k], E.C.pidx_stage[32]) * H
                              + CP['root'][k] for k in range(CP['n'])])
    UR = uh.build_unfold_tuned(E, 'R', iters=20, target=0.95, **ukw); UL = uh.build_unfold_tuned(E, 'L', iters=20, target=0.95, **ukw)
    # fold9 (contract 3): A_UnfoldFall, the plain air unfold, only with --fall (older runs stay bit-identical without it)
    UF = uf.build_unfold_fall_tuned(E, iters=20, target=0.95, **kv(arg('--fall'))) if '--fall' in sys.argv else None
    # round 8b (recheck7 / recheck7_b: loose-looking parts in the middle 0.33 s, COMP): tidy moves of named mid-stage clusters
    # while their stage shows alone (zero on every swap-overlap key), then COMP closing on every clip (tidy_mid.py)
    tspec = arg('--tidy', os.environ.get('P10_TIDY', '')); ncl = int(arg('--close', os.environ.get('P10_CLOSE', '0')))
    for c_ in [c for c in (FL, FR, UR, UL, UF) if c is not None]:
        t_rep = tm.tidy(E, c_, tspec) if tspec else []
        if c_ is UF:
            # fold9: A_UnfoldFall closes harder (the fall pose's pods hinge out) and its end stays A_FallPose key 0 exactly
            Pt0, Pq0 = UF['Pt'].copy(), UF['Pq'].copy()
            c_rep = tm.comp_close(E, c_, iters=max(ncl, 5))
            uf.protect_end(UF, Pt0, Pq0)
        else:
            c_rep = tm.comp_close(E, c_, iters=ncl) if ncl > 0 else []
        c_['info']['tidy'] = dict(spec=tspec, moves=t_rep, close_iters=ncl, close_moves=len(c_rep),
                                  close_worst_cm=max([r['move_cm'] for r in c_rep], default=0.0))
        print('  tidy', c_['name'], [(r['parts'][0], r['mode'], r['window'], r['max_move'], r['tries']) for r in t_rep],
              'close', len(c_rep), flush=True)
    LP, sparks, linfo = fj.landing_preview(E, FL)
    print('[3] rules', flush=True)
    res = dict(chain=lab, tag=tag, out=out, stages=E.C.stages, meets=E.C.MEET, v_c=E.v, H=H, car=E.car,
               jet_limits=dict(rot_deg=E.lim_rot, vert_m=E.lim_vert), clips={})
    ok = True
    for clip, kind in ((FL, 'fold'), (FR, 'fold'), (CP, 'carpose'), (UR, 'unfold'), (UL, 'unfold')) + (((UF, 'unfoldfall'),) if UF else ()):
        R = cr.check(E, clip, kind)
        ok &= R['summary']['pass']
        side = SIDECAR[kind](E, clip, R)
        save_clip(out, E, clip, side, R)
        if kind == 'fold':
            limb_path(out, E, clip)
        res['clips'][clip['name']] = dict(rules=R['summary'], info={k: v for k, v in clip['info'].items() if k not in ('ta', 'ik_defs')})
        print(' ', clip['name'], 'PASS' if R['summary']['pass'] else 'FAIL', R['summary']['failed'], flush=True)
    res['landing_preview'] = linfo
    # ---------------------------------------------------------------- timelines + blends
    print('[4] blends', flush=True)
    E_run = lambda k0, n, name: fj.build_run(E, k0, n, name)
    gm_pieces = [(E_run(FL['info']['ka0'], E.nrun, 'RUN_L'), 'RUN_L'), (FL, 'A_FoldDrive_L'), (CP, 'A_CarPose'),
                 (E_run(FR['info']['ka0'], E.nrun, 'RUN_R'), 'RUN_R'), (FR, 'A_FoldDrive_R'),
                 (UR, 'A_UnfoldRun_R'), (UL, 'A_UnfoldRun_L')] + ([(UF, 'A_UnfoldFall')] if UF else [])
    p_gm, tl_gm, mk_gm = write_timeline(out, 'timeline_master', gm_pieces, E, dict(preview=False))
    roll = fj.build_carpose(E, int(round(0.35 / DT)))
    roll2 = fj.build_carpose(E, int(round(0.4 / DT)))
    pv_pieces = [(E_run(FL['info']['ka0'], E.nrun, 'RUN'), 'RUN'), (FL, 'FOLD_L'), (LP, 'LANDING'), (roll, 'ROLL'),
                 (UR, 'UNFOLD_R'), (E_run(UR['info']['k_j_run'] + 1, 40, 'RUN_AFTER'), 'RUN_AFTER'),
                 # fix11 (p10_recheck N3): the L unfold is rendered too (a cut to a rolling car, then UNFOLD_L)
                 (roll2, 'ROLL2'), (UL, 'UNFOLD_L'), (E_run(UL['info']['k_j_run'] + 1, 40, 'RUN_AFTER_L'), 'RUN_AFTER_L')]
    if UF:
        # fold9: a cut to the complete car flying level (off a ramp / roof) on UF's own arc, A_UnfoldFall, the fall pose held on
        # (preview only: the game plays A_FallPose / A_FallLoop after it)
        CF, FH = fall_preview_pieces(E, UF)
        pv_pieces += [(CF, 'CARFALL'), (UF, 'UNFOLD_FALL'), (FH, 'FALLHOLD')]
    # wheel spin for the preview: ramps from fold_start to full at the fold's end, constant after; 0 in the robot run
    r = LP['info']['wheel_radius']
    for c in [c for c in (FL, LP, roll, UR, roll2, UL, UF) if c is not None] + ([CF, FH] if UF else []):
        n = c['n']; w = np.zeros(n)
        # round 8 (recheck7_b major 3a, 'a grey slab smeared at the lower left' k80-91): the mid stages' front wheels (mid1's
        # C1_000 / C1_024 sit at the robot's shoulders, axles not the car's) spun on the car's axle under motion blur and
        # smeared into a grey disc. The wheels spin only while the CAR stage (32) shows: from its first key in the fold to the
        # fold's end (P10_SPIN_FROM_CAR=0 = round 7: from toe-off), and in the unfolds they stop by the 32>34 swap
        car_spin = os.environ.get('P10_SPIN_FROM_CAR', '1') != '0'
        if c is FL:
            i = FL['info']; tt = np.arange(n) * DT
            t0s = i['t_fs']
            if car_spin:
                k32 = [k for k in range(n) if 32 in set(int(x) for x in FL['stages'][k])]
                t0s = (k32[0] * DT) if k32 else t0s
            w = E.v / r * fj.smoothstep((tt - t0s) / max(i['t_end'] - t0s, 2 * DT))
        elif UF is not None and c is UF:
            # fold9: the car's wheels spin on in the air and stop by the 32>34 swap (as the unfolds)
            tt = np.arange(n) * DT
            k34 = [k for k in range(n) if 32 not in set(int(x) for x in c['stages'][k])]
            t1s = (k34[0] * DT) if k34 else (n - 1) * DT
            w = E.v / r * (1 - fj.smoothstep(tt / max(t1s, 2 * DT)))
        elif UF is not None and c is FH:
            w = np.zeros(n)
        elif c is UR or c is UL:
            i = c['info']; tt = np.arange(n) * DT
            t1s = i['k_lo'] * DT
            if car_spin:
                k32 = [k for k in range(n) if 32 in set(int(x) for x in c['stages'][k])]
                k34 = [k for k in range(n) if 34 in set(int(x) for x in c['stages'][k])]
                if k34:
                    t1s = min(t1s, k34[0] * DT)
            w = E.v / r * (1 - fj.smoothstep((tt - i['t_us']) / max(t1s - i['t_us'], 2 * DT)))
        else:
            w = np.full(n, E.v / r)
        c['spin'] = np.cumsum(w) * DT
    # spin continuity across pieces
    acc = 0.0
    for c, _ in pv_pieces:
        if 'spin' in c:
            c['spin'] = c['spin'] - c['spin'][0] + acc; acc = float(c['spin'][-1]) + 0.0
    p_pv, tl_pv, mk_pv = write_timeline(out, 'timeline_preview', pv_pieces, E,
                                        dict(preview=True, axle={w: E.axle[w].tolist() for w in fj.WHEELS},
                                             spin_sign=spin_signs(E)))
    for c, _ in pv_pieces:
        c.pop('spin', None)
    f_land = next(m['frame'] for m in mk_pv if m['name'] == 'LANDING')
    sp = spark_tracks(tl_pv, f_land, sparks, len(tl_pv['root']))
    sp_json = os.path.join(out, 'work', 'sparks.json'); json.dump(sp, open(sp_json, 'w'))
    gm_blend = os.path.join(out, 'car_master_p10.blend'); pv_blend = os.path.join(out, 'car_preview_p10.blend')
    blender([lab, '--python', os.path.join(HERE, 'write_master.py'), '--', p_gm, gm_blend], 6, os.path.join(out, 'logs', 'write_master.log'))
    blender([lab, '--python', os.path.join(HERE, 'write_master.py'), '--', p_pv, pv_blend], 6, os.path.join(out, 'logs', 'write_preview.log'))
    res['markers_master'] = mk_gm; res['markers_preview'] = mk_pv
    json.dump(res, open(os.path.join(out, 'p10_result.json'), 'w'), indent=1, default=_jdef)
    # ---------------------------------------------------------------- renders
    cam_track(out, E)
    if '--no-render' not in sys.argv:
        do_renders(out, mk_pv, pv_blend, sp_json, linfo['k_land'])
    print('DONE', round(time.time() - t0, 1), 's', 'PASS' if ok else 'FAIL (see clips/*_rules.json)', flush=True)
    sys.exit(0 if ok else 1)


def rules_only(out):
    E = fj.Env(os.path.join(out, 'work', 'chain.npz'), JET_JSON, f11_fac=float(arg('--f11', fj.F11_FAC))); C = E.C
    resp = os.path.join(out, 'p10_result.json'); res = json.load(open(resp))
    for name, kind in (('A_FoldDrive_L', 'fold'), ('A_FoldDrive_R', 'fold'), ('A_CarPose', 'carpose'), ('A_UnfoldRun_R', 'unfold'),
                       ('A_UnfoldRun_L', 'unfold')) + ((('A_UnfoldFall', 'unfoldfall'),)
                                                       if os.path.exists(os.path.join(out, 'clips', 'A_UnfoldFall.npz')) else ()):
        d = np.load(os.path.join(out, 'clips', name + '.npz'), allow_pickle=False)
        c = {k: d[k] for k in d.files if k != 'meta'}; m = json.loads(str(d['meta']))
        c['name'] = m['name']; c['info'] = m['info']; c['meets_k'] = [tuple(x) for x in m['meets_k']]; c['n'] = len(c['root'])
        c['stages'] = [set(C.stage[np.where(c['vis'][k])[0]].tolist()) for k in range(c['n'])]
        for k in ('Pt', 'Pq', 'Ps'):
            c[k] = c[k].astype(float)
        R = cr.check(E, c, kind)
        side = SIDECAR[kind](E, c, R)
        json.dump(side, open(os.path.join(out, 'clips', name + '.json'), 'w'), indent=1, default=_jdef)
        json.dump(R, open(os.path.join(out, 'clips', name + '_rules.json'), 'w'), indent=1, default=_jdef)
        res['clips'].setdefault(name, {})['rules'] = R['summary']
        print(' ', name, 'PASS' if R['summary']['pass'] else 'FAIL', R['summary']['failed'], flush=True)
    json.dump(res, open(resp, 'w'), indent=1, default=_jdef)


def cam_track(out, E=None):
    """D57 previews: the body's height per preview frame (the visible-surface centroid z, m, world) for the chase camera that
    follows the jump (render_review.py smooths it like a game camera); work/cam_track.json next to sparks.json"""
    p = os.path.join(out, 'work', 'cam_track.json')
    if os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(os.path.join(out, 'work', 'timeline_preview.npz')) \
            and 'fall' in json.load(open(p)):
        return p
    if E is None:
        E = fj.Env(os.path.join(out, 'work', 'chain.npz'), JET_JSON)
    d = np.load(os.path.join(out, 'work', 'timeline_preview.npz'), allow_pickle=False)
    root, Gt, Gq, Pt, Pq, Ps, vis = (d[k] for k in ('root', 'Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis'))
    z = []
    for k in range(len(root)):
        idx = np.where(vis[k])[0]
        z.append(round(float(E.centroid(Gt[k], Gq[k], Pt[k].astype(float), Pq[k].astype(float), Ps[k].astype(float), idx)[2] * H
                             + root[k, 2]), 4))
    # round 7 (recheck7: the 10 ft fall barely read): the preview frames where the complete car (fold) / robot (unfold) falls;
    # render_review.py holds the camera's height there (look target on the body) so the drop reads through the frame
    res = json.load(open(os.path.join(out, 'p10_result.json'))); M = {m['name']: m for m in res['markers_preview']}
    fall = []
    if 'FOLD_L' in M and 'LANDING' in M:
        fall.append([M['FOLD_L']['frame'] + M['FOLD_L']['n'] - 1, M['LANDING']['frame'] + int(res['landing_preview']['k_land'])])
    for mk, cn in (('UNFOLD_R', 'A_UnfoldRun_R'), ('UNFOLD_L', 'A_UnfoldRun_L')):
        if mk in M and cn in res['clips']:
            i = res['clips'][cn]['info']; uT = float(i.get('params', {}).get('unf_T', 0.55) or 0.55)
            fall.append([M[mk]['frame'] + int(round((i['t_lo'] + uT) / DT)), M[mk]['frame'] + int(i['k_strike'])])
    json.dump(dict(fps=120, body_z=z, fall=fall, fall_leash_m=CAM_FALL_LEASH, after_omega=CAM_AFTER_OMEGA,
                   what='visible-surface centroid z per preview frame (m); fall = [first, last] preview frames of the falls'), open(p, 'w'))
    return p


def do_renders(out, mk_pv, pv_blend, sp_json, k_land=None):
    """D57 review set: per segment the 3/4 chase at real speed (24 fps) and the chase + side at quarter speed (every 120 fps
    frame at 30 fps), motion blur on (render_review.py: a 1/120 s shutter = a 60 fps game camera's 180 deg), a chase camera that
    follows the body's height; plus a contact sheet of the fold (chase + side rows, every 8th frame from take-off to landing)"""
    want = (arg('--renders', 'fold,landing,unfold,unfoldL,unfoldfall,sheet,sheetmid')).split(',')
    M = {m['name']: m for m in mk_pv}
    fF = M['FOLD_L']['frame']; fL = M['LANDING']['frame']; fR = M['ROLL']['frame']; fU = M['UNFOLD_R']['frame']; fA = M['RUN_AFTER']['frame']
    if k_land is None:
        k_land = json.load(open(os.path.join(out, 'p10_result.json')))['landing_preview']['k_land']
    fT = fL + int(k_land)                       # the car's touchdown (sparks)
    seg = dict(fold=(fF - 30, fT + 40), landing=(fT - 40, fR + 20), unfold=(fU - 20, fA + 30))
    if 'UNFOLD_L' in M:
        seg['unfoldL'] = (M['UNFOLD_L']['frame'] - 20, M['RUN_AFTER_L']['frame'] + 30)
    if 'UNFOLD_FALL' in M:
        seg['unfoldfall'] = (M['CARFALL']['frame'], M['FALLHOLD']['frame'] + M['FALLHOLD']['n'] - 1)
    for s in want:
        if s not in seg:
            continue
        a, b = seg[s]
        print('[5] render', s, a, b, flush=True)
        render(out, pv_blend, s, a, b, ['chase', 'side'] if s == 'unfoldfall' else ['chase'], 5, 24, sp_json)
        render(out, pv_blend, s + '_quarter', a, b, ['chase', 'side'], 1, 30, sp_json)
    if 'sheet' in want:
        res = json.load(open(os.path.join(out, 'p10_result.json')))
        k_to = res['clips']['A_FoldDrive_L']['info']['k_to']
        jpg = os.path.join(out, 'review', 'sheet_fold_chase_side_every8.jpg')
        print('[5] sheet', fF + k_to - 8, fT + 16, flush=True)
        with open(os.path.join(out, 'logs', 'sheet.log'), 'w') as fh:
            subprocess.run(['/opt/homebrew/bin/python3', os.path.join(HERE, 'sheet.py'), pv_blend, jpg, str(fF + k_to - 8), str(fT + 16), '8',
                            'chase,side', sp_json, '6', '266'], stdout=fh, stderr=subprocess.STDOUT, check=True)
    if 'sheetmid' in want:
        # round 8: the fold's middle (the swaps: first overlap - 4 keys .. last overlap + 8 keys), every 4th 120 fps key, chase + side
        tm = np.load(os.path.join(out, 'work', 'timeline_preview.npz'), allow_pickle=True); meta = json.loads(str(tm['meta']))
        mk = {m['name']: m for m in meta['markers']}; base = fF - mk['FOLD_L']['frame']
        ws = [w for w in meta['swap_fade_windows'] if mk['FOLD_L']['frame'] <= w['k0'] < mk['LANDING']['frame']]
        a = base + min(w['k0'] for w in ws) - 4; b = base + max(w['k1'] for w in ws) + 8
        jpg = os.path.join(out, 'review', 'sheet_fold_mid_chase_side_every4.jpg')
        print('[5] sheet mid', a, b, flush=True)
        with open(os.path.join(out, 'logs', 'sheet_mid.log'), 'w') as fh:
            subprocess.run(['/opt/homebrew/bin/python3', os.path.join(HERE, 'sheet.py'), pv_blend, jpg, str(a), str(b), '4',
                            'chase,side', sp_json, '7', '228'], stdout=fh, stderr=subprocess.STDOUT, check=True)


def limb_path(out, E, clip):
    """fix11 (D56, for the chain round): the designed limb path of a fold, every air key - lab time L, the stages shown and each
    limb group's LOCAL rotation (w, x, y, z; parent = rig.json) and translation (chain units) - so the mid stages' leg groups can
    be refit to the tucked configuration the clip actually poses them in"""
    C = E.C; i = clip['info']; groups = [g for g in C.gnames if fj.is_limb(g) or g.startswith('RWHEEL')]
    keys = []
    for k in range(i['k_to'], clip['n']):
        keys.append(dict(k=k, t=round(k * DT, 5), L=round(float(clip['L'][k]), 4), stages=sorted(int(x) for x in clip['stages'][k]),
                         q={g: np.round(clip['Gq'][k, C.gi[g]], 6).tolist() for g in groups},
                         t_local={g: np.round(clip['Gt'][k, C.gi[g]], 6).tolist() for g in groups}))
    json.dump(dict(clip=clip['name'], windows=i.get('limb_windows'), units='chain units, rig.json parents, rest = identity',
                   tuck=dict((k_, i['params'][k_]) for k_ in ('hip_flex', 'knee_flex', 'foot_pt', 'arm_fwd', 'arm_add', 'elbow')),
                   keys=keys), open(os.path.join(out, 'clips', clip['name'] + '_limb_path.json'), 'w'), default=_jdef)


def spin_signs(E):
    """+1 / -1 per wheel so that a positive spin angle rolls the car forward (-Y): rolling about world +X"""
    C = E.C
    Gt, Gq, Pt, Pq, Ps = E.lab_pose(94.0); Gq = E.strip_spin(Gq)
    R, p = mc.group_world(C, Gt, Gq)
    return {w: float(np.sign((R[C.gi[w]] @ E.axle[w])[0]) or 1.0) for w in fj.WHEELS}


if __name__ == '__main__':
    main()
