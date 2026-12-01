import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
# Robot Jet World fx: Niagara systems as data + the builder (exec'd by build_fx.py in the side project's commandlet).
#
# Every emitter starts from the engine's Minimal emitter (InitializeParticle + ParticleState) and is driven by
# SetParameters modules whose values are HLSL expressions (the MegaJam approach): one line per attribute.
# Units: cm, s, linear colour. rand(x) is 0..x. NA = Particles.NormalizedAge.
# User parameters reach expressions through emitter variables (an expression cannot read User.* directly):
# each emitter writes Emitter.<X> = User.<X> (linked) in its emitter update stage first.
#
# Space conventions (see README): one-shot ground effects are LOCAL space, spawned at the ground hit point with +X = travel
# direction (yaw), +Z = up; the ground is local z = 0 (bounces happen there). Continuous trailing effects (Wake, JetWash,
# ScrapeSparks, Sparks) simulate in WORLD space so they stay behind a moving component; their spawn offsets and directions
# are rotated by the component transform (Engine.Owner.SystemLocalToWorld) and their ground is the component's z.
# The afterburner and wind lines are LOCAL and attached (+X = exhaust / flight direction).
import json

import unreal

L = {}
exec(open(f'{RJ_ROOT}/Tools/fx/fxlib.py').read(), L)
call = L['call']
sysref = L['sysref']
si = L['set_input']
FX = L['FX']
FXM = L['FXM']
FXMESH = L['FXMESH']
E = unreal.EditorAssetLibrary

TYPES = {'pos': '/Script/Niagara.NiagaraPosition', 'v3': '/Script/CoreUObject.Vector3f', 'v2': '/Script/CoreUObject.Vector2f',
         'f': '/Script/Niagara.NiagaraFloat', 'col': '/Script/CoreUObject.LinearColor', 'i': '/Script/Niagara.NiagaraInt32',
         'q': '/Script/CoreUObject.Quat4f', 'b': '/Script/Niagara.NiagaraBool', 'v4': '/Script/CoreUObject.Vector4f'}
ATTR = {'Position': 'pos', 'Velocity': 'v3', 'Color': 'col', 'SpriteSize': 'v2', 'SpriteRotation': 'f', 'SubImageIndex': 'f',
        'Scale': 'v3', 'MeshOrientation': 'q', 'MeshIndex': 'i', 'LightRadius': 'f', 'SpriteFacing': 'v3', 'SpriteAlignment': 'v3',
        'Dir': 'v3', 'Axis': 'v3', 'BaseColor': 'col', 'BaseSize': 'v2', 'Origin': 'pos', 'WaterB': 'b', 'Tint': 'col'}


def _type(full):
    short = full.split('.', 1)[1]
    return {'refPath': TYPES[ATTR.get(short, 'f')]}


# ------------------------------------------------------------------------------------------------ expression helpers
def f(x):
    return repr(float(x))


def r(a, b):
    return '(%s + rand(%s))' % (f(a), f(b - a))


def s(a):
    return '(rand(%s) - %s)' % (f(2 * a), f(a))


def c4(rr, g, b, a=1.0):
    return 'float4(%s, %s, %s, %s)' % (f(rr), f(g), f(b), f(a))


NA = 'Particles.NormalizedAge'
DT = 'Engine.DeltaTime'


def fade(i, o):
    return '(saturate(%s / %s) * saturate((1.0 - %s) / %s))' % (NA, f(i), NA, f(o))


HDIR = ('Particles.Dir', '=normalize(float3(%s, %s, 0.0) + float3(0.0001, 0.0, 0.0))' % (s(1), s(1)))   # random horizontal
SDIR = ('Particles.Dir', '=normalize(float3(%s, %s, %s) + float3(0.0001, 0.0, 0.0))' % (s(1), s(1), s(1)))   # random 3D
SUB4 = ('Particles.SubImageIndex', '=floor(rand(3.999))')
ROT = ('Particles.SpriteRotation', '=rand(360.0)')
SPIN0 = ('Particles.Spin', '=' + s(1.0))


def spin_upd(deg):
    return ('Particles.SpriteRotation', '=Particles.SpriteRotation + Particles.Spin * %s * %s' % (f(deg), DT))


B0 = ('Particles.Bounces', '=0.0')
INTEG = ('Particles.Position', '=Particles.Position + Particles.Velocity * ' + DT)


def drag_grav(drag, grav=0.0, buoy=0.0):
    """velocity: exponential drag (1/s) and gravity (cm/s^2, negative = down) + buoyancy"""
    return ('Particles.Velocity', '=Particles.Velocity * exp(-%s * %s) + float3(0.0, 0.0, %s) * %s' % (f(drag), DT, f(grav + buoy), DT))


def bounce_stages(ground='0.0', rest=0.4, fric=0.7, once=True):
    """one bounce off the plane z = ground (then slide): returns update stages (lists of entries) to run in order.
    hit = the particle would cross the plane this frame while moving down."""
    hit = 'step(Particles.Position.z + Particles.Velocity.z * %s, %s) * step(Particles.Velocity.z, 0.0)' % (DT, ground)
    e = '(%s * step(Particles.Bounces, 0.5))' % f(rest) if once else f(rest)
    return [
        [('Particles.Hit', '=' + hit)],
        [('Particles.Velocity', '=lerp(Particles.Velocity, float3(Particles.Velocity.x * %s, Particles.Velocity.y * %s, '
                                '-Particles.Velocity.z * %s), Particles.Hit)' % (f(fric), f(fric), e)),
         ],
        [('Particles.Bounces', '=Particles.Bounces + Particles.Hit')],
        [INTEG],
        [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, max(Particles.Position.z, %s))' % ground)],
    ]


def wdir(d):
    """a local direction rotated into world (world-space emitters)"""
    return 'mul(float4(%s, 0.0), Engine.Owner.SystemLocalToWorld).xyz' % d


def wpos(p):
    """a local offset placed in world (world-space emitters)"""
    return '(Engine.Owner.Position + %s)' % wdir(p)


def color(base, alpha):
    return ('Particles.Color', '=float4(%s.rgb, %s.a * %s)' % (base, base, alpha))


def emitter(name, life, spawn, update, rend, rate=None, burst=None, burst_time=None, prob=None, loop=('inf', 0), local=True,
            bounds=((-500, -500, -100), (500, 500, 500)), emit_vars=(), emit_calc=()):
    if burst == 1:
        # UE 5.9 trap (tested): a system with a SpawnBurst_Instantaneous count of exactly 1 never activates. Burst 2 of
        # identical particles, each at half intensity (colour x 0.5; additive meshes and lights sum back to 1). Their
        # random terms come from emitter-level values so both particles stay identical. (Hiding all but UniqueID 0 did
        # not work: the IDs of a new instance do not always start at 0.)
        burst = 2
        names = {n for st in update for n, _ in st}
        last = [(n, '=Particles.Color * float4(0.5, 0.5, 0.5, 1.0)') for n in ('Particles.Color',) if n in names]
        update = [list(st) for st in update] + [last]
        single = True
    else:
        single = False
    return dict(single=single, name=name, life=life, spawn=spawn, update=update, rend=rend, rate=rate, burst=burst, burst_time=burst_time,
                prob=prob, loop=loop, local=local, bounds=bounds, emit_vars=list(emit_vars), emit_calc=[list(x) if isinstance(x, list) else x for x in emit_calc])


def sprite(mat, align='Unaligned', facing='FaceCamera', sub=(1, 1), sort='None', shadows=False, hint=0):
    return dict(kind='sprite', mat=mat, align=align, facing=facing, sub=sub, sort=sort, shadows=shadows, hint=hint)


def mesh(meshes, shadows=False, hint=0):
    return dict(kind='mesh', meshes=meshes, shadows=shadows, hint=hint)


def light(affect_translucency=True):
    return dict(kind='light', translucency=affect_translucency)


DUST = (0.42, 0.385, 0.335)
ROOF_DUST = (0.42, 0.40, 0.37)
ASPHALT = (0.055, 0.053, 0.05)
CONCRETE = (0.25, 0.24, 0.22)
SNOW = (0.86, 0.89, 0.94)
SPRAY = (0.80, 0.85, 0.89)
ONCE = lambda d: ('once', d)  # noqa: E731

SPECS = {}

