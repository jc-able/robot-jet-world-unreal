# lambo_clips: the car robot's clip faults the world role's suite found (Lambo finish round, wave 2, role "clips")

Started Mon 2026-11-30 13:00. Brief: `docs/briefs/lambo_finish/lambo_clips.md` (+ BASE.md, PLAN.md). Owns:
`Tools/blender/car/p12_retarget/**`, `SourceArt/car/p12_retarget/**`, `Tools/blender/car/export/export_loco_car.py` +
`verify_loco_car.py`, `SourceArt/car/export/r9D/loco/**`. Runs `Tools/ue/content/reimport_car.sh r9D` (never edits it). No C++.

## Status (14:31) - commit 7f00ca5 (code, the three punch clips + checks + r9D loco sidecars, the re-imported car content); job 2
(lead 14:19: the roll-chain foot jump, the walk-start slide) analysed below: no clip fault, T4 for transforms (already gone on
the 14:26 build), rule 24 = T1's start + the jet-sized 12 cm band
- [x] 1. rule 8 A_Idle -> A_Walk: analysed, a C++ cause (the walk start + the acceleration lean), no clip fault: **T1** below
- [x] 2. rule 23 punch foot pop: found (the foot roll at the foot_flat window) and fixed in the retarget for all three punches
      (`foot_roll`, 14-key re-timing, round 2 below); car_enemies and the car's melee_combo rule 23 PASS; rendered and looked at
- [x] 3. rule 27 (g) A_CrashFallBack: analysed, the failing joint is the HEAD (rig constant) / the 30 m/s attitude: **T3** below
- [x] 4. visible intersections: A_Run, A_FallLoop, A_PunchHook_R, A_CrashFallBack looked at (hidden 1440p renders, game camera):
      none shows (below); no pod / arm change, so the fold / unfold seams and every junction stay as they were
- [x] 5. r9D re-imported twice (13:35, 14:05), loco verify all true, clip check <= 0.0099 cm incl. the punches, jet content clean

## Final numbers (round 2 content, runs `Saved/RJTest/lcf_*` 14:09, rules `Saved/RJTest/lclips/lcf_rules.txt`)
| fault | before (lcb, 13:13) | after |
|---|---|---|
| 23 car_enemies (standing cross) | FAIL t 2.833 foot_l 24 cm, nb 7 / 5; punch-window worst spike 12.8 | **PASS**; punch-window worst spike 0.6 cm (round 1: 6.6) |
| 23 melee_combo on the car (jab -> cross switch) | (not in the suite; round 1: FAIL t 1.650 foot_l 21 cm) | **PASS**, worst spike 6.9 cm |
| 23 clip test at 60 fps (`pose_spike_60fps`, limit 12) | Jab 31.2 / Cross 19.1 / Hook 18.4 | 0.8 / 0.0 / 2.6 (jet 19.2 / 2.1 / 5.9) |
| 8 car_switch A_Idle -> A_Walk t 9.433 | 17.2 vs 13.8 cm | unchanged: C++ (T1) |
| 27 (g) car_crash 30 / 60 / 97 | -137 / -55 / -55 cm | unchanged (bit-identical runs): the head joint / C++ (T3) |
Rendered (hidden 1440p, game camera, every frame): the car's melee_combo (jab, the jab -> cross switch, the cross, the hook) and
car_enemies' standing cross t 3.14-3.62: the front foot plants and rolls back over several frames, no one-frame jump; the lunge
dust hides the feet in the melee two-shot. Frames deleted after the sheets.

## Before (world role's gate 3 = b20, `Saved/RJTest/lworld/lwg3c_rules_b20.txt`)
- car_switch_T_car rule 8: `t=9.433 A_Idle->A_Walk centroid moved 17.2 cm in the 1/24 s across the boundary vs 13.8 cm (frame step 7.5 cm)`
- car_enemies_T_car rule 23: `t=2.833 foot_l jumped 24 cm in one frame (neighbours 7 / 5, limits spike 12 / jump 90; mode 0 A_Idle A_Idle->A_Idle)`
- car_crash_30 / 60 / 97 rule 27 (g): back.z -0.78 / -1.00 / -1.00, lowest limb joint -137 / -55 / -55 cm; (f) 60 m/s 30/41 (73 %)

