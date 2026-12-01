# lambo_phase2b_repair2 status (C7 proxy car, `-rjchar=carproxy`: the repair of recheck_2b under lead decision D52)

Sat Nov 28 2026, 22:15-23:25 EST. Role: lambo_phase2b_repair2, the only C++ / Config writer of this step. Branch `lambo`.
Inputs: `MiamiBlueTransformer/12_game/spec/recheck_2b.json`, `docs/status/lambo_phase2b_repair.md`, `critic_2b_drive.md`,
`critic_2b_world.md`, spec v2.4 + lead decisions 1-17 (17 = D52). Scripts: `Saved/RJTest/l2bR2/` (try.sh, car.sh, rend.sh, gate.sh,
hooks.sh). No Config change (C++, one generated table, tools, rules). Final build `l2bR2_b8`.
State: **DONE, gate met** (numbers under "Gate"); one judgment call on crash_30 is listed under "Open".

## Done (each number in brackets is the formula's constant, written before the run that tested it unless listed under "Changes")
1. **The crash recover comes to rest on its wheels** (recheck_2b 1 MAJOR, D52). `RJCarCharacter.cpp` TickCarCrash case 4: the push
   ends for good the first time the wheels' face is the lowest (`car_crash_push_off:<w>:<t>`; the body is past the side -> wheels
   balance point there); gravity and the 20 % face restitution settle it (it lands with ~33 deg/s, 0.3 J/kg against the 5.4 J/kg the
   next edge needs, rocks twice and rests). A body that rests off its wheels after the push-off gets one new push (`car_crash_push_on`,
   never seen). The 6 s timeout stays as a guard and never fires. Every crash of the suite ends at rest on its wheels: 0 timeouts,
   0 deg/s on the last crash row, at most 1 push sequence (crash_drop / props: roof -> side -> wheels in one push; 30 / 60 / 97 /
   angle_60 / ram_60 land on their wheels).
2. **Slopes up to 60 deg are surfaces** (recheck_2b 2 / check_2b 1, D52). `FRJCarDef::WalkableDeg` 30 -> 60 (the Drive capsule walks
   them; the box probe skips them as floors; steeper faces are the 3.9 wall table). A crease between two floors re-lays the velocity
   (`URJMovement::CalcVelocityCar`, the normal the velocity was laid on = `CarVelN`): the velocity on the old plane splits into v_t
   along the new floor and v_n into it; the springs return up to 3.2's soft-landing 6 m/s of it, the rest is lost:
   |v'| = sqrt(v_t^2 + min(v_n, 6)^2) along v_t; moving off the new floor (a crest) the direction turns onto it with |v| kept;
   v_n >= 25 m/s at alpha >= 25 deg is the 3.9 crash row (launched off the slope's normal, logged as a kind-2 contact). Gravity
   along the floor is the model's (GL), so the car slows and rolls back. Logged `car_crease:<v_n>:<deg>:<|v| in>:<|v| out>`
   (every rewrite, for the mirror). Sparks only come from real contacts (none on the face). car_slope_ramp's 35 deg part: full
   throttle 1.5 s into the face, coast until it rolls back, 1 s of roll, a 0.8 brake (below the reverse pedal) held to the end.
3. **crash_30: no pinned pillar** (recheck_2b 3). The body's corner impulse acts from the launch frame on (not only after the body
   was in the air): the tumble drives the nose corner into the ground, the contact law J = -(1 + 0.2) v_cz / (1 + g_z^2 / k^2) pushes
   the centre of mass up and slows the tumble; in the flight the lift that keeps the lowest corner on the ground moves the ACTOR
   (`car_crash_liftmove`), not only the shown body, so the shown body is the body the flight law moves. crash_30: the nose stays on
   the ground, the body vaults on it to 59.2 deg (> 45 deg for 0.83 s, CoM apex 1.73 m) and drops back onto its wheels, no lift the
   capsule lacks (old: 139 cm of shown-only lift, a vertical pillar). 60 / 97 / angle_60 / drop / props leave the ground (body air
   1.73 / 2.98 / 1.37 / 0.80 / 1.00 s).
