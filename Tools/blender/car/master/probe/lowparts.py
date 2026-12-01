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
for L in [59, 73, 94]:
    i = int(round((L-1)/C.step)); vis = np.where(C.vis_lab[i])[0]
    GW = C.fk(C.group_local(L)); PL = C.part_local(L, vis)
    vs = C.verts_world(GW, PL, vis)
    tyre = min(v[:,2].min() for j,v in zip(vis,vs) if C.gnames[C.pg[j]] in cl.WHEELS)
    rows = sorted([(v[:,2].min()-tyre, C.pnames[j], C.gnames[C.pg[j]], int((v[:,2]<tyre-0.01).sum()), len(v)) for j,v in zip(vis,vs)])[:8]
    print('L', L, 'tyre plane', round(tyre,3)); [print('   ', round(r[0],3), *r[1:]) for r in rows]
