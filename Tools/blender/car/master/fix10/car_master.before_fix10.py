"""car_master.py (lambo_p10, redone for JC P61 / lead decision 18 = D53) - the car GAME master + JC's landing preview, one command:

    /opt/homebrew/bin/python3 car_master.py <chain_dir> [--out DIR] [--no-render] [--renders fold,landing,unfold] [--tag T]

<chain_dir> = a chain round (07_chain/car/fix4, fix5, ...) holding plan_final/TransformerChain_car_lab_p3.blend (+ plan_timing.json).
Deterministic (fixed parameters, fixed-seed sparks). Writes into --out (default SourceArt/car/master/<chain dir name>/):
 work/chain.npz            the chain dump (extract_chain.py, Blender -b under the RAM gate; re-extracted when the blend is newer)
 clips/<clip>.npz/.json    A_FoldDrive_L/_R, A_CarPose, A_UnfoldRun_R/_L (numpy pose tracks + jet-schema sidecars)
 clips/<clip>_rules.json   clip_rules_car.py on each clip (a failing rule = exit 1, every file still written)
 car_master_p10.blend      the GAME master (RIG_WORLD + RIG_<group>, Stage_<id>, constant fade keys, one marker per clip)
 car_preview_p10.blend     the PREVIEW (run -> fold jump -> fall -> landing with sparks -> roll on -> unfold -> run), wheels spin
 review/*.mp4              EEVEE 960x540 renders (fold / landing / unfold: chase, side, front; real speed + quarter speed)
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
import fold_jump as fj
import unfold_hop as uh
import master_core as mc
import clip_rules_car as cr
from master_core import DT, G, H

BL = '/Applications/Blender.app/Contents/MacOS/Blender'
MEMGATE = ['/bin/bash', f'{RJ_ROOT}/Tools/memgate_opt.sh', 'run', '--need']
RJW = f'{RJ_ROOT}'
JET_JSON = os.path.join(RJW, 'SourceArt/car/master/jet_fold_steps.json')
FFMPEG = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'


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
            k, v = it.split('='); out[k] = float(v)
    return out


# ------------------------------------------------------------------------------------------------ sidecars (jet schema)
def stage_intervals(E, clip):
    out = {}; n = clip['n']
    for s in (43, 41, 42, 34, 32):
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
          dict(t=t_to, name='tuck'), dict(t=round(i['t_tuck_end'], 5), name='tuck_done'),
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
              end_body=end_body(E, clip), stages=stage_intervals(E, clip), events=sorted(ev, key=lambda e: e['t']), morph={},
              centroid=centroid_track(clip, cb),
              centroid_space='cm relative to root, UE component space (Blender x, -y, z); D46 bridged visible-surface centroid, anchored at the car end',
              foot_flat={side: [[round(i['k_td'] * DT, 5), t_to]], o: []}, ground_cm=0.0,
              takeoff_vz_cms=round(i['push']['vz_to'] * 100, 2), air=dict(
                  airtime_s=round(i['T_air'], 4), apex_above_takeoff_m=round(i['apex'] - i['push']['z_to'], 3),
                  drop_apex_to_landing_m=round(i['drop'], 3), landing_vz_ms=round(i['vz_land'], 3),
                  touchdown_t=round(i['t_land'], 5), switch_margin_s=round(i['margin_s'], 4), car_centroid_on_wheels_cm=round(i['c_land'] * 100, 2),
                  note='after take-off the actor flies ballistic (g, horizontal speed constant); the car is complete at switch_t, '
                       'falls level and lands in the Drive landing at touchdown_t (vz = landing_vz_ms)'),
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
                events=sorted(ev, key=lambda e: e['t']), morph={}, centroid=centroid_track(clip, cb),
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


def save_clip(out, E, clip, side, R):
    d = os.path.join(out, 'clips')
    np.savez_compressed(os.path.join(d, clip['name'] + '.npz'), root=clip['root'], Gt=clip['Gt'], Gq=clip['Gq'],
                        Pt=clip['Pt'].astype(np.float32), Pq=clip['Pq'].astype(np.float32), Ps=clip['Ps'].astype(np.float32),
                        vis=clip['vis'], L=clip['L'], bridged=clip['bridged'],
                        meta=json.dumps(dict(name=clip['name'], info=clip['info'], meets_k=clip['meets_k']), default=_jdef))
    json.dump(side, open(os.path.join(d, clip['name'] + '.json'), 'w'), indent=1, default=_jdef)
    json.dump(R, open(os.path.join(d, clip['name'] + '_rules.json'), 'w'), indent=1, default=_jdef)


# ------------------------------------------------------------------------------------------------ timelines
def write_timeline(out, name, pieces, E, extra):
    tl, markers = fj.concat(pieces)
    meta = dict(H=H, markers=markers, v_c=E.v, **extra)
    p = os.path.join(out, 'work', name + '.npz')
    np.savez_compressed(p, root=tl['root'], Gt=tl['Gt'], Gq=tl['Gq'], Pt=tl['Pt'].astype(np.float32), Pq=tl['Pq'].astype(np.float32),
                        Ps=tl['Ps'].astype(np.float32), vis=tl['vis'], spin=tl['spin'], gnames=np.array(E.C.gnames),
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
    if '--render-only' in sys.argv:          # re-render from the existing preview blend (no rebuild)
        res = json.load(open(os.path.join(out, 'p10_result.json')))
        do_renders(out, res['markers_preview'], os.path.join(out, 'car_preview_p10.blend'), os.path.join(out, 'work', 'sparks.json'))
        print('DONE renders', round(time.time() - t0, 1), 's', flush=True)
        return
    npz = os.path.join(out, 'work', 'chain.npz')
    if not os.path.exists(npz) or os.path.getmtime(npz) < os.path.getmtime(lab):
        print('[1] extract', lab, flush=True)
        blender([lab, '--python', os.path.join(HERE, 'extract_chain.py'), '--', npz], 6, os.path.join(out, 'logs', 'extract.log'))
    E = fj.Env(npz, JET_JSON)
    fkw = kv(arg('--fold')); ukw = kv(arg('--unfold'))
    print('[2] build clips', flush=True)
    FL = fj.build_fold_tuned(E, 'L', iters=20, target=0.95, **fkw); FR = fj.build_fold_tuned(E, 'R', iters=20, target=0.95, **fkw)
    CP = fj.build_carpose(E)
    CP['bridged'] = np.array([E.centroid(CP['Gt'][k], CP['Gq'][k], CP['Pt'][k], CP['Pq'][k], CP['Ps'][k], E.C.pidx_stage[32]) * H
                              + CP['root'][k] for k in range(CP['n'])])
    UR = uh.build_unfold_tuned(E, 'R', iters=20, target=0.95, **ukw); UL = uh.build_unfold_tuned(E, 'L', iters=20, target=0.95, **ukw)
    LP, sparks, linfo = fj.landing_preview(E, FL)
    print('[3] rules', flush=True)
    res = dict(chain=lab, tag=tag, v_c=E.v, H=H, car=E.car, jet_limits=dict(rot_deg=E.lim_rot, vert_m=E.lim_vert), clips={})
    ok = True
    for clip, kind in ((FL, 'fold'), (FR, 'fold'), (CP, 'carpose'), (UR, 'unfold'), (UL, 'unfold')):
        R = cr.check(E, clip, kind)
        ok &= R['summary']['pass']
        side = (fold_sidecar if kind == 'fold' else unfold_sidecar if kind == 'unfold' else carpose_sidecar)(E, clip, R)
        save_clip(out, E, clip, side, R)
        res['clips'][clip['name']] = dict(rules=R['summary'], info={k: v for k, v in clip['info'].items() if k not in ('ta', 'ik_defs')})
        print(' ', clip['name'], 'PASS' if R['summary']['pass'] else 'FAIL', R['summary']['failed'], flush=True)
    res['landing_preview'] = linfo
    # ---------------------------------------------------------------- timelines + blends
    print('[4] blends', flush=True)
    E_run = lambda k0, n, name: fj.build_run(E, k0, n, name)
    gm_pieces = [(E_run(FL['info']['ka0'], E.nrun, 'RUN_L'), 'RUN_L'), (FL, 'A_FoldDrive_L'), (CP, 'A_CarPose'),
                 (E_run(FR['info']['ka0'], E.nrun, 'RUN_R'), 'RUN_R'), (FR, 'A_FoldDrive_R'),
                 (UR, 'A_UnfoldRun_R'), (UL, 'A_UnfoldRun_L')]
    p_gm, tl_gm, mk_gm = write_timeline(out, 'timeline_master', gm_pieces, E, dict(preview=False))
    roll = fj.build_carpose(E, int(round(0.35 / DT)))
    pv_pieces = [(E_run(FL['info']['ka0'], E.nrun, 'RUN'), 'RUN'), (FL, 'FOLD_L'), (LP, 'LANDING'), (roll, 'ROLL'),
                 (UR, 'UNFOLD_R'), (E_run(UR['info']['k_j_run'] + 1, 40, 'RUN_AFTER'), 'RUN_AFTER')]
    # wheel spin for the preview: ramps from fold_start to full at the fold's end, constant after; 0 in the robot run
    r = LP['info']['wheel_radius']
    for c in (FL, LP, roll, UR):
        n = c['n']; w = np.zeros(n)
        if c is FL:
            i = FL['info']; tt = np.arange(n) * DT
            w = E.v / r * fj.smoothstep((tt - i['t_fs']) / (i['t_end'] - i['t_fs']))
        elif c is UR:
            i = UR['info']; tt = np.arange(n) * DT
            w = E.v / r * (1 - fj.smoothstep((tt - i['t_us']) / max(i['k_lo'] * DT - i['t_us'], 1e-3)))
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
    if '--no-render' not in sys.argv:
        do_renders(out, mk_pv, pv_blend, sp_json)
    print('DONE', round(time.time() - t0, 1), 's', 'PASS' if ok else 'FAIL (see clips/*_rules.json)', flush=True)
    sys.exit(0 if ok else 1)


def do_renders(out, mk_pv, pv_blend, sp_json):
    want = (arg('--renders', 'fold,landing,unfold')).split(',')
    M = {m['name']: m for m in mk_pv}
    fF = M['FOLD_L']['frame']; fL = M['LANDING']['frame']; fR = M['ROLL']['frame']; fU = M['UNFOLD_R']['frame']; fA = M['RUN_AFTER']['frame']
    seg = dict(fold=(fF - 30, fL + 10), landing=(fL - 40, fR + 20), unfold=(fU - 20, fA + 30))
    for s in want:
        a, b = seg[s]
        print('[5] render', s, a, b, flush=True)
        render(out, pv_blend, s, a, b, ['chase', 'side', 'front'], 5, 24, sp_json)
        render(out, pv_blend, s + '_quarter', a, b, ['chase', 'side'], 1, 30, sp_json)


def spin_signs(E):
    """+1 / -1 per wheel so that a positive spin angle rolls the car forward (-Y): rolling about world +X"""
    C = E.C
    Gt, Gq, Pt, Pq, Ps = E.lab_pose(94.0); Gq = E.strip_spin(Gq)
    R, p = mc.group_world(C, Gt, Gq)
    return {w: float(np.sign((R[C.gi[w]] @ E.axle[w])[0]) or 1.0) for w in fj.WHEELS}


if __name__ == '__main__':
    main()
