import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, json, math, numpy as np
sys.path.insert(0,f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode=True
import fold_jump as fj, clip_rules_car as cr, master_core as mc
E=fj.Env(sys.argv[2], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C=E.C; G=9.81; DT=1/120
for nm in sys.argv[3:]:
    d=np.load(sys.argv[1]+'/'+nm+'.npz'); c={k:d[k] for k in d.files if k!='meta'}; m=json.loads(str(d['meta']))
    c['n']=len(c['root']); i=m['info']
    for k in ('Pt','Pq','Ps'): c[k]=c[k].astype(float)
    P=cr.Poser(c,C); cb2,ov,st,act=cr.bridged(P)
    k_td,k_to=i['k_td'],i['k_to']
    for lab,cb in (('stored',c['bridged']),('literal',cb2)):
        az=np.diff(cb[:,2],2)/DT**2   # az[k-1] at key k
        F=az[k_td:k_to]+G           # keys k_td+1..k_to
        vz=(cb[k_to+1,2]-cb[k_to-1,2])/(2*DT)
        print(nm,lab,'stance peak g',round(F.max()/G,2),'mean',round(F.mean()/G,2),'min',round(F.min()/G,2),'vz_to',round(vz,2),
              'rise td->to cm',round((cb[k_to,2]-cb[k_td,2])*100,1),'az at k_to-1..k_to+2',[round(float(a),1) for a in az[k_to-2:k_to+2]])
    # pre-stance (lead-in, A_Run) literal vertical acceleration range
    az=np.diff(cb2[:,2],2)/DT**2
    print('  literal lead-in az range k1..k_td', round(az[:k_td].min()/G,2), round(az[:k_td].max()/G,2))
    # knee measure baselines
def knee(Gt,Gq,s):
    R,p=mc.group_world(C,Gt,Gq)
    th=R[C.gi['THIGH_'+s]]@(Gt[C.gi['SHIN_'+s]]/np.linalg.norm(Gt[C.gi['SHIN_'+s]]))
    sh=R[C.gi['SHIN_'+s]]@(Gt[C.gi['FOOT_'+s]]/np.linalg.norm(Gt[C.gi['FOOT_'+s]]))
    return round(math.degrees(math.acos(np.clip(th@sh,-1,1))),1)
Gt,Gq,Pt,Pq,Ps=E.lab_pose(11.0)
print('robot rest (lab 11) knee measure L/R', knee(Gt,Gq,'L'), knee(Gt,Gq,'R'))
R=fj.build_run(E,0,E.nrun,'RUN')
ks=[knee(R['Gt'][k],R['Gq'][k],'L') for k in range(E.nrun)]
print('A_Run knee L measure min/max', min(ks), max(ks))
