import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, os, json
sys.dont_write_bytecode = True
FD = f'{RJ_ROOT}/Tools/blender/car/p1_fold'; sys.path.insert(0, FD)
import numpy as np, fold_core as fc
rig = fc.Rig(); CC = fc.CC
meta = json.load(open('pd/master_p1_measured.json')); s = [x for x in meta['segments'] if x['name'] == 'W_L'][0]; ev = s['events']
d = np.load('pd/samples_W_L_measured.npz', allow_pickle=True); t = d['times']; n = len(t)
Ms = [{g: d['W'][i, j] for j, g in enumerate(rig.order)} for i in range(n)]
iv = {k: tuple(v) for k, v in s['intervals'].items()}; fs = ev['fold_start']; i_k = int(round(ev['car_key'] * 120))
# per stage: per group area-weighted centroid (in stage frame) + area
st = {}
for sname in ('43', '41', '42', '34', '32'):
    tr = np.load(os.path.join(CC, f'blockout/chain/fitdata/tris_{sname}.npz'))
    V, F, fp, names = tr['V'] * rig.S, tr['F'], tr['face_part'], [str(x) for x in tr['part_names']]
    if sname == '43':
        rj = json.load(open(os.path.join(CC, 'blockout/chain/fitdata/rig.json'))); idx = {x: i for i, x in enumerate(names)}
        grp = np.array([''] * len(names), dtype=object)
        for g in rig.order:
            for x in rj['groups'][g]: grp[idx[x]] = g
    else:
        lab = json.load(open(os.path.join(CC, f'blockout/chain/labels_{sname}.json'))); grp = np.array([lab.get(x, {}).get('group', '') for x in names], dtype=object)
    A = V[F[:, 1]] - V[F[:, 0]]; B = V[F[:, 2]] - V[F[:, 0]]; fa = 0.5 * np.linalg.norm(np.cross(A, B), axis=1); fcn = V[F].mean(1)
    pg = grp[fp]; st[sname] = {}
    for g in rig.order:
        m = pg == g
        if m.sum(): st[sname][g] = (float(fa[m].sum()), (fa[m, None] * fcn[m]).sum(0) / fa[m].sum())
def vc(i, sname):
    tot = 0; c = np.zeros(3)
    for g, (a, cg) in st[sname].items():
        Mi = Ms[i][g] if sname == '43' else Ms[i][g] @ np.linalg.inv(rig.stageW[sname][g])
        c += a * (Mi[:3, :3] @ cg + Mi[:3, 3]); tot += a
    return c / tot
rows = []
for i in range(0, i_k + 1):
    vis = [x for x, (a, z) in iv.items() if a - 1e-9 <= t[i] < z - 1e-9]
    cs = {x: vc(i, x) for x in vis}; cp = rig.centroid(Ms[i])
    rows.append((i, vis, cs, cp))
# jumps at swaps: difference between the two visible stage centroids during overlaps
for i, vis, cs, cp in rows:
    if len(vis) == 2 and abs((t[i] - fs) * 24 - round((t[i] - fs) * 24)) < 1e-6 or (len(vis) == 2 and i % 5 == 0):
        a, b = vis; dlt = cs[b] - cs[a]
        print(f't {t[i]:.3f} shot {(t[i]-fs)*24:5.2f} {a}->{b} centroid jump dx {100*dlt[0]:6.1f} dy(fwd -) {100*dlt[1]:6.1f} dz {100*dlt[2]:6.1f} cm')
# F1 on the newest visible stage's centroid, 0.25 s windows on the 1/24 grid
newest = lambda vis: sorted(vis, key=lambda x: ['43', '41', '42', '34', '32'].index(x))[-1]
cvis = np.array([r[2][newest(r[1])] for r in rows]); cpx = np.array([r[3] for r in rows])
g24 = list(range(0, i_k + 1, 5))
sp = [(t[g24[a]], np.linalg.norm(cvis[g24[a + 6], :2] - cvis[g24[a], :2]) / 0.25) for a in range(len(g24) - 6)]
spp = [(t[g24[a]], np.linalg.norm(cpx[g24[a + 6], :2] - cpx[g24[a], :2]) / 0.25) for a in range(len(g24) - 6)]
vcv = s.get('v_c', meta['params']['v_c'])
print('v_c', vcv, 'F1 visible-stage centroid min', round(min(x[1] for x in sp), 3), 'at', round(min(sp, key=lambda x: x[1])[0], 3), 'max', round(max(x[1] for x in sp), 3), '| proxy centroid min', round(min(x[1] for x in spp), 3))
print('car key: visible 32 centroid - proxy centroid (cm)', np.round(100 * (cvis[-1] - cpx[-1]), 1))
print('--- visible-surface centroid, both meshes on swap frames (skill 05 section 12)')
def vsum(i, vis):
    tot = 0; c = np.zeros(3)
    for sname in vis:
        for g, (a, cg) in st[sname].items():
            Mi = Ms[i][g] if sname == '43' else Ms[i][g] @ np.linalg.inv(rig.stageW[sname][g])
            c += a * (Mi[:3, :3] @ cg + Mi[:3, 3]); tot += a
    return c / tot
cb = np.array([vsum(r[0], r[1]) for r in rows])
sp = [(t[g24[a]], np.linalg.norm(cb[g24[a + 6], :2] - cb[g24[a], :2]) / 0.25) for a in range(len(g24) - 6)]
w = min(sp, key=lambda x: x[1]); print('F1 on visible-surface centroid: min', round(w[1], 3), 'm/s at window start', round(w[0], 3), '=', round(100 * (1 - w[1] / vcv), 2), '% below v_c; max', round(max(x[1] for x in sp), 3))
for a in range(len(sp)):
    if sp[a][1] < 0.96 * vcv: print('   window', round(sp[a][0], 3), '->', round(sp[a][0] + 0.25, 3), round(sp[a][1], 3), round(100 * (1 - sp[a][1] / vcv), 1), '% below')
z = cb[:, 2]; G = fc.G
az = [(round(float(t[g24[a]]), 4), round(float((z[g24[a + 1]] - 2 * z[g24[a]] + z[g24[a - 1]]) * 576 / G), 2)) for a in range(1, len(g24) - 1)]
print('az (g) on the 1/24 grid, visible-surface centroid:', az)
print('vz at car key (120 fps)', round(float((z[i_k] - z[i_k - 1]) * 120), 3), '| centroid z at car key', round(float(z[i_k]), 4), 'proxy', round(float(cpx[i_k][2]), 4))