## Before, reproduced on the current build + r9D (13:13-13:15, `Saved/RJTest/lcb_*`, `RJ_EXTRA=-rjchar=car RJ_BASE_RULES=check_rules_car.py
Tools/test/run_scenarios.sh lcb car_switch:60:T:car car_enemies:72:T:car car_crash_30:20:T:car car_crash_60:22:T:car car_crash_97:24:T:car`)
Bit for bit the world role's b20 numbers above (car_switch 8 t=9.433 17.2 / 13.8; car_enemies 23 t=2.833 foot_l 24 cm; crash (g) -137 /
-55 / -55 cm, (f) 60 m/s 30/41).

## Fault 2 (rule 23): what it was and the round-1 fix (superseded by round 2 below: 14 keys, the planted point and the ankle path)
- In-game (car_enemies t 3.733 -> 3.750, PunchCross layer, UpperFull 1): foot_l in capsule space z -150.5 -> -126.9 (+23.6 cm),
  neighbours 7.1 / 4.8 = the clip's foot_l lift keys 25-28 (ankle z 69.9 -> 79.7 -> 92.5 -> 101.4).
- Cause: the sole never leaves the ground (lowest sole 0-3 cm on every key, car and jet); the ANKLE rises because the foot rolls
  onto its toe. P12 copies the jet's foot rotation (@ A_g); the car's foot is longer and its ankle sits higher over the sole than
  the jet's x s_r, so the jet's 5-key toe -> flat roll at the foot_flat window (the front foot slaps down for the hit and rolls
  back) moves the car's ankle 35-39 cm (jet 42 cm x s_r = 25 cm) in 4 keys (car time = jet x 0.77). The jet's roll passes.
- Fix (`retarget_groups.foot_roll_track`, config `foot_roll`: A_PunchJab_L, A_PunchCross_R, A_PunchHook_R, ramp_keys 10): the
  roll into / out of each foot_flat window is re-timed over 10 keys (83 ms, smoothstep slerp of the foot's world rotation from the
  rotation 10 keys before to the window's flat one, and back); the windows stay flat, the sole height and the planted xy stay the
  jet's x s_r. Only the leg keys of the ramps change (upper body 0.000 cm on Cross / Hook, 0.44 cm on the Jab through its reach drop).
- New 2.9 row `pose_spike_60fps` (p12_report.py: rule 23's one-frame test on the clip sampled at 60 fps, both key alignments;
  limit 12 = the game's in-place limit): Jab 31.2 -> **2.0** (jet 19.2), Cross 19.1 -> **0.0** (jet 2.1), Hook 18.4 -> **2.6**
  (jet 5.9); all 26 clips <= 9.0 (Tuck; jet 9.7). Ramp 6 / 8 tried: 26.6 / 13.7 / 20.0 and 13.9 / 0.0 / 3.4. A gaussian over
  the whole rotation track (sigma 1 key) was dropped: it raised Cross's right knee kink 5.55 -> 6.88 cm (limit 5.67).
- Every other row of the three clips is unchanged against HEAD (fails lists, foot slide 0.034 / 0.007 / 0.008, lowest sole, IK 0
  clamps, junctions, the fold / unfold seams 0.000 cm).
- Also fixed: `pods.py` rewrote `work/rest_inside.npz` on every start; with `run_all.py -j 3` one process read it while another
  wrote it (EOFError) and Blender still exited 0, so the clip silently kept its old version. Now written only when it grew, and
  atomically; `run_all.py` runs Blender with `--python-exit-code 1`.

## Fault 4 (what a player sees most), looked at in the game (hidden 1440p renders, L_Test, game camera)
- A_Run (street_folds, 3 s of running at 0.1 s, crops of the robot): the upper arms run under the shoulder pods; the 14 cm
  FWHEEL / UPPERARM intersection is inside the pod and never shows from the chase camera. No change (and it keeps the fold seams).
- A_FallLoop (landings, 6 s of FallLoop at 0.2 s + its worst moment, FallLoop t 1.67-2.40, at 1:1): the left forearm passes behind
  the hinged-up pod for ~0.3 s; nothing pokes through. No change. What does show: the pods hinge up and out (up to 50-70 deg) and
  the dark arm parts under them read as loose dark pieces (moves' LOOK ITEM for JC, unchanged).

## After round 1 (reimport 13:35-13:39 with ramp-10 punches; runs `Saved/RJTest/lca_*`, rules `Saved/RJTest/lclips/lca_rules.txt`)
- r9D re-import: loco export 26 clips + fresh-Blender verify all true (worst 0.00105 cm, A_Run seam, junctions); patch checks;
  UE import / look / config / cues; clip check 8 clips <= 0.0092 cm, and the three punches (prep with their names) 0.0099 /
  0.0091 / 0.0074 cm. Jet guard: `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` empty.
- car_enemies rule 23: FAIL -> **PASS** (same run flow as before up to t 32 s; foot_l in the punch window: worst spike 12.8 cm at
  t 2.833 (J 24) -> 6.6 cm (J 11.2); the frames 2.80-2.88: 3 / 7 / 24 / 5 / 7 -> 3 / 10 / 16 / 13 / 8 cm).
- crash 30 / 60 / 97: bit-identical to before (no clip of theirs changed; (g) -137 / -55 / -55 stays: T3).
- NEW (not in the world role's suite): **melee_combo on the car robot** rule 23 FAIL t 1.650 foot_l 21 cm (neighbours 3 / 4): the
  jab -> cross combo switch happens at the jab's PunchT 0.583 (key 70: RecoverEnd = hit 0.187 + ComboRecover), right inside the
  jab's foot lift after its window (keys 67-77): the jab's out-layer shows 2 keys of the lift, the next frame is damped by the
  layer blend. The raw clip there moved 27 cm in 2 keys (ramp 10: 21). Round 2 below.
- melee_combo rule 8 t 1.783 A_Idle -> A_Walk 30.9 / 28.2: the cross's lunge start (the capsule 0 -> 752 cm/s) = T1's mechanism.
- car_switch now diverges from the before run at t 10.25 (the ledge fall enters A_FallLoop at once): the transforms role rebuilt
  the C++ between my runs (the fall timing); its rule 8 line is unchanged.

## Round 2 (13:45-): the foot roll re-timed in step with its planted point and its ankle path
- The P12 foot target is the under-ankle point (xy from the jet x s_r); a re-timed rotation with the jet's fast-moving point left
  15-20 cm lateral jumps (A_PunchJab_L lift); and a slerp between flat and a toe stance lifts the ankle above both ends (68 ->
  111 -> 96 cm) so a smoothstep in the parameter still bursts. Now: (a) the under point's xy over each ramp = a smoothstep between
  the solved ramp ends (`foot_roll_info` windows; the window end keeps its lock); (b) the slerp parameter is re-timed by the
  ankle's own 3D path (relative to the planted point) + 10 % of the foot length x the turn angle.
- Variants (spike proxy L / 2-key ankle max / jab knee kink L, limit 47.3): plain slerp ramp 10 = 2.0 / 25.0 / 41.0; 3D-path
  ramp 10 = 0.0 / 19.3 / 49.2 (knee row fails), 12 = 0.0 / 19.3 / 46.7, **14 = 0.8 / 19.9 / 45.7** (the combo-switch keys
  68 -> 70: 25.0 -> 11.0 cm). Chosen: ramp 14 (117 ms), uniform, sigma 0.
- Final clips (14:04): pose_spike_60fps Jab 0.81 (jet 19.15), Cross 0.0 (jet 2.14), Hook 2.63 (jet 5.91, the raw right foot);
  2-key ankle max Jab 19.9 (k72, after the switch), Cross 10.7, Hook 13.2 / 15.0; vs HEAD every fails list unchanged (selfx
  1.65 / 4.26 / 10.01 unchanged, knee rows pass), junctions unchanged, fold / unfold seams 0.000; all 26 clips' spike <= 9.0.
- 14:05 `reimport_car.sh r9D` round 2 started (log `Saved/RJTest/lclips/reimport2.log`).

## Fault 4, the two remaining clips (14:14-14:17 renders, frames deleted)
- A_PunchHook_R (car_enemies t 3.60-4.10, every 2nd frame, the melee two-shot camera): the guard hand that sinks 10 cm into the
  HOOD (keys 0-15) is on the chest side, turned away from the camera; nothing shows.
- A_CrashFallBack (car_crash_60 t 2.20-3.80, every 4th frame, the crash camera above / behind): the back toward the camera, the
  legs trailing up, the arms out; the 15.9 cm FWHEEL_R / UPPERARM_R overlap (clip t 0.78) is inside the shoulder, not seen.

## Notes as I go
- 13:20 lead: disk rule now ">= 15 GB free to start an Unreal import, a render run or a Blender render; one render at a time, frames
  deleted at once". transforms owns all C++ and reimport_car.sh (clips only RUNS it).
- 13:35 `Tools/ue/content/reimport_car.sh r9D` started (log `Saved/RJTest/lclips/reimport1.log`); 14:05 round 2
  (`reimport2.log`): both REIMPORT_DONE; the car content they rewrote (47 files under Car/ and Data/Car/, all 14:07) is in 7f00ca5.
- The world role's evidence / look files under `SourceArt/car/export/r9D/patched/evidence/` and `SourceArt/car/look/` are not mine
  (untracked, left as they were); the patch step's `patch_report.json` (only its "seconds" changed) was restored.

## Left / for the lead
- Rule 8 (T1) and rule 27 (g) / (f) (T3) need C++ or the (g) test's reference: transforms / the test owner.
- The car's melee_combo is not in `Tools/test/suite_car.txt`; it found the combo-switch pop the suite missed. Suggest
  `melee_combo:20:T:car` for the suite (test owner).
- Unchanged look item (moves'): the shoulder pods hinge up and out 50-70 deg in the falls / hurts / punches; the dark arm parts
  under them read as loose pieces in the fall loop.

## Job 2 (lead 14:19, from transforms' runs): the roll-chain foot jump and the walk-start slide - neither is a clip fault
- **A_LandRoll at the first dive (tf2_car_fold_run_L t 10.383, foot_l 258 cm in one frame): the game's entry, not the clip.**
  The clip's own FOOT_L moves <= 18.7 cm per key over keys 0-36 (keys 16 -> 20 = clip_t 0.133 -> 0.167: 8 cm), in the P12 json
  and in the imported UE asset alike (read-only UE probe, COMPRESSED, every key 0-36). In the run only foot_l jumps (body, the
  other foot, both hands continuous), and the evaluated pose's own left foot before IK (pose log DbgZ[0]) jumps 130 -> 324 cm in
  that frame. The entry: transforms' J3 hand-over at the unfold's foot_strike (A_UnfoldRun_R 1.383 s) -> BeginLanding -> a 0.1 s
  per-bone local crossfade (`BlendTwoPosesTogetherInPlace`) into A_LandRoll at rate 2 (crossfade alpha 0.78 -> 0.93 at the jump).
  UE probe of the two poses per frame: the left THIGH's local rotations are 75 / 88 / 106 / 128 / 148 / **164 / 167** deg apart
  over the first 6 frames (the roll's dive kicks that leg up while the stride has it back): a quaternion blend that close to
  180 deg swings the leg by its whole length between frames. Every pair is large (unfold L / R x LandRoll / Mirror / Tuck: some
  leg bone 120-167 deg within the blend; R strike -> Mirror is the smallest for the left thigh, 62, but the right thigh 127). The
  jet never enters A_LandRoll from a stride (it comes from A_FallPose's reach). -> **For transforms (T4)**.
  On the 14:26 build it is already gone: the entry crossfade now completes in 3 frames (alpha 0.19 / 0.58 / 0.93 / 1.00, done by
  clip_t 0.10, before the thigh gap passes ~128 deg); rendered run `lcr_roll` (hidden 1440p, car_fold_run_L, unfold roll at
  t 10.85, every frame): foot_l per-frame moves 27-90 cm at the 38 m/s capsule speed, no spike, rule 23 PASS (worst 7.4 cm,
  elsewhere); looked at every 2nd frame 10.78-11.27: stride -> dive -> roll -> the chain's Tuck, motion-blurred, no leg pop.
  No clip change, so no re-import was needed.
- **Rule 24, tf3_car_jump t 4.28 (foot L "down" 4.28-4.47 slid 30 cm, 6 m/s at the start): the walk start, not the clip.** The
  car's walk / run foot_flat windows are the jet's in phase (walk L 0.065-0.369 vs 0.060-0.369; run 0.076-0.304 vs 0.075-0.308)
  and the clip's foot holds inside them (2.9 row: slide <= 0.135 cm). The 30 cm are the foot's last approach and heel strike
  before its flat window (walk phase 0.979 -> 0.065, the lock engages at 4.35 / 4.383 and the foot never moves after): the capsule
  accelerates 600 -> 950 cm/s while the walk cycle is rate-capped (x1.6), and rule 24's 12 cm "down" band is the jet's: the car's
  swing foot (the jet's x s_r) is inside it from phase 0.935 (0.13 before its window); the jet's from 0.028 (0.03 before; with the
  band x 1 / s_r the jet's would start at 0.968 too). -> T1's start (transforms) and the band's size for the car (test owner).

## For transforms (C++ causes, with evidence)
T1. **Rule 8 A_Idle -> A_Walk (car_switch t 9.433) is the game's walk start, not a clip step.** The label switch is a label change
   only (`TickLocomotionAnim`: the shown pose is the Idle / Walk blend); the excess comes from three things peaking together:
   the capsule's start (0 -> 274 cm/s at 50 cm/s per frame, constant from the switch frame on), the walk entered at mid-stance
   (phase 0.8, rate x1.6) where the walk's own centroid moves 7.5 cm forward and 20 cm down within 0.25 s (swing leg + arm: the
   pose log shows foot_l +132 cm, hand_r +56 cm forward), and the acceleration lean (`LeanPitch` from `LongAccel`, rotated about
   the ROOT: +4.4-5.1 cm forward at 255 cm). Offline model from the sidecars + the logged weights / walk times (z matches the log
   to 0.2 cm): logged +3.61 cm over the limit's base, model +3.34; the same model WITHOUT the lean +1.76 (passes); moving A_Idle's
   centroid 5 cm toward the walk's start pose +2.76 (still fails): the clip side has no lever that fixes it. The car's centroid
   curves are the jet's x s_r (normalised A_Walk y / z within 3 cm of the jet's at every phase; A_Idle 430.5 vs 425.7 normalised).
   The jet passes only because its sidecar Y is mirrored in the game (E1, SPEC_LAMBO 7: the walk's forward surge shows as a lag):
   with the sign corrected the jet's own first_minutes t 15.617 Idle -> Walk goes from +0.24 to **+2.30 (FAIL)**. Options (C++):
   lean about the hips / centroid height, ease the lean target with the start ramp, or a jerk-limited end of the start
   acceleration. The same mechanism fails the car's melee_combo at t 1.783 (A_Idle -> A_Walk 30.9 vs 28.2 cm: the cross's
   lunge start, the capsule 0 -> 752 cm/s).
T3. **Rule 27 (g) A_CrashFallBack: the failing joint is the HEAD, which no clip can move.** p47 rows at the touchdown:
   60 / 97 m/s back.z -1.00, hands +77 / +92, feet +187 / +160 (all trailing above), **head -55 / -53**; 30 m/s back.z -0.78,
   head -137, hands -98 / -87, feet +139 / +137. (a) The head joint is rigid in the TORSO frame (HEAD's parent; no translation
   keys), and in phase 3 `CrashP47Air` holds the TORSO on the frame ("its clip rotation in pivot space cancelled"); the 4 limbs
   are 85 % the limb dynamics (`CrashLimbW`, `CrashLimbWeight` 0.85). The car rig's neck joint sits **49.6 cm BEHIND and 157 cm
   above the torso pivot** (rest pivots, Blender +Y = back), the jet's 35.7 cm IN FRONT: flat on its back the car's head joint is
   always ~50-55 cm "below the torso", while its back surface (TORSO y +89.8, ROOF +98.0 cm behind the pivot) is 40-46 cm lower
   than the head's backmost point (+51.8): **the back lands first**. The (g) head row for the car needs the back surface (or the
   rest offset) as its reference (test owner). (b) 30 m/s: the fall after the 0.27 s unfold lasts 0.67 s; the frame is still
   turning at the touchdown (the head axis points 40 deg DOWN, z -0.64: head -137, hands -98 / -87): `CrashP47Air`'s back /
   head turn rates and the 0.6 s align window. (c) (f) 60 m/s 30/41: the 11 failing frames are the first 0.2 s of phase 3
   (t 1.65-1.82: HAND_R +46..+294 cm and FOOT_L +431..+43 cm ahead along v) = the entry from the emergency unfold
   (A_UnfoldFall, crossfade 0.25 s) while `CrashLimbA` ramps 0.53 -> 1; every frame after it trails (back angle 0.7-22 deg).
   Same numbers on the 14:17 build (render run lcr_crash: (f) 30/41, (g) -55).
T4. **The unfold -> landing-roll entry (J3) blends a stride into a dive**: see Job 2 above (left thigh 148-167 deg apart in the
   0.1 s per-bone crossfade at rate 2; the foot swings 200 cm in a frame). Options: blend the legs in component space or in two
   stages, start the roll at rate 1 until the crossfade is done, pick the roll side by the striking foot (R strike -> Mirror:
   left thigh 62 deg, right thigh 127 deg), or enter the chain with a clip whose start is a stride (none exists: a new clip).

## Re-run
    cd ~/RobotJetWorld/Tools/blender/car/p12_retarget
    /opt/homebrew/bin/python3 run_all.py retarget selfx report -j 3 -- A_PunchJab_L A_PunchCross_R A_PunchHook_R   # ~2.5 min
    cd ~/RobotJetWorld && Tools/ue/content/reimport_car.sh r9D                                                     # ~7 min
    RJ_CAR_TAG=r9D /opt/homebrew/bin/python3 Tools/ue/content/clipcheck_prep_car_robot.py A_PunchCross_R A_PunchJab_L A_PunchHook_R \
      && RJ_CAR_TAG=r9D Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/clipcheck_ue_car_robot.py <tag>   # then the prep without args
    RJ_EXTRA="-rjchar=car" RJ_BASE_RULES=check_rules_car.py Tools/test/run_scenarios.sh <prefix> car_switch:60:T:car \
      car_enemies:72:T:car melee_combo:20:T:car car_crash_30:20:T:car car_crash_60:22:T:car car_crash_97:24:T:car
    # renders: Tools/ue/run_game.sh <tag> render (RJ_RES=2560x1440) "-ini:...L_Test" -rjchar=car -rjbot=<bot> -rjquit=<s>
    #   -rjshots=<tag> -rjshotevery=0.0166 ; crop sheets, then delete Saved/RJTest/<tag>/
