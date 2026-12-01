import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, json, numpy as np
sys.path.insert(0,f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode=True
import fold_jump as fj, clip_rules_car as cr
E=fj.Env(sys.argv[2], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C=E.C
for nm in sys.argv[3:]:
    d=np.load(sys.argv[1]+'/'+nm+'.npz'); c={k:d[k] for k in d.files if k!='meta'}; m=json.loads(str(d['meta']))
    c['n']=len(c['root']); c['info']=m['info']
    for k in ('Pt','Pq','Ps'): c[k]=c[k].astype(float)
    P=cr.Poser(c,C); cb2,ov,st,act=cr.bridged(P)
    dd=np.linalg.norm(cb2-c['bridged'],axis=1)*100
    print(nm,'k_to',c['info'].get('k_to'),'diff cm per 6 keys:',[(k,round(float(dd[k]),1)) for k in range(0,c['n'],6)])
    # ballistic test on the recomputed (literal visible) bridged centroid from k_to
    k0=c['info'].get('k_to',0); DT=1/120
    a=np.diff(cb2[k0:],2,axis=0)/DT**2
    print('  recomputed az range from k_to', round(float(a[:,2].min()),2), round(float(a[:,2].max()),2), 'axy max', round(float(np.abs(a[:,:2]).max()),2))
    # visible (unbridged) centroid of all visible parts, per key: jumps at swaps
    raw=np.array([P.stage_centroid(k, act[k]) for k in range(c['n'])])
    j=np.linalg.norm(np.diff(raw,axis=0)-np.diff(cb2,axis=0),axis=1)*100
    print('  active-stage centroid jumps > 3cm (k, cm):',[(k+1,round(float(j[k]),1)) for k in range(len(j)) if j[k]>3])