4. **Launch camera** (recheck_2b 4, D52): speed base 720 -> 900 cm (smoothstep v / 97; 0.80 of its 180 cm lies in 28-97 m/s), the
   braking dive taken relative to the base's room above the 700 cm rest arm (dive = -R (1 - e^(x / R)), R = base - 700: never parks on
   700). The pivot's 100 cm is along the ground normal (eased 3 /s; world up in the air / crash) and the location lag is horizontal
   only (both for the 35 deg face, see Changes).
5. **Ram on the normal component only** (D52, critic_2b_world 7): dv = RamLossAt(v) x v_n along the enemy's normal (both below and
   above RamWallSpeed, where the larger of it and the table's loss applies). Glancing ram_60 (v_n 11.95): 59.96 -> 54.66 m/s (the
   table's deflect 5.30 m/s is the larger; the ram's own 1.01); was 23.98. Square rams unchanged (v_n = v). Two-body square rams: not
   in D52 (open).
6. **Tumbling body vs city geometry** (D52, critic_2b_world 6): `CrashLiftFor` takes one ground trace per body corner (8 lines down on
   the car channel from the body centre's height + 20 cm at each corner's x / y; the body lifted by the deepest corner under its own
   ground); `CrashPushOut`: the rotated body (inset 2 cm) against RJ_World / RJ_Trunk / RJ_PropSolid / RJ_PropBigSolid, each overlap's
   MTD (the body's or the instance's `FBodyInstance::OverlapTest`), the mostly-horizontal ones move the actor out (swept) and take the
   velocity's part into the face (`car_crash_pushout:<cm>`; 1.5 / 3.3 cm at the L_Test wall in crash_60 / 97).
7. **Sign posts solid** (D52): `Source/.../RJSignBoxes.inl` (generated by `Tools/lambo/sign_boxes.py` from `SourceArt/world/city/street/SM_City_Signs_*.fbx`: one box
   per connected component, mesh-local cm) -> `SpawnCarPoles` adds them as hidden RJ_PropSolid boxes (tag RJCarPole) on each
   SM_City_Signs tile and sets the tile's RJCar response to Ignore: 221 sign boxes from 11 tiles (+ the 4736 post boxes). Every sign of
   L_World hangs on a facade 3.45 m or more above the street (lowest bottom 345 cm): it meets the car only in the air or a tumble.
8. **Crash dust** (D52): the crash's own puffs are the footstep dust (NS_FootDust) at 0.8-2 (touchdown) / 0.4-1 (face landings), on the
   far side of the body from the camera (`CrashDustAt`), once per crash touchdown (the capsule's later landing adds none); the wall
   impact burst at Scale 0.3 / Intensity 0.25-1 on a 0.6 component; slide / touchdown sparks at half rate behind the body.

## Rules (rules_car v6 docstring; rules_car_crash v6; car_model_check)
crease, slope35 (replaces climb35; climb_window empty: 34 / 35d / 39f and the mirror judge the climb rows), 34 hard-crease window,
launchcam, 40c / 40d with the corner impulses and contact lift (CoM flight to the capsule's landing; body air reported), 40e on those
flights, 40n (end at rest on the wheels: no timeout, <= 10 deg/s on the last crash row, upright, no pose jump > 0.005, no push after
the wheels are down, <= 1 push sequence), ram (normal-only loss). car_model_check: a crease explains a resync; no climb rows left out.
Image check `Tools/lambo/dust_check.py` (render hook): cyan body pixels vs the 0.5 s before the touchdown, longest stretch < 30 %.

## Changes made after seeing a run (each with the reason)
- CODE corner traces (r2s1): from the body centre's height + 20 cm, not + |H| + 1 m (a nose corner tucked into the L_Test wall found
  the wall's top: 320 cm of lift on the launch row, 40g).
- CODE scenario (r2s1): car_slope_ramp's 35 deg part holds the 0.8 brake after the stop (it rolled 23 m back down into the flat).
- CODE camera (r2s1 / r2c1): the pivot's 100 cm along the eased ground normal (world up put it 57 cm up the 35 deg face: 39f 0.079)
  and the location lag horizontal only (rolling back toward the camera the lagged pivot sat ~30 cm above the car: 39f 0.046).
- RULE 34 (r2s1): a hard crease's rows (-0.1 .. +0.25 s; v_n > 6 m/s) left out and counted (the sharp 0 -> 35 deg crease at 19.7 m/s:
  front tyres -3.7 cm, rear +4.5 cm while the chassis plane eases in, as after a hard landing).
- RULE launchcam (r2s1): the braking rows from >= 20 m/s (below ~15 m/s the base has <= 25 cm of room and a 1 g dive takes nearly
  all of it by design: 0.2-0.6 cm above 700).
- CODE crease logging (r2c1): every velocity rewrite is logged (car_model_check found 0.3 cm/s rewrites under 1 deg unexplained).
- RULE 40d (r2c1): the law returns to the capsule's own landing height; the landing time within 1.5 frames + the time a 2 cm height
  error takes at the law's landing speed (the props crash's impulses left it landing at -0.5 m/s, 2 frames late).
