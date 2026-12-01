# Robot Jet World fx: synchronous helpers around Epic's NiagaraToolsets, called headless through
# unreal.ToolsetRegistry.execute_tool (the MegaJam fx_lib.py approach, without the MCP).
# exec'd by build_fx.py inside the side project's commandlet:  L = {}; exec(open(FXDIR + 'fxlib.py').read(), L)
import json
import time

import unreal

FX = '/Game/RobotJet/FX'
FXM = FX + '/Materials'
FXMESH = FX + '/Meshes'
P_SYS = 'NiagaraToolsets.NiagaraToolset_System'
P_INFO = 'NiagaraToolsets.NiagaraToolset_Info'
TEMPL = '/Niagara/DefaultAssets/Templates/Emitters/'
E = unreal.EditorAssetLibrary
TR = unreal.ToolsetRegistry
LOGF = None
CALLS = {'n': 0, 'sec': 0.0}


def log(*a):
    s = ' '.join(str(x) for x in a)
    unreal.log('FXB| ' + s)
    if LOGF:
        with open(LOGF, 'a') as f:
            f.write(s + '\n')


class ToolError(RuntimeError):
    pass


def call(tool, toolset=P_SYS, **args):
    """Run one toolset tool synchronously; returns the parsed JSON value (or the raw string)."""
    t0 = time.time()
    r = TR.execute_tool(toolset, tool, json.dumps(args))
    CALLS['n'] += 1
    CALLS['sec'] += time.time() - t0
    err = r.get_editor_property('error') or ''
    val = r.get_editor_property('value') or ''
    if err:
        raise ToolError('%s: %s | args %s' % (tool, err[:1500], json.dumps(args)[:600]))
    if not r.get_editor_property('is_complete') and not val:
        return {}      # async tools (GetSystemCompileState) report incomplete with no value
    try:
        d = json.loads(val)
    except Exception:  # noqa: BLE001
        return val
    if isinstance(d, dict) and 'returnValue' in d:      # UE 5.9 wraps every tool result
        return d['returnValue']
    return d


def ref(path):
    name = path.rsplit('/', 1)[1]
    return {'refPath': path + '.' + name}


def sysref(name):
    return ref(FX + '/' + name)


_enum_cache = {}


def enum_value(enum_path, display):
    if enum_path not in _enum_cache:
        txt = call('UEnum_Info', toolset=P_INFO, enum={'refPath': enum_path})
        _enum_cache[enum_path] = txt
    d = _enum_cache[enum_path]
    if isinstance(d, str):
        try:
            d = json.loads(d)
        except Exception:  # noqa: BLE001
            d = {}
    vals = []
    if isinstance(d, dict):
        for k in ('Values', 'values', 'enumValues', 'entries'):
            if k in d:
                vals = d[k]
                break
    for v in vals:
        names = [str(v.get(k, '')) for k in ('displayName', 'display_name', 'DisplayName', 'Name', 'name')]
        if display in names or any(n.endswith('::' + display) for n in names):
            return v.get('Name') or v.get('name') or v.get('enumName')
    raise ToolError('enum %s has no %r: %s' % (enum_path, display, json.dumps(d)[:1500]))


def set_input(sysn, emitter, script, module, name, value):
    """value: float | int | bool | (x,y,z) | (r,g,b,a) | 'E:Display' enum | '=hlsl' | 'L:Particles.X' link."""
    r = {'system': sysref(sysn), 'emitterName': emitter, 'scriptName': script, 'moduleName': module,
         'inputNameStack': name if isinstance(name, list) else [name]}
    if isinstance(value, str) and value.startswith('='):
        data = {'struct': {'refPath': '/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression'},
                'value': {'hlslExpression': value[1:]}}
    elif isinstance(value, str) and value.startswith('L:'):
        sch = call('GetStackInputSchema', stackInputRef=r)
        t = sch['type']['classStructOrEnum']['refPath']
        data = {'struct': {'refPath': '/Script/NiagaraEditor.NiagaraExt_StackInputData_Linked'},
                'value': {'linkedVariable': {'name': value[2:], 'type': {'classStructOrEnum': {'refPath': t}}}}}
    else:
        cur = call('GetStackInputData', stackInputRef=r)
        st = cur['struct']['refPath']
        if isinstance(value, str) and value.startswith('E:'):
            ep = cur['value']['enum']['refPath'] if st.endswith('_Enum') else None
            if ep is None:
                sch = call('GetStackInputSchema', stackInputRef=r)
                ep = sch['type']['classStructOrEnum']['refPath']
            data = {'struct': {'refPath': '/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum'},
                    'value': {'enum': {'refPath': ep}, 'enumName': enum_value(ep, value[2:])}}
        else:
            if not st.startswith('/Script/Niagara.') and not st.startswith('/Script/CoreUObject.'):
                sch = call('GetStackInputSchema', stackInputRef=r)
                st = sch['type']['classStructOrEnum']['refPath']
            if isinstance(value, bool):
                v = {'value': -1 if value else 0}
            elif isinstance(value, (int, float)):
                v = {'value': int(value) if st.endswith('Int32') else float(value)}
            elif len(value) == 4 and st.endswith('LinearColor'):
                v = dict(zip('rgba', [float(x) for x in value]))
            elif len(value) == 4:
                v = dict(zip('xyzw', [float(x) for x in value]))
            elif len(value) == 2:
                v = dict(zip('xy', [float(x) for x in value]))
            else:
                v = dict(zip('xyz', [float(x) for x in value]))
            data = {'struct': {'refPath': st}, 'value': v}
    return call('SetStackInputData', stackInputRef=r, inputData=data)


