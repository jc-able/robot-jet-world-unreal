# Robot Jet World effects (fx)

Niagara systems, their materials, meshes and textures for Robot Jet World, built headless from Python specs in the side
project `~/RobotJetWorld_fx/` (Blueprint-only, UE 5.9; plugins Niagara, NiagaraToolsets, ToolsetRegistry, PythonScriptPlugin,
EditorScriptingUtilities, GeometryScripting). Every asset lives under `/Game/RobotJet/FX/`. ue_content copies them into the
main project; nothing here writes the main project.

Scale: everything is in centimetres for an 8 m robot and an 8 m jet. Numbers come from the approved film
(`ultra_fx.py` / `ultra_fxplan.py`, see `docs/reference/char_export_test.md` and `docs/reference/world_sound.md`).
All emitters are CPU sims (small counts; the afterburner needs the light renderer; the bounce is done in the update script).

## Systems

| System | User parameters (default) | Space / attach | What it is |
|---|---|---|---|
| `NS_Afterburner` | `Level` 0..3 (1), `Throttle` 0..1 (1) | local; attach to socket `Burner_L` / `Burner_R` / `Burner_C`, **+X = exhaust** | mesh plume cone (0.9R -> 0.45R over 6.5R, starts 0.25R inside the nozzle), hot disc (0.5R, recessed 0.4R), point light (1, .58, .28) at 0.25 L. Le = Level x (0.7 + 0.3 Throttle); flicker U(0.86, 1.12) and length jitter U(0.93, 1.07) every frame; length x (0.35 + 0.65 min(Le,1) + 0.12 max(Le-1,0)) x (1 + 1.1 AB); radius x (1 + 0.15 max(Le-1,0)); shock diamonds every 0.9 m (yellow-white bands); end-on dimming 1 - 0.88 abs(cos)^1.5; colour ramp (m2) yellow-orange core (film light (1, .58, .28)) -> orange -> red-magenta -> blue-violet tip, tuned to keep its hue under the game's histogram auto exposure (Glow 1.6); off below Le 0.003. **P40 afterburner stage:** AB = saturate((Le - 1.1) / 1.4): 0 for normal flight (Level <= 1.1 is exactly the m2 look), 1 from Level 2.5. With AB the plume grows to ~2.6x (2.78 m -> ~7.2 m at Level 2.5-3), crisp lozenge shock diamonds every 0.9-1.2 m with darker gaps (5-7 over the first half), intensity Ie = min(Le,1) + 0.45 max(Le-1,0) (compressed so the hue survives), a heat halo at the nozzle exit (`Halo`, 1.9 -> 3.6 m) and a glow sheath along the plume (`Sheath`, custom-aligned +X) scale with AB, the light x (1 + 0.8 AB), radius x (1 + 0.6 AB). Built for R = 0.428 m (foot nozzles): scale the component by R / 0.428 for another nozzle (`Burner_C`: 0.664, `Burner_R`: 0.977). |
| `NS_VaporCone` (P40, P41) | `Intensity` (1), `Scale` (1 = the 8.26 m jet) | local, one-shot, ~0.62 s; **SPAWN ATTACHED** to the jet (actor root = visible centroid), **+X = flight direction**, +Z = up | the transonic vapor cone at the Mach 1 crossing, P41 look (the P40 one read as a big translucent striped ring in game): `Shell` = the SM_FX_VaporCone collar (profile r = 0.30 + 0.70 (1 - t)^1.15 of the rim: a cone hugging the body), rear rim x = -1.8 m r 3.4 m (inside the 3.85 m half span), front x = +2.0 m r ~1.0 m; M_FX_Vapor: DENSE (~0.9 opacity over its rear half, thinning to the front), SOFT rear edge, no flow streaks, only a slow cloud breakup and a mild edge-on lift, lit like a cloud (albedo x E_sun / pi x (0.55 ambient + 0.85 wrapped N.L + 0.5 forward scatter)); snaps on in 0.04 s, then slides back 3.4 m along the body (length +25 %, radius +8 %), its front peeling back, thinning from 0.26 s, gone at 0.62 s. `Cone` (220 lit puffs, 0.7-1.35 m, alpha 0.40, rear-biased on the collar) and `Trail` (80, a second wave at 0.10 s, further back) drift back with it for volume. No shock ring (removed in P41). || `NS_FootDust` | `Intensity` (1 street, 0.55 roof), `Color` (0.42, 0.385, 0.335; roof (0.42, 0.40, 0.37)), `Scale` (1 step, 1.6 push-off; i = Intensity x clamp(Scale^0.5, 0.5, 1.35)) | local, one-shot; spawn at the foot's ground hit, yaw = travel (+X), +Z = up | ground-hugging dust ring 2.2 + 1.0 i m wide, 1.2 + 0.5 i m high, kicked back 1.5 m/s, life 1.5 + 0.5 i s; 6 + 6 i chips (asphalt / concrete) thrown back, one bounce; sprites capped at 3.6 m |
| `NS_FootGrass` (m2) | `Intensity` (1), `Scale` (as FootDust) | as FootDust; for soft ground (PM_Soft) | a light pale puff (0.55, 0.53, 0.43), alpha 0.32, under 1.2 m high, ~1 s + 28 grass bits (4.5-8 x 13-26 cm, greens and straw) flicked back and up, fluttering down (drag 2.8, gravity 4.2 m/s^2), lying a moment, shrinking away |
| `NS_SnowPuff` | `Intensity` (1) | local, one-shot, as FootDust | white puff ring + 40 slow flakes |
| `NS_Splash` | `Scale` (1 = footstep, ~1.6 = landing) | local, one-shot; spawn ON the water surface (local z 0 = water) | spray crown, 60 drops (hidden once below the surface), flat foam ring |
| `NS_Wake` | `Strength` 0..1 (1) | world; keep the component at the water surface under the robot while it moves in water | flat foam patches + spray, trailing in world space |
| `NS_LandDust` | `Scale` = k (1; the game passes clamp(vz / 8 m/s, 0.5, 3)), `Color` (dust) | local, one-shot; ground hit, yaw = travel | m2: everything scales by the sub-linear Ke = clamp(k^0.3, 0.6, 1.35); ring of radius ~2Ke + 9..11 m, centres held below 2.6 m, sprites capped at 6.2 m, life 1.6-2.4 s; a ground-hugging plume (centres below 4.2 m, sprites capped at 6 m: the top stays near the robot's 8 m); 60 chips along travel, a 2-frame flash light (1, .52, .22) |
| `NS_Debris` | `Scale` = k (1) | local, one-shot; ground hit, yaw = travel | 40 chunky hulls (slab / block / shard meshes, 5-45 cm x sqrt(Ke), power law, asphalt or concrete) thrown along travel at (9 + 5Ke) m/s (Ke as LandDust; chunks dither out within 1.5-3.5 m of the camera), one bounce on local z 0, then slide, stop and shrink out at ~4 s |
| `NS_Sparks` | `Rate` sparks/s (300) | world; spawn or attach at the contact point, +X = travel | velocity-aligned sparks, blackbody 3400 K -> 1100 K, emission 60 heat^1.6 (cap 38), gravity, drag 0.02, one bounce (0.4) on the component's z, inherit 0.5 of the owner's horizontal velocity, never start downward. Landing: Rate ~1650 for 0.2 s (330k/s x 5 frames ~ 70 sparks); roll: Rate 220 near contacts |
| `NS_ScrapeSparks` | `Rate` (260) | world; attach to the sliding sole, +X = slide direction | skid sparks 5-16 m/s + a low dust trail (r ~4 m, 1.8 s) |
| `NS_JetWash` | `Strength` k = (1 - h / 32)^1.5 (1), `bWater` (false) | world; every frame move the component to the ground point under the jet (z = ground / water), yaw = jet heading; activate below 32 m AGL | dust box behind the ground point (length 6 + 8k m, half-width 3.5 + 4k m), litter cards; `bWater` swaps dust + litter for white spray |
| `NS_WindLines` | `Speed` m/s (0 = invisible) | local; attach to the jet, +X = flight direction | thin streaks streaming past; visible above 100 m/s, full at 160 m/s. Default OFF in game (setting) |
| `M_Crack` (decal material) | `Opacity` (1), `Color`, `CrackTex` | DecalComponent at the landing point, projecting down (pitch -90), size (120, 460k, 460k) cm | 6 jagged fissures + concentric breaks + crushed centre + scuff halo; fades with the decal's fade (DecalLifetimeOpacity) |

Ground convention: one-shot ground effects treat local z = 0 as the ground (bounces, foam); world-space ones use the
component's z (`Engine.Owner.Position.z`). Spawn them at the trace hit point.

## Files to copy into the main project's `Content/RobotJet/FX/`

Copy the whole folder `~/RobotJetWorld_fx/Content/RobotJet/FX/` (keep the sub-folders):

```
NS_Afterburner.uasset  NS_FootDust.uasset  NS_FootGrass.uasset  NS_SnowPuff.uasset  NS_Splash.uasset  NS_Wake.uasset  NS_LandDust.uasset
NS_Debris.uasset  NS_Sparks.uasset  NS_ScrapeSparks.uasset  NS_JetWash.uasset  NS_WindLines.uasset  NS_VaporCone.uasset
Materials/M_FX_Burner.uasset  Materials/M_FX_BurnerDisc.uasset  Materials/M_FX_Smoke.uasset  Materials/M_FX_Chip.uasset
Materials/M_FX_Spark.uasset  Materials/M_FX_Debris.uasset  Materials/M_FX_WindLine.uasset  Materials/M_Crack.uasset
Materials/M_FX_Glow.uasset  Materials/M_FX_Vapor.uasset
Meshes/SM_FX_PlumeCone.uasset  Meshes/SM_FX_Disc.uasset  Meshes/SM_FX_Chunk_Slab.uasset  Meshes/SM_FX_Chunk_Block.uasset
Meshes/SM_FX_Chunk_Shard.uasset  Meshes/SM_FX_VaporCone.uasset
Textures/T_FX_Puff.uasset  Textures/T_FX_Crack.uasset  Textures/T_FX_Chip.uasset
# P44
NS_BlasterBolt.uasset  NS_BlasterMuzzle.uasset  NS_BlasterImpact.uasset  NS_Tracer_Jet.uasset  NS_JetMuzzle.uasset  NS_GunImpact.uasset
NS_PunchImpact.uasset  NS_CrashImpact.uasset  NS_Explosion_Big.uasset  NS_DamageSmoke.uasset  NS_MissileTrail.uasset  NS_OverheatVent.uasset
Materials/M_FX_Bolt.uasset  Materials/M_FX_Fire.uasset  Materials/M_FX_Ring.uasset  Materials/M_FX_Glass.uasset  Materials/M_FX_Metal.uasset
Materials/M_ScorchDecal.uasset  Meshes/SM_FX_Plate.uasset  Textures/T_FX_Scorch.uasset
```

`M_Crack` is at `/Game/RobotJet/FX/Materials/M_Crack` (the GameConfig field `crack_decal`). The main project needs the
Niagara plugin enabled (the systems use only stock Niagara modules). Nothing references `/Game/FXPreview`.

## P44 combat / crash effects (SPEC_V3_P44 11.4)

Every P44 system has the user floats `Scale` (1) and `Intensity` (1); extras below. All CPU sims, pooled like the others
(`ENCPoolMethod::AutoRelease` for one-shots), pre-warmed by `URJFxComponent` with the rest (the 500 m-below, 1/100-scale
pre-warm works for all of them; the looping ones are deactivated after it). Suggested `DA_GameConfig` FX slots (cpp_combat adds,
ue_content fills) and the by-path fallback `/Game/RobotJet/FX/<System>` as with `NS_VaporCone`:
`blaster_bolt`, `blaster_muzzle`, `blaster_impact`, `scorch_decal` (material), `tracer_jet`, `jet_muzzle`, `gun_impact`,
`punch_impact`, `crash_impact`, `explosion_big`, `damage_smoke`, `missile_trail`, `overheat_vent`.

Conventions:
- **Directional one-shots** (bolt, tracer, muzzles, punch): LOCAL; spawn at the point with **+X = the direction**.
- **Surface impacts** (blaster, guns, crash): WORLD-space particles; spawn at the hit point with **+X = the surface normal**
  (`UKismetMathLibrary::MakeRotFromX(Hit.ImpactNormal)`), the surface is the local plane x = 0. When the normal points up
  (z > 0.7) sparks / chips bounce once on the hit plane; on walls they fall freely.
- `Surface` (impacts): **0 hard** (`RJSurface::HARD`, also SNOW), **1 soft** (`SOFT`), **2 water** (`WATER`, or an `RJ_Water` hit).
- **Explosion**: LOCAL; spawn with **zero rotation** (world axes, +Z up), not attached.
- **Trails** (damage smoke, missile, jet-muzzle haze): WORLD-space particles from a component ATTACHED to the mover; spawns are
  spread back along the owner's motion over the frame, so a 450 m/s missile leaves a continuous trail.

| System | User parameters (default) | Spawn | What it is |
|---|---|---|---|
| `NS_BlasterBolt` | `Color` (0.22, 0.80, 1.0) player cyan / enemy red (1.0, 0.12, 0.06), `Distance` cm (150000), `Speed` cm/s (60000) | one-shot at `Muzzle_R`, +X = muzzle -> hit point (not attached) | COSMETIC tracer (the hit is hitscan): a 9 m x 0.7 m streak (`M_FX_Bolt`: white-hot core, coloured halo) + a 3 m glow riding on it at `Speed`; leaves the muzzle at full length, shortens to the remaining distance, gone at `Distance` (life = Distance / Speed, <= 3 s) |
| `NS_BlasterMuzzle` | `Color` (cyan) | one-shot, ATTACHED to `Muzzle_R`, +X = shot direction | 1.5 m flash (0.07 s), 4 flash petals, 12 energy sparks, a 6 m light (0.07 s), 3 faint wisps. One per shot (6/s) |
| `NS_BlasterImpact` | `Color` (cyan), `Surface` 0/1/2 (0) | one-shot at the hit, +X = normal | every surface: energy flash 2.8 m + 6.5 m light (0.1 s); hard: 26 sparks (energy tint cooling to orange) + an ember glow (0.9 s) + 5 smoke wisps; soft: 8 earth puffs + 10 clods; water: 12 spray puffs + 20 drops. Hard also gets the `M_ScorchDecal` decal (below) |
| `M_ScorchDecal` (decal material) | `Opacity` (1), `Color` (soot), `Glow` (0: a hot core if a MID raises it), `ScorchTex` | `UGameplayStatics::SpawnDecalAtLocation(World, M_ScorchDecal, FVector(40, 130, 130) x Scale, Hit.ImpactPoint, (-Hit.ImpactNormal).Rotation(), 12 s)` + `SetFadeOut(8, 4)`; HARD surfaces only; cap ~24 live decals | soot disc with radial burn streaks (T_FX_Scorch), fades with the decal |
| `NS_Tracer_Jet` | `Color` (1.0, 0.50, 0.16), `Distance` (150000), `Speed` (120000) | one-shot at `Gun_L`/`Gun_R`, +X = fire direction, every 3rd round; pass `Speed` = 120000 + dot(JetVelocity, Dir) | as the bolt: a 15 m x 0.34 m orange streak + 1.7 m glow |
| `NS_JetMuzzle` | `Fire` 0..1 (0) | LOOPING, ATTACHED to `Gun_L` / `Gun_R` (or `Gun_Nose`), +X = barrel; keep it active in jet form, set `Fire` 1 while the guns fire, 0 to stop | flashes 30/s + petals 40/s (reads as continuous 20 rounds/s), flickering 7 m light, light gun haze trailing in world space |
| `NS_GunImpact` | `Surface` 0/1/2 (0) | one-shot at the hit, +X = normal; one per round or per 2-3 rounds (40 rounds/s for two guns) | small and cheap (<= 33 particles): flash 0.8 m + 2.5 m light (0.045 s); hard: 10 sparks + concrete dust + 6 chips; soft: dirt spurt + 8 clods; water: a thin spout + 14 drops |
| `NS_PunchImpact` | `Scale` 1 (hit 3 = 1.6) | one-shot at the fist (HAND bone) hit point, +X = punch direction | 2.6 m flash, a shock ring in the plane across the punch (1.2 -> 6.4 m over 0.2 s, `M_FX_Ring`), 36 sparks thrown forward, 12 metal flakes, paint-dust puff, 8 m light |
| `NS_CrashImpact` | `Glass` 0/1 (0; 1 = glass facade) | one-shot at the contact, +X = wall normal (out of the wall); Impact phase of SPEC 9.3 | 7 m flash + 30 m light (0.18 s), 200 sparks + 0.6 s of grinding sparks, 22 torn metal plates (`SM_FX_Plate`, 30 % glowing hot), 26 concrete chunks, a 28-puff concrete dust burst along the wall (2-3.5 s); `Glass` 1: 70 glinting shards falling |
| `NS_Explosion_Big` | `Ground` 0/1 (0), `Velocity` cm/s world (0,0,0) | one-shot at the body centre, ZERO rotation, not attached; enemy at 0 HP / player death | 14 m flash, 70 m light (0.7 s), 44-puff fireball (`M_FX_Fire`, white-yellow -> orange -> dark red, 0.9-1.7 s), black fire smoke (3-5 s), a 6 s smoke COLUMN to ~25-30 m (gone by ~12 s), 8 burning debris pieces arcing out with fire + smoke trails (1.2-3.2 s), 20 tumbling hot metal pieces, 120 sparks, heat ring; `Ground` 1: the fireball sits on the ground, debris bounces on it, a dust ring rolls out. `Velocity` = the body's velocity (fireball, smoke, debris inherit part of it) |
| `NS_DamageSmoke` | `Intensity` 0..1 (1) = (0.3 - hp) / 0.3 | LOOPING, ATTACHED to the enemy's `MeshPivot`; activate below 30 % HP | dark smoke trail (rate grows with speed: continuous at 200 m/s), flame licks above Intensity 0.5 |
| `NS_MissileTrail` (phase 2) | - | LOOPING, ATTACHED to the missile root, +X = forward (motor at x ~ -1.25 m) | motor flame + plume streak + 9 m light, white-grey smoke trail (<= 160 puffs/s, ~2.5 s) |
| `NS_OverheatVent` | - | one-shot, ATTACHED to `Muzzle_R`, at the overheat (1.5 s) | steam jets out of both sides for 1.5 s (world space), red-orange barrel glow cooling over 1.6 s |

Costs (CPU particles at peak): bolt 4, muzzle ~25, blaster impact <= 60, gun impact <= 35, punch ~65, crash ~380 (+70 with
glass), explosion ~650 (the burning-debris trails are most of it), damage smoke ~120 at 200 m/s, missile ~400 each, vent ~150.
Lights: muzzle / impacts 0.05-0.1 s, explosion 0.7 s, jet muzzle and missile while active.

Materials (no rebuild needed to tune): `M_FX_Bolt.Glow` (1), `M_FX_Fire.Glow` (1) / `SoftDepth` (100) / `CamFadeNear|Far` (300 / 700),
`M_FX_Ring.Glow` (1) / `Width` (0.07), `M_FX_Glass.Glint` (2), `M_FX_Metal.Hot` (8) / `Metallic` (0.75) / `Roughness` (0.42),
`M_ScorchDecal.Opacity` / `Color` / `Glow`.

## Driving them from C++ (cpp_gameplay)

- User parameters are set by name without the `User.` prefix: `SetVariableFloat("Level", x)`, `SetVariableBool("bWater", b)`.
- Spawn the one-shot ground effects with `UNiagaraFunctionLibrary::SpawnSystemAtLocation(World, System, HitPoint,
  FRotator(0, TravelYaw, 0))` (auto-destroy on): `NS_FootDust` (hard) / `NS_FootGrass` (soft, PM_Soft) /
  `NS_SnowPuff` / `NS_Splash` per footstep by surface,
  `NS_LandDust` + `NS_Debris` + `NS_Sparks` (Rate ~1650, deactivate after 0.2 s) + an `M_Crack` decal per landing,
  `NS_Sparks` (Rate 220) around roll contacts, `NS_ScrapeSparks` attached to a sliding sole.
- Afterburner: three `UNiagaraComponent`s attached to `Burner_L`, `Burner_R`, `Burner_C`, relative scale 1 / 0.977 / 0.664
  (nozzle R / 0.428 m). Ignition = Level 2.6 rising over 2 frames, settling to 1.0 by +7 frames; off = Level to 0 over
  4 frames (the plume, disc and light vanish below 0.003). Throttle 0..1 trims intensity and length (boost = 1).
- Afterburner stage (P40): normal flight keeps Level <= 1 (unchanged look); the afterburner sets Level 2.5 (up to 3) with Throttle 1. The ignition flash (Level 2.6 for ~0.35 s) now shows the long plume briefly. Fixed bounds cover x -0.8 .. 11.5 m (scaled with the component).
- `NS_VaporCone` (P40): at the upward Mach 1 crossing, `UNiagaraFunctionLibrary::SpawnSystemAttached(VaporCone, JetRootOrMesh, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, true)` so it moves with the jet (local space; a world-placed spawn would be left 200 m behind in 0.6 s). +X must be the flight direction (actor forward); Scale 1 for the 8.26 m jet; Intensity 1 (0.6 for a subtler one). One-shot, auto-destroys after ~0.8 s. Cost: ~300 CPU sprites + 2 mesh particles, 0.8 s.
- `NS_JetWash`: one looping component; each frame trace down from the jet, place it at the hit (yaw = jet heading), set
  `Strength` = (1 - h / 32)^1.5 and `bWater` from the hit's collision profile (`RJ_Water`); deactivate above 32 m.
- `NS_Wake`: looping, keep it at the water surface under the robot while it moves through water.
- `NS_WindLines`: attach to the jet, `Speed` = speed in m/s every frame; only when the setting is on.
- `M_Crack`: `UGameplayStatics::SpawnDecalAtLocation(World, M_Crack, FVector(120, 460 k, 460 k), Hit, FRotator(-90, Yaw, 0),
  LifeSpan)` then `SetFadeOut(...)`; `Opacity` / `Color` are material parameters (a MID can tint it for snow or sand).
- Brightness knobs (material parameters, no rebuild needed): `M_FX_Burner.Glow` (1.6), `M_FX_Glow.Glow` (1, afterburner halo/sheath), `M_FX_Vapor.Density` (1) / `Bright` (1) / `SunLux` (9), `M_FX_BurnerDisc.Glow` (3),
  `M_FX_Spark.Glow` (1), `M_FX_Smoke.SoftDepth` (80 cm). Dust (m2): `M_FX_Smoke.AmbientFloor` (0.85) and `ForwardScatter` (1.0)
  add an emissive floor BaseColor x E_sun / pi x (AmbientFloor (1 - 0.8 N.L) + ForwardScatter (view toward the sun)^4), with
  E_sun = max(SkyAtmosphereLightIlluminance, `SunLux` (9) x warm (1, .92, .80)), so backlit or shadowed dust stays tan-grey
  (backlit preview: dust (83, 71, 53) sRGB over ground (62, 53, 38); it was dark brown before); `CamFadeNear` / `CamFadeFar` (300 / 700 cm) fade
  every puff near the camera (dust, snow, spray, wash). `M_FX_Debris.CamFadeNear` / `CamFadeFar` (150 / 350 cm, dithered).
  If the game's sun changes from 10 lux, set `SunLux` to ~0.9 x its intensity.
- Cost: all CPU emitters, small counts (largest: landing ~160 particles, jet wash ~370 at Strength 1, sparks ~150 at
  Rate 300). No GPU sims, no collision queries (bounces are on the spawn plane).

## Previews (`Tools/fx/preview/`, 1280 px sheets)

Since m2 the previews use the GAME's exposure (histogram auto exposure, bias +0.45, converged on every shot; `FX_EXPO=manual`
for the old fixed one) and every dust system has frontlit and BACKLIT views (camera looking toward the sun).
`NS_Afterburner.png` (P40: Level 1 close and wide, Level 2.5 and 3 wide, Level 2.5 behind-side and near end-on), `NS_VaporCone.png` (P41: side at 0.08 / 0.25 / 0.45 / 0.62 s, the drone camera behind-above, front 3/4; around a jet proxy 8.26 m x 7.71 m), `NS_FootDust.png`, `NS_FootGrass.png`, `NS_SnowPuff.png`,
`NS_Splash.png`, `NS_Wake.png` (moving owner), `NS_LandDust.png` (Scale 3), `NS_LandDust_Cam.png` (the follow camera 7.5 m
behind the landing, inside the cloud, LandDust + Debris at Scale 3), `NS_Debris.png` (Scale 3), `NS_Sparks.png`,
`NS_ScrapeSparks.png` (moving owner), `NS_JetWash.png` (Strength 1 at 1.0 / 2.5 s, Strength 0.35, bWater), `NS_WindLines.png`
(160 / 230 m/s), `M_Crack.png`. P44: `NS_BlasterBolt.png` / `NS_Tracer_Jet.png` (real speed one and two frames after the shot,
then slowed 10x), `NS_BlasterMuzzle.png`, `NS_JetMuzzle.png` (Fire 1 / 0), `NS_BlasterImpact.png` (wall) + `NS_BlasterImpact_Ground.png`
(hard / soft / water), `NS_GunImpact.png` + `NS_GunImpact_Ground.png`, `NS_PunchImpact.png`, `NS_CrashImpact.png` (Glass 0 / 1),
`NS_Explosion_Big.png` (ground, 0.1-9 s) + `NS_Explosion_Big_Air.png` (80 m/s), `NS_DamageSmoke.png` (20 m/s) +
`NS_DamageSmoke_Fast.png` (200 m/s), `NS_MissileTrail.png` (450 m/s), `NS_OverheatVent.png`, `M_ScorchDecal.png`.
Known limits seen there: at 200-450 m/s the trails (damage smoke, missile) are a little lumpy in the 30 fps previews (the
game's 60 fps halves the per-frame gap); the explosion's fireball core is near white for its first ~0.4 s by design. Scene: 1 m / 5 m grid floor, an 8 m reference pillar, a nozzle can for the afterburner.

## Build (re-runnable)

```
/opt/homebrew/bin/python3 Tools/fx/gen_textures.py                    # textures/*.png (numpy + PIL, deterministic)
FX_STAGE=assets Tools/fx/run_fx.sh assets Tools/fx/build_fx.py        # textures, meshes (GeometryScript), materials
Tools/fx/build_systems.sh sys [NS_Name ...]                           # Niagara systems from fx_systems.py SPECS
Tools/fx/run_fx_editor.sh preview Tools/fx/preview_fx.py              # captures -> ~/RobotJetWorld_fx/Saved/FXPreview
/opt/homebrew/bin/python3 Tools/fx/compose_previews.py                # sheets -> Tools/fx/preview/
```

All engine runs are background, under the shared project lock (`Tools/ue/ue_lock.py`, since P44: they wait while another
role compiles or runs Unreal; the preview's 9-minute watchdog starts once the lock is held), memgate-gated (`--need 12`), with logs and a `.status` file in
`~/RobotJetWorld_fx/Saved/FXLogs/<tag>.*`. Reports: `<tag>.json` (build) and `Saved/FXPreview/preview_report.json`.

- `fxlib.py`: synchronous wrappers around `unreal.ToolsetRegistry.execute_tool('NiagaraToolsets.NiagaraToolset_System', ...)`
  (UE 5.9 wraps every result in `{"returnValue": ...}`).
- `fx_systems.py`: the systems as data (one line per attribute, HLSL expressions on the engine's Minimal emitter) + the
  builder. `fx_assets.py`: textures, meshes, materials (updated in place on a re-run).

## Traps met (UE 5.9)

- Deleting and recreating a Niagara system in one session crashes on save (`UEdGraphPin::SerializePinArray`), even after
  `collect_garbage()`. `build_systems.sh` deletes the `.uasset` files before the engine starts.
- **The emitter edited last before the final save keeps a stale compiled spawn script**: its particles spawn with
  uninitialised attributes (garbage positions / sizes / colours: a big blob at the origin), although the compile reports no
  error. Found with `fx.DumpParticleData 1`. Every system therefore ends with an empty `Sync` emitter (no spawn, no
  renderer, completes after 0.05 s) that takes the last edit. Do not remove it.
- A `SpawnBurst_Instantaneous` with a count of exactly 1 stops the whole system from activating. Single-particle emitters
  (afterburner plume / disc / light, landing flash) burst 2 identical particles at half intensity each (additive meshes and
  lights sum back); their random terms (flicker, length jitter) are emitter-level values so both stay identical. Hiding
  all but `UniqueID` 0 failed: a new instance's IDs do not always start at 0 (every other afterburner came out invisible).
- Renderer bindings of the attributes written by SetParameters modules stay stale (`bBindingExistsOnSource: false`) until
  one more module edit is compiled: the builder touches every emitter's lifetime and saves again (2 rounds) and reports
  any written binding still stale.
- Commandlets have no FX system (`UWorld::CreateFXSystem` skips `IsRunningCommandlet`), so Niagara never activates under
  `-run=pythonscript`, and an editor world does not tick Niagara either. Previews run the side project's editor loop
  headless (`UnrealEditor-Cmd -ExecutePythonScript`, `-RenderOffscreen`, `-UseFixedTimeStep -FPS=30`, never `-nullrhi`),
  start Simulate-In-Editor, spawn each system exactly as the game will (`NiagaraFunctionLibrary.spawn_system_at_location`),
  let the world tick it for t seconds and capture with a SceneCapture2D. `EditorPythonScripting.set_keep_python_script_alive(True)`
  keeps the editor up while a Slate post-tick callback steps the script. The Simulate world duplicates the render target:
  give its capture a new one.
- `ParticleColor`'s default output is RGB (float3); `'RGB'` is not an output name (it silently connected the G channel),
  and a Custom node needs the alpha from the `A` output.
- Material shader compiles are synchronous in the side project (`[DevOptions.Shaders] bAllowAsynchronousShaderCompiling=False`)
  so captures never show the default material.
- Preview harness only: the session's first exported capture in the Simulate world never shows the Niagara proxies (the
  same shot later renders; occlusion queries off, warm-ups and mobility changes did not cure it). `preview_fx.py` spends
  it on a `zz_Warm` config that `compose_previews.py` skips. A scene capture also keeps stale occlusion, so previews run
  with `r.AllowOcclusionQueries 0`.
- Lit translucent dust uses `TLM_SURFACE_PER_PIXEL_LIGHTING` (Surface ForwardShading); the volumetric modes rendered it
  almost black in daylight.
- (m2) The sky-atmosphere light illuminance node apparently returns very little for the lit translucent dust (inferred:
  a floor using it whenever it was non-zero left backlit dust dark; max()ed with `SunLux` it works). `MaterialExpressionDitherTemporalAA` is not exposed to
  Python: the debris dissolve is interleaved gradient noise on `ScreenPosition.PixelPosition` in a Custom node.
- (m2) A scene capture only auto-exposes with `always_persist_rendering_state` and repeated captures over several ticks
  (one per frame while the shot waits): `preview_fx.py` does that.
