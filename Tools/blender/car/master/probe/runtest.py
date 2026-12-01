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
import chainlib as cl
C = cl.Chain(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
R = json.load(open(f'{RJ_ROOT}/SourceArt/car/p2_retarget/clips/A_Run.json'))
rig = json.load(open(f'{RJ_ROOT}/SourceArt/car/p2_retarget/chain_copy/blockout/chain/fitdata/rig.json'))
PIV = {g: np.array(v) for g, v in rig['pivots'].items()}; PAR = rig['parent']
Gl11 = C.group_local(11.0)
for g in ['TORSO','THIGH_R','SHIN_R','FOOT_R','RWHEEL_R','UPPERARM_L','HOOD','ROOF','FWHEEL_L','SHOULDER_L']:
    p = PAR[g]; exp = PIV[g] - (PIV[p] if p else 0)
    print(g, 'lab t', np.round(Gl11[C.gi[g]][:3,3],4), 'rig', np.round(exp,4), 'labrotdeg', round(cl.rot_angle_deg(np.eye(3), Gl11[C.gi[g]][:3,:3]),1))
# part local at L=1 vs T(-PIV) @ rest_mw
i = 0
for j in C.pidx_stage[43][:4]:
    g = C.gnames[C.pg[j]]
    E = np.eye(4); E[:3,3] = -PIV[g]; E = E @ C.rest_mw[j]
    print('part', C.pnames[j], g, 'maxdiff', np.abs(C.M_local[i, j] - E).max().round(5))
ORD = R['order']; fr = R['frames']
def run_locals(k):
    f = fr[k]; wloc = np.array(f[0]); Gl = np.zeros((C.NG,4,4))
    for gi, gname in enumerate(C.gnames):
        Gl[gi] = np.eye(4)
    for n, g in enumerate(ORD):
        q = np.array(f[1+n]); M = np.eye(4); M[:3,:3] = cl.mat_from_quat(q)
        p = PAR[g]; M[:3,3] = PIV[g] - (PIV[p] if p else 0)
        if p is None: M[:3,3] += wloc / cl.H
        Gl[C.gi[g]] = M
    return Gl
idx = C.pidx_stage[43]; PL = {j: C.M_local[0, j] for j in idx}
for k in (0, 10, 46):
    GW = C.fk(run_locals(k)); c = C.centroid(GW, PL, idx); low = min(v[:,2].min() for v in C.verts_world(GW, PL, idx))
    print('run key', k, 'cen m', np.round(c,4), 'low', round(low,4), 'sidecar', R['centroid_sample_mean_cm'][k//5] if k%5==0 else '')
print('WORLD idx', C.gi.get('WORLD'), 'parents of TORSO', C.gpar[C.gi['TORSO']])