# ================================================================================================ afterburner
# One system per nozzle, attached to the Burner_L / Burner_R / Burner_C socket (+X = exhaust). Built for the foot nozzle
# R = 0.428 m: plume 6.5R = 2.78 m (cone 0.9R -> 0.45R, starting 0.25R inside), disc 0.5R recessed 0.4R, light at 0.25 L.
# Scale the component by R / 0.428 for another nozzle (centre: 0.284 / 0.428 = 0.664).
# Le = Level x (0.7 + 0.3 Throttle); flicker U(0.86, 1.12) and length jitter U(0.93, 1.07) every frame;
# length = (0.35 + 0.65 min(Le, 1) + 0.12 max(Le - 1, 0)) x (1 + 1.1 AB); radius x (1 + 0.15 max(Le - 1, 0)); off below Le 0.003.
# P40 afterburner stage: AB = saturate((Le - 1.1) / 1.4) (0 for normal flight, Level <= 1.1; 1 from Level 2.5): the plume
# grows to ~2.6x (7.2 m at Level 2.5-3), the material switches to crisp shock diamonds (AB rides in the colour's G),
# intensity Ie = min(Le, 1) + 0.45 max(Le - 1, 0) (compressed: the hue survives the tonemapper), a heat halo at the
# nozzle exit (Halo) and a soft glow sheath along the plume (Sheath) scale with AB, the light grows x (1 + 0.8 AB).
R0 = 42.8
PLUME_L = 6.5 * R0
BURN_VARS = [('Emitter.Level', 'L:User.Level'), ('Emitter.Throttle', 'L:User.Throttle')]
BURN_CALC = [('Emitter.Le', '=max(Emitter.Level, 0.0) * (0.7 + 0.3 * saturate(Emitter.Throttle))'),
             ('Emitter.Flicker', '=0.86 + rand(0.26)'), ('Emitter.Jit', '=0.93 + rand(0.14)')]
BURN_CALC2 = [('Emitter.AB', '=saturate((Emitter.Le - 1.1) / 1.4)'),
              ('Emitter.Ie', '=min(Emitter.Le, 1.0) + 0.45 * max(Emitter.Le - 1.0, 0.0)')]
ON = 'step(0.003, Emitter.Le)'
FLICK = ('Particles.Flicker', '=Emitter.Flicker')     # per frame, from the emitter: the 2 burst particles stay identical
JIT = ('Particles.Jit', '=Emitter.Jit')
LEN = '((0.35 + 0.65 * min(Emitter.Le, 1.0) + 0.12 * max(Emitter.Le - 1.0, 0.0)) * (1.0 + 1.1 * Emitter.AB) * Particles.Jit)'
RADS = '(1.0 + 0.15 * max(Emitter.Le - 1.0, 0.0))'
FOREVER = ('inf', 100000.0)
BB = ((-80, -280, -280), (1150, 280, 280))
SPECS['NS_Afterburner'] = dict(user=[('Level', 1.0), ('Throttle', 1.0)], emitters=[
    emitter('Plume', '1000000.0',
            [[('Particles.Position', '=float3(%s, 0.0, 0.0)' % f(-0.25 * R0)), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)'),
              ('Particles.MeshOrientation', '=float4(0.0, 0.0, 0.0, 1.0)')]],
            [[FLICK, JIT],
             [('Particles.Scale', '=float3(%s * %s, %s * %s, %s * %s) * %s' % (f(PLUME_L / 100), LEN, f(0.9 * R0 / 50), RADS, f(0.9 * R0 / 50), RADS, ON)),
              ('Particles.Color', '=float4(Emitter.Ie * Particles.Flicker, Emitter.AB, Emitter.Ie * Particles.Flicker, %s * %s)'
               % (f(PLUME_L / 100), LEN))]],
            mesh(['SM_FX_PlumeCone']), burst=1, loop=FOREVER, bounds=BB, emit_vars=BURN_VARS, emit_calc=[BURN_CALC, BURN_CALC2]),
    emitter('Disc', '1000000.0',
            [[('Particles.Position', '=float3(%s, 0.0, 0.0)' % f(-0.4 * R0)), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)'),
              ('Particles.MeshOrientation', '=float4(0.0, 0.0, 0.0, 1.0)')]],
            [[FLICK],
             [('Particles.Scale', '=float3(1.0, 1.0, 1.0) * %s * %s * %s' % (f(0.5 * R0 / 50), RADS, ON)),
              ('Particles.Color', '=float4(Emitter.Ie * Particles.Flicker, Emitter.Ie * Particles.Flicker, Emitter.Ie * Particles.Flicker, 1.0)')]],
            mesh(['SM_FX_Disc']), burst=1, loop=FOREVER, bounds=BB, emit_vars=BURN_VARS, emit_calc=[BURN_CALC, BURN_CALC2]),
    emitter('Light', '1000000.0',
            [[('Particles.Position', '=float3(%s, 0.0, 0.0)' % f(0.25 * PLUME_L)), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)')]],
            [[FLICK, JIT],
             [('Particles.Position', '=float3(%s * %s, 0.0, 0.0)' % (f(0.25 * PLUME_L), LEN)),
              ('Particles.Color', '=float4(1.0, 0.58, 0.28, 1.0) * Emitter.Le * Particles.Flicker * 18.0 * (1.0 + 0.8 * Emitter.AB)'),
              ('Particles.LightRadius', '=(900.0 + 500.0 * min(Emitter.Le, 1.5)) * (1.0 + 0.6 * Emitter.AB) * %s' % ON)]],
            light(), burst=1, loop=FOREVER, bounds=BB, emit_vars=BURN_VARS, emit_calc=[BURN_CALC, BURN_CALC2]),
    # heat halo at the nozzle exit: a round additive glow 1.9 -> 3.6 m wide with AB (0 in normal flight)
    emitter('Halo', '1000000.0',
            [[('Particles.Position', '=float3(%s, 0.0, 0.0)' % f(0.3 * R0)), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)')]],
            [[FLICK],
             [('Particles.SpriteSize', '=float2(1.0, 1.0) * (190.0 + 170.0 * Emitter.AB) * %s * step(0.01, Emitter.AB)' % RADS),
              ('Particles.Color', '=float4(1.0, 0.56, 0.24, 0.7 * Emitter.AB * Particles.Flicker)')]],
            sprite('M_FX_Glow', hint=1), burst=1, loop=FOREVER, bounds=BB, emit_vars=BURN_VARS, emit_calc=[BURN_CALC, BURN_CALC2]),
    # glow sheath hugging the long plume (custom-aligned along +X, faces the camera): reads in daylight
    emitter('Sheath', '1000000.0',
            [[('Particles.Position', '=float3(%s, 0.0, 0.0)' % f(0.4 * PLUME_L)), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)'),
              ('Particles.SpriteAlignment', '=float3(1.0, 0.0, 0.0)')]],
            [[FLICK, JIT],
             [('Particles.Position', '=float3(%s * %s, 0.0, 0.0)' % (f(0.42 * PLUME_L), LEN)),
              ('Particles.SpriteAlignment', '=float3(1.0, 0.0, 0.0)'),
              ('Particles.SpriteSize', '=float2(%s * %s * (1.0 + 0.6 * Emitter.AB), %s * %s * 1.25) * step(0.01, Emitter.AB)'
               % (f(3.2 * R0), RADS, f(PLUME_L), LEN)),
              ('Particles.Color', '=float4(1.0, 0.48, 0.20, 0.32 * Emitter.AB * Particles.Flicker)')]],
            sprite('M_FX_Glow', align='CustomAlignment', hint=1), burst=1, loop=FOREVER, bounds=BB, emit_vars=BURN_VARS,
            emit_calc=[BURN_CALC, BURN_CALC2]),
])

