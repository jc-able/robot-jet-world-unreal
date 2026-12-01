# lambo_phase2b1 status (C7 proxy car, `-rjchar=carproxy`: the RJCar channel, kerbs, props, water, ramps; jet bit-identical)

Sat Nov 28 2026, 17:35-19:05 EST. Role: lambo_phase2b1, the only C++ / Config writer of this step. Branch `lambo`. Inputs: spec v2.4
3.1, 3.2, 3.9, 4.3, 4.5, 6.4 (B3 row), `spec_v23_notes.md` (decisions 1-15), `docs/status/lambo_phase2a_fix.md`.
Final build `l2b1_b9`. Gate chain `Saved/RJTest/l2b1/gate.sh l2b1g1`. State: **DONE, gate met** (numbers in "Gate"; open items at
the end, the first for the lead).

## Done
1. **Collision config** (`Config/DefaultEngine.ini`, 3.2 / 6.4 B3): object channel `RJCar` (GameTraceChannel6, DefaultResponse
   Ignore); `RJ_CarPawn` (object RJCar, RJ_RobotPawn's responses incl. Ignore RJJet, as the checker established); `RJ_PropSolid` =
   RJ_Prop exactly + Block RJCar; `RJ_PropBigSolid` = RJ_PropBig exactly + Block RJCar (assigned to nothing: none today); RJCar
   responses: RJ_World Block, RJ_Trunk Block, RJ_Prop Overlap, RJ_PropBig Overlap, RJ_RobotPawn Block, RJ_Water / RJ_WadeVolume
   Overlap, RJ_Parapet Ignore, RJ_Hitbox Ignore. RJ_JetPawn untouched. Robot, jet and camera responses unchanged (rule J below).
   `RJ_ECC_CAR` in RobotJetWorld.h; `TryResize` tests RJ_CarPawn on it; the Drive capsule is RJ_CarPawn (EnterDrive), RJ_RobotPawn
   again in LeaveDrive.
2. **Content** (`Tools/ue/content/assign_prop_solid.py`, run `l2b1_assign2`, report `Tools/ue/content/_out/assign_prop_solid.json`):
   RJ_PropSolid on the car_bus / sedan / suv / taxi / van HISMs of L_World: 60 components, 3510 instances in 12 cell actors (12
   external-actor files); a before/after snapshot of all 1790 HISM / static-mesh components: nothing else changed (unexpected 0).
   **Deviation from 3.2 (open for the lead):** streetlight, trafficlight and the SM_City_Signs_* tiles are NOT RJ_PropSolid: each of
   those meshes has ONE box collision = its bounds (`_out/l2b1_probe_boxes.json`): streetlight 3.22 x 0.50 x 9.0 m (the arm over the
   road included, from the ground up), trafficlight 9.18 x 0.51 x 6.8 m (its arm across the road), a sign tile 1.8 x 344.7 x 31.9 m
   (every sign of a 400 m cell merged). Blocking the car on them would put invisible walls across the lanes; they stay RJ_Prop (the
   car scrapes through them with sparks, cue and the scrape loss). Making them solid needs post-sized collision on those meshes
   (a content change of the proto meshes: B4 / lead). A first run (17:56) had assigned them; its 23 changed map files were restored
   with `git checkout` before the corrected run.
3. **Kerbs** (3.1 / 3.2): MaxStepHeight 30 cm (the capsule steps up; `StepUp` / `AdjustFloorHeight` hand the capsule's dz to
   `AbsorbStep`: the body heave keeps the body where it was, then eases); a box probe stops what the capsule would creep over (a
   35 cm kerb); wheels: each tyre's rolling contact with the ground PROFILE (`TyreProfile`: 9 samples over +-0.9 r along the car,
   step edges bisected), the tyre follows the ground on it (travel = want), the chassis plane through the four FRESH contacts
   (this frame's place) eased 12 /s, heave = base (eased to the four contacts' mean) + dyn (2 Hz / 0.7, the landing's compression
   to a 10 cm bump stop, KerbKick [A13] 6 cm/s per cm of step), and a bump-stop push (a tyre needing more than its 12 cm of travel
   lifts its corner at once). The 2A fix's open sharp-crease sink (front tyres -9 cm for 3 frames) is gone (car_crease_20).
