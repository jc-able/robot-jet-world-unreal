# Robot Jet World — build spec v2

The contract every builder works from. Owner: JC. Lead: Claude (Opus 5.5). Started Thu Nov 26 2026, 9:37 PM EST.
Engine: Unreal Engine 5.9.0 (`/Users/Shared/Epic Games/UE_5.9`), C++ module `RobotJetWorld`, project `~/RobotJetWorld`.
v2 (Nov 26, ~11:55 PM) folds in 80 confirmed findings of three Opus spec critics (fidelity, engineering, play feel;
`docs/reference/spec_critics_v1.md`). Tags: **[JC]** = his words or a direct consequence; **[film]** = the approved v5.3
behaviour; **[lead addition]** = not asked for; kept minimal, listed in the questions box or switchable.

---------------------------------------------------------------------------------------------------------------------
## 0. What JC asked for (verbatim) and how it is read

**P40-P42 (Fri Nov 27, 8:39 AM) OVERRIDE section 2.4/2.5 and Q1:** "The plane should not slow down to transform. It should transform while
going at speed and continue that same speed while transforming, then rolling, and then running ... The momentum of speed should not
slow down until ... during the roll when the friction happens." / all sound effects from the original videos; a natural, loopable jet
sound; "add afterburners for higher speeds"; "add an ultrasonic boom" (= sonic boom); "You have access to 11 labs and Higgsfield for sound
effects"; the originals' mechanical transformation sounds "sound a lot better" ("It just sounds like it's a Transformers movie").
New rules: NO brake phase before the unfold; NO horizontal air drag after it; speed held through unfold, fall and touchdown; the ROLL
carries the friction (speed falls during the roll, repeating the shoulder roll while the speed is high) and ends at run speed; then the
run. Jet: an afterburner stage on boost (big plume + afterburner roar) with a top speed above Mach 1 (343 m/s, e.g. 400 m/s) and a sonic
boom (sound + vapor cone + camera shake) when crossing Mach 1.

**P39 (Thu Nov 26, 9:37 PM):**
> "Great. Now make an open world in the Unreal and game engine to let me use this animation with this character when I
> switch between the flying fighter jet and the humanoid robot. I should be able to travel around the world and switch
> between the two."

**Binding notes on THIS character and motion (film project prompts):**
- P19: > "before doing anything in the Unreal game engine, I want to do this inside of Blender" ... "both models should be
  on frame for a split second to make sure that the animation is smooth without creating the flicker effect where there's
  no model on screen for that split second."
- P23: > "It should not disappear or appear on screen out of nowhere. It should fold out of the body from a central point"
- P07: > "running on a very tall building, full speed, and then diving off the side of the edge of the building and then
  transforming into a fighter jet ... The robot should be in free fall the entire time it's transforming ... after a
  second passes after the completion of the transformation, there will be a dramatic ignition of the afterburners."
- P10: > "as soon as one foot lands, the forward movement should continue in terms of running ... Not sliding across the
  ground. Running motion should happen as soon as feet touch the ground." ... "Everything should happen seamlessly with
  continuous forward movement."
- P15: > "During the transformation process, do not do a backflip. Transform with forward momentum."
- P26/P30: > "It should look like somebody's playing a video game, controlling the robot jumping off the side of the
  building." > "A drone follow camera ... maybe slightly higher in terms of the camera angle." > "Physics and gravity and
  everything should look natural as well ... Also, sparks, dust, etc." > "the robot jumps off from the roof and transforms
  into a fighter jet and then flies away ... then gets lowered to the street, transforms into a humanoid robot with a
  landing and rolling animation, and then continuing in stride to run ... And then we want running and transforming into
  fighter jet in stride, flying."
- P37: > "It should continue the momentum in a forward motion without slowing down during the transformation." >
  "the running animation needs to be more humanized ... more of a rotation of the core" > "You can use some of the sound
  effects from the original videos to make it sound better in terms of the transformation sound effects and everything
  else." > "All transformations should happen in stride with forward momentum. The airplane doesn't have to face the nose
  upward when it's about to transform. And it should land and roll with forward momentum the whole time with consistent
  speed. Review all movements, make it look natural."
- P38: > "We might be able to use preset animations for this, provided by tripo cli as well for the humanoid run."

**Readings (lead):** R1 one engine, Unreal (P19 says "the Unreal game engine"). R2 the approved v5.3 robot (five Tripo
stages, palette A) and its fold/unfold from `~/RobotUltraBlender/master/v5_rev5/` (frozen, read only). R3 free roaming in
both forms; one switch button, both directions. R4 the notes above become game rules (section 4).

