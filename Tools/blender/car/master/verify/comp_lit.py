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
    c['n']=len(c['root']); i=m['info']; c['meets_k']=[tuple(x) for x in m['meets_k']]
    for k in ('Pt','Pq','Ps'): c[k]=c[k].astype(float)
    c['stages']=[set(C.stage[np.where(c['vis'][k])[0]].tolist()) for k in range(c['n'])]
    P=cr.Poser(c,C)
    k0=i.get('k_to',0); k1=c['n'] if 'Fold' in nm else i.get('k_to',c['n']-1)+1
    keys=list(range(k0,k1,3))
    g=cr.comp_gate(P,E.CG,keys)
    fa=g['fails_all']
    byk={}
    for f in fa: byk.setdefault(f['k'],[]).append((f['excess_cm'],f['groups'],f['stage']))
    print(nm,'keys',len(keys),'literal detachments >2cm:',len(fa),'keys with any:',len(byk),'worst',g['worst'])
    top=sorted(fa,key=lambda f:-f['excess_cm'])[:10]
    for f in top: print('   k',f['k'],'t',round(f['k']/120,3),'stage',f['stage'],f['groups'],f['parts'][:3],'gap',f['gap_cm'],'excess',f['excess_cm'])
