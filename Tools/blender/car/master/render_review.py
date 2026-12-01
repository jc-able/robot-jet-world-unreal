"""render_review.py (lambo_p10) - review renders of the car master / preview (EEVEE, 960x540), a ground grid and a road line,
the car's real (packed Tripo) materials, the landing sparks (round 7: a hot yellow core + an orange halo per spark, stretched along its velocity) when a
sparks json is given.

Blender -b --factory-startup <blend> --python render_review.py -- <out_dir> <tag> <f0> <f1> <cam>[,<cam>...] [step] [sparks.json]
cams: chase (3/4 behind and above like the game: arm 1400 x s, height 480 x s, s = H/8), side, front.
The cameras follow the root on the road plane (x, y) and, D57, the body's height (z): <work>/cam_track.json (car_master.cam_track,
the visible centroid z per frame, found next to the sparks json or given as the 8th argument) smoothed by a critically damped
spring like a game camera (omega 9 rad/s) and kept within 0.5 m of the body, so the model never leaves the frame through the
jump and the landing is framed. Round 7: over the track's `fall` windows the camera HOLDS its height (look target on the body,
1.6 m leash), so the falling car drops through the frame; P10_CAM_PIN=1 = the D57 camera. Without a track the cameras stay on the road plane (z 0) as before.
Motion blur (D57, as the game): EEVEE motion blur, shutter 1/120 s (= 180 deg at 60 fps) whatever the render step.
step 5 = real speed at 24 fps, step 1 = every 120 fps frame (encoded at 30 fps = quarter speed).
Writes <out_dir>/<tag>_<cam>/#####.png (the caller encodes and deletes them)."""
import bpy, sys, math, os, json
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index('--') + 1:]
OUT, TAG, F0, F1, CAMS = argv[0], argv[1], int(argv[2]), int(argv[3]), argv[4].split(',')
STEP = int(argv[5]) if len(argv) > 5 else 5
SPARKS = argv[6] if len(argv) > 6 and argv[6] else None
CAMTRACK = argv[7] if len(argv) > 7 and argv[7] else (os.path.join(os.path.dirname(SPARKS), 'cam_track.json') if SPARKS else None)
sc = bpy.context.scene
H = bpy.data.objects['RIG_WORLD'].scale[0]
s = H / 8.0
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        sc.render.engine = eng; break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 540, 100
sc.render.image_settings.file_format = 'PNG'
sc.render.film_transparent = False
try:
    sc.eevee.taa_render_samples = 16
except Exception:
    pass
# D57: motion blur as the game shows it - a 1/120 s shutter (180 deg at 60 fps), in scene frames (the scene runs at 120 fps)
fps = sc.render.fps / sc.render.fps_base
try:
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = fps / 120.0
except Exception as e:
    print('MOTION BLUR (render) failed', e, flush=True)
for attr, val in (('use_motion_blur', True), ('motion_blur_shutter', fps / 120.0), ('motion_blur_steps', 1), ('motion_blur_position', 'CENTER')):
    try:
        if hasattr(sc.eevee, attr):
            setattr(sc.eevee, attr, val)
    except Exception:
        pass
print('MOTION BLUR', getattr(sc.render, 'use_motion_blur', None), 'shutter', getattr(sc.render, 'motion_blur_shutter', None), 'fps', fps, flush=True)
vt = [i.identifier for i in sc.view_settings.bl_rna.properties['view_transform'].enum_items]
sc.view_settings.view_transform = 'AgX' if 'AgX' in vt else 'Filmic'
# ---------------------------------------------------------------- world + lights
w = sc.world or bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.62, 0.70, 0.80, 1); bg.inputs[1].default_value = 0.9
sun = bpy.data.objects.new('SUN', bpy.data.lights.new('SUN', 'SUN'))
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
sc.collection.objects.link(sun)
# ---------------------------------------------------------------- ground grid + road lines along -Y
W = bpy.data.objects['RIG_WORLD']


