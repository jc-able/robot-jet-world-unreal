# lambo_phase2b_repair3 status (C7 proxy car, `-rjchar=carproxy`: the repair of recheck_2b2 under lead decision D54)

Sun Nov 29 2026, 00:40 - 02:00 EST. Role: lambo_phase2b_repair3, the only C++ / Config writer of this step. Branch `lambo`.
Inputs: `MiamiBlueTransformer/12_game/spec/recheck_2b2.json` (6 problems), `docs/status/lambo_phase2b_repair2.md` (+ `_cont`),
`spec_v23_notes.md` decision 19 (D54) and 17 (D52). Scripts and logs: `Saved/RJTest/l2bR3/` (try.sh, gate.sh, render.sh = a copy of
`Tools/lambo/render_car.sh` with a MiB disk guard, hooks.sh). No Config change. Final build `r3bF` (trials r3b1..r3b13).
State: **DONE, gate met** (numbers under "Gate").

## Done
1. **Slope drive along the surface** (recheck_2b2 1, D54). `URJMovement::CalcVelocityCar` steps `FRJCarModel` in the FLOOR frame: the
   walking move's horizontal velocity lifted onto the floor's plane, the body axes laid on the floor (F = the heading lifted onto the
   plane, R = N x F), GL / GT = gravity along those axes (-g sin a on the fall line). So up a slope dv/dt = the flat drive - g sin a -
   resistances (never faster than on the flat); the power limit and the drag read the speed along the surface; the wheels roll the
   floor's length. A floor within 0.08 deg of level keeps the horizontal axes (identical numbers on flat ground). The model's Step is
   unchanged; `RJCarModel.h` and `Tools/test/car_model.py` document the frame together (+ `car_model.climb()`, the law up a face:
   0-3 s full throttle from rest 35 / 45 / 60 deg = +4.21 / +2.90 / +1.35 m/s^2, flat 9.64; recheck_2b2's mirror read +6.4..+11.2).
   With it: any floor-normal change re-lays the velocity (|v| kept below v_n 6 m/s; the old 0.99999 gate kept the horizontal speed);
   a landing on a sloped floor keeps the velocity's part along it; the car's walkable angle is 60.1 deg (a face AT 60 is a floor) and
   its perch height follows from the formula PerchRadiusThreshold / cos(60.1) - MaxStepHeight + 2.4 (+2) = 54.6 cm (the engine's 40
   stood the round base on 45 deg, not 60: the car fell off the 60 deg face, r3s2).
2. **Suspension off its stops on the steady climb** (recheck_2b2 3, D54). Cause: the chassis took the hubs of the UNTURNED body (the
   pivot is reset each tick) and the shown body is turned about the capsule centre ~50 cm above the hubs: hp (1/cos a - 1)/cos a = 13.5
   cm more travel at 35 deg (the stop). Now (RJCarCharacter::TickChassis / FillWheelPose): the hubs are traced where the wheels are
   (turned with last frame's attitude), the heave aims at zero mean travel for the hubs as posed (each requirement moved along the
   ground under that tyre), held inside every tyre's +-12 cm window (the drooping side wins: no tyre hangs over the ground), the
   travel along the body's up closes (Up.z + Up_h.n_h / n_z) of vertical need per cm (2A2's / Up.z overshot x 1/cos^2 a over a slope),
   the bump stops use the same factor and the moved requirement, the ground traces start / end 60 + 150 tan a / 200 + 300 tan a cm
   from the hub, and a contact plane more than 4 deg away is taken at the landing's 30 /s (12 /s otherwise). 35 deg climb: 0 wheel-rows
   at a stop (recheck: 3350), travel +-4 cm, heave -1.6 cm (was -15.5).
