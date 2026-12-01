# Robot Jet World fx, P44 (SPEC_V3_P44 section 11.4): combat, crash and explosion effects.
# exec'd at the end of fx_systems.py's spec section: it shares that file's helpers (emitter, sprite, mesh, light, r, s, f,
# c4, wpos, wdir, drag_grav, bounce_stages, ...) and adds to its SPECS. Built by the same builder.
#
# Every system has the user floats `Scale` (1) and `Intensity` (1) (SPEC 11.4); extras are listed per system and in the README.
# Conventions (see README "P44"):
#   directional one-shots (muzzles, bolts, tracers, punch): LOCAL, spawned at the point with +X = the direction;
#   surface impacts (blaster, guns, crash): WORLD-space particles, spawned at the hit with +X = the surface NORMAL
#     (C++: UKismetMathLibrary::MakeRotFromX(Hit.ImpactNormal)); the surface is the local plane x = 0;
#   the explosion: LOCAL, spawned with ZERO rotation (world axes, +Z up);
#   trails (damage smoke, missile smoke): WORLD-space particles from a component ATTACHED to the moving actor; spawn
#     positions are spread back along the owner's last frame of motion so fast movers leave a continuous trail.
ATTR.update({'Col': 'col', 'Vel': 'v3', 'V0': 'v3'})

SV = [('Emitter.S', 'L:User.Scale'), ('Emitter.I', 'L:User.Intensity')]
ZERO_V = ('Particles.Velocity', '=float3(0.0, 0.0, 0.0)')
# world z of the system's +X (the surface normal of an impact): a ground hit (normal up) bounces its bits on the hit
# plane; a wall hit has no floor nearby, so its bits just fall (the plane is far below)
NZ = 'mul(float4(1.0, 0.0, 0.0, 0.0), Engine.Owner.SystemLocalToWorld).z'
GROUND_IF_UP = '(Engine.Owner.Position.z - 100000000.0 * step(%s, 0.7))' % NZ
# continuous world trails: spread the spawn back along the owner's motion this frame (no clumps at 450 m/s)
TRAIL_BACK = ' - Engine.Owner.Velocity * Engine.DeltaTime * rand(1.0)'
HEMI = '=normalize(float3(abs(%s) + 0.3, %s, %s))' % (s(1), s(1), s(1))     # random direction in the +X hemisphere


def _bb(heat):
    """blackbody approximation (linear): 3400 K (1, .63, .32) at heat 1 -> 1100 K (1, .12, 0) at 0 (as NS_Sparks)"""
    h2 = '(%s * %s)' % (heat, heat)
    return ('lerp(lerp(float3(1.0, 0.12, 0.0), float3(1.0, 0.40, 0.10), saturate(%s * 2.0)), float3(1.0, 0.63, 0.32), saturate(%s * 2.0 - 1.0))'
            % (h2, h2))


def burst_sparks(name, n, speed, life, dirx, mask='1.0', ground=None, tint=None, emit_vars=(), emit_calc=(), width=(2.0, 4.5),
                 glow=1.0, rate=None, loop=ONCE(2.0), drag=0.6, bounds=((-6000, -6000, -3000), (6000, 6000, 4000))):
    """world-space velocity-aligned sparks spawned at the system with direction `dirx` (local, rotated into world);
    colour cools along the blackbody ramp (an energy tint for the first half of the life when `tint` is given)"""
    heat = '(1.0 - %s)' % NA
    col = _bb(heat)
    if tint:
        col = 'lerp(%s, %s.rgb * 1.4 + 0.15, saturate(%s * 2.0 - 0.9))' % (col, tint, heat)
    em = 'min(60.0 * pow(%s, 1.6), 38.0) * %s' % (heat, f(glow))
    upd = [[drag_grav(drag, -980.0)]] + (bounce_stages(ground, 0.4, 0.7) if ground else [[INTEG]])
    upd += [[('Particles.Color', '=float4(%s * %s, saturate(%s * 1.6))' % (col, em, heat)),
             ('Particles.SpriteSize', '=float2(Particles.W, max(Particles.W * 2.5, length(Particles.Velocity) * 0.022)) * Particles.Keep')]]
    spawn = [[('Particles.Dir', dirx), B0, ('Particles.Keep', '=' + mask)],
             [('Particles.Position', '=' + wpos('float3(%s, %s, %s)' % (r(2, 12), s(8), s(8)))),
              ('Particles.Velocity', '=' + wdir('Particles.Dir * %s' % speed)),
              ('Particles.W', '=%s + %s * pow(rand(1.0), 3.0)' % (f(width[0]), f(width[1] - width[0])))]]
    return emitter(name, life, spawn, upd, sprite('M_FX_Spark', align='VelocityAligned', facing='FaceCamera'), burst=None if rate else n,
                   rate=rate, loop=loop, local=False, emit_vars=emit_vars, emit_calc=emit_calc, bounds=bounds)


def flash(name, life, pos, size, col, vars_, calc=(), mat='M_FX_Glow', loop=ONCE(2.0), bounds=((-1500, -1500, -1500), (1500, 1500, 1500)),
          facing='FaceCamera', extra_spawn=(), extra_upd=()):
    """one LOCAL glow sprite (burst 1 -> the builder's 2 identical half-intensity particles); size / colour may use NA"""
    return emitter(name, f(life), [[('Particles.Position', '=' + pos), ZERO_V] + list(extra_spawn)],
                   [[('Particles.SpriteSize', '=float2(1.0, 1.0) * ' + size), ('Particles.Color', '=' + col)] + list(extra_upd)],
                   sprite(mat, facing=facing, hint=2), burst=1, loop=loop, emit_vars=vars_, emit_calc=calc, bounds=bounds)


def flash_light(name, life, pos, col, radius, vars_, calc=(), loop=ONCE(2.0), bounds=((-1500, -1500, -1500), (1500, 1500, 1500))):
    return emitter(name, f(life), [[('Particles.Position', '=' + pos), ZERO_V]],
                   [[('Particles.Color', '=' + col), ('Particles.LightRadius', '=' + radius)]],
                   light(), burst=1, loop=loop, emit_vars=vars_, emit_calc=calc, bounds=bounds)


def puffs(name, n, life, pos, vel, size0, grow, rgb, alpha, vars_, calc=(), drag=2.0, grav=0.0, buoy=0.0, fade_io=(0.06, 0.5),
          cap=None, rate=None, loop=ONCE(3.0), local=False, mat='M_FX_Smoke', bounds=((-6000, -6000, -3000), (6000, 6000, 6000)),
          extra_spawn=(), zclamp=None, dirx=None):
    """lit smoke / dust / spray puffs (M_FX_Smoke, 2 x 2 sheet). pos / vel: spawn expressions (already world for world
    emitters); size0: base size expression; grow: SpriteSize = BaseSize x (0.55 + grow sqrt(NA)); rgb: float3 expression"""
    size = 'Particles.BaseSize * (0.55 + %s * pow(%s, 0.5))' % (f(grow), NA)
    if cap:
        size = 'min(%s, float2(1.0, 1.0) * %s)' % (size, cap)
    upd = [[drag_grav(drag, grav, buoy), spin_upd(30)], [INTEG]]
    if zclamp:
        upd.append([('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, %s)' % zclamp)])
    upd.append([('Particles.SpriteSize', '=' + size),
                ('Particles.Color', '=float4(Particles.BaseColor.rgb, %s * %s)' % (alpha, fade(*fade_io)))])
    return emitter(name, life,
                   [[dirx or HDIR, SPIN0, ROT, SUB4] + list(extra_spawn),
                    [('Particles.Position', '=' + pos), ('Particles.Velocity', '=' + vel),
                     ('Particles.BaseSize', '=float2(1.0, 1.0) * ' + size0),
                     ('Particles.BaseColor', '=float4(%s, 1.0)' % rgb)]],
                   upd, sprite(mat, sub=(2, 2)), burst=None if rate else n, rate=rate, loop=loop, local=local,
                   emit_vars=vars_, emit_calc=calc, bounds=bounds)