def fcurves(idd):
    out = []
    ad = idd.animation_data
    if not ad or not ad.action:
        return out
    for layer in ad.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


ys = [fc for fc in fcurves(W) if fc.data_path == 'location' and fc.array_index == 1][0]
yk = [k.co for k in ys.keyframe_points if F0 - 10 <= k.co[0] <= F1 + 10] or [k.co for k in ys.keyframe_points]
y_lo = min(c[1] for c in yk) - 60; y_hi = max(c[1] for c in yk) + 60
L = y_hi - y_lo; yc = 0.5 * (y_lo + y_hi)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, yc, 0))
gp = bpy.context.active_object; gp.name = 'GROUND'; gp.scale = (80, L, 1)
gm = bpy.data.materials.new('GRID'); gm.use_nodes = True
nt = gm.node_tree; N = nt.nodes; Lk = nt.links
bsdf = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Object'], sep.inputs[0])


def line(axis_out, scale, width):
    m1 = N.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; m1.inputs[1].default_value = scale
    Lk.new(axis_out, m1.inputs[0])
    fr = N.new('ShaderNodeMath'); fr.operation = 'PINGPONG'; fr.inputs[1].default_value = 0.5; Lk.new(m1.outputs[0], fr.inputs[0])
    lt = N.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = width; Lk.new(fr.outputs[0], lt.inputs[0])
    return lt.outputs[0]


