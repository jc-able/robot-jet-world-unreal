"""car_final.py (lambo_p10) - final clips, sidecars, rule reports, the master blend and the review renders (car_master.py)."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import os, sys, json, subprocess, shutil, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import car_build as cb
import master_core as mc
import clip_rules_car as cr
from master_core import DT, H

BL = '/Applications/Blender.app/Contents/MacOS/Blender'
MEMGATE = ['/bin/bash', f'{RJ_ROOT}/Tools/memgate_opt.sh', 'run', '--need']
FFMPEG = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'


def blender(args, need, log):
    with open(log, 'w') as fh:
        r = subprocess.run(MEMGATE + [str(need), '--', BL, '-b', '--factory-startup'] + args, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise RuntimeError(f'blender failed, see {log}')


def save_clip(out, clip, meta, E, R=None):
    d = cb.clip_dict(clip, meta)
    p = os.path.join(out, 'clips', meta['name'] + '.npz')
    np.savez_compressed(p, root=d['root'], Gt=d['Gt'], Gq=d['Gq'], Pt=d['Pt'].astype(np.float32), Pq=d['Pq'].astype(np.float32),
                        Ps=d['Ps'].astype(np.float32), vis=d['vis'], L=d['L'], meta=json.dumps(meta, default=float))
    if R is not None:
        json.dump(R, open(os.path.join(out, 'clips', meta['name'] + '_rules.json'), 'w'), indent=1, default=float)
    return p


def sidecar(clip, meta, R, E):
    """jet-style sidecar (pipe:275-295 fields + the car's) written from the measured clip"""
    C = E.C; n = clip.n
    P = cr.Poser(cb.clip_dict(clip, meta), C)
    cbz, ov, steps, act = cr.bridged(P)
    cen = []
    for k in range(0, n, 5):
        c = cbz[k] - clip.root[k]
        cen.append([round(k * DT, 5), round(float(c[0]) * 100, 2), round(float(-c[1]) * 100, 2), round(float(c[2]) * 100, 2)])  # UE: -y
    stages = {}
    for s in (43, 41, 42, 34, 32):
        on = clip.vis[:, C.pidx_stage[s]].any(1)
        iv = []; k = 0
        while k < n:
            if on[k]:
                k0 = k
                while k < n and on[k]:
                    k += 1
                iv.append([round(k0 * DT, 5), round(k * DT, 5)])
            else:
                k += 1
        if iv:
            stages[str(s)] = iv
    sc = dict(clip=meta['name'], char='car', fps=120, loop=False, duration=round((n - 1) * DT, 5), keys=n,
              carrier_speed=round(meta['v_c'], 4), push_foot=meta.get('push_foot'), takeoff_time=-1,
              switch_t=next((e['t'] for e in meta['events'] if e['name'] == 'switch_t'), None),
              phases=[dict(t0=0.0, t1=round((n - 1) * DT, 5), kind='ground')], boundaries=[],
              end_body=dict(pitch_deg=R.get('F7', {}).get('end_pitch_deg'), roll_deg=R.get('F7', {}).get('end_roll_deg')),
              stages=stages, events=meta['events'], foot_flat={s: [[round(a * DT, 5), round(b * DT, 5)] for a, b in v] for s, v in meta['foot_flat'].items()},
              wheel_contact=meta.get('wheel_contact'), centroid_cm_ue=cen, centroid_convention='D46 bridged visible-surface centroid, anchored at the car end; UE space (-y_blender)',
              swap_steps_cm=[o['step_cm'] for o in R.get('swaps', [])], morph={}, params=meta.get('params'),
              rules=R.get('summary'))
    return sc


def encode(frames_dir, mp4, fps=24):
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(frames_dir, '%05d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '24', '-preset', 'medium', '-movflags', '+faststart', mp4], check=True)


def render(master_blend, out, tag, f0, f1, cams, step=5):
    fr = os.path.join(out, 'review', '_frames')
    log = os.path.join(out, 'logs', f'render_{tag}.log')
    blender([master_blend, '--python', os.path.join(HERE, 'render_review.py'), '--', fr, tag, str(f0), str(f1), ','.join(cams), str(step)], 8, log)
    mp4s = []
    for c in cams:
        d = os.path.join(fr, f'{tag}_{c}')
        mp4 = os.path.join(out, 'review', f'{tag}_{c}.mp4'); encode(d, mp4); mp4s.append(mp4)
    return fr, mp4s


def write_timeline(out, pieces, E, extra_meta):
    tl, markers = cb.concat(pieces)
    p = os.path.join(out, 'work', 'timeline.npz')
    C = E.C
    meta = dict(H=H, markers=markers, v_c=E.v, **extra_meta)
    np.savez_compressed(p, root=tl['root'], Gt=tl['Gt'], Gq=tl['Gq'], Pt=tl['Pt'].astype(np.float32), Pq=tl['Pq'].astype(np.float32),
                        Ps=tl['Ps'].astype(np.float32), vis=tl['vis'], gnames=np.array(C.gnames), pnames=np.array(C.pnames),
                        meta=json.dumps(meta, default=float))
    return p, markers


REF = os.path.expanduser('~/MiamiBlueTransformer/02_reference/stride/drafts/fold_a_ground.mp4')
CROUCH = dict(st=(), d_td=2, d_sw=24, n_roll=34, LF=52.0, z_drop=0.45, m1f=0.3)     # D45 alt: 0.5 s window (60 keys)
UNFOLD = dict(st=(24, 8, 24, 10, 24), k_S=36, LS=56.0)


def light_check(clip, E):
    """A_CarPose: tyres on z 0 +- 1 cm, every vertex >= -2 cm"""
    C = E.C; k = 0
    Rg, pg = mc.group_world(C, clip.Gt[k], clip.Gq[k]); idx = np.where(clip.vis[k])[0]
    Rw, pw = mc.part_world(C, Rg, pg, clip.Pt[k], clip.Pq[k], clip.Ps[k], idx)
    vs = mc.verts_of(C, Rw, pw, idx)
    low = {}
    for j, v in zip(idx, vs):
        g = C.gnames[C.pg[j]]; low[g] = min(low.get(g, 9), float(v[:, 2].min() * H + clip.root[k][2]))
    tyres = {w: round(low[w] * 100, 2) for w in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R')}
    allmin = min(low.values())
    cen = mc.centroid_of(C, Rw, pw, idx) * H + clip.root[k]
    return dict(tyres_cm=tyres, min_vertex_cm=round(allmin * 100, 2), centroid_m=np.round(cen, 4).tolist(),
                pass_=bool(all(abs(v) <= 1.0 for v in tyres.values()) and allmin >= -0.02), stages=[32])


def wr_clip(E, WL, metaL):
    """W_R = A_Run keys 34..79 (the half stride: R stance = its first R footstep) + W_L's keys (one shared window, D41)"""
    run = cb.run_clip(E, 34, 80)
    n = run.n + WL.n
    clip = mc.Clip('A_FoldDrive_R', n, E.C)
    for a in ('Gt', 'Gq', 'Pt', 'Pq', 'Ps', 'vis'):
        setattr(clip, a, np.concatenate([getattr(run, a), getattr(WL, a)]))
    clip.L = np.concatenate([np.full(run.n, np.nan), WL.L])
    clip.root = np.concatenate([run.root, WL.root + np.array([0, -E.v * run.n * DT, 0])])
    clip.builder = WL.builder; clip.info = WL.info
    sh = run.n
    m = json.loads(json.dumps(metaL, default=float))
    m['name'] = 'A_FoldDrive_R'; m['run_k0'] = 34; m['push_foot'] = 'R'
    for e in m['events']:
        e['t'] = round(e['t'] + sh * DT, 5)
    m['events'].insert(0, dict(t=round((E.k_run_tdR - 34) * DT, 5), name='footstep', side='R'))
    m['events'].insert(1, dict(t=round((E.k_run_loR - 34) * DT, 5), name='pushoff', side='R'))
    m['foot_flat'] = {s: [[a + sh, b + sh] for a, b in v] for s, v in m['foot_flat'].items()}
    m['foot_flat']['R'].insert(0, [E.k_run_tdR - 34, E.k_run_loR - 34])
    for kk in ('k_fold_start', 'k_lower_start'):
        m[kk] += sh
    m['k_car'] = n - 1
    m['wheel_contact'] = {w: (None if t is None else round(t + sh * DT, 5)) for w, t in m['wheel_contact'].items()}
    return clip, m


def build_all(npz, out, res, lab, render=True):
    E = cb.Env(npz); C = E.C
    report = dict(chain=lab, search=dict(n=res['n'], n_pass=res['n_pass'], passing=res['passing'], best=res['best']))
    ok = True
    # ---- fold W_L (search winner)
    P = {k: (tuple(v) if isinstance(v, list) else v) for k, v in res['best']['P'].items()}
    B = cb.FoldBuilder(E, P); WL = cb.build_fold(B, passes=4)
    mL = cb.fold_meta(WL, E); mL['push_foot'] = 'L'
    carK = cb.hold_clip(WL, WL.n - 1, 1, 0.0)
    pose_c = light_check(carK, E)
    mL['carpose_key0_centroid'] = (np.array(pose_c['centroid_m']) - carK.root[0]).tolist()
    clips = {}
    WRc, mR = wr_clip(E, WL, mL)
    for name, clip, meta in [('A_FoldDrive_L', WL, mL), ('A_FoldDrive_R', WRc, mR)]:
        R = cr.check(cb.clip_dict(clip, meta), E.CG, E.run, comp=True)
        save_clip(out, clip, meta, E, R)
        json.dump(sidecar(clip, meta, R, E), open(os.path.join(out, 'clips', name + '.json'), 'w'), indent=1, default=float)
        clips[name] = (clip, meta, R); ok &= R['pass']
        print('rules', name, R['summary'], flush=True)
    # ---- A_CarPose (61 keys, ground clip, root under the car centroid)
    cp = cb.hold_clip(WL, WL.n - 1, 61, 0.0, 'A_CarPose')
    cpm = dict(name='A_CarPose', kind='carpose', v_c=0.0, events=[], foot_flat={'L': [], 'R': []})
    Rcp = light_check(cp, E); Rcp['pass'] = Rcp.pop('pass_'); ok &= Rcp['pass']
    save_clip(out, cp, cpm, E, Rcp)
    json.dump(dict(clip='A_CarPose', char='car', fps=120, loop=True, duration=0.5, keys=61, carrier_speed=0.0, phases=[dict(t0=0, t1=0.5, kind='ground')],
                   stages={'32': [[0.0, 0.5]]}, events=[], centroid_m=Rcp['centroid_m'], tyres_cm=Rcp['tyres_cm'], rules=Rcp),
              open(os.path.join(out, 'clips', 'A_CarPose.json'), 'w'), indent=1, default=float)
    print('rules A_CarPose', Rcp, flush=True)
    # ---- unfold
    import car_unfold as cu
    U = cu.UnfoldBuilder(E, UNFOLD); UF = cu.build_unfold(U, passes=3)
    mU = cu.unfold_meta(UF, E)
    RU = cr.check(cb.clip_dict(UF, mU), E.CG, E.run, comp=True)
    save_clip(out, UF, mU, E, RU)
    json.dump(sidecar(UF, mU, RU, E), open(os.path.join(out, 'clips', 'A_UnfoldRun.json'), 'w'), indent=1, default=float)
    clips['A_UnfoldRun'] = (UF, mU, RU); ok &= RU['pass']
    print('rules A_UnfoldRun', RU['summary'], flush=True)
    # ---- D45 alt: the 0.5 s crouch fold (render + rules, not a game clip yet)
    BC = cb.FoldBuilder(E, CROUCH); CR = cb.build_fold(BC, passes=4)
    mC = cb.fold_meta(CR, E, name='A_FoldDrive_L_crouch05'); mC['push_foot'] = 'L'
    RC = cr.check(cb.clip_dict(CR, mC), E.CG, E.run, comp=False)
    save_clip(out, CR, mC, E, RC)
    clips['A_FoldDrive_L_crouch05'] = (CR, mC, RC)
    print('rules crouch05', RC['summary'], flush=True)
    # ---- timeline + master blend
    WR, mR = clips['A_FoldDrive_R'][0], clips['A_FoldDrive_R'][1]
    pieces = [(cb.run_clip(E, 0, 80, 'RUN_L'), 'RUN_L'), (WL, 'A_FoldDrive_L'), (cb.hold_clip(WL, WL.n - 1, 61, E.v), 'A_CarPose_L'),
              (cb.run_clip(E, 0, 34, 'RUN_R'), 'RUN_R'), (WR, 'A_FoldDrive_R'), (cb.hold_clip(WR, WR.n - 1, 61, E.v), 'A_CarPose_R'),
              (UF, 'A_UnfoldRun'), (cb.run_clip(E, 0, 80, 'RUN_C'), 'RUN_C'), (CR, 'A_FoldDrive_L_crouch05'),
              (cb.hold_clip(CR, CR.n - 1, 61, E.v), 'A_CarPose_C')]
    tl, markers = write_timeline(out, pieces, E, dict(params=res['best']['P']))
    blend = os.path.join(out, 'car_master_p10.blend')
    blender([lab, '--python', os.path.join(HERE, 'write_master.py'), '--', tl, blend], 8, os.path.join(out, 'logs', 'write_master.log'))
    mk = {m['name']: m for m in markers}
    report['markers'] = markers
    report['rules'] = {n_: c[2]['summary'] for n_, c in clips.items()}
    report['carpose'] = Rcp
    json.dump(report, open(os.path.join(out, 'p10_result.json'), 'w'), indent=1, default=float)
    if render:
        do_renders(out, blend, mk, clips, E)
    return bool(ok)


def do_renders(out, blend, mk, clips, E):
    pad = 36
    jobs = [('fold_WL', 'A_FoldDrive_L', 'A_CarPose_L', ['side', 'front', 'chase']),
            ('fold_WR', 'A_FoldDrive_R', 'A_CarPose_R', ['side', 'front', 'chase']),
            ('unfold', 'A_UnfoldRun', None, ['side', 'front', 'chase']),
            ('crouch05_alt', 'A_FoldDrive_L_crouch05', 'A_CarPose_C', ['chase'])]
    for tag, seg, after, cams in jobs:
        f0 = max(0, mk[seg]['frame'] - pad); f1 = mk[seg]['frame'] + mk[seg]['n'] - 1 + (pad if after else 0)
        fr, mp4s = render(blend, out, tag, f0, f1, cams)
        shutil.rmtree(fr, ignore_errors=True)
        print('rendered', tag, mp4s, flush=True)
    strip(out, blend, mk, clips, E)


def strip(out, blend, mk, clips, E):
    """fold_a frames (top) next to W_L (bottom) at matched beats, side view"""
    WL, mL, RL = clips['A_FoldDrive_L']; B = WL.builder; base = mk['A_FoldDrive_L']['frame']
    def lab_key(L):
        ks = [k for k in range(B.k_fs, WL.n) if WL.L[k] >= L]; return ks[0] if ks else WL.n - 1
    t4 = RL['F4']['tyres']
    beats = [('robot key f101', 101, B.k_fs), ('R touchdown f103', 103, B.stances[1][1]), ('mid1 f113', 113, lab_key(23)),
             ('mid2 f133', 133, lab_key(43)), ('front tyres f141', 141, min(t4['FWHEEL_L']['contact_key'] or WL.n - 1, t4['FWHEEL_R']['contact_key'] or WL.n - 1)),
             ('rear tyres f143', 143, max(t4['RWHEEL_L']['contact_key'] or WL.n - 1, t4['RWHEEL_R']['contact_key'] or WL.n - 1)),
             ('mid3 f149', 149, lab_key(59)), ('car f184', 184, WL.n - 1)]
    fr = os.path.join(out, 'review', '_strip'); os.makedirs(fr, exist_ok=True)
    frames = [base + b[2] for b in beats]
    blender([blend, '--python', os.path.join(HERE, 'render_review.py'), '--', fr, 'beats', ','.join(map(str, frames)), '0', 'side', '1'], 8,
            os.path.join(out, 'logs', 'render_strip.log'))
    for i, (lab_, f, k) in enumerate(beats):
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', REF, '-vf', f'select=eq(n\\,{f - 1}),scale=400:225', '-frames:v', '1',
                        os.path.join(fr, f'ref_{i:02d}.png')], check=True)
        subprocess.run([FFMPEG, '-y', '-loglevel', 'error', '-i', os.path.join(fr, 'beats_side', f'{i:05d}.png'), '-vf', 'scale=400:225',
                        os.path.join(fr, f'me_{i:02d}.png')], check=True)
    n = len(beats)
    inputs = []
    for i in range(n):
        inputs += ['-i', os.path.join(fr, f'ref_{i:02d}.png')]
    for i in range(n):
        inputs += ['-i', os.path.join(fr, f'me_{i:02d}.png')]
    fc = ''.join(f'[{i}]' for i in range(n)) + f'hstack=inputs={n}[top];' + ''.join(f'[{n + i}]' for i in range(n)) + f'hstack=inputs={n}[bot];[top][bot]vstack'
    png = os.path.join(out, 'review', 'strip_fold_a_vs_WL.png')
    subprocess.run([FFMPEG, '-y', '-loglevel', 'error'] + inputs + ['-filter_complex', fc, png], check=True)
    json.dump([dict(beat=b[0], fold_a_frame=b[1], clip_key=int(b[2]), clip_t=round(b[2] * DT, 4),
                    shot_frame=round((b[2] - B.k_fs) * DT * 24, 2)) for b in beats],
              open(os.path.join(out, 'review', 'strip_beats.json'), 'w'), indent=1)
    shutil.rmtree(fr, ignore_errors=True)
