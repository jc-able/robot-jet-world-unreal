import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, time, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import car_build as cb, master_core as mc
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
t0=time.time()
P = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
B = cb.FoldBuilder(E, P)
print('k_fs', B.k_fs, 'k_F', B.k_F, 'k_end', B.k_end, 'Tw', round(B.Tw,3), 'stances', B.stances, 'meets', [(a,b,round(t,3)) for a,b,t in B.meet_times()])
clip = cb.build_fold(B, passes=4, verbose=True)
print('time', round(time.time()-t0,1))
I = clip.info
for k in range(0, clip.n, 6):
    inf = I['infos'][k]
    print(k, 'L', round(clip.L[k],1), 'cbz', round(inf['cb'][2],3), 'a', round(I['a'][k]/9.81,2) if k < len(I['a']) else '', 'act', inf['act'], 'def', {kk[-1]: round(vv,3) for kk,vv in inf.items() if kk.startswith('deficit')})