gx = line(sep.outputs['X'], 80.0, 0.02); gy = line(sep.outputs['Y'], L, 0.02)     # 1 m grid
mx = N.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; Lk.new(gx, mx.inputs[0]); Lk.new(gy, mx.inputs[1])
mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
mix.inputs['A'].default_value = (0.28, 0.29, 0.30, 1); mix.inputs['B'].default_value = (0.12, 0.12, 0.13, 1)
Lk.new(mx.outputs[0], mix.inputs['Factor']); Lk.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.85
gp.data.materials.append(gm)
rm = bpy.data.materials.new('ROAD'); rm.use_nodes = True
rb = next(n for n in rm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); rb.inputs['Base Color'].default_value = (0.95, 0.92, 0.75, 1)
for i in range(int(L // 6)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(2.2, y_lo + 6 * i, 0.004))
    d = bpy.context.active_object; d.scale = (0.15, 3.0, 1); d.data.materials.append(rm); d.name = f'ROAD_{i:03d}'
for side_x in (-3.2, 3.2):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(side_x * 1.6, yc, 0.003))
    d = bpy.context.active_object; d.scale = (0.12, L, 1); d.data.materials.append(rm)
# ---------------------------------------------------------------- sparks: emissive streaks keyed per 120 fps frame
if SPARKS and os.path.exists(SPARKS):
    SP = json.load(open(SPARKS))
    # round 7 (recheck7 minor: the EEVEE sparks read as flat cream rectangles, a little like confetti): a hot yellow core and an
    # orange halo, both fading toward their silhouette (Layer Weight 'Facing'), so each spark reads as a glowing streak (AgX keeps
    # the hue at these strengths; strength 22 went cream), thinner and stretched along its velocity. The game uses its own FX.
    def spark_mat(name, col, strength, edge_pow, alpha):
        m = bpy.data.materials.new(name); m.use_nodes = True
        sn = m.node_tree.nodes; sl = m.node_tree.links
        for n_ in list(sn):
            if n_.type != 'OUTPUT_MATERIAL':
                sn.remove(n_)
        em = sn.new('ShaderNodeEmission'); em.inputs['Color'].default_value = col; em.inputs['Strength'].default_value = strength
        tr = sn.new('ShaderNodeBsdfTransparent'); lw = sn.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
        inv = sn.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        sl.new(lw.outputs['Facing'], inv.inputs[1])
        pw = sn.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = edge_pow; sl.new(inv.outputs[0], pw.inputs[0])
        mu = sn.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = alpha; sl.new(pw.outputs[0], mu.inputs[0])
        mx = sn.new('ShaderNodeMixShader'); sl.new(mu.outputs[0], mx.inputs['Fac']); sl.new(tr.outputs[0], mx.inputs[1]); sl.new(em.outputs[0], mx.inputs[2])
        sl.new(mx.outputs[0], next(n_ for n_ in sn if n_.type == 'OUTPUT_MATERIAL').inputs['Surface'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        return m
    def _env4(name, dflt):
        v = [float(x) for x in os.environ.get(name, dflt).split(',')]
        return (v[0], v[1], v[2], 1.0), v[3]
    cc, cs = _env4('P10_SPARK_CORE', '1.0,0.42,0.06,4.0'); hc, hs = _env4('P10_SPARK_HALO', '1.0,0.22,0.02,1.6')
    sm = spark_mat('SPARK', cc, cs, 0.6, 1.0)           # core: hot yellow-orange (AgX keeps the hue below ~5)
    hm = spark_mat('SPARK_HALO', hc, hs, 2.0, 0.5)      # halo: orange glow, soft edge
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1.0, depth=1.0, location=(0, 0, -50))
    proto = bpy.context.active_object; proto.data.materials.append(sm); proto.name = 'SPARK_proto'
    proto.hide_render = True
    mesh = proto.data
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=1.0, location=(0, 0, -50))
    hproto = bpy.context.active_object; hproto.data.materials.append(hm); hproto.name = 'SPARK_halo_proto'
    hproto.hide_render = True
    hmesh = hproto.data
    for i, spk in enumerate(SP):
        if not spk['keys']:
            continue
        f_first = spk['keys'][0][0]; f_last = spk['keys'][-1][0]
        rad = 0.012 * spk['size']
        rows = []
        for kk in spk['keys']:
            f, x, y, z, vx, vy, vz = kk
            vel = Vector((vx, vy, vz)); sp = vel.length
            q = Vector((0, 0, 1)).rotation_difference(vel.normalized() if sp > 1e-6 else Vector((0, 0, 1)))
            age = (f - f_first) / max(spk['life_f'], 1)
            ln = max(0.10, min(sp / 14.0, 1.2)) * (1.0 - 0.5 * age)
            r = rad * (1.0 - 0.7 * age)
            rows.append((f, (x, y, z), q, (r, r, ln)))
        for nm_, me_, sc_ in ((f'SPARK_{i:03d}', mesh, (1.0, 1.0, 1.0)), (f'SPARKH_{i:03d}', hmesh, (3.2, 3.2, 0.62))):
            o = bpy.data.objects.new(nm_, me_); sc.collection.objects.link(o)
            o.rotation_mode = 'QUATERNION'
            o.animation_data_create(); act = bpy.data.actions.new(o.name); o.animation_data.action = act

            # invisible (scale 0) one frame before and after
            def put(path, idx, pts, o=o, act=act):
                fc = act.fcurve_ensure_for_datablock(o, path, index=idx)
                fc.keyframe_points.add(len(pts))
                co = []
                for p_ in pts:
                    co += [p_[0], p_[1]]
                fc.keyframe_points.foreach_set('co', co)
                fc.keyframe_points.foreach_set('interpolation', [1] * len(pts))
                fc.update()
            for a in range(3):
                put('location', a, [(r_[0], r_[1][a]) for r_ in rows])
                put('scale', a, [(f_first - 1, 0.0)] + [(r_[0], r_[3][a] * sc_[a]) for r_ in rows] + [(f_last + 1, 0.0)])
            for a in range(4):
                put('rotation_quaternion', a, [(r_[0], r_[2][a]) for r_ in rows])
    # optional bloom (P10_GLARE=1): the compositor glare also streaks the car's speculars, so it is off by default
    try:
        if not os.environ.get('P10_GLARE'):
            raise RuntimeError('off')
        ng = bpy.data.node_groups.new('COMP', 'CompositorNodeTree')
        sc.compositing_node_group = ng
        rl = ng.nodes.new('CompositorNodeRLayers')
        gl = ng.nodes.new('CompositorNodeGlare')
        for attr, val in (('glare_type', 'FOG_GLOW'), ('quality', 'MEDIUM')):
            try:
                setattr(gl, attr, val)
            except Exception:
                pass
        try:
            gl.inputs['Threshold'].default_value = 12.0
            gl.inputs['Strength'].default_value = 0.6
        except Exception:
            pass
        ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        go = ng.nodes.new('NodeGroupOutput')
        ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], go.inputs[0])
        print('GLARE on', flush=True)
    except Exception as e:
        print('GLARE skipped', e, flush=True)
