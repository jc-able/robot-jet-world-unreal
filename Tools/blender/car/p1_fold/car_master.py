"""P1 game master for the car robot (BOX PROXY): run cycles, the in-stride ground fold W_L and W_R, a car hold.

Laid out like the jet's masters (MASTER v5_rev5 / build_ultra.py, char_pipeline.md 0.3): a RIG collection with RIG_WORLD
(the root: ground point under the visible centroid) and one RIG_<group> empty per rig group (world matrix = the group's
rest -> world transform), five stage collections (Stage_43/41/42/34/32) whose objects carry `chain_mw` and CONSTANT
`fade` keys (incoming on at meet - 0.5 shot frame, outgoing off at meet + 0.5), here one box per group (the bounding box
of that group's robot parts at H = 4.891 m) plus a wheel disc per wheel group at the robot hub (car tyre radius).

Timeline (scene 120 fps, frame 0 = 0 s):
  RUN   2 run cycles of the stand-in run (fold_core: jet A_Run timing x sqrt(s_r), lengths x s_r, IK legs)
  W_L   continues the run at A_Run loop index k_L (the frame before the L touchdown): push on L -> lower_start (toe-off)
        -> free fall -> fold_start (airborne robot key) -> 12 shot frames -> car key -> car hold 0.5 s (A_CarPose)
  W_R   after a gap: one run cycle, then the same from k_R (push on R)
Usage (under the RAM gate):
  Blender -b --factory-startup --python car_master.py -- [--variant measured|a20] [--out DIR]
Writes DIR/car_master_p1.blend, DIR/master_p1.json (segments, events, plans) and DIR/samples_<seg>.npz (world matrices
read back from the evaluated Blender scene at every 120 fps frame), read by clip_rules_car.py.
"""
import sys, os, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import bpy
from mathutils import Matrix
import fold_core as fc

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default
VARIANT = arg('--variant', 'measured')
OUT = arg('--out', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE)))), 'SourceArt/car/p1_proxy'))
os.makedirs(OUT, exist_ok=True)
CONTACTS = json.load(open(os.path.join(HERE, 'measure/contacts_fold_a.json')))
Z_TD = 2.25            # stand-in run: centroid height at touchdown (highest value without IK clamps, fold_core notes)
def n_front_for(a_g, D):
    lo, hi = 0.5, 11.5                                 # front contact (shot frames) whose support peak = a_g (bisection)
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if fc.descent_plan(D, m)['a_dec_g'] > a_g: hi = m
        else: lo = m
    return lo
_D = (Z_TD - 0.08) - fc.car_key_numbers(fc.Rig())['c_car']
N_FRONT = {'measured': CONTACTS['front_contact_shot'], 'a20': n_front_for(1.5, _D)}[VARIANT]
GAP = CONTACTS['rear_minus_front_shot']

rig = fc.Rig(); P = fc.params(rig)

# ------------------------------------------------------------------------------------------------ build the segments
def run_seg(T):
    b = fc.Build(rig, P, 'run', z_td=Z_TD, n_cycles=1); b.T = T; return b.build()

segs = []
t0 = 0.0
# RUN + W_L (continuous). p1_fix: the window starts at master time = run start + n cycles + k/120, so the master plays
# A_Run up to loop index k and the window's key 0 IS that frame (review p1: 7 keys were skipped at each seam before).
bL = fc.Build(rig, P, 'fold', push='L', z_td=Z_TD, n_front=N_FRONT, gap_shot=GAP).build()
r1 = run_seg(2 * P['Tc'] + bL.t_run0)
segs.append(dict(name='RUN', b=r1, t0=0.0, y0=0.0, n=len(r1.times) - 1))          # last sample = W_L sample 0
segs.append(dict(name='W_L', b=bL, t0=2 * P['Tc'] + bL.t_run0, y0=0.0))
t_end = segs[-1]['t0'] + bL.T
# W_R after a 0.5 s gap: one run cycle then the window; the chain window from fold_start is W_L's (spec 2.10: shared)
bR = fc.Build(rig, P, 'fold', push='R', z_td=Z_TD, n_front=N_FRONT, gap_shot=GAP).build(shared=bL)
tR0 = math.ceil((t_end + 0.5) * fc.FPS) / fc.FPS
r2 = run_seg(P['Tc'] + bR.t_run0)
segs.append(dict(name='RUN_R', b=r2, t0=tR0, y0=0.0, n=len(r2.times) - 1))
segs.append(dict(name='W_R', b=bR, t0=tR0 + P['Tc'] + bR.t_run0, y0=0.0))
# y offsets: every segment continues the world track y = -v_c * master time (run builder y = -v t)
for s in segs:
    b = s['b']                       # window: y_target(0) = -v t_run0, so world y = -v_c * master time on every frame
    s['dy'] = -P['v_c'] * s['t0'] - b.y_target(0.0) if s['name'].startswith('W') else -P['v_c'] * s['t0']

