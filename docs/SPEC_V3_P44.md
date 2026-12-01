# Robot Jet World — SPEC v3 addendum for P44 (controls, combat, enemies, crash, falls, rolls)

Addendum to `docs/SPEC.md` v2 (and its P40-P42 block). Where this file and SPEC v2 disagree, this file wins for the items
below; everything else in SPEC v2 and `docs/build/cpp_interfaces.md` stays binding. Written Fri Nov 27 2026 by the spec
writer from three research reports (Tripo inventory, controls audit + research, combat/enemy/crash design) and the lead's
reading `docs/P44_PLAN.md`.

**Tags.** **[JC]** = his words or a direct consequence of them. **[proposal]** = our design for one of his items (numbers,
methods; he did not specify them). **[addition]** = something he did NOT ask for; kept minimal, switchable, and listed in the
questions box (section 12). **[research]** = a measured or sourced fact from the reports.

Note on sources: the combat report reached the spec writer cut off after its "Destruction and player death" finding
(mid-sentence at "New ERJMode Dead"). Its summary (crash phases, roll types, 9 scenarios, check_rules 16-19) was complete;
the parts after the cut (crash details, test list) are filled in here by the spec writer and marked **[spec writer]**.

---------------------------------------------------------------------------------------------------------------------
## 0. JC's words (P44, verbatim; Fri Nov 27 2026, after playing the Mac build with the Xbox pad)

> "All right, everything looks good. Only things I notice is that the controllers are a bit weird when it comes to running
> in humanoid form. We want the controllers to feel like a normal game for when a person is running around. Calling
> animation should also be a little bit more natural as well, instead of a static looking fall with one foot down. Tripo
> should have some falling animations, and controllers for flying should also be adjusted. And we also need to add other
> animations such as fighting and such as punching and shooting animations. We also need to add a shooting for the fighter
> jet as well, and the controllers for flying the jet should be adjusted as well. It's very hard to control the fighter jet
> at the moment. Take inspiration from other flying games that are easy to maneuver and other humanoid or human animations
> and controllers for the running animations and human animations as well. At the moment, the body of the humanoid is
> swaying left and right when controllers are moving, which is unnatural. The human doesn't do that whenever they're running
> on the floor. So fix that. And also for flying the plane, this is very difficult, so fix those things. Had some enemy
> humanoid fighter jets to play test the mechanics of everything. Add some variation to the roll when the landing roll is
> longer. Because of longer speeds, there should be more variation to the roll so that it doesn't look like a looping roll.
> We should have 3 different types of rolls so that it just looks like more natural as well. And add some more natural
> animations for when the fighter jet hits a building instead of bouncing off of it. We should, if the user hits a building
> while flying as a fighter jet, it should transform into a humanoid and fall downward to the ground with a falling
> animation, facing upward, falling down. And then once they fall on the floor, there should be a standing up animation as
> well. Trippo should have these available for humanoids via the CLI."

Dictation fixes (lead): "Calling animation" = falling animation; "Had some enemy" = add some enemy; "Trippo" = Tripo.

### 0.1 His items (numbered once; every later section points back here)
| # | JC's item (his words, shortened only by cutting) | Section |
|---|---|---|
| J1 | "the controllers are a bit weird when it comes to running in humanoid form ... feel like a normal game" | 1 |
| J2 | "the body of the humanoid is swaying left and right when controllers are moving ... So fix that." | 2 |
| J3 | "falling animation ... more natural ... instead of a static looking fall with one foot down. Tripo should have some falling animations" | 3 |
| J4 | "controllers for flying ... It's very hard to control the fighter jet ... Take inspiration from other flying games that are easy to maneuver" | 4 |
| J5 | "other animations such as fighting and such as punching and shooting animations" | 5 |
| J6 | "a shooting for the fighter jet" | 6 |
| J7 | "[add] some enemy humanoid fighter jets to play test the mechanics of everything" | 7 |
| J8 | "variation to the roll when the landing roll is longer ... 3 different types of rolls" | 8 |
| J9 | "if the user hits a building while flying as a fighter jet, it should transform into a humanoid and fall downward to the ground with a falling animation, facing upward ... then ... a standing up animation" (instead of bouncing) | 9 |
| J10 | "Trippo should have these available for humanoids via the CLI" | 10 |

### 0.2 What P44 overrides in SPEC v2
- SPEC 0 "Not built: enemies, weapons, damage/death" -> enemies and weapons are now asked for [JC J5-J7]; health and death
  are the minimal support they need [addition].
- SPEC 0.1 Q5 (natural lean + slow sharp turns) -> JC chose the normal-game feel: arcade turning becomes the default,
  the old behaviour stays behind a switch ("Heavy").
- SPEC 2.1 movement numbers (accel 10, braking 14, 0.6 g lateral cap, turn-first cornering, lean up to 31/20 deg) -> section 1-2.
- SPEC 2.2 pad = "AC7 Standard" was really Expert [research]; the jet "never dies" and wall bounce -> sections 4 and 9.
- SPEC 2.6 on-foot camera recentre -> section 1.4.
- SPEC 1.3/1.4 A_FallLoop content and its 1 s start -> section 3.

---------------------------------------------------------------------------------------------------------------------
## 1. J1 — Robot running controls that feel like a normal game

### 1.1 Diagnosis [research, controls audit of the code]
Five causes, all in code and tuning (the pad and engine input work):
1. Velocity turns at most 0.6 g lateral (`URJMovement::CalcVelocity`): ~16 deg/s at the 20.5 m/s run; a 20 deg correction
   takes ~1.25 s.
2. Turn-first cornering: input > 30 deg off the velocity brakes to 7.5 m/s before turning; a 90 deg corner costs ~3.5 s,
   a reversal ~3.7 s (normal games: 0.3-0.5 s).
3. The visible lean (section 2) rolls the whole 8 m body up to ~20 deg on each steer.
4. `MoveWorld()` maps the stick through `MoveLatchYaw` (the camera yaw frozen when the stick was first pushed) while the
   drone-follow camera keeps swinging behind the velocity for ANY input direction; moving the stick > 30 deg re-latches at once
   and the move direction jumps by the camera's swing (often 45-90 deg): the robot turns by itself and can run in circles.
5. Slow two-step speed: 0 -> run 2.05 s, stop 1.46 s + a two-step planted stop up to 1.2 s; the pad picks walk (< 0.5 stick)
   or run, no analog speed.

What normal third-person games do [research]: camera-relative input read from the live camera every frame; velocity changes
direction almost at once (UE CharacterMovement friction steering ~0.1-0.15 s); the body yaws toward the input at 500-720 deg/s
(UE 5.9 template RotationRate 500); sharp reversals play a pivot instead of an arc (Epic Game Animation Sample); lean is tiny or
none; the camera does not auto-swing its yaw while the player runs sideways.

### 1.2 Design [proposal]
**Movement (`RJMovement.cpp` `URJMovement::CalcVelocity`), new default path "Normal":**
- Velocity direction turns toward the input at a speed-dependent rate `TurnRateDeg(v)` = lerp(720 deg/s at <= 3.5 m/s,
  300 deg/s at 20.5 m/s). A 90 deg corner at full run takes ~0.3 s with <= 10 % speed loss.
- Corners 60-135 deg: speed loss capped at 10 %.
- Reversal (> 135 deg at > 8 m/s): a pivot: shed speed to ~45 % in ~0.15 s while turning at 720 deg/s, then re-accelerate;
  the clip is `A_Pivot_L/R` (section 1.3); total ~0.6 s.
- From standstill: face-and-go at 600 deg/s with acceleration already on (not turn-then-go). A stick flick > 50 deg at
  standstill plays `A_TurnInPlace_L/R` while the body yaws.
- Retire `LateralAccelG`, `CornerDeg`, `CornerSpeed`, `ReversalDeg` from the default path; keep them under
  `URJTuning::MoveScheme = Heavy` (the old SPEC 2.1 feel, also used by the film bot if its replay depends on it).
- Keep the trunk/wall code paths, foot IK, stance-foot lock and the fold entry rules (SPEC 2.3) unchanged.