# ================================================================================================ footstep dust
# Street footstep (Intensity 1; roof 0.55, Color (0.42, 0.40, 0.37)): a ground-hugging ring of radius 2.2 + 1.0 i m and
# 1.2 + 0.5 i m high, expanding over ~0.5 s, kicked back 1.5 m/s, spawned 0.3 m behind, living 1.5 + 0.5 i s;
# plus 6 + 6 i chips (>= 7 cm) thrown back at 2.5 + 2 i m/s.
# m2: the game sets `Scale` (1 step, 1.6 push-off): i = Intensity x clamp(Scale^0.5, 0.5, 1.35) (sub-linear); sprites
# capped at 3.6 m, centres kept below 1.6 m.
FOOT_VARS = [('Emitter.I0', 'L:User.Intensity'), ('Emitter.Tint', 'L:User.Color'), ('Emitter.S', 'L:User.Scale')]
FOOT_CALC = [('Emitter.I', '=Emitter.I0 * clamp(pow(max(Emitter.S, 0.01), 0.5), 0.5, 1.35)')]
SPECS['NS_FootDust'] = dict(user=[('Intensity', 1.0), ('Color', DUST + (1.0,)), ('Scale', 1.0)], emitters=[
    emitter('Ring', '=%s * (1.5 + 0.5 * Emitter.I) / 2.0' % r(0.75, 1.15),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=float3(-30.0, 0.0, %s) + Particles.Dir * %s * (0.6 + 0.4 * Emitter.I)' % (r(30, 70), r(40, 100))),
              ('Particles.Velocity', '=Particles.Dir * %s * (0.55 + 0.45 * Emitter.I) + float3(-150.0, 0.0, %s * (0.7 + 0.3 * Emitter.I))' % (r(380, 620), r(40, 150))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * (0.6 + 0.4 * Emitter.I)' % r(150, 230)),
              ('Particles.BaseColor', '=float4(Emitter.Tint.rgb * %s, 1.0)' % r(0.85, 1.15))]],
            [[drag_grav(2.2, 0.0, 25.0), spin_upd(40)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, min(Particles.Position.z, 160.0))'),
              ('Particles.SpriteSize', '=min(Particles.BaseSize * (0.55 + 1.0 * pow(%s, 0.5)), float2(360.0, 360.0))' % NA),
              ('Particles.Color', '=float4(Particles.BaseColor.rgb, 0.75 * saturate(Emitter.I * 1.3) * %s)' % fade(0.06, 0.5))]],
            sprite('M_FX_Smoke', sub=(2, 2)), burst=34, loop=ONCE(3.0), emit_vars=FOOT_VARS, emit_calc=FOOT_CALC,
            bounds=((-600, -500, -50), (400, 500, 400))),
    emitter('Chips', r(0.6, 1.2),
            [[('Particles.Position', '=float3(%s, %s, %s)' % (s(30), s(30), r(3, 12))),
              ('Particles.Velocity', '=float3(-%s, %s, %s) * (0.55 + 0.45 * Emitter.I)' % (r(250, 450), s(160), r(120, 420))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(7, 12)),
              ('Particles.BaseColor', '=lerp(%s, %s, step(rand(1.0), 0.5))' % (c4(*ASPHALT), c4(*CONCRETE))), ROT, SPIN0, B0,
              ('Particles.Keep', '=step(rand(1.0), (6.0 + 6.0 * Emitter.I) / 12.0)')]],
            [[drag_grav(0.3, -980.0), spin_upd(500)]] + bounce_stages('0.0', 0.3, 0.6) +
            [[('Particles.SpriteSize', '=Particles.BaseSize * saturate((1.0 - %s) / 0.2) * Particles.Keep' % NA),
              ('Particles.Color', '=Particles.BaseColor')]],
            sprite('M_FX_Chip'), burst=12, loop=ONCE(3.0), emit_vars=FOOT_VARS, emit_calc=FOOT_CALC, bounds=((-700, -300, -20), (200, 300, 300))),
])

# ================================================================================================ grass footstep (m2)
# Soft ground (PM_Soft): a light, pale dust puff (not brown smoke) + grass bits flicked back and up, fluttering down
# (high drag, low gravity), lying on the ground for a moment, then shrinking away. Intensity (1) and Scale (1 step,
# 1.6 push-off; sub-linear like FootDust). Spawn as NS_FootDust (local, ground hit, yaw = travel).
GRASS_DUST = (0.55, 0.53, 0.43)
GRASS = [(0.12, 0.26, 0.04), (0.22, 0.36, 0.07), (0.44, 0.41, 0.16)]
GRASS_VARS = [('Emitter.I0', 'L:User.Intensity'), ('Emitter.S', 'L:User.Scale')]
SPECS['NS_FootGrass'] = dict(user=[('Intensity', 1.0), ('Scale', 1.0)], emitters=[
    emitter('Puff', '=%s * (0.9 + 0.4 * Emitter.I)' % r(0.8, 1.2),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=float3(-30.0, 0.0, %s) + Particles.Dir * %s' % (r(20, 50), r(30, 80))),
              ('Particles.Velocity', '=Particles.Dir * %s * (0.6 + 0.4 * Emitter.I) + float3(-100.0, 0.0, %s)' % (r(220, 420), r(30, 110))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * (0.6 + 0.4 * Emitter.I)' % r(110, 170)),
              ('Particles.BaseColor', '=float4(%s, %s, %s, 1.0) * %s' % (f(GRASS_DUST[0]), f(GRASS_DUST[1]), f(GRASS_DUST[2]), r(0.9, 1.1)))]],
            [[drag_grav(2.6, 0.0, 15.0), spin_upd(40)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, min(Particles.Position.z, 120.0))'),
              ('Particles.SpriteSize', '=min(Particles.BaseSize * (0.6 + 0.9 * pow(%s, 0.5)), float2(280.0, 280.0))' % NA),
              ('Particles.Color', '=float4(Particles.BaseColor.rgb, 0.32 * saturate(Emitter.I) * %s)' % fade(0.06, 0.55))]],
            sprite('M_FX_Smoke', sub=(2, 2)), burst=16, loop=ONCE(3.0), emit_vars=GRASS_VARS, emit_calc=FOOT_CALC,
            bounds=((-500, -400, -50), (300, 400, 300))),
    emitter('Bits', r(1.4, 2.2),
            [[('Particles.Position', '=float3(%s - 20.0, %s, %s)' % (s(50), s(50), r(2, 15))),
              ('Particles.Velocity', '=float3(-%s, %s, %s) * (0.6 + 0.4 * Emitter.I)' % (r(120, 380), s(220), r(250, 620))),
              ('Particles.W', '=' + r(4.5, 8.0)), ('Particles.Len', '=' + r(13.0, 26.0)),
              ('Particles.BaseColor', '=lerp(lerp(%s, %s, step(rand(1.0), 0.55)), %s, step(rand(1.0), 0.18)) * %s'
               % (c4(*GRASS[0]), c4(*GRASS[1]), c4(*GRASS[2]), r(0.85, 1.15))), ROT, SPIN0,
              ('Particles.Keep', '=step(rand(1.0), (14.0 + 14.0 * Emitter.I) / 28.0)')]],
            [[drag_grav(2.8, -420.0), spin_upd(420)], [INTEG],
             [('Particles.Spin', '=Particles.Spin * lerp(1.0, 0.0, step(Particles.Position.z, 0.5))'),
              ('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, max(Particles.Position.z, 0.0))'),
              ('Particles.SpriteSize', '=float2(Particles.W, Particles.Len) * saturate((1.0 - %s) / 0.25) * Particles.Keep' % NA),
              ('Particles.Color', '=Particles.BaseColor')]],
            sprite('M_FX_Chip'), burst=28, loop=ONCE(3.0), emit_vars=GRASS_VARS, emit_calc=FOOT_CALC,
            bounds=((-700, -400, -20), (300, 400, 400))),
])

# ================================================================================================ snow puff
SPECS['NS_SnowPuff'] = dict(user=[('Intensity', 1.0)], emitters=[
    emitter('Puff', r(1.2, 1.9),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=float3(-20.0, 0.0, %s) + Particles.Dir * %s' % (r(20, 60), r(30, 80))),
              ('Particles.Velocity', '=Particles.Dir * %s * Emitter.I + float3(-100.0, 0.0, %s)' % (r(300, 520), r(120, 300))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(120, 200)),
              ('Particles.BaseColor', '=' + c4(*SNOW))]],
            [[drag_grav(2.4, -60.0), spin_upd(30)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.5 + 1.1 * pow(%s, 0.5))' % NA),
              ('Particles.Color', '=float4(Particles.BaseColor.rgb, 0.7 * saturate(Emitter.I) * %s)' % fade(0.05, 0.6))]],
            sprite('M_FX_Smoke', sub=(2, 2)), burst=22, loop=ONCE(3.0), emit_vars=[('Emitter.I', 'L:User.Intensity')],
            bounds=((-500, -500, -50), (400, 500, 400))),
    emitter('Flakes', r(1.0, 2.0),
            [[('Particles.Position', '=float3(%s, %s, %s)' % (s(60), s(60), r(5, 40))),
              ('Particles.Velocity', '=float3(%s - 120.0, %s, %s) * Emitter.I' % (s(200), s(200), r(250, 600))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(3, 6)), ROT, SPIN0]],
            [[drag_grav(3.0, -500.0), spin_upd(300)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, max(Particles.Position.z, 0.0))'),
              ('Particles.SpriteSize', '=Particles.BaseSize * saturate((1.0 - %s) / 0.3)' % NA),
              ('Particles.Color', '=' + c4(0.95, 0.97, 1.0))]],
            sprite('M_FX_Chip'), burst=40, loop=ONCE(3.0), emit_vars=[('Emitter.I', 'L:User.Intensity')],
            bounds=((-500, -400, -20), (300, 400, 400))),
])

