"""extract_chain.py (lambo_p10) - read the chain's LAB blend once and dump everything the game master needs to numpy.

Blender -b --factory-startup <chain_dir>/plan_final/TransformerChain_car_lab_p3.blend --python extract_chain.py -- <out.npz>

The lab blend (07_chain/car/<fix>/plan_final) is in chain units (car length L32 = 0.9814), 24 fps, lab frame = fold_a frame - 90
(robot key lab 11 = f101, car key lab 94 = f184). Its RIG_WORLD is static; RIG_TORSO carries the fitted (re-centred, not
physical) body motion; the parts are parented to RIG_<group> empties and carry their own part motion (location / rotation /
scale / delta_location keys), the constant `fade` keys and `hide_render` keys.

Dumped on a lab-time grid (step 1/8 lab frame, lab 1 .. 103):
  G_world[s, g]   world matrix of every RIG_<group> empty (chain units)
  M_local[s, m]   part matrix relative to its group empty (= group_world^-1 @ part_world), so a part follows a re-posed group
  vis[s, m]       fade >= 0.5 and not hide_render (the exporter's visibility rule, char_pipeline.md `sample`)
plus every part's local vertices (float32), its stage, group, material, rest_mw / chain_mw and matrix_parent_inverse.
"""
import bpy, sys, json, os
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0]
STEP = 0.125
sc = bpy.context.scene
assert abs(sc.render.fps / sc.render.fps_base - 24.0) < 1e-6, 'lab blend is not 24 fps'
L0, L1 = 1.0, 103.0
grid = np.arange(L0, L1 + 1e-9, STEP)

rig = sorted([o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.startswith('RIG_')], key=lambda o: o.name)
gnames = [o.name[4:] for o in rig]
parts = sorted([o for o in bpy.data.objects if o.type == 'MESH' and o.get('stage') is not None], key=lambda o: o.name)
pnames = [o.name for o in parts]
gidx = {n: i for i, n in enumerate(gnames)}
pg = np.array([gidx[o.parent.name[4:]] for o in parts], np.int32)
stage = np.array([int(o['stage']) for o in parts], np.int32)
mat = [o.material_slots[0].material.name if o.material_slots and o.material_slots[0].material else '' for o in parts]
mpi = np.array([np.array(o.matrix_parent_inverse) for o in parts], np.float64)
rest_mw = np.array([np.array(o['rest_mw']).reshape(4, 4) for o in parts], np.float64)
chain_mw = np.array([np.array(o['chain_mw']).reshape(4, 4) for o in parts], np.float64)
verts = [np.array([v.co[:] for v in o.data.vertices], np.float32) for o in parts]
nv = np.array([len(v) for v in verts], np.int64)
voff = np.concatenate([[0], np.cumsum(nv)])
V = np.concatenate(verts)
area = np.zeros(len(parts)); acen = np.zeros((len(parts), 3))
for j, o in enumerate(parts):
    me = o.data; me.calc_loop_triangles(); nt = len(me.loop_triangles)
    tri = np.empty(nt * 3, np.int64); me.loop_triangles.foreach_get('vertices', tri); tri = tri.reshape(-1, 3)
    co = verts[j].astype(np.float64); a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1); A = float(ar.sum())
    area[j] = A; acen[j] = ((a + b + c) / 3.0 * ar[:, None]).sum(0) / A if A > 0 else co.mean(0)
gpar = np.array([gidx[o.parent.name[4:]] if o.parent else -1 for o in rig], np.int32)

S = len(grid); NG = len(rig); NP = len(parts)
G_world = np.zeros((S, NG, 4, 4), np.float64)
M_local = np.zeros((S, NP, 4, 4), np.float32)
vis = np.zeros((S, NP), bool)
fade = np.zeros((S, NP), np.float32)
for s, L in enumerate(grid):
    f = int(np.floor(L)); sub = float(L - f)
    sc.frame_set(f, subframe=sub)
    GW = [np.array(o.matrix_world) for o in rig]
    G_world[s] = GW
    for j, o in enumerate(parts):
        PW = np.array(o.matrix_world)
        M_local[s, j] = np.linalg.solve(GW[pg[j]], PW)
        fa = float(o.get('fade', 0.0)); fade[s, j] = fa
        vis[s, j] = (fa >= 0.5) and not o.hide_render
    if s % 100 == 0:
        print('extract', s, '/', S, flush=True)

# stage visibility must be uniform per stage (exporter assert)
for st in np.unique(stage):
    m = stage == st
    bad = np.any(vis[:, m] != vis[:, m][:, :1], axis=1)
    if bad.any():
        print('WARN stage', st, 'mixed visibility at', int(bad.sum()), 'samples, first lab', float(grid[bad][0]))
timing = {}
pt = os.path.join(os.path.dirname(bpy.data.filepath), 'plan_timing.json')
if os.path.exists(pt):
    timing = json.load(open(pt))
np.savez_compressed(OUT, grid=grid, gnames=np.array(gnames), gpar=gpar, pnames=np.array(pnames), pg=pg, stage=stage,
                    mat=np.array(mat), mpi=mpi, area=area, acen=acen, rest_mw=rest_mw, chain_mw=chain_mw, V=V, voff=voff, G_world=G_world,
                    M_local=M_local, vis=vis, fade=fade, timing=json.dumps(timing), src=bpy.data.filepath)
print('WROTE', OUT, 'samples', S, 'groups', NG, 'parts', NP, 'verts', len(V))