def bits(name, n, life, pos, vel, size, col, vars_, calc=(), mask='1.0', ground=None, drag=0.3, mat='M_FX_Chip', spin=600, extra_spawn=(),
         col_upd=None, loop=ONCE(3.0), bounds=((-6000, -6000, -3000), (6000, 6000, 4000))):
    """small world-space sprites with gravity (chips, clods, drops, flakes, glass); one bounce on `ground` if given"""
    upd = [[drag_grav(drag, -980.0), spin_upd(spin)]] + (bounce_stages(ground, 0.3, 0.6) if ground else [[INTEG]])
    upd += [[('Particles.SpriteSize', '=Particles.BaseSize * saturate((1.0 - %s) / 0.2) * Particles.Keep' % NA),
             ('Particles.Color', '=' + (col_upd or 'Particles.BaseColor'))]]
    return emitter(name, life,
                   [[ROT, SPIN0, B0, ('Particles.Keep', '=' + mask)] + list(extra_spawn),
                    [('Particles.Position', '=' + pos), ('Particles.Velocity', '=' + vel),
                     ('Particles.BaseSize', '=' + size), ('Particles.BaseColor', '=' + col)]],
                   upd, sprite(mat), burst=n, loop=loop, local=False, emit_vars=vars_, emit_calc=calc, bounds=bounds)


# ================================================================================================ bolts / tracers
# NS_BlasterBolt / NS_Tracer_Jet: COSMETIC (the hit is hitscan, decided in C++). LOCAL, one-shot: spawn at the muzzle with
# +X = the shot direction (muzzle -> hit point). User: Distance (cm, muzzle -> hit point; the bolt stops there),
# Speed (cm/s; the jet passes 120000 + its own speed along the shot), Color (linear), Scale, Intensity.
# A custom-aligned streak (M_FX_Bolt: white-hot core, coloured halo) + a soft glow riding on it. It leaves the muzzle at
# full length (spawned half a length out), shortens to fit the remaining distance, and is gone at the hit point.
def bolt_system(col, speed, length, width, halo):
    v = SV + [('Emitter.Col', 'L:User.Color'), ('Emitter.D', 'L:User.Distance'), ('Emitter.Sp', 'L:User.Speed')]
    life = '=clamp(Emitter.D / max(Emitter.Sp, 100.0), 0.02, 3.0)'
    lb = '(%s * Emitter.S)' % f(length)
    ln = 'min(%s, max(2.0 * min(Particles.Position.x, Emitter.D - Particles.Position.x), 0.0))' % lb
    start = [[('Particles.Position', '=float3(0.5 * %s, 0.0, 0.0)' % lb), ('Particles.Velocity', '=float3(Emitter.Sp, 0.0, 0.0)'),
              ('Particles.SpriteAlignment', '=float3(1.0, 0.0, 0.0)')]]
    bb = ((-300, -500, -500), (155000, 500, 500))
    return dict(user=[('Scale', 1.0), ('Intensity', 1.0), ('Color', col + (1.0,)), ('Distance', 150000.0), ('Speed', float(speed))], emitters=[
        emitter('Bolt', life, start + [[('Particles.SpriteSize', '=float2(%s * Emitter.S, %s)' % (f(width), lb)),
                                        ('Particles.Color', '=float4(Emitter.Col.rgb * Emitter.I * 3.0, 1.0)')]],
                [[INTEG],
                 [('Particles.SpriteAlignment', '=float3(1.0, 0.0, 0.0)'),
                  ('Particles.SpriteSize', '=float2(%s * Emitter.S, %s)' % (f(width), ln)),
                  ('Particles.Color', '=float4(Emitter.Col.rgb * Emitter.I * 6.0, 1.0)')]],
                sprite('M_FX_Bolt', align='CustomAlignment', hint=2), burst=1, loop=ONCE(3.2), emit_vars=v, bounds=bb),
        emitter('Halo', life, start + [[('Particles.SpriteSize', '=float2(1.0, 1.0) * %s * Emitter.S' % f(halo))]],
                [[INTEG],
                 [('Particles.SpriteSize', '=float2(1.0, 1.0) * %s * Emitter.S * step(1.0, Emitter.D - Particles.Position.x)' % f(halo)),
                  ('Particles.Color', '=float4(Emitter.Col.rgb * Emitter.I * 1.6, 0.55)')]],
                sprite('M_FX_Glow', hint=1), burst=1, loop=ONCE(3.2), emit_vars=v, bounds=bb),
    ])


BLASTER_CYAN = (0.22, 0.80, 1.0)
SPECS['NS_BlasterBolt'] = bolt_system(BLASTER_CYAN, 60000.0, 900.0, 70.0, 300.0)
SPECS['NS_Tracer_Jet'] = bolt_system((1.0, 0.50, 0.16), 120000.0, 1500.0, 34.0, 170.0)

# ================================================================================================ blaster muzzle
# LOCAL one-shot, spawn ATTACHED to socket Muzzle_R, +X = the shot direction. User: Color (bolt colour), Scale, Intensity.
# A 1.5 m flash (0.07 s), 4 flash petals along the barrel, 12 energy sparks, a 6 m light (0.07 s), 3 faint vapour wisps.
MZ_V = SV + [('Emitter.Col', 'L:User.Color')]
MZ_B = ((-300, -400, -400), (900, 400, 400))
SPECS['NS_BlasterMuzzle'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0), ('Color', BLASTER_CYAN + (1.0,))], emitters=[
    flash('Flash', 0.07, 'float3(30.0, 0.0, 0.0) * Emitter.S', '150.0 * Emitter.S * (1.0 - 0.5 * %s)' % NA,
          'float4((Emitter.Col.rgb * 5.0 + 1.5) * Emitter.I, 1.0)', MZ_V, loop=ONCE(0.8), bounds=MZ_B),
    emitter('Petals', r(0.045, 0.075),
            [[('Particles.SpriteAlignment', '=normalize(float3(1.0, %s, %s))' % (s(0.35), s(0.35)))],
             [('Particles.Position', '=Particles.SpriteAlignment * %s * Emitter.S' % r(60, 120)), ZERO_V,
              ('Particles.BaseSize', '=float2(%s, %s) * Emitter.S' % (r(30, 50), r(140, 260)))]],
            [[('Particles.SpriteAlignment', '=Particles.SpriteAlignment'),
              ('Particles.SpriteSize', '=Particles.BaseSize * (1.0 - 0.6 * %s)' % NA),
              ('Particles.Color', '=float4(Emitter.Col.rgb * Emitter.I * 4.0, 1.0)')]],
            sprite('M_FX_Bolt', align='CustomAlignment', hint=2), burst=4, loop=ONCE(0.8), emit_vars=MZ_V, bounds=MZ_B),
    emitter('Sparks', r(0.06, 0.16),
            [[('Particles.Dir', '=normalize(float3(1.0, %s, %s))' % (s(0.3), s(0.3)))],
             [('Particles.Position', '=float3(40.0, 0.0, 0.0) * Emitter.S'), ('Particles.Velocity', '=Particles.Dir * %s * Emitter.S' % r(1500, 3500)),
              ('Particles.W', '=' + r(2.5, 5.0))]],
            [[drag_grav(4.0)], [INTEG],
             [('Particles.SpriteSize', '=float2(Particles.W, max(Particles.W * 3.0, length(Particles.Velocity) * 0.02))'),
              ('Particles.Color', '=float4((Emitter.Col.rgb * 0.6 + 0.4) * 25.0 * Emitter.I * (1.0 - %s), 1.0 - %s)' % (NA, NA))]],
            sprite('M_FX_Spark', align='VelocityAligned'), burst=12, loop=ONCE(0.8), emit_vars=MZ_V, bounds=MZ_B),
    flash_light('Light', 0.07, 'float3(60.0, 0.0, 0.0) * Emitter.S', 'float4(Emitter.Col.rgb * 60.0 * Emitter.I * (1.0 - %s), 1.0)' % NA,
                '600.0 * Emitter.S', MZ_V, loop=ONCE(0.8), bounds=MZ_B),
    puffs('Wisp', 3, r(0.35, 0.6), 'float3(%s, %s, %s) * Emitter.S' % (r(40, 90), s(10), s(10)),
          'float3(%s, %s, %s) * Emitter.S' % (r(80, 200), s(40), r(10, 60)), '%s * Emitter.S' % r(30, 50), 2.2,
          'float3(0.80, 0.86, 0.90)', '0.16 * saturate(Emitter.I)', MZ_V, drag=3.0, loop=ONCE(0.8), local=True, bounds=MZ_B),
])

