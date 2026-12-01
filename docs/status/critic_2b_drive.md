# critic_2b_drive (critic 1, Opus): DRIVE FEEL and CAMERA on the C7 proxy car (`-rjchar=carproxy`, DA_CarProxy)

Sat Nov 28 2026. Read-only review: no engine run, no code or config change. Inputs: `docs/status/lambo_phase2a_fix.md`,
`lambo_phase2b1.md`, `lambo_phase2b2.md`, spec v2.4 3.1 / 3.3 / 3.5 / rules 35-39, the review MP4s + contact sheets in
`Saved/RJTest/l2af/render/`, `l2b1/render/`, `l2b2/render/`, the per-frame CSVs of those renders (`Saved/RJTest/l2afg1r_*`, `l2afg1w_*`,
`l2b1g1r_*`, `l2b2g2r_*`) and of the 2B2 gate suite (`Saved/RJTest/l2b2g2c_car_*_[TW].csv`), `RJCarCharacter.cpp` (camera) and
`RJHUD.cpp` (HUD) read to confirm causes. Frames were sampled with ffmpeg into the critic's scratch folder (not kept in the repo).
Times below are seconds in the MP4 / the CSV `t` column (the review MP4s are real time: every 2nd 60 fps frame at 30 fps).

## Verdict: PARTIAL

The straight-line car is good: 0-100 km/h 2.88 s, 0-200 ~7 s, 349 km/h top, 100-0 in 31 m, 1.15-1.19 g of grip, a 30 km/h reverse that
steers the right way, wheels that roll forward (never backward, no strobe at 5 / 20 m/s, blur rim at 60 / 97 m/s), and a chase camera
that keeps the whole car in frame through the launch, reverse and drift. The km/h figure reads well on a phone-size frame.
What JC would notice in his first minutes: the handbrake drift swings the car sideways but barely turns its path (and speeds it up);
the camera jumps 4-5 m in one frame next to a bus; a wall graze leaves the car grinding nose-in and stuttering at 30 Hz (invisible in
the review MP4s); and above ~105 km/h the camera is frozen, so 160 -> 349 km/h and 349 -> 160 km/h look identical except for the FOV.

## Problems (most severe first)

### 1. MAJOR - the handbrake drift does not corner; it slides sideways almost straight and GAINS speed
- Evidence: `Saved/RJTest/l2afg1r_car_drift_kb_L.csv` (keyboard: W + Space + A held, 1.03-3.05 s): body yaw 0 -> -41.3 deg, but the
  velocity heading only 0 -> -10.5 deg (about 5 deg/s, ~0.4 g) while speed rises 35.3 -> 49.0 m/s (+39 % in 2 s), 53.4 m/s 1 s after
  release; the whole drift + release changes the path by 17 deg. Second press (7.1-9.1 s): 20.3 -> 36.8 m/s, path 0 -> -17.9 deg.
  The bot drift `l2b2g2c_car_drift_L_T.csv` (1.08-3.08 s): body -30 deg, path -10.8 deg (5.3 deg/s = 0.37 g), 35.3 -> 41.9 m/s.
  The same speed on a plain grip corner (`l2b2g2c_car_corner_40_T.csv` 2-4 s): path 16.6 deg/s = 1.19 g. So the drift turns the car
  at a third of the rate of just steering. Frames t 1.6-3.2 of `l2af/render/l2afg1r_car_drift_kb_L.mp4`: the car is 30-40 deg sideways,
  the rear wheels show the locked white mark, the speedo climbs 142 -> 179 km/h. Rule 38 passes (it only checks slip, release time
  and loss <= 15 %/s); nothing checks that a drift turns the car.
- Why JC sees it: in the city every 90 deg street corner needs ~12 m radius; grip at 1.15 g allows ~12 m/s there, and the drift
  (the arcade tool for that corner) turns even wider than grip. It feels like ice-skating, not a hypercar drift.
- Fix (lead decision on the spec 3.1 "lateral grip" row, then bot retune; keep `car_model.py` in step): while the handbrake is held or
  the drift flag is set with throttle, rotate the velocity toward the body heading with a lateral budget of ~1.3-1.5 x aGrip (instead of
  0.35 x), apply the drive along the body times cos(slip) and a drift cost of ~5-10 %/s at full slip (no speed gain), and show the rear
  wheels spinning once the throttle is on. Add rule 38c: keyboard Space + A at 35 m/s turns the velocity >= 45 deg within 2 s and >= 90
  deg within 3.5 s, slip 20-45 deg, speed change -15 .. 0 %/s. JC confirms the feel at G1.

