import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# Robot Jet World fx: textures, meshes and materials under /Game/RobotJet/FX (exec'd by build_fx.py in the side
# project's commandlet). Every asset is updated in place when it exists (no delete-and-recreate; see INTERFACES /
# ue_python trap (a)), so a re-run never orphans the Niagara systems that reference them.
import math
import os

import unreal

FX = '/Game/RobotJet/FX'
FXM = FX + '/Materials'
FXT = FX + '/Textures'
FXMESH = FX + '/Meshes'
E = unreal.EditorAssetLibrary
M = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
HERE = f'{RJ_ROOT}/Tools/fx'
_log = globals().get('log') or (lambda *a: unreal.log('FXB| ' + ' '.join(str(x) for x in a)))


# ------------------------------------------------------------------------------------------------ textures
TEXTURES = {  # name: sRGB
    'T_FX_Puff': True,
    'T_FX_Crack': False,
    'T_FX_Chip': False,
    'T_FX_Scorch': False,   # P44 blaster scorch decal
}


def import_textures():
    out = {}
    tasks = []
    for name in TEXTURES:
        t = unreal.AssetImportTask()
        t.set_editor_property('filename', os.path.join(HERE, 'textures', name + '.png'))
        t.set_editor_property('destination_path', FXT)
        t.set_editor_property('destination_name', name)
        t.set_editor_property('automated', True)
        t.set_editor_property('replace_existing', True)
        t.set_editor_property('save', False)
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    for name, srgb in TEXTURES.items():
        tex = unreal.load_asset(FXT + '/' + name)
        if tex is None:
            out[name] = 'MISSING'
            continue
        tex.set_editor_property('srgb', srgb)
        if name in ('T_FX_Crack', 'T_FX_Scorch'):
            tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
        tex.set_editor_property('never_stream', name not in ('T_FX_Crack', 'T_FX_Scorch'))   # small sprite sheets: always resident
        E.save_asset(FXT + '/' + name, False)
        out[name] = 'ok'
    return out


# ------------------------------------------------------------------------------------------------ meshes
GS = unreal


def _gs_fn(method):
    """the GeometryScript library function with this python name, whatever its class is called"""
    for nm in dir(unreal):
        if nm.startswith('GeometryScript_'):
            cl = getattr(unreal, nm)
            if hasattr(cl, method):
                return getattr(cl, method)
    raise AttributeError('no GeometryScript function ' + method)


def _tri_uv_pass(dm, uv_fn):
    """set every triangle's UVs from its corner positions: uv_fn(Vector) -> (u, v)"""
    try:
        n = _gs_fn('get_num_triangle_i_ds')(dm)
    except AttributeError:
        n = _gs_fn('get_num_triangle_ids')(dm)
    _gs_fn('set_num_uv_sets')(dm, 1)
    bad = 0
    for tid in range(n):
        res = _gs_fn('get_triangle_positions')(dm, tid)
        # returns (vertex1, vertex2, vertex3, is_valid_triangle) in 5.x
        if isinstance(res, tuple):
            ps = [x for x in res if isinstance(x, unreal.Vector)]
            ok = res[-1] if isinstance(res[-1], bool) else True
        else:
            ps, ok = [], False
        if not ok or len(ps) != 3:
            bad += 1
            continue
        uvt = unreal.GeometryScriptUVTriangle()
        uvs = [unreal.Vector2D(*uv_fn(p)) for p in ps]
        uvt.set_editor_property('uv0', uvs[0])
        uvt.set_editor_property('uv1', uvs[1])
        uvt.set_editor_property('uv2', uvs[2])
        try:
            f = _gs_fn('set_mesh_triangle_u_vs')
        except AttributeError:
            f = _gs_fn('set_mesh_triangle_uvs')
        f(dm, 0, tid, uvt)
    return n, bad


def _tri_uv_pass_wrap(dm):
    """P40: UV.x = x / 100 along +X, UV.y = angle about X in turns, unwrapped per triangle so a triangle across the
    atan2 seam gets continuous values (up to ~1.02) instead of jumping 1 -> 0"""
    try:
        n = _gs_fn('get_num_triangle_i_ds')(dm)
    except AttributeError:
        n = _gs_fn('get_num_triangle_ids')(dm)
    _gs_fn('set_num_uv_sets')(dm, 1)
    try:
        fset = _gs_fn('set_mesh_triangle_u_vs')
    except AttributeError:
        fset = _gs_fn('set_mesh_triangle_uvs')
    bad = 0
    for tid in range(n):
        res = _gs_fn('get_triangle_positions')(dm, tid)
        ps = [x for x in res if isinstance(x, unreal.Vector)] if isinstance(res, tuple) else []
        ok = res[-1] if isinstance(res, tuple) and isinstance(res[-1], bool) else bool(ps)
        if not ok or len(ps) != 3:
            bad += 1
            continue
        a = [math.atan2(p.z, p.y) / (2 * math.pi) + 0.5 for p in ps]
        if max(a) - min(a) > 0.5:
            a = [x + 1.0 if x < 0.5 else x for x in a]
        uvt = unreal.GeometryScriptUVTriangle()
        for k, (p, av) in enumerate(zip(ps, a)):
            uvt.set_editor_property('uv%d' % k, unreal.Vector2D(p.x / 100.0, av))
        fset(dm, 0, tid, uvt)
    return n, bad


def _bounds(dm):
    b = _gs_fn('get_mesh_bounding_box')(dm)
    mn, mx = b.min, b.max
    return [round(mn.x, 1), round(mn.y, 1), round(mn.z, 1)], [round(mx.x, 1), round(mx.y, 1), round(mx.z, 1)]