# ================================================================================================ splash
# Water surface = local z 0. Scale 1 = a footstep in shallow water; landing in water ~1.6.
SPL_VARS = [('Emitter.S', 'L:User.Scale')]
SPECS['NS_Splash'] = dict(user=[('Scale', 1.0)], emitters=[
    emitter('Crown', r(0.9, 1.5),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=Particles.Dir * %s * Emitter.S + float3(0.0, 0.0, 20.0)' % r(30, 80)),
              ('Particles.Velocity', '=(Particles.Dir * %s + float3(0.0, 0.0, %s)) * Emitter.S' % (r(220, 480), r(450, 900))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(60, 130)),
              ('Particles.BaseColor', '=' + c4(*SPRAY))]],
            [[drag_grav(0.8, -980.0), spin_upd(40)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.6 + 1.2 * %s)' % NA),
              ('Particles.Color', '=float4(Particles.BaseColor.rgb, 0.75 * %s * step(-30.0, Particles.Position.z))' % fade(0.05, 0.5))]],
            sprite('M_FX_Smoke', sub=(2, 2)), burst=40, loop=ONCE(3.0), emit_vars=SPL_VARS,
            bounds=((-800, -800, -100), (800, 800, 1200))),
    emitter('Drops', r(0.8, 1.6),
            [[HDIR],
             [('Particles.Position', '=Particles.Dir * %s + float3(0.0, 0.0, 10.0)' % r(10, 70)),
              ('Particles.Velocity', '=(Particles.Dir * %s + float3(0.0, 0.0, %s)) * Emitter.S' % (r(120, 450), r(400, 1100))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(5, 11)), ROT]],
            [[drag_grav(0.2, -980.0)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * step(0.0, Particles.Position.z)'),
              ('Particles.Color', '=' + c4(0.86, 0.91, 0.95))]],
            sprite('M_FX_Chip'), burst=60, loop=ONCE(3.0), emit_vars=SPL_VARS,
            bounds=((-800, -800, -100), (800, 800, 1500))),
    emitter('Foam', r(1.8, 2.6),
            [[HDIR, ROT, SUB4],
             [('Particles.Position', '=Particles.Dir * %s * Emitter.S + float3(0.0, 0.0, 4.0)' % r(20, 90)),
              ('Particles.Velocity', '=Particles.Dir * %s * Emitter.S' % r(150, 320)),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(120, 200)),
              ('Particles.SpriteFacing', '=float3(0.0, 0.0, 1.0)')]],
            [[drag_grav(1.6)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.7 + 1.6 * %s)' % NA),
              ('Particles.Color', '=float4(0.92, 0.95, 0.97, 0.65 * %s)' % fade(0.05, 0.6))]],
            sprite('M_FX_Smoke', facing='CustomFacingVector', sub=(2, 2)), burst=14, loop=ONCE(3.0), emit_vars=SPL_VARS,
            bounds=((-800, -800, -50), (800, 800, 100))),
])

# ================================================================================================ wake (continuous, world space)
# Attach to the robot at the water surface (z = water level) or keep it there; Strength 0..1 (default 1) scales density.
SPECS['NS_Wake'] = dict(user=[('Strength', 1.0)], emitters=[
    emitter('Foam', r(2.2, 3.2),
            [[HDIR, ROT, SUB4],
             [('Particles.Position', '=%s' % wpos('float3(%s, %s, 3.0)' % (s(120), s(120)))),
              ('Particles.Velocity', '=Particles.Dir * %s + Engine.Owner.Velocity * float3(0.15, 0.15, 0.0)' % r(60, 180)),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(140, 220)),
              ('Particles.SpriteFacing', '=float3(0.0, 0.0, 1.0)')]],
            [[drag_grav(1.0)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.6 + 1.8 * %s)' % NA),
              ('Particles.Color', '=float4(0.92, 0.95, 0.97, 0.5 * %s)' % fade(0.08, 0.6))]],
            sprite('M_FX_Smoke', facing='CustomFacingVector', sub=(2, 2)), rate='36.0', prob='L:User.Strength', local=False,
            bounds=((-3000, -3000, -200), (3000, 3000, 800))),
    emitter('Spray', r(0.6, 1.0),
            [[HDIR, ROT, SUB4],
             [('Particles.Position', '=%s' % wpos('float3(%s, %s, 10.0)' % (s(80), s(80)))),
              ('Particles.Velocity', '=Particles.Dir * %s + float3(0.0, 0.0, %s) + Engine.Owner.Velocity * float3(0.3, 0.3, 0.0)' % (r(120, 300), r(200, 480))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(50, 110))]],
            [[drag_grav(0.8, -980.0)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.6 + 1.0 * %s)' % NA),
              ('Particles.Color', '=float4(0.82, 0.87, 0.9, 0.6 * %s)' % fade(0.05, 0.5))]],
            sprite('M_FX_Smoke', sub=(2, 2)), rate='28.0', prob='L:User.Strength', local=False,
            bounds=((-3000, -3000, -200), (3000, 3000, 800))),
])

# ================================================================================================ landing dust
# k = Scale (spec: clamp(speed / 34, 1, 1.25); the game passes clamp(vz / 8 m/s, 0.5, 3)). m2: every term uses the
# sub-linear Ke = clamp(Scale^0.3, 0.6, 1.35) (Scale 3 -> 1.35), so a 25-40 m/s landing no longer buries the camera.
# Ring radius ~2 Ke + 9..11 m, drifting back 0.8 m/s, centres held below 2.6 m, sprites capped at 6.2 m; a plume that
# hugs the ground (centres below 4.2 m, sprites capped at 6 m: its top stays near the robot's 8 m); 60 chips at
# 5 + 4Ke m/s; a 2-frame flash (1.0, 0.52, 0.22). The material fades sprites inside 3-7 m of the camera.
LAND_VARS = [('Emitter.K', 'L:User.Scale'), ('Emitter.Tint', 'L:User.Color')]
LAND_CALC = [('Emitter.Ke', '=clamp(pow(max(Emitter.K, 0.01), 0.3), 0.6, 1.35)')]
SPECS['NS_LandDust'] = dict(user=[('Scale', 1.0), ('Color', DUST + (1.0,))], emitters=[
    emitter('Ring', r(1.6, 2.4),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=Particles.Dir * 200.0 * Emitter.Ke + float3(0.0, 0.0, %s)' % r(40, 110)),
              ('Particles.Velocity', '=Particles.Dir * %s * (0.75 + 0.25 * Emitter.Ke) + float3(-80.0, 0.0, %s)' % (r(1500, 2300), r(30, 160))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * sqrt(Emitter.Ke)' % r(260, 400)),
              ('Particles.BaseColor', '=float4(Emitter.Tint.rgb * %s, 1.0)' % r(0.85, 1.15))]],
            [[drag_grav(2.3, 0.0, 6.0), spin_upd(25)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, min(Particles.Position.z, 260.0))'),
              ('Particles.SpriteSize', '=min(Particles.BaseSize * (0.5 + 1.3 * pow(%s, 0.5)), float2(620.0, 620.0))' % NA),
              ('Particles.Color', '=float4(Particles.BaseColor.rgb, 0.48 * %s)' % fade(0.03, 0.6))]],
            sprite('M_FX_Smoke', sub=(2, 2)), burst=72, loop=ONCE(4.0), emit_vars=LAND_VARS, emit_calc=LAND_CALC,
            bounds=((-1800, -1800, -100), (1800, 1800, 900))),
    emitter('Plume', r(1.5, 2.2),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=Particles.Dir * %s + float3(0.0, 0.0, %s)' % (r(0, 150), r(50, 150))),
              ('Particles.Velocity', '=Particles.Dir * %s + float3(-60.0, 0.0, %s * Emitter.Ke)' % (r(150, 450), r(200, 400))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * sqrt(Emitter.Ke)' % r(220, 340)),
              ('Particles.BaseColor', '=float4(Emitter.Tint.rgb * %s, 1.0)' % r(0.8, 1.1))]],
            [[drag_grav(2.6, 0.0, 12.0), spin_upd(25)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, min(Particles.Position.z, 420.0))'),
              ('Particles.SpriteSize', '=min(Particles.BaseSize * (0.5 + 1.3 * pow(%s, 0.5)), float2(600.0, 600.0))' % NA),
              ('Particles.Color', '=float4(Particles.BaseColor.rgb, 0.45 * %s)' % fade(0.04, 0.55))]],
            sprite('M_FX_Smoke', sub=(2, 2)), burst=22, loop=ONCE(4.0), emit_vars=LAND_VARS, emit_calc=LAND_CALC,
            bounds=((-1200, -1200, -100), (1200, 1200, 1200))),
    emitter('Chips', r(1.0, 2.0),
            [[HDIR],
             [('Particles.Position', '=Particles.Dir * %s + float3(0.0, 0.0, %s)' % (r(20, 150), r(5, 30))),
              ('Particles.Velocity', '=(normalize(Particles.Dir * 0.55 + float3(0.45, 0.0, 0.0)) * %s + float3(0.0, 0.0, %s)) * (0.6 + 0.4 * Emitter.Ke)'
               % (r(450, 1300), r(150, 650))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(5, 14)),
              ('Particles.BaseColor', '=lerp(%s, %s, step(rand(1.0), 0.5))' % (c4(*ASPHALT), c4(*CONCRETE))), ROT, SPIN0, B0]],
            [[drag_grav(0.2, -980.0), spin_upd(600)]] + bounce_stages('0.0', 0.3, 0.55) +
            [[('Particles.SpriteSize', '=Particles.BaseSize * saturate((1.0 - %s) / 0.2)' % NA), ('Particles.Color', '=Particles.BaseColor')]],
            sprite('M_FX_Chip'), burst=60, loop=ONCE(4.0), emit_vars=LAND_VARS, emit_calc=LAND_CALC,
            bounds=((-1500, -1500, -20), (2500, 1500, 800))),
    emitter('Flash', '0.09',
            [[('Particles.Position', '=float3(0.0, 0.0, 60.0)'), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)')]],
            [[('Particles.Color', '=float4(1.0, 0.52, 0.22, 1.0) * 60.0 * (1.0 - 0.6 * step(0.5, %s))' % NA),
              ('Particles.LightRadius', '=1400.0 * Emitter.Ke')]],
            light(), burst=1, loop=ONCE(4.0), emit_vars=LAND_VARS, emit_calc=LAND_CALC, bounds=((-200, -200, -100), (200, 200, 300))),
])