### 2. MAJOR - the chase camera teleports 4.4-4.8 m in ONE frame when a solid prop (the bus) enters the arm
- Evidence: `Saved/RJTest/l2b1g1r_car_props.csv`: cam_dist 730.5 -> 286.0 cm at t 23.633 and 721.4 -> 244.6 cm at t 25.700 (one frame
  each), then eases back out at 3 /s (622 cm at 24.5, 719 at 25.5) and pops in again: two pops in 2 s. Cause: `TickVehicleCamera`
  (`RJCarCharacter.cpp` ~1150-1155) "the arm snaps in and eases back out" (`Allowed < CarCamLen` is applied at once). Frame t 26.5 of
  `l2b1/render/l2b1g1r_car_props.mp4`: the camera sits at the car's flank, the body fills the lower right third with its top cut off.
  Rule 39 has no arm-length step check, and 39f leaves look-input rows out, so the gate passed it.
- Why JC sees it: 3510 parked bus / van / SUV / taxi / sedan instances are RJ_PropSolid now (2B1); the arm line 2-4 m behind the car runs
  ~1.8-2.1 m above the road (pivot ~1.56 m, -8 deg arm), i.e. through vans and buses (and tall SUVs) whenever the camera swings in a corner or he looks around. Each one is a
  hard cut-like jump.
- Fix: never shorten the arm faster than ~40 cm per frame (critically damped, ~0.15 s), and first try to keep the full arm: raise the
  camera / pitch down over the obstacle (a 3.2 m bus is cleared by a camera ~4 m up) or dither-fade the occluding prop component instead
  of pulling in; keep a minimum arm that still frames the whole car (~450 cm). Add a rule 39 row: arm length step <= 40 cm/frame and no
  frame with the car's box cut by the frame edge, including look-input rows; re-render car_props with a straight drive past the parked bus
  (no look input) as well.

### 3. MAJOR - after a wall graze the car stays nosed into the wall, grinds, and STUTTERS at 30 Hz (contact every other frame)
- Evidence: `Saved/RJTest/l2b2g2r_car_wall_graze.csv` (10 deg at 40 m/s): the deflect at 1.78 s turns the body only 0 -> 2.12 deg while
  the wall runs at 10 deg, so the car keeps pointing ~8 deg into the wall. From 2.02 to 5.17 s `car_hit:0:0.37` (kind 0, vn 0.37 m/s) and
  `car_scrape_end` alternate on every second frame (96 contacts), the speed drops 36.95 -> 29.9 m/s by t 3.62 with the bot's hands off
  (then it brakes to 11.35 at 5.17), sparks pour for 3.4 s (frames t 2.4-5.0
  of `l2b2/render/l2b2g2r_car_wall_graze.mp4`). cam_dist (camera to car) alternates every frame, e.g. t 2.30-2.52: 928.4, 909.6, 924.2, 905.5, 920.6,
  902.0, 917.5 ... cm (8-18 cm each way): 183 alternating frames in the graze (2.03-5.12 s, also in the suite run
  `l2b2g2c_car_wall_graze_T.csv`) and 54 in `l2b2g2c_car_wall_30_T.csv` (2.85-3.88 s); no other car scenario has any.
  The cause is the CAR, not the camera: its actor moves along the wall only ~20 cm on each contact frame and the full ~58 cm on the next
  (t 2.283-2.450: 22.1, 58.3, 21.1, 58.1, 20.3, 57.9, 19.6, 57.6 ... cm), so it really travels ~39 cm/frame = ~23 m/s while the model,
  the logged speed and the speedo say 34.9 m/s (125 km/h); the lagged camera moves a smooth ~40 cm/frame, so on screen the car jerks
  +-19 cm back and forth 30 times a second (the cam_dist alternation above). Frames whose actor step is < 60 % of `speed_h x dt`:
  92 in `l2b2g2c_car_wall_graze_T.csv` (2.12-5.15 s), 36 in `l2b2g2c_car_wall_30_T.csv` (2.83-4.67 s), all on contact rows.
- Why the review missed it: the MP4s keep every 2nd frame, so each captured step is 20 + 58 = 78 cm and looks smooth. In the game at
  60 fps the car visibly stutters along every wall it scrapes, and city driving along building walls will do this often.
