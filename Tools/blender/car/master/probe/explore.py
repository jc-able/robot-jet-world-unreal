import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import chainlib as cl
C = cl.Chain(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
print('TK', C.TK, 'MEET', C.MEET)
def lowz(GW, PL, idx):
    if len(idx)==0: return np.nan
    return min(v[:,2].min() for v in C.verts_world(GW, PL, idx))
for L in [1,5,11,14,18,23,30,38,43,48,52,56,59,64,68,73,78,84,90,94,100]:
    i = int(round((L-1)/C.step)); vis = np.where(C.vis_lab[i])[0]
    GW = C.fk(C.group_local(L)); PL = C.part_local(L, vis)
    c = C.centroid(GW, PL, vis)
    st = sorted(set(C.stage[vis].tolist()))
    row = [f'L{L:5.1f}', 'st', st, 'cen', np.round(c,3), 'low', round(lowz(GW,PL,vis),3)]
    for g in ('FWHEEL_L','FWHEEL_R','RWHEEL_L','RWHEEL_R','FOOT_L','FOOT_R'):
        idx = [j for j in vis if C.pg[j]==C.gi[g]]
        row += [g[:2]+g[-1], round(lowz(GW,PL,idx)-c[2],3)]
    T = GW[C.gi['TORSO']]; R = T[:3,:3]/np.linalg.norm(T[:3,:3],axis=0)
    pitch = np.degrees(np.arctan2(R[2,1], R[1,1]))
    hipL = GW[C.gi['THIGH_L']][:3,3]*cl.H - c; hipR = GW[C.gi['THIGH_R']][:3,3]*cl.H - c
    row += ['pitch', round(pitch,1), 'hipLz', round(hipL[2],3), 'hipRz', round(hipR[2],3), 'hipRy', round(hipR[1],3)]
    print(*row)
