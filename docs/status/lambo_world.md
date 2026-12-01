# lambo_world: both transformers in one session, the car in the world's fights (Lambo finish round, wave 1, role "world")

Started Mon 2026-11-30 ~10:10. Brief: `docs/briefs/lambo_finish/BASE.md`, `PLAN.md`; SPEC_LAMBO 0.3 (A4, A5, A7/A17, A9, A15, A19),
3.3 (switch camera blend), 3.8, 3.9, 4.5 (car_switch, car_first_launch, car_enemies, car_guns, car_ram_*, car_crash_*), rule 41.
Owns (wave 1): `Source/**`, `Config/*.ini`, `Tools/test/**`, the "Lambo finish" section of `docs/build/cpp_interfaces.md`.
The transforms agent takes the C++ over after this role's final commit (see "Hand-over" at the end).

## Status
- [x] 0. baseline on HEAD e4f217d: rule J 58/58 identical + 0 FAIL (wj0); the car suite on the REAL car (wc0): 118 FAIL, all
      test-harness (35b/35p/35d read the left wheel's radius for the right wheels; 40b/40d used the jet's crash caps)
- [x] 1. character switch (A5 / A15 / A19), the switch camera (3.3), the switch cues (sound's keys, both directions)
- [x] 2. car guns (A9) + the hit jolt
- [x] 3. enemies vs the car (B7): no melee on Drive, the car aim point + lead, the car hitbox, the melee height match
- [x] 4. the car crash on real art (the robot's quick-unfold crash from the movement's launch)
- [x] 5. gate + rendered runs (numbers below)
- [x] 6. cpp_interfaces.md "Lambo finish" section, final commit

## What was built (details: docs/build/cpp_interfaces.md, "Lambo finish")
- Switch: Tab / pad D-pad Up, on foot on the ground only (deny: air, transform, vehicle, downed, dead, cooldown 1.0 s after a switch
  or a transform, no room for the other capsule); a 0.2 s dip, the swap on its first black frame; same place / yaw, speed clamped to the
  new run speed, HP copied; Possess + a 0.4 s cubic camera blend from the view the player saw (an ACameraActor holds it: a hidden parked
  pawn as the source gave a view from inside the new robot); the parked pawn hidden, no collision, MOVE_None, ticks off, loops stopped,
  look lights off; the second pawn warms (textures, shaders) behind the spawn fade; `URJUserSettings::Character`; start: -rjchar >
  saved > first launch = car robot at DA_Car.StreetStart > jet; hint 5 s at spawn and after each switch; car card 5 s after the first
  fold. Cues: `char_switch` / `deny` at 1.0 from DA_AudioCues_Car in BOTH directions (`URJAudioComponent::PlayCueFrom`), fallbacks
  ack_unfold 0.8 / ack_fold 0.5 when the key is missing.
- Car guns from CarGun_L/_R (the intakes), the jet's gun numbers / cues; hits jolt MeshPivot (<= 1.5 deg, 0.15 s), never the TORSO kick.
- Enemies vs the car: never punch a Drive target (shoot it), aim at the car hitbox centre led by its velocity; the car hitbox from
  DA_Car. Melee between the 8 m enemies and the 5 m car robot: the torso leans FORWARD into the punch (bigger: down onto the smaller
  chest, <= 40 deg; smaller: into the bigger robot's hips, 30 deg), the arrival distance x r (smaller) / x r^2 (bigger), the bigger
  robot's fallback sphere at its arrival (ahead x r^2, radius x r) on the target's chest, no combo on a downed robot of another height.
  Jet vs jet: the old path (no def, equal capsules).
- The car crash with the robot's clips: `BeginCarRobotCrash` (the movement's launch into the jet's crash law with the car's constants
  + A17), starting from the body's attitude as shown (a nose-down drop's 49 deg: no snap, rule 13), the crash contact logged
  (`car_hit:2`), the drop crash's frame guarded; the proxy tumble kept. A17 per 3.9 ("the jet's 15 m/s upward cap applies only above
  that"): the jet law's bounce capped by the pawn's own cap (car x f: 11.73 m/s), the dig-in launch 0.15 |v_n| only by the jet's
  15 m/s (it was capped at 11.73: 97 m/s flew 2.40 s, growth x1.29 < x1.3; now 2.90 s); the proxy (both caps 15) bit for bit.
- Tests: `rules_car_world.py` (41 a-l, 19f, a9, b7, a15, 40r + growth), `check_rules_car.py` (the jet's rules on car runs: rule 23's
  loco-weight step 0.101 / f on car rows; PENDING never pass: rule 6 on the stand-in crash unfold, rule 22 on a car fall with no
  A_Fall* clip, rule 27 g/h on A_LandRoll), `rules_p47_crash_car.py`, `switch_dip_check.py`, `render_world.sh`, `suite_car.txt`.