# ================================================================================================ surface helpers
SURF_V = [('Emitter.Sf', 'L:User.Surface')]
SURF_C = [('Emitter.Hd', '=step(Emitter.Sf, 0.5)'), ('Emitter.So', '=step(0.5, Emitter.Sf) * step(Emitter.Sf, 1.5)'),
          ('Emitter.Wt', '=step(1.5, Emitter.Sf)')]
EARTH = (0.36, 0.31, 0.24)
CLOD = (0.16, 0.12, 0.08)
IMP_B = ((-3000, -3000, -3000), (3000, 3000, 3000))

# ================================================================================================ blaster impact
# WORLD particles, one-shot; spawn at the hit with +X = the surface normal (MakeRotFromX(ImpactNormal)). User: Surface
# (0 hard: energy sparks + ember glow + smoke wisps; 1 soft (PM_Soft, landscape): dust + clods; 2 water: spray + drops),
# Color (the bolt's), Scale (1; ~1.5 for a heavy hit), Intensity. Every surface gets the energy flash + a 6.5 m light.
# The scorch mark on hard surfaces is the decal M_ScorchDecal (C++ spawns it; see the README).
BI_V = SV + [('Emitter.Col', 'L:User.Color')] + SURF_V
SPECS['NS_BlasterImpact'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0), ('Color', BLASTER_CYAN + (1.0,)), ('Surface', 0.0)], emitters=[
    flash('Flash', 0.09, 'float3(20.0, 0.0, 0.0) * Emitter.S', '280.0 * Emitter.S * (0.7 + 0.6 * %s)' % NA,
          'float4((Emitter.Col.rgb * 6.0 + 1.5) * Emitter.I, 1.0 - %s)' % NA, BI_V, SURF_C, bounds=IMP_B),
    flash_light('Light', 0.1, 'float3(40.0, 0.0, 0.0) * Emitter.S', 'float4(Emitter.Col.rgb * 60.0 * Emitter.I * (1.0 - %s), 1.0)' % NA,
                '650.0 * Emitter.S', BI_V, SURF_C, bounds=IMP_B),
    burst_sparks('Sparks', 26, '%s * Emitter.S' % r(500, 1700), r(0.25, 0.6), HEMI, '(Emitter.Hd + 0.35 * Emitter.So)', GROUND_IF_UP,
                 tint='Emitter.Col', emit_vars=BI_V, emit_calc=SURF_C, width=(2.5, 5.5)),
    flash('Ember', 0.9, 'float3(4.0, 0.0, 0.0)', '90.0 * Emitter.S', 'float4(1.0, 0.42, 0.12, 1.0) * 3.0 * Emitter.I * pow(1.0 - %s, 1.5) * Emitter.Hd' % NA,
          BI_V, SURF_C, bounds=IMP_B),
    puffs('Smoke', 5, r(0.8, 1.3), wpos('float3(%s, %s, %s)' % (r(10, 40), s(20), s(20))),
          wdir('float3(%s, %s, %s)' % (r(60, 180), s(60), s(60))) + ' + float3(0.0, 0.0, %s)' % r(40, 90), '%s * Emitter.S' % r(50, 80), 2.0,
          'float3(0.16, 0.155, 0.15) * %s' % r(0.85, 1.2), '0.35 * Emitter.Hd', BI_V, SURF_C, drag=1.5, buoy=30.0, bounds=IMP_B),
    puffs('Dust', 8, r(0.7, 1.2), wpos('float3(%s, %s, %s)' % (r(10, 40), s(30), s(30))),
          wdir('float3(%s, %s, %s)' % (r(200, 600), s(250), s(250))) + ' * Emitter.S', '%s * Emitter.S' % r(70, 120), 2.2,
          'float3(%s, %s, %s) * %s' % (f(EARTH[0]), f(EARTH[1]), f(EARTH[2]), r(0.85, 1.15)), '0.55 * Emitter.So', BI_V, SURF_C,
          drag=2.4, grav=-150.0, bounds=IMP_B),
    bits('Clods', 10, r(0.6, 1.1), wpos('float3(%s, %s, %s)' % (r(2, 10), s(15), s(15))),
         wdir('normalize(float3(1.0, %s, %s)) * %s * Emitter.S' % (s(0.7), s(0.7), r(300, 900))), 'float2(1.0, 1.0) * %s * Emitter.S' % r(5, 12),
         c4(*CLOD), BI_V, SURF_C, mask='Emitter.So', ground=GROUND_IF_UP, bounds=IMP_B),
    puffs('Spray', 12, r(0.6, 1.0), wpos('float3(%s, %s, %s)' % (r(5, 30), s(25), s(25))),
          wdir('float3(%s, %s, %s)' % (r(400, 900), s(200), s(200))) + ' * Emitter.S', '%s * Emitter.S' % r(50, 90), 1.6,
          'float3(%s, %s, %s)' % SPRAY, '0.65 * Emitter.Wt', BI_V, SURF_C, drag=0.8, grav=-980.0, bounds=IMP_B),
    bits('Drops', 20, r(0.5, 1.0), wpos('float3(%s, %s, %s)' % (r(2, 10), s(15), s(15))),
         wdir('normalize(float3(1.0, %s, %s)) * %s * Emitter.S' % (s(0.5), s(0.5), r(300, 1100))), 'float2(1.0, 1.0) * %s * Emitter.S' % r(4, 9),
         c4(0.86, 0.91, 0.95), BI_V, SURF_C, mask='Emitter.Wt', drag=0.2, bounds=IMP_B,
         col_upd='Particles.BaseColor * float4(1.0, 1.0, 1.0, step(Engine.Owner.Position.z - 5.0, Particles.Position.z))'),
])