**Tuning (`RJTuning.h` + `DefaultGame.ini`):**
| Key | Old | New | Effect |
|---|---|---|---|
| `Accel` | 1000 | 3000 | 0 -> 20.5 m/s in ~0.68 s (UE template's 0.24 s x ~2.1 for an 8 m body) |
| `Braking` | 1400 | 4000 | run -> stop ~0.5 s |
| two-step planted stop | <= 1.2 s | <= 0.5 s | `StopPlantMaxTime` 0.5 (new) |
| `FacingMaxRateDeg` | - | 720 | body yaw rate (<= 30 deg/frame at 60 fps, check_rules 13) |
| `PivotRateDeg` | 240 | 720 | |
| `TurnRateWalkDeg` / `TurnRateRunDeg` | - | 720 / 300 | new |
| `PivotEnterDeg` / `PivotKeepFrac` / `PivotShedTime` | - | 135 / 0.45 / 0.15 | new |

**Pad analog speed (`RJCharacterModes.cpp` TickRobot + `RJPlayerController.cpp`):** radial dead zone 0.15 (was 0.2), linear
direction. Stick 0.15-0.55 = walk 2.5-4.4 m/s; 0.55-0.9 = jog 8-14 m/s (the existing walk/run phase blend; no Tripo jog
preset exists); >= 0.9 = run 20.5 m/s. Keyboard: W = run, Ctrl/Alt held = walk (unchanged).

### 1.3 Clips for J1 (char anims role)
- `A_Pivot_L`, `A_Pivot_R` (~0.6 s at run): plant, shed speed, turn 180 deg, push off. Source: Tripo `preset:turn` (v2.5,
  to buy, section 10) for the upper body and stepping, our IK for planted feet; procedural fallback from A_Run contacts.
- `A_TurnInPlace_L90/R90` (~0.5 s) and `_L180/R180` (~0.8 s) from idle: `preset:turn` full body (stepping feet + root yaw,
  feet locked by IK), else procedural from A_Walk steps.
- Jog: no new clip (walk/run blend). Strafe: section 5.3.

### 1.4 On-foot camera and input frame [proposal] (`RJCharacter.cpp` MoveWorld/UpdateMoveLatch, `RJCharacterCamera.cpp` TickCamera)
- `MoveWorld()` maps the stick through the LIVE camera yaw (`CamRot.Yaw`) every frame. Remove the 30 deg re-latch snap
  (`MoveRelatchDeg`). Keep the old latch behind `OnFootInputFrame = Latched` (film bot only, if needed).
- Drone-follow yaw only lazily: <= 45-60 deg/s, after 2 s without look input, and ONLY while the stick is within +-10 deg of
  straight forward (that cone means "keep the current heading", so it cannot spiral). Never auto-swing yaw while a sideways or
  back input is held. Pitch recentre stays. Fast follow (220 deg/s) only after a reversal from standstill once the stick is
  released.
- User setting `OnFootCameraFollow` {Lazy (default), Off}.

### 1.5 Quick no-code A/B [proposal]
Before the code change, the lead may hand JC an ini override (`[/Script/RobotJetWorld.RJTuning]` bArcadeTurning=True,
MaxVisibleLeanDeg=0, MaxLeanDeg=0, Accel=3000, Braking=4000, PivotRateDeg=600) to confirm the diagnosis on the pad. This
does not fix cause 4 (camera frame), which needs code.

### 1.6 Tests (J1)
Scenarios (bot, L_Test street area; keyboard and `-rjslatepad` pad paths): `corner90_run`, `reversal_run`, `start_stop`,
`stick_wiggle` (+-30 deg at 2 Hz for 4 s at run), `side_hold` (stick held 90 deg right for 6 s: camera must not spiral),
`analog_bands` (stick 0.3 / 0.7 / 1.0). Rules (check_rules 16):
- 90 deg corner at run: velocity within 10 deg of the new heading in <= 0.45 s; speed loss <= 10 %.
- Reversal at run: heading reversed in <= 0.8 s; feet never skid (foot-flat intervals keep the foot within 5 cm).
- 0 -> 19.5 m/s in <= 0.75 s; run -> < 0.5 m/s in <= 0.6 s (incl. the planted stop).
- `side_hold`: camera yaw changes <= 15 deg over the 6 s; the robot's path curvature < 2 deg/s (no circles).
- `analog_bands`: speed settles in the band for each stick level.
- No body-yaw step > 30 deg/frame (existing rule 13).

---------------------------------------------------------------------------------------------------------------------
## 2. J2 — No left/right body sway when steering

### 2.1 Diagnosis [research]
The sway JC saw is the visible lean: every frame `TickPose` rolls the `body` bone about `root` by atan(a_lat/g), shown up to
`MaxVisibleLeanDeg` 20 deg, fully on above 14 m/s. Each stick correction at run tilts the 8 m robot ~20 deg (head ~2.7 m
sideways) and back. The run clip's own side motion is small and human-like (centroid +-22 cm, ~2.8 % of height).

### 2.2 Design [JC + proposal] (`RJCharacter.cpp` TickPose)
- Visible roll lean = 0 by default. Optional, off by default: <= 2.5 deg additive only above 15 m/s on turns lasting > 0.3 s,
  eased at 3/s (`MaxVisibleLeanDeg` 0, `LeanMinTurnTime` 0.3).
- Keep the small pitch into acceleration (max 3-4 deg) and the 5 cm footfall dip.
- Keep the clip's own gait motion and the P37 core rotation (SPEC rule 4: TORSO yaw >= 17 deg, roll >= 8 deg at sprint,
  film ~18.8 / 9.4). The owned Tripo run preset's chest roll (+-15.2 deg) is NOT used; the run keeps the film's ~9.4 deg.
- Melee, aim and shooting force the lean to 0 as well (section 5).

### 2.3 Tests (J2)
check_rules 17: on foot (modes 0/1 and land), |`lean_vis`| <= 3 deg on every frame of every scenario (replaces the old
corner-lean report, rule 11); `stick_wiggle` head-bone lateral offset from the capsule axis <= 0.5 m; rule 4 still passes.
If JC still sees sway after this, the next lever is the clip's torso roll (9.4 -> ~5 deg) — that touches his P37 "rotation of
the core", so it is a question for him, not a default (section 12, Q8).

---------------------------------------------------------------------------------------------------------------------
## 3. J3 — A natural fall (not "a static looking fall with one foot down")

### 3.1 Diagnosis [research]
After an unfold the robot holds the film's reach pose (`A_FallPose`, frame 464: one foot reaching down). `A_FallLoop` starts
only after 1 s and is subtle. In long falls (high unfolds, ledges) this reads as a static pose.
Tripo [research]: the robot's rig (v2.5) has `preset:fall`, already owned (task 4198eeab). It is a 3.0 s SIDEWAYS
knock-down that ends lying on the left side, no get-up. It is not a free-fall loop. `loco_build` already uses its first second
of arm flail. No Tripo preset (v2.5 or v1.0) is a free-fall loop.

### 3.2 Design [proposal]
- New `A_FallLoop` v2 (char anims; procedural in `loco_build.py`, full body): a 6.0 s NON-repeating loop (three overlapping
  sub-cycles of 2.1 / 2.6 / 3.3 s so no beat repeats inside 6 s): arms windmill/flail asymmetrically (source: owned
  `preset:fall` 0-1.2 s arm flail + the airborne part of owned `preset:jump` + `preset:dive` arms once bought), legs alternate
  bent/kicking (no foot held planted-looking), torso pitch +-6 deg and yaw +-10 deg, head looks down toward the ground.
  Froude slow-down x2.11 applies (airborne parts keep real gravity).
- Timing (`RJCharacterModes.cpp` fall mode): the film's reach pose stays for the first 0.35 s after robot-solo (it is the
  approved unfold end), then crossfades (0.3 s) into `A_FallLoop` v2. Short falls (predicted fall < 1.0 s) keep the film pose.
- Landing prep: when the predicted time-to-touchdown (the existing capsule sweep) drops below 0.5 s, crossfade back to the
  reach pose `A_FallPose` (0.3 s) so every landing clip (roll, light, heavy) still starts from its matching pose.
- Ledge drops and jumps use the same loop after 0.6 s of falling.
- The crash fall is a different, face-up fall (section 9).

### 3.3 Tests (J3)
check_rules 22: in `unfold_high` (50/150/500 m) and `ledge_fold`: `A_FallLoop` v2 is the clip within 0.7 s of robot-solo when the
fall lasts > 1.2 s; the reach pose is active >= 0.25 s before every touchdown; no landing entered from the loop pose; FOOT_L/R
world height difference varies by >= 0.6 m over each 2 s window (not static). Contact sheet of a 500 m fall for the critics.

