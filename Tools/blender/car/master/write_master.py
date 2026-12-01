"""write_master.py (lambo_p10) - writes the car GAME master blend from the numpy timeline (car_master.py).

Blender -b --factory-startup <chain_dir>/plan_final/TransformerChain_car_lab_p3.blend --python write_master.py -- <timeline.npz> <out.blend>

Layout (as the jet's game master, char_pipeline.md 0.3): collection RIG with RIG_WORLD (location = the root on the ground under
the bridged visible centroid, scale H, no rotation) and one RIG_<group> empty per rig group (local transform keyed per 120 fps
frame); five stage collections Stage_43/41/42/34/32 whose parts keep `chain_mw`, `rest_mw`, `stage` and carry `fade`
keys (1 shown / 0 hidden; round 7: a LINEAR fade over each 1/24 s swap overlap from the timeline's `fade`, round 8: the hand-over
form, incoming 0 -> 1 while the outgoing stays 1, then outgoing 1 -> 0; constant 0/1 keys on an older timeline) plus constant hide_render keys (hidden only where fade is 0). Parts: parent =
their RIG_<group>, matrix_parent_inverse = identity, matrix_basis keyed (the chain's part motion). Scene 120 fps, frame 0 = 0 s;
timeline markers name the segments (RUN_L, A_FoldDrive_L, A_CarPose_L, RUN_R, A_FoldDrive_R, A_CarPose_R, A_UnfoldRun, ...).
The lab blend is opened read-only and saved under a new name; the chain dir is never written."""
import bpy, sys, json
import numpy as np
argv = sys.argv[sys.argv.index('--') + 1:]
TL, OUT = argv[0], argv[1]
d = np.load(TL, allow_pickle=False)
meta = json.loads(str(d['meta']))
root, Gt, Gq, Pt, Pq, Ps, vis = d['root'], d['Gt'], d['Gq'], d['Pt'], d['Pq'], d['Ps'], d['vis']
gnames = [str(x) for x in d['gnames']]; pnames = [str(x) for x in d['pnames']]
FADE = d['fade'] if 'fade' in d.files else None
N = len(root); H = float(meta['H'])
sc = bpy.context.scene
sc.render.fps = 120; sc.render.fps_base = 1.0
sc.frame_start = 0; sc.frame_end = N - 1
# collections: rename stage collections, drop the lab's cameras / lights / originals
REN = {'CarRobot_Seg': 'Stage_43', 'CarMid1_Seg': 'Stage_41', 'CarMid2_Seg': 'Stage_42', 'CarMid3_Seg': 'Stage_34', 'Car_Seg': 'Stage_32'}
for a, b in REN.items():
    if a in bpy.data.collections:
        bpy.data.collections[a].name = b
for cname in ('Originals', 'CAMS', 'ENV', 'FX', 'Collection'):
    c = bpy.data.collections.get(cname)
    if c:
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(c)
for o in list(bpy.data.objects):
    if o.animation_data:
        o.animation_data_clear()
frames = np.arange(N, dtype=np.float64)


def hemi(Q):
    """fold9 (recheck9 minor 4: a part flashed white for a frame at quarter speed, fold k81-82 and four keys of each unfold):
    q and -q are the same rotation, but LINEAR keys between a q and a -q pass through ~0 (a wild sub-frame turn that the
    1/120 s motion-blur shutter draws as a smear). Every rotation track is made hemisphere-continuous key to key; the poses at
    the 120 fps keys are unchanged (the exporter samples them), only the sub-frame interpolation is fixed"""
    Q = np.array(Q, float, copy=True)
    for k in range(1, len(Q)):
        flip = np.sum(Q[k] * Q[k - 1], -1) < 0
        Q[k][flip] *= -1
    return Q


Gq = hemi(Gq); Pq = hemi(Pq)


def put(o, path, idx, vals, interp='LINEAR'):
    if o.animation_data is None:
        o.animation_data_create()
    if o.animation_data.action is None:
        o.animation_data.action = bpy.data.actions.new(o.name + '_master')
    act = o.animation_data.action
    fc = act.fcurve_ensure_for_datablock(o, path, index=idx)
    kp = fc.keyframe_points
    kp.add(len(vals))
    co = np.empty(2 * len(vals)); co[0::2] = vals[:, 0]; co[1::2] = vals[:, 1]
    kp.foreach_set('co', co)
    ip = {'LINEAR': 1, 'CONSTANT': 0}[interp]
    kp.foreach_set('interpolation', [ip] * len(vals))
    fc.update()