# ================================================================================================ jet gun impact
# As NS_BlasterImpact (WORLD, +X = normal, User Surface 0/1/2, Scale, Intensity) but a bullet hit: small and cheap (the guns
# fire 20 rounds/s per gun; spawn one per round or one per 2-3 rounds): hard = 10 hot sparks + a concrete dust puff + chips,
# soft = a dirt spurt + clods, water = a tall thin spout + drops; a 0.04 s flash and a 2.5 m light on every surface.
GI_V = SV + SURF_V
SPECS['NS_GunImpact'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0), ('Surface', 0.0)], emitters=[
    flash('Flash', 0.045, 'float3(10.0, 0.0, 0.0) * Emitter.S', '80.0 * Emitter.S', 'float4(1.0, 0.62, 0.3, 1.0) * 6.0 * Emitter.I', GI_V, SURF_C,
          bounds=IMP_B),
    flash_light('Light', 0.045, 'float3(30.0, 0.0, 0.0)', 'float4(1.0, 0.6, 0.3, 1.0) * 25.0 * Emitter.I', '250.0 * Emitter.S', GI_V, SURF_C,
                bounds=IMP_B),
    burst_sparks('Sparks', 10, '%s * Emitter.S' % r(600, 2000), r(0.15, 0.4), HEMI, 'Emitter.Hd', GROUND_IF_UP, emit_vars=GI_V, emit_calc=SURF_C),
    puffs('Dust', 3, r(0.6, 1.0), wpos('float3(%s, %s, %s)' % (r(10, 30), s(15), s(15))),
          wdir('float3(%s, %s, %s)' % (r(200, 450), s(120), s(120))) + ' * Emitter.S', '%s * Emitter.S' % r(45, 75), 2.0,
          'float3(0.45, 0.43, 0.40) * %s' % r(0.85, 1.1), '0.45 * Emitter.Hd', GI_V, SURF_C, drag=2.6, grav=-100.0, bounds=IMP_B),
    bits('Chips', 6, r(0.4, 0.8), wpos('float3(%s, %s, %s)' % (r(2, 8), s(8), s(8))),
         wdir('normalize(float3(1.0, %s, %s)) * %s * Emitter.S' % (s(0.8), s(0.8), r(400, 1000))), 'float2(1.0, 1.0) * %s * Emitter.S' % r(3, 7),
         'lerp(%s, %s, step(rand(1.0), 0.5))' % (c4(*ASPHALT), c4(*CONCRETE)), GI_V, SURF_C, mask='Emitter.Hd', ground=GROUND_IF_UP, bounds=IMP_B),
    puffs('Spurt', 5, r(0.5, 0.9), wpos('float3(%s, %s, %s)' % (r(10, 40), s(15), s(15))),
          wdir('float3(%s, %s, %s)' % (r(400, 800), s(100), s(100))) + ' * Emitter.S', '%s * Emitter.S' % r(40, 70), 1.8,
          'float3(%s, %s, %s) * %s' % (f(EARTH[0]), f(EARTH[1]), f(EARTH[2]), r(0.85, 1.15)), '0.55 * Emitter.So', GI_V, SURF_C,
          drag=2.0, grav=-400.0, bounds=IMP_B),
    bits('Clods', 8, r(0.5, 0.9), wpos('float3(%s, %s, %s)' % (r(2, 8), s(10), s(10))),
         wdir('normalize(float3(1.0, %s, %s)) * %s * Emitter.S' % (s(0.5), s(0.5), r(400, 1000))), 'float2(1.0, 1.0) * %s * Emitter.S' % r(4, 9),
         c4(*CLOD), GI_V, SURF_C, mask='Emitter.So', ground=GROUND_IF_UP, bounds=IMP_B),
    puffs('Spout', 6, r(0.6, 1.0), wpos('float3(%s, %s, %s)' % (r(5, 40), s(10), s(10))),
          wdir('float3(%s, %s, %s)' % (r(500, 950), s(60), s(60))) + ' * Emitter.S', '%s * Emitter.S' % r(30, 55), 1.4,
          'float3(%s, %s, %s)' % SPRAY, '0.7 * Emitter.Wt', GI_V, SURF_C, drag=0.6, grav=-980.0, bounds=IMP_B),
    bits('Drops', 14, r(0.5, 0.9), wpos('float3(%s, %s, %s)' % (r(2, 10), s(8), s(8))),
         wdir('normalize(float3(1.0, %s, %s)) * %s * Emitter.S' % (s(0.35), s(0.35), r(400, 1100))), 'float2(1.0, 1.0) * %s * Emitter.S' % r(3, 7),
         c4(0.86, 0.91, 0.95), GI_V, SURF_C, mask='Emitter.Wt', drag=0.2, bounds=IMP_B,
         col_upd='Particles.BaseColor * float4(1.0, 1.0, 1.0, step(Engine.Owner.Position.z - 5.0, Particles.Position.z))'),
])

# ================================================================================================ jet gun muzzle (looping)
# LOOPING, LOCAL, attach to sockets Gun_L / Gun_R (or Gun_Nose), +X = the barrel. User: Fire (0 = off, 1 = firing; keep the
# component active and set Fire), Scale, Intensity. Flashes at 30/s and petals at 40/s while Fire > 0 (20 rounds/s look
# continuous), a flickering 7 m light, and a light gun-smoke haze trailing in world space.
JM_V = SV + [('Emitter.F', 'L:User.Fire')]
JM_C = [('Emitter.Flk', '=0.6 + rand(0.8)')]
JM_B = ((-400, -400, -400), (1000, 400, 400))
SPECS['NS_JetMuzzle'] = dict(user=[('Fire', 0.0), ('Scale', 1.0), ('Intensity', 1.0)], emitters=[
    emitter('Flash', '0.035',
            [[('Particles.Position', '=float3(%s, 0.0, 0.0) * Emitter.S' % r(30, 60)), ZERO_V,
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(60, 120))]],
            [[('Particles.SpriteSize', '=Particles.BaseSize'), ('Particles.Color', '=float4(1.0, 0.55, 0.24, 1.0) * 3.5 * Emitter.I')]],
            sprite('M_FX_Glow', hint=2), rate='=Emitter.F * 30.0', loop=FOREVER, emit_vars=JM_V, bounds=JM_B),
    emitter('Petals', '0.03',
            [[('Particles.SpriteAlignment', '=normalize(float3(1.0, %s, %s))' % (s(0.25), s(0.25)))],
             [('Particles.Position', '=Particles.SpriteAlignment * %s * Emitter.S' % r(70, 140)), ZERO_V,
              ('Particles.BaseSize', '=float2(%s, %s) * Emitter.S' % (r(35, 55), r(150, 320)))]],
            [[('Particles.SpriteAlignment', '=Particles.SpriteAlignment'), ('Particles.SpriteSize', '=Particles.BaseSize'),
              ('Particles.Color', '=float4(1.0, 0.55, 0.25, 1.0) * 5.0 * Emitter.I')]],
            sprite('M_FX_Bolt', align='CustomAlignment', hint=2), rate='=Emitter.F * 40.0', loop=FOREVER, emit_vars=JM_V, bounds=JM_B),
    emitter('Light', '1000000.0',
            [[('Particles.Position', '=float3(60.0, 0.0, 0.0)'), ZERO_V]],
            [[('Particles.Flk', '=Emitter.Flk')],
             [('Particles.Color', '=float4(1.0, 0.6, 0.3, 1.0) * 40.0 * Emitter.I * saturate(Emitter.F) * Particles.Flk'),
              ('Particles.LightRadius', '=700.0 * Emitter.S * step(0.01, Emitter.F)')]],
            light(), burst=1, loop=FOREVER, emit_vars=JM_V, emit_calc=JM_C, bounds=JM_B),
    puffs('Smoke', 0, r(0.35, 0.6), wpos('float3(%s, %s, %s)' % (r(40, 90), s(10), s(10))) + TRAIL_BACK,
          wdir('float3(%s, %s, %s)' % (r(100, 300), s(60), s(60))), '%s * Emitter.S' % r(40, 60), 2.6,
          'float3(0.55, 0.54, 0.52)', '0.16 * saturate(Emitter.I)', JM_V, drag=3.0, rate='=Emitter.F * 14.0', loop=FOREVER,
          bounds=((-30000, -30000, -30000), (30000, 30000, 30000))),
])

