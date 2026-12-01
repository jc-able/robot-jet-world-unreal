# lambo_carmesh: round tyres + car glass as a patch step every export goes through (Lambo finish round, wave 1b) - Mon 2026-11-30

Role "carmesh" (`docs/briefs/lambo_finish/lambo_carmesh.md`; rules `BASE.md`; plan `PLAN.md`). Lead additions: (12:1x) every
glass surface of the car reads as dark glass (windshield, rear window, the new side panels; every stage where they show);
(12:3x) the game's tag is r9D (fold9 commit 0543ff5): patch r9D, put it in Unreal with `reimport_car.sh r9D`, report the
clip check, the missing-role log and "r9D is in Unreal".

## Verdict: PASS (offline proof full; in game: glass, tyres and StageFade proven, the wheel spin view limited - see 4)
**r9D is in Unreal**, with the patch (round tyres + car glass), 12:47 (glass values final 12:53). Commit `64ff031`
(scripts, reports, r9D loco json, the re-imported car content, this file). Import scripts free for transforms.

## 1. The patch step - `Tools/blender/car/export/patch_tyres_glass.py <tag>` (Blender 5.2 -b --factory-startup, ~3 s)
Reads `SourceArt/car/export/<tag>/RJ_Character.fbx` (+ wheels.json, clips/A_CarPose.fbx, verify/_data/parts.json, the stage
basecolor textures), writes `<tag>/patched/RJ_Character.fbx` + `patch_report.json` (incl. `fbx_in_sha256`). The export
scripts and their outputs are untouched. Skeleton / bind: FBX import -> export round trip with the export's own
`rj_skeleton.FBX_COMMON` (measured: bind and cluster matrices within 6e-5, untouched vertices identical, kept corner normals
within 0.06 deg, bones / names / parents identical: 351, hash 35801f00f5c8ba2c before = after; sockets.json untouched).
- **Tyres** (the vehicle stage only: the C++ spins wheel part bones in Drive only, `ARJCarCharacter::FillWheelPose`, so the
  robot's (43) and mid3's (34) wheels never spin today; `RJ_PATCH_TYRE_STAGES=32,34` adds mid3 if F5's spin from fold_start
  ever comes). Per wheel: the runtime axis = the first stage_hubs part's part_axle through part_hub_cm (the members agree to
  1e-4 cm); every member face above R_cut (rim lip + 1 cm) deleted; a closed rounded-box profile lathed in 72 segments
  (2,448 tris): tread = wheels.json radius_cm, sidewalls at the Tripo tyre's axial extent (+0.3 cm and past every kept face),
  floor at the rim lip (outer-face vertex density: 27.1 / 26.7 / 28.4 / 28.4 cm; all four use the median 0.732 R); skinned
  100 % to the part that carried the old tyre (CV_008 / CV_004w / CV_000 / CV_006: one part per wheel, so it moves exactly
  as before); slot MS_CarTyre. Tripo rims and spokes kept.
- **Glass** (vehicle stage at A_CarPose's hold), slot MS_CarGlass: windshield = 441 Tripo faces (14,663 cm2: CV_052 + the
  windshield bits of CV_010 / CV_017 / CV_084, incl. the dark strips above the side windows); rear window = the vertical pane
  behind the cabin, 94 faces (2,445 cm2, CV_007 + CV_021); side windows = 2 new panels (openings 2,483 / 2,507 cm2, 868 / 875
  quads, both faces, 0.8 cm inside the frame skin, 4 cm under the frame, 7 cm into the door, the mirror looked past, the dash
  corner / B-pillar notch / headrest islands filled), skinned to the doors CV_033d (FOREARM_L) / CV_019d (FOREARM_R).
  mid3 (34): only scattered dark fragments, no windshield or window; robot (43): its dark back panels are armour recesses, no
  glass, no door wings (renders looked at): both left unchanged.