def key_series(o, path, arr, interp='LINEAR', keep=None):
    """arr (N, dim): keys only where the value changes (plus neighbours) to keep the file small"""
    arr = np.asarray(arr, float)
    if arr.ndim == 1:
        arr = arr[:, None]
    for i in range(arr.shape[1]):
        v = arr[:, i]
        ch = np.ones(N, bool)
        if N > 2:
            same = np.isclose(v[1:-1], v[:-2], atol=1e-9) & np.isclose(v[1:-1], v[2:], atol=1e-9)
            ch[1:-1] = ~same
        if keep is not None:
            ch &= keep
            ch[np.where(keep)[0][[0, -1]]] = True if keep.any() else ch[0]
        f = np.where(ch)[0]
        put(o, path, i, np.stack([frames[f], v[f]], 1), interp)


W = bpy.data.objects['RIG_WORLD']
W.rotation_mode = 'QUATERNION'
key_series(W, 'location', root)
W.scale = (H, H, H)
if meta.get('preview') and 'spin' in d.files:
    # preview only: wheels roll (the game spins them at runtime); positive spin rolls the car forward (-Y)
    spin = d['spin']
    def qmul(a, b):
        w1, x1, y1, z1 = a.T; w2, x2, y2, z2 = b.T
        return np.stack([w1*w2-x1*x2-y1*y2-z1*z2, w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2], 1)
    Gq = Gq.copy()
    for w, ax in meta['axle'].items():
        gi = gnames.index(w); ax = np.array(ax) * meta['spin_sign'][w]
        ang = spin
        q = np.stack([np.cos(ang / 2), *(np.sin(ang / 2)[None, :] * ax[:, None])], 1)
        Gq[:, gi] = qmul(Gq[:, gi], q)
        # hemisphere continuity
        for k in range(1, N):
            if np.dot(Gq[k, gi], Gq[k - 1, gi]) < 0:
                Gq[k:, gi] *= -1
for gi, g in enumerate(gnames):
    if g == 'WORLD':
        continue
    o = bpy.data.objects['RIG_' + g]
    o.rotation_mode = 'QUATERNION'
    o.matrix_parent_inverse.identity()
    key_series(o, 'location', Gt[:, gi])
    key_series(o, 'rotation_quaternion', Gq[:, gi])
for j, pn in enumerate(pnames):
    o = bpy.data.objects[pn]
    o.rotation_mode = 'QUATERNION'; o.matrix_parent_inverse.identity()
    o.delta_location = (0, 0, 0); o.delta_rotation_quaternion = (1, 0, 0, 0); o.delta_scale = (1, 1, 1)
    vj = vis[:, j]
    # key the transform only around the frames where the part is shown (plus one each side); hold elsewhere
    show = vj.copy(); show[1:] |= vj[:-1]; show[:-1] |= vj[1:]
    if not show.any():
        show[0] = True
    key_series(o, 'location', Pt[:, j], keep=show)
    key_series(o, 'rotation_quaternion', Pq[:, j], keep=show)
    key_series(o, 'scale', Ps[:, j], keep=show)
    if FADE is not None:            # round 7: the swap cross-fade (car_master.swap_fades), linear between the 120 fps keys
        key_series(o, '["fade"]', FADE[:, j].astype(float), 'LINEAR')
    else:
        key_series(o, '["fade"]', vj.astype(float), 'CONSTANT')
    key_series(o, 'hide_render', (~vj).astype(float), 'CONSTANT')
    key_series(o, 'hide_viewport', (~vj).astype(float), 'CONSTANT')
for m in meta['markers']:
    sc.timeline_markers.new(m['name'], frame=int(m['frame']))
sc['lambo_p10'] = json.dumps({k: v for k, v in meta.items() if k != 'markers'})[:60000]
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print('WROTE', OUT, 'frames', N, 'markers', [(m['name'], m['frame']) for m in meta['markers']])
