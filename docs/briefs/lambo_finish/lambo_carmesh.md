# Role "carmesh" (wave 1b): round tyres and side-window glass on the Lamborghini's meshes

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/lambo_carmesh.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it); the plan: `PLAN.md`.

## Why
The look role found two defects JC would see (`docs/status/lambo_look.md`, sections "Wheel wobble" and "Other findings"):
1. **The tyres wobble.** Spun about their runtime axles (wheels.json), the Tripo tyres rock when seen along the car: FWHEEL_L 4.7 deg
   / 2.9 cm at the bottom, FWHEEL_R 5.2 / 3.4, RWHEEL_L 8.6 / 4.7, RWHEEL_R 10.8 / 7.5 (peak to peak), partly torn inner sidewalls
   rotating into view. The Tripo tyres are not surfaces of revolution, so refitting the axle does not help.
2. **No side-window glass.** The side windows are open holes in the Tripo mesh, so the street shows through; JC's sheet shows dark
   glass.

## The fix: a patch step that every export goes through
- A new script `Tools/blender/car/export/patch_tyres_glass.py` (Blender 5.2, `-b --factory-startup`, under memgate) reads an
  export tag `SourceArt/car/export/<tag>/` (RJ_Character.fbx, wheels.json, materials.json) and writes
  `SourceArt/car/export/<tag>/patched/RJ_Character.fbx` + `patch_report.json`. Never change the existing export scripts or their
  outputs: the fold9 role is exporting round 9 (`r9D`) with them right now.
- **Tyres**: in every stage mesh where a wheel spins (the car stage 32, and the in-between stages if their wheels spin during the
  fold: F5, the wheels spin from `fold_start`), replace each wheel's Tripo tyre with a revolved tyre: lathe the tyre's mean
  cross-section about the runtime `part_axle` through `part_hub_cm` (64 segments or more), the same outer radius as wheels.json,
  skinned 100 % to that wheel's part bone, a black rubber look (a new material slot with a child of the car master
  `M_CarRobotMaster`, so `StageFade` works on it). Keep the Tripo rim and spokes. The robot's shoulder wheels: leave them unless
  they spin.
- **Glass**: in every stage that shows a window hole the sheet shows as glass (the car for sure; check the in-between stages and
  the robot's door wings), fill the hole with a dark glass panel that follows the window's boundary loop (a fan or a small
  curved patch, both faces visible), skinned rigidly to the part bone of the door or body the window belongs to, so it moves with
  that part through the fold (a hole split across two parts gets split panels). Material: a new glass instance, a child of
  `M_CarRobotMaster` (dark tint, low roughness, as the 5.3 glass class: 0.05 R, 0 metal, coat 1).
- **Windshield and rear glass** (added 12:15 by the lead): in the game they read as mottled light grey (the look sheet
  `~/MiamiBlueTransformer/12_game/look/final/look_sheet.png`, row 1: grey-box front glass median V 0.737, above the paint); JC's
  sheet shows dark glass. Every glass surface of the car reads as dark glass (their own slot on the glass instance, or the
  texels set to the sheet's glass colour: say which): glass median V below the paint's, close to the sheet, front and side.
- The glass and tyre instances are created and set in `Tools/ue/content/look_car.py` (the look role is finished: you may ADD
  these two instances and their slots; never change the values it already sets).
- `Tools/ue/content/reimport_car.sh` and `import_car_robot.py` (the moves role is finished: you own them until your final
  commit) import `<tag>/patched/RJ_Character.fbx` when it exists, and the reimport runs the patch first.

## Proof (numbers and pictures you looked at)
1. Offline: the look role's tools (`~/MiamiBlueTransformer/12_game/look/tools/wheel_wobble.py`, `wobble_blender.py`) on the patched
   meshes: every tyre's bottom rocks <= 0.3 cm peak to peak, <= 0.5 deg; contact radius within 0.2 cm of wheels.json; bone count
   424 and sockets unchanged; the triangle count per stage before and after.
2. The fold and unfold with the patch (Blender, the master's real-speed chase preview or a quick side render): the glass moves with
   its door, no glass panel floats, pokes out or flickers at a swap.
3. In the game (re-import the tag the game uses now, `r8B`, unless `lambo_fold9.md` says round 9's export is approved and
   committed: then that tag; write which one is in Unreal at the end): hidden render runs, the car at 3 and 8 m/s seen from the
   front, the rear quarter and the side (`-rjdbgcam`), 256 px wheel crops: no rocking; the side windows dark from the side; the
   `StageFade` parameter still on every slot.

## Final message (<= 250 words)
Verdict, commits, the numbers (wobble before / after per wheel, triangles, glass panels per stage), which tag is in Unreal, what
is left.
