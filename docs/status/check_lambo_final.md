# check_lambo_final: the independent check of the finished Lamborghini (Lambo finish round, wave 3, role "check", Opus)

Started Mon 2026-11-30 15:58. Brief: `docs/briefs/lambo_finish/check.md` (+ BASE.md, PLAN.md).
**Commit checked: HEAD bdc14c9** (code + tests = 4798682 + 1f66694, car content = 7f00ca5; bdc14c9 = the check brief only).
HEAD moved during the check to 92ece4e with devlog / brief commits and 30110f8 (Tools/ue/run_game.sh + ue_hidden.sh add -nosound,
JC's P69); `git diff --stat 4798682 HEAD -- Source Config Content Tools/test` is empty: every run here is on that code and content.
Evidence: `~/MiamiBlueTransformer/12_game/check_final/`. Writes only this file + that folder. Read-only on code / content.

## Verdict: FAIL (overall)
| # | check | verdict | key numbers / evidence |
|---|---|---|---|
| 1 | gates at HEAD | build PASS; rule J PASS; car suite 0 FAIL but 75 PENDING (never a pass) | build chk_b1 rc 0 (16:00); rule J 58/58 identical (golden exit 0), jet rule FAIL rows 0; jetdef 5/5 identical; the whole car suite (66 items, 16:45-17:11): rules_car 1585 results 0 FAIL / 75 PENDING, base rules 0 FAIL. PENDING: 52 x 42b (stale "phase 5"), 14 x 40 / 40r (the proxy's crashes: judged on the real car, pass), 6 x 38b tyre smoke (never built: failure 3), car_water's auto-unfold (proxy only; on the real car it is missing: failure 6), 35a / 35v on the 0.4 m/s roll (`check_final/gate/`) |
| 2 | rendered runs + 4.4 | **FAIL** | the 4.4 checks pass on solid overlap, touchdown, sparks, speed, camera framing, crash strip, rim strobing, dip; FAIL: the unfold freezes the rims (rule 35), the unfold camera steps 17.5-17.8 cm/frame (literal 39), 3 of the listed scenarios do not exist (car_fold_walk_L, car_fold_air, car_first_minutes; substitutes run) |
| 3 | JC's words | **FAIL** on "natural" / "nothing pops" (the fold / unfold middle); every other phrase PASS | table below |
| 4 | held-input probe | PASS with findings | car robot: probe_kb / probe_pad / turns / stick_wiggle / reversal / side_hold / corner90 0 FAIL, renders clean; car: launch, drift, guns, switch; landings on the car robot: a 31 deg facing snap (low) |
| 5 | sound (rule 42) | PASS with notes | every fold / lock / unfold / unfold_lock / touchdown cue; gear_shift = gear changes (4 / 12 / 3 / 6, none < 0.35 s); squeal only with slip > 8 deg; no jet_* key; parked pawn silent (41e); V12 median 0.0-0.2 % off the model on the ground; in the air after a fold the sound holds 3800 rpm vs the model's 1000 |
| 6 | look (5.4) | **FAIL** (car grey box) / robot PASS | car front sat 0.72 vs 0.99, V -16 %, spread +32 %; car side spread +30 %; robot both views PASS; street >= 70 %; lamps on |
| 7 | performance (5.5) | **not concluded (FAIL by default)** | L_Test scenes p95 12.5-13.9 / p99 13.7-15.2 ms PASS; L_World roof scene p95 17.9 ms (the jet 19.3 on the same scene): the machine was not idle (JC recording) |

## Failures, by severity (each with a repro a repair agent can act on)
Renders: `Tools/ue/run_game.sh <tag> render "-ini:Engine:[/Script/EngineSettings.GameMapsSettings]:GameDefaultMap=/Game/RobotJet/Maps/L_Test.L_Test"
-rjbot=<scenario> -rjlog=<tag>.csv -rjquit=<s> -rjshots=<tag> -rjshotevery=0.0167 -rjchar=car` (my wrapper `check_final/render_one.sh`).
1. **MEDIUM - the fold's / unfold's middle looks like a torn car (JC: "natural", "nothing pops").** Stage 34 alone (a grey exposed
   chassis / engine bay with pale parts and dark door frames) and the 34+32 overlap (the car body with torn grey / white chunks through
   its engine cover) are on screen 5-9 frames per transform, centre screen, full size, from the chase camera. Repro: car_fold_run_L
   every frame, t 6.60-6.70 (`sheets/foldL_everyframe_mid.jpg`); car_fold_run_R (pad) unfold at 16 m/s t 11.90-12.03
   (`unfoldR16_swaps.jpg`); the same at every speed (`unfoldL38_4x4.jpg` 10.13-10.20, `unfold97_4x4.jpg` 3.00-3.07). D67 left this to
   the in-game look: JC would notice it.
2. **MEDIUM - the wheels freeze through the unfold (spec 2.7 / rule 35: "The spin KEEPS running through an unfold").** On the unfold's
   first frame the runtime spin and the spin-blur rims stop (RJCarCharacter.cpp:726 FillWheelPose returns outside Drive; CSV wheel_w 0,
   wheel_blur 0, the uncapped angle frozen) while the car still rolls 0.27 s (11 m at 40 m/s); from the side the sharp rims stand still.
   Repro: car_unfold_40 with `-rjdbgcam=90,1100,-4`, every frame, t 2.733-3.00 (`unfold40_side_wheelzoom.jpg`,
   `renders/unfold40_side_rimdiff.txt`). Hidden from the default chase camera (tyre treads face it), visible from side angles.
   Untested: rules_car.py skips its Drive gate for car_fold_* / car_unfold_* / car_cycle (4798682) and no rule reads the unfold rim.
3. **MEDIUM - no tyre smoke (rule 38 "smoke + squeal while slip > 8 deg"; 5.5 "a drift with tyre smoke").** Nothing in Source/ emits it;
   rules_car reports 38b and 42b as stale "PENDING ... phase 5" on every real-car run (PENDING never passes). Repro: car_drift_L on
   -rjchar=car, t 2.1-3.7 (slip 15-20 deg; `drift_L.jpg`). The squeal itself is right.
4. **MEDIUM - the crash camera whips 414 deg/s after a big drop (rule 27 (i), spec 39 <= 45 deg/s after a crash).** Repro: the jet's
   first_minutes on `-rjchar=car` (map W, quit 55): the car robot runs off the L_World tower roof, air-folds, falls 240 m nose-down, drop
   crash at t 27.18; CSV 27.70 -> 27.80: cam yaw 94 -> 178 deg, pitch -12 -> +15, distance 13.5 -> 6.2 m (`renders/chkr_first_minutes*`).
   The suite's car_crash_drop does not reach this case.
5. **MEDIUM - the spec's scenarios car_fold_walk_L / _R, car_fold_air, car_probe_pad / _kb, car_first_minutes, car_topspeed_hold,
   car_gap do not exist** (grep Source/ for the names); their gates (4.5) never ran as specified. Substitutes here (the jet's street_folds,
   ledge_fold, probe_kb / _pad, first_minutes, landings, car_water on -rjchar=car) found items 4, 6 and 9.
6. **MEDIUM - water (A18, default "auto-unfold"): the real car never auto-unfolds; deep water stops it dead.** car_water runs only on
   the proxy in suite_car.txt. On the real car (`RJ_BASE_RULES=check_rules_car.py RJ_RULES=rules_car.py Tools/test/run_scenarios.sh
   chkw car_water:34:W:car`, `check_final/gate/chkw_car_water_car_rules_car.txt`): car_unfold_req at 0.61 / 0.62 m (t 3.18 / 9.83),
   the car stays in Drive, is pushed back and stops from 33.5 m/s in 0.03 s (~110 g), then reverses out; "water:unfold PENDING";
   RJCarCharacter.cpp:1252 "phase 4 builds the auto-unfold (A_UnfoldRun); until then the deep water pushes back in both modes". The
   instant stop also leaves the V12 22.8 % above the model 0.3 s later (42e FAIL on this run).
7. **LOW - test changes that make a number pass.** (d) rule 39t subtracts the body's own height step: the unfold camera's own step is
   17.5-17.8 cm/frame on every unfold (fold_run_L t 10.083 / 23.683; cycle 17.05) against spec 39's 15 cm, which 3.3 sizes the blend
   for; no visible snap on the renders. (b) rule 24's "down" band is x s as 4.1 says, but 4.1 also scales the 25 cm slide limit to
   15.3 cm, which rules_p46_anim_car.py / check_rules_car.py keep at 25: with it car_enemies t 0.75-0.90 (16 cm, a walk start) fails.
   Rule 17's 50 cm is unscaled too (car stick_wiggle 24 cm passes either way). (e) the Drive-gate skip of item 2. 42e passes with
   "0 steady rows" on car_fold_run_L (vacuous).
8. **LOW - look 5.4 grey box, car**: front sat 0.716 vs 0.985, V50 0.722 vs 0.855 (-16 %), spread 0.514 vs 0.388 (+32 %); side
   spread 0.510 vs 0.392 (+30 %). Repro: `check_final/look_runs.sh` (L_CarLook, LookStart, hold, 1920x1080) + `look_measure.py`.
9. **LOW - car robot landing next to a wall: the body twists 31 deg in one frame at the touchdown** (rule 13; the jet passes the same
   case). Repro: the jet's `landings` on -rjchar=car, case 7 (t 38.50 headless, 39.18 rendered; `landings_pops.jpg`). Same run: the
   heavy landings' foot_l 86 cm one-frame jump (rule 23, t 20.58 / 24.98; hidden by the low camera) and A_LandRoll -> A_Run +2.8 cm
   (rule 8, t 31.95; not visible).
10. **LOW - switch camera**: car -> jet opens on a cropped close-up of the jet and pulls back over 0.4 s, jet -> car pushes in
   (`switch_blend.jpg`, car_switch t 3.07-3.43 / 7.28-7.67). As specified (3.3); recommend a cut on the dip's black frame.
11. **LOW - the car guns' muzzle flashes do not show from the chase camera** (car_enemies t 41.6-57.6, `enemies_muzzle_zoom.jpg`).
12. **LOW - performance not concluded**: the L_World roof scene p95 17.9 ms at 1440p (the jet 19.3 on the same scene) on a busy
   machine; L_Test scenes pass. Owed: an idle-machine run (perf_runs.sh) and `stat streaming` (5.5).
13. Notes for JC (not failures): the jet's jump is 26 cm lower (centroid rise 283 / 288 cm, air 1.52 / 1.43 s at HEAD); a high air fold
    (240 m) dives nose-first showing the black underbody for ~6 s (`ledge_fold_fall.jpg`); the rims are flat dark discs at every speed
    above ~1.2 m/s (k_spokes 40 fallback); rule 8's walk-start margin is 0.09 cm in a rendered car_switch (+1.91 of 2.0).

## The builders' test changes, judged
| change | verdict | why |
|---|---|---|
| (a) rule 27 (g): the car's head row against the torso's back surface (89.8 cm x back.z) | accepted | the car's neck joint is rigid 49.6 cm behind the torso pivot; at HEAD the head rows (-36 / -44 / -46 cm) also pass the jet's old -50 cm |
| (b) rule 24: the "down" band 12 x s on car rows | **half applied: FAIL** | 4.1 scales the band AND the 25 cm limit; the limit stayed 25 (car_enemies 16 cm > 15.3) |
| (c) 42e / 42k read the def from the game log (N/A on DA_CarProxy) | accepted | the proxy has no V12 or car cues; a missing log line counts as the real car (strict) |
| (d) 39t: the camera height step beyond the body's own step | **FAIL** | turns the unfold's 17.5-17.8 cm/frame camera step (spec 39: 15; 3.3 sizes the blend for it) into a pass |
| (e) rules_car.py skips its Drive gate on car_fold_* / car_unfold_* / car_cycle / car_jump / melee_combo | **FAIL** | hides rule 35's unfold clause (failure 2); 34 / 36 / 37 / 39 drive checks run on the real car only via car_launch / car_drift_L / car_ramp_jump |
| rule 29's gaps +-8 cm after the fold's touchdown (spec +-3) | not decisive | measured 0.0 cm on all four wheels for 0.25 s after every touchdown |
| rule 44 judged on D57 (take-off -> car alone <= 0.65 s) | accepted | D57 is binding (BASE); measured 0.55 s, the switch 0.65 s; the literal 4.3 reading (fold_start -> Drive 0.5 s) would be 0.65 s |

## Check 3: JC's words one by one (rendered runs, chase camera, real-speed frame sequences)
| JC's words | verdict | evidence (my renders) |
|---|---|---|
| P58 "running transformation in stride", robot -> car while sprinting | PASS | fold from the run at 16.03 m/s at the push foot (fold_run_L/R) and at any stride phase (street_folds: take-off 0.12-0.32 s after the press); `foldL_4x4.jpg`, `street_fold1.jpg` |
| P58 "the car rolls on" | PASS | 16.03 -> 16.03 m/s at every touchdown (fold_run_L/R, cycle x3, street_folds x3) |
| P58 "car -> robot while rolling, the robot lands running" | PASS | unfold at 15-16 m/s: the robot strikes running and runs on at the car's speed (`unfoldR16_4x4.jpg`); above 1.1 x run: roll chain, then running (J3: `unfoldL38_roll.jpg`, `unfold97_4x4.jpg`) |
| P61 "a quick running stride, a jump when the last foot leaves the ground" | PASS | take-off = the push foot's toe-off (takeoff event), 0.17 s after a push-foot press |
| P61 "a quick tug of the legs and arms like the jet" | PASS | feet from -108 cm to above the body point within 0.10-0.13 s, hands +82 -> +134 cm within 0.23 s (p46f) |
| P61 "legs tucked up, not running" | PASS (numbers) | feet +17..+118 cm above the body point for the whole air phase; from behind the legs read as a dark mass under the torso, never a stride |
| P61 "the fold done in the air" / "by the time the Lamborghini hits the ground the animation should be over" | PASS | car alone 0.55 s, switch 0.65 s, touchdown 1.30 s after the take-off |
| P61 "falling from about 10 feet" | PASS | car centroid 380.6 -> 49.5 cm (3.31 m = 10.9 ft), landing vz 7.83 m/s, the car level |
| P61 "lands ... sparks flying", "continuing" | PASS | dust burst + sparks 7.53-7.80 (`foldL_touchdown.jpg`), rolling on |
| P61 "it should happen really fast" | PASS | 0.55 s take-off -> car (the jet's fold is 0.5 s) |
| P61 "natural" / P40-48 "nothing pops" | **FAIL (look)** | the middle of every fold and unfold: ~5-9 frames of a grey exposed chassis and a torn-looking car (34 and 34+32 overlap, `foldL_everyframe_mid.jpg`, `unfoldR16_swaps.jpg`); JC will notice it at real speed (centre screen, full size) |
| P40-48 "normal third-person feel", "no body sway" | PASS | probe_kb / probe_pad / turns / stick_wiggle on the car robot: lean 0.0, head offset 24 cm; `probe_kb.jpg` |
| P40-48 "physics that makes sense" | PASS with notes | ballistic fold arc, speed kept; crashes grow 30 -> 60 -> 97 (`crash_strip.jpg`); a 240 m air fold dives nose-first showing the underbody (`ledge_fold_fall.jpg`) |
| P40-48 "high-calibre gunshots, bullet-on-metal hits" | PASS (cues) / note | blaster_fire + bullet_hit_metal on every robot hit, the car guns' jet gun keys; the car guns' muzzle flashes are not seen from the chase camera (`enemies_muzzle_zoom.jpg`) |

## Log
- 15:58 start; HEAD bdc14c9 on `lambo`; disk 23 GB free.
- 16:00 HEAD moved to 1a25c89 / 770769c / 0e76f9a: the lead's devlog only (`git diff --stat bdc14c9 HEAD` = docs/devlog/* only);
  Source / Config / Content / Tools unchanged since 4798682 / 7f00ca5; working tree clean in Source, Config, Content.
- 16:00 build `chk_b1` at HEAD: rc 0 (UBT recompiled the 3 unity blobs: tf_b17 had compiled the then-uncommitted files singly
  (adaptive unity); no source file is newer than tf_b17's build).
- 16:00 gate `chk` started (my wrapper `check_final/run_gate.sh` = gate_tf.sh's steps, reports in `check_final/gate/`).
- Scenarios the brief / spec 4.5 name that do NOT exist in the C++ (grep of Source/ for the names; `RJGameModeBotsCar*.cpp`):
  car_fold_walk_L / _R, car_fold_air, car_probe_pad / car_probe_kb, car_first_minutes, car_topspeed_hold, car_gap. Substitutes
  used here: the jet's probe_pad / probe_kb robot part, street_folds, ledge_fold, standstill, turns, landings on `-rjchar=car`.
- 16:18 lead: JC's P69 (silent runs). Commit 30110f8 (Tools/ue/run_game.sh + ue_hidden.sh add `-nosound`; only those two files;
  Source / Config / Content / Tools/test unchanged since 4798682). **My render runs launched before 16:18 had sound** (chkr_fold_run_L
  16:02, chkr_car_fold_run_R, _unfold_15, _unfold_97, _unfold_air, _unfold_40_side, _drift_L, and chkr_car_cycle launched 16:16:10,
  left to finish); every later launch is silent (`-nosound`). Sound checks read the CSV / cue logs only, never the speakers.
- 16:40 rule J done (58/58 identical); 16:45 jetdef 5/5 identical; 17:11 the whole car suite done (66 items, 0 FAIL, 75 PENDING);
  17:12 car_water on the real car (headless) -> failure 6. 16:59-17:05 perf runs (car_enemies, first_minutes W, car_unfold_40, the
  jet's first_minutes as the reference). ~41 contact sheets / crops read in all. Every frame folder of mine deleted after reading.
- Tooling note: rules_car.py keys its per-scenario logic on the FILE NAME (`'car_fold_' in scen` etc.), so a rendered CSV must keep
  the scenario name in its tag (my first tag `chkr_fold_run_L` gave a false `drive` FAIL; re-run as `chkr_car_fold_run_L`: 0 FAIL).

## Rendered runs (1280x720, every 2nd frame, hidden; `check_final/renders/`, sheets in `check_final/sheets/`)
### chkr_car_fold_run_L (16:02-16:04; keyboard; folds at 6.0 s and 19.6 s, unfolds at 37.9 m/s)
Timeline (my `tf_report.py`, `renders/chkr_fold_run_L_timeline.txt`): press 6.000 at 16.03 m/s -> take-off / fold_start 6.167 ->
43+34 6.600 -> 34 alone 6.633-6.667 -> 34+32 6.683 -> car alone 6.717 (0.55 s after take-off) -> switch / Drive 6.817 (0.65 s) ->
touchdown 7.467 (air 1.30 s; car centroid apex 380.6 cm -> 49.5 cm = 3.31 m (10.9 ft) fall; landing vz 7.83 m/s); speed 16.03 ->
16.03 at the touchdown (car_fold_land 16.03:16.03), 16.08 on the row; gaps 0.0 cm all 4 wheels in the first 0.25 s, travel peaks
10.9 cm of the 12 cm stop. Legs (p46f world feet vs body): push foot -108 cm at take-off, -9 / +11 cm at +0.10 s, +17..+118 cm (ABOVE
the body point) 6.30-6.83: tucked within 0.1-0.13 s, never a stride. Hands +82 -> +123..+134 cm at +0.17-0.23 s (the tug).
Unfold at 37.9 m/s: unfold_start 9.883, 34+32 10.117, 34 10.133-10.200, 43+34 10.217, 43 + unfold_lock 10.233, A_LandRoll 10.717,
rolls to 16.03 m/s, A_Run 12.617; run-hold to 14.617.
Sheets: `foldL_4x4.jpg`, `foldL_swaps.jpg`, `foldL_touchdown.jpg`, `unfoldL38_4x4.jpg`, `unfoldL38_roll.jpg`. Seen:
- the fold from the chase camera: stride, take-off, the arms pulled up, legs tucked behind / under the body (from behind they read
  as a dark mass under the torso, never a stride), the car complete at 6.73 with its two scissor doors still up as dark spikes until
  ~6.80, the car falls level, the shadow far below, the camera keeps it centred.
- touchdown: a dust burst at 7.47-7.50, sparks spraying back from under the car 7.53-7.80 with debris; rolling on at 58-59 km/h.
- **the fold's middle (6.60-6.70, ~6 frames at 60 fps)**: a jumble of blue panels and dark parts (43+34), then stage 34 alone = a
  GREY exposed chassis with an engine-like pale part, dark frames standing up and blurred dark plates; 34+32 shows the car body
  with torn grey interior chunks over its engine cover. The unfold's middle (10.13-10.20) shows the same grey chassis.
- camera (literal spec 39: step <= 6 deg, height step <= 15 cm per frame): fold worst turn 0.44 deg, worst cam_z step 13.0 cm
  (the fall); **unfold worst cam_z step 17.8 cm/frame** (t 10.083 and 23.683; the body's own step 16.4) -> over the literal 15 cm.
- rules_car.py on this rendered CSV: 0 FAIL, but 42e reads "0 steady rows" (a vacuous pass on this run).
- The CSV's wheel columns go to 0 on the unfold's first frame (wheel_w 0, wheel_step_deg 0, wheel_blur 0, uncapped angle frozen)
  while the car stage alone is still shown rolling for 0.27 s (9.850-10.100 at 37.9 m/s): FillWheelPose returns outside Drive
  (RJCarCharacter.cpp:726), so the shown rim is the clip's own wheel keys; checked on a side render (chkr_car_unfold_40_side).
- chkr_car_fold_run_L_ef (the same fold, EVERY frame; `foldL_everyframe_mid.jpg` 6.52-6.77): 43 compressing (dark legs) ->
  6.60 43+34 (34 dithered 0.64) -> 6.62 both solid -> 6.63-6.67 stage 34 alone: grey door frames standing up, a grey engine bay
  with pale parts -> 6.68 the car body dithered in over it -> 6.70 both solid = the car with torn grey / white chunks through the
  engine cover -> 6.72-6.77 the clean car, doors closing as thin dark spikes. The grey / torn look lasts 6.62-6.70 = 5 frames
  (0.08 s) + 2 dithered frames, centre screen at full size. Frame scans of the fold start, the switch and the touchdown show no
  one-frame jump besides the landing's camera-shake blur at 7.47.
### chkr_car_fold_run_R (pad: cruise-hold, run-hold) and chkr_car_unfold_15 / _97
- fold_run_R: fold at 16.03 (5.70 press, take-off 5.85, car alone 6.417 = +0.57 s, switch 6.50 = +0.65, touchdown 7.150, 16.03 ->
  16.03); cruise-hold 3.0 s at 16.03 m/s; unfold at 16.02 m/s: foot strike 12.767, A_Run 13.25, run-hold 2.0 s at 16.02 m/s
  (lands running at the car's speed). rules_car 0 FAIL. Sheets `unfoldR16_4x4.jpg`, `unfoldR16_swaps.jpg`: the kick-up, scissor
  doors up, **34+32 (11.90) = the car body with torn grey interior chunks through its engine cover, 34 (11.93-12.00) = the grey
  exposed chassis / engine bay with dark frames up, 43+34 (12.03) smeared**, robot folded 12.07, legs down into a stride, lands
  running 12.4-12.8 with dust. ~5 shots = 0.15 s of grey "torn car" in the centre of the screen.
- unfold_15: 15.06 m/s held through the unfold and the run-hold, both cases (stick centred, stick X 0.6); rules 0 FAIL; the body
  in frame on every frame after the placement (inframe.py). unfold_97: roll chain 3.60-6.68 s (8 contacts), A_Run at 6.683 =
  3.97 s after the press (spec's estimate ~2.2 s); `unfold97_4x4.jpg`: the car small in the frame at 349 km/h, the robot runs in
  the air, dives, cartwheels with sparks, gets up running. rules 0 FAIL.
### chkr_car_unfold_air (ramp apex at 40 m/s; 12 m roof edge at 20 m/s)
- A_UnfoldFall 0.55 s to the reach (unfold_lock), A_FallPose, landing roll, run at 8.83 / 15.57; `unfold_air_4x4.jpg`: the unfold
  in the air (car -> grey in-between -> robot), the fall in a running pose, the roll; the body in frame throughout. rules 0 FAIL.
  Camera at the two landings: cam_z step 21.1 / 24.0 cm in one frame (the robot's landing camera, outside the tf-cam window).
### chkr_car_unfold_40_side (-rjdbgcam=90,1100,-4, every frame; case 0 only, so its rules show "scenario incomplete")
- `unfold40_side_rims.jpg`, `unfold40_side_wheelzoom.jpg`, `unfold40_side_seq.jpg`, `renders/unfold40_side_rimdiff.txt`:
  in Drive the wheels are the dark spin-blur discs; **on the unfold's first frame (t 2.733) the whole car is smeared along its
  travel for ONE frame** (2.72 and 2.75 sharp); from 2.75 the blur discs are gone and the SHARP rims show a static pattern
  (frame-to-frame rim change 2.4-5.3 grey levels, the same as the blur discs') while the car still rolls at 144 km/h for 0.27 s;
  CSV: wheel_w 0, uncapped angle frozen (FillWheelPose returns outside Drive, RJCarCharacter.cpp:726). Spec 2.7 / rule 35: "The
  spin KEEPS running through an unfold ... no frame where the shown rim slows below 50 % of its rolling rate" -> FAIL; untested
  because rules_car.py skips its Drive gate on car_fold_* / car_unfold_* / car_cycle (added in 4798682) and no rule reads the
  unfold's rim.
- From the side the unfold reads well: nose-up kick, scissor doors up, a long flat tangle, the robot pivots upright, lands, rolls.
- chkr_car_unfold_40 (chase, every frame, 2.60-2.90; `unfold40_chase_start.jpg`): the unfold's first frame is SHARP from the chase
  camera (the side view's one-frame smear = the -rjdbgcam rig changing from DbgCamDrive to the base hook, not the game); on that
  frame the HUD swaps from the car gauge to the robot's small speed / AGL text and crosshair. From behind the frozen rims are
  hardly visible (the tyre treads face the camera): the rule-35 fault shows from side angles (the player can orbit the camera).
### chkr_car_drift_L (35 m/s, handbrake 2 s)
- slip up to 20.2 deg; squeal 127 rows, every one with slip > 8 deg (my `rule42_check.py`); 3 gear changes = 3 gear_shift.
- **No tyre smoke at all** in `drift_L.jpg` (2.10-3.73, slip 15-20 deg; grep: no smoke FX in Source/ besides the crash's). rules_car
  reports 38b "PENDING smoke + squeal ... come with 2B / phase 5" and 42b "PENDING car cues ... phase 5" on this real-car run:
  stale PENDING rows, never a pass (spec rule 38: smoke + squeal while slip > 8 deg; 5.5 names "a drift with tyre smoke").
### chkr_car_cycle (3 x: run -> fold at 16.03 -> drive 10 s to 70.5 m/s -> unfold -> roll chain -> run)
- All three cycles identical in timing (fold switch 6.817 / 26.866 / 47.016; unfold at 70.49 m/s; A_Run 20.10 / 40.23 / 60.35);
  12 gear changes = 12 gear_shift cues, none closer than 0.35 s; rules_car 0 FAIL; the body in frame on every frame (the paint
  mask drops < 0.1 % for 0.2 s after each touchdown: the dust cloud, the car visible through it). `cycle_overview.jpg`: the 34+32
  frame again shows the car with torn grey interior and the doors up (6.70); the unfold's first frame (16.83) is sharp in the
  chase view (the side view's one-frame smear is not seen from behind; checked again on an every-frame chase render).
- Camera (literal 39): fold worst cam_z step 13.0 cm, unfold 17.5 cm/frame at 70 m/s (body 15.8): over 15 cm on every unfold.
### Crashes (rendered, chase/crash camera)
- car_crash_30: rules 0 FAIL (40r growth PENDING until 60 / 97 run in the same report); rule 27: touchdown back.z -1.00, limbs
  +86 / +64 / +142 / +147 cm, head -36 cm: passes the transforms' new head reference (-89 cm) AND the jet's old one (>= -50):
  the (g) test change does not decide this case. (f) 0 / 0 frames judged (the short flight is all inside the 0.6 s align window).
- car_crash_60: head -44 cm (new ref -90, old -50: both pass), limbs +86 / +101 / +185 / +157, back-first 41/41. car_crash_97: head
  -46 cm (both pass), limbs +99 / +87 / +154 / +179, back-first 124/124. 40r growth on the three rendered CSVs in one report: apex
  1.04 -> 3.98 -> 9.76 m, air 0.98 -> 1.87 -> 2.90 s, landing 1.84 -> 5.88 -> 12.49 m: PASS (`renders/crash3_rules_car.txt`).
- `crash_strip.jpg` (same time base after the impact): debris + sparks at the wall, the emergency unfold, the back-first flight with
  the limbs trailing up, the landing in dust, the get-up; the fall visibly grows 30 -> 60 -> 97 (the 97 still 6 m up at +2.4 s).
- **Test change (a), rule 27 (g)**: geometrically justified (the car's neck joint is rigid 49.6 cm behind the torso pivot; the back
  surface is the first contact) and, at HEAD, NOT decisive: the head rows -36 / -44 / -46 cm also pass the jet's old -50 cm
  reference (the C++ head-about-the-back fix did the work). Accepted.

### chkr_car_switch (60 s rendered, silent; every dip frame captured)
- rules_car 41a-l all PASS on the rendered CSV: 10 swaps, the 18 probe presses right (stand / run / repeat swap; cooldown, air,
  fold, Drive, unfold, after-unfold, downed, no room denied), 0 rows with both robots, 0 parked ticks, 0 parked cues, hint 5 s,
  car card 5 s, first switch frame 23.6 ms real time (<= 33). `switch_dip_check.py`: all 10 swap frames 100 % dark (mean luma 0.0);
  strips in `renders/switch_dips/`.
- **Switch camera** (`switch_blend.jpg`): car -> jet opens on a giant close-up of the jet robot's back with its head cut off by the
  top edge (3.07-3.13) and pulls back over 0.4 s; jet -> car opens far on a small car robot and pushes in. As specified (3.3), but
  it reads as the camera "breathing" at every switch; JC would notice. Recommendation: cut to the new rig's framing on the dip's
  black frame (both directions).

### chkr_car_enemies (72 s rendered, 4 enemies)
- rules_car 0 FAIL; base rules: 8 PASS, 13 PASS (3.2 deg), 19 PASS (7 shots, 6 melee hits), 23 PASS (spike 15.9 cm foot_r t 2.77),
  24 PASS under the jet's 25 cm but **16 cm at t 0.75-0.90 (walk start after the placement) > 25 x s = 15.3 cm** (spec 4.1 scales
  this limit; check_rules_car / rules_p46_anim_car keep 25 cm for car rows).
- Cues: the car robot's blaster 7 x blaster_fire + 7 x bullet_hit_metal (the hits on the 8 m robot), 6 punches (punch_whoosh /
  punch_hit), the car's gun bursts end in jet_guns_tail (9; the jet's gun keys by design, A9 / J18; not a loop).
- `enemies_punch_guns.jpg`: the 5 m robot's combo lands at the 8 m robot's hips with hit flashes; the 8 m fighter punches down on
  it (sparks). `enemies_muzzle_zoom.jpg`: during the car's 1 s gun bursts **no muzzle flash shows at the intakes from the chase
  camera** (one white glow above the front right at 45.70; thin red streaks on the body); the world role's finding 5 stands: from
  behind the player hardly sees his car fire.

### Air fold (the spec's car_fold_air does not exist; the jet's ledge_fold on -rjchar=car: run off L_Test's 240 m tower roof)
- Fall 6.80 -> press 0.6 s later -> A_FoldDrive_L entered at clip_t 0.350 = fold_start (no airborne Fold frame before it) with
  fold_air -> car alone +0.45 s -> Drive (lock_air) +0.67 s at 17.53 m/s; then a 240 m fall in Drive (6.8 s, vz -40 m/s) and the
  drop crash at the bottom (crash_impact, A_UnfoldFall) = A7 as specified. rules_car's 14 "no car_fold_land within 4 s" is the
  rule's ground-fold window. `ledge_fold_fall.jpg`: **the car dives nose-first and the chase camera sees only its black
  underbody (tail lamps on top) for ~6 s** (paint < 0.1 % of the frame from 9.0 to 14.8 s): odd, but per spec; JC will meet it the
  first time he runs off the tower as the car robot (the jet game's opening move).
- car_fold_walk_L / _R (spec): no such scenario; street_folds (presses at 3.0 / 3.27 / 3.54 s into the run, any stride phase):
  the fold enters A_FoldDrive_R / _L from clip_t 0.009-0.221, runs the clip's stride, takes off 0.12-0.32 s after the press, the same
  fold and landing with sparks (`street_fold1.jpg`); 16.03 -> 16.02-16.03 m/s at every touchdown; base rules 0 FAIL.

### first_minutes on the car robot (the spec's car_first_minutes does not exist; the jet's first_minutes:W on -rjchar=car)
- L_World tower roof, 4 enemies: the roof fight (rules 19 / 25 / 26 pass), run off the roof edge 19.13, air fold 19.70 (fold_air,
  entry at fold_start), Drive 20.37 at 14.6 m/s, a 240 m nose-down fall in Drive, the drop crash at 27.18 (crash_impact, the
  emergency unfold 0.27 s, back-first 8/8), get-up, idle at 31.03 (the jet-only steps after it never run).
- **rule 27 (i) FAIL: "case 0 (terrain, 43 m/s): the crash camera swung 414 deg/s (> 90)"**: CSV 27.70 -> 27.80: cam yaw 94.3 ->
  177.8 deg, pitch -12 -> +15 (looking up), distance 13.5 -> 6.2 m, then it eases back to yaw 120 / pitch -28 by 28.4 (spec 39:
  <= 45 deg/s after a crash). The body stays on the view axis (3-8 deg); the paint mask is < 0.1 % from 28.5 to 30.1 (the robot
  in the dust, the camera 12 m out at -28 deg). The suite's car_crash_drop passes (a different drop).
### car_launch side view (every frame, -rjdbgcam=90,520,-2; the orbit arm stays ~16 m: the car ~240 px wide)
- 0-97 m/s: 6 gear changes = 6 gear_shift cues; V12 median 0.03 %. Rim check at 5 / 20 / 60 / 97 m/s (`launch_rims.jpg`,
  `renders/launch_side_rims.txt`): wheel_step capped 3.15 deg/frame (k = 40 fallback) and the blur rim fully on (1.0) at every
  speed from 5 m/s: the wheels are flat dark discs, no spokes stand still or turn backwards (frame-to-frame change 0.9-2.2 grey
  levels at 5 / 20 m/s) -> rule 35 render check PASS; the rims show no spoke detail at any driving speed.
- car_slow_roll (0.4 m/s, side view; `slow_roll.jpg`, `renders/slow_roll2_tyres.txt`): the side windows read dark; the tyre
  silhouette is stable over 6 s; roundness not resolvable at ~240 px car width (not judged).

### Performance (5.5; `perf_runs.sh`, `perf_stats.py`, `check_final/perf/`)
How: run_game.sh render at RJ_RES=2560x1440, `-rjfree -NoVSync` (no fixed 60 FPS), no screenshots, `-nosound`, the window kept
invisible (alpha 0) as every run here (not frontmost), frame time = the CSV's real_ms, the first 3 s skipped. **The machine was
NOT idle**: JC was screen-recording (EZRecording), WindowServer 21-42 % CPU, Chrome / XProtect / Antigravity busy, load 3.1-4.8
(`perf/*_machine_before.txt`).
| scene | p50 | p95 (<= 16.7) | p99 (<= 25) | max |
|---|---|---|---|---|
| car_enemies (L_Test, 4 enemies, robot fight, fold, 20 s Drive with guns) | 11.1 | 13.9 | 15.2 | 35.1 |
| car_unfold_40 (L_Test; unfold window p95 12.9) | 10.4 | 12.5 | 13.7 | 46.8 |
| first_minutes on L_World as the car robot (tower roof, 4 enemies, air fold, 240 m fall, crash) | 12.2 | **17.9** | 20.3 | 73.3 |
- The city roof scene misses p95 (11.6 % of frames > 16.7 ms). Reference, the JET on the same scene and settings minutes later
  (`perf_jet.sh`, `perf/chkp_first_minutes_jet_stats.txt`): p50 15.8, **p95 19.3**, p99 21.0 ms (roof part, Robot mode: jet p95
  19.2 vs car robot 17.9). The car adds no cost; the L_World roof scene misses the gate for both under today's load (JC
  recording, Meshy Helper 42 %, WindowServer 45 %). An idle-machine measurement is still owed (spec 5.5): not concluded.
- Texture pool / `stat streaming` (5.5) not measured (no console in hidden runs): not checked.

### Jumps (car_jump rendered on the car robot and on the jet, -rjchar=jet)
- Car robot: rules 8 / 22 / 23 / 24 PASS (spike 4.0 cm, worst slide 7.8 cm); standing jump 1.20 s air, centroid rise 1.54 m.
- **Jet at HEAD**: standing jump air 1.517 s, centroid rise 283 cm; running jump 1.433 s, 288 cm (= the transforms' numbers);
  rule 23 PASS (spike 4.6 cm). At the take-off the world body stays level for ~6 frames while the capsule rises (no body jump in
  world space); the trailing leg swings into the fall pose over 4-6 frames (68-129 cm per frame in capsule space, motion-blurred).
  `jet_jump_takeoff.jpg`: a normal game jump, no one-frame snap of the body. I cannot compare with the old jump (no old build:
  read-only role) - the 26 cm lower apex is the transforms' measurement, which JC must be told.
### Held-input probes on the car robot (the jet's on-foot scenarios on -rjchar=car; headless `chkh_*` + rendered probe_kb)
- probe_kb / probe_pad (4 directions x 4 s, circle, reversal, from-rest A / S holds; quit before the jet half): rules 8, 13 (6.8 deg),
  17 (lean 0.0), 23 (spike 9.9-10.2 cm), 24 (worst slide 4.1-4.7 cm) PASS headless and rendered. `probe_kb.jpg` (every 1.5 s of the
  0.3 s shots): normal third-person running in every held direction, no sway, no stuck pose, no wrong-facing body; the camera
  close to the robot in the circle (18.9-20.4).
- stick_wiggle: head lateral max 24 cm (spec 4.1 limit 0.5 m x s = 30.6 cm; the rule still uses 50 cm for car rows), lean 0.0.
- standstill: press from standstill -> dash (walk 3 -> run 10 m/s) -> fold at 13.5 m/s 0.47 s later -> Drive: the dash path works.
- turns / reversal_run / side_hold / corner90_run / melee_running: 0 FAIL. start_stop and analog_bands: rule 16 FAIL from the jet's
  unscaled speed bands (run band 1950 cm/s > the car's 1603): constants, not the car.
- **landings (the jet's 8 drop cases on the car robot)**: rule 23 FAIL foot_l 86 cm in one frame at t 20.583 and 24.983
  (A_LandHeavy; neighbours 36 / 43; spike limit 12), rule 13 FAIL the facing turned 31 deg in one frame at t 38.500 (touchdown at
  20.5 m/s with the wall 28 m ahead, a 1838 deg/s pivot), rule 8 FAIL A_LandRoll -> A_Run t 31.950 +2.8 cm over 2 cm, rule 9 FAIL
  (the jet's 12 m/s thresholds, unscaled: the car's roll at vh 10 m/s is right for x f). The jet passes the same scenario.
  Rendered (`chkr_landings`, the same failures 0.68 s later: 21.267 / 25.666 / 39.183 / 32.633; `landings_pops.jpg`): the heavy
  landing's 86 cm foot pop is NOT visible from the game camera (low and close, the legs below the frame edge and in the dust);
  the 31 deg facing snap at 39.18 shows as an abrupt twist from the upright fall pose (facing the camera) into the sideways dive
  roll within 2 shots; the roll -> run seam at 32.63 looks smooth.

### Look (5.4) - my own captures (`look_runs.sh`: the look role's grey-box levels L_CarLook / L_RobotLook used read-only, 1920x1080;
the street on L_World), my own measure (`look_measure.py`, the 5.2 mask), numbers in `check_final/look/*.txt`, sheets
`look_robot.jpg`, `look_car.jpg`, `look_lamps.jpg`. JC's sheets measured by me = the spec's 5.2 numbers (125,968 / 155,293 px).
| view | sheet hue / sat / V50 / spread | grey box | 5.4 (hue +-4, sat +-0.10, V +-10 %, spread +-25 %) | street |
|---|---|---|---|---|
| robot front | 186.8 / 0.980 / 0.694 / 0.408 | 187.1 / 0.990 / 0.647 / 0.471 | PASS (V -7 %, spread +15 %) | 185.3 / 0.987 / 0.694 (107 % of box) |
| robot side | 186.8 / 0.975 / 0.682 / 0.451 | 187.3 / 0.929 / 0.647 / 0.541 | PASS (V -5 %, spread +20 %) | 186.2 / 1.000 / 0.627 (97 %) |
| car front | 186.7 / 0.985 / 0.855 / 0.388 | 186.5 / 0.716 / 0.722 / 0.514 | **FAIL: sat -0.27, V -16 %, spread +32 %** | 183.2 / 0.894 / 0.812 (112 %) |
| car side | 188.1 / 0.986 / 0.690 / 0.392 | 186.7 / 0.946 / 0.714 / 0.510 | **FAIL: spread +30 %** (hue, sat, V ok) | chase 183.4 / 0.674 / 0.824 |
- No sepia (street hue 183-186). Head lamps (white Y) and tail lamps (red Y) lit in Drive on the street (`look_lamps.jpg`: 325
  bright-red px on the tail crop, 460 near-white px on the front crop). The grey-box car front reads greyer than JC's front view
  (the look role's note: the sheet's front view is lit brighter than its side; one light set cannot match both).

### Thin margin: rule 8 at the car robot's walk start (lead's note)
- My renders: car_switch A_Idle -> A_Walk at t 10.783 **+1.91 cm (limit 2.0)**; car_enemies t 2.83 +1.27; probe_kb +0.56. Every-frame
  render `chkr_car_switch_walk` (`walk_start.jpg`): the centroid's horizontal speed runs 1.66 -> 3.76 m/s in 4 frames while the
  capsule reaches 2.74 (a +37 % overshoot for ~0.1 s, ~5 cm extra), then settles to 2.4-2.5; the body dips ~20 cm over 10 frames
  into the first step. On the render no surge or lurch of the body shows; the frame-to-frame change there is the switch camera's
  pull-back. Passes, but 0.09 cm from the limit in a rendered run (the builders' headless 1.76).

### Sound (my `rule42_check.py` on the rendered CSVs so far)
- Every fold: fold_ground at the take-off, lock_ground at the switch, car_fold_land at the touchdown; every unfold: unfold +
  unfold_lock (air: unfold + unfold_lock at the reach). No jet_* key in any cue column / cue log; one player-side cue owner.
- V12 vs the model on steady ground rows: median 0.00-0.06 %, worst 2.5 % (drift). In the AIR after a fold the model reads
  1000 rpm (idle) while the sound sits on the launch floor 3800 rpm (W held), then jumps with the model to 5770 at the touchdown
  (fold_run_L 6.85-7.50): minor, sounds like the engine taking load at the landing.
- Jet loops on car runs: the player's loops are not in the cue log (only enemies' loops are, RJAudioComponent.cpp:323-336); by code
  ARJCarCharacter::TickVehicleLoops always returns true, so the base TickLoops sets jet_afterburner / jet_roar / jet_roar_bright /
  jet_idle / turbine_whine to 0 on the car (RJCharacter.cpp:1363-1405), and the car's cue asset maps them to silence (sound role).
  The car guns end their bursts with the jet's jet_guns_tail (an event key, A9 / J18, not a loop).
- car_launch (rendered): 6 gear changes = 6 gear_shift; car_cycle 12 = 12; car_drift_L 3 = 3; fold_run_L 4 = 4; none < 0.35 s.

## Re-run (my tools in `~/MiamiBlueTransformer/12_game/check_final/`)
    run_gate.sh <prefix> [jet|car|all]                     # = Tools/test/gate_tf.sh's steps, reports in gate/
    render_one.sh <tag> <scenario> <quit> <T|W|X> <char> <every> [extra args]   # hidden render + MP4 + rules (frames kept: delete)
    queue.sh "<render_one args>" ...                        # one render at a time, stops below 16 GB
    tf_report.py <csv>        # timeline: modes, stages + fades, transform events / cues, camera steps, centroid steps, touchdown gaps
    rule42_check.py <csv>...  # transform cues, V12 vs the model, gear_shift vs gear changes, squeal vs slip, jet keys, cue owners
    sheet.py win|at <frames> <csv> <out.jpg> ...  # labelled contact sheets (<= 1600 px); crash_strip.py; inframe.py; look_measure.py
    crash27_detail.py <csv>   # rule 27 (f) / (g) per case, the head row judged both ways
    perf_runs.sh / perf_jet.sh + perf_stats.py               # 2560x1440, -rjfree -NoVSync, real_ms percentiles
    look_runs.sh                                              # grey box (L_CarLook / L_RobotLook), street, lamps at 1920x1080
Every frame folder I made is deleted; MP4s of every render are in `check_final/renders/`.
