import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import chainlib as cl
exec(open(f'{RJ_ROOT}/Tools/blender/car/master/probe/runtest.py').read().split("idx = C.pidx_stage[43]")[0].split("Gl11 = ")[0])
ORD = R['order']; fr = R['frames']
def run_locals(k):
    f = fr[k]; wloc = np.array(f[0]); Gl = np.tile(np.eye(4), (C.NG,1,1))
    for n, g in enumerate(ORD):
        M = np.eye(4); M[:3,:3] = cl.mat_from_quat(np.array(f[1+n])); p = PAR[g]; M[:3,3] = PIV[g] - (PIV[p] if p else 0)
        if p is None: M[:3,3] += wloc / cl.H
        Gl[C.gi[g]] = M
    return Gl
idx = C.pidx_stage[43]; PL = {j: C.M_local[0, j] for j in idx}
v = 14.2796; zs=[]; fl=[]; fr_=[]
for k in range(93):
    t = k/120; GW = C.fk(run_locals(k)); c = C.centroid(GW, PL, idx); zs.append(c[2])
    for g, acc in (('FOOT_L', fl), ('FOOT_R', fr_)):
        vs = np.concatenate(C.verts_world(GW, PL, [j for j in idx if C.pg[j]==C.gi[g]]))
        i = vs[:,2].argmin(); acc.append((t, vs[i,0], vs[i,1] - v*t, vs[i,2]))
zs = np.array(zs); print('cen z min/max', zs.min().round(3), zs.max().round(3), 'argmax key', zs.argmax(), 'argmin', zs.argmin())
print('z per 4 keys', np.round(zs[::4],3).tolist())
for name, a in (('L', fl), ('R', fr_)):
    a = np.array(a); low = a[a[:,3] < 0.02]
    print(name, 'low keys', len(low), 't', low[0,0].round(3) if len(low) else None, low[-1,0].round(3) if len(low) else None, 'world y(-vt) span', (low[:,2].min().round(3), low[:,2].max().round(3)) if len(low) else None, 'with +vt', (np.ptp(low[:,2]+2*v*low[:,0])).round(3) if len(low) else None)