# ================================================================================================ punch impact
# Spawn at the fist's hit point, +X = the punch direction. User: Scale (1; hit 3 = 1.6), Intensity. A 2.6 m flash, a
# shock ring in the plane across the punch (0.2 s), 36 sparks thrown forward, 12 metal flakes, a paint-dust puff, a 8 m light.
PU_V = SV
PU_B = ((-2000, -2000, -2000), (3000, 2000, 2000))
SPECS['NS_PunchImpact'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0)], emitters=[
    flash('Flash', 0.07, 'float3(0.0, 0.0, 0.0)', '200.0 * Emitter.S * (0.6 + 0.8 * %s)' % NA, 'float4(1.0, 0.80, 0.55, 1.0) * 2.5 * Emitter.I * (1.0 - 0.6 * %s)' % NA,
          PU_V, loop=ONCE(1.6), bounds=PU_B),
    flash('Ring', 0.2, 'float3(10.0, 0.0, 0.0)', '(120.0 + 520.0 * pow(%s, 0.6)) * Emitter.S' % NA,
          'float4(float3(1.0, 0.9, 0.75) * 2.5 * Emitter.I, pow(1.0 - %s, 1.5))' % NA, PU_V, mat='M_FX_Ring', facing='CustomFacingVector',
          loop=ONCE(1.6), bounds=PU_B, extra_spawn=[('Particles.SpriteFacing', '=float3(1.0, 0.0, 0.0)')],
          extra_upd=[('Particles.SpriteFacing', '=float3(1.0, 0.0, 0.0)')]),
    burst_sparks('Sparks', 36, '%s * Emitter.S' % r(700, 2200), r(0.2, 0.6), '=normalize(float3(1.0, %s, %s))' % (s(0.8), s(0.8)),
                 emit_vars=PU_V, loop=ONCE(1.6), bounds=PU_B),
    bits('Flakes', 12, r(0.7, 1.3), wpos('float3(%s, %s, %s)' % (r(0, 30), s(30), s(30))),
         wdir('normalize(float3(1.0, %s, %s + 0.3)) * %s * Emitter.S' % (s(1.0), s(0.6), r(400, 1200))), 'float2(1.0, 1.0) * %s * Emitter.S' % r(6, 16),
         'lerp(%s, %s, step(rand(1.0), 0.5))' % (c4(0.12, 0.13, 0.15), c4(0.55, 0.56, 0.58)), PU_V, loop=ONCE(1.6), bounds=PU_B),
    puffs('Puff', 6, r(0.4, 0.7), wpos('float3(%s, %s, %s)' % (r(0, 40), s(30), s(30))),
          wdir('float3(%s, %s, %s)' % (r(100, 300), s(150), s(150))), '%s * Emitter.S' % r(60, 100), 2.0,
          'float3(0.5, 0.5, 0.5)', '0.25 * saturate(Emitter.I)', PU_V, drag=3.0, loop=ONCE(1.6), bounds=PU_B),
    flash_light('Light', 0.08, 'float3(-40.0, 0.0, 0.0)', 'float4(1.0, 0.85, 0.6, 1.0) * 50.0 * Emitter.I * (1.0 - %s)' % NA,
                '800.0 * Emitter.S', PU_V, loop=ONCE(1.6), bounds=PU_B),
])

# ================================================================================================ crash impact
# A jet slamming into a building (SPEC 9.3 Impact phase). WORLD particles, one-shot; spawn at the contact point with +X = the
# wall normal (out of the wall). User: Glass (0; 1 = a glass facade: 70 glinting shards), Scale, Intensity.
# A 7 m flash + a 30 m light, 200 sparks + 0.6 s of grinding sparks, 22 torn metal plates (some glowing hot),
# 26 concrete chunks, a 28-puff concrete dust burst spreading along the wall.
CR_V = SV + [('Emitter.Gl', 'L:User.Glass')]
CR_B = ((-8000, -8000, -8000), (8000, 8000, 6000))
PLATE_COL = 'lerp(lerp(%s, %s, step(rand(1.0), 0.5)), %s, step(rand(1.0), 0.3))' % (c4(0.11, 0.12, 0.13), c4(0.06, 0.08, 0.16), c4(0.55, 0.56, 0.58))
CHUNK_UPD = [[('Particles.Ang', '=Particles.Ang + Particles.Spin * %s' % DT)]]


def chunks(name, n, meshes, life, pos, vel, sz, col, vars_, calc=(), ground=None, hot='1.0', loop=ONCE(4.5), bounds=CR_B, mesh_index=None):
    """tumbling mesh debris (world space), one bounce on `ground`, shrinking away at the end of its life;
    colour alpha = 1 - heat (M_FX_Metal glows orange where alpha < 1)"""
    upd = [[drag_grav(0.12, -980.0)]] + (bounce_stages(ground, 0.3, 0.55) if ground else [[INTEG]])
    upd += CHUNK_UPD + [[QROT, ('Particles.Color', '=float4(Particles.BaseColor.rgb, 1.0 - Particles.Hot * pow(saturate(1.0 - %s * 1.6), 2.0))' % NA),
                         ('Particles.Scale', '=Particles.Scale * lerp(1.0, saturate((1.0 - %s) / 0.15), step(0.85, %s))' % (NA, NA))]]
    spawn = [[('Particles.Axis', '=normalize(float3(%s, %s, %s) + float3(0.0001, 0.0, 0.0))' % (s(1), s(1), s(1))),
              ('Particles.Ang', '=rand(6.2832)'), ('Particles.Spin', '=' + s(12.0)), ('Particles.Sz', '=' + sz), B0,
              ('Particles.Hot', '=' + hot)],
             [('Particles.Position', '=' + pos), ('Particles.Velocity', '=' + vel),
              ('Particles.Scale', '=float3(1.0, %s, %s) * Particles.Sz' % (r(0.7, 1.15), r(0.6, 1.1))),
              ('Particles.BaseColor', '=' + col), QROT] + ([('Particles.MeshIndex', '=' + mesh_index)] if mesh_index else [])]
    return emitter(name, life, spawn, upd, mesh(meshes, shadows=True), burst=n, loop=loop, local=False, emit_vars=vars_, emit_calc=calc,
                   bounds=bounds)