def _z_to_x(dm):
    """rotate a mesh authored along +Z so that it points along +X (checked from the bounds, both signs tried)"""
    for pitch in (-90.0, 90.0):
        t = unreal.Transform(rotation=unreal.Rotator(roll=0.0, pitch=pitch, yaw=0.0))
        GS.GeometryScript_MeshTransforms.transform_mesh(dm, t)
        mn, mx = _bounds(dm)
        if mx[0] > 50 and mn[0] > -1:
            return pitch
        GS.GeometryScript_MeshTransforms.transform_mesh(dm, unreal.Transform(rotation=unreal.Rotator(roll=0.0, pitch=-pitch, yaw=0.0)))
    return None


def _save_mesh(dm, name, recompute=True):
    """recompute=True: smooth normals rebuilt by the static mesh build (the plume's own came out wrong: one side of the
    cone rendered black in the burner material's view-dependent terms); False keeps the mesh's normals (faceted chunks)"""
    path = FXMESH + '/' + name
    if E.does_asset_exist(path):
        sm = unreal.load_asset(path)
        opts = unreal.GeometryScriptCopyMeshToAssetOptions()
        opts.set_editor_property('enable_recompute_normals', recompute)
        opts.set_editor_property('enable_recompute_tangents', True)
        try:
            GS.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, sm, opts, unreal.GeometryScriptMeshWriteLOD())
        except TypeError:
            GS.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, sm, opts)
    else:
        opts = unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
        opts.set_editor_property('enable_recompute_normals', recompute)
        opts.set_editor_property('enable_recompute_tangents', True)
        opts.set_editor_property('enable_nanite', False)
        opts.set_editor_property('enable_collision', False)
        res = GS.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, path, opts)
        sm = res[0] if isinstance(res, tuple) else res
    if sm is None:
        raise RuntimeError('mesh %s not created' % name)
    E.save_asset(path, False)
    return sm


def _jitter(dm, amp, seed):
    """move every vertex by a smooth pseudo-random offset (chunky, irregular rock)"""
    import random
    rnd = random.Random(seed)
    nv = _gs_fn('get_vertex_count')(dm)
    ph = [rnd.uniform(0, 6.283) for _ in range(9)]
    for vid in range(nv):
        r = _gs_fn('get_vertex_position')(dm, vid)
        p = r[0] if isinstance(r, tuple) else r
        k = 0.035
        off = unreal.Vector(math.sin(p.y * k + ph[0]) + 0.6 * math.sin(p.z * k * 1.7 + ph[1]) + 0.4 * rnd.uniform(-1, 1),
                            math.sin(p.z * k + ph[2]) + 0.6 * math.sin(p.x * k * 1.7 + ph[3]) + 0.4 * rnd.uniform(-1, 1),
                            math.sin(p.x * k + ph[4]) + 0.6 * math.sin(p.y * k * 1.7 + ph[5]) + 0.4 * rnd.uniform(-1, 1))
        _gs_fn('set_vertex_position')(dm, vid, p + off * amp)


def _recompute_normals(dm):
    try:
        _gs_fn('recompute_normals')(dm, unreal.GeometryScriptCalculateNormalsOptions())
        return True
    except Exception as e:  # noqa: BLE001
        _log('recompute_normals failed', repr(e))
        return False


