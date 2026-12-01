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
import fold_jump as fj, master_core as mc
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C; H=fj.H
def stage_at(L):
    s=43
    for a,b,Lm in C.MEET:
        if L>=Lm: s=b
    return s
for L in np.arange(94,10,-4.0):
    Gt,Gq,Pt,Pq,Ps=E.lab_pose(float(L)); Gq=E.strip_spin(Gq); s=stage_at(L); idx=C.pidx_stage[s]
    R,p,Rw,pw=E.world(Gt,Gq,Pt,Pq,Ps,idx)
    V=mc.verts_of(C,Rw,pw,idx,3); low={}
    for j,v in zip(idx,V):
        g=C.gnames[C.pg[j]]; b=g[:-2] if g.endswith(('_L','_R')) else g; low[b]=min(low.get(b,9),float(v[:,2].min()))
    cen=mc.centroid_of(C,Rw,pw,idx)
    zr=low.get('RWHEEL',9)
    print(int(L), s, 'cen-above-rwheel', round((cen[2]-zr)*H,2), {b: round((z-zr)*H,2) for b,z in sorted(low.items())})