- **Triangles**: SK_Car32 37,730 -> 52,447 (+9,792 tyres, +~7,000 panels, -2,047 Tripo tyre faces); SK_CarRobot43 39,148
  and SK_CarStage34 38,560 unchanged. Unreal render vertices SK_Car32 37,885 (r8B's 29,585).

## 2. Offline proof - `Tools/blender/car/export/patch_checks.py <tag> [fbx]` -> `<tag>/patched/checks_{patched,original}.json`
Wheel spun 360 deg (72 steps) about its RUNTIME axis at A_CarPose's hold, seen from the front, peak to peak:
| Wheel | before: tilt / bottom sway / hop / contact radius | after (targets <= 0.5 deg, <= 0.3 cm, contact +-0.2 cm) |
|---|---|---|
| FWHEEL_L | 5.26 deg / 3.82 cm / 3.46 cm / 33.8-37.0 cm | 0.005 deg / 0.000 / 0.000 / 36.279 (= wheels.json) |
| FWHEEL_R | 6.79 / 7.00 / 3.13 / 35.5-37.7 | 0.004 / 0.000 / 0.000 / 37.308 (=) |
| RWHEEL_L | 7.22 / 6.09 / 3.08 / 35.6-39.2 | 0.006 / 0.000 / 0.000 / 38.698 (=) |
| RWHEEL_R | 5.40 / 6.16 / 3.37 / 35.1-39.1 | 0.003 / 0.000 / 0.000 / 38.815 (=) |
Picture: `<tag>/patched/evidence/wobble_front_before_after.png` (each wheel 12 x 30 deg from the front: before rocks with torn
sidewalls, after identical frames). Clips (stage 32 visible keys): new tyre vs rim parts 0.001 cm, except A_FoldDrive_L keys
104-110 (13.3 cm: the fold's own parts still converging; the old tyre sat on the same part). Fold / unfold renders (keys
106-120, 30-53): the side glass rides its door (a scissor door with its window), nothing floats or pokes.

## 3. Unreal - `Tools/ue/content/reimport_car.sh r9D` (12:41-12:47; patch,import,config,check re-run after a shading fix)
- import (`import_car_robot.py`): the patched character (sha matched), 351 bones, meshes SK_CarRobot43 / SK_CarStage34 /
  SK_Car32 (r9D has no 41), SK_Car32 slots MS_Car32 / MS_CarLamp / MS_CarGlass / MS_CarTyre, 7 sockets, 6 transform +
  26 loco clips, keys OK.
- look (`look_car.py`, the new-tag Blender dump + python3 prep ran first): MI_CarGlass / MI_CarTyre children of
  M_CarRobotMaster on the new slots; **StageFade on every slot of every stage mesh: all 8 true** (verify).
- config: **missing roles = the jet's 5 empty only** (pivot_l, pivot_r, kick_front, strafe_l, strafe_r), unexpected none,
  **UnfoldFall -> A_UnfoldFall**; cues set. Clip check: **worst part 0.0092 cm (<= 0.1), 8 clips, pass**. Loco export onto r9D
  26 clips, verify all true (worst 0.00105 cm).
- Jet: `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` empty.

## 4. In game (hidden runs; `<tag>/patched/evidence/`)
- Grey box (the look role's L_CarLook + class-ID pass, r2 lighting): glass median V front **0.749 -> 0.329** (paint 0.745),
  side **0.157 -> 0.098** (paint 0.714); JC's sheet glass ~0.14 front / ~0.20 side. The 5.3 glass class (coat 1, Specular 0.5)
  mirrored the studio softbox on the raked windshield, so MI_CarGlass = coat 0 (mask 0.05 / 0 / 0) + Specular 0.1 (tuning
  `glass_tuning.jsonl`). Tyres V 0.06 / 0.17, paint numbers unchanged. Sheets: `sheet_final/look_sheet.png`, `ingame_sheet.png`
  (grey box, street side at 19 km/h, street chase): dark windshield and side windows, round black tyres.
- Wheel, L_Test, car_wheel_speeds 5 m/s side view (the look role's wheel_side_check): outline dx / dy / radius once-per-rev
  0.01 / 0.03 / 0.02 cm, bottom 0.00 over 3 revolutions.
- NOT possible without C++ (asked below): `-rjdbgcam` does nothing in Drive (`TickCamera` returns at `TickVehicleCamera`
  before the hook), and the spin-blur rim covers every wheel above ~0.7-1.2 m/s (BlurW at k = 40), so a "3 / 8 m/s from the
  front" run shows the blur cylinder, not the tyre. The front-view spin proof is the offline one (2).

## For transforms (C++ requests, optional)
1. `-rjdbgcam` in `ARJCarCharacter::TickVehicleCamera` (fixed orbit views of the car for evidence renders).
2. A slow-roll car scenario below the blur threshold (e.g. 0.4 m/s held 10 s) to see the bare tyre spin in game.
3. If F5's spin from fold_start is added: the robot's (43) and mid3's (34) tyres would spin unpatched; re-run the patch with
   `RJ_PATCH_TYRE_STAGES=32,34` (+43) and check.

## Notes
- The look role's class-ID tool knows glass as mask (0.05, 0, 1): MI_CarGlass now uses (0.05, 0, 0), so a fresh lookbox ID
  pass calls it "orm"; `evidence/lookbox` keeps the ID pass made with the class colour (measure with it).
- Rebuilt the grey-box levels (`RJ_LOOK_STEPS=lookbox`, r2 lighting): L_MidLook now holds only mid34 (r9D has no 41).
- Disk 23-25 GB free during the run (other agents); my frames deleted, evidence 11 MB (images git-ignored).

## Re-run
    cd ~/RobotJetWorld
    Tools/ue/content/reimport_car.sh r9D                 # loco, patch (+checks), import (+look prep), config, check
    BL="Tools/memgate_opt.sh run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1"
    $BL --python Tools/blender/car/export/patch_tyres_glass.py -- r9D     # patch only -> SourceArt/car/export/r9D/patched/
    $BL --python Tools/blender/car/export/patch_checks.py -- r9D          # after; + $PWD/SourceArt/car/export/r9D/RJ_Character.fbx = before