# ---------------------------------------------------------------- cameras following the root on the road plane
follow = bpy.data.objects.new('CAM_FOLLOW', None); sc.collection.objects.link(follow)
c = follow.constraints.new('COPY_LOCATION'); c.target = W; c.use_z = False


def cam(name, loc, look_at, lens=35):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 500
    o = bpy.data.objects.new(name, cd); sc.collection.objects.link(o); o.parent = follow; o.location = loc
    tgt = bpy.data.objects.new(name + '_T', None); sc.collection.objects.link(tgt); tgt.parent = LOOKP; tgt.location = look_at
    tc_ = o.constraints.new('TRACK_TO'); tc_.target = tgt; tc_.track_axis = 'TRACK_NEGATIVE_Z'; tc_.up_axis = 'UP_Y'
    return o


# D57: the follow empty's z = the smoothed body height minus LOOK_Z (the look targets sit LOOK_Z over the follow empty, so they
# look at the body); the camera offsets keep their old heights over the look height.
# Round 7 (recheck7: in the chase the 10 ft fall barely read, the camera pinned the falling car): the cameras and their look
# targets follow two heights. The look targets (CAM_LOOK) keep the D57 spring (omega 9, 0.5 m leash) on the body; the camera
# bodies (CAM_FOLLOW) HOLD their height over the track's `fall` windows (the complete car / robot falling), following the body down
# only once it is more than `fall_leash_m` (1.6 m) below, then settle back after touchdown on a softer spring (after_omega 4,
# the leash relaxing to 0.5 m over ~0.25 s). The camera tilts down after the falling car: it drops through the frame, the
# ground and the horizon rise, and the landing is framed with headroom.
LOOK_Z = 1.6
look = bpy.data.objects.new('CAM_LOOK', None); sc.collection.objects.link(look)
c2 = look.constraints.new('COPY_LOCATION'); c2.target = W; c2.use_z = False


def spring_track(bz, fall=(), leash_fall=1.6, om_after=4.0, hold=True):
    om0, lea0, dt = 9.0, 0.5, 1.0 / 120
    zs = bz[0]; vs = 0.0; out = []; zhold = None; last_end = None
    for f, z in enumerate(bz):
        w = next(((a, b) for (a, b) in fall if a <= f <= b), None) if hold else None
        if w is not None:
            if zhold is None:
                zhold = zs
            tgt, om, lea = zhold, om0, leash_fall
            last_end = w[1]
        else:
            zhold = None; tgt = z; om, lea = om0, lea0
            if last_end is not None:
                dtf = (f - last_end) * dt
                om = om_after if dtf < 0.6 else om0
                lea = lea0 + (leash_fall - lea0) * math.exp(-dtf / 0.25)
        vs += (om * om * (tgt - zs) - 2 * om * vs) * dt; zs += vs * dt
        if zs > z + lea or zs < z - lea:
            zs = min(max(zs, z - lea), z + lea); vs = 0.0 if w is None else min(vs, 0.0)
        out.append(zs)
    return out


def key_z(obj, name, zz):
    obj.animation_data_create(); fa = bpy.data.actions.new(name); obj.animation_data.action = fa
    fcz = fa.fcurve_ensure_for_datablock(obj, 'location', index=2)
    f_lo = max(F0 - 60, 0); f_hi = min(F1 + 60, len(zz) - 1)
    fcz.keyframe_points.add(f_hi - f_lo + 1)
    co = []
    for f in range(f_lo, f_hi + 1):
        co += [f, zz[f] - LOOK_Z]
    fcz.keyframe_points.foreach_set('co', co)
    fcz.keyframe_points.foreach_set('interpolation', [1] * (f_hi - f_lo + 1))
    fcz.update()
    return f_lo, f_hi


