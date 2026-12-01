import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master'); sys.dont_write_bytecode = True
import fold_jump as fj, clip_rules_car as cr, unfold_hop as uh
E = fj.Env(sys.argv[1], f'{RJ_ROOT}/SourceArt/car/master/jet_fold_steps.json'); C = E.C
side = sys.argv[2]; kw = {}
for a in sys.argv[3:]:
    k, v = a.split('='); kw[k] = float(v)
c = uh.build_unfold_hop(E, side, **kw); i = c['info']; P = cr.Poser(c, C)
print('k_lo', i['k_lo'], 'k_b0', i['k_b0'], 'k_td', i['k_td'], 'k_to1', i['k_to1'], 'k_td2', i['k_td2'], 'k_to', i['k_to'], 'n', c['n'], 'meets', i['meets_k'], 'ta0', i['ta0'], 'kjr', i['k_j_run'])
for k in range(i['k_lo'], c['n'], 4):
    idx = P.vis_idx(k); vs = P.verts(k, idx, 2); lows = {}
    for j, v in zip(idx, vs):
        g = C.gnames[C.pg[j]]; lows[g] = min(lows.get(g, 9), float(v[:, 2].min()))
    top = sorted(lows.items(), key=lambda x: x[1])[:3]
    print(k, round(k / 120, 3), [(g, round(z * 100, 1)) for g, z in top], 'cz', round(float(c['bridged'][k, 2]), 2))