---------------------------------------------------------------------------------------------------------------------
## 4. J4 — Jet controls that are easy to fly

### 4.1 Diagnosis [research]
- The pad scheme labelled "AC7 Standard" is AC7 Expert: stick X = roll RATE up to 200 deg/s with no bank limit; you must roll,
  catch, then pull; a diagonal stick spirals or barrel-rolls.
- Auto-level reads only sin(bank) (`Right.Z`): zero when inverted, so the jet stays upside down; its gain against the 8/s rate
  filter rocks the wings after release (damping ~0.5).
- Pitch rate is a flat 50 deg/s at every speed: very wide turns when fast.
- RT / W / Shift above 0.5 go straight to the afterburner (to 400 m/s): holding the trigger like a throttle makes the jet
  supersonic in the city.
- The pad camera's up vector snaps at the vertical: the view flips 180 deg at the top of a loop; no rotational smoothing,
  no roll with the bank.
- Keyboard + mouse (MouseFlight copy): bang-bang roll (full 200 deg/s at 14 deg error, no damping) wobbles; pitch is P-only;
  the aim can run far ahead of the nose; no keyboard pitch keys; a single mouse/trackpad count flips the rig to mouse mode
  mid-flight.

Easy flight elsewhere [research]: the player says WHERE to go and the game flies the plane: automatic proportional bank,
wings level on release (World of Warplanes "level-off rate/zone"), no stall, speed held near cruise with separate boost and
brake, camera behind the flight path. AC7 Standard (stick sideways turns with a slight tilt, no barrel roll); War Thunder
Instructor (mouse sets the direction, the Instructor flies, protects lift, trims); Battlefield 6 Simplified Jet Controls
("look where you want to fly").

### 4.2 Pad: a real "Standard" scheme [proposal] (`RJCharacterModes.cpp` TickJetAttitude, pad branch)
- Left stick X = TURN command: heading rotates about world up at `TurnRate(v)` x stick; the visible bank follows
  automatically at bank = stick x 65 deg (max 75). No barrel roll in Standard.
- Left stick Y = pitch rate about the jet's right axis (stick back = nose up; the I invert toggle stays), response curve
  exponent 1.6. Loops stay possible.
- Release = wings level by a critically damped PD on bank = atan2(Right.Z, Up.Z) (so inverted levels the short way), max
  150 deg/s, no overshoot.
- LB/RB yaw 15 deg/s (was 20).
- `TurnRate(v)`: 60 deg/s from 25 to 100 m/s, 45 at 200, 25 at 400 m/s (pitch rate uses the same curve).
- LT + stick back = high-G turn x1.4 while the speed bleeds 15 m/s^2.
- Soft pitch level-off [proposal]: stick neutral and |pitch| < 12 deg -> pitch eases to 0 at 10 deg/s (hands-off = straight
  cruise).
- The current roll-rate mapping is kept as `JetScheme = Expert` (user setting).

### 4.3 Throttle [proposal] (`RJPlayerController.cpp`, TickJet, `RJMovement.cpp` PhysJet)
- RT analog: 0 = cruise; 0-0.85 = target speed cruise -> `JetMaxSpeed`. Afterburner only on RT > 0.9 held 0.25 s, or pad A
  held in the jet. Keyboard: W = throttle up to the normal max, Shift held = afterburner, S = brake.
- City tuning: `JetCruise` 7000, `JetMaxSpeed` 18000, `JetMinSpeed` 2500; `AfterburnerMaxSpeed` 40000 kept (JC P40).
- Climb speed loss x0.5 (`ClimbBleedScale` 0.5): a held loop keeps ~60 % of cruise.
- The P40 afterburner, sonic boom and their rule 14 stay; only the way you reach them changes.

### 4.4 Keyboard + mouse [proposal] (TickJetAttitude, mouse branch; War Thunder Instructor style)
- Target bank = clamp(6 x lateral aim error in deg, +-80) when the error > 2 deg, else level.
- Roll by PD on bank error (Kp 5/s, Kd 0.35, cap 180 deg/s) instead of clamp(L.Y*4).
- Pitch by PD on vertical error (Kp 4/s, Kd 0.3, cap 60 deg/s, speed-scaled by `TurnRate(v)`).
- The aim is clamped to 40 deg off the nose (dragged along with it).
- A/D roll override only while held, then auto-level. Arrow keys = a Standard-style keyboard stick (pitch/turn) for trackpad
  players.
- Pad -> mouse mode switch only on a key press or a mouse delta > 2 deg/frame, never on a single count.

### 4.5 Jet camera [proposal] (`RJCharacterCamera.cpp` TickCamera, jet rig)
- Follows the velocity with rotational smoothing (time constant ~0.15 s yaw/pitch).
- Up vector by parallel transport (previous camera up re-orthogonalised to the new direction), never world-up switching:
  loops never flip.
- Rolls 30 % of the jet's bank in Standard.
- Arm 14-16 m back, +4 m (was 12 m). FOV by speed unchanged (P40 cap 88).

### 4.6 Assists [proposal]
- Pull-up assist: sphere sweep (radius 300 cm) along the velocity for 2.0 s against the GROUND only (buildings crash, section 9);
  adds lift only at <= 3 g; also active from -8 m/s down when the stick is neutral. Off from a transform press on (as now).