4. **Props** (3.2 / 3.9): the body box probe (3.2's equal alternative to the four corner spheres: a level box of the body's
   measured length / width, from 0.5 cm under the step height to 6 cm under the roof, swept with each move on RJ_ECC_CAR;
   walkable faces and faces the move runs along are skipped) and the capsule's own wall hits give one contact per frame to the
   3.9 table: slide (vn < 3 m/s or a trunk: the into-surface part goes, the scrape loss -5 %/s is the next model step's Scrape),
   deflect (e 0.15, tangential loss 0.3 (1 + e) vn, a yaw kick (r x J n)_z / k^2 with r = the box's corners nearest the surface,
   capped by the model's grip yaw cap; jolt 5 Hz / 0.4, camera shake (deterministic), sparks, wall_hit), the crash row (vn >= 25,
   alpha >= 25 deg): the deflect's numbers stop the car and `car_crash_req` is logged (BeginCrash is 2B2). Overlap props (RJ_Prop /
   RJ_PropBig) under the box scrape: sparks, skid_scrape, Scrape = 1 (-5 %/s). The chase camera sweeps its own sphere against
   RJ_PropSolid / RJ_PropBigSolid components and pulls the arm in.
5. **Water** (3.2 / A18): depth = the RJJet water surface over the RJGround bed at the car; on a surface (> 5 cm): splash FX +
   `splash` cue at the entry, a wake while moving, the model's drag WaterDragA 2 + WaterDragK 0.02 v^2 m/s^2 (Water 1); deeper than
   `WaterUnfoldDepthM` 0.6 m: `car_water_deep` and the auto-unfold request; the proxy has no robot clips (and A_UnfoldRun is phase
   4), so it is pushed back like the robot (Water 2: + 40 m/s^2 while VL > 0), `car_water_pushback` logged.
