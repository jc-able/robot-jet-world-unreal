# lambo_ingame_v0: the real Lamborghini robot <-> car in the game (Sun 2026-11-29, 14:34-15:00)

Scope (JC, out of usage soon): "enter the Lamborghini with the existing transformations as best as it already is into the game.
No additional checks needed. I'll check visually myself." So: no critics, no checkers, no test suites, one smoke run.
Branch `lambo`. Inputs: the P11 export `SourceArt/car/export/r8B/` (lambo_export_v0) + P2's five retargeted on-foot clips
(`SourceArt/car/p2_retarget/clips/`, lambo_p2). The jet's content, scripts and code paths are untouched
(`git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips Content/RobotJet/Car/Proxy` empty).

## Play it
Double-click **`~/RobotJetWorld/Play Lamborghini (dev build).command`** (editor binary, `-game -fullscreen -NoSplash -rjchar=car
-rjspawn=Street -rjenemies=0`). You start as the robot on the street.
- Robot (on foot): the jet robot's controls (move WASD / left stick, camera mouse / right stick, punch / blaster as for the jet).
- **Transform F / pad Y**: running robot -> the jump-fold (A_FoldDrive_L / _R by the foot) -> the car falls ~3 m and lands rolling
  in Drive. From a stand the robot first dashes to run speed, then folds (the car never hop-folds; against a wall it stays on foot).
- Car (Drive): throttle W / RT, brake-reverse S / LT, steer A D / left stick, handbrake Space / RB, look back C / R3 (the HUD card).
- **Transform F / Y in Drive (on the ground)**: A_UnfoldRun_L / _R in turn (the car kicks up, unfolds, the robot lands running) ->
  the robot runs on at its run speed (16 m/s). In the air or in a crash the press is ignored (no air-unfold clip yet).

## What works (smoke run `car_ingame_smoke`, hidden, 30 s, bot `street_folds`)
Log: def DA_Car on RJCarCharacter, 112 tuning overrides, 32 clip roles, wheels ok (WB 2.7217 m, radii 0.363-0.388 m), 4 blur rims;
robot runs at 1603 cm/s -> `fold A_FoldDrive_L at t=0.111 rate=1.12` -> `fold -> Drive in the air at vh 1603 (capsule up 28.5 cm,
centroid kept)` -> lands, drives -> `ground unfold A_UnfoldRun_R at v 1313 -> 1603` -> `ground unfold done: robot running at 1603
cm/s, run phase 0.304`. No crash, no error from this work (the one `QualityLevel != Num` ensure is in every baseline jet run too).
Shots looked at: the textured Miami Blue robot running (4 s), the car finishing the fold (6 s), the real Lamborghini on its wheels
in Drive with the chase camera and HUD (8 s), the robot running after the unfold (10 s).

## What does not work / is not done (v0, JC checks visually)
1. **No air unfold** (the master has no A_UnfoldFall): the Drive press works on the ground only.
2. **Roles without a car clip got the nearest car clip** (config `DA_GameConfig_Car`):
   | role(s) | clip |
   |---|---|
   | Run / Walk / Idle | A_Run / A_Walk / A_Idle (P2) |
   | FoldLevelL/R, FoldDiveL/R | A_FoldDrive_L / _R (no dive variant) |
   | JetPose (the car pose) | A_CarPose |
   | UnfoldRun (def `UnfoldRunL/R`) | A_UnfoldRun_L / _R; UnfoldFall = A_UnfoldRun_L (fallback slot only) |
   | FallPose, FallLoop | **A_Idle** (the robot falls standing) |
   | LandRoll, LandHeavy, LandLight, LandRollMirror/Tuck, KnockBack, CrashFallBack, LandBack, GetupBack | **A_LandRoll** (every landing rolls) |
   | PunchJab / Cross / Hook, ShootAim, ShootRecoil | **A_PunchCross_R** |
   | TurnL90/R90/L180/R180, HurtF/L/R | **A_Idle** |
   | PivotL/R, KickFront, StrafeL/R | empty, as for the jet (C++ fallbacks) |
3. Unfold: no steering until the clip's `run_ok` (~1.7 s); the speed eases from the car's (clamped 8.6-43 m/s) to the run speed by
   switch_t; at the hand-over the run starts at the clip's A_Run phase (L 0.804, R 0.304).