- Building avoidance is NOT added for the player (a building hit is now JC's crash).

### 4.7 Tests (J4)
Scenarios: `jet_standard_turn` (pad: full stick right 6 s at 80 / 200 m/s), `jet_release_inverted` (roll inverted on Expert,
switch to Standard, release), `jet_release_bank` (60 deg bank, release), `rt_hold` (RT 0.8 held 12 s), `rt_full`
(RT 1.0 held), `jet_loop_pad` (stick back held through a loop), `kbm_aim_flick` (aim 90 deg right in 0.2 s), `pad_mouse_noise`
(pad flight with a 0.5 deg/frame mouse jitter). Rules (check_rules 18):
- Standard: |bank| <= 75 deg; no roll past 90 deg without Expert; full stick turn rate within 10 % of `TurnRate(v)`.
- Release: bank < 5 deg within 1.5 s (also from inverted); overshoot <= 5 deg.
- `rt_hold` at 0.8: speed <= `JetMaxSpeed`, `ab` = 0 throughout. `rt_full`: afterburner lights after >= 0.25 s.
- Loop: camera yaw step <= 20 deg/frame; camera never upside-down relative to the jet's up by > 120 deg.
- Mouse: bank error oscillation decays (no more than one overshoot > 5 deg).
- `pad_mouse_noise`: the rig stays in pad mode.
- Rule 14 (afterburner/boom) still passes.

---------------------------------------------------------------------------------------------------------------------
## 5. J5 — Robot fighting: punching and shooting

### 5.1 Inputs [proposal] (free today on foot [research]: RT, LT, X, B (pause menu only), mouse buttons, V, N, d-pad)
| Action | Keyboard + mouse | Pad |
|---|---|---|
| Fire blaster (hold = auto) | LMB | RT |
| Aim (over the shoulder) | RMB hold | LT hold |
| Punch (tap up to 3 = combo) | V or MMB | X |
| Enemies on/off (playtest) [addition] | N | D-pad Down |
| Reserved (later dodge) | - | B |
`FRJInput` gains `Fire` (0..1), `bAim`, `bMeleeEdge`, `bMissileEdge`, `bEnemiesToggleEdge`. The transform press cancels aim.
Re-latch: an RT used for FIRING in the last 0.5 s before a fold does NOT carry over as jet throttle/afterburner (the SPEC 2.3
carry-over stays for Shift). The HUD control card and HOW_TO_PLAY gain the new lines.

### 5.2 Melee: 3-hit punch combo [JC "punching"; numbers proposal]
| Hit | Clip | Length | Hit event | Damage |
|---|---|---|---|---|
| 1 | `A_PunchJab_L` | 0.45 s | 0.16 s | 10 |
| 2 | `A_PunchCross_R` | 0.50 s | 0.18 s | 15 |
| 3 | `A_PunchHook_R` | 0.60 s | 0.22 s | 30 + knockdown on robots |
- Combo window: from the hit event to recover (~+0.35 s); one early press is buffered; 0.8 s without a press resets.
- Hit test at the `hit` event: sphere sweep r 1.4 m from the fist bone (HAND_L/R) over the last 2 frames on the new RJWeapon
  channel, plus a fallback overlap sphere r 2.5 m at 4.5 m ahead, 5.5 m up.
- Melee magnetism: an enemy robot within 12 m and a 50 deg cone of the input/camera direction becomes the target; the robot
  turns to it (at `FacingMaxRateDeg`) and lunges up to 10 m/s in the windup so the fist arrives 3.5-4 m from its capsule.
- Running punch: above the walk band, speed brakes to 6 m/s over 0.2 s (planted feet, no skid), then the punch plays in place.
  Foot lock on; lean/roll forced to 0 [JC J2].
- Against jets / in the air: no lunge, the punch whiffs.
- Hit stop: 0.05 s time dilation on both actors on hit 3; camera kick; `NS_PunchImpact` at the fist.

### 5.3 Shooting: arm blaster [JC "shooting"; weapon choice = proposal, default per P44_PLAN]
- Mesh `SM_ArmBlaster` (procedural Blender barrel + housing, robot paint `MS_Robot` material) on socket `Muzzle_R` under
  FOREARM_R (added with `URJEditorLib::add_skeleton_socket`). Deploys from the forearm in 0.15 s on the first aim/fire (cue
  `blaster_deploy`); hidden whenever stage 43 is not the only visible stage (all transforms, the jet).
- Hitscan: trace from the camera through the screen centre to 1500 m (RJWeapon), then muzzle -> that point (walls next to the
  robot block). 12 damage, 6 shots/s. Heat +9 per shot, cools 35/s after 0.4 s; at 100 it overheats 1.5 s with a vent hiss.
  No ammo, no reload.
- Bullet magnetism: mouse 1 deg, pad 3 deg toward an enemy hitbox. Pad aim assist in aim mode: snap to a target within 8 deg
  in 0.15 s, aim friction 0.5x over an enemy.
- Cosmetic tracer `NS_BlasterBolt` at 600 m/s (never decides the hit); impact by surface (sparks + scorch decal on hard, dust on
  soft, spray on water); recoil 0.3 deg camera kick + additive `A_ShootRecoil_R`.
- Upper body: aim layer `A_ShootAim_R` (from Tripo `preset:shoot`, v2.5, to buy) on the arms + a procedural TORSO yaw twist
  toward the aim (up to +-70 deg while running; hip fire allowed while running). Yaw twist only, never roll [J2].
- Aim mode (RMB / LT held) [proposal]: over-the-shoulder camera (arm 9 m, horizontal FOV 55, mouse sensitivity x0.6), speed
  capped to the walk band, body faces the camera yaw. No strafe preset exists in either Tripo set [research], so sideways/back
  input turns the LOWER body toward the movement (up to +-90 deg) while the upper body counter-twists to the aim; straight
  back plays A_Walk at a negative rate. If the capture looks wrong, char anims builds procedural `A_StrafeWalk_L/R` from the
  walk gait + IK (phase 2).
- Anim runtime: `FRJAnimProxy` gets a third, per-bone masked layer (upper body: TORSO, arms, hands, HEAD; legs and `root`
  untouched) for aim/shoot/hurt/punch-arms, plus a procedural TORSO yaw twist. Full-body clips (punch combo with footwork,
  knockdown, get-up) use layers A/B as now.

### 5.4 Hit reactions [proposal]
- Blaster and gun hits never stagger the player (additive `A_HurtFlinch` on the upper layer, from Tripo `preset:hurt` (v2.5)
  or `hit_to_head` / `hit_to_body_01` (v1.0)).
- An enemy's 3rd punch, or a missile >= 40 damage on a robot, knocks the player down: the crash path from its landing on
  (section 9: `A_KnockBack` -> `A_LandBack` -> `A_GetUpBack`).

### 5.5 Clips for J5 (char anims)
| Clip | Type | Source |
|---|---|---|
| `A_PunchJab_L`, `A_PunchCross_R`, `A_PunchHook_R` | full body (footwork, weight shift) | Tripo v1.0 `box_01/02/03` (recommended route); fallback: procedural/keyed using v2.5 `preset:slash` arm arcs with fists |
| `A_KickFront_R` (optional, phase 2) [addition] | full body | v1.0 `front_kick_01` |
| `A_ShootAim_R`, `A_ShootRecoil_R` | upper body | v2.5 `preset:shoot` |
| `A_HurtFlinch_F/L/R` | upper body (+ small pelvis offset) | v2.5 `preset:hurt`; v1.0 `hit_to_head`, `hit_to_body_01` |
| `A_KnockBack` | full body | v1.0 `hit_to_head` start + procedural fall onto the back |
Upper-body clips use the `_run_upper_gait` mapping (TORSO takes the chest's world turn, arms `local_split`, legs from our
idle/run IK). Full-body clips: legs and pelvis from the preset, `hip_chain` drives body translation, IK only to lock foot
contacts, ground clamp on the lowest `group_pts` point (wings/canopy never go through the ground); TORSO = 50 % blend of
Pelvis and Spine02 (the robot has no CHEST group). Speed-up per clip: x1.3-1.6 for combat/recovery (the full x2.11 Froude
slow-down makes them 5-6 s long), full x2.11 only for airborne parts.

### 5.6 Tests (J5)
Scenarios `melee_combo` (dummy enemy robot at 10 m: approach, 3 taps), `melee_running` (punch at run), `blaster_static`,
`blaster_running_strafe`, `aim_mode_walk`. Rules (check_rules 19, combat part): each hit event lands within 4 m of the target
capsule; hit 3 knocks the dummy down; no foot skid during punches; `lean_vis` 0; damage numbers match the table; heat
overheat at the 12th continuous shot (+-1); the blaster hidden whenever stage 43 is not the only stage; no shot passes through
a wall next to the muzzle.

---------------------------------------------------------------------------------------------------------------------
## 6. J6 — Jet guns

### 6.1 Nose guns [JC "shooting for the fighter jet"; numbers proposal]
- Pad X held / LMB held (X = attack in both forms). Hitscan, 20 rounds/s from sockets `Gun_L`/`Gun_R` on SK_Jet32 (or
  `Gun_Nose`), 5 damage/round, range 1500 m, spin-up 0.12 s, no ammo, 2 s overheat after 6 s of continuous fire.
- Fire direction = the MouseFlight aim if within 4 deg of the nose, else the nose. Gun magnetism 3 deg. Hitscan means no
  lead pipper: you hit what you point at (fits "easy to control").
- Tracer every 3rd round (`NS_Tracer_Jet`, 1200 m/s + jet velocity), muzzle flash, impact sparks/dust/water by surface, cue
  `jet_guns` loop + `jet_guns_tail`.

### 6.2 Missiles [addition, phase 2, switch `bMissiles` default ON after phase 1 passes]
- Pad B / RMB tap. Lock: enemy within 20 deg of the nose and 2.5 km for 1.0 s (HUD diamond turns red + tone).
- `ARJMissile` (pool of 8): proportional navigation N=3, max turn 35 deg/s, launch speed +15 m/s/s to 450 m/s, life 6 s,
  proximity fuse 12 m, 70 damage + 15 m splash. 2 ready, 4 s reload each. Unlocked = dumb-fire.

### 6.3 Jet hitbox [proposal]
The jet sphere is only 3 m for an 8.26 x 7.71 m airframe: add a query-only box on `MeshPivot` rotating with the attitude,
half extents ~420 x 390 x 100 cm in jet form, ~180 x 120 x 400 cm in robot form, switched at the form switch (channel
RJWeapon only).

### 6.4 Tests (J6)
`jet_guns_target` (drone target 600 m ahead), `jet_guns_overheat`, `missile_lock` (phase 2). Rules: hits only when the target
hitbox is within 3 deg of the fire line; 2 s overheat after 6 s; tracers spawn at the sockets; rule 14 unaffected by firing.

---------------------------------------------------------------------------------------------------------------------
## 7. J7 — Enemy transformers to play-test everything

### 7.1 Health and damage [addition: needed for enemies to mean anything; minimal]
- Player 300 HP, regen 40 HP/s after 4 s without damage. Enemies 120 HP (shared across both forms).
- Enemy damage deliberately low: robot blaster 8/shot at 3/s with aim error 2.5 deg + 3 deg x target speed / 100 m/s; jet
  guns 3/round. Attack tokens: at most 2 enemies shoot the player at once (~25 dps worst case, ~11 s to die without regen).
- Player kill times: robot ~1.7 s by blaster or 3 punches + 2 shots; jet ~1.2 s on target with guns, or 1 missile + a burst.
- Invulnerable during knockdown/crash and 1.5 s after a get-up.
- Missile hit on a jet: 8 deg attitude jolt; smoke trail below 30 % health; never a forced transform (only buildings force it).
- Player death [addition, switch `bPlayerCanDie` default ON, `-rjgod` off]: the same parts burst + explosion as an enemy, the
  camera holds and pulls back 2 s, fade, respawn after 3 s at the last safe ground point (on the ground >= 2 s, no enemy within
  500 m; else the tower roof via `ResetToSpawn`), full HP, 3 s invulnerable (blink), tokens reset; input ignored while Dead.

### 7.2 Enemy actor [proposal]
- `ARJEnemy` = subclass of `ARJCharacter` (team flag), possessed by `ARJEnemyController` (plain AController, no navmesh).
  Each tick the AI fills `FRJInput` and calls `SetBotInput` — the same path as the test bots — so enemies fold, dive, unfold
  at speed, roll-chain, crash and land exactly like the player, with the same clips and cues.
- Gate in ARJCharacter when not player-controlled: no TickCamera/TickExposure, no FillLight/LookFill, no look residency or spawn
  pre-warm; 3D (not 2D) boom; reduced loops (jet_roar, jet_afterburner, jet_idle); no CSV row unless `-rjlogenemy`.
- New API `SetAimTarget(FVector)` / `SetBotCamYaw(float)`: the AI flies through the improved MouseFlight PD (In.bPad = false,
  Aim set directly) and runs camera-relative.
- Look: `M_RobotMaster` gains `PaintTint` (vector, default white), `TintAmount` (0), `EyeGlow`, masked to paint by MaskTex G
  metallic < 0.5; enemy palette gunmetal + crimson accents + red canopy/eye glow via C++ MIDs per slot. Player blaster cyan,
  enemy bolts red.
- Performance: 5 rigid-skinned meshes x 691 bones per enemy; `OnlyTickPoseWhenRendered` beyond 300 m; 4 enemies by default
  (`-rjenemies=N`).

### 7.3 AI states [proposal]
- **JetPatrol**: waypoint orbits 300-600 m AGL at 90 m/s.
- **JetEngage**: player within 2 km with line of sight: lead pursuit (aim = target + v_target x dist / 1000 m/s); 1.2 s bursts,
  1.5 s pauses, only within 8 deg and 900 m with a token; break off below 150 m or after 8 s on the tail (90 deg break turn,
  re-engage) so the player gets windows.
- Avoidance: 5 sphere feelers (r 6 m) along the velocity at 2-3 s horizons push the aim along the normal and up; 80 m AGL floor
  except when landing. An enemy that still hits a building takes the SAME crash path (section 9).
- **GroundAssault**: the player is a ground robot > 6 s within 1.5 km: pick a clear 150 m strip (`ARJGameMode::ClearAhead`
  moved to a shared util), descend to ~10 m centroid AGL level at 70-90 m/s, press transform (the P41 film-bot recipe).
- **RobotFight**: run to 25-60 m, circle at walk speed, blaster bursts (accuracy improves while the player stands still), punch
  combo within 8 m.
- **RobotToJet**: player in the jet > 4 s, or > 400 m away, or the robot stuck (< 0.5 m/s with input for 2 s): run, fold, climb.
- **RoofGuard** (roof spawns): idle until the player is within 600 m, then shoot (low-accuracy anti-air); melee if the player
  lands on the roof.
- **Dead**.

### 7.4 Director, spawns, destruction [proposal]
- `ARJEnemyDirector`: pre-spawns and parks all N enemies at BeginPlay after look-ready (no runtime hitch); activates 30 s after
  start or at the player's first transform; default 4 enemies = 2 jets + 2 roof robots.
- Spawn points: PlayerStarts tagged `EnemyAir` / `EnemyRoof` / `EnemyStreet` (content role places them on L_World; L_Test gets
  an auto layout).
- Enemy at 0 HP: `NS_Explosion_Big` (fireball, 6 s smoke column, burning debris) + sound + distance-scaled camera shake; the 670
  rigid parts burst (per-part ballistic offsets in the anim proxy: outward 8-25 m/s + random spin + gravity, 2.5 s); then hidden
  and parked; respawn 20 s later at >= 1.5 km, behind the camera. Fallback if the burst is late: hide + explosion + debris
  Niagara.
- Seeded RNG (`-rjseed`), team check (no friendly fire), N / D-pad Down toggles enemies.

### 7.5 HUD [proposal] (`RJHUD.cpp`, Canvas, same style)
Segmented health bar bottom-left + red vignette below 25 %; robot crosshair + heat arc; hit marker (white X 0.15 s + tick;
red + "ENEMY DOWN" on a kill); damage-direction arcs; enemy markers (red corner brackets + distance, off-screen edge arrows,
health bar under 400 m or recently hit; an 8 m jet at 2 km is 0.2 deg, so markers are essential); jet gun cross, missile lock
diamond and ready pips; crash recovery prompt; death fade; updated control card.

### 7.6 Tests (J7)
Scenarios `enemy_jet_duel` (player jet vs 1 enemy jet, bot pursuit + guns), `enemy_ground_assault` (player robot on the street:
enemy jet must land by unfold + roll and fight), `enemy_roofguard`, `enemy_stuck_escape` (enemy robot boxed in: must fold
and fly within 4 s), `enemy_full_4` (4 enemies, 90 s, player bot circling + firing), `player_death_respawn`.
Rules (check_rules 19, enemy part): <= 2 shooters at once; no friendly fire; every enemy death -> explosion + burst + respawn
>= 1.5 km away 20 s later; enemy transforms pass rules 1-3 and 6-8 like the player's (`-rjlogenemy`); no enemy stuck > 6 s;
enemy building hits take the crash path; respawn point rule for the player. Performance gate (SPEC 5) re-run with 4 enemies
in the street-sprint and 200 m/s low-city-pass scenes; `hitch first <fire|explosion|enemy_spawn>` <= 33 ms.

---------------------------------------------------------------------------------------------------------------------
## 8. J8 — Three roll types for long landing rolls

### 8.1 Today [research]
A fast touchdown (> 28 m/s) chains the film's right-shoulder roll: `A_LandRoll` crossfades from `RollChainLoopEnd` 0.69 back to
`RollChainLoopStart` 0.30 (0.12 s blend) until run speed (80 m/s -> 5 rolls, 148 -> 9, 292 -> 16): the same roll repeated,
which JC sees as a loop.

### 8.2 Design [JC: "3 different types of rolls"; which three = proposal]
| Type | Clip | Build |
|---|---|---|
| R1 right-shoulder dive roll (the film's) | `A_LandRoll` (existing) | unchanged |
| R2 left-shoulder dive roll | `A_LandRoll_Mirror` | mirror of R1: swap L/R groups and negate X (no new motion) |
| R3 forward tuck roll | `A_LandRoll_Tuck` | procedural: TORSO pitch through 360 deg with legs tucked, both hands plant, back contact, feet first out; optional `preset:dive` take-off arms |
- Every roll clip carries the same chain markers in its sidecar: events `chain_in` (dive start) and `chain_out` (before its
  get-up plant), plus `roll_contact` events (shoulder/back hits), and its own get-up tail into the run (R2 mirrored get-up; R3 rises
  straight into the run).
- Chain order: the FIRST roll is always R1 (the film's approved landing). Repeats draw from a shuffle bag {R1, R2, R3} with no
  type twice in a row; chains of >= 4 rolls show all three types.
- Per repeat variation: rate x U(0.92, 1.08) on top of the speed rate (still within `RollRateMin/Max` 0.58-1.4), heading micro-yaw
  +-4 deg (eased, net path unchanged), and the crossfade 0.10-0.14 s. The last roll's get-up is the tail of whichever type
  it is.
- The friction model (P40: `RollFrictionBase` 30 m/s^2 + 0.25/s x v from the first contact) and rule 3 are unchanged; every type
  must keep its planted parts from skidding (rate <= `RollDiveRateMax` x the clip's carrier).
- Sound: R1 keeps `roll` (first) / `roll_repeat` (repeats, P41 levels); R2 uses `roll_repeat` variants; R3 gets
  `roll_tuck` (originals `roll_2` split + `roll_4` rattle layer); dust + scrape sparks + light camera kick at every contact event.

### 8.3 Tests (J8)
`unfold_speed` (80/150/300 m/s) and `afterburner_unfold`; rules (check_rules 20): first roll = R1; no type twice in a row;
>= 4 rolls -> all three types; rule 3 passes per roll type; no foot or hand skid outside contact windows; the centroid
continuity rule 8 holds at every chain crossfade (<= 2 cm); rule 15 (roll loudness) still passes. Contact sheet of the 300 m/s
chain for the critics.

---------------------------------------------------------------------------------------------------------------------
## 9. J9 — Jet hits a building: transform, fall face-up, land on the back, stand up

### 9.1 Today [research]
`JetCollide` deflects along the wall or bounces at ~30 %; the jet never dies; `bJetHit` in TickJet plays `wall_hit` /
`skid_scrape` and a camera kick.

### 9.2 Trigger [JC + proposal]
- New mode `ERJMode::Crash` (8) entered from the `bJetHit` hand-off when the jet hits `RJ_World` or `RJ_Parapet` with the
  velocity >= 25 deg into the surface AND the normal speed >= 15 m/s (`CrashMinAngleDeg` 25, `CrashMinNormalSpeed` 1500).
- Shallow grazes (< 25 deg) keep today's slide-along deflect with sparks [proposal: punishing grazes would make flying harder,
  against J4].
- Terrain (landscape) hits [addition, switch `bCrashOnTerrain` default ON]: the same rule; JC said "a building", but a mountain
  bounce would look like the bounce he dislikes. Water hits: section 9.5.
- Enemies use the same path.

### 9.3 Phases [proposal; spec writer details]
| Phase | Time | What happens |
|---|---|---|
| Impact | 0-0.06 s | hit stop 0.06 s; camera kick 2.5 deg; `NS_CrashImpact` (sparks, metal debris, glass if a facade) at the contact; cue `crash_impact`. Velocity: normal part -> 0.2 x vn outward (cap 6 m/s); tangential x 0.3 (cap 8 m/s); vz clamped <= +3 m/s; horizontal <= 8 m/s total so the robot drops BESIDE the building; the capsule is swept out to >= its radius + 1 m clear of the wall. |
| Emergency unfold | ~0.06-0.4 s | `A_UnfoldFall` at rate 1.8 (robot solo ~0.25 s after impact) with the stage-swap rules 6/8 intact; attitude driven from the impact orientation toward SUPINE (chest to the sky, head away from the wall) by pitching back <= 120 deg and rolling the short way, over 0.6 s. Rule 7 (no backflip) is exempt in mode 8: going onto the back is JC's ask. |
| Face-up fall | until touchdown - 0.3 s | `A_CrashFallBack` (6 s non-repeating loop: back down, limbs flailing upward, slight twist, head lifting to look at the ground). Gravity g, vertical drag to terminal 45 m/s, no air steering (<= 1 m/s^2 to avoid stuck states). Ledges/balconies on the way: small deflect, the fall continues. Camera: pulls back to ~20 m and tilts to see the face-up body against the ground. |
| Back landing | ~0.9 s | `A_LandBack` (x1.4 speed-up): back slam, ~0.3 m bounce; dust ring + crack decal + debris scaled by vz (reuse land_dust/debris/crack); damped camera kick by vz; cue `crash_land`. Remaining horizontal speed (<= 8 m/s) becomes a short back slide <= 2 m with dust, killed within 0.35 s [proposal: a crash is not a running landing, P10's no-skid rule is for landings on the feet]. |
| Lie | 0.4 s | still; any move/jump/transform press skips the rest. |
| Get-up | ~2.0 s | `A_GetUpBack`: roll to one side, hand plant, knee, stand (leg IK) -> idle; if the stick is held, blends from the knee into the walk/run at ~1.6 s. Input returns in its last 0.4 s. |
- Low impacts: if the predicted fall is shorter than the twist (0.6 s), the twist speeds up to fit (min 0.35 s); below that
  (a hit 2-4 m up) `A_LandBack` starts from the partial twist (blend). Example: impact 100 m up -> ~4.8 s fall + 0.9 + 0.4 + 2.0
  = ~8 s total.
- Controls are locked from impact to the get-up's last 0.4 s (switch `bCrashRefoldInAir` default OFF: JC described the full
  sequence; allowing a re-fold mid-fall is a question, section 12).
- Invulnerable through the crash; crash damage 0 by default (`CrashDamage` 0) [proposal].
- Knockdowns by enemies (section 5.4) reuse phases Back landing -> Lie -> Get-up, entered from `A_KnockBack`.
- CSV: `crash_phase` (0 none, 1 impact, 2 unfold, 3 fall, 4 land, 5 lie, 6 getup); `ERJLand::Back` (7) in the `land` column.

### 9.4 Clips for J9 (char anims, all procedural/keyed in Blender: no Tripo preset exists [research])
- `A_CrashFallBack` (loop): face-up base pose + `fall_rots`-style flail; arms from the owned `preset:fall` / `preset:hurt`.
- `A_LandBack`: `heavy_pose` machinery with a ground clamp on the back's lowest `group_pts` point (wings/canopy never through the
  ground).
- `A_GetUpBack`: roll to the side, `hand_plant()`, a knee, leg IK up to idle; or adapt the film's own get-up tail of
  `A_LandRoll` (frames 465-522). Optional raw material if bought: v1.0 `football_save`, `press-up`, `defeat_02` (none is
  confirmed to contain a get-up).
- `A_KnockBack`: impact stagger (v1.0 `hit_to_head` or v2.5 `preset:hurt` first ~0.5 s, or the owned `preset:fall`'s first
  1-1.5 s) -> falls onto the back.

### 9.5 Water and edge cases [spec writer]
- Crash over water <= 3 m deep: lands on the bed with a big splash, get-up in the water (wading rules after).
- Deeper water: splash at the surface, a 0.4 s fade moves the robot to the nearest ground <= 3 m deep within 200 m, then the
  get-up.
- Crash onto a roof: the roof is ground; same phases.
- Crash during a fold or unfold: not possible (folds are on the ground/air; JetFlight only).

### 9.6 Tests (J9)
Scenarios: `crash_building` (jet at 80/200 m/s into a tower facade at 30/60/90 deg, 100 m up), `crash_low` (4 m and 12 m up),
`crash_graze` (10 deg graze: no crash), `crash_terrain`, `crash_water` (shallow + deep), `crash_roof_edge`, `enemy_crash`.
Rules (check_rules 21): steep hit -> mode 8 the same frame; horizontal speed <= 8 m/s after impact (no bounce); the TORSO's
forward axis points up (z >= 0.7) for >= 80 % of the fall and at touchdown; stage-swap rules 6/8 hold during the emergency unfold;
the capsule never overlaps the building; touchdown -> `A_LandBack` -> `A_GetUpBack` -> idle/run upright; robot >= 1 m from the
wall at the end; grazes < 25 deg never crash; total time within 0.5 s of the phase table. Contact sheet for the critics.

---------------------------------------------------------------------------------------------------------------------
## 10. J10 — Tripo presets via the CLI

### 10.1 What exists [research; free calls only: `tripo docs`, `tripo task get`, `tripo usage`, `tripo balance`]
- Robot rig task `91578ad7-b974-4303-a211-b6509d26a8cf` (v2.5, may be built as v3.0) accepts 11 humanoid presets: idle, walk,
  run, dive, climb, jump, slash, shoot, hurt, fall, turn.
- Owned already (re-download free with `tripo task get <id> --download`): run (task a526a20d), idle, walk, fall, jump (task
  4198eeab). Spent so far on the robot: 75 credits.
- The 90+ preset list (punches `box_01-03`, kicks `front_kick_01/02`, `fire`, `flip`, `jump_down`, `football_save`,
  `hit_to_head/side/body/stomach`, `press-up`, `sit`, `defeat_02/03`, `afraid`, ...) exists only on a v1.0 rig: a NEW rig of the
  same imported model (`3f3a7883-f35c-4cdf-b4fb-0b84467027af`, import 0 credits). v1.0 rig price unpublished (v2.5 cost 25).
  New skeleton -> a v1.0 bone map in `analyze_presets.py`.
- **Not in any Tripo preset:** a get-up/stand-up, any roll, a fall onto the back, a free-fall loop, strafe, run start/stop. JC
  believed Tripo has these ("Tripo should have some falling animations", "Trippo should have these available"); only the
  sideways knock-down `fall` exists. These are built in Blender (sections 3, 8, 9).
- Prices: 10 credits per animation, <= 5 per task. Balance 1115 credits, 0 frozen. Running times of unbought presets are not
  published (owned: idle 15.33 s, walk 2.33 s, jump 2.20 s, fall 3.00 s at 30 fps; run cycle 0.638 s).

### 10.2 Purchase list (NOTHING bought yet; each step needs JC's or the lead's go)
| Step | Command (lead runs it) | Credits | For |
|---|---|---|---|
| A (minimum) | `tripo anim retarget 91578ad7-b974-4303-a211-b6509d26a8cf --animation preset:shoot preset:hurt preset:dive preset:turn --out-format glb --json -o Tools/blender/loco/tripo/p44_v25` (root motion, same settings as 4198eeab) | 40 | shoot aim, hurt flinch, fall arms / tuck-roll take-off, pivot + turn in place |
| A+ (only if B is declined) | add `preset:slash` to A | +10 | punch fallback |
| B1 (recommended) | `tripo anim rig 3f3a7883-f35c-4cdf-b4fb-0b84467027af --rig-type biped -p model=rig-v1.0 --out-format glb --json`, then free `tripo task get <id>` for bone names | ~25 (est., unpublished; stop if the shown cost > 60) | real punches/kicks |
| B2 (recommended) | retarget on the v1.0 rig: `preset:biped:box_01 box_02 box_03 front_kick_01 hit_to_head` | 50 | punch combo, kick, head hit / knockback |
| C (optional) | `preset:biped:hit_to_body_01 hit_to_side football_save press-up defeat_02` | 50 | hit variety; get-up raw material (unconfirmed) |
Totals: minimum **40** (balance 1115 -> 1075); recommended A + B1 + B2 **~115** (-> ~1000); with C **~165** (-> ~950).
Before any call, re-check the exact preset names with the free `tripo docs --topic commands/process`.
**Warning [research]:** without a terminal the CLI turns on `--yes` itself: an agent's `tripo anim retarget/rig` is charged at
once, no prompt. Never run them to "peek" (no free preview). A failed task (exit 6) is refunded automatically.

### 10.3 Pipeline (char anims) [research]
`extract_tripo.py` (headless Blender) -> `presets.npz` -> `analyze_presets.py` (`preset_<name>.json`; new v1.0 bone map) ->
`loco_build.py` (LL.Preset tables; upper-body vs full-body mappings of 5.5) -> `loco_apply.py` (contact sheets) ->
`loco_export.py` (120 fps FBX + JSON sidecar through `rj_skeleton`, 692-bone shared skeleton). Skinning quality of the v1.0 rig
does not matter (bone matrices only).

---------------------------------------------------------------------------------------------------------------------
## 11. Cross-cutting: assets, sounds, effects, content

### 11.1 Clip list (all on the shared skeleton, 120 fps, sidecars per SPEC 1.3)
| Clip | Item | Source | Needs Tripo step |
|---|---|---|---|
| `A_FallLoop` v2 | J3 | procedural + owned fall/jump | (dive arms from A, optional) |
| `A_Pivot_L/R`, `A_TurnInPlace_*` | J1 | `preset:turn` + IK; procedural fallback | A |
| `A_PunchJab_L`, `A_PunchCross_R`, `A_PunchHook_R` | J5 | v1.0 box_01-03; fallback slash/keyed | B2 (or A+) |
| `A_KickFront_R` [addition, phase 2] | J5 | v1.0 front_kick_01 | B2 |
| `A_ShootAim_R`, `A_ShootRecoil_R` | J5 | `preset:shoot` | A |
| `A_HurtFlinch_F/L/R` | J5/J7 | `preset:hurt`, v1.0 hit_to_* | A (B2/C) |
| `A_KnockBack` | J5/J9 | hit_to_head / hurt / owned fall + procedural | A or B2 |
| `A_LandRoll_Mirror`, `A_LandRoll_Tuck` | J8 | mirror; procedural | none |
| `A_CrashFallBack`, `A_LandBack`, `A_GetUpBack` | J9 | procedural/keyed | none (C optional) |
| `A_StrafeWalk_L/R` [phase 2 if needed] | J5 | procedural from A_Walk | none |
New `DA_GameConfig` clip slots (cpp adds, content fills): `fall_loop` (v2 replaces), `pivot_l/r`, `turn_l90/r90/l180/r180`,
`punch_jab/cross/hook`, `kick_front`, `shoot_aim`, `shoot_recoil`, `hurt_f/l/r`, `knock_back`, `land_roll_mirror`,
`land_roll_tuck`, `crash_fall_back`, `land_back`, `getup_back`, `strafe_l/r`. Every slot may be empty (C++ falls back:
punches -> slash/placeholder arm swing, crash -> rotated A_FallPose + A_LandHeavy + A_LandRoll get-up tail), so cpp work never
waits for clips.

### 11.2 Meshes [proposal]
`SM_ArmBlaster` (barrel + housing, robot paint) and `SM_Missile` (~2.5 m) built procedurally in Blender
(`Tools/blender/props/`, `SourceArt/props/`); sockets `Muzzle_R` (FOREARM_R), `Gun_L`, `Gun_R` (or `Gun_Nose`) and
`Missile_L/R` on the skeleton via `add_skeleton_socket` (positions in `SourceArt/props/sockets.json`).

### 11.3 Sounds — originals first (`~/RobotUltraBlender/sfx_orig`), generated otherwise
| Cue key (new) | Originals (first choice) | Generated (ElevenLabs / Higgsfield Seed Audio, JC allowed both in P40) |
|---|---|---|
| `crash_impact` | `impact_4` (with skid) + `impact_2` + existing `wall_hit` layer | glass/facade crunch layer |
| `crash_unfold` | `transform_7` + `lock_4` (faster placement) | - |
| `crash_fall` (loop bed) | `wind_3`/`wind_4` + loop `wind_fall` | - |
| `crash_land` | `impact_1` + `impact_3` (debris) + `landing_heavy` | body-scrape layer |
| `getup_back` | `step_2` heavy plants + existing `getup` servo layers | - |
| `roll_tuck` | `roll_2` (split) + `roll_4` rattle | - |
| `punch_whoosh` | `wind_2` (short) | servo whoosh |
| `punch_hit` | `lock_2` (clank) + `impact_5` | heavy metal punch |
| `blaster_deploy` | `lock_3` (0.33 s snap) | - |
| `blaster_fire`, `blaster_impact`, `blaster_overheat` | - | plasma shot (3+ variants), energy impact, steam vent hiss |
| `jet_guns` (loop) + `jet_guns_tail`, `gun_impact` | - | rotary cannon loop + tail, distant variant, impacts |
| `missile_launch`, `missile_lock`, `missile_hit` [phase 2] | `ignition_3` as a launch layer | launch whoosh, lock tone (synth in code), hit |
| `explosion_big`, `enemy_down` | `ignition_*` roar as a layer | explosion + debris rain |
| `hit_taken`, `hitmarker` | `impact_2` (short) | UI tick |
All 48 kHz, levels in `cues.json` with variants; the landing stays the loudest player moment (rule 15); explosions of enemies
are 3D and may exceed it only at distance-attenuated levels (check: an explosion within 50 m is <= the landing moment +3 dB).
Generation spends JC's ElevenLabs/Higgsfield credits: the audio role logs each generation and its cost.

### 11.4 Effects (fx role)
`NS_BlasterBolt`, `NS_BlasterMuzzle`, `NS_BlasterImpact` (+ `M_ScorchDecal`), `NS_Tracer_Jet`, `NS_JetMuzzle`, `NS_GunImpact`
(sparks/dust/water), `NS_PunchImpact`, `NS_CrashImpact` (sparks + metal + glass), `NS_Explosion_Big` (fireball, 6 s smoke
column, burning debris), `NS_DamageSmoke` (enemy < 30 %), `NS_MissileTrail` [phase 2], `NS_OverheatVent`. User floats `Scale`,
`Intensity`; pooled; pre-warmed at spawn by `URJFxComponent` with the others; new `DA_GameConfig` FX slots; fallbacks by path
as with `NS_VaporCone`.

### 11.5 Content/config
`M_RobotMaster` tint params; enemy PlayerStarts on L_World (2 air over the city, 2 roofs, 2 streets) and L_Test; clip/FX/audio/
mesh imports and `DA_GameConfig` slots; collision channel `RJWeapon` = ECC_GameTraceChannel5 (trace, default Ignore; blocks on
`RJ_World`, `RJ_PropBig`, the new query-only hitbox profile `RJ_Hitbox`); `DefaultInput.ini` unchanged (input is read in C++).

---------------------------------------------------------------------------------------------------------------------
## 12. Questions for JC (defaults are built; alternatives behind a switch)
| # | Question | Default (built) | Alternatives |
|---|---|---|---|
| Q1 | Tripo spend | A + B1 + B2 (~115 credits) after his go | A only (40); + C (~165) |
| Q2 | Tripo has no get-up, fall onto the back, roll or free-fall loop presets | built in Blender with our IK (procedural/keyed) | buy C (50) as raw material first |
| Q3 | Robot weapon | right-arm plasma blaster (hitscan, heat) | shoulder cannon; a carried rifle |
| Q4 | Can the player die? | yes: burst + respawn after 3 s at the last safe point | god mode (`-rjgod` / setting) |
| Q5 | Ground/mountain hits | also crash when steep | bounce/slide as now |
| Q6 | Crash controls | locked until the get-up | allow a re-fold in the air (`bCrashRefoldInAir`) |
| Q7 | Jet pad scheme | Standard (stick = turn, auto bank) | Expert (today's roll-and-pull) |
| Q8 | If the run still looks swaying after the lean fix | keep the P37 core roll (~9.4 deg) | reduce torso roll to ~5 deg |
| Q9 | On-foot camera | lazy follow only when running straight | no auto-follow |
| Q10 | Missiles in the jet | on after phase 1 | guns only |

---------------------------------------------------------------------------------------------------------------------
## 13. Build roles and file ownership (parallel builders)
One main Unreal project; every compile/run through `Tools/ue/build_editor.sh` / `run_game.sh` (lock, background, memgate);
stop only your own PIDs. Commit per role. Shared headers are edited ONLY inside marked blocks (`// P44-controls ...` /
`// P44-combat ...`).

| Role | Owns (writes) | Main work |
|---|---|---|
| **cpp_controls** | `RJMovement.{h,cpp}`; `RJCharacterCamera.cpp`; `RJPlayerController.{h,cpp}` (all input mapping incl. the new combat buttons into FRJInput); in `RJCharacterModes.cpp` TickRobot, TickJetAttitude, TickJet EXCEPT the `bJetHit` block; in `RJCharacter.cpp` MoveWorld, UpdateMoveLatch, TickPose lean; its blocks of `RJTuning.h` / `DefaultGame.ini`; user settings (JetScheme, OnFootCameraFollow); `Source/.../RJGameModeBotsControls.cpp` (new); `Tools/test/rules_p44_controls.py` (rules 16-18) | sections 1, 2, 4 |
| **cpp_combat** (combat + enemies + crash) | Step 0 headers (see 14); new files `RJCombatComponent.{h,cpp}` (health, blaster, melee, jet guns, aim), `RJMissile.{h,cpp}`, `RJEnemy.{h,cpp}`, `RJEnemyController.{h,cpp}`, `RJEnemyDirector.{h,cpp}`, `RJCharacterCrash.cpp` (TickCrash, knockdown, death); the `bJetHit` block in TickJet and `JetCollide`'s crash test; `RJAnimInstance.{h,cpp}` (upper-body layer, TORSO twist, parts burst); `RJHUD.cpp`; `RJGameConfig.h` slots; `RJGameMode.{h,cpp}` dispatch + `RJGameModeBotsCombat.cpp`; `DefaultEngine.ini` (RJWeapon channel, RJ_Hitbox); `Tools/test/check_rules.py` hook + `rules_p44_combat.py` (rules 19-22); `docs/build/cpp_interfaces.md` P44 section | sections 5-7, 9, roll chain picker of 8 (`TickLand`) |
| **char_anims** | `Tools/blender/loco/`, `SourceArt/character/loco/`, new `Tools/blender/props/`, `SourceArt/props/` | clips of 11.1, meshes/sockets of 11.2, the v1.0 bone map; Tripo calls only by the lead after a go |
| **fx** | `~/RobotJetWorld_fx/`, `Tools/fx/` | 11.4 |
| **audio** | `Tools/audio/`, `SourceArt/audio/` | 11.3, cues.json keys + rules, build_report loudness |
| **ue_content** (content/config) | `Tools/ue/content/`, `Content/` | imports, DA_GameConfig, material tint, sockets, spawn tags, Niagara copy-in, audio cue assets |
| **lead** | `docs/` (except cpp_interfaces.md), Tripo purchases, devlog Ch 5, JC hand test card | gates, checks, captures |
Note: TickLand's roll-chain picker (section 8) sits in cpp_combat's ownership because it shares `RJCharacterModes.cpp` landing
code with the crash's back landing; cpp_controls does not touch TickLand.

## 14. Order of work
0. **Step 0 (cpp_combat, ~first hour; others read it):** headers and contracts compiled: `FRJInput` combat fields, `ERJMode`
   Crash (8) / Dead (9), `ERJLand::Back` (7), new `URJTuning` keys (both roles' blocks stubbed), `DA_GameConfig` slots, CSV
   columns appended (`hp, fire, aim, melee_step, target_id, enemies_alive, crash_phase, roll_type, bank, jet_scheme, throttle`),
   the bot-scenario dispatch and check_rules hook; `cpp_interfaces.md` P44 section with clip/cue/FX/socket names.
   Lead in parallel: Q1 (Tripo go) to JC; optionally the 1.5 ini A/B on his pad.
1. **Parallel (no waits):**
   - cpp_controls: J1/J2 first (biggest complaint), then J4.
   - cpp_combat: crash (J9) on fallback clips -> health + blaster + melee + jet guns -> enemies -> missiles (phase 2).
   - char_anims: procedural clips first (A_FallLoop v2, crash set, R2/R3 rolls), then Tripo clips once bought.
   - fx, audio: all of 11.3/11.4 in parallel.
2. **Integration:** ue_content imports as clips/FX/sounds land; cpp switches fallbacks off by filled slots.
3. **Check:** full scenario suite (old + new) with check_rules 1-22 at 0 FAIL; performance gate with 4 enemies; first-frame
   hitch checks; Opus critics on contact sheets (sway, fall, crash, rolls, punches) with adversarial verification; a human-style
   held-input pad probe (the lead plays through `-rjslatepad` and real-pad paths).
4. **Package** (Mac Shipping), HOW_TO_PLAY + control card, devlog Ch 5, capture for JC, then his pad test.

## 15. Risks
- **Two cpp roles in shared files** (RJCharacter.h, RJCharacterModes.cpp, RJTuning.h): mitigated by Step 0 + marked blocks +
  serialized compiles through the lock; merge conflicts are the lead's call.
- **Tripo:** v1.0 rig price unknown and a new bone map; the CLI charges without a prompt when headless; unbought preset content
  and lengths are unseen (box_01-03 may not chain as a combo; then key the combo from them). Fallbacks exist for every clip.
- **Feel regressions:** faster turning can break the fold entry phase-match (SPEC 2.3) and foot-lock/skid rules; the film bot may
  depend on the old latch/turn model (kept behind switches; re-run `film`, `street_folds`, `turns`).
- **Rule interplay:** P37's core roll (rule 4) vs J2's no-sway: only the lean is removed by default (Q8).
- **Performance:** 4 enemies x 5 meshes x 691 bones + explosions + parts bursts can break the 16.7 ms gate; levers: anim tick
  by visibility, enemy count, burst only within 600 m.
- **Crash geometry:** narrow streets, balconies and roofs can trap the face-up fall; capsule sweeps + the clear-of-wall push;
  water and roof cases tested.
- **Enemy AI without navmesh** in a 16 km world: "stuck -> fold and fly" is the escape; tested.
- **Input conflicts:** RT now fires on foot and throttles in the jet (re-latch rule); a mouse twitch no longer flips pad mode.
- **Scope:** J7 (enemies + health) is the largest item and mostly additions; phase 2 items (missiles, kick, strafe clips) are
  cut first if time runs short.
- **Sound generation** spends JC's ElevenLabs/Higgsfield credits; original cuts used first.