3. **Rams (D54)**. `CarWallResponse`: a pawn hit at >= 8 m/s never crashes and never goes through the 3.9 table: the car loses f x v_n
   on the normal, f = min(RamLossAt(v), 0.30); the enemy is thrown at v_n' = (1 - f + 0.15) v_n along the normal (it leaves the front
   faster than the car follows) and up at A17's 0.15 v_n' (<= the jet's 15 m/s), at once (its first Dt taken in the same frame) through
   the new `ARJCharacter::CarRamKnock` = the jet's knockdown (A_KnockBack -> back landing -> lie -> get-up) with a ballistic flight and
   the P47 slide on the back; a second touch is another ram (the enemy is no longer ignored by the car's probe). Static walls and big
   props still crash per 3.9. bKnockFly is false on every jet path (rule J below).
4. **Tests** (rules from the formulas; `Tools/test/suite_car.txt` +6): `car_face_45` / `car_face_60` (lead-ins in 15 deg steps, 10 m/s,
   throttle on the face, roll-back, brake), `car_face_start35` (at rest on the face, brake, full throttle from rest), `car_face_65` (> 60
   deg: the 3.9 table), `car_crease_crash` (40 m/s into a 45 deg wedge: v_n 28.4 >= 25 -> the crash at the body's first contact),
   `car_crest` (20 deg ramp onto a plateau at 3 and 25 m/s). New: the crest law (PhysWalkingCar: the car follows a falling floor while
   v_off <= sqrt(2 g n'z 0.12 m) = 1.53 m/s, the springs' droop; above it the walking snap is undone and it takes off with the full
   velocity on the ramp's plane); a walkable face met at the crash row by the body's box probe is the crash contact (the crease only saw it
   with 2.4 m of body inside the face); on a sloped floor the box probe lies on the floor's plane (the level box met the plateau's end
   face under the crest as a wall) and a contact > 3 cm under the floor plane is skipped.
5. **dust_check v2** (`Tools/lambo/dust_check.py`): the lit-face colour range, pixels x (d / 10 m)^2, the reference with the body level
   (the 0.5 s before the hit); exit 0 / 1 / 2 (no crash); the gate's hook reads it (`Saved/RJTest/l2bR3/hooks.sh`).
6. **HUD**: the figure is the speed along the floor on the ground (`ARJCarCharacter::HudSpeedCm`, the velocity's plane), the
   horizontal in the air; logged `car_hud_kmh` (+ `car_ram_gap`, the body box to the rammed enemy's capsule).
Camera (for the 45-60 deg faces, rule 39f): the arm's slope tilt and the pivot normal ease at 12 /s (were 3); a placement in the air
takes the first ground slope at once.

## Rules (rules_car v8 docstring; rules_car_crash ram v8)
face, wall65, creasecrash, crest, hud (new); 34 (a stop held > 0.5 s outside an impact FAILS); 35d (travel along the floor axis); ram
(v8: never a crash, L = min(table, 0.30) on the normal, the throw law, no overlap: car_ram_gap >= -1 cm).

## Changes made after seeing a run (each with the reason)
- RULE face (r3s1): + 10 cm/s on the 3D-travel tolerance (ax / ay / az are logged at 0.1 cm: up to 0.17 cm per frame); r3s3: the row
  before a crease left out (its move crossed it).
- RULE 39f (r3s5): the car's root = the capsule centre less 0.87 m along the BODY's up (straight down put the box 0.87 sin a behind and
  0.87 (1 - cos a) above the body: 0.75 / 0.44 m at 60 deg); level ground unchanged.
- RULE 34 (r3s6): the hard-crease window opens (WB/2 + r) / |v| before the capsule's crease (the leading wheels), >= 0.1 s as before;
  (r3g1c) from (WB/2 + r) / v before a take-off a wheel at its droop stop with a positive gap is off the ground (a crest's front axle).
- SCENARIOS (r3s6 / r3s7 / r3s11): the 45 / 60 deg faces got lead-ins in 15 deg steps (as car_slope_ramp's 20 deg face has its 10 deg
  one; a sharp crease is car_steps' case), 10 m/s and 1 s (60: 1.5 s) of throttle so the car stays on the 55 m face, and a 0.85 brake
  at the roll-back; car_crease_crash moved onto a 2.5 m wedge + plateau (the crash flies onto flat ground).
- CODE after runs: walkable 60.1 / perch (r3s2), trace start / limit and per-tyre normal (r3s2-r3s5), the bump stop's moved
  requirement (r3d1 diagnostics: 64 deg on a 60 deg face), traces at the turned hubs (r3s8), the heave window (r3s9), the 30 /s plane
  ease at > 4 deg (r3s10), the box on the floor plane (r3s2), the crash-row face probe (r3s1), the camera eases (r3s3 / r3s4; a 35 deg cap
  tried in r3b5 and removed).

## Gate (build r3bF; chain `Saved/RJTest/l2bR3/gate.sh r3g1`, 01:36-01:56)
- Build r3bF rc 0, no compiler warnings (the engine's Fab plugin note only).
- **Car suite** `r3g1c` (37 scenarios + car_steer_probe = 38 CSVs): rules_car v8 **928 results, 0 FAIL, 51 PENDING** (rerun of v8 after the
  crest-34 change, `Saved/RJTest/l2bR3/r3g1c_rules_car_v8.txt`; the chain's own run had 1 FAIL, crest 34, see Changes); check_rules (jet
  rules on the car CSVs) **0 FAIL**; car_model_check **PASS x 38** (one-step and open loop).
- **Slope law** (face, D54): gravity along the floor = g sin a within 0.00000 m/s^2 on every face row; the actor's 3D travel = the
  model's floor speed (worst 0.67 of 1 % + 10 cm/s); full throttle dv/dt = the flat drive - g sin a - res (worst 0.005 of 0.02 + 1 %),
  faster than the flat drive on 0 rows: 35 deg (slope_ramp 29 rows / start35 151 rows: from rest +4.22 m/s^2), 45 deg (63 rows),
  60 deg (96 rows: +1.3 m/s^2); each climbs (12.4 / 20.8 / 18.4 / 29.9 m), rolls back and stops. 65 deg: the 3.9 deflect (v_n 18.31 =
  v sin 65), never on a floor > 60.5 deg, no crash. Crease crash: the body's first contact with the 45 deg wedge at 40.2 m/s, v_n 28.42
  (= v sin 45), kind 2, the crash on its row; its flight / recover pass rule 40. Crest: 3 m/s v_off 1.088 <= 1.534 (sqrt(2 g 0.12)),
  stays down; 25 m/s v_off 8.794 (= |v| sin 20, 8.759 + 0.4 %), takes off at vz 8.79, 24.16 m/s held in the air, air 1.817 s (law
  1.804), lands (hard, 8.85 m/s). The 35 deg crease at the foot of car_slope_ramp: 19.740 -> 17.248 m/s as before.
- **Suspension** (34 v8): 35 deg climb (slope_ramp, start35): 0 wheel-rows at a stop (recheck_2b2: 3350, 12 cm); 45 / 60 deg: 14 / 20
  wheel-rows at a stop, longest 0.05 s, none beyond 8 cm; car_steps' sharp 20 deg crease 0.12 s; every scenario's longest stop run
  outside an impact <= 0.5 s.
- **Rams** (ram v8): ram_15 15.25 m/s: loss 4.574 m/s (law 4.576, share 0.30), enemy thrown 12.96 m/s along the path + 1.94 up,
  clearance min -0.10 cm; ram_40 glancing 40.13: loss 0.409 (v_n 8.0); ram_60 glancing 59.96: loss 0.610 (v_n 11.95), thrown 10.16 m/s;
  **ram_60 square 60.00 m/s: loss 18.000 m/s (30 %, -> 42.0 m/s), enemy thrown 51.00 m/s along the path + 7.65 up, no crash, clearance
  min 72.7 cm**; it lands ~80 m on and the braking car rams it again at 26.9 m/s (thrown again 22.85 m/s; Open). No car_crash in any ram run.
- **HUD**: car_hud_kmh = the floor speed x 3.6 within 0.001 km/h on every ground row (688-1079 rows on >= 5 deg floors per face run).
- **Renders** `r3g1r` (640x360, every 2nd frame; MP4 + sheet in `Saved/RJTest/l2bR3/render/`, frames deleted after each encode; rules_car 0
  FAIL and car_model_check PASS on all 4; frame edge 0 bottom-edge frames; hooks exit 0). Looked at (tiles in the session scratchpad,
  not kept):
  - car_face_45: framed as on the flat with the face rising ahead; 41 -> 46 km/h under throttle on the 45 deg face, 45 -> 2 coasting,
    rolls back 13 km/h, brakes to 1 -> 0; the tyres sit on the face, no floating, no sparks.
  - car_ram_60 (square): 216 -> 151 km/h at the touch; the robot is thrown up and ahead along the path (legs over the top of the frame),
    tumbles, lands ~80 m on in a dust puff; the braking car reaches it at ~100 km/h and throws it again; the bodies never overlap.
  - car_crest: 3 m/s rolls over the crest on its wheels; 91 km/h up the 20 deg ramp, leaves the crest, flies (the shadow far below on
    the plateau), lands level with sparks and dust at 81 km/h.
  - car_crash_30 (dust v2): the car hops nose-down and rests, in view throughout: **0.00 s hidden** (v1: 0.59 s false; reference 5817 px x
    (d/10 m)^2 with the body level).
- **Rule J** (r3bF): jet suite `r3g1j` (58): golden_diff **58/58 identical exact** (per-frame CSV + 56 cue logs, ids normalised, golden
  MANIFEST sha256 OK = not re-made), exit 0, check_rules **0 FAIL**; jetdef subset `r3g1d` (probe_pad, first_minutes W, unfold_speed,
  player_death_respawn, enemy_jet_duel; log "-rjchar=jetdef: def /Engine/Transient.DA_JetZero"): **5/5 identical exact**, exit 0, 0 FAIL.
- Disk: 11.5-12 GiB free at the start (other sessions), 54 GB mid-way, 26 -> 20 GB through the gate (never below 11.44 GiB = 12 GB).

## Open
- A sharp 22.5-30 deg concave crease at 10 m/s still leaves a rear tyre 8-15 cm over the ground for 2-10 frames while the chassis plane
  turns (car_steps' 20 deg crease: within 8 cm); the face tests use 15 deg lead-ins.
- car_ram_60 square: the bot brakes 2 s after the ram and reaches the enemy that landed ~80 m on at 27 m/s: a second ram (thrown
  again, 0.30 x v_n lost, no overlap). A player would steer; JC may want a softer re-hit on a lying body (lead's call).
- On a 60 deg face the proxy's 0.8-0.85 brake barely holds (11 m/s^2 x 0.85 + 1.15 against g sin 60 = 8.5): D54's law, not grip-limited.
- Not in this step: side camera / crash strip, W crash scenes at a corner / parked car / kerb, kerb speed loss, overhang probe,
  speed vibration / upshift FOV kick, the bus no-look pass. Devlog not written by this role (as the earlier repair roles).

## Commits
- 27e28aa Lambo 2B repair 3 (code = build r3bF, scenarios, rules v8, dust_check v2, this file); this line: the next commit.