4. The fold ends in the air (r8B design): a hard landing costs speed (1603 -> 1313 cm/s in the smoke run).
5. Not tuned: the camera blend at the switches (chase rig <-> robot rig), sounds (the jet's DA_AudioCues; no car cue set; jet loops
   silent in Drive), the P11 open items (tail lamps, wheel-axle wobble, CarGun / Muzzle_R positions).
6. P2's clips are the Saturday retarget (shoulder pods, A_Run bob: lambo_p2 open items). When P12 lands: re-run steps 1-3 below.

## What was built
- `Tools/blender/car/export/export_loco_car.py`: P2's work clips (RIG_WORLD + 22 group quats, P2's own FK with the snapshot rig.json)
  -> animation-only FBX + jet-schema sidecars on the r8B skeleton (body = the chain origin, parts rigid at the bind, 120 fps, centroid
  = stage-43 area centroid in UE component space) -> `SourceArt/car/export/r8B/loco/` (5 clips, nonrigid 3.6e-7, 26 s).
- `Tools/ue/content/import_car_robot.py` (copy of the proxy's import): `/Game/RobotJet/Car/Character/` SKEL_CarRobot (424 bones),
  SK_CarRobot43 / SK_CarStage41 / SK_CarStage34 / SK_Car32 (one skeleton), MI_Car43/41/34/32 on the jet's M_RobotMaster (read only),
  MI_Graphite41/34 (constant graphite + 5.3 mask), MI_CarLamp (EyeGlow emissive), 7 sockets, bounds x1.5, 10 clips (keys all match).
- `Tools/ue/content/make_config_car.py` step `car` (rewritten): clip data `/Game/RobotJet/Data/Car/Clips/DA_A_*` (10), `DA_GameConfig_Car`,
  `DA_Car` (PawnClass RJCarCharacter, wheels.json incl. stage_hubs of all 4 stages, Drive capsule 86.8, AirCentroidZ 244.55,
  RobotCapsule 97.8 / 244.55, bSidecarYIsUE true, no placeholders, the per-character car values of lambo_tuning_table.md (105 scalars incl. the two below, 7 vectors),
  TakeoffVzLevel/Dive = the clips' takeoff_vz_cms 476.0, PunchLength / PunchHitT from A_PunchCross_R, UnfoldRunL/R + end phases).
- C++ (car-only branches; the jet's paths unchanged): `RJCharacter.h` TickUnfold made virtual; `RJTransformerDef.h` UnfoldRunL/R,
  UnfoldRunEndPhase; `RJCarCharacter` StartGroundUnfold / TickUnfold / EndCarGroundUnfold (robot capsule with the bottom on the
  ground, the clip at the speed's rate, hand-over to the run at run_ok), the Drive press -> RequestUnfold, SwitchToVehicle keeps the
  visible centroid when the fold ends in the air; `RJGameMode.cpp` bot `street_folds` also unfolds from Drive.

## Re-run each step
    cd ~/RobotJetWorld
    # 1. on-foot clips (Blender 5.2, ~30 s)
    RJ_CHAR_CONFIG=car_r8B.json Tools/memgate_opt.sh run --need 6 -- \
      /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \
      SourceArt/car/export/r8B/_input/car_master_p10.blend --python Tools/blender/car/export/export_loco_car.py
    # 2. import (RJ_STEPS=fresh,mesh,mat,sockets,clips after a bind-pose change)
    Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_car_robot.py car_import
    # 3. data assets
    RJ_MAKE_CONFIG_CAR=1 RJ_CAR_STEPS=car Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/make_config_car.py car_config
    # 4. C++
    Tools/ue/build_editor.sh car_build
    # 5. hidden smoke run (shots every 2 s)
    Tools/ue/run_game.sh car_smoke render -rjchar=car -rjspawn=Street -rjenemies=0 -rjbot=street_folds \
      -rjshots=<dir> -rjshotevery=2 -rjquit=30 -rjfree
Reports: `Tools/ue/content/_out/import_car_robot.json`, `_out/make_config_car.json`; logs `Saved/{PyLogs,BuildLogs,RJTest}/<tag>.*`.