**Not built (not asked):** missions, enemies, weapons, rings/races, damage/death, a title screen, multiplayer.

### 0.1 Questions for JC (asked with the Milestone-1 capture; the default is built, alternatives behind a switch)
| # | Question | Default (built) | Alternatives |
|---|---|---|---|
| Q1 | Switching back to the robot at jet speed | **Brake first: the press is acknowledged at once (sound, burners to idle, HUD), the jet brakes with its nose on its path (max 5 g, ~1 s from cruise, ~3.5 s from boost), unfolds at <= 28 m/s; low = the film's landing roll; high = free fall and a heavy landing** | (b) unfold at once at any speed (long tumbling landings) |
| Q2 | Transform from standing still | **Short dash into the in-stride fold (his "in stride" rule), ~1.5-2 s** | (b) a standing hop-fold, instant but not in stride |
| Q3 | New clips the film does not have (idle, walk, fall loop, heavy landing) | **Tripo presets on the existing rig task (idle, walk, fall; <= 60 credits) + our leg IK** | (b) Blender-only procedural clips, free |
| Q4 | World | **16 km: the film's city in the middle, mountains, a canyon, a coast and sea; parked cars, no moving traffic** | (b) smaller; (c) add moving traffic |
| Q5 | Turning on foot | **Natural: the robot leans (up to ~30 deg) and slows down for sharp turns** | (b) arcade: tight turns at full speed |
| Q6 | Sharing | **Private build (some beds are library sounds)** | (b) a shareable build with owned/CC0 beds only |

---------------------------------------------------------------------------------------------------------------------
## 1. Character asset contract (Blender -> Unreal)

Source: `master/v5_rev5/master.blend` (no armature; 19 RIG empties; 670 rigid parts in 5 stage collections; 24 fps).
Measured: robot 8.0 m tall, faces/runs toward Blender -Y, up +Z, left +X; jet 8.26 m long, 7.71 m span, nose -Y; the jet's
visible centroid 1.18 m behind and 0.42 m below RIG_WORLD. Visibility is binary per stage (`["fade"]`); one fully opaque
overlap frame per swap.

### 1.1 Skeleton (one, shared)
- `root` (ground carrier) -> `body` (= RIG_WORLD) -> 17 group bones (`TORSO`, `CANOPY`, `HEAD`, `WING_L/R`, `UPPERARM_L/R`,
  `FOREARM_L/R`, `HAND_L/R`, `THIGH_L/R`, `SHIN_L/R`, `FOOT_L/R`) in the RIG chain -> one bone per part named after the
  part object, child of its group bone. No RIG_NOSE_BEND bone. Plus non-deforming `ik_foot_l`, `ik_foot_r` under `root`
  (foot targets for IK; keyed to the feet in every clip). Total 691.
- Bind: the chain rest (rig.json pivots x 8, identity rotations) = the robot rest; part bones at their own area centroid,
  identity orientation, at the part's place in its stage's fitted pose; all scales 1.
- Units cm (`scale_length = 0.01`); armature object `Armature`; FBX axis_forward 'Y', axis_up 'Z', apply_unit_scale True,
  FBX_SCALE_NONE, no leaf bones, deform-only off, mesh modifiers off, smoothing FACE. In UE the robot faces +Y; the leader
  mesh gets yaw -90.

### 1.2 Meshes and materials
- `SK_Robot43`, `SK_Stage41`, `SK_Stage42`, `SK_Stage34`, `SK_Jet32` on that skeleton (Interchange DO_NOT_COMBINE, morph
  targets on, no physics asset from import, recompute_normals off, no materials/textures from the FBX).
