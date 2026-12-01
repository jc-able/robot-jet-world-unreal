import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import chainlib as cl, master_core as mc
CG = mc.ChainGrid(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz'); C = CG.C
J = json.load(open(f'{RJ_ROOT}/SourceArt/car/master/p61/jet_fold_steps.json'))
MAP = {'TORSO':'TORSO','HEAD':'HEAD','HOOD':'CANOPY','ROOF':'CANOPY','SHOULDER':'WING','FWHEEL':'WING','UPPERARM':'UPPERARM','FOREARM':'FOREARM','HAND':'HAND','THIGH':'THIGH','SHIN':'SHIN','FOOT':'FOOT','RWHEEL':'SHIN'}
s = cl.H/8
def lim(g):
    b = g.rsplit('_',1)[0] if g.endswith(('_L','_R')) else g; j = MAP[b]
    if j in ('TORSO','HEAD','CANOPY'): r = J['rot_max_deg'][j]; v = J['vert_rel_max_m'][j]
    else: r = max(J['rot_max_deg'][j+'_L'], J['rot_max_deg'][j+'_R']); v = max(J['vert_rel_max_m'][j+'_L'], J['vert_rel_max_m'][j+'_R'])
    return 1.25*r, 1.25*v*s
LIM = {g: lim(g) for g in C.gnames if g!='WORLD'}
print({g: (round(a,2), round(b,3)) for g,(a,b) in LIM.items()})
Ls = np.arange(11, 94.001, 0.5)
prevR = None; prevV = None; prevc=None
dem = []; who=[]
for L in Ls:
    Gt, Gq, Pt, Pq, Ps = CG.at(L)
    R, p = mc.group_world(C, Gt, Gq)
    i = int(round((L-1)/C.step)); vis = np.where(C.vis_lab[i])[0]
    Rw, pw = mc.part_world(C, R, p, Pt, Pq, Ps, np.arange(C.NP))
    c = mc.centroid_of(C, Rw[vis], pw[vis], vis)
    V = {j: (C.V[C.voff[j]:C.voff[j+1]:4] @ Rw[j].T + pw[j]) for j in vis}
    if prevR is not None:
        d = 0; w=''
        for g in LIM:
            gi = C.gi[g]
            if g.split('_')[0] in ('THIGH','SHIN','FOOT','UPPERARM','FOREARM','HAND'): continue
            ang = cl.rot_angle_deg(prevR[gi], R[gi]); x = ang/LIM[g][0]
            if x > d: d=x; w=g+'_rot'
        for j in vis:
            if j in prevV:
                g = C.gnames[C.pg[j]]
                if g.split('_')[0] in ('THIGH','SHIN','FOOT','UPPERARM','FOREARM','HAND'): continue
                m = np.linalg.norm((V[j]-prevV[j]) - (c-prevc), axis=1).max()*cl.H
                x = m/LIM[g][1]
                if x > d: d=x; w=g+'_v'
        dem.append(d); who.append(w)
    prevR = R; prevV = V; prevc = c
dem = np.array(dem)
# demand per 0.5 lab frame -> keys needed
print('total keys needed (non-limb)', dem.sum(), 'seconds', dem.sum()/120)
for a in range(0, len(dem), 8):
    print(f'L{Ls[a]:5.1f}-{Ls[min(a+8,len(Ls)-1)]:5.1f} keys {dem[a:a+8].sum():6.2f} max/half {dem[a:a+8].max():5.2f} {who[a+int(np.argmax(dem[a:a+8]))]}')