6. **Ramps** (3.2 / A14): walking -> falling puts V back on the last floor's plane (full velocity), gravity only, no steering;
   the chassis pitch eases toward the path angle (0.4 s lag); `Landed`: vz < 6 soft, 6-15 hard (sparks, landing cue, shake,
   x(1 - 0.02 (vz - 6)) [A13]), 15-25 bottoms out (x0.7, the heave's bump-stop rebound 0.15 vz), > 25 logged as the drop crash
   (2B2); the heave compresses (dyn velocity -vz) to the bump stop; pitch / roll to the floor at 30 /s for 0.25 s; the bump-stop
   push rotates a nose-down touchdown onto the wheels; shown rims keep rolling in the air.
7. **Model + mirror** (`FRJCarModel::Step(..., Water, Scrape)` and `car_model.py`, together): WaterDragA / WaterDragK / WaterPushA /
   ScrapeLoss in the resistance. `car_model_check.py`: ONE-STEP from the logged start state (`car_vl0 / car_vt0 / car_yr0`) with
   the logged Water / Scrape and the contact's yaw kick; OPEN-LOOP resyncs where something outside the model rewrote the car,
   each resync must be explained by a contact / landing / kerb-step / take-off on that row or the 2 before (unexplained = FAIL).
8. **Scenarios** (RJGameModeBotsCar.cpp; suite_car.txt + `car_kerbs:30:W car_steps:60:T car_props:40:W car_water:34:W
   car_ramp_jump:32:T`): `car_steps` [T] (spawned 15 / 25 / 35 cm kerbs, stairs 3 x 15 cm up and down with 3 m treads, a sharp 0 ->
   20 deg crease), `car_kerbs` [W] (a real 0.15 m city kerb at (-90, -858) m crossed at 45 deg at 4 m/s, reversed down; the Forest
   start 8 s at 10 m/s), `car_props` [W] (the parked sedan at (-143.0, -856.66) m hit at 15 and 40 m/s, the speed held to 1.2 m
   before the touch; a scrape along 5 streetlights; past the parked bus at (241.0, -841.2) m with the camera turned to it, turned
   back before the stop), `car_water` [W] (Coast start: the heading of 36 reaching 1 m deep water soonest, 50 deg, edge 56 m; in
   at 15 and 40 m/s, reverse out), `car_ramp_jump` [T] (a spawned 10 deg ramp, 30 m face, lip 5.21 m, at 40 and 60 m/s). [W] spots:
   `Tools/lambo/pick_2b1_spots.py` (+ `.json`), the first clear candidates from the Street start.
9. **Rules** (`rules_car.py` v3, docstring): 34 air rows; 35d breaks at external rows; 36 lag state takes the logged start / kick;
   37 the model step's own velocity turn; 39s never inside an RJ_PropSolid (body 5 cm inset, camera); kerb, ramp, water, props
   rules written from 3.2 / 3.9 / A13 / A18 before the first run; rule 39's rate on the dt column. Interfaces:
   `docs/build/cpp_interfaces.md` "Lambo 2B1".

## Changes made after seeing a run (each with the reason)
- RULE 34 (after l2b1s1): a single wheel at its droop stop (travel <= -11.9) with > 15 cm under it counts as off the ground
  (counted, not failed): the front wheels hang over the ramp's 5 m lip while the capsule still rolls on the face.
- RULE kerb, the body check (twice): l2b1s1's "<= 2 cm per frame beyond the floor's rise" flagged the body's smooth settle after a
  45 cm stair step-down; l2b1s4's "2nd difference <= 1.5 cm" flagged the bump-stop push on a 15 / 25 cm kerb at 6-8 m/s (a jolt
  the 12 cm travel cannot absorb, not a hop). Now: the body never jumps by half the step height or more in one frame (an
  unabsorbed capsule step jumps the whole height); the 2nd difference is reported; the hop is the airborne part (car_air, rule 34).
  The crease keeps speed, air and rule 34 only (its floor kink is the floor's).
- RULE 35d's external rows (after l2b1s2): a capsule z move > 0.5 cm (was >= 2 cm): the W kerb's climb creeps up in 1-2.5 cm snaps
  whose horizontal move the CMC shortens.
- RULE 37 (after l2b1s2): the rows a placement wrote are skipped (their car_yawdeg is the old place's: 47-609 x the limit read).
- RULE 39's rate (after l2b1s4): the per-row dt column instead of differences of t (4-decimal t made a 120 deg/s follow read 120.48).
- SCENARIO car_props (after l2b1s2): the speed is held to 1.2 m before the sedan (the coast from 15 m/s over 30 m hit at 12.8 m/s,
  under the rule's 13-15.5 window written for "hit at 15 m/s"); the bus pass turns the camera at 1 deg/frame and turns it back
  before the stop (rule 39: < 2 m/s within 30 deg of behind the body).
- SCENARIO car_steps' stairs (after l2b1s6): 3 m treads (was 1.2 m, under the 2.72 m wheelbase); with 1.2 m treads the front and
  rear axles stood on different risers and two single-frame tyre readings at the risers' edges were left, which the edge bisection
  later fixed; the stairs were not re-tested at 1.2 m.
- CODE after runs (not rule fits): the box probe classifies hits by the sweep's own normal (an edge's ImpactNormal read as a floor),
  its bottom at MaxStepHeight - 0.5 (MaxStepHeight + 15 let a 35 cm kerb under it and the round capsule crept up the edge);
  the yaw-kick contact point from the box corners (a box-on-face ImpactPoint 1.2 m off the axis spun the car); fresh contacts in
  TickChassis (2A2's previous-frame traces + easing sank tyres at creases); the heave base measured against the pivot as it is
  (the base's tick resets the pivot location); `car_n` / `car_dt` 0 on frames without a model step; landing cues via
  PendingCueNames; the cues TickContacts plays copied into the row.

## Gate (build l2b1_b9; chain `Saved/RJTest/l2b1/gate.sh l2b1g1`, 18:28-19:03) - MET
- Build: rc 0, no compile warnings (the Fab plugin note is pre-existing).
- **Car suite** `l2b1g1c` (19 = 2A fix's 14 + car_kerbs [W], car_steps [T], car_props [W], car_water [W], car_ramp_jump [T]) +
  car_steer_probe: rules_car v3 **354 results, 0 FAIL, 26 PENDING** (42b x 20, 38b x 4, props:40 (2B2), water:unfold (phase 4));
  check_rules (jet rules on the car CSVs) 0 FAIL; **car_model_check PASS x 20** (`Saved/RJTest/l2b1/model_l2b1g1c_*.txt`; external
  rewrites resynced: props 2, ramp_jump 2, steps 42, all explained, 0 unexplained). The 2A handling unchanged: 0-100 km/h 2.883 s,
  0-97 m/s 40.516 s / 3116 m, 100-0 km/h 31.21 m x 3, skidpad 20 m/s 1.141 / 1.137 g, 40 m/s 1.181 / 1.177, 80 m/s 1.140 / 1.118,
  drift_kb 35 m/s held 24.9-30.9 deg, < 5 deg 0.567 s after release; ramp20's ground plane now 19.98 deg (2A fix: 19.01, open
  "not explained": the previous-frame traces + easing; now fresh contacts).
- **2B1 numbers** (same build, run l2b1s7 / the suite): ramp 40 m/s: take-off vz 7.060 m/s = v_h tan 10 (40.04 m/s), flight
  2.000 s vs ballistic 1.986 s (dz 5.33 m), landing hard vz 12.38 m/s (formula 12.42), speed x0.8725 (34.930 vs 34.928 m/s), yaw
  change 0.000 deg, no airborne row in 1.5 s after, |pitch| <= 0.029 deg from 0.1 s after, gaps first 0.2 s 0.00 cm, landing cue;
  60 m/s: vz 10.540 (10.543), flight 2.583 / 2.566 s, vz 14.61 (14.63), x0.8278. Kerbs: 15 cm at 8 m/s root +14.93 cm, slowest 8.29
  m/s, body step worst 1.37 cm/frame; 25 cm at 6 m/s +24.96, 6.29 m/s, 3.24 cm; stairs 3 x 15 cm +44.96, 5.29 m/s, 1.99 cm; 35 cm
  refused (root +0.00, 41 contacts, stopped); the sharp 20 deg crease: no air, 8.01 m/s, rule 34 worst 1.27 cm (2A fix: front tyres
  -9 cm); the city kerb (15.0 cm) at 45 deg / 4 m/s up +14.84 cm and reversed down to +0.00, no air; rule 34 worst 0.55 cm on
  car_kerbs, 0.98 props, 0.22 ramp, 1.27 steps, 0.16 water. Props: sedan at 15 m/s kind 1 (deflect) vn 15.21 m/s, alpha 90, on the
  box, the next step starts at vL -2.281 = -e vn; at 40 m/s kind 2 (crash row) vn 40.19, car_crash_req; 5 scrapes on the lamps (5
  skid_scrape cues, 105 scrape-loss rows); the bus: camera arm pulled in to 242 cm (arm 700), 0 rows inside it; 39s 0 body / 0
  camera rows inside an RJ_PropSolid in every scenario. Water: in at 15.32 / 40.25 m/s with the splash cue, drag = 2 + 0.02 v^2 +
  the 3.1 resistances - GL within 0.002 % (33 / 11 rows), deeper than 0.6 m at 0.61 / 0.63 m: push-back, stopped 0.27 / 0.68 s
  later.
- **Rendered** (`l2b1g1r`, 1280x720, every 2nd frame; MP4 960 px + contact sheets in `Saved/RJTest/l2b1/render/`, frames deleted
  at once; rules_car 0 FAIL + car_model_check PASS on each rendered CSV): car_ramp_jump (961 frames), car_kerbs (901), car_props
  (1201). Judged on frame strips (`render/ramp_strip40.jpg`, `kerbs_strip.jpg`, `props_strip.jpg`): the car climbs the ramp,
  flies level-ish with its shadow far below, lands upright on four wheels with dust + sparks and no bounce, 151 -> 125 km/h; on
  the city kerb the front climbs, the body tilts, no hop, it stops on the sidewalk and reverses down; the Forest drive keeps the
  tyres on the grass; the car stops at the sedan's tail (15 and 40 m/s) with no visible overlap and bounces back; it brushes the
  lamp posts (through them: lamps stay RJ_Prop); at the bus the camera is pulled in in front of the bus (never inside it), so the
  car fills the frame (frame_edge_check: 5 sampled frames with the body at the bottom edge, all in that pulled-in pass; expected:
  rule 39f leaves look-input rows out). Kerbs / ramp: 0 frames at the edge, lowest body row >= 0.174 / 0.183 of the height.
- **Rule J** (b9; 18:39-19:03): jet suite `l2b1g1j` (58): golden_diff **58/58 identical exact** (per-frame CSV + 56 cue logs, ids
  normalised, golden MANIFEST sha256 OK = not re-made), exit 0, check_rules **0 FAIL**; jetdef subset `l2b1g1d` (probe_pad,
  first_minutes W, unfold_speed, player_death_respawn, enemy_jet_duel; log `-rjchar=jetdef: def /Engine/Transient.DA_JetZero on
  RJCharacter_0 (class RJCharacter)`): **5/5 identical exact**, exit 0, 0 FAIL. The Config change and the L_World content change
  included. Seed branches untouched. Reports `Saved/RJTest/l2b1/l2b1g1_j_golden.txt`, `l2b1g1_d_golden.txt`.
- Disk: 18 GB free at the start, 13 GB lowest (car_ramp_jump render), 16 GB at the end; never below 12.

## Open
- Lead: streetlight / trafficlight / sign tiles stay RJ_Prop (bounds-sized single box collision; see Done 2). Needs post-sized
  collision on those protos (content, B4) before RJ_PropSolid.
- 2B2: the crash row (vn >= 25 and alpha >= 25) only stops the car here (`car_crash_req`), BeginCrash / crash launch / rule 40 are
  2B2; the drop crash (landing vz > 25) is logged only; ram / pawn hits go through the wall table (`car_hit:...:pawn`), the A4 ram
  classification is phase 6.
- Phase 4: the water auto-unfold (A_UnfoldRun) and rules 30-33 on it; the proxy pushes back.
- 38b / 42b PENDING (phase 5). car_props rule 40 PENDING (2B2). Devlog: not written by this role.
- The probe-skip diagnostic log line in `URJMovement::CarProbe` (first 40 skipped hits per process) stays for 2B2.
- car_props bot bug (found on the render, after the gate; not fixed so the tested build stays the committed one): after the bus pass
  its last step `case 22` goes back to `Next(23)` instead of an end step, so the car re-accelerates along the bus lane and brakes
  again until the quit (30-40 s); every rule passes on those rows. Fix: `Next(24)` (2B2, with its next build).
- Not done here: stairs with treads shorter than the wheelbase (3 m treads tested); the 45 deg city-kerb crossing stops 0.7 m past the
  kerb (the 4 m sidewalk), so the rear axle never climbs it in car_kerbs (it does in car_steps).

## How to resume / re-check
- Build `Tools/ue/build_editor.sh <tag>`; content `Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/assign_prop_solid.py <tag>`
  (re-runnable: changes nothing when already assigned).
- [W] spots: `python3 Tools/lambo/pick_2b1_spots.py --json Tools/lambo/pick_2b1_spots.json`.
- Whole chain (car suite + model checks, renders of car_ramp_jump / car_kerbs / car_props, rule J): `Saved/RJTest/l2b1/gate.sh <prefix>`
  (logs `Saved/RJTest/l2b1/<prefix>_*.log`, done marker `<prefix>.done`).

## Commits
- 5e170bb Lambo 2B1 (code, Config, the 12 L_World cell actors' profiles, tools, rules, docs); this file's commit id line: the next commit.
