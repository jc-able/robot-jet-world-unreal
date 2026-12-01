# lambo_phase2a1 status (SPEC_LAMBO 6.2 phase 2, first half: Drive on the C7 proxy car; jet bit-identical)

Sat Nov 28 2026, 14:45-15:30 EST. Role: lambo_phase2a1, the only C++ writer of this step (the B2 and B3 files of 6.4). Branch
`lambo`. Spec v2.4 (1.3, 3.1, 3.4, 3.5, 3.9, 3.10, 4.1-4.5). Inputs: phase1b_review.json (6 open items), lambo_phase1b.md,
lambo_proxy_car.md / _fix2.md, lambo_tuning_table.md, cpp_interfaces.md. State: **DONE, gate met** (see Gate; one open spec
finding for the lead, below). Commit ids at the end of this file.

## Done (in the brief's order; each step compiled and checked before the next)
1. **PawnClass + wheel data** (`RJTransformerDef.h/.cpp`): `PawnClass` (null = the default pawn: `-rjchar=jetdef` exact, checked
   on standstill before step 2, then the 5-run subset below); `ARJGameMode` spawns it; the Display line reads
   `-rjchar=carproxy: def /Game/RobotJet/Data/Car/DA_CarProxy.DA_CarProxy on RJCarCharacter_0 (class RJCarCharacter)`.
   `FRJCarDef Car` = `FRJCarParams Model` + `FRJWheel[4]` (wheels_proxy.json runtime schema: hub_bone_cm, axle_bone,
   steer_axis_bone, radius_cm, steer, spin_sign_ue, k_spokes, stage_hubs with part_hub_cm / part_axle) + the Drive capsule
   + step height / walkable angle. `CheckWheels()`: wheels without stage_hubs (or != 4 wheels, radius <= 1 cm, empty part /
   axle) = a logged load error (`def X: car wheels load error: ...` at the car's BeginPlay). phase1b_review problem 1 closed.
2. **`ARJCarCharacter`** (`RJCarCharacter.h/.cpp`, new): `SwitchToVehicle` (Drive at the current speed), `TickVehicle` (pedals
   / steer / handbrake into URJMovement, Att / Aim = body yaw), `TickVehicleLoops` (true: no jet loop ever), `TestPlaceVehicle`
   (Drive on the ground under Loc at a speed), `CanHopFold` false, `AirFoldEntry` = the clip's `fold_start`, `UnfoldOnGround`
   true (`StartGroundUnfold` stays false until phase 4). `IsVehicleForm()` is the base's non-virtual (Jet || Drive): nothing to
   override. A config without a Run clip (the proxy) starts straight in Drive at BeginPlay (log line `no robot clips ... start in
   Drive`). Drive body: the def's Drive capsule (proxy 86.66 / 86.66 = half the 173.3 cm rear track) on `RJ_RobotPawn` (RJCar is
   2B), the leader at `-Capsule.Y`, step height 30, walkable 30 deg; `LeaveDrive` restores the robot's.
3. **DA_CarProxy** (`/Game/RobotJet/Data/Car/`) by the guarded `make_config_car.py` (`RJ_MAKE_CONFIG_CAR=1`, new step `proxy`, the
   default of `RJ_CAR_STEPS`; the real-car `car` step waits for the art): clip data `ProxyClips/DA_A_CarPose` (+ the 3 check
   clips, CAR COPY of the jet's fill_clip_data), `DA_GameConfig_CarProxy` (SK_ProxyCar32 in mesh_robot43 AND mesh_jet32, jet_pose =
   DA_A_CarPose, no robot clips, no cue asset, the jet's FX read only), `DA_CarProxy` (PawnClass RJCarCharacter, the four wheels
   FL FR RL RR with 1 stage_hubs part each, WB 2.72216 m, air centroid 244.55 = 50 x 4.891, capsule 97.82 / 244.55 = 160 / 400 x s,
   sidecar Y in UE space, placeholder clips on). `-rjchar=carproxy`. Report: `Saved/RJTest/l2a1/make_config_car_cfg1.json`.