- Fix: on a slide / scrape contact, spend the rest of the frame's move along the wall in the same frame (the slide gets the remaining
  time, not ~1/3 of it), and on a deflect / scrape turn the body toward the wall tangent (e.g. up to 120 deg/s, stop 0-3 deg away from the
  wall) with a 1-2 cm skin so the next frame does not re-hit. Checks: the actor's travel per frame along the surface within ~5 % of
  vL dt on every contact row (a car_model_check / rule 35d row), and a rule 39 row: no sign-alternating cam_dist steps > 3 cm on
  consecutive frames. Capture every frame (`RJ_SHOTEVERY` 0.016667) for the wall / props renders.

### 4. MEDIUM - above ~105 km/h the camera is frozen: no pull-away on throttle, no push-in on braking, no speed vibration
- Evidence: `Saved/RJTest/l2afg1r_car_launch.csv`: cam_dist 712.9 (rest) -> 780.8 (9.2 m/s) -> 937.2 (28.3 m/s) -> 957.76 cm from t 6 s,
  and then EXACTLY 957.76 through 44.5 -> 97 m/s, the 97 m/s cruise, and the ~1.4 g braking down to 46 m/s (t 54); only the FOV moves
  (70 -> 84). Cause: `TickVehicleCamera` location lag `LagSpeed 10`, `LagMax 250` (`RJCarCharacter.cpp:1084`, 1136-1137): the lag is
  ~v/12, so it saturates at its 250 cm clamp by ~29 m/s. Frames t 8 / 20 / 44 / 51.5 / 54 of `l2af/render/l2afg1r_car_launch.mp4` (200,
  309, 349, 297, 167 km/h) show the same car, same size, same place. The car also shrinks from ~28 % of the frame width at rest to ~16 %
  at 349 km/h (arm +245 cm and FOV +14 deg together).
- Why JC sees it: a hypercar's punch is read from the car pulling away from the camera and diving toward it under braking; here a
  7-speed pull from 160 to 349 km/h and a 349 -> 160 km/h stop look like a still frame with a changing number.
- Fix: replace the saturating location lag by an arm that answers acceleration: a spring-damper (1.5-2 Hz, zeta 0.7) on a_long, about
  +60 cm per g of drive and -80 cm per g of braking, on top of a modest speed base (e.g. 720 -> 820 cm from 0 to 97 m/s) so the car keeps
  ~20 % of the frame width at top speed; a small speed-scaled camera vibration above ~55 m/s (deterministic sines like the existing hit
  shake, 0.2-0.5 deg) and a short FOV kick on each upshift. Check on the launch render: cam_dist moves >= 80 cm between 30 and 97 m/s
  under throttle and under braking, 39f still met.

### 5. MEDIUM - jumps have no air: the camera rises with the car, so the car sits still in the frame for the whole flight
- Evidence: `Saved/RJTest/l2b1g1r_car_ramp_jump.csv` (40 m/s off the 10 deg ramp): the car's z goes 55.7 -> 844 cm (apex t 5.25) -> 52.7
  at the landing t 6.5, and the camera z follows it almost 1:1 (255 -> 961 -> 410 cm); the camera pitch only drifts -5 .. -22 deg with the
  path. Frames t 4.8 / 5.3 / 5.9 of `l2b1/render/l2b1g1r_car_ramp_jump.mp4`: the car is at the same screen spot as on the road; only the
  shadow far below tells it is 8 m up (60 m/s jump: 11 m up, same picture).
- Fix: in Falling, let the pivot's height lag strongly (e.g. follow 30 % of the climb, catch up on the way down at ~3 /s) and pitch the
  camera to keep the car framed (+-12 deg max), so the car visibly rises in the frame, hangs and drops back; keep the existing landing
  shake. Check: the car's screen centre moves >= 15 % of the frame height between take-off and apex on car_ramp_jump, 39f still met.

