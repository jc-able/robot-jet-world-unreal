import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
# Robot Jet World fx: re-runnable spec -> assets build for the side project ~/RobotJetWorld_fx.
# Run (background, gated, rendering on):
#   Tools/fx/run_fx.sh build Tools/fx/build_fx.py
# Env: FX_STAGE = all | assets | systems (default all); FX_ONLY = comma list of NS_ names (default every system).
# Report: ~/RobotJetWorld_fx/Saved/FXLogs/build_report.json
import json
import os
import time
import traceback

import unreal

FXDIR = f'{RJ_ROOT}/Tools/fx/'
REPORT = f'{_RJ_HOME}/RobotJetWorld_fx/Saved/FXLogs/%s.json' % os.environ.get('FX_REPORT', 'build_report')
T0 = time.time()
R = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'stages': {}}


def dump():
    R['sec'] = round(time.time() - T0, 1)
    with open(REPORT, 'w') as f:
        json.dump(R, f, indent=1, default=str)


def stage(name, fn):
    t = time.time()
    try:
        R['stages'][name] = {'ok': True, 'result': fn()}
    except Exception as e:  # noqa: BLE001
        R['stages'][name] = {'ok': False, 'error': repr(e)[:3000], 'tb': traceback.format_exc()[-3000:]}
    R['stages'][name]['sec'] = round(time.time() - t, 1)
    unreal.log('FXB| stage %s ok=%s %.1fs' % (name, R['stages'][name]['ok'], time.time() - t))
    dump()


what = os.environ.get('FX_STAGE', 'all')
only = [s for s in os.environ.get('FX_ONLY', '').split(',') if s]
A = {}
exec(open(FXDIR + 'fx_assets.py').read(), A)
if what in ('all', 'assets'):
    stage('textures', A['import_textures'])
    stage('meshes', A['make_meshes'])
    stage('materials', A['make_materials'])
if what in ('all', 'systems'):
    B = {}
    exec(open(FXDIR + 'fx_systems.py').read(), B)
    names = only or list(B['SPECS'].keys())
    for n in names:
        stage(n, lambda n=n: B['build'](n))
    R['toolset_calls'] = B['L']['CALLS']
R['done'] = True
dump()
unreal.log('FXB| BUILD_DONE')