## Answers to the lead
- Melee acquisition at 10 m (moves' finding): BY DESIGN, not a bug: the car's MeleeMagnetRange is x s (tuning_table.py "P L": 1200 ->
  734 cm), so a car robot finds no target at 10 m. `melee_combo` / `melee_running` now scale their punch distance by the pawn's
  MeleeMagnetRange / the CDO's (jet x 1.0 exactly): car melee_combo at 6.1 m = 3 hits, the dummy knocked down (ws6).
- The melee lean was wrong-signed until b11 (TorsoKick.X + is forward / down; it leaned the 8 m enemy BACK: its fists 6-7 m up over the
  car robot); fixed with the measured fist positions (melee_fist tokens now carry dh / fist ahead / fist up / side).

## Gate (b21 = the final C++, this commit's tree)
- Rule J on b21: the 58 jet scenarios + golden 58/58 identical, rules 0 FAIL (lwg4); the -rjchar=jetdef subset 5/5 identical.
  (The melee_fist token is logged only between robots of different heights: in b17 it also logged on any def and the jetdef
  first_minutes' 3 punches would have differed.)
- Car suite, complete on b20 (lwg3, 51 items; b21 only changes the crash frame's pivot): rules_car 0 FAIL / 68 PENDING (42b car
  cues, 40r on the proxy); jet rules on car runs 7 FAIL rows, all other roles' content (findings 3, 4 and 8 below): car_switch rule 8,
  car_enemies rules 8 + 23, car_crash_30 / 60 / 97 / angle_60 rule 27 ((g) limbs; (f) since the 12:46 re-import). PENDING by design:
  rule 6 on the stand-in crash unfold. b21 re-runs: the 5 real-car crash cases (ws14: rules_car 0 FAIL, 40r growth apex 1.04 -> 3.98 ->
  9.76 m, air 0.98 -> 1.87 -> 2.90 s, landing 1.84 -> 5.88 -> 12.49 m PASS; the drop crash's rule 13 / 27 PASS) and 21 / 51 suite items
  (0 FAIL): the b21 full car suite was stopped at 21 / 51 because the disk fell to 23.1 GB (< the lead's 25 GB floor; another
  project on this Mac wrote ~47 GB today, not the round; my outputs deleted after reading).
- The b21 car suite (lwg4c), what ran and what did not (suite_car.txt order; every job of this role is stopped, the engine lock free):
  - ran (items 1-21, 0 FAIL, 28 PENDING; reports Saved/RJTest/lworld/lwg4c_partial_rules.txt and lwg4c_partial_rules_car.txt):
    car_launch car_brake car_corner_20 car_corner_40 car_corner_80 car_slalom car_drift_L car_drift_R car_reverse car_slope(W)
    car_steer_sweep car_drift_kb_L car_drift_kb_R car_slope_ramp car_kerbs(W) car_steps car_props(W) car_water(W) car_ramp_jump
    car_wall_graze car_wall_30 (all on -rjchar=carproxy).
  - did NOT run (items 22-51, 30 items): car_crash_30:14:T car_crash_60:16:T car_crash_97:18:T car_crash_angle_60:16:T
    car_crash_drop:16:T car_ram_15:12:T car_ram_40:12:T car_ram_60:26:T car_drift_turn:16:T car_drop_roof:70:T car_face_45:16:T
    car_face_60:16:T car_face_start35:18:T car_face_65:12:T car_crease_crash:16:T car_crest:40:T (proxy), then the real car:
    car_switch:60:T:car car_first_launch:16:T:firstlaunch car_guns:12:T:car car_enemies:72:T:car car_ram_15:12:T:car
    car_ram_40:12:T:car car_ram_60:26:T:car car_crash_30:20:T:car car_crash_60:22:T:car car_crash_97:24:T:car
    car_crash_angle_60:22:T:car car_crash_drop:22:T:car car_wall_graze:12:T:car car_wall_30:12:T:car
  - resume exactly those 30 (one invocation, so rule 40r's growth sees crash_30 / 60 / 97 together; reports
    Saved/RJTest/lwg4r_rules.txt and lwg4r_rules_rules_car.txt; check `df -h ~` >= 25 GB first):
    `cd ~/RobotJetWorld && RJ_EXTRA="-rjchar=carproxy" RJ_BASE_RULES=check_rules_car.py RJ_RULES=rules_car.py Tools/test/run_scenarios.sh lwg4r car_crash_30:14:T car_crash_60:16:T car_crash_97:18:T car_crash_angle_60:16:T car_crash_drop:16:T car_ram_15:12:T car_ram_40:12:T car_ram_60:26:T car_drift_turn:16:T car_drop_roof:70:T car_face_45:16:T car_face_60:16:T car_face_start35:18:T car_face_65:12:T car_crease_crash:16:T car_crest:40:T car_switch:60:T:car car_first_launch:16:T:firstlaunch car_guns:12:T:car car_enemies:72:T:car car_ram_15:12:T:car car_ram_40:12:T:car car_ram_60:26:T:car car_crash_30:20:T:car car_crash_60:22:T:car car_crash_97:24:T:car car_crash_angle_60:22:T:car car_crash_drop:22:T:car car_wall_graze:12:T:car car_wall_30:12:T:car`
    (after any later C++ change the whole gate is `Tools/test/gate_world.sh <prefix>` instead.)
- Key numbers: switch 10 swaps, 18 probe presses all right (stand / run swap; air, fold, Drive, unfold, after-unfold cooldown, downed,
  cooldown, no room denied), first switch frame 18.5 ms rendered, the swap frame 100 % dark on 10 / 10 dips, 0 frames with both robots,
  0 parked ticks / cues, camera from the old view onto the new arm in 0.4 s (41l); first launch 0.00 cm / 0.00 deg from StreetStart,
  hint 5.000 s, the real settings file untouched (md5 equal); guns: muzzles 242 cm ahead +-64.8 cm 46.8 cm up, 24 hits then the kill,
  0 after, jolt 1.477 deg; enemies: 0 punches on Drive, lead 100 % within 240 cm (to 82 m/s), fists 62-128 cm (car robot) / 30-140 cm
  (8 m enemies; jet vs jet for reference 328-561 cm by joint), blaster + gun metal hits, none after a kill; A15 relatch on the real pad
  path (rendered run rw4: RT through the fold = 0 throttle, again 1.0; through the unfold 0 fire, again 1.0; D-pad Up swaps).
- Rendered (hidden, 960x540, b17; looked at): car_switch (dips, hint, badges, the blend), car_guns (hits / impacts on the dummy),
  car_enemies (the 5 m robot's fists on the 8 m dummy's hips, the 8 m enemy's punches down onto its shoulders / head, the jets' tracers
  at the car at 167-289 km/h), car_crash_60 (sparks, the unfold in the air, back-first flight, the back landing in dust, the get-up),
  car_relatch. MP4s / dip strips / sheets: Saved/RJTest/lworld/render2/.

## Findings for other roles (not this role's files; each is a FAIL row of the car suite or a gap no suite covers)
1. Jump (the jet's shared C++ path; lead / transforms): the take-off pops the limbs for one frame: the jet's foot_l 437 cm, hand_l
   174 cm (car_switch on -rjchar=jet, t 8.85), the car robot's foot_l 224 cm - rule 23. No jet bot ever jumps, so the golden never
   saw it; not fixed here (rule J path). car_switch's "air" case now walks off a 3 m ledge.
2. The car robot's falls (transforms, C++): TickFall's loop literals are the jet's time (hold 0.15 s, the loop when >= 0.7 s of fall
   remain, the reach back at < 0.4 s): the car robot's 1.2 s jump (1.75 m apex) never reaches the loop and holds A_FallPose 1.18 s
   (rule 22 "static fall"). Scaling them x f (time) would fix it; no suite scenario jumps now.
3. P12 clips (moves): rule 8 A_Idle -> A_Walk steps the centroid 3-5 cm over the 2 cm limit (car_switch t 9.43, car_enemies 15.97 /
   24.17); rule 23 the standing PunchCross moves foot_l 24 cm in one frame (car_enemies t 2.83); rule 27 (g) A_CrashFallBack has a limb
   joint 137 / 55 / 54 cm below the torso at the touchdown (30 / 60 / 97 m/s; limit 50; back.z -0.78 / -1.00 / -1.00 passes).
4. Fold (transforms / fold9): rule 8 A_FoldDrive_L -> A_CarPose +22 cm at ~16 m/s (car_enemies t ~31.7; car_switch's _R passes);
   rule 6 stays PENDING while the crash's emergency unfold is v0's A_UnfoldRun_L (until fold9's A_UnfoldFall).
5. Guns view (lead): the muzzle flashes at the intakes are hidden by the body from the chase camera (-rjdbgcam does not reach the
   Drive camera): the placement is checked in numbers (a9:muzzle), the hits / impacts and the enemies' tracers at the car are seen.
6. Switch camera (lead / JC): the blend starts from the view the player saw, so car -> jet opens close on the 8 m robot and pulls
   back over 0.4 s, jet -> car opens far (render rw2); as specified (3.3), JC may prefer a cut on the black frame.
7. A knockdown turns the body to the hit at once (the jet's path; rule 13 when hit from the side): car_enemies' fighter attacks
   from the front.
8. Content in flight (lead): all car robot anims were re-imported at 12:46 (uncommitted in the shared tree); the same b20 crash
   runs went from back-first 40 / 41 (60 m/s) and 42 / 42 (angle 60) at 12:26 to 30 / 41 and 33 / 42 after it (rule 27 (f)).

## Hand-over (transforms agent)
- Build: `Tools/ue/build_editor.sh <tag>`; gate: `Tools/test/gate_world.sh <prefix>` (rule J + jetdef subset + car suite;
  writes `Saved/RJTest/lworld/<prefix>_*`); renders: `RJ_MIN_FREE_GB=25 Tools/test/render_world.sh <prefix> <outdir> car_switch:60:T:car
  car_guns:12:T:car car_enemies:72:T:car car_crash_60:22:T:car` (frames deleted after the MP4 / contact sheet).
- Re-run when fold9's A_UnfoldFall lands: car_crash_30/60/97/angle_60/drop on the real car: rule 6 must leave PENDING by itself
  (check_rules_car.py only pends A_UnfoldRun_* swaps in the crash).
- Requests still open: none from this role (sound's `char_switch` / `deny` landed in bd10ae1; moves' P12 clips in 9772d1c).