### 6. MEDIUM - the front wheels do not visibly steer at driving speed, and a drift shows no counter-steer
- Evidence (the shown front angle = the model's steer angle d, `steer_deg`, capped by the speed lock): median with |steer| > 0.5 at
  > 15 m/s: 4.4 deg on `l2b2g2c_car_corner_20_T.csv` (72 km/h), 1.17 deg on `car_corner_40_T` (144 km/h, while the car turns 17 deg/s),
  0.27 deg on `car_corner_80_T`, 1.4-1.85 deg in `car_slalom_T`; in the drifts 1.0-1.8 deg INTO the turn (`l2afg1r_car_drift_kb_L.csv`
  t 3.05: steer -1, steer_deg -0.97, slip 30.7 deg). Frames t 2.0 / 2.6 / 8.6 of `l2af/render/l2afg1r_car_drift_kb_L.mp4` (2x crop): the
  car slides 30-40 deg sideways with its front wheels parallel to the body and the rear wheels' locked white mark standing still.
- Why JC sees it: from the chase camera the front wheels look locked straight in every corner above ~60 km/h, and the drift lacks the
  one visual that sells it (front wheels pointing along the slide).
- Fix (visual only, the model keeps d): shown front angle = sign(St) x max(|d|, |St| x VisLock(v)), VisLock ~20 deg at <= 15 m/s easing
  to ~7 deg at 97 m/s; while slip > 8 deg the shown fronts point along the velocity (counter-steer = -slip, clamped +-25 deg), blended in
  0.15 s. Log it as its own column so rule 36s keeps checking the physical d.

### 7. MEDIUM - the crash camera is too tight: the car is thrown back at the camera and fills the frame; a 170 deg/s pitch whip on the drop
- Evidence: `l2b2/render/l2b2g2r_car_crash_60.mp4` frames t 1.5 / 1.7 / 3.1 / 5.3: the car standing on its nose or tail spans the whole
  frame height (the frame check flagged t 1.67 at the bottom edge); the bounce (-3.4 m/s out) brings it ~6 m back toward a camera that does
  not retreat (`l2b2g2r_car_crash_60.csv` cam_dist 957.6 at the hit -> 803.3 at touchdown t 3.15 -> 727.9 at rest). Drop crash
  `l2b2g2c_car_crash_drop_T.csv`: during the 40 m fall the camera looks down at -53 .. -58 deg, and at the body contact (t 4.817) it whips
  up to -18.5 deg in ~0.6 s with steps of 2.5-2.9 deg per frame (~170 deg/s); rule 39 only limits the YAW after a crash (<= 45 deg/s).
- Fix: when a crash launches, back the camera off to a crash arm (the jet robot's CrashCamArm idea, ~1200-1400 cm for the car) measured
  from the car's CURRENT position, so a car flying toward the camera pushes it back (keep >= ~900 cm camera-to-car); limit the camera
  pitch rate to the same <= 45-60 deg/s as the yaw in and after a crash; cap the arm's tilt in a long fall at ~-35 deg. Add the pitch rate
  to rule 39 for crash rows.

### 8. MINOR (known PENDING, but visible) - the drift has no tyre smoke, no skid marks, no squeal, and the car is silent
- Evidence: `Saved/RJTest/l2afg1r_car_drift_kb_L.csv` has no cue at all (rule 42a: "no cue log written"); rules 38b / 42b PENDING in
  every 2A-fix / 2B1 / 2B2 gate; frames t 1.6-3.2 of the drift MP4 show a clean ground behind a 30-40 deg slide. Rule 38b's own text
  said smoke and squeal "come with 2B / phase 5"; 2B is done without them.
- Fix: put placeholder rear-wheel smoke (Niagara, rate by slip x speed), a skid-mark ribbon / decal and the squeal / engine-rpm cues in
  now, not in phase 5: the drift is one of the G1 scenes ("a drift with tyre smoke") and it is the first thing JC will try.

### 9. MINOR - HUD on a phone-size frame: the control card is unreadable and the health bar reads as part of the tachometer
- Evidence: `l2af/render/l2afg1r_car_launch.mp4` t 8 (960 x 540, the review size, close to a phone held sideways): the km/h figure (cap
  ~35 px = 6.5 % of the height) and the gear (3.9 %) read well; the "km/h" label is 2.2 %; the car control card (top right, first ~10 s
  of every drive) has glyphs of ~5-7 px (~1-1.3 % of the height: `RJHUD.cpp` `Text(Lines[i], ..., 0.95f * S)`, 26 S line pitch) - not
  readable on a phone, and only just at 960 px; the 10 lime segments under the gauge are the health bar (`RJHUD.cpp` ~206-217), unlabeled,
  in nearly the same lime as the RPM arc and right under it, so it reads as a second rev bar (it shows full at 0 km/h and at 349 km/h).
- Fix: size the card by the screen height like the gauge (text cap ~2.2-2.5 % of H, card ~40 % of W, or 5 key lines only: throttle /
  brake-reverse / steer / handbrake / transform); give the health bar a label or icon and a colour distinct from the tach arc (or move it
  away from the gauge); a dark rounded plate behind the gauge cluster for bright city streets.

### 10. MINOR - the speedo counts vertical speed and the gear freezes during a crash
- Evidence: the Drive HUD prints `P->GetSpeed()` (3D speed, `RJHUD.cpp` ~97), so it climbs 144 -> 149 km/h while the car falls off the
  ramp (`l2b1g1r_car_ramp_jump.mp4` t 5.9 / 6.3, ground speed 40.04 m/s = 144 km/h) and jumps 28 / 22 / 13 / 18 / 33 / 6 km/h while the
  car tumbles (`l2b2g2r_car_crash_60.mp4` t 1.5-3.4); the gear stays "4" from the hit (t 1.3) until `car_crash_end` (t 5.65), including
  ~1.5 s standing at 0 km/h (frames t 4.3 / 4.9 / 5.3).
- Fix: in Drive show the ground (wheel) speed |vL| or the horizontal speed; during a crash show the gear as "N" (or hide the gauge) and
  the speed as the horizontal speed.

### 11. NIT (process) - the review pipeline cannot see the 60 fps camera / contact problems above
- Evidence: the rendered MP4s capture every 2nd frame (with `car_cap_div` 2 for the wheels), which hides problem 3 completely; rule 39
  checks yaw rate, pivot height and occlusion but not the arm-length step (problem 2 passed with a 444 cm one-frame jump), not the camera
  pitch rate after a crash (problem 7), and 39f skips look-input rows (where the bus framing failed).
- Fix: render the contact scenarios (car_wall_graze, car_wall_30, car_props, car_crash_*) every frame; add the rule 39 rows named in
  problems 2, 3 and 7 and a "drift turns the car" row 38c (problem 1).

## Checked and fine (no change asked)
- Launch / brake / grip numbers (2A fix gate, re-read from the 2B2 suite): 0-100 km/h 2.883 s, 0-97 m/s 40.5 s, 100-0 km/h 31.21 m,
  corner_40 1.19 g at 17.4 deg/s, slalom response clean; 7 gears with sensible shift points (gear 2 at 102 km/h, 4 at 200, 7 at 309).
- Reverse (`l2afg1r_car_reverse.mp4`): R on the HUD, 4 m/s^2 to 8.3 m/s (30 km/h), right steer swings the nose left (correct for
  reverse), the camera stays within ~12 deg of behind the body at 713 cm, the car fully in frame (lowest corner >= 0.12 of the height).
- Wheel spin (`l2af/render/wheel_strip.jpg`, `wheel_crop_check.json`): forward every captured frame at 5 / 20 m/s, never still or
  backward; blur rim covers the mark at 60 / 97 m/s; reverse rolls backward; handbrake-locked rears show 0 rpm (as rule 35 asks).
- Camera at rest / launch / drift / reverse: car fully in frame (39f worst 0.149 / 0.125), drift look heading = 0.6 body + 0.4 velocity
  as 3.3 says, yaw follow <= 39 deg/s in the drift, no snap after a teleport beyond the first frame, smooth over kerbs and stairs (no
  camera z jerk > 3 cm/frame on car_steps / car_kerbs).
- The km/h figure and the gear on a 960 x 540 frame.
- Not checked here: anything on the real car model (phase 4+), the fold / unfold, audio (none exists yet), the city at night.

## Summary
PARTIAL. The proxy drives like a credible hypercar in a straight line, brakes and corners at believable arcade-real numbers, reverses
correctly, and its wheels roll the right way without strobing; the camera frames the car well at rest, at speed, in reverse and in the
drift. Three majors JC would feel at once: (1) the handbrake drift turns the path at ~5 deg/s (0.4 g, a third of plain grip) and
speeds the car up 35 -> 49 m/s, so it is useless for city corners; (2) the camera arm snaps 4.4-4.8 m in one frame when a bus or van
enters it; (3) after a wall graze the car stays nosed into the wall and stutters at 30 Hz (20 cm / 58 cm actor steps, real travel
~23 m/s against a 35 m/s speedo), which the every-2nd-frame review MP4s hide. Mediums: a camera frozen above ~105 km/h (lag clamp
saturated), jumps without air (camera rides with the car), front wheels that never visibly steer above ~60 km/h and no counter-steer,
a too-tight crash camera with a 170 deg/s pitch whip. Minors: no smoke / skid / sound yet, an unreadable control card and an unlabeled
health bar on a phone-size frame, a speedo that counts vertical speed, and review rules that cannot see 60 fps camera problems.
