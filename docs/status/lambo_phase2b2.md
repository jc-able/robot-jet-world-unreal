# lambo_phase2b2 status (C7 proxy car, `-rjchar=carproxy`: walls, the crash launch (A17), the drop crash (A7), rams (A4); jet bit-identical)

Sat Nov 28 2026, 18:52-19:50 EST. Role: lambo_phase2b2, the only C++ / Config writer of this step. Branch `lambo`. Inputs: spec v2.4
3.2, 3.9, 4.3 (rule 40), 4.5, A4 / A7 / A17 / Q6, `spec_v23_notes.md` (decisions 1-16), the jet's crash (RJCharacterCrash.cpp
BeginCrash / CrashTouchdown / the slide, RJMovement.cpp bCrashDrag; devlog Chapter 6), `docs/status/lambo_phase2b1.md`.
Final build `l2b2_b9`. Gate chain `Saved/RJTest/l2b2/gate.sh l2b2g2`. State: **DONE, gate met** (numbers in "Gate"; open items at the end).
No Config change in this step (only C++, tools, rules, docs).

## Done
1. **Walls (3.9 table)** (URJMovement::CarWallResponse): slide (vn < 3 or a trunk), deflect (e 0.15, tangential loss 0.3 (1 + e) vn,
   yaw kick, 2B1), and now the crash row (vn >= 25 m/s AND alpha >= 25 deg, Q6 default) LAUNCHES the crash instead of stopping the car
   (`car_crash_req` is gone). Contacts during a crash are kind 3 (the jet's impact law again, no new launch, no yaw kick).
2. **The crash launch (A17, k 0.15)** (`URJMovement::CarCrashLaunch`): the jet's P47 impact law (bounce CrashBounceA |v_n|^0.77 along
   n, Coulomb dv_t = min(|v_t|, 0.4 (1 + e) |v_n|)) + the dig-in vz' = min(max(v'_z, 0.15 |v_n|), CrashBounceUpMax 15 m/s); the flight =
   gravity + the jet's crash air drag only (k = g / 45^2, before the engine's fall step); on the ground the jet's back-slide law (0.6 g
   + CrashSlideDragK v^2, no model step, no steering, yaw kept). The drop crash (A7, `CarFatalLandVz` 25 m/s): the same launch with the
   floor normal, (a) at the capsule's landing (Landed -> `bCarDropPending`, launched at the next walking step with the saved v') and
   (b) at the BODY's first ground contact when a nose-down fall reaches the ground first (`TickDropContact`, found by jet rule 13 on
   the car CSV, see "Changes after a run").
3. **The proxy's car-shaped crash + THE HOOK** (`ARJCarCharacter::BeginCarCrash`): `RobotCrashReady()` (the def has UnfoldFall /
   CrashFallBack / LandBack / GetupBack and a Run clip) is the phase 4 / 6 branch for the robot's quick-unfold crash from the SAME launch
   (not built: logs `car_crash_robot_todo` + a warning and falls through); the proxy logs `car_crash_path:proxy` and tumbles: the body
   turns over its dig-in edge (wall: toward the wall; drop: along the travel) at w0 = vn h / (k^2 + r^2) (the angular momentum about
   the nose's ground edge; h = 0.633 m body centre height, r its distance from the edge, k^2 = (L^2 + H^2) / 12: 0.0866 vn rad/s =
   149 / 297 / 480 deg/s at 30 / 60 / 97 m/s), starting from the chassis pose's twist about that axis (no pop); flight (constant w),
   touchdown (dust, sparks, `crash_land` once), the ground phase (the slide + a critically damped 1 Hz settle onto the flat rest
   nearest angle + w / wn: wheels or roof, multiples of 180 deg), lie 0.5 s, recover (the last half turn about the SAME axis in 1 s,
   smoothstep: the heading is the one before the crash), Drive again (model VL / VT / yaw rate 0, chassis re-init, `car_crash_end`).
   The pose: MeshPivot about the body centre, lifted so the rotated body box's lowest corner never goes under the ground. FX / cues as
   the jet's BeginCrash (sparks, NS_CrashImpact, debris, `crash_impact` with the jet's fallback key `wall_hit`, shake).