- CODE contact lift into the actor (r2r1): crash_30's nose held 8-31 cm of shown-only lift; now the actor moves (40d integrates it).
- CODE dust (r2r1 -> r2r5): the land dust at 0.2-0.8 on a 0.6 component still hid the drop crash's roof slide 1.4-1.6 s (0.63 s with
  no land dust, r2x1 experiment build, not kept): the crash puffs are now the footstep dust.

## Gate (build l2bR2_b8; chain `Saved/RJTest/l2bR2/gate.sh r2g1`, 22:53-23:20)
- Build rc 0, no warnings (b1-b8; b7x was the dust experiment build with a `-rjnocrashdust` switch, not kept).
- **Car suite** `r2g1c` (31 scenarios + car_steer_probe = 32 CSVs): rules_car v6 **761 results, 0 FAIL, 45 PENDING** (42b x 32, 38b x 5,
  40r x 7, water:unfold); check_rules (jet rules on the car CSVs) **0 FAIL**; car_model_check **PASS x 32**.
- **Recover** (40n, every crash: 30 / 60 / 97 / angle_60 / drop / props sedan-40 / ram_60): 0 timeouts, turn rate on the last crash
  row 0.00 deg/s (<= 10), up-vector z 1.00000 there and 0.99982-1.00000 after the end, pushes 0 / 0 / 0 / 0 / 1 / 1 / 0, none after the
  wheels were down. crash_drop: push 1 -> side (22.5 deg/s kept) -> push_off at 103 deg/s -> wheels 165.5 -> 33.1 -> -6.2 -> -1.2 ->
  rest, end 5.58 s after the hit (recheck: two barrel rolls + the 161 deg/s timeout snap). 40m: 2 distinct endings (roof + 1 push,
  wheels + 0).