# ================================================================================================ debris
# Landing debris: 40 chunky hulls (5 cm .. 0.45 m, power law; slab / block / shard; asphalt or concrete) thrown along
# travel (+X, bias 0.45) at (9 + 5Ke) m/s, one bounce, then they slide, stop and shrink away after ~4 s. Scale = k;
# m2: Ke = clamp(k^0.3, 0.6, 1.35) as NS_LandDust (sizes x sqrt(Ke)); M_FX_Debris dithers chunks out near the camera.
QROT = ('Particles.MeshOrientation', '=float4(Particles.Axis * sin(Particles.Ang * 0.5), cos(Particles.Ang * 0.5))')
SPECS['NS_Debris'] = dict(user=[('Scale', 1.0)], emitters=[
    emitter('Chunks', r(3.6, 5.0),
            [[HDIR, ('Particles.Axis', '=normalize(float3(%s, %s, %s) + float3(0.0001, 0.0, 0.0))' % (s(1), s(1), s(1))),
              ('Particles.Ang', '=rand(6.2832)'), ('Particles.Spin', '=' + s(14.0)), ('Particles.Sz', '=0.05 + 0.40 * pow(rand(1.0), 2.6)'), B0],
             [('Particles.Position', '=Particles.Dir * %s + float3(0.0, 0.0, %s)' % (r(30, 180), r(10, 40))),
              ('Particles.Velocity', '=(normalize(Particles.Dir * 0.55 + float3(0.45, 0.0, 0.0)) * %s + float3(0.0, 0.0, %s)) * (9.0 + 5.0 * Emitter.Ke) / 14.0'
               % (r(500, 1300), r(250, 800))),
              ('Particles.MeshIndex', '=int(floor(rand(2.999)))'),
              ('Particles.Scale', '=float3(1.0, %s, %s) * Particles.Sz * sqrt(Emitter.Ke)' % (r(0.7, 1.15), r(0.6, 1.1))),
              ('Particles.BaseColor', '=lerp(%s, %s, step(rand(1.0), 0.5)) * %s' % (c4(*ASPHALT), c4(*CONCRETE), r(0.8, 1.2))),
              QROT]],
            [[drag_grav(0.05, -980.0)]] + bounce_stages('0.0', 0.35, 0.6) +
            [[('Particles.Velocity', '=Particles.Velocity * lerp(1.0, exp(-3.5 * %s), step(Particles.Position.z, 1.0) * step(0.5, Particles.Bounces))' % DT),
              ('Particles.Spin', '=Particles.Spin * lerp(1.0, exp(-5.0 * %s), step(Particles.Position.z, 1.0) * step(0.5, Particles.Bounces))' % DT)],
             [('Particles.Ang', '=Particles.Ang + Particles.Spin * %s' % DT)],
             [QROT, ('Particles.Color', '=Particles.BaseColor'),
              ('Particles.Scale', '=Particles.Scale * lerp(1.0, saturate((1.0 - %s) / 0.15), step(0.85, %s))' % (NA, NA))]],
            mesh(['SM_FX_Chunk_Slab', 'SM_FX_Chunk_Block', 'SM_FX_Chunk_Shard'], shadows=True), burst=40, loop=ONCE(6.0),
            emit_vars=[('Emitter.K', 'L:User.Scale')], emit_calc=LAND_CALC, bounds=((-2500, -2500, -50), (4500, 2500, 1500))),
])


# ================================================================================================ sparks
def spark_emitter(name, rate_expr, speed, life, spread, up, prob=None, emit_vars=(), extra_bias='float3(1.0, 0.0, 0.0)'):
    heat = 'pow(1.0 - %s, 1.0)' % NA
    h2 = '(%s * %s)' % (heat, heat)
    # blackbody approximations (linear): 3400 K (1.0, 0.63, 0.32), 2200 K (1.0, 0.40, 0.10), 1100 K (1.0, 0.12, 0.0)
    bb = 'lerp(lerp(float3(1.0, 0.12, 0.0), float3(1.0, 0.40, 0.10), saturate(%s * 2.0)), float3(1.0, 0.63, 0.32), saturate(%s * 2.0 - 1.0))' % (h2, h2)
    em = 'min(60.0 * pow(%s, 1.6), 38.0)' % heat
    return emitter(name, life,
                   [[('Particles.Dir', '=normalize(normalize(%s + float3(0.0, 0.0, %s)) + normalize(float3(%s, %s, %s) + float3(0.0001, 0.0, 0.0)) * rand(%s))'
                      % (extra_bias, f(up), s(1), s(1), s(1), f(spread)))],
                    [('Particles.Position', '=' + wpos('float3(%s, %s, %s)' % (s(15), s(15), r(2, 10)))),
                     ('Particles.Velocity', '=' + wdir('Particles.Dir * %s' % speed) + ' + Engine.Owner.Velocity * float3(0.5, 0.5, 0.0)'),
                     ('Particles.W', '=2.0 + 4.5 * pow(rand(1.0), 3.0)'), B0],
                    [('Particles.Velocity', '=float3(Particles.Velocity.x, Particles.Velocity.y, max(Particles.Velocity.z, 0.0))')]],
                   [[drag_grav(0.02, -980.0)]] + bounce_stages('Engine.Owner.Position.z', 0.4, 0.7) +
                   [[('Particles.Color', '=float4(%s * %s, saturate(%s * 1.6))' % (bb, em, heat)),
                     ('Particles.SpriteSize', '=float2(Particles.W, max(Particles.W * 2.5, length(Particles.Velocity) * 0.022))')]],
                   sprite('M_FX_Spark', align='VelocityAligned', facing='FaceCamera'), rate=rate_expr, prob=prob, local=False,
                   emit_vars=emit_vars, bounds=((-5000, -5000, -500), (5000, 5000, 3000)))


