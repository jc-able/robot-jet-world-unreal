# lambo_p10: the car's game master, redone for JC P61 (fold = a jump) - 2026-11-29

Owner B4 (`Tools/blender/car/master/`, `SourceArt/car/master/`). Spec: SPEC_LAMBO v2.4 6.1 step P10, lead decision 18 (D53) in
`MiamiBlueTransformer/12_game/spec/spec_v23_notes.md` (+ D46 centroid, D48 level landing, D49). The earlier planted-leg tools of the
stopped attempt are in `Tools/blender/car/master/superseded/` (untracked, not used).

## Run (one command, deterministic)

    cd ~/RobotJetWorld/Tools/blender/car/master
    /opt/homebrew/bin/python3 car_master.py ~/MiamiBlueTransformer/07_chain/car/fix4            # ~70 s + renders (~6 min)
    /opt/homebrew/bin/python3 car_master.py ~/MiamiBlueTransformer/07_chain/car/fix5 --no-render  # another chain round
    options: --out DIR  --tag T  --no-render  --renders fold,landing,unfold
             --fold k=v,...  (fold_jump.FOLD_DEFAULT, e.g. drop=2.8,n_s=24)   --unfold k=v,... (UNFOLD_DEFAULT)

Output: `SourceArt/car/master/<chain dir name>/` (`fix4/` today):
- `clips/A_FoldDrive_L|R`, `A_CarPose`, `A_UnfoldRun_R|L`: `.json` sidecar (jet schema), `_rules.json`, `.npz` (pose tracks, ignored by git)
- `car_master_p10.blend` (game master: one marker per clip) and `car_preview_p10.blend` (JC's preview: run -> jump fold -> fall ->
  landing with sparks -> roll -> unfold -> run; wheels spin) - both git-ignored (*.blend)
- `review/*.mp4` (960x540 H.264; `fold_*`, `landing_*`, `unfold_*`: chase / side / front at real speed, `*_quarter_*` = every
  120 fps frame at 30 fps = 1/4 speed), `p10_result.json` (every number), `work/` (chain dump, timelines, sparks)
- the chain dump is re-extracted (Blender -b, RAM gate) only when the chain's lab blend is newer than `work/chain.npz`.