def make_meshes():
    out = {}
    opts = unreal.GeometryScriptPrimitiveOptions()
    # plume: open frustum along +X, x 0..100 cm, radius 50 at the nozzle -> 25 at the tip (0.9R -> 0.45R once scaled)
    dm = unreal.DynamicMesh()
    GS.GeometryScript_Primitives.append_cone(dm, opts, unreal.Transform(), 50.0, 25.0, 100.0, 40, 32, False,
                                             unreal.GeometryScriptPrimitiveOriginMode.BASE)
    pitch = _z_to_x(dm)

    def plume_uv(p):
        a = math.atan2(p.z, p.y) / (2 * math.pi) + 0.5
        return (p.x / 100.0, a)
    n, bad = _tri_uv_pass(dm, plume_uv)
    _recompute_normals(dm)
    _save_mesh(dm, 'SM_FX_PlumeCone')
    out['SM_FX_PlumeCone'] = {'pitch': pitch, 'bounds': _bounds(dm), 'tris': n, 'bad': bad}
    # hot disc: radius 50, facing +X (two-sided material), UV centred
    dm = unreal.DynamicMesh()
    GS.GeometryScript_Primitives.append_disc(dm, opts, unreal.Transform(), 50.0, 40, 4)
    GS.GeometryScript_MeshTransforms.transform_mesh(dm, unreal.Transform(rotation=unreal.Rotator(roll=0.0, pitch=-90.0, yaw=0.0)))
    n, bad = _tri_uv_pass(dm, lambda p: (p.y / 100.0 + 0.5, p.z / 100.0 + 0.5))
    _save_mesh(dm, 'SM_FX_Disc')
    out['SM_FX_Disc'] = {'bounds': _bounds(dm), 'tris': n, 'bad': bad}
    # P40/P41 vapor cone shell: an open collar along +X, x 0..100 cm, rim radius 50 at x 0 -> 15 at x 100 (P41 profile
    # r = 50 (0.30 + 0.70 (1 - x/100)^1.15): a cone hugging the body, not P40's flared trumpet); UV.x = x / 100, UV.y = angle
    # (seam triangles unwrapped: seam-free sines)
    dm = unreal.DynamicMesh()
    GS.GeometryScript_Primitives.append_cone(dm, opts, unreal.Transform(), 50.0, 50.0, 100.0, 48, 24, False,
                                             unreal.GeometryScriptPrimitiveOriginMode.BASE)
    nv = _gs_fn('get_vertex_count')(dm)
    for vid in range(nv):
        rr = _gs_fn('get_vertex_position')(dm, vid)
        p = rr[0] if isinstance(rr, tuple) else rr
        t = max(0.0, min(1.0, p.z / 100.0))
        rad = math.hypot(p.x, p.y)
        k = (50.0 * (0.30 + 0.70 * (1.0 - t) ** 1.15)) / rad if rad > 1e-3 else 1.0
        _gs_fn('set_vertex_position')(dm, vid, unreal.Vector(p.x * k, p.y * k, p.z))
    pitch_v = _z_to_x(dm)
    n, bad = _tri_uv_pass_wrap(dm)
    _recompute_normals(dm)
    _save_mesh(dm, 'SM_FX_VaporCone')
    out['SM_FX_VaporCone'] = {'pitch': pitch_v, 'bounds': _bounds(dm), 'tris': n, 'bad': bad}
    # debris: slab, chunk, shard (about 100 cm across; particle scale 0.05..0.45 gives 5..45 cm)
    specs = [('SM_FX_Chunk_Slab', (100.0, 70.0, 26.0), 7.0, 1),
             ('SM_FX_Chunk_Block', (70.0, 62.0, 55.0), 10.0, 2),
             ('SM_FX_Chunk_Shard', (100.0, 38.0, 22.0), 6.0, 3)]
    for name, (dx, dy, dz), amp, seed in specs:
        dm = unreal.DynamicMesh()
        GS.GeometryScript_Primitives.append_box(dm, opts, unreal.Transform(location=unreal.Vector(0, 0, -dz / 2)), dx, dy, dz, 2, 2, 1,
                                                unreal.GeometryScriptPrimitiveOriginMode.BASE)
        _jitter(dm, amp, seed)
        if name.endswith('Shard'):   # taper one end
            nv = _gs_fn('get_vertex_count')(dm)
            for vid in range(nv):
                r = _gs_fn('get_vertex_position')(dm, vid)
                p = r[0] if isinstance(r, tuple) else r
                k = 0.25 + 0.75 * (1 - (p.x + dx / 2) / dx)
                _gs_fn('set_vertex_position')(dm, vid, unreal.Vector(p.x, p.y * k, p.z * k))
        _gs_fn('set_per_face_normals')(dm)
        _save_mesh(dm, name, recompute=False)
        out[name] = {'bounds': _bounds(dm)}
    # P44: a torn, bent metal plate (~100 x 70 x 5 cm; particle scale 0.15..0.75) for crash / explosion debris (M_FX_Metal)
    dm = unreal.DynamicMesh()
    GS.GeometryScript_Primitives.append_box(dm, opts, unreal.Transform(location=unreal.Vector(0, 0, -2.5)), 100.0, 70.0, 5.0, 6, 4, 1,
                                            unreal.GeometryScriptPrimitiveOriginMode.BASE)
    nv = _gs_fn('get_vertex_count')(dm)
    for vid in range(nv):
        rr = _gs_fn('get_vertex_position')(dm, vid)
        p = rr[0] if isinstance(rr, tuple) else rr
        u, w = p.x / 50.0, p.y / 35.0
        bend = 14.0 * u * u + 6.0 * u * w - 4.0 * w * w           # curled and twisted
        taper = 1.0 - 0.35 * max(0.0, u) * (0.5 + 0.5 * w)       # one torn, narrower corner
        _gs_fn('set_vertex_position')(dm, vid, unreal.Vector(p.x, p.y * taper, p.z + bend))
    _jitter(dm, 2.5, 7)
    _gs_fn('set_per_face_normals')(dm)
    _save_mesh(dm, 'SM_FX_Plate', recompute=False)
    out['SM_FX_Plate'] = {'bounds': _bounds(dm)}
    return out


# ------------------------------------------------------------------------------------------------ materials
def _get_material(name):
    path = FXM + '/' + name
    if E.does_asset_exist(path):
        mat = unreal.load_asset(path)
    else:
        mat = AT.create_asset(name, FXM, unreal.Material, unreal.MaterialFactoryNew())
    M.delete_all_material_expressions(mat)
    return mat


class G:
    """tiny graph helper"""

    def __init__(self, mat):
        self.mat = mat
        self.x = -1200
        self.ok = []

    def node(self, cls, **props):
        n = M.create_material_expression(self.mat, cls, self.x, 0)
        self.x += 40
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, val):
        return self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))

    def vec(self, name, rgba):
        return self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*rgba))

    def const3(self, rgb):
        return self.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))

    def custom(self, code, inputs, out_type='CMOT_FLOAT3'):
        """inputs: list of (name, node, output_name)"""
        c = self.node(unreal.MaterialExpressionCustom)
        c.set_editor_property('code', code)
        c.set_editor_property('output_type', getattr(unreal.CustomMaterialOutputType, out_type))
        ins = []
        for nm, _, _ in inputs:
            ci = unreal.CustomInput()
            ci.set_editor_property('input_name', nm)
            ins.append(ci)
        c.set_editor_property('inputs', ins)
        for nm, src, outn in inputs:
            self.ok.append((nm, M.connect_material_expressions(src, outn, c, nm)))
        return c

    def to(self, node, prop, out=''):
        self.ok.append((str(prop), M.connect_material_property(node, out, prop)))


def _finish(mat, name, g):
    M.recompile_material(mat)
    E.save_asset(FXM + '/' + name, False)
    bad = [k for k, v in g.ok if not v]
    return {'connections': len(g.ok), 'failed': bad}


def _setup(mat, blend, lit=False, two_sided=False, sprites=False, meshes=False, ribbons=False):
    mat.set_editor_property('blend_mode', blend)
    mat.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT if lit else unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('two_sided', two_sided)
    if sprites:
        mat.set_editor_property('used_with_niagara_sprites', True)
    if meshes:
        mat.set_editor_property('used_with_niagara_mesh_particles', True)
    if ribbons:
        mat.set_editor_property('used_with_niagara_ribbons', True)