# Roll / landing sparks: Rate per second (landing 330 k/s for 5 frames is ~70 sparks: Rate 1650 for 0.2 s; roll 220).
SPECS['NS_Sparks'] = dict(user=[('Rate', 300.0)], emitters=[
    spark_emitter('Sparks', 'L:User.Rate', r(700, 2000), r(0.25, 0.83), 0.84, 0.45),
])
# Skid / scrape (m4_look): ONE SHOT per wall hit / scrape contact (the game spawns it at the contact point with +X = the wall
# normal and passes User.Rate 0.2..2 as the hit strength). It was an infinite loop at a constant 16 puffs/s that hung at head
# height for ~2.5 s and covered a third of the screen. Now: sparks for 0.15 s (500 x Rate per s), a small dust puff burst
# (40 + 60 x Rate per s for 0.15 s) that spreads along the wall and falls (gravity 3.5 m/s^2, drag 2.2), life 0.55-0.9 s
# (< 1 s), sprites <= 2.7 m; M_FX_Smoke's camera fade (3 -> 7 m) still applies.
SCRAPE_VARS = [('Emitter.R', 'L:User.Rate')]
_scrape_sparks = spark_emitter('Sparks', '=Emitter.R * 500.0', r(500, 1600), r(0.2, 0.5), 0.7, 0.25, emit_vars=SCRAPE_VARS)
_scrape_sparks['loop'] = ONCE(0.15)
SPECS['NS_ScrapeSparks'] = dict(user=[('Rate', 1.0)], emitters=[
    _scrape_sparks,
    emitter('Puff', r(0.55, 0.9),
            [[HDIR, ROT, SUB4],
             [('Particles.Position', '=' + wpos('float3(%s, %s, %s)' % (r(20, 60), s(60), s(60)))),
              ('Particles.Velocity', '=' + wdir('float3(%s, %s, %s)' % (r(50, 150), s(260), r(-140, 40))) + ' + Engine.Owner.Velocity * float3(0.1, 0.1, 0.0)'),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(70, 150))]],
            [[drag_grav(2.2, -350.0)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.6 + 1.2 * pow(%s, 0.5))' % NA),
              ('Particles.Color', '=float4(%s, %s, %s, 0.3 * %s)' % (f(DUST[0]), f(DUST[1]), f(DUST[2]), fade(0.06, 0.5)))]],
            sprite('M_FX_Smoke', sub=(2, 2)), rate='=40.0 + Emitter.R * 60.0', loop=ONCE(0.15), local=False, emit_vars=SCRAPE_VARS,
            bounds=((-2000, -2000, -1000), (2000, 2000, 1000))),
])