# ------------------------------------------------------------------------------------------------ scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
sc = bpy.context.scene
sc.render.fps = 120; sc.render.fps_base = 1.0
sc.frame_start = 0
def coll(name, parent=None):
    c = bpy.data.collections.new(name); (parent or sc.collection).children.link(c); return c
C_RIG = coll('RIG'); C_ST = {s: coll(f'Stage_{s}') for s in ('43', '41', '42', '34', '32')}; C_AUX = coll('AUX')

def empty(name, c, size=0.2):
    e = bpy.data.objects.new(name, None); e.empty_display_size = size; c.objects.link(e)
    e.rotation_mode = 'QUATERNION'; return e

RW = empty('RIG_WORLD', C_RIG, 0.5)
RG = {g: empty('RIG_' + g, C_RIG) for g in rig.order}

# stage tint: robot = group colours, then toward Miami Blue (#0DA8BF) for the car
MIAMI = np.array([0.0080, 0.391, 0.521])
def stage_color(g, s):
    base = np.array(rig.colors.get(g, [0.5, 0.5, 0.5]), float)
    k = {'43': 0.0, '41': 0.35, '42': 0.55, '34': 0.75, '32': 1.0}[s]
    if g.startswith(('FWHEEL', 'RWHEEL')): return (0.02, 0.02, 0.02, 1)
    c = (1 - k) * base + k * MIAMI
    return (float(c[0]), float(c[1]), float(c[2]), 1.0)

def box_mesh(name, lo, hi):
    me = bpy.data.meshes.new(name)
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f); me.update(); return me

def disc_mesh(name, hub, axle, r, w, n=32):
    axle = np.asarray(axle) / np.linalg.norm(axle)
    a = np.cross(axle, [0, 0, 1.0]); a = a / np.linalg.norm(a) if np.linalg.norm(a) > 1e-6 else np.array([0, 1.0, 0])
    b = np.cross(axle, a)
    v = []
    for side in (-0.5, 0.5):
        for k in range(n):
            th = 2 * math.pi * k / n
            v.append(tuple(hub + side * w * axle + r * (math.cos(th) * a + math.sin(th) * b)))
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    # one spoke bar so a spin would be visible
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update(); return me

parts = {}
for s, C in C_ST.items():
    for g in rig.order:
        lo, hi = rig.bbox[g]
        o = bpy.data.objects.new(f'S{s}_{g}', box_mesh(f'S{s}_{g}', lo, hi)); C.objects.link(o)
        o.parent = RG[g]; o.matrix_parent_inverse = Matrix.Identity(4)
        o.color = stage_color(g, s); o['chain_mw'] = [list(r) for r in np.eye(4)]; o['group'] = g; o['stage'] = s
        o['fade'] = 1.0
        parts[(s, g, 'box')] = o
        if g in rig.wheel:
            d = rig.wheel[g]
            ow = bpy.data.objects.new(f'S{s}_{g}_tyre', disc_mesh(f'S{s}_{g}_tyre', d['hub'], d['axle'], d['r'], d['width']))
            C.objects.link(ow); ow.parent = RG[g]; ow.matrix_parent_inverse = Matrix.Identity(4)
            ow.color = (0.03, 0.03, 0.03, 1); ow['group'] = g; ow['stage'] = s; ow['fade'] = 1.0
            parts[(s, g, 'tyre')] = ow
            o.hide_render = True; o.hide_viewport = False      # the wheel group's box is replaced by the disc in renders

# ------------------------------------------------------------------------------------------------ keys
def to_matrix(M):
    return Matrix([list(map(float, r)) for r in M])

