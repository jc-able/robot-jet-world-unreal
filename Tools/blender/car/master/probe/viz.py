import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
import sys, os, json, numpy as np
sys.path.insert(0, f'{RJ_ROOT}/Tools/blender/car/master')
import car_build as cb, car_final as cf
OUT = f'{RJ_ROOT}/SourceArt/car/master/probe'
for d in ('work','clips','review','logs'): os.makedirs(os.path.join(OUT, d), exist_ok=True)
E = cb.Env(f'{RJ_ROOT}/SourceArt/car/master/work/chain_fix4.npz')
P = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
B = cb.FoldBuilder(E, P); clip = cb.build_fold(B, passes=4)
run = cb.run_clip(E, 0, 80)
p, mk = cf.write_timeline(OUT, [(run, 'RUN_L'), (clip, 'A_FoldDrive_L')], E, {})
cf.blender([f'{_RJ_HOME}/MiamiBlueTransformer/07_chain/car/fix4/plan_final/TransformerChain_car_lab_p3.blend', '--python', 'write_master.py', '--', p, OUT + '/work/probe.blend'], 8, OUT + '/logs/write.log')
print(mk)
cams = sys.argv[2].split(',') if len(sys.argv) > 2 else ['side']
fr, mp4 = cf.render(OUT + '/work/probe.blend', OUT, 'probe', 80, 80 + clip.n - 1, cams, step=int(sys.argv[3]) if len(sys.argv) > 3 else 10)
print(fr, mp4)