def emitter_props(sysn, emitter, props):
    r = {'system': sysref(sysn), 'emitterName': emitter}
    cur = json.loads(call('GetEmitterData', emitterRef=r)['propertyValues'])
    cur.update(props)
    return call('SetEmitterData', emitterRef=r, emitterData={'propertyValues': json.dumps(cur)})


def renderer_data(sysn, emitter, index):
    r = {'system': sysref(sysn), 'emitterName': emitter, 'rendererIndex': index}
    return json.loads(call('GetRendererData', rendererRef=r)['propertyValues'])


def renderer_props(sysn, emitter, index, props):
    r = {'system': sysref(sysn), 'emitterName': emitter, 'rendererIndex': index}
    return call('SetRendererData', rendererRef=r, rendererData={'propertyValues': json.dumps(props)})


def topology(sysn, emitter):
    t = call('GetEmitterTopology', emitterRef={'system': sysref(sysn), 'emitterName': emitter})
    out = {}
    if isinstance(t, dict):
        for k, v in t.items():
            if isinstance(v, dict) and 'modules' in v:
                out[k] = [(m['moduleName'], [i['name'] for i in m['inputs'] if i.get('bIsVisible', True)]) for m in v['modules']]
    return out


def user_vars(sysn, specs):
    """specs: list of (name without 'User.', value): float, bool, (r,g,b,a) or (x,y,z)."""
    vs = []
    for name, val in specs:
        if isinstance(val, bool):
            st, v = '/Script/Niagara.NiagaraBool', {'value': -1 if val else 0}
        elif isinstance(val, (int, float)):
            st, v = '/Script/Niagara.NiagaraFloat', {'value': float(val)}
        elif len(val) == 4:
            st, v = '/Script/CoreUObject.LinearColor', dict(zip('rgba', [float(x) for x in val]))
        else:
            st, v = '/Script/CoreUObject.Vector3f', dict(zip('xyz', [float(x) for x in val]))
        vs.append({'name': 'User.' + name, 'type': {'classStructOrEnum': {'refPath': st}},
                   'defaultValue': {'struct': {'refPath': st}, 'value': v}})
    return call('AddUserVariables', system=sysref(sysn), variablesToAdd=vs)


def wait_compile(sysn, tries=12):
    """GetSystemCompileState is async in a commandlet: it reports incomplete until the asset is saved (the save
    finishes the compile). Poll a few times, then report what is known."""
    s = {}
    for _ in range(tries):
        s = call('GetSystemCompileState', system=sysref(sysn))
        if isinstance(s, dict) and s and not s.get('bIsCompiling'):
            break
        time.sleep(0.25)
    if not isinstance(s, dict) or not s:
        return {'status': 'incomplete', 'compiling': None, 'errors': []}
    errs = []
    for sc in s.get('scripts', []):
        for ev in sc.get('compileEvents', []):
            if 'rror' in str(ev.get('severity', ev)):
                errs.append((sc.get('emitterName'), sc.get('scriptName', '')[21:], str(ev.get('message', ev))[:300]))
        if sc.get('errorSummary'):
            errs.append((sc.get('emitterName'), sc.get('scriptName', '')[21:], sc['errorSummary'][:300]))
    return {'status': s.get('aggregateStatus'), 'compiling': s.get('bIsCompiling'), 'errors': errs}