frames_info = []
vis_keys = []           # (frame, stage, on)
centroid_track = []
for s in segs:
    b = s['b']; n = s.get('n', len(b.times))
    f0 = int(round(s['t0'] * fc.FPS))
    for i in range(n):
        M = b.Ms[i]; f = f0 + i
        T = np.eye(4); T[1, 3] = s['dy']
        c = T[:3, :3] @ rig.centroid(M) + T[:3, 3]
        root = Matrix.Translation((float(c[0]), float(c[1]), 0.0))
        RW.matrix_world = root; RW.keyframe_insert('location', frame=f); RW.keyframe_insert('rotation_quaternion', frame=f)
        for g in rig.order:
            e = RG[g]; e.matrix_world = to_matrix(T @ M[g])
            e.keyframe_insert('location', frame=f); e.keyframe_insert('rotation_quaternion', frame=f)
        centroid_track.append((f, float(c[0]), float(c[1]), float(c[2])))
    # stage visibility for this segment
    if s['name'].startswith('W'):
        h = 0.5 * fc.SHOT
        mt = {k: s['t0'] + v for k, v in b.meet_t.items()}
        iv = {'43': (s['t0'], mt['43>41'] + h), '41': (mt['43>41'] - h, mt['41>42'] + h), '42': (mt['41>42'] - h, mt['42>34'] + h),
              '34': (mt['42>34'] - h, mt['34>32'] + h), '32': (mt['34>32'] - h, s['t0'] + b.T + 1.0 / fc.FPS)}
    else:
        iv = {'43': (s['t0'], s['t0'] + b.T + 1.0 / fc.FPS)}
    s['intervals'] = iv
    for st, (a, z) in iv.items(): vis_keys.append((a * fc.FPS, st, True)); vis_keys.append((z * fc.FPS, st, False))

def all_fcurves(action):
    try:
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags: out += list(cb.fcurves)
        if out: return out
    except Exception: pass
    return list(getattr(action, 'fcurves', []))

for o in [RW] + list(RG.values()):
    for fcv in all_fcurves(o.animation_data.action):
        for kp in fcv.keyframe_points: kp.interpolation = 'LINEAR'

# visibility: every object hidden at frame -1, then CONSTANT on/off keys per interval (fade 1/0 + hide flags)
all_frames_vis = sorted(set(round(k[0], 4) for k in vis_keys))
for (s, g, kind), o in parts.items():
    def setvis(fr, on):
        o['fade'] = 1.0 if on else 0.0; o.keyframe_insert('["fade"]', frame=fr)
        hr = (not on) or (kind == 'box' and g in rig.wheel)
        o.hide_render = hr; o.keyframe_insert('hide_render', frame=fr)
        o.hide_viewport = not on; o.keyframe_insert('hide_viewport', frame=fr)
    setvis(-1, False)
    ivs = sorted(seg['intervals'][s] for seg in segs if s in seg['intervals'])
    merged = []
    for a, z in ivs:                      # union: back-to-back segments (RUN -> W_L) must not hide the robot
        if merged and a <= merged[-1][1] + 1e-9: merged[-1][1] = max(merged[-1][1], z)
        else: merged.append([a, z])
    for (a, z) in merged:
        setvis(a * fc.FPS - 0.0, True); setvis(z * fc.FPS, False)
    for fcv in all_fcurves(o.animation_data.action):
        for kp in fcv.keyframe_points: kp.interpolation = 'CONSTANT'

# ------------------------------------------------------------------------------------------------ aux: ground, ticks, centroid path
def add_box(name, lo, hi, col, c=C_AUX):
    o = bpy.data.objects.new(name, box_mesh(name, lo, hi)); c.objects.link(o); o.color = col; return o
