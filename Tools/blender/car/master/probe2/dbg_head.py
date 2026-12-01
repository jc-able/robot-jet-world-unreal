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
import fold_jump as fj, master_core as mc, clip_rules_car as cr
E = fj.Env(f'{RJ_ROOT}/SourceArt/car/master/fix4/work/chain.npz', f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json')
C=E.C; side=sys.argv[1]; k=int(sys.argv[2])
F=fj.build_fold(E, side); i=F['info']; gH=C.gi['HEAD']
ta=i['ta'][k]; Gr,Qr=E.run_pose(ta); Gl,Ql,*_=E.lab_pose(F['L'][k])
print('L', F['L'][k], 'ta', ta, 'head Gt run', np.round(Gr[gH],4), 'lab', np.round(Gl[gH],4), 'clip', np.round(F['Gt'][k,gH],4), 'rot run-lab', round(mc.q_angle_deg(Qr[gH],Ql[gH]),1), 'clip-lab', round(mc.q_angle_deg(F['Gq'][k,gH],Ql[gH]),1))
for b in (0,0.25,0.5,0.75,1.0):
    c=fj.new_clip(E,1,'x')
    for a in ('Gt','Gq','Pt','Pq','Ps'): c[a][0]=F[a][k]
    c['Gq'][0,gH]=fj.slerp(Qr[gH],Ql[gH],b); c['Gt'][0,gH]=Gr[gH]+b*(Gl[gH]-Gr[gH]); c['root'][0]=F['root'][k]; c['stages'][0]=F['stages'][k]; c['L'][0]=F['L'][k]
    fj.set_vis(E,c); c['bridged']=np.zeros((1,3))
    r=cr.comp_check(E, cr.Poser(c,C), [0]); print(b, r['n_fail'], [(x['groups'],x['added_cm']) for x in r['fails']], 'worst', r['worst_added'].get('groups'), r['worst_added'].get('added_cm'))
print('rot x trans map')
for br in (0.25,0.5,0.75,0.9):
    row=[]
    for bt in (0.0,0.25,0.5,0.75,1.0):
        c=fj.new_clip(E,1,'x')
        for a in ('Gt','Gq','Pt','Pq','Ps'): c[a][0]=F[a][k]
        c['Gq'][0,gH]=fj.slerp(Qr[gH],Ql[gH],br); c['Gt'][0,gH]=Gr[gH]+bt*(Gl[gH]-Gr[gH]); c['root'][0]=F['root'][k]; c['stages'][0]=F['stages'][k]; c['L'][0]=F['L'][k]
        fj.set_vis(E,c); c['bridged']=np.zeros((1,3))
        r=cr.comp_check(E, cr.Poser(c,C), [0]); w=r['worst_added']; row.append(w.get('added_cm') if w.get('groups')==['HEAD'] else 0)
    print(br,row)
