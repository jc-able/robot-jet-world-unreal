# lambo_look: the Lamborghini robot and car against JC's sheets (Lambo finish round, wave 1, role "look") - Mon 2026-11-30

**Verdict: PARTIAL PASS.** In the game (street at midday, roof backlit) the robot and the car match JC's sheets (hue, sat, value,
spread); in the studio grey box the robot passes every SPEC_LAMBO 5.4 number, the car side 3 of 4, the car front 1 of 4 (the
sheet's front view is lit brighter than its side view; see below). StageFade (lead's addition) is in and proven. Lamps, tail
lamps, graphite, spin-blur rims done. Wheel wobble measured (visible from front / behind, not from the side): fix proposed.

Commit: `5918f4a` (look_car.py, the car master + textures, the 7 MIs, M_WheelBlur, the test levels, this file).
Final sheet: `~/MiamiBlueTransformer/12_game/look/final/look_sheet.png` (JC's sheet | grey box | street | backlit, numbers per
cell; `look_numbers.json`), extras `final/look_extras.png` (mid-stage graphite, the four StageFade levels in the game, wheel spin).
Owner files: `Tools/ue/content/look_car.py`, `/Game/RobotJet/Car/Materials/**`, `/Game/RobotJet/Car/Look/**` (test levels), the 7
car MIs (re-parented + values), `M_WheelBlur` (default colour only), `~/MiamiBlueTransformer/12_game/look/**`. No C++. The jet's
content is untouched: `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` empty; the jet's
M_RobotMaster is only duplicated (its signature, expression count, parameters and the 12 jet MIs' parents verified unchanged).

## What changed
1. **Car master** `/Game/RobotJet/Car/Materials/M_CarRobotMaster` = a duplicate of the jet's M_RobotMaster (rebuilt by the script
   whenever the jet master's signature changes), plus:
   - `StageFade` (scalar, default 1): -> remap -> DitherTemporalAA -> Opacity Mask, blend Masked, clip 0.5. The remap
     (`F <= 0 ? 0 : F >= 1 ? 1 : 0.16 + 0.84 F`) makes the drawn share linear: measured per frame 0.09 / 0.20 / 0.29 / 0.40 /
     0.50 / 0.60 / 0.70 / 0.80 / 0.90 at StageFade 0.1 .. 0.9 (raw DitherTemporalAA: 0 below 0.15, 0.40 at 0.5).
   - lamp emission `LampMaskTex.R x LampColor x LampOn` added to the jet's emissive (defaults: black mask, black colour, 1).
   - everything else identical (the enemy tint parameters PaintTint / TintAmount / AccentTint / EyeGlow stay).
2. **The 7 car MIs** (MI_Car43 / 41 / 34 / 32, MI_Graphite41 / 34, MI_CarLamp) re-parented to it. Paint / glass / rim / tyre /
   graphite keep the export's 5.3 class values and the import's own masks (in the street they already match the sheets; see the
   numbers), so no duplicate mask textures are stored.
3. **Lamps:** MI_CarLamp (the robot's Y chest lamps on SK_CarRobot43, the car's Y headlamps on SK_Car32) glows through
   LampColor (6, 6, 5.6), EyeGlow black (so an enemy MID's EyeGlow cannot recolour them). **Tail lamps (new):** they are RED on
   the texture (the export's white rule found none); `T_CarLook32_lamp` = texels of faces in the rear 12 % of the car in
   A_CarPose whose basecolor is red (4,985 texels at 4096, the two Aventador Y tail lamps); MI_Car32 LampColor (4, 0.12, 0.06).
   Per form without C++: each stage mesh carries its own lamps (robot form = chest lamps, car form = headlamps + tail lamps,
   mid stages none). Seen lit in the renders: chest lamps (robot box, street), headlamps (car front, street), tail lamps (chase).
4. **Graphite** (mid stages' M_Graphite_Mech_41 / 34): v0 drew a flat sRGB (128, 131, 135), 2.8x lighter than the stages' own
   graphite texels (median (45, 46, 47), V p10 / 50 / 90 0.133 / 0.188 / 0.31 on every stage). Now a detail texture per stage
   (`T_CarLook41/34_graphite_basecolor`: the stage basecolor's luminance rank mapped onto that distribution, tinted like it).
5. **Spin-blur rim** (`/Game/RobotJet/Car/Proxy/Materials/M_WheelBlur`, the path the C++ fixes): default Color 0.095 (the proxy's
   grey tyre + white mark: a light grey disc) -> (0.025, 0.025, 0.027) for the black rims and tyres. Rendered at 5 and 20 m/s
   (car_wheel_speeds, every frame): dark wheel discs like the sheet's black wheels (`final/blur_rims_5_20ms.png`). Note: a render
   with sparse `-rjshotevery` raises the blur rims at walking speed by design (the shown-rim cap is divided by the frames per
   capture), so look renders of the moving car capture every frame.
6. **Test levels** `/Game/RobotJet/Car/Look/L_CarLook`, `L_RobotLook` (the sheets' framing), `L_MidLook`, `L_FadeLook` (+ MI_Look*,
   M_LookSky, M_LookSoftbox): grey-box studio for hidden game renders (`-rjmap=... -rjspawn=LookStart`, an auto-activated
   CameraActor). Test-only (nothing references them; the package step may exclude `/Game/RobotJet/Car/Look`).

## Numbers (targets = JC's sheets, SPEC_LAMBO 5.2 mask: sat > 0.45, hue 162-209, value > 0.25)
| View | Sheet hue / sat / V p10-50-90 | Grey box (game render, studio) | 5.4 grey box | Street midday | Backlit |
|---|---|---|---|---|---|
| car front | 186.7 / 0.985 / .51-.85-.89 | 186.3 / 0.73 / .31-.74-.83 | hue ok; sat, V, spread FAIL | 182.9 / 0.86 / .47-.83-.90 | - |
| car side | 188.1 / 0.986 / .51-.69-.91 | 186.7 / 0.94 / .38-.71-.89 | hue, sat, V ok; spread 30 % FAIL | 185.1 / 1.00 / .35-.73-.85 | rear, sun ahead: 183.4 / 0.68 / V .82 = 1.15 x box |
| robot front | 186.8 / 0.98 / .43-.69-.83 | 187.1 / 0.99 / .36-.65-.83 | ALL ok | 185.3 / 0.995 / .34-.69-.89 | roof: 192.4 / 1.0 / V .565 = 0.87 x box (>= 0.70 ok) |
| robot side | 186.8 / 0.975 / .39-.68-.84 | 187.3 / 0.93 / .30-.65-.84 | ALL ok | roof, sunlit: 193.5 / 1.0 / .30-.54-.74 | - |
- Rims median V (grey box): 0.051 / 0.098 / 0.055 (< 0.15 ok); car front 0.188 (the rims seen edge-on). Glass darker than
  paint: 0.102 vs 0.75 (car side), 0.102 vs 0.60 (robot side) ok; car front 0.737 (the windshield reflects the studio's softbox).
- No sepia: the paint hue stays 183-193 deg in every world shot (white balance untouched, the jet's 5600 K).
- Grey box = studio (key 2 pi lux from the camera side 45 deg up, camera-axis fill 1.5 lux, an overhead softbox behind the
  subjects, dim grey sky dome 0.15, dark floor 0.12, light wall 0.45 calibrated to the sheet's background: wall V 0.84 / 0.87 vs
  the sheet's 0.83). Measured on the way: a uniform bright "light tent" (sky 1.0, light floor) washes the glossy paint out to sat
  0.52-0.53 (the clear coat reflects the white surroundings), a dark studio brings it to 0.94-0.99 (r0_cal -> r2). The car front
  fails because the sheet's front view is lit brighter than its side (paint V 0.855 vs 0.69): one light set cannot match both.
- Rounds: `12_game/look/r0_cal` (light tent), `r1` (studio, softbox overhead), `r2` (final lighting), `r3` (mid / fade levels),
  `r4` (roof side), each with `look_sheet.png` + `look_numbers.json`.

## StageFade proof (lead's request)
- At StageFade 1: commandlet captures (deterministic, no AA, capture noise 0): the masked car master differs from the jet master
  only at silhouette and shadow edges, mean 0.08-0.16 grey levels over the subject (500-2,900 px > 8 levels: the masked
  depth / shadow path rasterises skinned edges a touch differently; `12_game/look/fadeproof_v3/fadeproof_numbers.json`). **In the
  game** (hidden runs, robot standing on the street, same frames): before vs after = mean 0.64-0.87 levels in the robot's box,
  the game's own run-to-run noise 0.69-0.83 (two before-runs): identical within noise.
- At StageFade 0.5 in the game (TSR, still camera, `L_FadeLook`): a clean see-through ghost, not black; frame-to-frame change
  1.7 levels (solid car 0.36). Perceived opacity (colour against the wall): 0.17 / 0.35 / 0.61 at 0.25 / 0.5 / 0.75 (the drawn
  share is linear; the blend happens in linear light, so against a bright wall the display value reads lower).

## For transforms (C++, wave 2)
- **Parameter `StageFade`** (scalar, 1 = solid, 0 = gone, drawn share ~= the value) on `/Game/RobotJet/Car/Materials/M_CarRobotMaster`;
  every material slot of every car stage mesh carries it: MI_Car43 (+ MI_CarLamp) on SK_CarRobot43, MI_Car41 + MI_Graphite41 on
  SK_CarStage41, MI_Car34 + MI_Graphite34 on SK_CarStage34, MI_Car32 + MI_CarLamp on SK_Car32. Per stage mesh: one MID per slot
  (`CreateDynamicMaterialInstance(i)`), `SetScalarParameterValue("StageFade", a)` with `a` = the sidecar's `stage_fade.ramps`
  (piecewise linear `[t0, a0, t1, a1]`, 1 inside the stage's interval outside its ramps; the hand-over keeps one stage solid on
  every key, so the same dither pattern never shows the background). The MIDs can stay on at 1 (identical within noise).
- **`LampOn`** (scalar, 1 on / 0 off) on the same master: lamps are already right per form without C++; use it only if a parked
  or wrecked car should go dark (MI_CarLamp and MI_Car32's slots).
- **Enemy tint caveat:** the master keeps the jet's enemy tint (PaintTint / TintAmount / AccentTint / EyeGlow), but its paint test
  is `MaskTex.G < 0.5` (the jet's paint); the car paint is metallic 0.7, so an `ARJEnemy::ApplyEnemyLook`-style tint would NOT
  recolour a car enemy. Ask look for a car paint test if car enemies need their own colour.
- M_WheelBlur: only its default Color changed; the C++ still sets `Blur`.

## Wheel wobble (lambo_export_v0 item 4)
Measured offline on the export data (`12_game/look/tools/wheel_wobble.py`, `wobble_blender.py`; renders `12_game/look/wobble/`):
each wheel spun 12 x 30 deg about its RUNTIME axle (wheels.json) through the runtime hub. Side view: all four spin true (no
visible hop). Seen along the car (front / behind) the tyres rock: FWHEEL_L 4.7 deg / 2.9 cm at the bottom, FWHEEL_R 5.2 / 3.4,
RWHEEL_L 8.6 / 4.7, RWHEEL_R 10.8 / 7.5 (peak to peak), partly the torn inner sidewalls of the Tripo tyres rotating into view; the
tread-PCA axle is no better (the Tripo tyres are not surfaces of revolution). In the chase view the rear tyres sit mostly behind
the bumper and the blur rim covers them at speed, so the wobble shows mainly at low speed from the front or the side-rear.
**Proposed fix (export owner):** replace each wheel's Tripo tyre with a revolved tyre (lathe the tyre's mean cross-section about
the runtime part_axle through part_hub_cm, black tyre material, 64 segments), keep the Tripo rim spokes; then the spin is true
by construction. A cheaper half-fix (axle refit) does not help: the tyre geometry itself is not round.

## Other findings (not mine to fix)
- The car has NO side-window glass (the side windows are open holes in the Tripo mesh: the background / street shows through);
  the sheet shows dark glass. A glass panel per side window in the master or exporter would fix it.
- Disk: 28 GB free at the end (rule: 35); my frames and test renders are deleted (12_game/look is 61 MB).

## Re-run (after any car import)
    cd ~/RobotJetWorld
    # 1. only when the fold / UVs changed: the car stage's faces at the A_CarPose hold (Blender 5.2, ~20 s)
    RJ_CAR_TAG=r8B Tools/memgate_opt.sh run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender \
      -b --factory-startup --python-exit-code 1 SourceArt/car/export/r8B/_input/car_master_p10.blend --python Tools/ue/content/look_car.py
    # 2. textures -> SourceArt/car/look/r8B/ (python3, ~15 s)
    RJ_CAR_TAG=r8B /opt/homebrew/bin/python3 Tools/ue/content/look_car.py
    # 3. Unreal: tex, master, mis, wheelblur, verify (~20 s) -> Tools/ue/content/_out/look_car.json
    Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/look_car.py look_car
    # optional: RJ_LOOK_STEPS=fadeproof (StageFade identity / coverage), RJ_LOOK_STEPS=lookbox (grey-box levels, with the r2
    # lighting: RJ_LOOK_BIAS=-0.28 RJ_LOOK_SKY=0.15 RJ_LOOK_SUN=6.283 RJ_LOOK_GREY=0.45 RJ_LOOK_FLOOR=0.12 RJ_LOOK_SOFTBOX=4.0
    # RJ_LOOK_SOFTBOX_X=-600 RJ_LOOK_FILL=1.5); hidden renders: 12_game/look/tools/round_runs.sh <dir> box_car box_robot ...;
    # sheet: python3 12_game/look/tools/look_sheet.py <round.json>
A new fold tag (r9W): `RJ_CAR_TAG=r9W` in all three steps.
