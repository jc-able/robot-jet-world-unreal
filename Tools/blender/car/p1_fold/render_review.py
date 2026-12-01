"""P1 review renders of the box-proxy master (Workbench, orthographic side + front cameras that follow RIG_WORLD).
  Blender -b --factory-startup <proxy>/car_master_p1_<variant>.blend --python render_review.py -- <variant> <outdir>
Renders (PNG, small):
  strip_<W>/side_%03d.png, front_%03d.png : every 1/24 s of the clip, clip t = 0 (A_Run loop index k) .. car key + 4 frames
  mp4_<W>/f_%04d.png                       : real speed, 24 fps, 960x540 side view, from the segment's run lead-in to the hold end
and frames.json with the clip/master times, read by compose_review.py.
"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
argv = sys.argv[sys.argv.index('--') + 1:]
VARIANT, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
proxy_dir = os.path.dirname(bpy.data.filepath)
meta = json.load(open(os.path.join(proxy_dir, f'master_p1_{VARIANT}.json')))
seg = {s['name']: s for s in meta['segments']}
FPS = 120

try: sc.render.engine = 'BLENDER_WORKBENCH'
except TypeError: sc.render.engine = 'BLENDER_WORKBENCH_NEXT'
sh = sc.display.shading
sh.light = 'STUDIO'; sh.color_type = 'OBJECT'; sh.show_object_outline = True; sh.show_cavity = False
try: sh.background_type = 'VIEWPORT'; sh.background_color = (0.80, 0.76, 0.75)
except Exception: pass
w = bpy.data.worlds.new('W'); w.color = (0.80, 0.76, 0.75); sc.world = w
sc.render.film_transparent = False
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_percentage = 100

def cam(name, rot):
    cd = bpy.data.cameras.new(name); cd.type = 'ORTHO'; cd.ortho_scale = 10.0
    o = bpy.data.objects.new(name, cd); sc.collection.objects.link(o); o.rotation_euler = rot; return o
SIDE = cam('CAM_SIDE', (math.radians(90), 0, math.radians(90)))      # at +X looking -X: robot forward (-Y) to the left
FRONT = cam('CAM_FRONT', (math.radians(90), 0, 0))                   # at -Y looking +Y: the robot's front
RW = bpy.data.objects['RIG_WORLD']

def set_time(t_master):
    f = t_master * FPS; fi = int(math.floor(f + 1e-6)); sc.frame_set(fi, subframe=max(0.0, f - fi))
    return RW.matrix_world.translation.copy()

def shoot(path, camera, root, w, h, zc=2.55, scale=10.0):
    sc.camera = camera; camera.data.ortho_scale = scale
    if camera is SIDE: camera.location = (25.0, root.y, zc)
    else: camera.location = (root.x, root.y - 40.0, zc)
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

info = {}
for W in ('W_L', 'W_R'):
    s = seg[W]; t0 = s['t0']; ev = s['events']; t_end = ev['car_key'] + 4 / 24.0
    n = int(round(t_end * 24)) + 1
    d = os.path.join(OUT, f'strip_{W}'); os.makedirs(d, exist_ok=True)
    rows = []
    for k in range(n):
        tc = k / 24.0; root = set_time(t0 + tc)
        shoot(os.path.join(d, f'side_{k:03d}.png'), SIDE, root, 480, 300)
        shoot(os.path.join(d, f'front_{k:03d}.png'), FRONT, root, 480, 300)
        rows.append(dict(k=k, clip_t=tc, master_t=t0 + tc))
    # real-speed side video: from the start of the run before the window to the end of the hold
    run_name = 'RUN' if W == 'W_L' else 'RUN_R'
    ta = seg[run_name]['t0']; tb = t0 + ev['car_key'] + 0.5
    dm = os.path.join(OUT, f'mp4_{W}'); os.makedirs(dm, exist_ok=True)
    vf = []
    m = int(math.floor((tb - ta) * 24))
    for j in range(m + 1):
        tm = ta + j / 24.0; root = set_time(tm)
        shoot(os.path.join(dm, f'f_{j:04d}.png'), SIDE, root, 960, 540, scale=11.0)
        vf.append(dict(j=j, master_t=tm, clip_t=tm - t0))
    info[W] = dict(strip=rows, mp4=vf, events=ev, t0=t0, switch_t=s['switch_t'], push=s['push'])
json.dump(info, open(os.path.join(OUT, 'frames.json'), 'w'), indent=1)
print('RENDER OK')