GLASS_GLINT = 'Particles.BaseColor.rgb + 4.0 * pow(saturate(sin(Particles.Ph + %s * Particles.Fq)), 40.0)' % NA
SPECS['NS_CrashImpact'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0), ('Glass', 0.0)], emitters=[
    flash('Flash', 0.12, 'float3(50.0, 0.0, 0.0) * Emitter.S', '700.0 * Emitter.S * (0.7 + 0.6 * %s)' % NA,
          'float4(1.0, 0.8, 0.55, 1.0) * 3.0 * Emitter.I * (1.0 - 0.5 * %s)' % NA, CR_V, loop=ONCE(4.5), bounds=CR_B),
    flash_light('Light', 0.18, 'float3(150.0, 0.0, 0.0) * Emitter.S', 'float4(1.0, 0.62, 0.35, 1.0) * 120.0 * Emitter.I * pow(1.0 - %s, 2.0)' % NA,
                '3000.0 * Emitter.S', CR_V, loop=ONCE(4.5), bounds=CR_B),
    burst_sparks('Sparks', 200, '%s * Emitter.S' % r(800, 3200), r(0.4, 1.2),
                 '=normalize(float3(abs(%s) * 0.8 + 0.2, %s, %s * 0.8 + 0.25))' % (s(1), s(1), s(1)), emit_vars=CR_V, width=(2.5, 6.0),
                 loop=ONCE(4.5), bounds=CR_B),
    burst_sparks('Grind', 0, '%s * Emitter.S' % r(500, 1800), r(0.25, 0.7), HEMI, emit_vars=CR_V, rate='=300.0 * Emitter.S * Emitter.I',
                 loop=ONCE(0.6), bounds=CR_B),
    chunks('Metal', 22, ['SM_FX_Plate'], r(2.5, 4.0), wpos('float3(%s, %s, %s)' % (r(20, 120), s(120), s(120))),
           wdir('normalize(float3(%s, %s, %s + 0.3)) * %s * Emitter.S' % (r(0.3, 1.0), s(1), s(0.8), r(500, 1800))),
           '(0.15 + 0.6 * pow(rand(1.0), 2.0)) * Emitter.S', PLATE_COL, CR_V, hot='step(rand(1.0), 0.3) * 0.6'),
    chunks('Concrete', 26, ['SM_FX_Chunk_Slab', 'SM_FX_Chunk_Block', 'SM_FX_Chunk_Shard'], r(2.5, 4.0),
           wpos('float3(%s, %s, %s)' % (r(10, 80), s(150), s(150))),
           wdir('normalize(float3(%s, %s, %s + 0.2)) * %s * Emitter.S' % (r(0.3, 1.0), s(1), s(0.8), r(400, 1500))),
           '(0.05 + 0.35 * pow(rand(1.0), 2.2)) * Emitter.S', '%s * %s' % (c4(0.45, 0.43, 0.40), r(0.75, 1.25)), CR_V, hot='0.0',
           mesh_index='int(floor(rand(2.999)))'),
    puffs('Dust', 28, r(2.0, 3.5), wpos('float3(%s, %s, %s) * Emitter.S' % (r(20, 150), s(250), s(250))),
          wdir('float3(%s, %s, %s)' % (r(100, 500), s(500), s(400))) + ' * Emitter.S + float3(0.0, 0.0, -50.0)', '%s * Emitter.S' % r(200, 380), 1.4,
          'float3(0.46, 0.44, 0.41) * %s' % r(0.85, 1.1), '0.5 * saturate(Emitter.I)', CR_V, drag=1.6, grav=-120.0, fade_io=(0.04, 0.55),
          cap='900.0 * Emitter.S', loop=ONCE(4.5), bounds=CR_B),
    bits('Glass', 70, r(2.0, 3.5), wpos('float3(%s, %s, %s)' % (r(10, 100), s(200), s(200))),
         wdir('normalize(float3(%s, %s, %s)) * %s * Emitter.S' % (r(0.2, 1.0), s(1), s(1), r(300, 1400))),
         'float2(%s, %s) * Emitter.S' % (r(6, 30), r(6, 30)), c4(0.42, 0.52, 0.58), CR_V, mask='Emitter.Gl', drag=0.25, mat='M_FX_Glass', spin=900,
         extra_spawn=[('Particles.Ph', '=rand(6.2832)'), ('Particles.Fq', '=' + r(40.0, 160.0))],
         col_upd='float4(%s, 1.0)' % GLASS_GLINT, loop=ONCE(4.5), bounds=CR_B),
])

# ================================================================================================ big explosion
# An enemy (robot or jet) at 0 HP, also the player's death. LOCAL, spawn with ZERO rotation (world axes, +Z up) at the
# body's centre, NOT attached. User: Scale (1 = an 8 m robot / jet), Intensity, Ground (0 in the air; 1 = on the ground /
# a roof: the fireball sits on it, debris bounces on local z 0, a dust ring rolls out), Velocity (cm/s, world: the body's
# velocity; fireball, smoke and debris inherit part of it).
# A 14 m flash, a 70 m light (0.7 s), a 44-puff fireball (0.9-1.7 s, white-yellow -> orange -> dark red), black fire
# smoke (3-5 s), a 6 s smoke COLUMN rising to ~25-30 m (puffs live 4.5-6 s: gone by ~12 s), 8 burning debris pieces that
# arc out with fire and smoke trails (1.2-3.2 s), 20 tumbling hot metal pieces, 120 sparks, a heat ring, a ground dust ring.
# Burning debris: each trail particle picks one of 8 pieces (k) and evaluates that piece's ballistic path (linear drag
# 0.55/s, gravity) at the emitter's age, from a hash of k and a per-explosion seed (from the spawn position): no events.
EX_V = SV + [('Emitter.Gnd', 'L:User.Ground'), ('Emitter.Vel', 'L:User.Velocity')]
EX_C = [('Emitter.GZ', '=lerp(-10000000.0, 0.0, step(0.5, Emitter.Gnd))'),
        ('Emitter.Seed', '=frac(sin(dot(Engine.Owner.Position, float3(0.0123, 0.0457, 0.0789))) * 43758.5453) * 97.0')]
EX_B = ((-9000, -9000, -6000), (9000, 9000, 9000))
EX_LOOP = ONCE(12.0)
BASE_Z = 'float3(0.0, 0.0, 200.0 * Emitter.S * Emitter.Gnd)'


def _h(a, b):
    return 'frac(sin((Particles.K + Emitter.Seed) * %s + %s) * 43758.5453)' % (f(a), f(b))


EMBER_SPAWN = [
    [('Particles.K', '=floor(rand(7.999))'), ('Particles.T', '=max(Emitter.Age - rand(Engine.DeltaTime), 0.0)')],
    [('Particles.V0', '=normalize(float3(%s - 0.5, %s - 0.5, 0.35 + 0.65 * %s)) * (1400.0 + 1600.0 * %s) * Emitter.S + Emitter.Vel * 0.5'
      % (_h(78.233, 1.7), _h(12.989, 3.1), _h(45.164, 5.3), _h(93.989, 7.9))),
     ('Particles.Burn', '=1.2 + 2.0 * %s' % _h(27.31, 2.2)),
     ('Particles.Eb', '=(1.0 - exp(-0.55 * Particles.T)) / 0.55')],
    [('Particles.Position', '=Particles.V0 * Particles.Eb + float3(0.0, 0.0, -980.0) * (Particles.T - Particles.Eb) / 0.55 + ' + BASE_Z),
     ('Particles.Keep', '=step(Particles.T, Particles.Burn)'),
     ('Particles.Cool', '=saturate(1.2 - Particles.T / Particles.Burn)')],
    [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, max(Particles.Position.z, Emitter.GZ))')],
]
FIRE_RAMP = ('lerp(lerp(float3(0.5, 0.06, 0.02), float3(1.0, 0.38, 0.08), saturate(Particles.Ht * 2.0)), float3(1.0, 0.82, 0.5), '
             'saturate(Particles.Ht * 2.0 - 1.0))')