- `NoseBend` morph on `SK_Robot43` (R_001, -40 deg baked; weight = angle / -40).
- One master material + 12 instances (robot 8 slots `MS_Robot_0..7`, `MS_S41`, `MS_S42`, `MS_S34`, `MS_Jet32`): palette-A
  basecolor (sRGB), normal (green convention checked on one stage under raking light first), packed mask (R roughness,
  G metallic, B coat) baked from ultra_shading. Paint roughness 0.40 (jet/#34 0.47), metal 0.7 @ 0.5, canopy 0.08 + coat,
  normal strength 0.45 (jet/#34 0.2), specular 0.5. Lighting channels 0 + 1. No LOD or culling pops on stage meshes
  during a transform (P23): bounds scale 1.5, LODs off for v1.

### 1.3 Clips (120 fps scene; frame 0 = clip time 0; held poses = 2 identical keys over 0.5 s)
**Root rule [film]:** `root` = a ground carrier under the VISIBLE-SURFACE CENTROID (tracks.json `body`) moving at constant
speed v; `body` = RIG_WORLD relative to `root`. Ground phases: root z = ground. Air phases (after take-off; the whole
unfold-fall): the centroid is held at exactly 400 cm above root; the game's physics owns the arc. Whole-body rotation stays in
`body`. **Boundaries:** every ground<->air switch inside or between clips is listed in the sidecar with the centroid height
above root on both sides; the game sweeps the capsule by the difference in the same tick (section 3), so the visible centroid is
continuous (test: <= 2 cm jump).

| Clip | Film frames | v m/s | Loop | Notes |
|---|---|---|---|---|
| `A_Run` | 1-25 (roof) | 18.5 | yes | L foot loop frame 2, R 14 |
| `A_FoldLevel_L` | 522-546 (W3) | 20.5 | no | left-foot hop, take-off 530.24, fold 532.24-544.74, ends at jet-solo 545 |
| `A_FoldLevel_R` | derived from 61-87 | 18.5 | no | right foot; W1's chain with W3's 8->0 deg lean replacing the dive pitch, re-pivoted about the centroid |
| `A_FoldDive_R` | 61-87 (W1) | 18.5 | no | right-foot push at the edge 63, take-off 69.24, ~70 deg dive, fold 73.24-85.74, ignite 86.24 |
| `A_FoldDive_L` | derived from 522-546 | 20.5 | no | left foot; W3's chain with W1's pitch profile, re-pivoted |
| `A_JetPose` | 300 | - | hold | stage 32, level, centroid at (0,0,400) |
| `A_UnfoldFall` | 445-464 | 20.5 | no | W2 from a level jet; robot solo from 453.5, reach pose 458 |
| `A_FallPose` | 464 | - | hold | |
| `A_LandRoll` | 465-522 | 20.5 | no | one-foot landing, right-shoulder dive roll, get-up, quick steps; 522 = A_Run frame 25/1 |
| `A_Idle`, `A_Walk` (~3.5 m/s), `A_FallLoop`, `A_LandHeavy`, `A_LandLight` | new (1.4) | | | |

Game-only fixes before baking (the film stays untouched) [lead, "make it look natural"]: (a) hold stage 34's A_out correction
until #34 hides (and from its appearance at 444.5 in W2); (b) ease the take-off pitch steps (frame 70 +20.2 deg, 531 +7.9 deg)
over ~3 frames, re-pivoted about the centroid; (c) ease the 88/65 deg foot snap at 481->482 over 2-3 frames.

**Sidecar `<clip>.json`** (INTERFACES C): duration, fps 120, carrier_speed, loop, phases with boundaries
(`{t, kind, centroid_above_root_cm: [before, after]}`), take-off time, `switch_t` (first jet-solo / robot-solo time),
`end_body` (pitch/roll/yaw at switch_t), stage intervals [on, off) in clip seconds from the fade edges, events (fixed names),
the NoseBend curve, the visible-centroid track relative to root (every 1/24 s), footfalls with side and foot-flat intervals.

### 1.4 New clips (char_locomotion)
Tripo rig task `91578ad7-b974-4303-a211-b6509d26a8cf` (rig v2.5): retarget `preset:idle`, `preset:walk`, and a fall preset
if one exists (check `tripo` docs: `preset:fall`/`preset:jump`), 10 credits each, cap 60 [Q3 default]. Upper body through a
variant of `ultra_motion._run_upper_gait` with Froude time x2.11; legs = our planted IK (pendulum root for the walk). Clips:
`A_Idle` (weight shifts, small chest turn), `A_Walk` (~3.5 m/s, ~0.85 steps/s, core rotation scaled to walking), `A_FallLoop`
(subtle limb motion for falls > 1 s), `A_LandHeavy` (two-foot/one-hand impact for > 12 m/s down, rises into idle or run),
`A_LandLight` (soft landing into the run or idle for small drops). Same skeleton, root rule, sidecars.

---------------------------------------------------------------------------------------------------------------------
## 2. Game rules (m, m/s; UE uses cm)

### 2.1 Robot (ACharacter + URJMovement, walking/falling)
- Capsule radius 160 cm, half-height 400 cm (centre = centroid height); step height 150 cm; walkable slope 30 deg. Parapets
  and low roof props are on a channel the robot ignores (2.8) so the film's roof run off the edge works [JC P26/P30].
- **Default forward input = the film's run** (A_Run, sprint 20.5 m/s) [JC "this animation"]; walk = hold Ctrl or Alt (pad:
  stick < 0.5). Pad stick targets snap to walk or run. Between the bands (4.4-14.8 m/s, only while accelerating or braking)
  A_Walk and A_Run blend by normalized phase. Loop rate = v / v_clip, clamped 0.8-1.25 (A_Run up to 1.4 for 2 s after a
  landing).
- Acceleration 10 m/s^2, braking 14 m/s^2 (a two-step planted stop at the end). Custom CalcVelocity: the velocity direction
  turns toward the input with lateral acceleration <= 0.6 g (so ~16 deg/s at 20.5 m/s, faster when slower); a sharper request
  makes the robot brake while turning; reversals > 120 deg brake to walk and turn there [Q5 default]. Facing = velocity.
- Lean: atan(a_lat / g) (<= 31 deg) as a rotation of `body` about `root` (the ground point), plus a small pitch into
  acceleration.
- Foot IK in the proxy: two-bone IK on THIGH/SHIN/FOOT to `ik_foot_*` targets projected onto the ground (per-foot traces), body
  lowered to keep both feet reachable; stance feet stay locked while planted (turning pivots about the stance foot).
- Small drops (impact < 6 m/s down): `A_LandLight` (or A_Run in phase with a dip), speed and steering kept.
- Jump [lead addition, switchable]: Space / pad A at any speed, from the current stance foot (the hop part of the matching
  fold clip) or a standing jump below 12 m/s; +7.5 m/s up; light or normal landing rules.

### 2.2 Jet (custom mode JetFlight)
- Attitude = an FQuat integrated in body axes; capsule (sphere 300 cm at the centroid) yaw = the nose's horizontal projection
  (held while |pitch| > 80 deg); mesh pivot = Inverse(capsule yaw) * attitude. Loops allowed on the pad.
- Energy: speed += -g * sin(pitch) * dt on top of thrust/brake; no sink at >= 20 m/s; below 40 m/s lift only cancels
  sinking, the nose still decides climb or descent.
- Speed band [film + lead]: min 20, neutral throttle eases to the 80 m/s cruise, W / Shift / RT boost toward 200 (18 m/s^2),
  S / LT brake toward 20 (12 m/s^2).
- KB/mouse = MouseFlight: the mouse turns a free AIM direction (set to the velocity at ignition); the camera rides behind and
  above looking along it (damped ~5/s); the jet steers to it with a PD controller and automatic bank (turn rate <= 50 deg/s,
  roll <= 200 deg/s); A/D roll and Q/E yaw override above 0.25; hold C = free look. HUD: aim circle + nose cross.
- Pad (Ace Combat 7 "Standard"): left stick pitch + bank-turn, LB/RB yaw, RT throttle/boost, LT brake, right stick look,
  wings auto-level on release.
- Collision: the centroid sphere + a nose sphere (160 cm, 400 cm ahead). Hits steeper than ~60 deg deflect along the wall
  (or bounce at ~30 %), the nose yaws away, mouse-aim is held for 0.5 s; scrape sparks, sound, camera kick. Never die.
- Pull-up assist [lead addition]: only on time-to-impact < 1.5 s, adds lift only, never raises the nose above its pre-assist
  path, OFF at street-approach descent rates (<= 8 m/s down) and from a transform press on.
- Limits: soft ceiling 3 km and soft world edge (turn-back cue). R / pad View = back to the tower roof.
- Burners: nozzle glow at idle, full plume above cruise throttle, ignition flash at the fold's end.

### 2.3 Robot -> jet (F / pad Y) [JC P07, P15, P37: in stride, forward momentum, free fall, ignition after]
- The press is acknowledged on the same frame (servo cue, a take-off arm pose cue, HUD pip). Re-presses are ignored until the
  push-off has visibly started; one press during a transform queues exactly one reverse, run at the switch.
- On the ground in the run band (>= 14.8 m/s): enter the fold clip whose push foot comes next (L or R), phase-matched (a press
  early in a stance enters the clip at the matching time), so the wait is <= ~0.3 s. Dive variant only when the predicted
  take-off point is within 3 m of an edge AND the predicted ignition point is past the edge with >= 60 m of clearance below
  (the film's opening); otherwise the level variant. Never finish a dive fold over the roof.
- Below 14.8 m/s: an automatic dash at 10 m/s^2 into the run band, then as above [Q2 default]. If the dash is blocked for
  0.3 s (wall), a standing hop-fold is used (alternative of Q2, built behind the switch).
- In the air (ledge, jump): fold at once from the take-off point of the dive variant if falling > 5 m/s AND clearance >= 30 m,
  else the level variant; velocity kept.
- Ground phase plays at rate v / v_clip (push foot planted); air phase at 1.0. At take-off add the film's vz (+4.5 level,
  +6.2 dive), keep horizontal velocity exactly. At `switch_t` the actor takes `end_body` as the jet attitude, the mesh
  switches to A_JetPose, JetFlight starts at the entry speed; throttle and the stall floor start at max(ignite, switch_t).
- Dive entry [film]: the velocity bends toward the nose under thrust along the nose (18 m/s^2) plus gravity, ~35-40 deg/s,
  as in v5.3 (path 6 -> 40 deg by frame 100, 61 deg by 120); player steering starts at ignition.
- Inputs are re-latched at every mode switch: held keys/axes are ignored in the new mode until released once (throttle and
  boost carry over).

### 2.4 Jet -> robot [JC P10, P37: no nose-up, continuous forward movement; Q1 default]
- The press is acknowledged at once (cue, burners to idle glow, HUD pip). Above 28 m/s the jet first brakes with its nose on its
  path (air brake, max 5 g, engines idle), steering still possible; then the unfold starts. At <= 28 m/s it starts at once.
- `A_UnfoldFall` at rate 1.0 from the current attitude; the jet's nose never rises (world pitch) between the press and the
  reach pose unless the player's own input raised it. Banked or inverted attitudes roll out the short way during the unfold
  (roll only, never pitch up; no backflip [P15]); backward pitch never exceeds the entry dive angle.
- "Complete" = the reach pose (clip frame 458, 0.54 s). Gravity ramps 0 -> g across the window. Requirement: the centroid is
  >= 4.9 m above the swept ground point at completion; if not, the robot body gets the needed upward speed as a hop after the
  jet stage hides (vz := max(vz, needed)), pitch held, horizontal speed kept.
- After it: righting to upright (yaw = travel heading) by roll first, over >= 0.4 s, starting at robot-solo (453.5); a fall
  with 2.5 m/s^2 air steering and drag on the whole velocity (terminal ~45 m/s); `A_FallLoop` after 1 s of falling.

### 2.5 Landing (any fall)
- Trigger on the exact sub-frame crossing of the predicted touchdown against a capsule sweep along the arc (never a
  per-frame vertical trace); advance the clip by the overshoot.
- **Roll [film]:** after an unfold or an impact of 6-12 m/s down, with horizontal speed >= 12 m/s, ground within ~8 deg of
  flat and >= 50 m of clear path (swept along the predicted roll; turn the fall heading up to 45 deg toward clear ground
  first): `A_LandRoll` at rate v / 20.5 clamped [0.58, 1.4] (floor lowered from 0.8 on Nov 27 so 12-16 m/s rolls keep rule 3); zero braking through the roll; the run continues at the landing
  speed and eases to the input target afterwards. Steering fades back in from the get-up plant (482). NO ground skid ever
  [P10, D138].
- **Light:** < 6 m/s down, or horizontal < 12 m/s: `A_LandLight`.
- **Heavy:** > 12 m/s down AND horizontal < 8 m/s: `A_LandHeavy` (in place, no carrier) + crack decal + dust + debris scaled
  by speed + a damped camera kick, then idle/run. A fast fall WITH forward speed (>= 12 m/s) takes the roll branch with the
  impact effects scaled by the vertical speed (never a slide); 8-12 m/s forward: `A_LandLight` then run.
- **Water:** wading run in water <= 3 m deep (<= 9 m/s), splash landing, no roll; deeper water pushes the robot back.
- If a hit takes > 30 % of the speed during the roll, end it with a stagger into idle.

### 2.6 Camera [film + JC "drone follow camera ... slightly higher"]
- Robot rig (v5.3's running values): 13-15 m back, +4.6 m (roof) to +5 m (street) above the centroid (~17-21 deg down), the
  robot held a little below frame centre, horizontal FOV 69 deg, lag ~8. Event-driven damped kicks (landings, push-offs,
  ignitions, wall hits) and 5 cm footfall dips; no continuous shake. Recentre on the level heading only, only while the input
  is within 45 deg of forward, 1.5 s after the last look input.
- Falls higher than 20 m: tilt toward ~-35 deg and pull back to ~20 m.
- Dive and pull-out: rise toward top-down, >= 13 deg above the tail axis, quaternion-based (never flips) [film D113].
- Jet rig: KB/mouse = the MouseFlight rig of 2.2 (camera looks along the aim, position follows the jet with a 3-6 m capped
  lag); pad = behind the velocity, right-stick look, recentre after 1.5 s. 12 m back, +4 m. FOV 69 -> 83 deg between 20 and
  80 m/s, up to 88 deg at boost [film range + lead].
- Blends: robot->jet from take-off to ignition; jet->robot from the unfold start; smoothstep, no cuts. Collision probe
  ~0.6 m with a smoothed pull-in; >= 1 m above water.

### 2.7 HUD [lead addition, minimal]
Control card (KB + pad) from spawn until the first transform (H / pad View-hold toggles); jet aim circle + nose cross; small
speed (km/h) and height (m) readout in flight; transform pip; boundary cue. Esc: pause with Resume / Quit (two presses).

### 2.8 Collision classes (DefaultEngine.ini profiles, defined by cpp first)
`RJ_World` (terrain, buildings, tower, walls, big roof structures: blocks robot, jet, camera); `RJ_Prop` (cars, trees, lamps,
signals, furniture, small roof props: overlap only for both forms -> dust/scrape FX + sound; blocks the camera only for big
props); `RJ_Parapet` (parapets: blocks jet and camera, ignored by the robot); `RJ_Water` (blocks the jet channel only;
wading volumes for the robot). city_instances.json carries a collision class per proto.

### 2.9 Settings [lead]
Mouse sensitivity, pitch invert (mouse, pad), dead zones in the user ini; hotkey I toggles pitch invert. Defaults in
HOW_TO_PLAY.md.

---------------------------------------------------------------------------------------------------------------------
## 3. Animation runtime (C++, no AnimBP)
- Component tree: Capsule -> `MeshPivot` (scene component at the capsule centre; carries the jet attitude) -> `SK_Robot43`
  leader at constant (0,0,-400 cm), yaw -90, `VisibilityBasedAnimTickOption = AlwaysTickPoseAndRefreshBones` -> the four
  follower stage meshes attached to the leader with identity transforms (SetLeaderPoseComponent). All five NoCollision,
  lighting channels 0+1. Spring arm on the capsule. Burner sockets on the Skeleton asset.
- Capsule <-> sphere resize at the switch to/from JetFlight (not at the press); regrow to 160/400 only after a sweep/overlap
  test, lifting the actor first if the centroid is below 4.1 m AGL.
- The native FAnimInstanceProxy samples clips by time, crossfades (transform clips entered from their matching pose CUT, no
  crossfade), applies lean/dip about `root`, foot IK, keeps `root` at the component origin.
- Visibility, NoseBend and events use the pose's own clip time in that frame (during a crossfade: the target clip). Events
  fire on clip-time crossings (rate, loop wrap, skipped frames); cue layers are scheduled at event_t + delay (negative delays
  scheduled ahead, clamped at the clip start). Mapping (clip event, context) -> cue key: INTERFACES E.
- Boundary sweeps: at each sidecar boundary the capsule is swept by the centroid-height difference in the same tick as the
  movement-mode change.
- Pre-warm at spawn: draw every stage mesh and fire every effect once behind a short fade; load all sounds and effects in
  BeginPlay; ship a PSO cache.

## 4. JC's rules as numbers (checked from the per-frame logs; centroid = the posed visible-surface centroid from the
sidecar track)
1. Fold [P37]: centroid horizontal speed, averaged over 0.25 s windows, never drops more than 4 % below the entry speed until
   ignition, and the take-off-to-ignition distance is >= 98 % of entry speed x time (the film's own +-5 cm body bob gives up to
   6 % frame-to-frame; that bob is approved motion, not a slowdown).
2. Unfold [P37]: the nose's world pitch never rises between the press and the reach pose without player pitch input.
3. Landing [P10, P37]: centroid horizontal speed, averaged over 0.25 s windows, within 4 % of the touchdown speed to the end of
   the roll (film: 4.2 % frame-to-frame); no ground skid ever.
4. Run core rotation [P37]: TORSO yaw >= 17 deg and roll >= 8 deg peak per cycle at sprint (film ~18.8 / 9.4); walk scaled
   to speed (reported, not failed).
5. Original sounds [P37]: every fold, lock, ignition, unfold and unfold-lock plays its original-video cut (orig_map picks).
6. Swaps [P19, P23]: a frame shows both stages iff its clip time is in [on_new, off_old); never a frame with no stage; at
   least one rendered frame of overlap per swap (forced if a long frame would skip it).
7. No backflip [P15]: during and after an unfold, backward pitch never exceeds the entry dive angle.
8. Continuity: the visible centroid never jumps > 2 cm between frames at a boundary.

---------------------------------------------------------------------------------------------------------------------
## 5. World
- One World Partition map `/Game/RobotJet/Maps/L_World`, **16.3 km x 16.3 km** landscape: 4065 x 4065 vertices at 4 m quads
  (16 x 16 components, 2 x 2 sections of 127 quads) via `LandscapeEditorSubsystem` (headless, commandlet rendering on).
  **Streaming OFF** for the whole map (cpp's editor helper `URJEditorLib::SetWorldPartitionStreaming(World, false)`, called by
  build_world.py); fallback only if the performance gate fails: larger loading range + always-loaded HLOD skyline.
- **Coordinates (single source):** every SourceArt/world file is in final UE world metres (Blender (x, y, z) -> UE (x, -y, z),
  then the city offset) — `city_offset_m` in terrain.json is informational. Heightmap PNG column i = UE X -8128 + 4 i m, row
  j = UE Y -8128 + 4 j m. Instance yaw_UE = -deg(rotz) (or 3x4 matrices). Vertex colours exported LINEAR.
- Layout [Q4 default]: the film's island (|x| < 760 m, y -3300..1400 in Blender) near the centre with its rivers, flat at
  z 0 (landscape 5 cm below the street meshes); the far shores kept to |x| ~1.6-2 km plus the landmark towers as skyline; the
  far-south city clipped at the coast; STREET_ground (the 16 x 11 km asphalt box) dropped, island-only ground meshes. A
  mountain range (peaks 1.0-1.5 km, >= 2.4 km wide base) in one free sector; a canyon a jet can fly through; low hills; a
  coastline with beaches; sea and river surfaces at -1.5 m (the film's water top), beds <= -3 m; reachable water 2-3 m deep,
  deeper beyond the playable edge.
- Landscape auto-material (grass / rock / snow / sand by slope and height) with CC0 textures (`~/CretaceaBlackout/assets`).
- City: buildings merged per ~400 m cell, the tower, streets, kept far-city boxes; ONE world-position facade master material
  (window grid from absolute world position; vertex colour R = variation, G = style index -> the film's 9 styles + tower
  glass); protos (trees, cars, lamps, signals, furniture, roof props) exported once and placed as HISM from the instance JSON;
  side avenues and cross streets dressed procedurally with the same protos. Nanite on trees, cars, buildings. Parked cars;
  moving traffic off [Q4]. Static import: no lightmap UVs, vertex colours kept, distance fields on.
- Forests: HISM scatter of the film's 4 tree species + CC0 trees/rocks by slope/height masks.
- Look [film, measured]: sun pitch -59.3, yaw -64.4, colour (1.0, 0.90, 0.76), source angle 0.55; SkyAtmosphere + SkyLight
  (real-time capture, reduced); VolumetricCloud base ~1.5 km, 1.5-2 km thick, coverage ~0.4; height fog start 80 m,
  inscattering (0.55, 0.62, 0.72), ~28 % at 1 km at street level; post: white temp 6800, saturation 1.12, bloom ~0.3,
  vignette ~0.25, motion blur 0.2-0.3; auto exposure with altitude compensation (-0.5 EV high, +0.45 street; owner cpp); a
  camera-attached fill light on lighting channel 1 (the film's robot fill).
- Spawn: terrain.json `spawn` (single source): the launch tower roof (240 m), facing the film's run direction toward the edge.
- Rendering: Metal SM6 only, Lumen software (GI + reflections High), Nanite, Virtual Shadow Maps, TSR (internal ~1080-1260p).
  **Performance gate** (frontmost, free-running, -NoVSync measurement run, idle machine): p95 <= 16.7 ms and p99 <= 25 ms at
  1440p in four scenes: street sprint, 200 m/s low city pass, landing with full effects, forest/mountain flight. If a scene
  fails, lower in this order: Lumen reflections, shadow quality, forest density, cloud quality. Ship with vsync at 60.

## 6. Sound
- Transformation events lead with the original-video cuts (`~/RobotUltraBlender/sfx_orig`, picks in `orig_map.json`):
  fold (transform_5 airborne / transform_2 ground), locks, ignition (ignition_1 / ignition_4), unfold (transform_1 + lock_4),
  landing (impact_1/3), roll (roll_1), push-offs, footsteps (step_1/3/4/5) with the film's layers and levels (world_sound cue
  list). Library sounds only as layers or beds [P37].
- Loops (48 kHz 16-bit, seamless): jet roar cruise/bright, turbine whine, idle/high whistle, original jet bed, fall wind, high
  gusts, city street, robot idle hum, air rush. Engine pitch 0.92-1.12 with throttle; Doppler; attenuation inner radius
  robot 20-30 m, jet 25 m. Master limiter -1 dBTP (submix: ue_content; config line: cpp). The landing stays the loudest moment.
- Surface-dependent footsteps/landings (asphalt/concrete, grass/dirt, snow, water splash).

## 7. Effects [P26/P30 "sparks, dust"; film]
Afterburner (3 nozzles: mesh cone + hot disc + point light (1, .58, .28); level, flicker U(0.86,1.12), length jitter,
shock diamonds; ignition flash x2.6), footstep dust and landing dust/crack/debris by surface (dust colour (0.42, 0.385,
0.335); snow puffs; water splash and wake), roll and scrape sparks (3400 -> 1100 K), jet wash dust below 32 m AGL (spray over
water), wind lines above 100 m/s [lead addition, default OFF]. Niagara built headless through ToolsetRegistry (MegaJam
approach) or duplicated templates; fallback: C++ pooled meshes/sprites (Nuketown NkVfx). No heat haze, no vapour.

---------------------------------------------------------------------------------------------------------------------
## 8. Milestones and tests (the lead runs them; JC only plays)
- **M1 grey box (review for JC):** `L_Test`: 2 km flat ground, a 240 m box tower with a 1.1 m parapet (RJ_Parapet), a few
  blocks, a 2.5 m deep water strip. The real character with every clip, both transforms, flight, landings, camera, the
  original sounds, burners and dust. Rendered bot captures -> a short low-res video + the questions box (0.1) to JC.
  The data agents (character, terrain, city, audio, FX) keep working in parallel; only extra world dressing and packaging wait
  for his OK.
- **M2 world:** build_world -> performance gate -> core city -> forests/water -> gate again.
- **M3 polish + package:** critics round on captures, fixes, Mac Shipping package, HOW_TO_PLAY, handover, devlog.
- Bot runs (`-game -FPS=60 -Deterministic`; rendered window for pictures, `-nullrhi` for logic) with a per-frame log
  (t, mode, clip, clip_t, stages visible, centroid speed_h, vz, pitch, roll, AGL, input) and screenshots at set times.
- Scenarios: **film replay** (roof run -> dive fold -> pull-out -> flight -> descent -> unfold ~8 m up at 20.5 -> roll -> run ->
  level fold -> climb; its contact sheet compared with v5.3 follow-cam frames; it is also JC's capture), street sprint -> level
  folds L and R, standstill transform (dash) and blocked dash, ledge fold, jet tour (cruise/boost/turns/loop on pad), unfold
  at 3/5/8 m AGL and at -10 m/s, unfold at 10/50/150/500 m (touchdown speeds), landings at 15/25/40 m/s and with < 50 m clear,
  sprint turns and reversals, slope runs on the landscape, water wading, held-input probes (each direction 4 s, circle,
  reverse; screenshots every 0.3 s) on keyboard and pad paths, mode-switch re-latch.
- Checks: section 4 from the logs; contact sheets; the first fold/ignition/landing in a fresh process has no frame > 33 ms;
  the performance gate (5); Opus critics with adversarial verification on the strips; stage colours: imported basecolor/
  material output vs palette A numerically, lit swap frames side by side with the film.

## 9. Deliverables
The project (open in UE 5.9, press Play), a packaged Mac app (after JC's OK on M1), `HOW_TO_PLAY.md`,
`docs/build/HANDOVER.md`, the gameplay capture, a game devlog in `~/RobotJetWorld/docs/devlog/` updated at every milestone,
and P39 + a Chapter 15 pointer in the robot project's devlog.

## 10. Build rules (all agents)
- Ownership per `docs/INTERFACES.md`. The lead alone writes the robot project's docs/devlog (the one exception to "never write
  into the iCloud Desktop project").
- Unreal: one main project (the fx side project `~/RobotJetWorld_fx` is the stated exception). Compiles, commandlets and
  -game runs on the main project hold the exclusive project lock through the helpers `Tools/ue/build_editor.sh`,
  `Tools/ue/run_py.sh`, `Tools/ue/run_game.sh`, which run in the BACKGROUND, write a .pid and a status file, and return;
  poll with short calls. `Tools/ue/ue_lock.py --wait N` exits 75 if busy longer than N seconds. Content steps <= 10 min each.
  Gate every engine launch with memgate. Stop only PIDs from your own .pid files.
- Blender headless only (`--factory-startup`, memgate); never the Blender with a UI (JC's, PID 74017).
- Never write into `~/RobotUltraBlender` or the Blender project on iCloud Desktop (read only).
- Disk: check `df` >= 30 GB free before imports and cooks; UBA store capped; delete StagedBuilds/Cooked after packaging; clean
  your own temp outputs.