BURNER_HLSL = r'''
// m2: tuned for daylight under the game's histogram auto exposure (was blown out to white: a near-white core, Glow 8 and
// diamonds x2.15 put every channel far past the tonemapper's shoulder). Peak emissive ~3-9 x Glow/4 keeps the hue:
// a yellow-orange core (film light (1, .58, .28)) -> orange -> red-magenta -> a blue-violet tip; shock diamonds are
// yellow-white bands every 0.9 m, fading down the plume.
// P40 afterburner stage: ab = 0..1 arrives in the particle colour's G channel (x 0.5: the 2-particle burst halves the
// colour). ab = 0 (Level <= 1.1, normal flight) is exactly the m2 look. With ab the colour ramp stretches (a longer
// yellow-orange section), the diamonds become crisp lozenges (wide on the axis, narrow at the rim) every 0.9-1.2 m with
// darker gaps, 5-7 of them over the first ~half of the long plume, and the core near the nozzle gets hotter.
float ab = saturate(PC.g * 2.0);
float u = saturate(UV.x);
float Lm = max(PA, 0.05);              // plume length in metres (particle colour alpha)
float z = u * Lm;
float uc = pow(u, 1.0 + 0.35 * ab);     // colour coordinate: the hot section stretches with ab
float3 c0 = float3(1.0, 0.76, 0.40), c1 = float3(1.0, 0.58, 0.28), c2 = float3(1.0, 0.42, 0.16);
float3 c3 = float3(0.90, 0.30, 0.28), c4 = float3(0.58, 0.30, 0.78), c5 = float3(0.36, 0.36, 1.0);
float3 col = uc < 0.15 ? lerp(c0, c1, uc / 0.15) : (uc < 0.35 ? lerp(c1, c2, (uc - 0.15) / 0.2) : (uc < 0.55 ? lerp(c2, c3, (uc - 0.35) / 0.2)
           : (uc < 0.75 ? lerp(c3, c4, (uc - 0.55) / 0.2) : lerp(c4, c5, saturate((uc - 0.75) / 0.25)))));
float3 n = normalize(N);
float3 v = normalize(V);
float ndv = abs(dot(n, v));
float thick = pow(ndv, 1.2);                         // path length through the volume: bright centre, soft rim
float core = saturate(1.0 - z / (1.3 + 1.2 * ab)) * pow(ndv, 4.0 - 1.5 * ab);
col = lerp(col, float3(1.0, 0.74, 0.40), core * (0.35 + 0.25 * ab));  // hot yellow-orange core near the nozzle (not white)
float d0 = pow(abs(sin(z * 3.14159 / 0.9)), 6.0) * exp(-u / 0.75);
float sp = 0.9 + 0.3 * ab;                           // diamond spacing (m)
float ph = abs(frac(z / sp) - 0.5) * 2.0;            // 0 on a diamond's centre, 1 in the gap
float hw = 0.22 + 0.38 * pow(ndv, 1.5);              // lozenge: wide on the axis, narrow at the rim
float d1 = pow(saturate(1.0 - ph / hw), 1.4) * exp(-z / max(0.42 * Lm, 0.5)) * saturate(z / (0.35 * sp)) * (0.3 + 0.7 * pow(ndv, 1.5));
float d = lerp(d0, d1, ab);
col = lerp(col, float3(1.0, 0.86, 0.60), (0.45 + 0.2 * ab) * d);     // diamonds read whiter-yellow
float tip = saturate((1.0 - u) / 0.6);
tip = tip * sqrt(tip);
float vio = 1.0 + 2.0 * saturate((uc - 0.6) / 0.3);     // keep the blue-violet tip readable (it is dim and thin)
float base = saturate(u / 0.04 + 0.25);
float endon = 1.0 - 0.88 * pow(abs(dot(normalize(AX), v)), 1.5);
float band = lerp(0.8 + 1.4 * d, 0.36 + 2.5 * d, ab);   // afterburner: darker gaps, brighter diamonds
return col * PC.r * Glow * thick * band * tip * vio * base * endon;
'''

# P40: soft additive glow (sprites): the afterburner's heat halo at the nozzle and the sheath along the plume.
# emissive = particle colour x alpha x a round falloff that reaches 0 at the sprite edge.
GLOW_HLSL = r'''
float2 q = (UV - 0.5) * 2.0;
float r2 = dot(q, q);
float g = exp(-3.2 * r2) * (1.0 - smoothstep(0.55, 1.0, r2));
return PC * PA * g * Glow;
'''

# P40/P41 vapor cone shell (SM_FX_VaporCone mesh particles, translucent): UV.x = 0 at the rear rim -> 1 at the front, UV.y =
# angle (seam-free). Particle colour r = strength (snap-on x fade), g = phase (normalised age). Burst 2 (UE trap: a burst of
# 1 never activates): two coincident identical particles each draw 1 - sqrt(1 - o), which composes back to o.
# P41: dense and soft, no flow streaks (they read as a striped ring in game): a soft rear edge, ~0.9 opacity over the rear
# half thinning to the front, a slow low-frequency cloud breakup, and a soft silhouette (where the shell is seen edge-on it
# fades instead of drawing an outline).
VAPOR_OP_HLSL = r'''
float u = saturate(UV.x);
float a = UV.y * 6.28318;
float ph = saturate(PC.g);
float str = saturate(PC.r);
float rear = smoothstep(0.0, 0.20, u);                 // soft rear edge (condensation, not a line)
float body = pow(saturate(1.0 - u), 0.55);             // dense rear half, thinning toward the front
float cut = 1.0 - 0.8 * ph;                            // the front peels back as it fades back along the body
float front = 1.0 - smoothstep(cut - 0.40, cut, u);
float cloud = 0.90 + 0.06 * sin(a * 3.0 + u * 4.0 + ph * 2.0) + 0.04 * sin(a * 7.0 - u * 6.0 + 1.7);
float ndv = abs(dot(normalize(N), normalize(V)));
float edge = smoothstep(0.10, 0.70, ndv);              // soft silhouette: a thin shell seen edge-on fades (a cloud has no hard edge)
float o = saturate(0.95 * str * rear * body * front * cloud * edge * Dens);
return 1.0 - sqrt(1.0 - 0.999 * o);
'''

