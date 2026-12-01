import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# probe utilities shared by the test scripts (exec'd, not imported)
import json, time, traceback, os, sys
import unreal
W = f'{RJ_ROOT}/Tools/reference/ue_python'
RESULTS = {}
TAG = globals().get('TAG', 'run')
def log(*a):
    s = ' '.join(str(x) for x in a)
    unreal.log('PROBE| ' + s)
def step(name):
    """decorator-ish runner: run fn, record ok/err + timing + return value"""
    def deco(fn):
        t0 = time.time()
        try:
            r = fn()
            RESULTS[name] = {'ok': True, 'sec': round(time.time() - t0, 3), 'result': r}
            log(name, 'OK', round(time.time() - t0, 3), json.dumps(r, default=str)[:3000])
        except Exception as e:
            RESULTS[name] = {'ok': False, 'sec': round(time.time() - t0, 3), 'error': repr(e), 'tb': traceback.format_exc()[-3000:]}
            log(name, 'FAIL', repr(e)[:2000])
        try:
            with open(os.path.join(W, 'data', TAG + '_partial.json'), 'w') as f:
                json.dump(RESULTS, f, indent=1, default=str)
        except Exception:
            pass
        return fn
    return deco
def save(tag):
    p = os.path.join(W, 'data', tag + '.json')
    with open(p, 'w') as f:
        json.dump(RESULTS, f, indent=1, default=str)
    log('saved results', p)
    log('PROBE_DONE', tag)