SPECS['NS_Explosion_Big'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0), ('Ground', 0.0), ('Velocity', (0.0, 0.0, 0.0))], emitters=[
    flash('Flash', 0.15, 'float3(0.0, 0.0, 300.0) * Emitter.S', '1400.0 * Emitter.S * (0.7 + 0.6 * %s)' % NA,
          'float4(1.0, 0.78, 0.5, 1.0) * 5.0 * Emitter.I * (1.0 - %s)' % NA, EX_V, EX_C, loop=EX_LOOP, bounds=EX_B),
    flash_light('Light', 0.7, 'float3(0.0, 0.0, 400.0) * Emitter.S', 'float4(1.0, 0.55, 0.25, 1.0) * 300.0 * Emitter.I * pow(1.0 - %s, 2.0)' % NA,
                '7000.0 * Emitter.S', EX_V, EX_C, loop=EX_LOOP, bounds=EX_B),
    emitter('Fireball', r(0.9, 1.7),
            [[SDIR, SPIN0, ROT, SUB4],
             [('Particles.Position', '=Particles.Dir * %s * Emitter.S + %s' % (r(0, 250), BASE_Z)),
              ('Particles.Velocity', '=(Particles.Dir * %s + float3(0.0, 0.0, %s)) * Emitter.S + Emitter.Vel * 0.4' % (r(700, 1700), r(100, 400))),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(300, 520))]],
            [[drag_grav(3.0, 0.0, 350.0), spin_upd(40)], [INTEG],
             [('Particles.Position', '=float3(Particles.Position.x, Particles.Position.y, max(Particles.Position.z, Emitter.GZ))'),
              ('Particles.Ht', '=pow(1.0 - %s, 1.3)' % NA)],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.6 + 1.4 * pow(%s, 0.4))' % NA),
              ('Particles.Color', '=float4(%s * (8.0 * Particles.Ht + 0.4) * Emitter.I, %s)' % (FIRE_RAMP, fade(0.02, 0.4)))]],
            sprite('M_FX_Fire', sub=(2, 2), hint=3), burst=44, loop=EX_LOOP, emit_vars=EX_V, emit_calc=EX_C, bounds=EX_B),
    puffs('FireSmoke', 34, r(3.0, 5.0), 'Particles.Dir * %s * Emitter.S + %s' % (r(0, 300), BASE_Z),
          '(Particles.Dir * %s + float3(0.0, 0.0, %s)) * Emitter.S + Emitter.Vel * 0.3' % (r(400, 1100), r(150, 350)),
          '%s * Emitter.S' % r(450, 750), 1.2, 'float3(0.065, 0.06, 0.055) * %s' % r(0.8, 1.2),
          '0.75 * saturate((%s - 0.06) / 0.12)' % NA, EX_V, EX_C, drag=1.6, buoy=280.0, fade_io=(0.01, 0.45), loop=EX_LOOP, local=True,
          bounds=EX_B, dirx=SDIR, zclamp='max(Particles.Position.z, Emitter.GZ)'),
    puffs('Column', 0, r(4.5, 6.0), 'float3(%s, %s, %s) * Emitter.S + %s' % (s(250), s(250), r(100, 500), BASE_Z),
          'float3(%s, %s, %s) * Emitter.S' % (s(70), s(70), r(420, 700)), '%s * Emitter.S' % r(380, 620), 1.4,
          'lerp(float3(0.06, 0.057, 0.054), float3(0.16, 0.155, 0.15), rand(1.0))', '0.8 * saturate(Emitter.I + 0.3)', EX_V,
          EX_C + [('Emitter.CR', '=16.0 * saturate(1.0 - Emitter.Age / 6.0) * step(0.15, Emitter.Age)')], drag=0.25, fade_io=(0.08, 0.4),
          rate='=Emitter.CR', loop=EX_LOOP, local=True, bounds=EX_B),
    emitter('EmberHead', r(0.08, 0.16), EMBER_SPAWN + [[SPIN0, ROT, SUB4, ZERO_V, ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(70, 130))]],
            [[('Particles.SpriteSize', '=Particles.BaseSize * (1.0 - 0.5 * %s) * Particles.Keep' % NA),
              ('Particles.Color', '=float4(float3(1.0, 0.6, 0.2) * 10.0 * Emitter.I * Particles.Cool, 1.0 - %s)' % NA)]],
            sprite('M_FX_Fire', sub=(2, 2), hint=3), rate='=Emitter.ER', loop=EX_LOOP, emit_vars=EX_V,
            emit_calc=EX_C + [('Emitter.ER', '=450.0 * step(Emitter.Age, 3.4)')], bounds=EX_B),
    emitter('EmberSmoke', r(1.2, 2.2), EMBER_SPAWN + [[SPIN0, ROT, SUB4, ('Particles.Velocity', '=float3(%s, %s, %s)' % (s(40), s(40), r(40, 120))),
                                                        ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(110, 180))]],
            [[drag_grav(1.0), spin_upd(30)], [INTEG],
             [('Particles.SpriteSize', '=Particles.BaseSize * (0.6 + 2.6 * pow(%s, 0.5)) * Particles.Keep' % NA),
              ('Particles.Color', '=float4(0.09, 0.085, 0.08, 0.55 * %s * (0.4 + 0.6 * Particles.Cool))' % fade(0.05, 0.5))]],
            sprite('M_FX_Smoke', sub=(2, 2)), rate='=Emitter.ER', loop=EX_LOOP, emit_vars=EX_V,
            emit_calc=EX_C + [('Emitter.ER', '=300.0 * step(Emitter.Age, 3.4)')], bounds=EX_B),
    chunks('Debris', 20, ['SM_FX_Plate', 'SM_FX_Chunk_Shard'], r(4.0, 6.0),
           'Engine.Owner.Position + Particles.Axis * %s * Emitter.S + %s' % (r(0, 150), BASE_Z),
           'normalize(float3(%s, %s, %s)) * %s * Emitter.S + Emitter.Vel * 0.5' % (s(1), s(1), r(0.1, 1.0), r(1200, 3000)),
           '(0.12 + 0.5 * pow(rand(1.0), 2.0)) * Emitter.S', 'lerp(%s, %s, rand(1.0))' % (c4(0.04, 0.04, 0.045), c4(0.15, 0.15, 0.16)),
           EX_V, EX_C, ground='(Engine.Owner.Position.z + Emitter.GZ)', hot='0.7', loop=EX_LOOP, bounds=EX_B,
           mesh_index='int(floor(rand(1.999)))'),
    burst_sparks('Sparks', 120, '%s * Emitter.S' % r(1200, 3600), r(0.5, 1.4),
                 '=normalize(float3(%s, %s, %s + 0.35))' % (s(1), s(1), s(1)), emit_vars=EX_V, emit_calc=EX_C, width=(3.0, 7.0),
                 ground='(Engine.Owner.Position.z + Emitter.GZ)', loop=EX_LOOP, bounds=EX_B),
    flash('Shock', 0.35, 'float3(0.0, 0.0, 300.0) * Emitter.S', '(200.0 + 5000.0 * pow(%s, 0.5)) * Emitter.S' % NA,
          'float4(float3(1.0, 0.9, 0.8) * 0.8 * Emitter.I, pow(1.0 - %s, 2.0))' % NA, EX_V, EX_C, mat='M_FX_Ring', loop=EX_LOOP, bounds=EX_B),
    puffs('GroundRing', 40, r(1.8, 2.8), 'Particles.Dir * 300.0 * Emitter.S + float3(0.0, 0.0, %s)' % r(40, 140),
          'Particles.Dir * %s * Emitter.S + float3(0.0, 0.0, %s)' % (r(1800, 2800), r(30, 120)), '%s * Emitter.S' % r(300, 500), 1.3,
          'float3(%s, %s, %s) * %s' % (f(DUST[0]), f(DUST[1]), f(DUST[2]), r(0.85, 1.15)), '0.5 * Emitter.Gnd', EX_V, EX_C, drag=2.0,
          fade_io=(0.03, 0.6), loop=EX_LOOP, local=True, bounds=EX_B, zclamp='min(Particles.Position.z, 300.0 * Emitter.S)'),
])