4. **`FRJCarModel`** (`Public/RJCarModel.h`, header-only) + line-for-line mirror `Tools/test/car_model.py` +
   `Tools/test/car_model_check.py` (one-step and open-loop replay of the logged inputs; tolerances stated in its header BEFORE
   the first run). Every 3.1 row: drive with `ATrac` / `PM` and the A12 gear cut (7 gears, 0.06 s x 0.3), drag + rolling +
   engine brake, brake + aero, reverse (pedal > 0.9 held 0.25 s below 0.5 m/s, 4 m/s^2, 8.3 m/s), steer lock / 140 deg/s slew,
   bicycle yaw capped at 1.05 aGrip / v + handbrake yaw + 0.12 s lag, lateral grip (handbrake 0.35, drift 0.6), slip cap 55,
   slope gravity + auto hold, the 97 m/s cap, gears / rpm, the UNCAPPED wheel spin per wheel. **Tuned on the model** (3.1: "start
   values, tuned by bots"): `ATrac` 10.5 -> 10.0 and `ABrake` 12.5 -> 11.0, because with 3.1's own resistance terms the start values
   give 0-100 km/h 2.75 s and 100-0 km/h 27.6 m (outside 31 +- 3; the hand integration used ABrake alone: 27.78^2 / 25 = 30.9 m).
   Model targets now: 0-100 km/h 2.883 s, 0-200 6.95 s, 0-80 m/s 15.15 s / 789 m, 0-97 m/s 40.5 s / 3.12 km, 100-0 km/h 30.98 m.
   **Slip cap**: the first steer probe showed that clamping VT at 55 deg kills speed and steps the velocity direction (rule 37 x4.35);
   the cap now turns the BODY back toward the velocity and keeps the velocity (rule 37 then 0.99 of its limit).
5. **URJMovement Drive** (`bCarDrive` tested before the robot's early-out in `CalcVelocity`; `CalcVelocityCar`): body axes from
   the actor yaw, VL / VT from `Velocity`, floor gravity from `CurrentFloor`'s normal, one model step, velocity rebuilt, actor yaw
   = body yaw. Ground following = PhysWalking on the existing channels. CSV: the 4.2 columns filled (`car_throttle, brake,
   handbrake, steer, steer_deg, slip, yaw_rate, gear, rpm, wheel_w`; `wheel_step_deg / wheel_blur / susp_*` 0 because nothing is
   shown yet; `gap_* / cam_*` nan until 2A2 / 2B measure them) + the game mode's tail `car_vl, car_vt, car_yawdeg, car_lock_deg,
   car_dt (9 decimals: 6 left a 2e-5 dt error = 13 deg over 3 km), car_n, car_step, car_gl, car_gt, car_slope, car_rev, car_shift,
   car_drift, car_ang_fl/fr/rl/rr (UNCAPPED spin, deg), car_wr_cm, car_wf_cm`. The capped visual angle comes with 2A2.
6. **Controls C8** (`RJPlayerController.cpp`, `bCar` = Mode Drive): keyboard W / Up throttle, S / Down brake-then-reverse, A D /
   arrows steer, Space handbrake, LMB / RMB; pad RT / LT / left stick X / RB / X / B; flipped look always; RT in Drive does not arm the
   jet's fire re-latch. The handbrake travels in `FRJInput.Yaw` (RB is already Yaw +1 in the pad map; FRJInput is B1's header, so
   no new field was added): documented in cpp_interfaces.md. Jet and on-foot maps unchanged (rule J).
7. **Bots + tests**: `RJGameModeBotsCar.cpp` (`car_launch`: 1 s still, 48 s full throttle, coast 2 s, brake to a stop;
   `car_brake`: placed at 97 / 40 / 28 m/s, full brake each; `car_steer_probe`: NOT in the suite, the yaw / slip / handbrake replay
   for car_model_check). Map T = L_Test's 16 km floor, straight along y = -2 km facing +X (5 km clear by ClearAhead); another map:
   the Street test start. A car scenario on a jet pawn logs `RJTEST unsupported`. `Tools/test/suite_car.txt` = `car_launch:62:T
   car_brake:24:T` (RJ_EXTRA="-rjchar=carproxy" for now). `Tools/test/rules_car.py` v0 (drive, launch, brake, 34, 35a-c, 36, 37,
   42a-b; formulas and targets from 3.1 / 4.3 / 4.5, written before any car run; PENDING = column not measured before a later
   phase, never a pass). `Tools/lambo/render_car.sh` (rendered runs, rules + model check on the rendered CSV, frames deleted).
8. phase1b_review nits done where this step touched the file: the two paired 405s in `RJGameMode.cpp` (forest_run / slopes
   fallback start, the jet start's ground) now use `C->GroundStartZ()` (jet 405, bit-identical); `Tools/lambo/body_table.py`
   classes them `routed` (97 hits, exit 0; the table regenerated, line numbers moved).

## Gate (final build l2a1_b5, 15:09; all met)
- Build: rc 0, no compile warnings.
- **Rule J**: suite `l2a1j3` (58 scenarios, final build): **58/58 identical exact** (per-frame CSV + 56 cue logs, `golden_diff.py` exit 0, report
  `Saved/RJTest/l2a1/j3_golden.txt`); check_rules **0 FAIL**; golden set not re-made. (Preview build l2a1_b3: suite
  `l2a1j1` 58/58 identical exact, 0 FAIL; the car UClass leaves the name seeds unchanged: player_death_respawn identical.)
- **jetdef subset** `l2a1d3` (`-rjchar=jetdef` probe_pad, first_minutes W, unfold_speed, player_death_respawn, enemy_jet_duel):
  **5/5 identical exact**, 0 FAIL (class RJCharacter in the -rjchar line). (step 1 check `l2a1s1` standstill 1/1 identical.)
- **car_model_check** (one-step tolerance: 0.05 cm/s, 0.01 deg/s, 0.01 deg, 0.001 deg steer, gear equal; open loop: 0.2 % + 1 cm/s,
  1 % + 0.05 deg/s, 0.05 deg, upshifts +- 1 step):
  car_launch PASS (3720 steps: one-step worst 0.0016 cm/s, open loop worst 0.015 cm/s, the 6 upshifts on the same steps 220 / 300 / 404 / 545 / 741 / 1094);
  car_brake PASS (1438 steps, 3 segments: 0.0010 / 0.0027 cm/s); car_steer_probe PASS (1440 steps: one-step 0.0032 cm/s,
  9e-5 deg/s, 9e-5 deg slip; open loop 0.016 cm/s, 0.0003 deg/s, 0.001 deg slip).
- **Car scenarios** `l2a1c3` (RJ_RULES=rules_car.py): **0 FAIL**, 6 PENDING (34, 35c, 42b on each). car_launch: 0-100 km/h
  **2.883 s** (2.9 +- 0.2), 0-200 6.950 s, 0-80 m/s 15.150 s / 789 m, 0-97 m/s 40.516 s / 3116 m, max 97.000 m/s; car_brake:
  100-0 km/h **31.21 m** in all three (from 96.86, 39.94, 27.95 m/s; 31 +- 3); 35a worst 0.045 %; 35b (log half of
  engineering-20) worst 0.015 deg (launch, 3.1 km) / 0.0008 deg (brake); 36, 37, 42a PASS. check_rules (jet rules) on the car CSVs: 0 FAIL.
- **Rendered car_launch** `l2a1r` (1280x720, a shot every 2nd frame, 1861 frames): rules_car 0 FAIL / 3 PENDING, car_model_check
  PASS (same numbers as headless); MP4 `Saved/RJTest/l2a1/render/l2a1r_car_launch.mp4` (2.5 MB, 960 px) + `sheet_car_launch.jpg`;
  **frames deleted**. On the frames the proxy car sits on its wheels, drives away from the camera and stops. Disk 18 GB free at the
  start, 16 GB at the lowest (during the render), 18 GB at the end; never below 12.

## Open
- **Spec finding for the lead (rule 36 vs 3.1)**: the steer lock `atan(WB aGrip 1.25 / v^2)` makes the bicycle yaw rate at full lock
  1.25 aGrip / v, but 3.1 caps the yaw at 1.05 aGrip / v; so at full lock the yaw rate is 1.05 / 1.25 = 0.84 of `v tan(steer) / WB`,
  outside rule 36's 15 %. Measured on car_steer_probe (off-suite): 50 of 50 steady full-lock rows at ratio 0.844-0.845 (18-21 m/s).
  Options: lock factor <= 1.05 / 0.85 = 1.235 is not enough at the 15 % edge (needs <= ~1.2), or a yaw cap >= 1.07, or rule 36 against
  min(v tan d / WB, the cap). Not decided here; car_corner_* (2A2 / 2B) will hit it. The same probe also shows the cap leaves a
  steady ~17 deg slip at the limit (cos(slip) = 1 / 1.05) and the 3.1 handbrake yaw (90 deg/s x St at > 12 m/s) spins the car
  to the 55 deg cap in < 0.5 s at 27 m/s: car_drift (rule 38: 15-55 deg, <= 15 %/s) needs tuning there.
- PENDING columns: gap_* (2A2), the shown rim (wheel_step_deg / wheel_blur, 2A2), susp_* (2A2), cam_dist / cam_occl (3.3 rig),
  car cues (phase 5). The engineering-20 POSE half (part bone angle in UE vs vL t / r) needs the 2A2 post-pass; this step logs the
  uncapped angle and checks it against the logged vL.
- CharacterMovement keeps the capsule ~2.1 cm above the floor (MIN/MAX_FLOOR_DIST), so the proxy's tyres ride ~2 cm high
  (CSV az 88.8 with capsule half 86.66); 2A2's gap_* / rule 34 (+-3 cm) must take it into account (mesh offset or the wheel
  travel).
- Camera in Drive = the jet rig (CamBlend 1, ~12.6 m behind, following Aim = body forward): the car is small on screen at speed.
  The 3.3 chase rig (650 cm, -8 deg, FOV 70 -> 84) is later work.
- car_launch runs on L_Test (map T), not [W]: L_World's Street start has 324 m clear and the `DA_Car.LongStraight` search
  (>= 3.5 km, 3.1) belongs with DA_Car. The bot falls back to the Street start on any non-L_Test map.
- `ResetToSpawn` (R / pad View tap) and `Revive` still call the base's robot placement; on the proxy that leaves Drive (no robot
  clips). Phase 4 decides the car's reset.
- phase1b_review leftovers not touched by this step (their files were not edited here): the CentroidAt C++ default 400 (B1's
  RJClipData / call sites), the two unused CDO bindings in `RJGameModeBotsCombat.cpp` (:68, :470; B3, next round).
- `DA_CarProxy` has no tuning overrides (the proxy never runs on foot); the real DA_Car takes them from
  `tuning_table.py --h 4.891`. AIRZ: 244.55 (= 50 x 4.891) used here, the lead's one-value nit still open.
- Devlog: not written by this role (the workflow's devlog step).

## How to resume / re-check
- Build: `Tools/ue/build_editor.sh <tag>` (poll `Saved/BuildLogs/<tag>.status`).
- Proxy data (only after a def / wheels change): `RJ_MAKE_CONFIG_CAR=1 Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/make_config_car.py <tag>`.
- Car suite: `RJ_EXTRA="-rjchar=carproxy" RJ_RULES=rules_car.py Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_car.txt)`
  then `Tools/test/car_model_check.py Saved/RJTest/<prefix>_car_launch_T.csv Saved/RJTest/<prefix>_car_brake_T.csv` (exit 0);
  the probe: `... run_scenarios.sh <prefix> car_steer_probe:24:T`. Model targets: `python3 Tools/test/car_model.py`.
- Rule J: `Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`, `Tools/test/golden_diff.py <prefix>` (exit 0),
  `grep -c "rule [0-9]*: FAIL" Saved/RJTest/<prefix>_rules.txt` (0); jetdef subset as in lambo_phase1b.md.
- Render: `RJ_EXTRA="-rjchar=carproxy" Tools/lambo/render_car.sh <prefix> <outdir> car_launch:62:T` (needs >= 12 GB free; ~4 min).
- Logs / reports of this round: `Saved/RJTest/l2a1/` (chain scripts, pids, render outputs), `Saved/RJTest/l2a1*`.

## Commits
- 915b456 Lambo phase 2A1: Drive on the proxy car (code, tools, proxy data assets, docs); this file's commit id line: the next commit.
