import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, math, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import fold_jump as fj, master_core as mc, clip_rules_car as cr
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C; H=fj.H
L=float(sys.argv[1]) if len(sys.argv)>1 else 94.0
G0=E.lab_pose(L); 
def stage_at(L):
    s=43
    for a,b,Lm in C.MEET:
        if L>=Lm: s=b
    return s
st=stage_at(L)
groups=sys.argv[2].split(',') if len(sys.argv)>2 else ['THIGH_L','THIGH_R']
for ax in ('x','y','z'):
  for sgn in (1,-1):
    out=[]
    for phi in (10,20,30):
        Gt,Gq,Pt,Pq,Ps=[a.copy() for a in G0]; Gq=E.strip_spin(Gq)
        for g in groups:
            a=math.radians(sgn*phi); M={'x':fj.Rx(a),'y':fj.Ry(a),'z':np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]])}[ax]
            Gq[C.gi[g]]=mc.q_mul(Gq[C.gi[g]], fj.qm(M))
        c=fj.new_clip(E,1,'x'); c['Gt'][0]=Gt; c['Gq'][0]=Gq; c['Pt'][0]=Pt; c['Pq'][0]=Pq; c['Ps'][0]=Ps; c['stages'][0]={st}; c['L'][0]=L; fj.set_vis(E,c); c['bridged']=np.zeros((1,3))
        idx=C.pidx_stage[st]; _,_,Rw,pw=E.world(Gt,Gq,Pt,Pq,Ps,idx); V=mc.verts_of(C,Rw,pw,idx,3)
        rw=min(float(v[:,2].min()) for j,v in zip(idx,V) if C.gnames[C.pg[j]].startswith('RWHEEL'))*H
        fw=min(float(v[:,2].min()) for j,v in zip(idx,V) if C.gnames[C.pg[j]].startswith('FWHEEL'))*H
        body=min(float(v[:,2].min()) for j,v in zip(idx,V) if not C.gnames[C.pg[j]].startswith(('RWHEEL','FWHEEL')))*H
        r=cr.comp_check(E, cr.Poser(c,C), [0])
        out.append((phi, round(rw,2), round(fw,2), round(body,2), r['n_fail'], r['worst_added'].get('added_cm')))
    print(ax, sgn, out)