VAPOR_EM_HLSL = r'''
// a sun-lit cloud: albedo x E_sun / pi x (ambient + wrapped sun on the collar's normal + forward scatter), like the dust's floor
float3 S = max(SI, Fallback * float3(1.0, 0.92, 0.80));
float3 Ld = dot(LD, LD) > 1e-4 ? normalize(LD) : float3(0.0, 0.0, 1.0);
float wrap = saturate(0.5 + 0.5 * dot(normalize(N), Ld));
float fw = pow(saturate(dot(-normalize(V), Ld)), 4.0);
return float3(0.95, 0.97, 1.02) * S * 0.31831 * (0.55 + 0.85 * wrap + 0.5 * fw) * Bright;
'''

DISC_HLSL = r'''
float r = saturate(length(UV - 0.5) * 2.0);
float3 col = lerp(float3(1.0, 0.80, 0.50), float3(1.0, 0.45, 0.14), r);
float edge = 1.0 - smoothstep(0.85, 1.0, r);
return col * 1.2 * lerp(1.0, 0.3, r) * edge * PC.r * Glow;
'''

SPARK_HLSL = r'''
float x = (UV.x - 0.5) * 2.0;
float y = UV.y;
float across = exp(-x * x * 5.0);
float along = smoothstep(0.0, 0.25, y) * smoothstep(1.0, 0.6, y);
return PC * across * along * PA * Glow;
'''

LINE_HLSL = r'''
float x = (UV.x - 0.5) * 2.0;
float across = exp(-x * x * 6.0);
float along = sin(saturate(UV.y) * 3.14159);
return across * along * PA;
'''

CRACK_HLSL = r'''
float fis = T.r, halo = T.g, centre = T.b;
return saturate(fis * 1.0 + centre * 0.85 + halo * 0.55);
'''