- **Crash flights** (40d, the CoM to the capsule's landing with the logged impulses and contact lift; air / apex / distance vs law):
  crash_30 1.817 s (1.800 +- 0.029) / 1.732 m (1.731) / 3.564 m (3.566), body air 0 (nose contact throughout, max tilt 59.2 deg);
  crash_60 2.467 (2.467) / 4.745 (4.745) / 8.043 (8.028), body air 1.733 s; crash_97 3.650 (3.617 +- 0.060) / 11.567 / 16.397, body air
  2.983 s; angle_60 2.533 / 3.676 / 20.496, body air 1.367; drop 1.467 / 0.888 / 12.180, body air 0.800. 40e: apex x2.74 / x2.44, air
  x1.36 / x1.48, distance x2.26 / x2.04 (>= x1.3), touchdown speed and slide grow.
- **35 deg slope** (slope35 + crease): the crease at the foot 19.740 -> 17.248 m/s (v_n 11.32: sqrt(v_t^2 + 6^2), law within 0.035 of
  the limit); the car climbs 23.43 m up the face, 367 rows on the 35 +- 1 deg floor, 0 contacts, 0 scrape / skid cues; it stops and
  rolls back (car_rollback), brakes to a stop on the face. Rule 34 on the run: gap worst 1.27 cm (+-3) with 22 hard-crease rows left
  out. creases elsewhere: kerbs W 30, slope W 17, water W 16, ramp_jump 2 (10 deg ramp at 40 / 60 m/s: v_n 6.9 / 10.4: -0.4 / -1 %),
  steps 1; all on the law.
- **Launch camera** (launchcam): full throttle cam_dist 874.8 cm at 28.1 m/s -> 970.9 cm at 97.0 m/s = **+96.1 cm** (>= 80; recheck
  34 cm); braking 97 -> 20 m/s: arm 864.7 -> 703.2 cm, never on 700, longest still run 0 frames (recheck: 771.4 cm flat from 74 to 20).
- **Ram** (ram:1-2): ram_15 square 15.25 m/s loss 5.02 m/s (v_n = v); ram_40 glancing (v_n 8.0): ram 0.68, table 3.55 applied;
  ram_60 glancing (v_n 11.95): ram 1.01, table 5.30 applied (59.96 -> 54.66 m/s; recheck 23.98); ram_60 square: the crash.
- **Rendered** (`r2g1r`, 1280x720 every 2nd frame; MP4s + sheets in `Saved/RJTest/l2bR2/render/`, frames deleted at once; rules_car 0
  FAIL and car_model_check PASS on all 6; frame-edge 0 bottom-edge frames on all 6). Looked at (tiles in the session scratchpad, not
  kept):
  - car_crash_30: the car stands up on its nose (tall from the chase camera, ~0.8 s past 45 deg), drops back onto its wheels with a
    small puff behind it, rests, drives on. Dust check: 0.00 s hidden. No barrel roll, no snap.
  - car_crash_60: flips once in the air, lands on its wheels in a puff behind it, rocks and rests. Dust 0.33 s under 30 % (r2r1, before
    the dust fix: 1.99 s).
  - car_slope_ramp (35 deg): 60 km/h into the face, climbs 57 -> 51 -> 37 -> 23 -> 10 -> 2 km/h, rolls back 11 -> 19 km/h, brakes to 0;
    no sparks, framed on the face throughout.
  - car_launch: the car shrinks in the frame 0 -> 102 -> 229 -> 348 km/h and grows back under braking 297 -> 216 -> 120 -> 45 km/h.
  - car_crash_drop: lands nose-first, onto its roof, slides 30 -> 0 km/h with a thin veil of dust for ~0.5 s, one roll onto its wheels,
    rests (dust check 0.66 s under 30 % of a reference taken with the body standing tall near the camera; r2x1 with no land dust at
    all read 0.63 s: the remainder is the roof-down pose, not dust; r2r3 before the footstep-dust change: 1.37 s of cloud).
  - car_props (W): the sedan crash at 40 m/s: nose stand, over onto the roof, dust behind the car (0.00 s hidden), one roll back;
    lamp hit and bus pass as in the 2B repair.
- **Rule J** (b8; 23:10-23:20): jet suite `r2g1j` (58): golden_diff **58/58 identical exact** (per-frame CSV + 56 cue logs, ids
  normalised, golden MANIFEST sha256 OK, MANIFEST.txt 12:50 = not re-made), exit 0, check_rules **0 FAIL**; jetdef subset `r2g1d`
  (probe_pad, first_minutes W, unfold_speed, player_death_respawn, enemy_jet_duel): **5/5 identical exact**, exit 0, 0 FAIL.
- Disk: 22-23 GB free at the start, 19 GB lowest (the car_props render), 21 GB at the end; never below 12.

## Open
- crash_30 (judgment): with A17's launch (vz 4.5 m/s, tumble 133 deg/s) the rigid body's nose contact never lets go at 30 m/s: the
  car vaults on its nose to 59 deg and drops back on its wheels in 1.8 s (no air for the body). From the chase camera behind, the
  raised car still reads tall for ~0.8 s. Leaving the ground at 30 m/s needs the dig-in to throw the nose clear (a launch rule, not a
  contact law): lead's call.
- 60 / 97 / angle_60 now land on their wheels (the corner impulses slow the tumble); only the drop and the city sedan crash rest on the
  roof first (40m: 2 distinct endings).
- Two-body square rams (critic_2b_world 7 second half), W crash scenes into a building corner / beside a parked car / across a kerb
  (critic_2b_world 6), side camera + crash strip (critic_2b_world 9), kerb speed loss and low overhang probe (world 10), speed
  vibration / upshift FOV kick (drive 4 extras), the bus no-look pass (nit): not in this step.
- Devlog: not written by this role (as the earlier repair roles); this file is its source.

## Commits
- 661f58e Lambo 2B repair 2 (code = build l2bR2_b8, generated sign table + its generator, tools, rules, this file); this line: the next commit.