y_min = min(ct[2] for ct in centroid_track) - 30; y_max = max(ct[2] for ct in centroid_track) + 30
add_box('GROUND_LINE', (-3.0, y_min, -0.04), (3.0, y_max, 0.0), (0.55, 0.55, 0.55, 1))
for k in range(int(y_min) // 2 * 2, int(y_max), 2):
    add_box(f'TICK_{k}', (-3.05, k, -0.03), (3.05, k + 0.25, 0.005), (0.15, 0.15, 0.15, 1))
for seg in segs:
    if not seg['name'].startswith('W'): continue
    f0 = int(round(seg['t0'] * fc.FPS)); f1 = f0 + len(seg['b'].times)
    pts = [ct for ct in centroid_track if f0 <= ct[0] < f1]
    cu = bpy.data.curves.new('CENTROID_PATH_' + seg['name'], 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.03
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, ct in zip(sp.points, pts): p.co = (ct[1] + 1.2, ct[2], ct[3], 1.0)     # drawn 1.2 m to the side (camera +X)
    ob = bpy.data.objects.new('CENTROID_PATH_' + seg['name'], cu); C_AUX.objects.link(ob); ob.color = (0.9, 0.05, 0.05, 1)
    mk = bpy.data.objects.new('CENTROID_' + seg['name'], None); C_AUX.objects.link(mk)

sc.frame_end = int(round((segs[-1]['t0'] + segs[-1]['b'].T) * fc.FPS))

# ------------------------------------------------------------------------------------------------ read back + save
meta = dict(variant=VARIANT, z_td=Z_TD, params={k: (v if not isinstance(v, dict) else v) for k, v in P.items()},
            run_pose=rig.run_pose_meta, key_R_deg=fc.KEY_R, contacts=CONTACTS, H=rig.H, S=rig.S, segments=[],
            approach=dict(V1=fc.APP_V1, K=fc.APP_K, T=fc.APP_T), ease_eps=fc.EASE_EPS, leg_clear=fc.LEG_CLEAR,
            key_clear=fc.KEY_CLEAR, lead_clear=fc.LEAD_CLEAR, swing_lift=fc.SWING_LIFT)
dg = bpy.context.evaluated_depsgraph_get()
for seg in segs:
    b = seg['b']; n = seg.get('n', len(b.times)); f0 = int(round(seg['t0'] * fc.FPS))
    Wg = np.zeros((n, len(rig.order), 4, 4)); Rt = np.zeros((n, 4, 4))
    for i in range(n):
        sc.frame_set(f0 + i)
        Rt[i] = np.array(RW.matrix_world)
        for j, g in enumerate(rig.order): Wg[i, j] = np.array(RG[g].matrix_world)
    info = dict(name=seg['name'], t0=seg['t0'], frame0=f0, n=n, dy=seg['dy'], intervals={k: [v[0] - seg['t0'], v[1] - seg['t0']] for k, v in seg['intervals'].items()})
    if seg['name'].startswith('W'):
        info.update(push=b.push, k_index=b.k_index, t_run0=b.t_run0, events=b.ev, switch_t=b.switch_t, plan=b.plan, c_car=b.c_car,
                    z0=b.z0, z_td=b.z_td, D=b.D, meet_t=b.meet_t, key_t=b.key_t, car_key=b.car_key,
                    rear_contact_emergent=b.rear_contact_emergent, final_leg_fixes=b.final_leg_fixes,
                    wheel_contact=b.wheel_contact, key_leg_offsets_deg=fc.key_leg_offsets(b.c_fs), key_R_deg=fc.KEY_R,
                    knee_fold_deg={k: math.degrees(v) for k, v in b.kbump.items()},
                    lead_bump_deg={k: math.degrees(v) for k, v in b.lead_bump.items()}, ps_scale=b.ps_scale,
                    c_fs=b.c_fs, t_f_planned=b.t_f, t_r_planned=b.t_r_plan, shared_window=(seg['name'] == 'W_R'),
                    corr_max_deg={g: float(np.degrees(np.abs(c).max())) for g, c in b.corr.items()},
                    corr_fail={g: int((~o).sum()) for g, o in b.corr_ok.items()})
        np.savez_compressed(os.path.join(OUT, f'samples_{seg["name"]}_{VARIANT}.npz'), times=b.times[:n], W=Wg, root=Rt,
                            corr=np.array([b.corr[g] for g in sorted(b.corr)]), corr_names=np.array(sorted(b.corr)),
                            z_target=np.array([b.z_target(t) for t in b.times[:n]]))
    else:
        np.savez_compressed(os.path.join(OUT, f'samples_{seg["name"]}_{VARIANT}.npz'), times=b.times[:n], W=Wg, root=Rt)
    meta['segments'].append(info)

def jsonable(o):
    if isinstance(o, dict): return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [jsonable(v) for v in o]
    if isinstance(o, (np.floating, np.integer)): return o.item()
    if isinstance(o, np.ndarray): return o.tolist()
    return o
json.dump(jsonable(meta), open(os.path.join(OUT, f'master_p1_{VARIANT}.json'), 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f'car_master_p1_{VARIANT}.blend'), compress=True)
print('P1 MASTER OK', VARIANT, 'frames', sc.frame_end, 'segments', [(s['name'], s['t0']) for s in segs])