Files: `car_master.py` (driver, sidecars, timelines, renders), `fold_jump.py` (the clips), `clip_rules_car.py` (rules),
`jet_steps.py` (measures the jet fold clip's per-group steps -> `SourceArt/car/master/jet_fold_steps.json`), `extract_chain.py`,
`chainlib.py`, `master_core.py`, `write_master.py` (blends), `render_review.py`, `sheet.py` (contact sheets).

## The fold as built (A_FoldDrive_L; _R is the same on the other foot)
- key 0 = A_Run loop key 80 (_R: 34), A_Run verbatim to the push foot's touchdown (0.158 s), F2 junction 0.00 cm.
- Push stance 0.200 s (A_Run's 0.175 s stretched as far as the leg reaches), sole planted (toe pivot, 45 deg heel raise), centroid
  2.45 -> 2.70 m, vz -0.87 -> +4.16 m/s: ground reaction mean 3.98 g, peak 5.71 g (net peak 4.71 g), never pulling (min 0.42 g).
- Take-off = toe-off at 0.358 s (`takeoff_time`, phases ground -> air, boundary centroid 270.2 -> 244.6 cm = AIRZ). The game's car
  FoldTakeoff must use `takeoff_vz_cms` 415.9 (the jet's TakeoffVzLevel is 452) - a phase-4 seam, not done here.
- Air: ballistic bridged centroid (a_z -9.81, horizontal 14.28 m/s exactly), apex 3.58 m, drop apex -> landing 3.00 m (~10 ft),
  airtime 1.21 s, landing vz 7.6-7.7 m/s.
- Tug: legs AND arms reach their air pose 0.20 s after toe-off (knees 54 / 98 deg); the legs follow the chain's own folding legs
  (the chain folds the right knee up) plus a 35 deg knee tuck on the left that unfolds by lab 45 - never running or planted (soles
  >= 24 cm (_R 7 cm) above the road from 0.05 s after toe-off).
- fold_start 0.03 s after toe-off; the chain plays lab 11 -> 94 on a warp shaped by the measured step demand (1.05 s; every swap
  overlap 5 keys inside the lab's own overlap), the car is complete (stage 32 alone, lab 94, = A_CarPose to 0.00 cm, level 0.0 deg)
  at switch_t 1.442 s; predicted touchdown 1.566 s: margin 0.124 s = 2.98 frames at 24 fps (14.9 keys).
- A_CarPose: tyres seated on one plane (the chain's car tyres differed by up to 1.9 cm; the wheels drop <= 1.9 cm in their arches,
  eased in from lab 59), centroid (0, 0, 58.4 cm).

## Landing preview (Blender only)
After switch_t the car falls on, lands level on all four tyres at 1.564 s with 7.67 m/s, the body dips 10.9 cm in 0.028 s (full
compression: the underbody comes to 1.2 cm over the road = the scrape), rebounds once (1.4 cm over), rolls on at 14.28 m/s;
280 sparks (180 burst + a 0.3 s trail) from the underbody contact points, ballistic with drag and a bounce; wheels spin.

## Unfold (A_UnfoldRun_R / _L) - the weak part
The rolling car (0.04 s hold) runs the chain backwards (lab 94 -> 11) while both legs on IK keep the rear tyres rolling on the road
and the body rises on a support law (a_z 0 -> -g, peak 1.88 g) to 1.59 m, then a 0.40 s ballistic flight lands in A_Run's flight
(key 30) and the first foot strike is A_Run's (no slide: 1.2 cm). Total 0.90 s to the robot, strike at 1.13 s. This is a short hop
(the 2 m rise from car to running height cannot be supported by the folded legs all the way). Rules still fail: see open items.

## Rules (clip_rules_car.py; numbers in clips/*_rules.json)
Fold L / R: F1, F2, AIR, PUSH, SOLE, TUCK, DONE, SWAP, GROUND pass. F11 fails (worst 1.28x / 1.58x the jet-derived limit: TORSO
at the fold start, the swing foot's tug on _R). COMP: 4 / 5 detachments added over the chain's own (worst 5.0 cm, FOREARM_R at
the 43>41 swap); the chain itself has 44 sub-frame detachments at the same lab times (worst 5.6 cm), reported, not P10's.
A_CarPose passes. Unfold R / L: F1, F2, SWAP pass; F3 (35/41 keys pushing with no contact within 2 cm), F11 (5.4x), GROUND
(-15 cm), COMP (54/78 added) fail; SOLE passes on R (1.2 cm), 3.0 cm on L.

## Open
1. Unfold: the support IK (rear tyres on the road) jumps between contact points and the legs dip through the road near lift-off;
   needs a leg path designed like the fold's (or JC's call on a hop unfold mirroring the fold jump).
2. F11 over on a few keys (fold start torso blend, _R swing-leg tug); the chain needs ~109 keys at the jet's limits and the air
   gives ~126.
3. Game seams (phase 4): car TakeoffVz 415.9 cm/s from the sidecar; the Drive landing must play the dip + sparks at touchdown.
4. The 42>34 swap moves the visible centroid 37 cm (chain property, bridged per D46).

## Review (SourceArt/car/master/fix4/review/)
`fold_{chase,side,front}.mp4`, `fold_quarter_{chase,side}.mp4`, `landing_*` (sparks), `unfold_*`. Re-render only:
`car_master.py <chain_dir> --render-only [--renders fold,landing,unfold]` (P10_GLARE=1 turns the compositor glare on; off by
default because it streaks the car's speculars). Contact sheets: `sheet.py <blend> <out.jpg> <f0> <f1> <step> <cams>`.

---
# lambo_p10_fix (fix10) - every p10_check.json item worked, run end to end on the fix5 chain - 2026-11-29 ~02:15

Input: `MiamiBlueTransformer/12_game/spec/p10_check.json` (FAIL). Output now `SourceArt/car/master/fix5/` (the round-5 chain,
`07_chain/car/fix5/plan_final`, extracted 01:4x); `fix4/` stays as the old delivered build for comparison. One command:

    cd ~/RobotJetWorld/Tools/blender/car/master
    /opt/homebrew/bin/python3 car_master.py ~/MiamiBlueTransformer/07_chain/car/fix5      # 867 s incl. renders
    (log: SourceArt/car/master/fix5/logs/master_run.log, "DONE 867.2 s FAIL")

Probe / check scripts of this round: `Tools/blender/car/master/fix10/` (check_fold.py, check_unfold.py, try_fold.py,
chain_comp.py = the chain's own literal detachments, probe_legs.py = the chain's limb angles per lab frame).

## What changed
1. **Legs AND arms tucked and held (major 3).** fold_jump `build_fold`: the limbs no longer replay the chain's (reference's)
   limb motion after toe-off. Each limb tugs from its pose at the tug start (frozen: the run's swing does not carry on) into
   a tuck - hips 72-75 deg and knees 95-98 deg flexed from rest, feet 4-9 cm fore-aft of the hips, elbows 80 deg - reached
   0.175 s after toe-off and HELD (legs 0.15-0.2 s, arms 0.56-0.59 s). Then ONE move per limb, slerped in the TORSO frame
   (no hand / foot swinging past and back): the arms straight into the car's pose (lab 94) over 0.40 s; the legs over 0.25 s
   into the chain's own leg pose just before the 41>42 swap (lab 38.27), then the chain.
   Why the legs join the chain there: mid2 (stage 42) parks its lower-leg plates on the torso / hood, apart from the thighs
   (fix5: LEG_L 11 parts, LEG_R 10 parts incl. a wheel). Tried and measured: legs held to the car layout through mid2 give a
   65 cm (p95) silhouette pop at the 41>42 swap (with the plates carried by the body) or tear them off the body by up to
   22 cm (without). So from ~0.6 s after toe-off the legs follow the chain's mid2 -> car motion (R knee 115 -> 155 -> 27 deg,
   feet fore-aft up to 1.37 m apart): that part is still the reference's and fails TUCKMOVE. **Chain round: refit mid2 / mid3
   legs from the held tuck** (numbers in the TUCKMOVE block of `clips/A_FoldDrive_*_rules.json`).
   Arm / leg plates the chain parks on the body in mid stages (no part of the limb's root group, touching a non-limb part at
   the stage key) ride with that body group (`carriers`, `apply_carriers`; 9 clusters on fix5, e.g. FOREARM_R C1_062 on ROOF
   in mid1: was torn 51 cm off by the tuck, now 2.9 cm).
2. **TUCK measured on the geometry (major 4)** `clip_rules_car.tuck_check`: the first key after toe-off from which every leg
   AND arm group stays within 3 deg (relative to TORSO) for 0.1 s; there knee / hip / elbow flexion relative to the REST pose
   (identity locals; rest knee measure 8.4 deg), feet fore-aft of the hip; toe-off -> tuck one tug (no turn-back). New
   TUCKMOVE: tuck -> car one monotone move per group (angle to the end pose, knee and elbow angles never turn back > 2 deg),
   no fore-aft scissor > 0.4 m.
3. **COMP judged literally (major 5)**: every detached cluster > 2 cm on the clip as shown fails, whatever its cause; each
   cluster is listed with `in_chain` (the lab at the same lab time has it too) and `worst_added_cm` for the chain round.
4. **SWAPC, swap continuity (major 6)** at every meet key: visible-centroid step <= 15 cm and each stage's vertices within
   25 cm (p95) of the other's. PROPOSED limits, the lead to confirm: calibrated on the chain's own swaps with chain-posed limbs
   (p95 17-21 cm, steps 5-10 cm, except 42>34 ~40 cm). Only 42>34 fails (39.8 cm step: chain mid2/mid3 fit, D51 option B).
5. **Unfold F3 cap from the spec (major 8)**: supported a_z <= A20 (+1.5 g), support per sample as spec 2.10 (tyre within 1 cm or
   sole within 5 cm). The hop unfold (`unfold_hop.py`, builder 2, never approved) launches at +6.1 g, so it FAILS F3 now: kept
   only as the current render, waiting for the lead's call. Under A20 a hop cannot work at all (a wheelie lifts the centroid to
   ~1.0 m, so 1.5 g gives v ~3.5 m/s and an apex ~1.6 m, below the robot's 2.45 m strike height); the earlier support-rise
   unfold (`fold_jump.build_unfold`) on fix5 with a_up 1.5 g dips 15-55 cm through the road at every z_lo 1.6-2.2 / t_s 0.5-0.9
   (`fix10/grid_unfold.log`). A natural A20 unfold needs a designed leg path (legs extending under the body on the rear tyres).
6. **Unfold ground dip (blocker 2)**: before the strike a foot below +0.5 cm is lifted by leg IK (smoothed +-5 keys, body
   re-placed): L -22.2 cm -> -0.07 cm, GROUND passes both sides. **Unfold L SOLE 2.99 cm is A_Run's own**: P2's run slides its
   L stance sole 2.99 cm by the same measure (R 1.22 cm) (`fix10/run_sole.py`); the unfold replays A_Run's foot path, so the fix
   is a sole lock or P2's run.
7. **D46 offset over the A_Run lead-in (medium)**: stored = visible + the robot-end offset (constant) from the push foot's
   touchdown on, the offset ramped in over A_Run's lead-in keys (bookkeeping on A_Run-verbatim keys); the offset is iterated to
   0.1 mm (no step at toe-off). PUSH now also reports the visible centroid: rise 25.0 cm visible = 25.0 stored, ground
   reaction 0.33-6.42 g visible (was -1.36..6.28 g against 0.42..5.71 stored).
8. **Full vertex sets (medium)**: GROUND and F11 (final check) on every visible vertex (the tuner still samples every 4th).
   The unfold's A_Run-own F11 allowance (+0.02 over A_Run's own ratio from the strike on) is kept and marked "needs the lead OK".
9. **Car whole earlier (minor / major 7)**: drop 3.2 m (10.5 ft), push 25 cm, switch margin 0.17 s: the car is complete
   0.17-0.18 s (4.1-4.3 frames at 24 fps) before touchdown (was 2.6-3.0 frames). Airtime 1.27 s, landing vz 7.86 m/s,
   take-off vz 4.53 m/s (`takeoff_vz_cms` 453.3 / 453.5), apex 3.78 m.
10. F11 feedback warp: limb tug / move steps (timed in seconds, not on the warp) are left out of the feedback (they had driven
    the warp into collapse, worst 1.6 -> 20); carried plates stay in it. Fold F11 worst 0.959 (L) / 0.986 (R), 0 overs.

## Results (fix5, `clips/*_rules.json`)
| clip | pass | fails |
|---|---|---|
| A_FoldDrive_L / _R | F1 F2 AIR PUSH SOLE TUCK DONE F11 SWAP GROUND | TUCKMOVE (legs after the mid2 join, elbows 20 deg), SWAPC (42>34 39.8 cm), COMP (literal: 74 / 78 fails, worst 9.2 cm = mid1 L-leg cluster at the hip, P10-added; chain-own worst 7.5 cm THIGH_R C3_053 at the 42>34 meet) |
| A_CarPose | all | - |
| A_UnfoldRun_R | F1 F2 SOLE (1.23 cm) SWAP GROUND | F3 (+6.14 g vs A20), F11 (111 overs, worst 1.13), SWAPC (34>42), COMP (58, all chain-own, worst 7.5 cm) |
| A_UnfoldRun_L | F1 F2 SWAP GROUND | F3, SOLE (2.99 = A_Run's own), F11 (254 overs, worst 1.41), SWAPC, COMP (46, chain-own but 1) |

Fold numbers: toe-off 0.350 s, tuck at +0.175 s, legs leave the tuck at +0.32 s (in the chain's pose by the 41>42 swap,
+0.57 s), arms leave it at +0.69 s, car complete at 1.44 / 1.45 s, touchdown 1.62 s, landing preview: dip 10.9 cm in 0.028 s,
280 sparks. Renders: `review/fold_*`, `landing_*`, `unfold_*` (960x540; `*_quarter_*` = 1/4 speed). Contact sheet of the fold
(quarter speed, side): `Tools/blender/car/master/fix10/f_fold_qside.jpg` - row 2 is the held tuck.

## Open (for the lead / chain round)
1. Chain round: refit mid2 / mid3 legs (and the mid1 L-leg hip contact, 9.2 cm) from the held tuck; the 42>34 swap step
   (39.8 cm); the chain-own literal detachments (fix5: up to 7.5 cm, list in COMP.clusters with in_chain true).
2. Lead: the unfold (hop at 6.1 g vs A20; under A20 a designed leg-extension rise is needed); SWAPC limits (15 cm / 25 cm p95);
   the unfold's A_Run F11 allowance; the higher push (peak ground reaction 6.4 g, push 25 cm) for the 3.2 m drop.
3. P2: A_Run's L stance sole slides 2.99 cm (unfold L SOLE).
Commit: `2f724e4` (tools, fix5 clips / rules / result / review renders, this section).

# lambo_p11 (fix11) - the master serves D53 / D55 / D56 on any chain dir; smoke run on fix5 - 2026-11-29 ~03:25

Input: lead decisions 18 / 20 / 21 (D53, D55, D56, `12_game/spec/spec_v23_notes.md`), `12_game/spec/p10_recheck.json`. One command, any chain
(4 or 5 stages), runs on different chains kept apart with `--out`:

    cd ~/RobotJetWorld/Tools/blender/car/master
    /opt/homebrew/bin/python3 car_master.py <chain_dir> --out <dir>      # fix5: 1487 s incl. 4 render segments
    /opt/homebrew/bin/python3 car_master.py <chain_dir> --out <dir> --rules-only    # re-judge saved clips (~225 s)

Smoke output: `SourceArt/car/master/fix5_p11/` (chain fix5; `fix5/` = the fix10 delivery, untouched).

## What changed
1. **Legs tucked up for the whole air phase, one designed fold into the rear quarters (D56).** fold_jump: legs tug within
   0.183 s of toe-off into a deep tuck (thighs up, heels to the seat: knee 139-151 deg, hip 71-86 deg from rest), HOLD it, then
   ONE move per leg joint straight into the CAR's leg pose (L 94), 0.55 s, ending at the last swap (34>32 + 2 keys): thigh first,
   knee opening after it (`knee_lag` 0.35), each joint on `hinge_slerp` (knee / elbow angle interpolated monotonically even where
   the car layout twists the limb). The legs never replay the chain's (reference's) leg motion any more. Joint offsets = the
   chain's own (`limb_gt` 'chain': hips move with the chain body), so every mid mesh's leg parts follow the tuck; only arm plates
   parked on the body ride with it (`carry_limbs` 'arms'). Arms: tug, hold, one hinge move into the chain's pose just after the
   last swap, then the chain closes the doors over >= 0.15 s of the warp (`door_t`; was: the last key).
   For the chain round: `clips/A_FoldDrive_*_limb_path.json` = every air key's L, stages and limb-group local rotations /
   offsets (the tucked configuration to refit mid stages to).
2. **Hop unfold per D55 (both rendered).** unfold_hop: kick peak 6.82-6.83 g ground (T_push 0.14, never pulling); landing
   stances flatter (p_land 3, knee takes up to 0.6 m): 5.32 / 3.7-4.4 g. Legs: car rear quarters -> one move into the fold's
   tuck (0.35 s) -> held -> the strike knee drives up while the shin swings under it, reaches the touchdown pose 0.04 s before
   the strike, the falling body sets the foot down; the other leg ends on A_Run's swing. The fix10 pre-strike foot lift is off.
   Strike foot: min 55 / 72 cm before its final descent, monotone 104 cm -> 0 over the last 0.133 s (no skim, no re-lift).
   Preview renders `unfold_*` (R) AND `unfoldL_*` (L, after a cut to a rolling car).
3. **Rules** (clip_rules_car): TUCKMOVE judged per joint (rotation relative to its parent; torso-frame numbers reported) tuck ->
   car for legs, tuck -> join for arms, + `design_only` (robot joint offsets: the master's rotations alone); FEETUP (new: feet
   never below the body's TORSO/HOOD/ROOF lowest point once the torso has pitched >= 45 deg or the legs' move has started,
   2 cm tol); DOORS (new: door close after the join >= 0.1 s); F3 for the fold (take-off stance <= 7 g, never pulling; A_Run
   lead-in reported only) and the unfold (kick + landing stances <= 7 g impulsive, A20 elsewhere, never pulling, supported);
   LANDRUN (new: strike foot >= 15 cm before its final descent, monotone after; other foot >= 2 cm); COMP literal on EVERY
   key of the air / unfold (was every 5th); SWAPC step <= 15 cm (+ p95, per-part max reported); GROUND every vertex every key.
4. **Landing preview**: the underbody really touches (-0.2 cm at the deepest compression, `underbody_min_z_cm`, scrape true),
   280 sparks.
5. **Any chain dir**: stages from the chain (chainlib `stages` / `mids`, carriers over the chain's mid stages, sidecar stage
   intervals); `--out` + `work/chain_src.json` (the cached dump is re-extracted whenever the lab blend differs, so one --out
   never mixes chains); `--rules-only`.

## Results (fix5_p11, `clips/*_rules.json`)
| clip | pass | fails |
|---|---|---|
| A_FoldDrive_L / _R | F1 F2 AIR PUSH SOLE TUCK DONE DOORS F3 SWAP GROUND | FEETUP -7.5 cm (k145, stage 34 legs), TUCKMOVE (literal knee turn-back 31 / 18 deg, scissor 0.62 m = the chain's joint offsets; design_only: knee 1.3 / 0 deg, scissor 0.02 m, elbows 6.2 / 4.6), F11 54 overs worst 1.11, SWAPC 41>42 22.0 cm, 42>34 37.0 cm, COMP 246 (worst 22.4 cm: mid1 R shin/foot apart from mid1 THIGH_R at the knee once the leg is tucked; chain-own worst 7.6) |
| A_CarPose | all | - |
| A_UnfoldRun_R | F1 F2 F3 LANDRUN SOLE SWAP GROUND | F11 214 overs worst 1.41 (TORSO k130), SWAPC 34>42 41.8 cm, COMP 332 (worst 42.6 cm, mid2 FOOT_R) |
| A_UnfoldRun_L | F1 F2 F3 LANDRUN SWAP GROUND | SOLE 3.0 cm (A_Run's own), F11 182 overs worst 1.37, SWAPC 34>42 41.3 cm, COMP 348 |

Fold numbers: toe-off 0.35 s, take-off vz 4.84 m/s (push peak 6.98 g), tuck at +0.183 s held 0.25 s, legs' move +0.42 -> +0.97 s,
car complete 1.475 s, touchdown 1.653 s (4.28 frames margin), drop 3.2 m, landing vz 7.86 m/s. Contact sheet (quarter side):
the tuck reads as a curl, the doors close over the last ~4 samples, the mid stages still read as loose plates (chain).

## Open
1. Chain round (D56): refit mid1 / mid2 / mid3 legs to `A_FoldDrive_*_limb_path.json` (knee gap at mid1 R 22 cm; mid2 lower-leg
   plates 16-43 cm off once they follow the tuck; symmetric hip / knee offsets: the literal knee turn-back and 0.62 m scissor
   are the chain's joint offsets); the 42>34 / 34>42 swap step (37-42 cm) and 41>42 (22 cm).
2. F11 on the unfold's designed leg moves (T_um 0.35 s, the knee-up strike) and the torso turn: needs longer windows or a
   looser warp; fold F11 54 overs at <= 1.11.
3. Lead: FEETUP's 45 deg pitch gate and 2 cm tolerance, LANDRUN's 15 cm, treating the unfold landing stances as impulsive
   pushes (D55 names take-off and kick only), the per-joint TUCKMOVE measure.

# lambo_p10 D57 (lead decision 22: fast fold, then a falling Lamborghini) - Sun 2026-11-29

Input: `12_game/spec/spec_v23_notes.md` decision 22 (D57) on top of 18 / 20 / 21; tested on the round-6 winner chain fix6B
(4 stages 43 > 41 > 34 > 32; it still has its 41>34 swap flicker, the chain round fixes that in parallel). One command:

    cd ~/RobotJetWorld/Tools/blender/car/master && /opt/homebrew/bin/python3 car_master.py \
      ~/MiamiBlueTransformer/07_chain/car/fix6B --out ~/RobotJetWorld/SourceArt/car/master/fix6B_d57 \
      --fold leg_end=premeet,L_join_leg=31,leg_pre=2,hip_flex=60,T_move_arm=0.55 \
      --unfold leg_chain=2,leg_chain_post=0,sole_lock=1,T_ext=0.37,knee_up=5,off_lead=1.0
    # build + rules + blends 212 s (--no-render); renders: --render-only (--renders fold,landing,unfold,unfoldL,sheet)

(the round-6 command without `knee_lag=0`: D57's default knee_lag 0.2 keeps FEETUP; `T_move_arm` is squeezed by `arm_fit`).
Output: `SourceArt/car/master/fix6B_d57/` (fix6B's own output untouched).

## What changed
1. **Fold (fold_jump, D57 defaults).** `fold_T` 0.65: the chain warp runs from take-off to take-off + 0.65 s and the clip ends
   there (switch_t = the complete car, level, L 94, stage 32); the complete car then falls the rest of the airtime in the Drive
   state (the preview's LANDING piece: fall, full compression, underbody scrape, 280 sparks, roll on). Quicker tug (legs
   `T_tuck` 0.13 s, arms 0.12 s), the whole robot held tucked `hold_min` 0.09 s (arms hold with the legs: `arm_fit`), the legs'
   one move into the chain's tucked pose (premeet) on `knee_lag` 0.2, the arms' one move ending at their join (`arm_fit`), the
   doors closing over the last `door_t` 0.10 s, `move_ramp` 0.2. The Warp takes meeting floors (`meet2_T` 0.39: the 41>34
   meeting after the legs' move). `fold_T 0` = the pre-D57 timing.
2. **F11 at 2.0 x** the jet fold clip's per-group steps (`fold_jump.F11_FAC`, Env `f11_fac`, `car_master --f11`); fold AND
   unfold (the unfold mirrors the fold). The warp demand table uses the same limits.
3. **Unfold (unfold_hop).** `unf_T` 0.55: the reversed chain's warp ends 0.55 s after the kick's lift-off (was: 0.15 s before
   the strike); the complete robot then falls with its legs held (leg_chain 2) and comes down into the stride (T_ext 0.37).
4. **Rules (clip_rules_car).** DONE: switch_t 0.50-0.65 s after take-off (`DONE_WIN_S`) and >= 0.55 s of car fall
   (`CAR_FALL_MIN_S`), reports fold_end_after_takeoff_s / car_fall_s / fold_end_rel_apex_s; new unfold QUICK: the unfold complete
   (lab 11, robot alone) 0.45-0.65 s after lift-off, before the strike; F11 text = F11_FAC. Two measurement changes for the
   faster fold (lead to confirm): FEETUP before the 45 deg pitch gate judges the legs' move against the HELD-TUCK foot level
   (a foot may not sink > 2 cm below it; after the gate: above the body's lowest point as before); TUCKMOVE judges the one move
   from the held tuck's settled end (inside the held window every group is within TUCK_TOL 3 deg; the knee still closing there
   from the chain's joint offsets was counted as a 2 deg turn-back).
5. **Previews (render_review / car_master / sheet).** EEVEE motion blur, shutter 1/120 s (180 deg at 60 fps; scene 120 fps ->
   shutter 1.0 frame) at every render step. The cameras follow the body's height: `work/cam_track.json` (car_master.cam_track:
   the visible centroid z per preview frame) smoothed by a critically damped spring (omega 9 rad/s) on a 0.5 m leash; the look
   targets sit on the body (chase 2.3 m over it). Per segment: the 3/4 chase at real speed (24 fps) and the chase + side at
   quarter speed; the fold segment runs to the touchdown + 40 frames; `review/sheet_fold_chase_side_every8.jpg` (take-off to
   touchdown, chase + side rows, 1596 px).

## Results (fix6B_d57, `clips/*_rules.json`)
| clip | pass | fails |
|---|---|---|
| A_FoldDrive_L / _R | F1 F2 AIR PUSH SOLE TUCK FEETUP TUCKMOVE DOORS DONE F3 F11 SWAP SWAPC GROUND | COMP (fix6B: COMP too) |
| A_CarPose | all | - |
| A_UnfoldRun_R / _L | F1 F2 F3 LANDRUN SOLE QUICK F11 SWAP SWAPC GROUND | COMP (fix6B: F11 + COMP) |

Fold (L / R alike): toe-off 0.35 s, take-off vz 4.78 m/s (push peak 6.87 g), tucked at +0.125 s (knees 150 / 139, hips 70 / 56,
elbows 83 / 82 deg), whole robot held 0.108 s, legs' move +0.22 -> +0.375 s, swaps 43>41 +0.258 s, 41>34 +0.392 s, 34>32
+0.542 s (mid stages on screen 0.59-0.91 s = 0.33 s; fix6B 0.69 s), doors close over the last 0.10 s, **fold complete +0.650 s
after take-off** (0.167 s after the apex at +0.487 s), **the complete car falls 0.652 s**, touchdown 1.652 s, **airtime 1.302 s**,
**drop apex -> landing 3.20 m**, landing vz 7.91 m/s, level (pitch / roll 0.0). F11 0 overs (worst 0.99 HAND_R, 2.0 x); FEETUP
margin +4.5 cm; knee / elbow turn-back 0.05 / 1.01 deg, scissor 0.34 m; SWAPC 4.3 / 13.1 / 9.8 cm. Landing preview: underbody
-0.19 cm (scrape), dip 12.3 cm, 280 sparks.
Unfold (R / L): kick 6.84 g, lift-off 0.333 s, swaps +0.083 / +0.300 / +0.408 s after lift-off, robot alone +0.433 s, **unfold
complete +0.550 s**, **robot falls 0.50 s**, strike 1.383 s (airtime 1.05 s, apex 2.06 m over lift-off), landing stances 5.32 /
4.02 (L 3.72) g, LANDRUN strike foot >= 35 / 31 cm before its final descent, SOLE 0.0 cm, F11 0 overs (worst 0.87).
COMP: chain-own gaps <= 4.9 cm (as fix6B); P10-added worst 5.6 cm = mid1 SHOULDER_L + FWHEEL_L (C1_000 / C1_015) on the last
keys of the 41>34 overlap (k83-91, L 33-33.5, the stage past its own meeting; delaying the arms' move does not change it) and the
mid1 left leg 4.8 cm at k75-76 (fix6B 3.0); unfold P10-added <= 2 cm except 1 cluster.
Renders (`review/`, 473 s for 4 segments + sheet): the model stays in frame through the jump; the chase shows the take-off, the
tug, the jumble ~0.3 s, a whole car from ~+0.6 s, the fall and the sparks; the side shows the 3.2 m level drop. The 41>34 swap
flicker and the dark mid-stage plates are the chain's (fix6B); a chain round drops straight into this command.

## Open
1. Lead: the two measurement changes (FEETUP held-tuck level before the pitch gate, TUCKMOVE from the settled tuck), QUICK's
   window 0.45-0.65 s, airtime 1.302 s vs ~1.2-1.3 (drop 3.15 would give ~1.29 s).
2. COMP: mid1 shoulder / front-wheel cluster 5.6 cm at the 41>34 overlap's last keys (fast warp), mid1 left leg 4.8 cm at k75.
3. Chain round: the 41>34 flicker, the sill plank / spikes and the graphite interior (D57) - rerun the command above on the new
   chain dir with its own --out.

# lambo_p10 round-7 finisher (recheck7 on fix7B) - Sun 2026-11-29

Input: `07_chain/car/recheck7.md` (1 blocker, 3 major, 2 minor). Chain fixes in `07_chain/car/fix7B/` (notes
`07_chain/car/NOTES_fix7B_finisher.md`), master fixes here. One command (the D57 one on the new chain, ~4 min + renders ~12 min):

    cd ~/RobotJetWorld/Tools/blender/car/master && /opt/homebrew/bin/python3 car_master.py \
      ~/MiamiBlueTransformer/07_chain/car/fix7B --out ~/RobotJetWorld/SourceArt/car/master/fix7B \
      --fold leg_end=premeet,L_join_leg=31,leg_pre=2,hip_flex=60,T_move_arm=0.55 \
      --unfold leg_chain=2,leg_chain_post=0,sole_lock=1,T_ext=0.37,knee_up=5,off_lead=1.0

## What changed (master)
1. **Swap cross-fade** (recheck7 major 2). `car_master.swap_fades`: over each 5-key swap overlap the outgoing stage's `fade`
   goes 1 -> 0 and the incoming 0 -> 1 (u = 1/6 .. 5/6, both 0.5 at the meeting key), so the two stages are never both fully
   opaque. The timelines carry `fade` (+ `swap_fade_windows` in meta); `write_master.py` keys `["fade"]` LINEAR from it (the
   materials' FADE_MIX + dithered render method draw it). Sidecars: new `stage_fade` (per stage [t0, a0, t1, a1] ramps) for the
   UE runtime = a masked material with a DitherTemporalAA opacity on a per-stage scalar.
2. **Orphan carriers** (major 3, the slab; COMP 7.1 cm). `fold_jump.carriers` (`ORPHANS = True`): a body cluster that the chain
   hangs on a re-posed limb only, judged at the stage's outgoing meeting, rides with that limb (eased in over lab
   Lm-1.5 .. Lm-0.5). Found: mid1 SHOULDER_L + FWHEEL_L C1_000 / C1_015 on UPPERARM_L C1_026 (41>34), mid3 C3_044 on FOREARM_R
   (34>32). An unwindowed first try (also judged at the key / incoming meetings) tore C3_044 off (43.7 cm): dropped.
3. **Fall camera** (major 4). `cam_track.json` gets `fall` windows (fold: fold end -> touchdown; unfolds: unfold complete ->
   strike). `render_review.py`: cameras (CAM_FOLLOW) and look targets (CAM_LOOK) follow separate heights; over a fall window the
   camera HOLDS its height (follows only once the body is 1.6 m below), the look target stays on the body and dips by 0.6 x the
   camera's excess height, then a softer spring (omega 4, leash relaxing to 0.5 m over 0.25 s) settles it after touchdown.
   `P10_CAM_PIN=1` = the D57 camera. Fold sidecar `air.camera` carries the same numbers for the game camera.
4. **Sparks** (minor). A hot yellow-orange core (1.0, 0.42, 0.06) x 4 and an orange halo (x 3.2 radius, strength 1.6), both
   fading to their silhouette (Layer Weight), thinner and stretched along the velocity (length speed / 14 m, 0.1-1.2 m);
   `P10_SPARK_CORE` / `P10_SPARK_HALO` = "r,g,b,strength". (Strength 22 went cream under AgX.)

## Results (fix7B, `clips/*_rules.json`)
| clip | fails | notes |
|---|---|---|
| A_FoldDrive_L / _R | COMP only | n_fail 33 / 31 (42 / 40); worst 4.8 cm P10-added = mid1 left leg k75-76 (as before); the 7.1 cm C1_000 / C1_015 cluster is gone; chain-own worst 3.0. F11 0 overs (worst 0.991 HAND_R), FEETUP margin +1.2 cm (k105), DONE 0.65 / 0.65 s, SWAPC pass (41>34 step y 10.5 cm) |
| A_CarPose | - | |
| A_UnfoldRun_R / _L | COMP only | worst 3.3 cm chain-own (C3_004 SHIN_L); QUICK, LANDRUN (35.2 cm), F11 (0.875) pass |

Renders (`SourceArt/car/master/fix7B/review/`, pop scan = frame-difference ratio to the median of the 4 frames either side):
- Fold chase: spikes 43>41 1.55 / 1.32, 34>32 1.31 only (fix6B_d57: 1.78 / 1.33, 41>34 1.68, 34>32 1.56 / 1.59). The 41>34
  spikes are gone. Unfold chase: 78>79 1.71 (2.38-2.48), 86>87 1.32, 91>92 1.30; the 32>34 and 73>74 spikes are gone.
  The overlaps read as a 1/24 s dissolve.
- Fall (fold quarter chase, k120 -> k200): horizon rises 105 px (fix6B_d57: 25 px), car centroid drops 58 px then the ground
  rises past it; touchdown framed, sparks in frame.
- Mid stages: graphite now covers mid1 22.5 % / mid3 35.9 % of the area at sRGB 0.50 (chain round); the interior reads mid grey.

## Open (lead)
1. The mid stages are still on screen k70.5-k109.5 = 0.33 s. Pulling 34>32 earlier is blocked by F11: lab 33 -> 73 already
   runs at 0.96-0.99 of the 2.0 x jet steps (per-key ratios k91-k105); 0.15 s would need about 4 x. Lead's call.
2. The "slab" no longer detaches (it rides the upper arm), but mid1's left front-wheel / shoulder plate C1_000 (p95 43 cm from
   the cluster, as fix6B_d57's) still sticks out forward-left in the chase at k83-86 like its right twin C1_024; in the unfold
   (chain-posed) at j79-91. A chain-side tuck of mid1's FWHEEL plates would remove it.
3. 34>32: stage 32's shell panels still appear (cross-faded) rather than arriving from stage 34's panels (chain work).
4. COMP <= 2 cm: fold 4.8 cm (mid1 left leg, P10's premeet leg move at k75-76), unfold 3.3 cm chain-own (no fit_ties mover).
5. Exporter: the graphite slot is now `M_Graphite_Mech_41` / `_34` (one per stage, each with its own normal atlas);
   SK_Stage41 / SK_Stage34 need that 2nd section (MI_Graphite); the runtime needs `stage_fade` (masked dither).

# lambo_p10 round 8 (recheck7 + recheck7_b on fix8B) - Sun 2026-11-29

Input: `07_chain/car/recheck7.md` and `recheck7_b.md`. The chain is `07_chain/car/fix8B` (a fix7B copy, rebuilt unchanged with its
one command; notes `07_chain/car/NOTES_fix8B.md`). One command (~4 min + renders ~10 min):

    cd ~/RobotJetWorld/Tools/blender/car/master && /opt/homebrew/bin/python3 car_master.py \
      ~/MiamiBlueTransformer/07_chain/car/fix8B --out ~/RobotJetWorld/SourceArt/car/master/fix8B \
      --fold leg_end=premeet,L_join_leg=31,leg_pre=2,hip_flex=60,T_move_arm=0.55,arm_add=15 \
      --unfold leg_chain=2,leg_chain_post=0,sole_lock=1,T_ext=0.37,knee_up=5,off_lead=1.0

## What changed (master)
1. **Hand-over swap fade** (recheck7_b major 2, ghost frames). Code: `car_master.fade_weights` / `swap_fades` / `stage_fade_sidecar`.
   - Over each m-key overlap the incoming stage fades in while the outgoing stage stays opaque. Both are opaque on exactly one key, c = (m - 1) // 2. Then the outgoing stage fades out under the incoming one.
   - With 5 keys: incoming 1/3, 2/3, 1, 1, 1; outgoing 1, 1, 1, 2/3, 1/3. The two add up to at least 1.33 on every key.
   - Sidecar `stage_fade`:
     - incoming ramp [t(k0 - 1), 0, t(solid), 1];
     - outgoing ramp [t(solid), 1, t(k1 + 1), 0];
     - `solid_keys_t` per swap (fold 0.608 / 0.742 / 0.892 s).
   - `swap_fade_windows` carry `solid` and `min_sum`. `P10_SWAP_FADE=cross` gives round 7's fade.
2. **Fall framing** (recheck7_b minor 5). In `render_review.py`, over a fall window the look target aims `P10_FALL_AIM` (0.55) of
   the way from the body down to its landing height: eased in over 0.25 s, out over 0.3 s, and the deeper of this and LOOK_TILT wins.
3. **Preview wheel spin** only while stage 32 shows (fold) and stopped by the 32>34 swap (unfold). `P10_SPIN_FROM_CAR=0` gives round 7.
4. **`review/sheet_fold_mid_chase_side_every4.jpg`** (`--renders ... sheetmid`): the fold's swaps, from the first overlap - 4 keys
   to the last overlap + 8, every 4th 120 fps key, chase + side.
5. **Fold options**, off by default:
   - `arm_join=meet<i>` (+ `arm_join_off`): the arms join the chain at the i-th meeting.
   - `arm_end=meet<i>` (+ `arm_end_off`): the arms' one move ends at the i-th meeting, then holds the join pose.
   - Both fail on this chain (TUCKMOVE / F11, see NOTES_fix8B.md): the chain's forearm swings about 180 deg relative to the tuck through stage 34.
6. **Arm tug**: `arm_add=15` in the command (was 10). arm_add 18 or more fails SWAPC 41>34.

## Results (fix8B, `clips/*_rules.json`)
| clip | fails | notes |
|---|---|---|
| A_FoldDrive_L / _R | COMP only | worst 4.8 cm, P10-added (mid1 left leg k75, as fix7B); F11 0 overs (worst 0.99 HAND_R); FEETUP +1.3 cm; DONE 0.65 / 0.65 s; TUCK, TUCKMOVE pass; SWAPC 4.4 / 11.5 / 9.7 cm (sil p95 17.7 / 24.9 / 21.4) |
| A_CarPose | - | |
| A_UnfoldRun_R / _L | COMP only | 3.3 cm chain-own (C3_004); QUICK, LANDRUN pass; F11 0 overs (0.875) |

Renders (`SourceArt/car/master/fix8B/review/`). Pop scan = the ratio to the median of the 4 frames on either side, spikes > 1.25:
- **Fold quarter chase:** none. fix7B had 43>41 1.55 / 1.32 and 34>32 1.26 / 1.31.
- **Unfold R / L:** only j78>79 1.49 / 1.49 (fix7B 1.71 / 1.72) and j105>106 1.30 (unchanged, not a swap).
- **Landing:** none.
- **See-through frames:** none in the mid-fold zooms (`07_chain/car/fix8B/r8/img/cmp_mid.jpg`).
- **Fall:** the ground shadow is in the real-speed chase from m36 (fix7B m40), about 0.42 s before touchdown.

## Open (lead / chain round)
1. **The 0.33 s middle is still a fast open chassis.** The grey smear at fold k80-86 is mid1's hood plates C1_031 / C1_032 (NOSE41,
   22-25 cm per key relative to the cluster). It is a chain plan item.
2. **mid1's front-wheel cluster C1_000 / C1_015 stands off mid1's narrow body** (p90 45-57 cm), but it lies 3-16 cm from stage 43's
   and stage 34's wheels at both meetings. It is not tucked here: tucking it would make it jump at the swaps.
3. **The wide door blade at k96-104 is mid3's open scissor door on the chain's own arm pose.** A chain round would have to keep it
   shut until the 34>32 open.
4. **The floor pan C3_000 and sill C3_016 are already inside the stage-32 outline** (0 / at most 7 cm).
5. **COMP <= 2 cm is not met:** fold 4.8 cm P10-added, unfold 3.3 cm chain-own.
6. **Runtime (UE):** `stage_fade` is now asymmetric, the masked dither per stage.

# lambo_p10 round 8b (round-8 continuation: items 2-5 + COMP) - Sun 2026-11-29

Chain unchanged (`07_chain/car/fix8B`). One command (~9 min build + ~10 min renders; spec in
`07_chain/car/fix8B/r8b/final.sh`):

    cd ~/RobotJetWorld/Tools/blender/car/master && /opt/homebrew/bin/python3 car_master.py \
      ~/MiamiBlueTransformer/07_chain/car/fix8B --out ~/RobotJetWorld/SourceArt/car/master/fix8B \
      --fold leg_end=premeet,L_join_leg=31,leg_pre=2,hip_flex=60,T_move_arm=0.55,arm_add=15 \
      --unfold leg_chain=2,leg_chain_post=0,sole_lock=1,T_ext=0.37,knee_up=5,off_lead=1.0 \
      --tidy "41:C1_000+C1_015:even;41:C1_024+C1_012:even;41:C1_000+C1_015:in:0.8;41:C1_024+C1_012:in:0.8;34:C3_009+C3_034+C3_089:fold:1;34:C3_024+C3_029:in:0.8;41:C1_031+C1_032:even;43:CR_019+CR_036+CR_038+CR_041+CR_046:inT:0.7:airF;43:CR_028+CR_034+CR_021+CR_049+CR_059+CR_062+CR_065:inT:0.7:airF" \
      --close 3

## What changed (master)
1. **`tidy_mid.py` (new), `--tidy SPEC`**: named part clusters move only while their stage shows alone. The offset is 0 on every
   swap-overlap key, so SWAPC, the hand-over fade and its one solid key per swap see the chain's own poses. Weight smoothstep
   up / down over 4 keys (`P10_TIDY_RAMP`). An F11 guard scales the weight down where the cluster's vertex step would pass 0.98.
   Modes `in`, `inT`, `fold`, `even`; `:air` / `airF` / `airU` (the robot's air run). Used for:
   - mid1's shoulder wheels C1_000 + C1_015 / C1_024 + C1_012 slide in 26 / 33 cm (recheck7_b 3a, the slab);
   - mid3's right door blade C3_009 + C3_034 + C3_089 folds up along the side, up to 57 deg (3b, the blade hanging out on the right);
     the left blade slides in (folding it broke F11);
   - the robot's forearms + hands slide in toward the chest over the tug (minor 6): FOREARM_R outer edge -1.14 -> -0.80 m.
2. **`--close N`** (`tidy_mid.comp_close`): detached clusters slide back to <= 1.2 cm over their key gap, spread over +-3 keys
   (fold 51 cluster-key moves, largest 3.6 cm; unfold 33, largest 2.1 cm). **COMP passes on every clip** for the first time.
3. `fold_jump` fold option `fa_roll` (forearm roll in the tuck): tested at 15 / 30 / 60 deg, makes the blades wider and fails
   TUCKMOVE (elbow turn-back 2.02 deg). Off.

## Results (fix8B, `clips/*_rules.json`)
| clip | fails | notes |
|---|---|---|
| A_FoldDrive_L / _R | - | COMP 0 clusters; F11 0 overs (0.99 rot HAND_R / 0.85 vert); FEETUP +1.3 cm; DONE 0.65 / car fall 0.65 s; SWAPC 4.6 / 11.5 / 9.7 cm |
| A_CarPose | - | |
| A_UnfoldRun_R / _L | - | COMP 0 clusters; F11 0 overs (0.875); QUICK, LANDRUN pass; SWAPC 9.7 / 13.4 / 6.5 cm |

- Stick-out p95 (`07_chain/car/fix8B/pl7/stickout7.py`): fold k80 C1_000 38.2 -> < 33.6 cm; k100 C3_009 54.2 -> < 30.8 cm;
  unfold j62 C3_009 / C3_029 52.6 / 53.0 -> 38.3 / 43.1 cm.
- Pop scan (quarter speed, > 1.25): fold chase k70>71 1.26, k129>130 1.25; unfold j78>79 1.49 / 1.50, j105>106 1.29 / 1.31.
  Landing and fold side: none.
- `stage_fade.solid_keys_t` unchanged: fold 0.608 / 0.742 / 0.892 s.

## Open
1. The middle 0.33 s is tidier but still an open grey chassis.
2. A motion-blur smear at the lower left at fold k80-84: mid1's feet (C1_007 / C1_008), 20-23 cm per key on P10's leg move, close to
   the chase camera.
3. The chain lab still has its 3.0 / 3.3 cm component gaps; the game clips close them (`--close`).
4. Runtime (UE): the tidy and close moves are ordinary per-part key tracks in the clip (no new runtime data).