4. **The crash camera** (TickVehicleCamera): yaw held in the crash (the jet's "impact framing"), <= 45 deg/s follow for 6 s after it
   (rule 39 "<= 45 deg/s after a crash"), the pivot height trails the flying car (1.5 /s) and the camera tilts up to keep the body
   framed (fades out over 2 s after). Outside a crash nothing changes (the pivot = 2A's).
5. **Rams (3.2 / A4)** (built: dummy enemy robots spawn on L_Test as in the combat bots): a character hit at >= 8 m/s is classified
   FIRST (kind 4): the enemy's existing `BeginKnockdown` (from the car's side), the car loses 25 % at 8 m/s rising linearly to 60 % at
   >= 40 m/s on its speed (direction kept); above 25 m/s the same hit ALSO goes through the 3.9 table on the enemy capsule's normal:
   slide / deflect -> only the larger loss, on the deflected direction; a crash replaces both (the launch). The rammed enemy is ignored by
   the car's capsule and box for 1 s (it slides away on its back). `car_ram:v:loss:kind:wallloss:kd`.
6. **Def switches** (FRJCarDef): CarCrashLaunchK 0.15, CarFatalLandVz 2500, bCarRam / RamMinSpeed 800 / RamLossLo 0.25 / RamLossHi 0.60 /
   RamLossHiSpeed 4000 / RamWallSpeed 2500, CrashLieTime 0.5, CrashRecoverTime 1.0, CrashSettleHz 1.0 (DA_CarProxy keeps the defaults;
   no asset re-saved).
7. **Scenarios** (RJGameModeBotsCar.cpp; suite_car.txt, map T at x +2 km, y -6.0 .. -7.6 km): `car_wall_graze` (10 deg at 40 m/s),
   `car_wall_30` (30 deg at 40), `car_crash_30` / `_60` / `_97` (head-on), `car_crash_angle_60` (60 deg at 60), `car_crash_drop` (a 40 m
   platform at 20 m/s), `car_ram_15` (square), `car_ram_40` (glancing: the enemy capsule overlapping the body's side by 8 cm), `car_ram_60`
   (glancing, then square). Walls: RJ_World boxes 120 x 2 x 6 m spawned at runtime. car_props waits for its 40 m/s crash to end; its
   end-step bug (2B1 open item: case 22 -> Next(23)) fixed (Next(24)); car_props quit 40 -> 48 s.
8. **Rules** (`Tools/test/rules_car_crash.py`, docstring = the rules, written from the formulas before the first run; in `rules_car.py`
   v4): 40a classification, 40b launch law, 40c flight law per row pair, 40d arc (air time / apex / landing distance vs the law
   integrated from v'), 40e growth across 30 / 60 / 97, 40f slide law + length, 40g no pop, 40h no tunnelling (rotated body box), 40i
   camera, 40j cues, 40k recover, 40r PENDING (robot crash, phase 4 / 6); `wall:geom` (body box corners vs the wall face >= -5 cm),
   `wall:deflect` (table kind + speed loss law), `ram:n` (loss law, knockdown, glancing never a crash, square at 60 = crash, the larger
   loss applied). rules_car v4 leaves crash rows out of the driving rules (the row after a crash = a segment break); car_model_check
   leaves crash rows out and breaks its segments at `car_crash_end`. Interfaces: `docs/build/cpp_interfaces.md` "Lambo 2B2".

## Changes made after seeing a run (each with the reason)
- SCENARIO placement (l2b2s1): y -8.6 .. -9.8 km is outside L_Test (16 km square, +-8 km): the car fell through; moved to x +2 km,
  y -6.0 .. -7.6 km.
- CODE cues (l2b2s2): `PlayCueKey` plays nothing when the proxy has no cue asset (and logs nothing); the crash cues now go through
  `PlayCue` (always logged; the jet's fallback keys when the asset has them).
- CODE recover (l2b2s3): the first recover rolled the body half a turn about its own forward axis: after a head-on crash that turned
  the heading by 180 deg, the camera's 45 deg/s follow swung it between the car and the wall, the arm was pulled in and the car left
  the frame (rule 39f FAIL on car_crash_30). Now the last half turn is about the same tumble axis (heading kept, the held camera stays
  behind). A rule-39 exclusion I had added for that case (l2b2s2) was REMOVED again (rule 39 is as 2B1 wrote it).
- RULE wall:geom (l2b2s3): the check used the infinite face plane; the spawned wall is 120 m long and the graze slides past its end:
  only corners within +-60 m along the wall count.
- CODE crash start (l2b2g1c, jet rule 13 on the car CSVs: a 34-47 deg facing step): (1) the tumble started at angle 0 while the body
  showed the 2B1 air pitch (49 deg nose-down on the 40 m drop): it now starts from the chassis pose's twist about the tumble axis (read
  from the chassis state: the base's Tick resets MeshPivot in Drive before TickChassis poses it); (2) that nose-down body met the ground
  ~1.3 m before the capsule: `TickDropContact` starts the drop crash at the body's contact (`car_drop_contact`; rule 40a accepts it as
  the drop's source).
- CHECKER car_model_check (l2b2g1c): the open loop carried the pre-crash 60 m/s across the crash: a crash end now breaks the segment
  (as a placement); `car_crash_end` added to the explanations.
- RULE 40d (l2b2g2c): the drop crash launches at the body's contact, the capsule 1.56 m above its touchdown height: the arc law now
  integrates down to that height (h0 = the launch row's actor z - the first ground row's); it was "n/a" (PENDING) before.

## Gate (build l2b2_b9; chain `Saved/RJTest/l2b2/gate.sh l2b2g2`, 19:30-20:1x) - see the rule J line for the end
- Build: rc 0, no warnings (b1's -Wshadow error and an undeclared name fixed in b2).
- **Car suite** `l2b2g2c` (29 = 2B1's 19 + the 10 new, + car_steer_probe): rules_car v4 **609 results, 0 FAIL, 42 PENDING** (42b x 30,
  38b x 4, 40r x 7 (phase 4 / 6), water:unfold) (final report with the 40d drop fix: `Saved/RJTest/l2b2/l2b2g2c_rules_car_final.txt`;
  the chain's own run of v4 before that fix: 0 FAIL, 43 PENDING); check_rules (jet rules on the car CSVs) **0 FAIL**; car_model_check
  **PASS x 30**. 2B1 / 2A numbers unchanged (the driving scenarios' code paths are untouched; car_props' sedan 15 m/s deflect: vn
  15.21, next step vL -2.281 = -e vn).
- **Rule 40 numbers** (the law in brackets): head-on 30 / 60 / 97 m/s: v' = (-1.988, 4.537) / (-3.369, 9.000) / (-4.853, 14.457) m/s
  (out, up) = law within 0.01 cm/s; air time 0.933 (0.933) / 1.833 (1.817) / 2.883 (2.883) s; apex 1.043 / 4.039 / 10.088 m (= law);
  landing distance 1.828 (1.842) / 5.967 (5.965) / 13.100 (13.155) m; growth x3.87 / x2.50 (apex), x1.96 / x1.57 (air), x3.26 / x2.20
  (distance), touchdown speed 4.86 < 9.37 < 14.32 m/s, slide 0.263 (0.278) < 0.722 (0.746) < 1.338 (1.372) m. 60 deg at 60 m/s: vn
  51.96, Coulomb dv_t 21.99 m/s, v' (1.39, 8.44, 7.79) m/s, air 1.583 s, apex 3.017 m, 12.97 m (13.07). Drop 40 m at 20 m/s: body
  contact at vz 27.44 m/s, v' (8.569, 0, 4.116), air 1.133 s (1.133), 9.40 m (9.48). Sedan at 40 m/s (car_props [W]): vn 40.19, vz'
  6.03, air 1.233 s (= law). Flight law per row pair worst 0.054 of its limit (2 cm/s + 0.2 %); slide law worst 0.12 cm/s; no pop
  (body step worst 0.81 of (|v| + |w| 2.68 m) dt + 2 cm); rotated body inside geometry 0 rows, lowest corner >= 0.00 cm; camera <= 44.91
  deg/s from the hit to 6 s after; crash_impact + one crash_land per crash; end -> model step 0.017 s; crash -> end 3.6-4.4 s.
- **Walls**: graze 10 deg / 40 m/s: kind 1 (the table's deflect: vn 6.94 >= 3), 39.94 -> 36.95 m/s (law), then a scrape along the
  wall (96 contacts, mostly kind 0) with the bot's hands off; 30 deg: vn 20.07, 40.13 -> 27.99 m/s (law); body corners vs the face
  >= -0.27 cm (limit -5).
- **Rams**: 15 m/s square: loss 0.3293 (law), 15.25 -> 10.23 m/s, knockdown; 40 glancing (alpha 11.5): 0.60 > the table's 3.55 m/s ->
  24.08 m/s loss, no crash; 60 glancing: 35.98 m/s loss (table 5.30), no crash; 60 square: the crash (kind 2), knockdown.
- **Rendered** (`l2b2g2r`, 1280x720, every 2nd frame, MP4 960 px in `Saved/RJTest/l2b2/render/`, frames deleted at once; rules_car 0 FAIL
  and car_model_check PASS on both rendered CSVs): car_wall_graze (271 frames), car_crash_60 (331). Judged on frame strips
  (`render/graze_strip.jpg`, `render/crash60_strip.jpg`): the glancing hit throws sparks at the wall, the car scrapes along it flush
  (never into it) and slows; the 60 m/s crash: sparks + debris at the wall, the car is thrown up and over its nose (vertical, then
  over), a clear rising and falling arc with its shadow on the ground, lands on its roof in dust, slides a little, lies, flips back
  over its end onto its wheels and stands still facing the wall; no tunnelling, no pop. The frame check (render_hooks) flags 1 of 61
  sampled frames in car_crash_60 (t 1.67 s, the car standing vertical 7 m in front of the camera fills the frame to the bottom edge):
  a crash frame (rule 39f judges driving rows only).
- **Rule J** (b9; 19:37-19:47): jet suite `l2b2g2j` (58): golden_diff **58/58 identical exact** (per-frame CSV + 56 cue logs, ids
  normalised, golden MANIFEST sha256 OK = not re-made), exit 0, check_rules **0 FAIL**; jetdef subset `l2b2g2d` (probe_pad, first_minutes
  W, unfold_speed, player_death_respawn, enemy_jet_duel; log `-rjchar=jetdef: def /Engine/Transient.DA_JetZero on RJCharacter_0 (class
  RJCharacter)`): **5/5 identical exact**, exit 0, 0 FAIL. Seed branches untouched. Reports `Saved/RJTest/l2b2/l2b2g2_j_golden.txt`,
  `l2b2g2_d_golden.txt`. After the chain only comments in RJCarCharacter.h changed (build `l2b2_b10` rc 0, no warnings; not re-run).
- Disk: 16 GB free at the start, 12.4 GB lowest (19:20, before the renders; other processes), 15 GB during the renders, 21 GB at the end; never below 12.

## Open
- Phase 4 / 6: the robot's quick-unfold crash from the same launch (`RobotCrashReady` branch in `BeginCarCrash`: emergency unfold 0.26 s
  in the rise, back-first turn, back landing, get-up) and rule 40r = jet rules 21 / 27 (a)-(f) on it.
- Lead: 4.5 calls car_wall_graze "(scrape)", but 10 deg at 40 m/s is vn 6.9 m/s >= 3: the 3.9 table makes it a deflect (kind 1), and
  the car then scrapes along the wall (kind 0 contacts). The rule follows the table.
- Lead: rule 40's "speed 2 s after a wall hit >= 60 % of the air-drag-only prediction" (the jet's 27 (k), for hits from >= 50 m) has no
  meaning on the street (every car crash touches down before 2 s at <= 60 m/s and slides out by friction): 40c checks the same idea
  row by row (the flight is gravity + air drag only, no extra brake) instead.
- Lead: the recover flips the car over its end (it stands on its nose for a moment, lift up to 1.77 m) so the heading and the camera
  stay; a sideways roll looks more natural but turns the heading 180 deg (see "Changes after a run").
- Rams: the knocked-down enemy is ignored by the car for 1 s (the car may drive through the lying body); not render-checked. Enemy
  JETS stay ignored by the car (3.2).
- 2B1's landing (not a crash) on a steep nose-down fall (15-25 m/s) can still put the nose under the ground for a frame or two (the
  bump-stop push looks at the tyres only); the crash range (> 25 m/s) is handled by `TickDropContact`.
- 38b / 42b PENDING (phase 5). Devlog: not written by this role.

## How to resume / re-check
- Build `Tools/ue/build_editor.sh <tag>`; one-off runs `Saved/RJTest/l2b2/try.sh <prefix> <scenario:quit:map> ...` (rules_car v4).
- Whole chain (car suite + model checks, renders of car_wall_graze / car_crash_60, rule J): `Saved/RJTest/l2b2/gate.sh <prefix>`
  (logs `Saved/RJTest/l2b2/<prefix>_*.log`, done marker `<prefix>.done`); car suite only: `Saved/RJTest/l2b2/car.sh <prefix>`.
- Rules alone: `python3 Tools/test/rules_car.py Saved/RJTest/<prefix>c_car_*_[TW].csv` (40e needs the three head-on crashes in one call).

## Commits
- 0defa22 Lambo 2B2 (code, tools, rules, docs); this file's commit id line: the next commit.