# ================================================================================================ jet wash (world space)
# Keep the component at the ground point under the jet (yaw = jet heading, +X forward) while the jet is below 32 m AGL;
# Strength k = (1 - h / 32)^1.5. Dust box behind the ground point: length 6 + 8k m, half-width 3.5 + 4k m, height
# (1.6 + 2.6k) m, life 1.3 + 1.0k s, colour (0.42, 0.40, 0.37), litter cards; bWater: white spray instead of dust.
WASH_VARS = [('Emitter.K', 'L:User.Strength'), ('Emitter.WaterB', 'L:User.bWater')]
WASH_CALC = [('Emitter.Water', '=Emitter.WaterB ? 1.0 : 0.0')]
WASH_POS = wpos('float3(-%s * (600.0 + 800.0 * Emitter.K), %s * (350.0 + 400.0 * Emitter.K), %s)' % (r(0.0, 1.0), s(0.5), r(20, 80)))
SPECS['NS_JetWash'] = dict(user=[('Strength', 1.0), ('bWater', False)], emitters=[
    emitter('Dust', '=%s * (1.3 + 1.0 * Emitter.K)' % r(0.8, 1.2),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=' + WASH_POS),
              ('Particles.Velocity', '=' + wdir('float3(-%s, %s, %s) * (0.5 + 0.7 * Emitter.K)' % (r(200, 700), s(700), r(120, 380)))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * (0.6 + 0.6 * Emitter.K)' % r(260, 460))]],
            [[drag_grav(1.4, 0.0, 20.0), spin_upd(60)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.5 + 1.4 * pow(%s, 0.5))' % NA),
              ('Particles.Color', '=float4(%s, %s, %s, 0.45 * %s * (1.0 - Emitter.Water))' % (f(ROOF_DUST[0]), f(ROOF_DUST[1]), f(ROOF_DUST[2]), fade(0.1, 0.55)))]],
            sprite('M_FX_Smoke', sub=(2, 2)), rate='70.0', prob='L:User.Strength', local=False, emit_vars=WASH_VARS, emit_calc=WASH_CALC,
            bounds=((-8000, -8000, -500), (8000, 8000, 2000))),
    emitter('Litter', r(1.8, 3.0),
            [[ROT, SPIN0],
             [('Particles.Position', '=' + WASH_POS),
              ('Particles.Velocity', '=' + wdir('float3(-%s, %s, %s)' % (r(100, 500), s(500), r(300, 800)))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s' % r(7, 22)),
              ('Particles.BaseColor', '=lerp(%s, %s, step(rand(1.0), 0.5))' % (c4(0.75, 0.72, 0.65), c4(0.25, 0.30, 0.12)))]],
            [[drag_grav(1.6, -350.0), spin_upd(700)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, max(Particles.Position.z, Engine.Owner.Position.z))'),
              ('Particles.SpriteSize', '=Particles.BaseSize * (1.0 - Emitter.Water) * saturate((1.0 - %s) / 0.2)' % NA),
              ('Particles.Color', '=Particles.BaseColor')]],
            sprite('M_FX_Chip'), rate='20.0', prob='L:User.Strength', local=False, emit_vars=WASH_VARS, emit_calc=WASH_CALC,
            bounds=((-8000, -8000, -500), (8000, 8000, 2000))),
    emitter('Spray', '=%s * (1.0 + 0.8 * Emitter.K)' % r(0.8, 1.2),
            [[HDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=' + WASH_POS),
              ('Particles.Velocity', '=' + wdir('float3(-%s, %s, %s) * (0.6 + 0.7 * Emitter.K)' % (r(300, 900), s(900), r(200, 600)))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * (0.6 + 0.6 * Emitter.K)' % r(180, 340))]],
            [[drag_grav(1.2, -250.0), spin_upd(60)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.5 + 1.5 * pow(%s, 0.5))' % NA),
              ('Particles.Color', '=float4(0.82, 0.87, 0.9, 0.5 * %s * Emitter.Water)' % fade(0.06, 0.5))]],
            sprite('M_FX_Smoke', sub=(2, 2)), rate='90.0', prob='L:User.Strength', local=False, emit_vars=WASH_VARS, emit_calc=WASH_CALC,
            bounds=((-8000, -8000, -500), (8000, 8000, 2000))),
])

# ================================================================================================ wind lines
# Attach to the jet (+X = flight direction). Speed = flight speed in m/s; lines show above 100 m/s, full by 160 m/s.
SPECS['NS_WindLines'] = dict(user=[('Speed', 0.0)], emitters=[
    emitter('Lines', '=clamp(8000.0 / max(Emitter.Spd * 100.0, 1.0), 0.25, 1.5)',
            [[('Particles.Dir', '=normalize(float3(0.0, %s, %s) + float3(0.0, 0.0001, 0.0))' % (s(1), s(1)))],
             [('Particles.Position', '=float3(%s, 0.0, 0.0) + Particles.Dir * %s' % (r(2500, 5000), r(500, 2200))),
              ('Particles.Velocity', '=float3(-Emitter.Spd * 100.0, 0.0, 0.0)'),
              ('Particles.W', '=' + r(6.0, 12.0))]],
            [[INTEG],
             [('Particles.SpriteSize', '=float2(Particles.W, Emitter.Spd * 100.0 * 0.06)'),
              ('Particles.Color', '=float4(1.0, 1.0, 1.0, 0.35 * saturate((Emitter.Spd - 100.0) / 60.0) * %s)' % fade(0.15, 0.3))]],
            sprite('M_FX_WindLine', align='VelocityAligned'), rate='80.0', emit_vars=[('Emitter.Spd', 'L:User.Speed')],
            bounds=((-6000, -3000, -3000), (6000, 3000, 3000))),
])


# ================================================================================================ vapor cone (P40, P41)
# The transonic vapor cone at the Mach 1 crossing: a DENSE, SOFT, SUN-LIT white condensation cone / collar hugging the jet's
# mid-body that snaps on (0.04 s), holds, and fades back along the body (~0.62 s in all).
# P41 (capture check: in game it read as a big translucent striped ring): no shock ring any more, no flow streaks, a smaller
# collar (rear radius 3.4 m, inside the 3.85 m half span), a soft rear edge instead of a crisp rim, opacity ~0.9 in its rear
# half, lit like a cloud (wrap N.L + ambient + forward scatter) and filled with soft lit puffs.
# LOCAL space, one-shot: SPAWN IT ATTACHED to the jet (SpawnSystemAttached at the actor root = the jet's visible centroid,
# +X = flight direction, +Z = up), so it travels with the jet at 343 m/s. User: Scale (1 = the 8.26 m jet, span 7.71 m),
# Intensity (1).
# Shell (Scale 1): the SM_FX_VaporCone collar (profile r = 0.30 + 0.70 (1 - t)^1.15 of the rim), rear rim at x = -180 cm with
# radius 340 cm, front at x = +200 cm with radius ~100 cm (around the fuselage); over its life it slides back 3.4 m along the
# body, its length grows 25 % and its radius 8 %, the front peels back and it thins out from 0.19 s (gone at 0.62 s).
# Cone / Trail: soft lit puffs on the same collar (rear-biased, along its whole length so the edges are fluffy) for volume, drifting back with it; Trail = a second, weaker
# wave at 0.10 s that sheds further back.
VAPOR_VARS = [('Emitter.I', 'L:User.Intensity'), ('Emitter.S', 'L:User.Scale')]
VAPOR = (0.95, 0.97, 1.02)     # near white, a touch cool: M_FX_Smoke's sun is warm (1, .92, .80)
SHELL_LIFE = 0.62
VC_REAR, VC_LEN, VC_R = -180.0, 380.0, 340.0      # rear rim x, length, rear rim radius (cm, Scale 1)
VC_SLIDE = 340.0                                   # how far it slides back along the body over its life (cm)


def bell_r(t):
    """collar radius (cm, Scale 1) at the front fraction t (0 = rear rim, 1 = front), as SM_FX_VaporCone x VC_R / 50"""
    return '(%s * (0.30 + 0.70 * pow(saturate(1.0 - %s), 1.15)))' % (f(VC_R), t)


def vapor_emitter(name, n, burst_time, life, back, alpha, drift, size):
    q = 'Particles.T'
    return emitter(name, r(*life),
                   [[('Particles.T', '=1.0 - pow(rand(1.0), 0.65)'), ('Particles.Th', '=rand(6.28318)'), ROT, SPIN0, SUB4],
                    [('Particles.Dir', '=float3(0.0, cos(Particles.Th), sin(Particles.Th))')],
                    [('Particles.Position', '=(float3(%s + %s * %s - %s, 0.0, 0.0) + Particles.Dir * (%s + %s)) * Emitter.S'
                      % (f(VC_REAR), f(VC_LEN), q, f(back), bell_r(q), s(22))),
                     ('Particles.Velocity', '=(float3(-%s, 0.0, 0.0) + Particles.Dir * %s) * Emitter.S' % (r(*drift), r(20, 80))),
                     ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * (1.0 - 0.40 * %s) * Emitter.S' % (r(*size), q)),
                     ('Particles.BaseColor', '=float4(%s, %s, %s, 1.0) * %s' % (f(VAPOR[0]), f(VAPOR[1]), f(VAPOR[2]), r(0.97, 1.03)))]],
                   [[drag_grav(1.0), spin_upd(20)], [INTEG],
                    [('Particles.SpriteSize', '=Particles.BaseSize * (0.85 + 0.40 * pow(%s, 0.5))' % NA),
                     ('Particles.Color', '=float4(Particles.BaseColor.rgb, %s * saturate(Emitter.I) * (1.0 - 0.45 * %s) * saturate(%s / 0.06) * pow(saturate(1.0 - %s), 1.2))'
                      % (f(alpha), q, NA, NA))]],
                   sprite('M_FX_Smoke', sub=(2, 2)), burst=n, burst_time=burst_time, loop=ONCE(0.8), emit_vars=VAPOR_VARS,
                   bounds=((-1600, -1000, -1000), (600, 1000, 1000)))


SHELL_FADE = 'saturate((%s - 0.30) / 0.70)' % NA
SPECS['NS_VaporCone'] = dict(user=[('Intensity', 1.0), ('Scale', 1.0)], emitters=[
    # burst 2 (not 1: the UE trap), two identical coincident particles; M_FX_Vapor draws each at 1 - sqrt(1 - o)
    emitter('Shell', '=%s' % f(SHELL_LIFE),
            [[('Particles.Position', '=float3(%s, 0.0, 0.0) * Emitter.S' % f(VC_REAR)), ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)'),
              ('Particles.MeshOrientation', '=float4(0.0, 0.0, 0.0, 1.0)')]],
            [[('Particles.Position', '=float3(%s - %s * pow(%s, 1.1), 0.0, 0.0) * Emitter.S' % (f(VC_REAR), f(VC_SLIDE), NA)),
              ('Particles.Scale', '=float3(%s * (1.0 + 0.25 * %s), %s * (1.0 + 0.08 * %s), %s * (1.0 + 0.08 * %s)) * Emitter.S'
               % (f(VC_LEN / 100.0), NA, f(VC_R / 50.0), NA, f(VC_R / 50.0), NA)),
              ('Particles.Color', '=float4(saturate(Emitter.I) * saturate(%s / 0.06) * (1.0 - %s * %s * (3.0 - 2.0 * %s)), %s, 0.0, 1.0)'
               % (NA, SHELL_FADE, SHELL_FADE, SHELL_FADE, NA))]],
            mesh(['SM_FX_VaporCone']), burst=2, loop=ONCE(0.8), emit_vars=VAPOR_VARS,
            bounds=((-1600, -1000, -1000), (600, 1000, 1000))),
    vapor_emitter('Cone', 260, None, (0.42, 0.62), 0.0, 0.40, (380, 650), (70, 135)),
    vapor_emitter('Trail', 80, 0.10, (0.30, 0.50), 80.0, 0.24, (550, 900), (60, 115)),
])

# P44 (SPEC_V3_P44 11.4): combat, crash and explosion effects, in their own file (same helpers, same SPECS)
exec(open(f'{RJ_ROOT}/Tools/fx/fx_systems_p44.py').read())


# ------------------------------------------------------------------------------------------------ builder
def _setmod(sysn, em, script, entries):
    loc = {'system': sysref(sysn), 'emitterName': em, 'scriptName': script}
    params = [{'variable': {'name': n, 'type': {'classStructOrEnum': _type(n)}}} for n, _ in entries]
    m = call('AddSetParametersModule', moduleLocationRef=loc, parameters=params)
    mod = m['moduleName']
    for n, v in entries:
        si(sysn, em, script, mod, n, v)
    return mod


def _mat(name):
    return {'refPath': '%s/%s.%s' % (FXM, name, name)}


def _renderer(sysn, em, rd):
    loc = {'system': sysref(sysn), 'emitterName': em}
    if rd['kind'] == 'sprite':
        props = {'Material': _mat(rd['mat']), 'Alignment': rd['align'], 'FacingMode': rd['facing'],
                 'SubImageSize': dict(zip('xy', [float(x) for x in rd['sub']])), 'SortMode': rd['sort'],
                 'bCastShadows': bool(rd['shadows']), 'SortOrderHint': int(rd['hint'])}
        if rd['sub'] != (1, 1):
            props['bSubImageBlend'] = False
        L['renderer_props'](sysn, em, 0, props)
        return
    cls = {'mesh': '/Script/Niagara.NiagaraMeshRendererProperties', 'light': '/Script/Niagara.NiagaraLightRendererProperties'}[rd['kind']]
    call('AddRenderer', newRendererLocation=loc, rendererClass={'refPath': cls})
    call('RemoveRenderer', rendererRef={'system': sysref(sysn), 'emitterName': em, 'rendererIndex': 0})
    if rd['kind'] == 'mesh':
        cur = L['renderer_data'](sysn, em, 0)
        tmpl = cur['Meshes'][0]
        meshes = []
        for mname in rd['meshes']:
            m = dict(tmpl)
            m['mesh'] = {'refPath': '%s/%s.%s' % (FXMESH, mname, mname)}
            meshes.append(m)
        L['renderer_props'](sysn, em, 0, {'Meshes': meshes, 'bCastShadows': bool(rd['shadows']), 'SortOrderHint': int(rd['hint'])})
    else:
        L['renderer_props'](sysn, em, 0, {'bUseInverseSquaredFalloff': True, 'bAffectsTranslucency': bool(rd['translucency']),
                                          'RadiusScale': 1.0})


def build_emitter(sysn, e):
    em = e['name']
    call('AddEmitter', system=sysref(sysn), templateEmitter={'refPath': L['TEMPL'] + 'Minimal.Minimal'}, emitterName=em)
    b0, b1 = e['bounds']
    L['emitter_props'](sysn, em, {
        'SimTarget': 'CPUSim', 'bLocalSpace': bool(e['local']), 'CalculateBoundsMode': 'Fixed',
        'FixedBounds': {'min': dict(zip('xyz', [float(x) for x in b0])), 'max': dict(zip('xyz', [float(x) for x in b1])), 'isValid': True}})
    # renderer first: set after the modules, its attribute bindings stay stale (MegaJam trap)
    _renderer(sysn, em, e['rend'])
    loop, dur = e['loop']
    si(sysn, em, 'EmitterUpdateScript', 'EmitterState', 'Life Cycle Mode', 'E:Self')
    si(sysn, em, 'EmitterUpdateScript', 'EmitterState', 'Loop Behavior', 'E:Once' if loop == 'once' else 'E:Infinite')
    si(sysn, em, 'EmitterUpdateScript', 'EmitterState', 'Loop Duration', float(dur or 5.0))
    if e['emit_vars']:
        _setmod(sysn, em, 'EmitterUpdateScript', e['emit_vars'])
    # emit_calc: one stage (list of entries) or several stages run in order (a later stage reads an earlier one's result)
    calc = e['emit_calc']
    for st in (calc if calc and isinstance(calc[0], list) else ([calc] if calc else [])):
        _setmod(sysn, em, 'EmitterUpdateScript', st)
    eloc = {'system': sysref(sysn), 'emitterName': em, 'scriptName': 'EmitterUpdateScript'}
    if e['rate'] is not None:
        call('AddModule', moduleLocationRef=eloc, moduleAsset={'refPath': '/Niagara/Modules/Emitter/SpawnRate.SpawnRate'})
        rate = e['rate']
        if isinstance(rate, str) and not rate.startswith('=') and not rate.startswith('L:'):
            rate = float(rate)
        si(sysn, em, 'EmitterUpdateScript', 'SpawnRate', 'SpawnRate', rate)
        if e['prob']:
            si(sysn, em, 'EmitterUpdateScript', 'SpawnRate', 'Use Spawn Probability', True)
            si(sysn, em, 'EmitterUpdateScript', 'SpawnRate', 'Spawn Probability', e['prob'])
    if e['burst'] is not None:
        call('AddModule', moduleLocationRef=eloc, moduleAsset={'refPath': '/Niagara/Modules/Emitter/SpawnBurst_Instantaneous.SpawnBurst_Instantaneous'})
        si(sysn, em, 'EmitterUpdateScript', 'SpawnBurst_Instantaneous', 'Spawn Count', int(e['burst']))
        if e['burst_time']:
            si(sysn, em, 'EmitterUpdateScript', 'SpawnBurst_Instantaneous', 'Spawn Time', float(e['burst_time']))
    life = e['life']
    if isinstance(life, str) and not life.startswith('='):
        life = '=' + life
    si(sysn, em, 'ParticleSpawnScript', 'InitializeParticle', 'Lifetime', life)
    for st in e['spawn']:
        _setmod(sysn, em, 'ParticleSpawnScript', st)
    for st in e['update']:
        _setmod(sysn, em, 'ParticleUpdateScript', st)
    return em


BIND = {'Position': 'PositionBinding', 'Color': 'ColorBinding', 'SpriteSize': 'SpriteSizeBinding', 'Scale': 'ScaleBinding',
        'MeshOrientation': 'MeshOrientationBinding', 'LightRadius': 'RadiusBinding', 'SubImageIndex': 'SubImageIndexBinding',
        'SpriteRotation': 'SpriteRotationBinding', 'MeshIndex': 'MeshIndexBinding', 'SpriteFacing': 'SpriteFacingBinding',
        'Velocity': 'VelocityBinding', 'SpriteAlignment': 'SpriteAlignmentBinding'}


def _written(e):
    return {n.split('.', 1)[1] for st in e['spawn'] + e['update'] for n, _ in st if n.startswith('Particles.')}


def stale_bindings(sysn, spec):
    """renderer bindings of attributes the emitter writes that the renderer does not see (it then draws nothing)"""
    bad = []
    for e in spec['emitters']:
        rd = L['renderer_data'](sysn, e['name'], 0)
        for a in _written(e):
            k = BIND.get(a)
            if k and k in rd and isinstance(rd[k], dict) and rd[k].get('bBindingExistsOnSource') is False:
                bad.append(e['name'] + '.' + k)
    return bad


def _touch(sysn, spec):
    for e in spec['emitters']:
        life = e['life'] if not isinstance(e['life'], str) or e['life'].startswith('=') else '=' + e['life']
        si(sysn, e['name'], 'ParticleSpawnScript', 'InitializeParticle', 'Lifetime', life)
    si(sysn, SYNC, 'ParticleSpawnScript', 'InitializeParticle', 'Lifetime', '=1.0')


# UE 5.9 trap (found in the particle dumps): the emitter whose module was edited LAST before the final save keeps a stale
# compiled spawn script (its particles get uninitialised attributes: garbage positions, sizes, colours). Every system
# therefore ends with an empty 'Sync' emitter (no spawn, no renderer, completes at once) that takes that last edit.
SYNC = 'Sync'


def add_sync(sysn):
    call('AddEmitter', system=sysref(sysn), templateEmitter={'refPath': L['TEMPL'] + 'Minimal.Minimal'}, emitterName=SYNC)
    L['emitter_props'](sysn, SYNC, {'SimTarget': 'CPUSim', 'bLocalSpace': True})
    call('RemoveRenderer', rendererRef={'system': sysref(sysn), 'emitterName': SYNC, 'rendererIndex': 0})
    si(sysn, SYNC, 'EmitterUpdateScript', 'EmitterState', 'Life Cycle Mode', 'E:Self')
    si(sysn, SYNC, 'EmitterUpdateScript', 'EmitterState', 'Loop Behavior', 'E:Once')
    si(sysn, SYNC, 'EmitterUpdateScript', 'EmitterState', 'Loop Duration', 0.05)


def build(sysn):
    spec = SPECS[sysn]
    path = FX + '/' + sysn
    if E.does_asset_exist(path):
        # deleting and recreating a Niagara system in one session crashes on save (SerializePinArray), even after GC:
        # build_systems.sh removes the .uasset files BEFORE the engine starts
        raise RuntimeError('%s exists: rebuild through build_systems.sh (it deletes the file before the engine starts)' % path)
    call('CreateNiagaraSystem', assetName=sysn, assetPath=FX,
         templateSystem={'refPath': '/Niagara/DefaultAssets/DefaultSystem.DefaultSystem'})
    call('RemoveEmitter', emitterRef={'system': sysref(sysn), 'emitterName': 'Fountain'})
    if spec.get('user'):
        L['user_vars'](sysn, spec['user'])
    done = []
    for e in spec['emitters']:
        try:
            done.append(build_emitter(sysn, e))
        except Exception as ex:  # noqa: BLE001
            E.save_asset(path, False)
            return {'system': sysn, 'failed_emitter': e['name'], 'error': str(ex)[:2500], 'done': done}
    add_sync(sysn)
    # The save finishes the compile; renderers only rebind to the attributes the modules write after one more compiled
    # module edit (MegaJam trap), so touch every emitter's lifetime and save again until no written binding is stale.
    E.save_asset(path, False)
    c = L['wait_compile'](sysn)
    stale, rounds = None, 0
    for rounds in range(1, 4):
        _touch(sysn, spec)
        E.save_asset(path, False)
        c = L['wait_compile'](sysn)
        stale = stale_bindings(sysn, spec)
        if not stale:
            break
    return {'system': sysn, 'emitters': done, 'compile': c, 'stale_bindings': stale, 'touch_rounds': rounds}
