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
run = mc.Run(C)
H = cl.H
def rep(tag, Gt, Gq, Pt, Pq, Ps, vis):
    R, p = mc.group_world(C, Gt, Gq)
    out=[tag]
    for s in 'LR':
        hip = p[C.gi['THIGH_'+s]]; kn = p[C.gi['SHIN_'+s]]; an = p[C.gi['FOOT_'+s]]
        idx = np.array([j for j in vis if C.pg[j]==C.gi['FOOT_'+s]])
        if len(idx):
            Rw, pw = mc.part_world(C, R, p, Pt, Pq, Ps, idx); V = np.concatenate(mc.verts_of(C, Rw, pw, idx))
            sole = V[np.argmin(V[:,2])]
        else: sole = an
        out.append(f'{s}: knee-hip {np.round((kn-hip)*H,2)} ank-hip {np.round((an-hip)*H,2)} sole-hip {np.round((sole-hip)*H,2)} |sole-hip| {np.linalg.norm(sole-hip)*H:.2f}')
    vi = np.array(vis); Rw, pw = mc.part_world(C, R, p, Pt, Pq, Ps, vi); cen = mc.centroid_of(C, Rw, pw, vi)
    V = np.concatenate(mc.verts_of(C, Rw, pw, vi, sub=4)); out.append(f'cen-low {(cen[2]-V[:,2].min())*H:.2f} hipz-low {(p[C.gi["THIGH_L"]][2]-V[:,2].min())*H:.2f}')
    print(*out)
Gt0, Gq0, Pt, Pq, Ps = CG.at(11.0)
vis43 = list(C.pidx_stage[43])
for k in [0, 7, 12, 18, 23, 28, 40, 53, 74, 86]:
    Gt, Gq = run.at(k); Gt = Gt.copy(); Gt[C.gi['WORLD']] = 0
    rep(f'run{k:3d}', Gt, Gq, Pt, Pq, Ps, vis43)
rep('L11', Gt0, Gq0, Pt, Pq, Ps, vis43)
