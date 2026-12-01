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
    c['n']=len(c['root']); i=m['info']
    for k in ('Pt','Pq','Ps'): c[k]=c[k].astype(float)
    P=cr.Poser(c,C); s=i['side']
    feet=np.array([j for j in C.pidx_stage[43] if C.gnames[C.pg[j]]=='FOOT_'+s])
    out=[]
    for k in range(i['k_td']-2, i['k_to']+4):
        V=np.concatenate(P.verts(k,feet,1)); out.append((k, round(float(V[:,2].min())*100,2)))
    print(nm,'push foot', s, 'lowest z cm per key', out)
