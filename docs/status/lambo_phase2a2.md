# lambo_phase2a2 status (SPEC_LAMBO 6.2 phase 2, second half of 2A: wheels, chase camera, HUD, corner / slalom / drift / reverse / slope bots; jet bit-identical)

Sat Nov 28 2026, 15:24-16:20 EST. Role: lambo_phase2a2, the only C++ writer of this step. Branch `lambo`. Spec v2.4 (2.7, 3.1, 3.3,
3.5, 3.10, 4.2-4.5); inputs: `docs/status/lambo_phase2a1.md`, `phase1b_review.json` minor 2, `spec_v23_notes.md` "Lead decisions".
State: **DONE, gate met** (numbers below; final build `l2a2_b6`). One spec finding stays open for the lead (rule 36 vs the 3.1 yaw
cap, from 2A1, unchanged). Commit ids at the end of this file.

## Done (in the brief's order)
1. **Wheel post-pass** (`RJAnimInstance.h/.cpp`, `RJCarCharacter.h/.cpp`; interfaces in `docs/build/cpp_interfaces.md` "Lambo phase 2A2").
   - `FRJWheelPose` now carries the group bone, `HubBoneCm`, axle, steer axis, `SteerRad`, `TravelCm`, the SHOWN `SpinRad`, the
     UNCAPPED `UncRad` and the part bones of the VISIBLE stages (`stage_hubs`, filtered by `VisibleMask` and each entry's stage bit).
   - `FRJAnimProxy::WheelPostPass` runs last in `EvaluatePose`, only when `NumWheels > 0` (the jet and the proxy's "no wheels" early
     return untouched): group bone = T(hub) Qsteer(steer axis) T(-hub) + travel along the steer axis (children follow); each part
     bone = T(part_hub_cm) Qspin(part_axle) T(-part_hub_cm) in its own space. It reads back from the bone transforms: hub before /
     after, axle, steer axis, the first part's posed SHOWN angle, the UNCAPPED angle applied to a copy of the part bone, the group
     bone's posed steer, the worst part-hub drift.
   - The car fills the pose from `URJAnimInstance::NativeUpdateAnimation` (after the movement step: the mesh ticks after the
     movement component), so the posed angles are the row's own model state: `car_eval_lag` 0 on every row of every run.
   - Spin: uncapped = `FRJCarModel::Spin` (integrated from vL); shown step = the same step capped at 0.35 x 360 / k per frame
     (k = rim_symmetry, 0 -> 40; the proxy's k = 1), 0 on the rear wheels while the step's handbrake is held; blur weight
     smoothstep(0.6 .. 1.0 of the cap) logged as `wheel_blur`. `EnterDrive` keeps the shown angle (no jump on a placement).
   - Suspension (3.1): ground trace under each hub, travel toward it along the steer axis, +-12 cm, 4 Hz / 0.7 with the target's rate
     fed forward (a plain damper trailed a 13 deg climb; first car_slope run: gap -3.17 cm at the stop), snapped after a placement.
   - Chassis on `MeshPivot` (3.1 / A8): the ground plane through the four contacts + weight transfer (+1.6 deg per g of aLong nose
     up, -2.2 deg per g of aLat outward, clamp 3, 1.6 Hz / 0.6); `Att` = yaw x that rotation.
   - Checks: **35p (UE half of P5)**: the posed UNCAPPED part-bone angle vs the integral of vL dt / r, every row, 4 wheels: car_launch
     worst **0.0330 deg** (3720 rows, 0 -> 97 m/s, 3.1 km), car_brake 0.0022, corners 0.0025 / 0.0048 / 0.0113, all <= 0.5; the
     readback equals its input to 0.00000 deg; part-hub drift 0.00000 cm. **Steer sweep** (`car_steer_sweep`, stick sine +-1 at 5 m/s,
     steer_deg -28.00 .. +28.00): posed group-bone steer vs the model **worst 0.00010 deg** (1201 rows), same sign (+ = right) through
     the bones. 35c (shown rim): 0 rows beyond 0.45 x 360 / k, 0 backward, handbrake rears 0, posed shown angle = logged step within
     0.0001 deg on every run.
2. **Drive camera** (`ARJCarCharacter::TickVehicleCamera`, 3.3): arm 650 cm, pivot +100 cm, -8 deg; location lag 10 clamped at 250 cm
   (the speed-dependent distance: cam_dist 671 cm at rest -> 914 cm at speed); follow after 1.0 s without look input at <= 120 deg/s
   (velocity heading forward > 2 m/s, else the body; drifting 0.6 body + 0.4 velocity); FOV 70 -> 84 by smoothstep(v / 97); look back
   C / R3 (`bFreeLook`; R3 mapped in the controller's car branch) 180 deg in 0.15 s; horizon roll 0; own sphere-swept collision;
   `cam_dist`, `cam_occl` logged. `SetLookCamAt` (base) keeps the leaf cone and the robot rig's lag pivot continuous.
   Robot-form camera lengths: `URJTuning::CamLenScale` (jet 1.0 = the literals exactly) multiplies CamMin and every literal of
   phase1b_review minor 2 (lag clamp 300 / 500 / 150, enclosure 150, HideDist + 150 / + 400, the hide segment -300 .. +330) plus
   HideDist, the leaf cone, FollowGateLen, the 20 m fall and the 120 / 150 pivot heights. `Tools/lambo/tuning_table.py --h 4.891`
   re-run: `docs/status/lambo_tuning_table.md` (380 fields; the car column at H 4.891, s 0.6114: CamMin 550, RobotArm 856, every
   camera literal x s in its last section). DA_Car (B4, not written yet) sets CamLenScale = 0.6114 with the other overrides.
3. **HUD Drive branch** (C9, `RJHUD.cpp`): on a car pawn in Drive a big km/h, the gear (R in reverse) inside a 270 deg RPM arc (red
   above 0.88 x RpmRed), no AGL; a CAR badge and the car's own control card on the car pawn only (the jet's HUD unchanged).
   Seen on the renders: gear 2, 109 km/h on the slalom (30 m/s).
4. **Scenarios** (`RJGameModeBotsCar.cpp`, all in `Tools/test/suite_car.txt`, map T unless [W]): `car_corner_20/_40/_80` (circle
   R = v^2 / 1.15 g, 8 s left then 8 s right, steer = atan(WB / R) / lock + radius PD, speed hold), `car_slalom` (6 cones 40 m apart,
   passed 1.5 m alternately right / left, pure pursuit, 30 m/s; cones = NoCollision boxes), `car_drift_L/_R` (35 m/s, handbrake 2 s
   with the stick holding ~22 deg of slip, release with the stick centred and throttle 0.5), `car_reverse` (brake-then-reverse, 3 s
   straight, 5 s at 0.6 right, stop), `car_slope` [W] (Mountain start, steepest uphill heading over +-8 m, up 4 s at <= 8 m/s,
   stop, hold 4 s), `car_steer_sweep` (above). The bot designs were checked on the Python mirror first (scratch sims: skidpad
   1.16 g, slalom gates +-1.5 m, drift slip 20-24 deg and release 1.0-1.1 s).
   `rules_car.py` v1 (header lists each rule): 34 (gaps), 35p, 35c, 36s, 38, 39, corner, slalom, slope, reverse; 38b (smoke +
   squeal) and 42b (car cues) PENDING. Changes to v0 rules after the first 2A2 runs, each a measurement fix, no pass value loosened:
   35a compares wheel_w r with the SIGNED vL (v0's |..| - v gave 200 % in reverse); 36's "steady" filter is now the commanded yaw
   rate steady within max(5 %, 0.25 deg/s) over 1 s (v0's steer range < 0.5 deg counted a 0.45 deg steer ramp at 30 m/s as steady)
   and the straight-wheel check compares with v tan(steer) / WB; 37 skips handbrake rows (4.3's own "no handbrake ->") and takes the
   velocity heading from the 4-decimal model columns (the 2-decimal vel_yaw gave +-3 % spikes); the slope rule uses the slope the
   car stops on (ground plane 13.17 deg) instead of the start search's +-8 m value (8.09); 35p skips each placement's first row (its
   pose was evaluated before the bot placed the car in that frame).

## Gate (final build l2a2_b6; b5 differed only in the car log's pedal / stick decimals)
- Build: rc 0, no warnings in the log.
- **Rule J** (b6): suite `l2a2j2` (58 scenarios): golden_diff **58/58 identical exact** (per-frame CSV + 56 cue logs, exit 0,
  `Saved/RJTest/l2a2/j2_golden.txt`), check_rules **0 FAIL**; jetdef subset `l2a2d2` (`-rjchar=jetdef` probe_pad, first_minutes W,
  unfold_speed, player_death_respawn, enemy_jet_duel): **5/5 identical exact**, 0 FAIL (`d2_golden.txt`). Preview on b5 (identical code except the car log format): suite `l2a2j1` **58/58 identical exact** (56 cue logs), check_rules
  **0 FAIL**; jetdef subset `l2a2d1` **5/5 identical exact**, 0 FAIL. Golden set not re-made; the seed branches untouched.
- **Car scenarios** `l2a2c2` (11, RJ_RULES=rules_car.py): rules_car **144 results, 0 FAIL**, 13 PENDING (42b x 11, 38b x 2);
  check_rules (jet rules) **0 FAIL**. Numbers: launch 0-100 km/h 2.883 s, 0-97 m/s 40.516 s / 3116 m; brake 100-0 km/h 31.21 m (x3);
  skidpad mean |a_lat| 20 m/s 1.163 / 1.164 g, 40 m/s 1.167 / 1.195 g, 80 m/s 1.140 / 1.120 g (1.15 +- 0.05); slalom gates +1.51 /
  -1.51 x 3, 30.27 m/s; drift slip 20.06-23.78 deg held, < 5 deg 1.0 s after release, speed loss 0 %/s; reverse to -8.297 m/s, turned
  96.6 deg; slope: stops on 13.17 deg, moved 0.00 cm on the hold, gaps 0.94 cm; rule 34 worst gap 0.42-0.70 cm on the flat runs,
  1.96 cm on the slope; 36 0 of 683-768 steady corner rows beyond 15 %; 37 worst 0.99 of the limit (drift release); 39 cam_occl 0,
  yaw rate worst 57.2 deg/s, step 0.95 deg, reverse within 12.3 deg of behind the body.
- **car_model_check** (b6 CSVs): PASS on all 11 suite runs + `car_steer_probe` (e.g. launch one-step 0.00157 cm/s, open loop
  0.0151 cm/s; corner_80 open loop 0.0417 cm/s; sweep steer within 0.001 deg after the 6-decimal stick, it was 0.0014 on b5).
- **Rendered** (`Tools/lambo/render_car.sh l2a2r`, 1280x720, a shot every 2nd frame): car_corner_40 (781 frames), car_drift_R (421),
  car_slalom (481): rules_car 0 FAIL and car_model_check PASS on each rendered CSV; MP4s kept for the reviewers in
  `Saved/RJTest/l2a2/render/` (`l2a2r_car_corner_40.mp4` 1.0 MB, `l2a2r_car_drift_R.mp4` 0.5 MB, `l2a2r_car_slalom.mp4` 0.6 MB,
  960 px) + `sheet_*.jpg`; **frames deleted**. On the frames: the proxy sits on its wheels, slides sideways in the drift, weaves
  past the cones; the HUD arc / gear / km/h show. Disk 23 GB free at the start, 21 GB lowest, never below 12.

## Open
- **Spec finding for the lead (from 2A1, unchanged)**: at full lock the 3.1 yaw cap (1.05 aGrip / v) keeps the yaw rate at 0.84 of
  v tan(steer) / WB, outside rule 36's 15 %: the off-suite `car_steer_probe` (full lock at 15 m/s) fails rule 36 on 78 of 78 steady
  rows (b6). The suite bots stay below the cap (skidpad at 0.8 of lock), so the suite passes; the options are in lambo_phase2a1.md.
- PENDING: 38b (tyre smoke FX, squeal) and 42b (car cues) are phase 5 / 2B; the spin-blur RIM itself (a material or a blurred disc
  that cross-fades by `wheel_blur`) has no asset yet: only the weight is computed and logged. The proxy's k = 1 makes rule 35c weak
  (cap 126 deg/frame); the real car takes k from the 2.7 rim search (else 40).
- car_reverse's second half (reverse out of a wall after a deflect) needs the 2B walls. car_kerbs / the Forest drive are not in this
  step (the suspension is ready for them: a 30 cm kerb is within the +-12 cm travel only with the chassis plane; to be measured).
- DA_Car does not exist yet: `CamLenScale` = 0.6114 and the other x s overrides of the tuning table go into it when B4 writes it.
- The slope search reads 8.1 deg at +-8 m around the Mountain start while the car stops on 13.2 deg 30 m up: a finer search is
  cheap if the lead wants the steepest point (rule 34's slope case passes on 13.2 deg).
- Devlog: not written by this role.

## How to resume / re-check
- Build: `Tools/ue/build_editor.sh <tag>` (poll `Saved/BuildLogs/<tag>.status`).
- Car suite: `RJ_EXTRA="-rjchar=carproxy" RJ_RULES=rules_car.py Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_car.txt)`
  (11 runs, ~2 min), then `Tools/test/car_model_check.py Saved/RJTest/<prefix>_<scenario>_T.csv` per run; probe:
  `... run_scenarios.sh <prefix> car_steer_probe:24:T` (rule 36 FAIL there = the open finding).
- Rule J: `Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`, `Tools/test/golden_diff.py <prefix>` (exit 0);
  jetdef: `RJ_EXTRA="-rjchar=jetdef" ... probe_pad:70:T first_minutes:100:W unfold_speed:40:T player_death_respawn:14:T
  enemy_jet_duel:48:T` + `golden_diff.py <prefix> --only probe_pad,first_minutes,unfold_speed,player_death_respawn,enemy_jet_duel`.
- Renders: `RJ_EXTRA="-rjchar=carproxy" Tools/lambo/render_car.sh <prefix> <outdir> car_corner_40:26:T car_drift_R:14:T car_slalom:16:T`.
- This round's chains, logs and reports: `Saved/RJTest/l2a2/` (gate1.sh on b5, gate2.sh on b6; `*_golden.txt`, `c2_model_*.txt`).

## Gate result (b6 chain `Saved/RJTest/l2a2/gate2.sh`, 15:58-16:15)
Car suite l2a2c2 0 FAIL (rules_car + check_rules), car_model_check PASS x 12, three rendered runs 0 FAIL / PASS with MP4s kept and
frames deleted, rule J 58/58 exact + 0 FAIL, jetdef 5/5 exact + 0 FAIL. Disk 22-23 GB free throughout.

## Commits
- 763b621 Lambo phase 2A2: wheel post-pass, chase camera, HUD Drive branch, 2A2 bots + rules v1 (code, tools, docs); this file's commit id line: the next commit.