if CAMTRACK and os.path.exists(CAMTRACK):
    CT = json.load(open(CAMTRACK)); bz = CT['body_z']; FALL = [tuple(w) for w in CT.get('fall', [])]
    # round 8 (recheck7_b minor 5: the shadow entered the chase frame only ~0.25 s before touchdown): over a fall window the look
    # target aims FALL_AIM of the way from the body down to the body's landing height (eased in over 0.25 s, out over 0.3 s after
    # the window), so the road under the falling car and its shadow are in the frame from early in the fall and the drop reads
    FALL_AIM = float(os.environ.get('P10_FALL_AIM', '0.55'))
    bz_look = list(bz)
    if FALL_AIM > 0 and not os.environ.get('P10_CAM_PIN'):
        for (a, b) in FALL:
            a, b = int(a), int(b); zl_end = bz[min(b, len(bz) - 1)]
            for f in range(max(a, 0), min(b + 37, len(bz))):
                w = min(1.0, (f - a) / 30.0) if f <= b else max(0.0, 1.0 - (f - b) / 36.0)
                w = w * w * (3 - 2 * w)
                bz_look[f] = bz_look[f] - FALL_AIM * w * max(bz[f] - zl_end, 0.0)
    z_look0 = spring_track(bz)
    z_look = spring_track(bz_look)
    z_cam = spring_track(bz, FALL, float(CT.get('fall_leash_m', 1.6)), float(CT.get('after_omega', 4.0)),
                         hold=not os.environ.get('P10_CAM_PIN'))
    # the look target dips by LOOK_TILT x the camera's height over the body (only while the camera holds over a fall), so the
    # falling car stays near the frame's middle and the road it lands on is in view early (round 8: the deeper of this and the
    # FALL_AIM aim)
    LOOK_TILT = float(os.environ.get('P10_LOOK_TILT', '0.6'))
    z_look = [min(za, zl - LOOK_TILT * max(zc - zl - 0.5, 0.0)) for za, zl, zc in zip(z_look, z_look0, z_cam)]
    f_lo, f_hi = key_z(follow, 'CAM_FOLLOW_Z', z_cam); key_z(look, 'CAM_LOOK_Z', z_look)
    print('CAM TRACK', CAMTRACK, 'body z %.2f..%.2f' % (min(bz[f_lo:f_hi + 1]), max(bz[f_lo:f_hi + 1])), 'fall windows', FALL,
          'cam - body max %.2f m' % max(z_cam[f] - bz[f] for f in range(f_lo, f_hi + 1)), flush=True)
else:
    print('CAM TRACK none: cameras on the road plane', flush=True)
LOOKP = look
CAMOBJ = {
    'side': cam('CAM_side', (16.0, -1.0, LOOK_Z + 0.6), (0, -1.0, LOOK_Z + 0.2), 38),   # +X side, runs left -> right
    'front': cam('CAM_front', (2.5, -22.0, 2.3), (0, 0, 1.8), 50),
    'chase': cam('CAM_chase', (-0.35 * 14.0 * s, 14.0 * s * 0.94, 4.8 * s + 1.0), (0, -3.0, LOOK_Z), 30),
}
os.makedirs(OUT, exist_ok=True)
for cn in CAMS:
    sc.camera = CAMOBJ[cn]
    d = os.path.join(OUT, f'{TAG}_{cn}'); os.makedirs(d, exist_ok=True)
    i = 0
    for f in range(F0, F1 + 1, STEP):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(d, f'{i:05d}.png')
        bpy.ops.render.render(write_still=True)
        i += 1
    print('RENDERED', cn, i, 'frames', flush=True)
