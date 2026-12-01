"""Inspect an exported FBX with Blender's own binary parser (no import): header units/axes, node transforms, bone count,
NaN/inf in any animation curve, the curves of a part bone across its hide frame, blend shapes. Prints JSON."""
import sys, json, math, os
from io_scene_fbx import parse_fbx

path = sys.argv[sys.argv.index("--") + 1]
root, ver = parse_fbx.parse(path)


def find(el, name):
    return [c for c in el.elems if c.id == name.encode()]


def props70(el):
    out = {}
    for p70 in find(el, "Properties70"):
        for p in p70.elems:
            k = p.props[0].decode(errors="replace")
            out[k] = [x.decode(errors="replace") if isinstance(x, bytes) else x for x in p.props[4:]]
    return out


rep = {"fbx_version": ver}
gs = find(root, "GlobalSettings")[0]
P = props70(gs)
rep["global"] = {k: P.get(k) for k in ("UpAxis", "UpAxisSign", "FrontAxis", "FrontAxisSign", "CoordAxis", "CoordAxisSign",
                                       "OriginalUpAxis", "UnitScaleFactor", "OriginalUnitScaleFactor", "TimeMode",
                                       "CustomFrameRate", "TimeSpanStart", "TimeSpanStop")}
hdr = find(root, "FBXHeaderExtension")[0]
for c in find(hdr, "SceneInfo"):
    rep["creator_props"] = {k: v for k, v in props70(c).items() if "Application" in k}
objs = find(root, "Objects")[0]
models = {}
kinds = {}
for m in find(objs, "Model"):
    uid, name, kind = m.props[0], m.props[1].split(b"\x00")[0].decode(), m.props[2].decode()
    kinds[kind] = kinds.get(kind, 0) + 1
    pp = props70(m)
    models[uid] = (name, kind, pp)
rep["model_kinds"] = kinds
for uid, (name, kind, pp) in models.items():
    if kind in ("Null", "Mesh") or name in ("root", "TORSO", "R_001", "J_000"):
        rep.setdefault("nodes", {})[f"{name} [{kind}]"] = {k: pp.get(k) for k in ("Lcl Translation", "Lcl Rotation", "Lcl Scaling", "PreRotation", "RotationOrder") if k in pp}
# curves
curves = {}
nan_curves, n_curves, n_keys = 0, 0, 0
for c in find(objs, "AnimationCurve"):
    uid = c.props[0]
    kv = find(c, "KeyValueFloat")[0].props[0]
    kt = find(c, "KeyTime")[0].props[0]
    n_curves += 1; n_keys += len(kv)
    if any(not math.isfinite(x) for x in kv):
        nan_curves += 1
    curves[uid] = (list(kt), list(kv))
rep["anim_curves"] = n_curves
rep["anim_keys"] = n_keys
rep["curves_with_nan_or_inf"] = nan_curves
# map curve nodes -> model + property via Connections
conns = find(root, "Connections")[0]
cn_to_model, curve_to_cn = {}, {}
cnodes = {c.props[0]: c.props[1].split(b"\x00")[0].decode() for c in find(objs, "AnimationCurveNode")}
for cc in conns.elems:
    typ = cc.props[0].decode()
    if typ == "OP" and cc.props[1] in cnodes and cc.props[2] in models:
        cn_to_model[cc.props[1]] = (models[cc.props[2]][0], cc.props[3].decode())
    if typ == "OP" and cc.props[1] in curves and cc.props[2] in cnodes:
        curve_to_cn[cc.props[1]] = (cc.props[2], cc.props[3].decode())
TICKS = 46186158000
probe = {}
for cu, (cn, axis) in curve_to_cn.items():
    if cn in cn_to_model:
        mname, prop = cn_to_model[cn]
        if mname in ("J_000", "S34_000", "R_000", "root", "TORSO"):
            kt, kv = curves[cu]
            fr = [round(t / TICKS * 24, 3) for t in kt]
            probe.setdefault(mname, {})[f"{prop}{axis}"] = {int(round(f)): round(v, 4) for f, v in zip(fr, kv) if 443 <= round(f) <= 456}
rep["probe_curves"] = probe
# deformers
defs = {}
for d in find(objs, "Deformer"):
    k = d.props[2].decode()
    defs[k] = defs.get(k, 0) + 1
rep["deformers"] = defs
rep["blendshape_channels"] = [d.props[1].split(b"\x00")[0].decode() for d in find(objs, "Deformer") if d.props[2] == b"BlendShapeChannel"]
rep["anim_stacks"] = [s.props[1].split(b"\x00")[0].decode() for s in find(objs, "AnimationStack")]
rep["materials"] = [m.props[1].split(b"\x00")[0].decode() for m in find(objs, "Material")]
rep["textures"] = sorted({os.path.basename(find(t, "RelativeFilename")[0].props[0].decode(errors="replace")) for t in find(objs, "Texture") if find(t, "RelativeFilename")})
print("FBXREPORT " + json.dumps(rep, default=str))