def make_materials():
    out = {}
    B = unreal.BlendMode
    MP = unreal.MaterialProperty
    tex_puff = unreal.load_asset(FXT + '/T_FX_Puff')
    tex_chip = unreal.load_asset(FXT + '/T_FX_Chip')
    tex_crack = unreal.load_asset(FXT + '/T_FX_Crack')

    # --- afterburner plume (mesh particles): additive, unlit, two-sided; particle colour r = intensity, a = length (m)
    name = 'M_FX_Burner'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, two_sided=True, meshes=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    nrm = g.node(unreal.MaterialExpressionVertexNormalWS)
    cam = g.node(unreal.MaterialExpressionCameraVectorWS)
    # plume axis in world = the mesh tangent (UV.x runs along the plume). A Local->World transform of (1,0,0) gave the
    # wrong axis on Niagara mesh particles (the side view came out end-on-dimmed).
    tr = g.node(unreal.MaterialExpressionVertexTangentWS)
    glow = g.scalar('Glow', 1.6)
    c = g.custom(BURNER_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('PA', pc, 'A'), ('N', nrm, ''), ('V', cam, ''), ('AX', tr, ''), ('Glow', glow, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    # --- hot disc
    name = 'M_FX_BurnerDisc'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, two_sided=True, meshes=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    glow = g.scalar('Glow', 3.0)
    c = g.custom(DISC_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('Glow', glow, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    # --- P40 afterburner heat glow (sprites): additive, unlit, round soft falloff
    name = 'M_FX_Glow'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, sprites=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    glow = g.scalar('Glow', 1.0)
    c = g.custom(GLOW_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('PA', pc, 'A'), ('Glow', glow, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    # --- P40 vapor cone shell (mesh particles): translucent, unlit, sun-scaled white, two-sided
    name = 'M_FX_Vapor'
    mat = _get_material(name)
    _setup(mat, B.BLEND_TRANSLUCENT, two_sided=True, meshes=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    nrm = g.node(unreal.MaterialExpressionVertexNormalWS)
    cam = g.node(unreal.MaterialExpressionCameraVectorWS)
    dens = g.scalar('Density', 1.0)
    op = g.custom(VAPOR_OP_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('N', nrm, ''), ('V', cam, ''), ('Dens', dens, '')], 'CMOT_FLOAT1')
    g.to(op, MP.MP_OPACITY)
    try:
        sil = g.node(unreal.MaterialExpressionSkyAtmosphereLightIlluminance)
        sdir = g.node(unreal.MaterialExpressionSkyAtmosphereLightDirection)
    except Exception:  # noqa: BLE001
        sil = g.const3((0.0, 0.0, 0.0))
        sdir = g.const3((0.0, 0.0, 1.0))
    fb = g.scalar('SunLux', 9.0)
    br = g.scalar('Bright', 1.0)
    em = g.custom(VAPOR_EM_HLSL, [('SI', sil, ''), ('LD', sdir, ''), ('V', cam, ''), ('N', nrm, ''), ('Fallback', fb, ''), ('Bright', br, '')])
    g.to(em, MP.MP_EMISSIVE_COLOR)
    try:
        mat.set_editor_property('compute_fog_per_pixel', True)
    except Exception:  # noqa: BLE001
        pass
    out[name] = _finish(mat, name, g)

    # --- dust / snow / spray puffs (sprites): lit translucent, 2x2 sub-UV sheet, soft depth
    # m2 fixes: (1) black smoke when backlit / in shadow: a camera-facing lit sprite gets no sun from behind, so an emissive
    # floor tied to the sun's illuminance at the pixel (SkyAtmosphereLightIlluminance: follows the game's sun and time of
    # day) keeps it tan-grey: BaseColor x E_sun / pi x (AmbientFloor + ForwardScatter x (view toward the sun)^4); backlit
    # dust glows as real dust does. (2) camera fade: opacity x saturate((PixelDepth - CamFadeNear) / (CamFadeFar -
    # CamFadeNear)) (3 -> 7 m), so a cloud the camera is inside never covers the screen.
    name = 'M_FX_Smoke'
    mat = _get_material(name)
    _setup(mat, B.BLEND_TRANSLUCENT, lit=True, sprites=True)
    mat.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)   # 'Surface ForwardShading': sun + sky per pixel
    g = G(mat)
    t = g.node(unreal.MaterialExpressionParticleSubUV, texture=tex_puff)
    t.set_editor_property('blend', True)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    soft = g.scalar('SoftDepth', 80.0)
    df = g.node(unreal.MaterialExpressionDepthFade)
    g.ok.append(('df', M.connect_material_expressions(soft, '', df, 'FadeDistance')))
    rgb = g.node(unreal.MaterialExpressionMultiply)
    g.ok += [('rgbA', M.connect_material_expressions(t, 'RGB', rgb, 'A')), ('rgbB', M.connect_material_expressions(pc, '', rgb, 'B'))]
    g.to(rgb, MP.MP_BASE_COLOR)
    pd = g.node(unreal.MaterialExpressionPixelDepth)
    near = g.scalar('CamFadeNear', 300.0)
    far = g.scalar('CamFadeFar', 700.0)
    op = g.custom('return saturate(TA * PA * DF * saturate((PD - Near) / max(Far - Near, 1.0)));',
                  [('TA', t, 'A'), ('PA', pc, 'A'), ('DF', df, ''), ('PD', pd, ''), ('Near', near, ''), ('Far', far, '')], 'CMOT_FLOAT1')
    g.to(op, MP.MP_OPACITY)
    try:
        sil = g.node(unreal.MaterialExpressionSkyAtmosphereLightIlluminance)
        sdir = g.node(unreal.MaterialExpressionSkyAtmosphereLightDirection)
        sun_ok = True
    except Exception as e:  # noqa: BLE001
        _log('sky atmosphere light nodes unavailable', repr(e))
        sil = g.const3((0.0, 0.0, 0.0))
        sdir = g.const3((0.0, 0.0, 1.0))
        sun_ok = False
    cam = g.node(unreal.MaterialExpressionCameraVectorWS)
    amb = g.scalar('AmbientFloor', 0.85)
    fwd = g.scalar('ForwardScatter', 1.0)
    fb = g.scalar('SunLux', 9.0)
    em = g.custom(r"""
// sun illuminance: the atmosphere light's at this pixel, never below SunLux (the game's sun: 10 lux; the atmosphere
// node returned almost nothing for translucency in the previews)
float3 S = max(SI, Fallback * float3(1.0, 0.92, 0.80));   // a warm daylight sun, like the ground's
float3 Ld = dot(LD, LD) > 1e-4 ? normalize(LD) : float3(0.0, 0.0, 1.0);
float3 v = normalize(V);
float ndl = saturate(dot(v, Ld));                 // the camera-facing sprite's own sun term (frontlit)
float fw = pow(saturate(dot(-v, Ld)), 4.0);       // looking toward the sun: forward scattering
return BC * S * (0.31831 * (Amb * (1.0 - 0.8 * ndl) + Fwd * fw));
""", [('BC', rgb, ''), ('SI', sil, ''), ('LD', sdir, ''), ('V', cam, ''), ('Amb', amb, ''), ('Fwd', fwd, ''), ('Fallback', fb, '')])
    g.to(em, MP.MP_EMISSIVE_COLOR)
    rough = g.node(unreal.MaterialExpressionConstant, r=1.0)
    g.to(rough, MP.MP_ROUGHNESS)
    try:
        mat.set_editor_property('compute_fog_per_pixel', True)
    except Exception:  # noqa: BLE001
        pass
    out[name] = _finish(mat, name, g)
    out[name]['sun_nodes'] = sun_ok

    # --- chips / droplets (sprites): masked, lit, hard silhouette
    name = 'M_FX_Chip'
    mat = _get_material(name)
    _setup(mat, B.BLEND_MASKED, lit=True, two_sided=True, sprites=True)
    g = G(mat)
    t = g.node(unreal.MaterialExpressionTextureSample, texture=tex_chip)
    t.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    a = g.node(unreal.MaterialExpressionMultiply)
    g.ok += [('aA', M.connect_material_expressions(t, 'A', a, 'A')), ('aB', M.connect_material_expressions(pc, 'A', a, 'B'))]
    g.to(pc, MP.MP_BASE_COLOR)   # ParticleColor's default output is RGB ('RGB' is not an output name)
    g.to(a, MP.MP_OPACITY_MASK)
    rough = g.node(unreal.MaterialExpressionConstant, r=0.7)
    g.to(rough, MP.MP_ROUGHNESS)
    out[name] = _finish(mat, name, g)

    # --- sparks (velocity-aligned sprites): additive, colour = blackbody from Niagara
    name = 'M_FX_Spark'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, sprites=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    glow = g.scalar('Glow', 1.0)
    c = g.custom(SPARK_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('PA', pc, 'A'), ('Glow', glow, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    # --- debris chunks (mesh particles): lit, colour from the particle; m2: masked with a dithered camera-distance fade
    # (a chunk flying past the camera dissolves inside CamFadeFar instead of filling the screen)
    name = 'M_FX_Debris'
    mat = _get_material(name)
    _setup(mat, B.BLEND_MASKED, lit=True, meshes=True)
    g = G(mat)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    g.to(pc, MP.MP_BASE_COLOR)   # ParticleColor's default output is RGB ('RGB' is not an output name)
    pd = g.node(unreal.MaterialExpressionPixelDepth)
    near = g.scalar('CamFadeNear', 150.0)
    far = g.scalar('CamFadeFar', 350.0)
    sp = g.node(unreal.MaterialExpressionScreenPosition)
    # interleaved gradient noise on the pixel position: a screen-door dissolve (TSR smooths it); mask clip 0.333
    fd = g.custom('float f = saturate((PD - Near) / max(Far - Near, 1.0));\n'
                  'float n = frac(52.9829189 * frac(dot(PP.xy, float2(0.06711056, 0.00583715))));\n'
                  'return f >= 0.999 ? 1.0 : (f > n ? 1.0 : 0.0);',
                  [('PD', pd, ''), ('Near', near, ''), ('Far', far, ''), ('PP', sp, 'PixelPosition')], 'CMOT_FLOAT1')
    g.to(fd, MP.MP_OPACITY_MASK)
    rough = g.node(unreal.MaterialExpressionConstant, r=0.88)
    g.to(rough, MP.MP_ROUGHNESS)
    out[name] = _finish(mat, name, g)

    # --- wind lines (velocity-aligned sprites): translucent unlit thin streaks
    name = 'M_FX_WindLine'
    mat = _get_material(name)
    _setup(mat, B.BLEND_TRANSLUCENT, sprites=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    c = g.custom(LINE_HLSL, [('UV', uv, ''), ('PA', pc, 'A')], 'CMOT_FLOAT1')
    g.to(pc, MP.MP_EMISSIVE_COLOR)
    g.to(c, MP.MP_OPACITY)
    out[name] = _finish(mat, name, g)

    # --- ground crack decal (DecalComponent): dark fissures + crushed centre + scuff halo, fades with the decal
    name = 'M_Crack'
    mat = _get_material(name)
    mat.set_editor_property('material_domain', unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property('blend_mode', B.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    g = G(mat)
    t = g.node(unreal.MaterialExpressionTextureSampleParameter2D, texture=tex_crack, parameter_name='CrackTex')
    t.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    cov = g.custom(CRACK_HLSL, [('T', t, '')], 'CMOT_FLOAT1')
    life = g.node(unreal.MaterialExpressionDecalLifetimeOpacity)
    op = g.scalar('Opacity', 1.0)
    m1 = g.node(unreal.MaterialExpressionMultiply)
    g.ok += [('m1A', M.connect_material_expressions(cov, '', m1, 'A')), ('m1B', M.connect_material_expressions(life, '', m1, 'B'))]
    m2 = g.node(unreal.MaterialExpressionMultiply)
    g.ok += [('m2A', M.connect_material_expressions(m1, '', m2, 'A')), ('m2B', M.connect_material_expressions(op, '', m2, 'B'))]
    col = g.vec('Color', (0.012, 0.011, 0.010, 1.0))
    g.to(col, MP.MP_BASE_COLOR)
    g.to(m2, MP.MP_OPACITY)
    rough = g.node(unreal.MaterialExpressionConstant, r=0.95)
    g.to(rough, MP.MP_ROUGHNESS)
    out[name] = _finish(mat, name, g)
    make_materials_p44(out)
    out['assigned'] = assign_mesh_materials()
    return out


# ------------------------------------------------------------------------------------------------ P44 materials
# M_FX_Bolt (blaster bolt / tracer / muzzle petals: custom-aligned streak sprites, UV.y along): a white-hot core inside a
# coloured halo, tapered at both ends. PC = the colour x brightness, PA = alpha.
BOLT_HLSL = r'''
float x = (UV.x - 0.5) * 2.0;
float y = UV.y;
float halo = exp(-x * x * 5.0);
float core = exp(-x * x * 70.0);
float along = smoothstep(0.0, 0.3, y) * smoothstep(1.0, 0.7, y);
float pk = max(max(PC.r, PC.g), PC.b);
return (PC * halo * 0.6 + float3(1.0, 1.0, 1.0) * pk * core) * along * PA * Glow;
'''
# M_FX_Fire (fireball, burning debris, flames: additive puffs on T_FX_Puff's 2 x 2 sheet): PC = the emissive colour
# (temperature ramp x brightness, set by Niagara), PA = opacity; soft depth fade and the same camera fade as the dust.
FIRE_HLSL = r'''
float d = pow(saturate((TA - 0.1) / 0.9), 1.4);   // no faint square fringes at high emission
float cf = saturate((PD - Near) / max(Far - Near, 1.0));
return PC * (0.55 + 0.45 * TR.r) * d * PA * DF * cf * Glow;
'''
# M_FX_Ring (punch shock ring, explosion heat ring): a thin soft ring at 0.8 of the sprite radius
RING_HLSL = r'''
float2 q = (UV - 0.5) * 2.0;
float r = length(q);
float ring = exp(-pow((r - 0.80) / W, 2.0)) * (1.0 - smoothstep(0.94, 1.0, r));
return PC * PA * ring * Glow;
'''
# M_FX_Metal (debris plates, mesh particles): lit, metallic, dithered camera fade (as M_FX_Debris); particle alpha < 1 =
# hot metal: emissive (1 - PA) x orange x Hot
METAL_EM_HLSL = 'return (1.0 - saturate(PA)) * float3(1.0, 0.32, 0.06) * Hot;'
DITHER_HLSL = ('float f = saturate((PD - Near) / max(Far - Near, 1.0));\n'
               'float n = frac(52.9829189 * frac(dot(PP.xy, float2(0.06711056, 0.00583715))));\n'
               'return f >= 0.999 ? 1.0 : (f > n ? 1.0 : 0.0);')


def make_materials_p44(out):
    B = unreal.BlendMode
    MP = unreal.MaterialProperty
    tex_puff = unreal.load_asset(FXT + '/T_FX_Puff')
    tex_chip = unreal.load_asset(FXT + '/T_FX_Chip')
    tex_scorch = unreal.load_asset(FXT + '/T_FX_Scorch')

    name = 'M_FX_Bolt'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, sprites=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    glow = g.scalar('Glow', 1.0)
    c = g.custom(BOLT_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('PA', pc, 'A'), ('Glow', glow, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    name = 'M_FX_Fire'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, sprites=True)
    g = G(mat)
    t = g.node(unreal.MaterialExpressionParticleSubUV, texture=tex_puff)
    t.set_editor_property('blend', True)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    soft = g.scalar('SoftDepth', 100.0)
    df = g.node(unreal.MaterialExpressionDepthFade)
    g.ok.append(('df', M.connect_material_expressions(soft, '', df, 'FadeDistance')))
    pd = g.node(unreal.MaterialExpressionPixelDepth)
    near = g.scalar('CamFadeNear', 300.0)
    far = g.scalar('CamFadeFar', 700.0)
    glow = g.scalar('Glow', 1.0)
    c = g.custom(FIRE_HLSL, [('TA', t, 'A'), ('TR', t, 'RGB'), ('PC', pc, ''), ('PA', pc, 'A'), ('DF', df, ''), ('PD', pd, ''),
                             ('Near', near, ''), ('Far', far, ''), ('Glow', glow, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    name = 'M_FX_Ring'
    mat = _get_material(name)
    _setup(mat, B.BLEND_ADDITIVE, sprites=True)
    g = G(mat)
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    glow = g.scalar('Glow', 1.0)
    w = g.scalar('Width', 0.07)
    c = g.custom(RING_HLSL, [('UV', uv, ''), ('PC', pc, ''), ('PA', pc, 'A'), ('Glow', glow, ''), ('W', w, '')])
    g.to(c, MP.MP_EMISSIVE_COLOR)
    out[name] = _finish(mat, name, g)

    # glass shards (sprites): masked, lit, glossy; colour above 1 is a glint (emissive (PC - 1) x Glint)
    name = 'M_FX_Glass'
    mat = _get_material(name)
    _setup(mat, B.BLEND_MASKED, lit=True, two_sided=True, sprites=True)
    g = G(mat)
    t = g.node(unreal.MaterialExpressionTextureSample, texture=tex_chip)
    t.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    glint = g.scalar('Glint', 2.0)
    bc = g.custom('return min(PC, float3(1.0, 1.0, 1.0));', [('PC', pc, '')])
    g.to(bc, MP.MP_BASE_COLOR)
    em = g.custom('return max(PC - 1.0, 0.0) * Glint;', [('PC', pc, ''), ('Glint', glint, '')])
    g.to(em, MP.MP_EMISSIVE_COLOR)
    a = g.node(unreal.MaterialExpressionMultiply)
    g.ok += [('aA', M.connect_material_expressions(t, 'A', a, 'A')), ('aB', M.connect_material_expressions(pc, 'A', a, 'B'))]
    g.to(a, MP.MP_OPACITY_MASK)
    g.to(g.node(unreal.MaterialExpressionConstant, r=0.12), MP.MP_ROUGHNESS)
    g.to(g.node(unreal.MaterialExpressionConstant, r=0.3), MP.MP_METALLIC)
    out[name] = _finish(mat, name, g)

    # debris metal plates (mesh particles)
    name = 'M_FX_Metal'
    mat = _get_material(name)
    _setup(mat, B.BLEND_MASKED, lit=True, two_sided=True, meshes=True)
    g = G(mat)
    pc = g.node(unreal.MaterialExpressionParticleColor)
    g.to(pc, MP.MP_BASE_COLOR)
    hot = g.scalar('Hot', 8.0)
    em = g.custom(METAL_EM_HLSL, [('PA', pc, 'A'), ('Hot', hot, '')])
    g.to(em, MP.MP_EMISSIVE_COLOR)
    g.to(g.scalar('Metallic', 0.75), MP.MP_METALLIC)
    g.to(g.scalar('Roughness', 0.42), MP.MP_ROUGHNESS)
    pd = g.node(unreal.MaterialExpressionPixelDepth)
    near = g.scalar('CamFadeNear', 150.0)
    far = g.scalar('CamFadeFar', 350.0)
    sp = g.node(unreal.MaterialExpressionScreenPosition)
    fd = g.custom(DITHER_HLSL, [('PD', pd, ''), ('Near', near, ''), ('Far', far, ''), ('PP', sp, 'PixelPosition')], 'CMOT_FLOAT1')
    g.to(fd, MP.MP_OPACITY_MASK)
    out[name] = _finish(mat, name, g)

    # blaster scorch (DecalComponent, projecting into the surface): soot from T_FX_Scorch (R = soot, G = hot core), fades
    # with the decal's fade; Glow (0) can light the core (a MID).
    name = 'M_ScorchDecal'
    mat = _get_material(name)
    mat.set_editor_property('blend_mode', B.BLEND_TRANSLUCENT)   # before the domain: a decal never compiles as Opaque
    mat.set_editor_property('material_domain', unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    g = G(mat)
    t = g.node(unreal.MaterialExpressionTextureSampleParameter2D, texture=tex_scorch, parameter_name='ScorchTex')
    t.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    life = g.node(unreal.MaterialExpressionDecalLifetimeOpacity)
    op = g.scalar('Opacity', 1.0)
    o = g.custom('return saturate(T.r * Life * Op);', [('T', t, ''), ('Life', life, ''), ('Op', op, '')], 'CMOT_FLOAT1')
    g.to(o, MP.MP_OPACITY)
    g.to(g.vec('Color', (0.018, 0.016, 0.014, 1.0)), MP.MP_BASE_COLOR)
    gl = g.scalar('Glow', 0.0)
    em = g.custom('return T.g * float3(1.0, 0.35, 0.08) * Glow * Life;', [('T', t, ''), ('Glow', gl, ''), ('Life', life, '')])
    g.to(em, MP.MP_EMISSIVE_COLOR)
    g.to(g.node(unreal.MaterialExpressionConstant, r=0.95), MP.MP_ROUGHNESS)
    out[name] = _finish(mat, name, g)


MESH_MATS = {'SM_FX_PlumeCone': 'M_FX_Burner', 'SM_FX_Disc': 'M_FX_BurnerDisc', 'SM_FX_VaporCone': 'M_FX_Vapor', 'SM_FX_Chunk_Slab': 'M_FX_Debris',
             'SM_FX_Chunk_Block': 'M_FX_Debris', 'SM_FX_Chunk_Shard': 'M_FX_Debris', 'SM_FX_Plate': 'M_FX_Metal'}


def assign_mesh_materials():
    out = {}
    for sm_name, m_name in MESH_MATS.items():
        sm = unreal.load_asset(FXMESH + '/' + sm_name)
        mat = unreal.load_asset(FXM + '/' + m_name)
        if not sm or not mat:
            out[sm_name] = 'missing'
            continue
        sm.set_material(0, mat)
        E.save_asset(FXMESH + '/' + sm_name, False)
        out[sm_name] = m_name
    return out
