import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np, math
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj, master_core as mc
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C; H=fj.H
def stage_at(L):
    s=43
    for a,b,Lm in C.MEET:
        if L>=Lm: s=b
    return s
ths=np.radians(np.arange(0,91,2.0))
for L in list(np.arange(94,10,-4.0)):
    Gt,Gq,Pt,Pq,Ps=E.lab_pose(float(L)); Gq=E.strip_spin(Gq); s=stage_at(L); idx=C.pidx_stage[s]
    R,p,Rw,pw=E.world(Gt,Gq,Pt,Pq,Ps,idx)
    V=mc.verts_of(C,Rw,pw,idx,3); cen=mc.centroid_of(C,Rw,pw,idx)
    rw=np.concatenate([v for j,v in zip(idx,V) if C.gnames[C.pg[j]] in ('RWHEEL_L','RWHEEL_R')])*H
    ot=np.concatenate([v for j,v in zip(idx,V) if C.gnames[C.pg[j]] not in ('RWHEEL_L','RWHEEL_R')])*H
    c=cen*H; ok=[]
    for th in ths:
        Rm=fj.Rx(-th); zr=(rw@Rm.T)[:,2].min(); zo=(ot@Rm.T)[:,2].min(); zc=(Rm@c)[2]
        ok.append((math.degrees(th), zo-zr, zc-zr))
    feas=[(round(a),round(zc,2)) for a,m,zc in ok if m>=-0.005]
    print(int(L), s, 'feasible th(deg)->cen z:', feas[:1], '...', feas[-1:] if feas else None, 'n', len(feas), 'rw y', round(float(rw[:,1].mean()),2), 'cen y', round(float(c[1]),2))