# ================================================================================================ damage smoke (looping)
# An enemy below 30 % health. LOOPING; attach to the enemy's MeshPivot (the visible centroid). WORLD-space particles so the
# smoke trails behind a flying jet. User: Intensity (0..1, e.g. (0.3 - hp_frac) / 0.3; 0 = nothing), Scale.
# Dark smoke (more with speed: a continuous trail at 200 m/s), flame licks above Intensity 0.5.
DS_V = SV
DS_B = ((-50000, -50000, -50000), (50000, 50000, 50000))
SPECS['NS_DamageSmoke'] = dict(user=[('Intensity', 1.0), ('Scale', 1.0)], emitters=[
    puffs('Smoke', 0, r(1.4, 2.6), wpos('float3(%s, %s, %s)' % (s(120), s(120), s(60))) + TRAIL_BACK,
          'Engine.Owner.Velocity * 0.05 + float3(%s, %s, %s)' % (s(60), s(60), r(80, 200)), '%s * Emitter.S' % r(200, 320), 1.8,
          'float3(0.07, 0.065, 0.06) * %s' % r(0.8, 1.3), '0.65 * saturate(Emitter.I * 1.5)', DS_V, drag=0.8, buoy=40.0, fade_io=(0.08, 0.6),
          rate='=(6.0 + 34.0 * Emitter.I) * (1.0 + min(length(Engine.Owner.Velocity) / 2500.0, 4.0)) * step(0.01, Emitter.I)', loop=FOREVER,
          bounds=DS_B),
    emitter('Flame', r(0.10, 0.20),
            [[SPIN0, ROT, SUB4],
             [('Particles.Position', '=' + wpos('float3(%s, %s, %s)' % (s(80), s(80), s(40))) + TRAIL_BACK),
              ('Particles.Velocity', '=Engine.Owner.Velocity * 0.97 + float3(0.0, 0.0, %s)' % r(100, 250)),
              ('Particles.BaseSize', '=float2(1.0, 1.0) * %s * Emitter.S' % r(45, 100))]],
            [[INTEG, spin_upd(60)],
             [('Particles.SpriteSize', '=Particles.BaseSize * (1.0 - 0.3 * %s)' % NA),
              ('Particles.Color', '=float4(1.0, 0.5, 0.15, 1.0) * 4.0 * (1.0 - %s)' % NA)]],
            sprite('M_FX_Fire', sub=(2, 2), hint=3), rate='=120.0 * saturate(Emitter.I * 2.0 - 1.0)', loop=FOREVER, local=False, emit_vars=DS_V,
            bounds=DS_B),
])

# ================================================================================================ missile trail (looping, phase 2)
# LOOPING; attach to the missile's root, +X = forward (SM_Missile ~2.5 m: the motor at local x ~ -125 cm). User: Scale,
# Intensity. A flickering motor flame + plume streak + 9 m light (local) and a white-grey smoke trail in WORLD space
# (rate follows the speed, <= 250/s: a continuous trail at 450 m/s, ~2.5 s long).
MT_V = SV
MT_C = [('Emitter.Flk', '=0.8 + rand(0.4)')]
MT_B = ((-1000, -400, -400), (400, 400, 400))
SPECS['NS_MissileTrail'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0)], emitters=[
    emitter('Flame', '1000000.0', [[('Particles.Position', '=float3(-150.0, 0.0, 0.0) * Emitter.S'), ZERO_V]],
            [[('Particles.Flk', '=Emitter.Flk')],
             [('Particles.SpriteSize', '=float2(1.0, 1.0) * 90.0 * Emitter.S * Particles.Flk'),
              ('Particles.Color', '=float4(1.0, 0.65, 0.3, 1.0) * 3.5 * Emitter.I')]],
            sprite('M_FX_Glow', hint=2), burst=1, loop=FOREVER, emit_vars=MT_V, emit_calc=MT_C, bounds=MT_B),
    emitter('Plume', '1000000.0', [[('Particles.Position', '=float3(-260.0, 0.0, 0.0) * Emitter.S'), ZERO_V,
                                    ('Particles.SpriteAlignment', '=float3(1.0, 0.0, 0.0)')]],
            [[('Particles.Flk', '=Emitter.Flk')],
             [('Particles.SpriteAlignment', '=float3(1.0, 0.0, 0.0)'),
              ('Particles.SpriteSize', '=float2(60.0, 240.0 * Particles.Flk) * Emitter.S'),
              ('Particles.Color', '=float4(1.0, 0.55, 0.2, 1.0) * 5.0 * Emitter.I')]],
            sprite('M_FX_Bolt', align='CustomAlignment', hint=2), burst=1, loop=FOREVER, emit_vars=MT_V, emit_calc=MT_C, bounds=MT_B),
    emitter('Light', '1000000.0', [[('Particles.Position', '=float3(-200.0, 0.0, 0.0) * Emitter.S'), ZERO_V]],
            [[('Particles.Flk', '=Emitter.Flk')],
             [('Particles.Color', '=float4(1.0, 0.6, 0.3, 1.0) * 25.0 * Emitter.I * Particles.Flk'),
              ('Particles.LightRadius', '=900.0 * Emitter.S')]],
            light(), burst=1, loop=FOREVER, emit_vars=MT_V, emit_calc=MT_C, bounds=MT_B),
    puffs('Smoke', 0, r(1.6, 2.8), wpos('float3(%s, %s, %s) * Emitter.S' % (r(-195, -165), s(15), s(15))) + TRAIL_BACK,
          'float3(%s, %s, %s) + Engine.Owner.Velocity * 0.02' % (s(50), s(50), s(50)), '%s * Emitter.S' % r(150, 220), 2.5,
          'float3(0.78, 0.77, 0.75)', '0.5 * saturate(Emitter.I)', MT_V, drag=1.2, buoy=20.0, fade_io=(0.03, 0.6),
          rate='=clamp(length(Engine.Owner.Velocity) / 180.0, 20.0, 250.0) * saturate(Emitter.I)', loop=FOREVER, bounds=DS_B),
])

# ================================================================================================ overheat vent
# The arm blaster overheats (1.5 s): ONE-SHOT, spawn ATTACHED to socket Muzzle_R (+X = the barrel). User: Scale, Intensity.
# Steam jets out of both sides of the housing (WORLD space: it hangs in the air as the arm moves) for 1.5 s, easing off,
# and a red-orange heat glow on the barrel that cools over 1.6 s.
OV_V = SV
OV_B = ((-6000, -6000, -6000), (6000, 6000, 6000))
SPECS['NS_OverheatVent'] = dict(user=[('Scale', 1.0), ('Intensity', 1.0)], emitters=[
    puffs('Steam', 0, r(0.5, 1.1),
          wpos('float3(%s, Particles.Side * 25.0, %s) * Emitter.S' % (r(-120, -20), r(0, 20))) + TRAIL_BACK,
          wdir('float3(%s, Particles.Side * %s, %s)' % (s(80), r(300, 700), r(50, 250))) + ' * Emitter.S + float3(0.0, 0.0, 150.0)',
          '%s * Emitter.S' % r(25, 50), 4.0, 'float3(0.92, 0.93, 0.95)', '0.45 * saturate(Emitter.I)', OV_V,
          [('Emitter.VR', '=90.0 * saturate(1.2 - Emitter.Age / 1.5) * step(Emitter.Age, 1.5)')], drag=3.0, buoy=120.0, fade_io=(0.05, 0.6),
          rate='=Emitter.VR', loop=ONCE(2.8), bounds=OV_B, extra_spawn=[('Particles.Side', '=step(rand(1.0), 0.5) * 2.0 - 1.0')]),
    flash('Glow', 1.6, 'float3(-60.0, 0.0, 0.0) * Emitter.S', '110.0 * Emitter.S',
          'float4(1.0, 0.28, 0.06, 1.0) * 3.0 * Emitter.I * pow(1.0 - %s, 1.2)' % NA, OV_V, loop=ONCE(2.8), bounds=OV_B),
])

P44_SYSTEMS = ['NS_BlasterBolt', 'NS_BlasterMuzzle', 'NS_BlasterImpact', 'NS_Tracer_Jet', 'NS_JetMuzzle', 'NS_GunImpact', 'NS_PunchImpact',
               'NS_CrashImpact', 'NS_Explosion_Big', 'NS_DamageSmoke', 'NS_MissileTrail', 'NS_OverheatVent']
