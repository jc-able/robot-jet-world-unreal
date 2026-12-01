# Car chain: fit role notes (Sat Nov 28 2026)

Everything written by this role is inside `07_chain/car/`. Nothing was written to `07_chain/tools`, `proofs`, `export_tools`,
the jet, the game repo or the skill (no new `__pycache__` anywhere: every runner sets `sys.dont_write_bytecode`, Blender
runs get `--python-expr "import sys; sys.dont_write_bytecode=True"`). All Blender runs: `-b --factory-startup` under memgate.

## 0. verify1 problems: what was fixed

| verify1 item | fix | check |
|---|---|---|
| BLOCKER stage SDFs not in the chain frame | `scripts/chain_frame.py`: ORIG_<s> now gets `transform_apply(location=True)` too, so its matrix_world is identity and its mesh holds the chain frame. Re-ran chain_frame -> export_tris -> group_robot -> label sheet -> export_fitdata -> export_nohead_sdf (`scripts/run_fit_fix.sh`, logs `logs/fit/`). | FRESH Blender session (`verify1/scripts/orig_probe.py`): every ORIG has loc 0 and matrix_world translation 0, verts in the chain frame. `fit/checks/sdf_vs_parts.json`: abs(sdf) at each stage's own PART points p50/p95 = 43 0.0021/0.005, 41 0.0021/0.005, 42 0.0020/0.0049, 34 0.0020/0.0049, 32 0.0020/0.0048 (all <= 0.003; before: mid2 0.026/0.084). Parts-vs-ORIG bbox centre shift <= 0.0054. |
| MAJOR thigh plates in TORSO | `scripts/group_robot.py` table: CR_024, CR_051, CR_055 -> THIGH_L; CR_037 -> THIGH_R; CR_061 -> ROOF. Config grouping + pivots re-written by it; rig.json and robot_groups.npz re-exported. | `screenshots/robot_groups_v3.png` (also copied over `robot_groups_v2.png`): both thighs fully green, no grey on the inner thighs. Group sizes now TORSO 13, ROOF 3, THIGH_L 6, THIGH_R 4. Pivots moved with the contacts: TORSO/hips (0, -0.0498, 0.0614) (was z 0.022), HEAD (0, 0.0516, 0.3825). |
| MAJOR robot key is a typed placeholder | `scripts/run_pose_fit.py`: the robot rig in a RUN pose (independent L/R thigh, shin, foot, upper arm, forearm pitch, thigh and upper-arm ab/adduction, torso lean, plus panel offsets and scale) fitted by pattern search to the fold reference masks (front + side). Push-off frame chosen by the side mask: f99-f101 have the trailing foot as the lowest point (on the ground) with the front foot in the air; at f102 the front foot lands and the trailing toe is 32 px up. **Robot key = 1-based f101 (4.1667 s, lab 11), the last push-off frame (toe-off): IoU front 0.747, side 0.725** (right leg forward). f100: 0.769/0.766 (left leg forward), f102: 0.742/0.767. | `fit/run_pose_f10{0,1,2}.json` (params + W per group), `screenshots/fit/run_pose_f10{0,1,2}.png` (grey both, red reference only, blue fit only). |
| (from the same item) TK / MEET_LAB / factor | `configs/car.json` timing: TK 43 = 11; k = (94 - 11) / 12 = 6.9167 (`build.shot.lab_frames_per_shot_frame`); meetings = TK midpoints moved to whole shot frames 1, 3, 6, 12 -> MEET_LAB 43>41 17.92, 41>42 31.75, 42>34 52.5, 34>32 94.0. Written with a `_fit_role` note; **the plan role confirms them and removes `meet_env`** (left in place). | |
| minor bytecode | `sys.dont_write_bytecode = True` added to `import_raw.py`, `chain_frame.py`, `render_robot_groups.py`; tools run with `--python-expr`. | `find 07_chain -name __pycache__ -newer NOTES_setup.md` = none. |
| minor TORSO starts | config `fit.multistart[torso]` = 0/30/60/90/120; every global fit runs `fit_multistart.fit_stage_ms` (keep 2, 8 polish rounds). Per-stage start lists in `fit/rules.json` (forward only after the robot, see 2). | |
| minor 480p gate calibration, unfold fit, wheel clustering | NOT done here (plan/lab roles). Wheels: the spec 2.4 disc test is too loose on these meshes (it calls armour plates discs: 22 "disc" parts on the robot, 26 on the car, `scripts/find_wheels_car.py`, `fit/wheels_all.json`); the car's four wheels and the reliable mid tyres were picked from the part tables and fitted with `export_tools/wheel_fit.py` instead (`fit/car_wheels.json`, `fit/mid_wheels.json`). Car tyre radius 0.076-0.083 vs robot wheel discs 0.069-0.072 (about 10 % bigger, as verify1 said). | |

## 1. How the fit runs (`scripts/fit_car_lib.py`, `scripts/fit_car.py`, rules in `fit/rules.json`)
The configurable `fit_rig`, `chain_fit` and the tipfit `fit_multistart` are imported unchanged; `fit_car_lib.install()`
swaps in subclasses. Their data terms are untouched; extra residuals are inserted BEFORE the regulariser block (so the
polish subclasses still find it as the last NP entries).

- **Asymmetric legs and arms (new, needed).** The in-stride stages are not mirror-symmetric (mid1: right leg planted,
  left leg trailing; mid2: right shin + foot planted under the nose). fit_rig mirrors R from L, so the first symmetric run
  put the chest shell onto mid1's planted leg (`fit/v1_sym/`). `asym_bases` THIGH SHIN FOOT UPPERARM FOREARM HAND get a
  right-side block `<base>#R` (mirrored like the left one, so equal values = the old symmetric pose); NP 57 -> 90. The
  leg/arm multistarts are split into _L and _R blocks. **Any tool that reads `params` / `params_delta` must run through
  `scripts/with_car_rig.py`** (it installs this rig, then runs the tool), e.g.
  `TCA_CONFIG=... TCA_PROJECT=... python3 scripts/with_car_rig.py ../tools/plan_chain.py`. W matrices need nothing.
- **Head tuck** (`scripts/head_tuck.py`, refit_41's method): HEAD pitch -60.7 deg, slide y -0.021, z -0.143 relative to
  TORSO, 99.6 % of head points inside the robot's head-less body (worst +0.002). Held fixed in every fit (global: these
  params; stage-to-stage: zero delta). HEAD is hidden from 41 on and owns no label on any stage.
- **Wheel spin held fixed:** strong prior (w 2.0, vs w_rot 0.004) on the wheel rotation component along its own axle (the
  rest axle in the global fit, the source stage's posed axle in the delta fit).
- **Wheel hubs:** car (32): each wheel group's posed hub -> the car's hub (FWHEEL -> front, RWHEEL -> rear, mirrored L/R,
  w 3) and its axle -> X (w 0.3). Mid2: front hubs (w 1.5). Mid3: front + rear hubs (w 1.5, axle 0.15). **Mid1: none**:
  its tyres are 30 % bigger than the robot's (r 0.091 vs 0.069) and the hub pull sent the fit face-up (-69 deg) twice
  (`fit/v2_nohub/global_41_hub_flipped*.json`); mid1 uses the fit without it.
- **Part matches** (refit_41's bidirectional point match, per stage): car: HOOD <-> hood (CV_018 052 046 084 055), ROOF <->
  roof + windshield (CV_077 074 095 065 106 026 050), FOREARM_L <-> left door (CV_044 033), FOREARM_R <-> right door
  (CV_024), HAND_L <-> left side intake (CV_038 108 080), HAND_R <-> right intake (CV_041 064 048 057). Mid2: HOOD <-> nose,
  ROOF <-> the V plates rising over the nose, SHIN_R + FOOT_R <-> the planted leg. Mid3: HOOD <-> nose (bumper + hood top).
  Without the mid matches ROOF landed on mid3's nose and HOOD on its roof, i.e. the two would swap places between stages.
- **Forward-only torso starts** after the robot: 41 30/60/90, 42/34/32 60/90/120. Without them mid3 fitted BACKWARDS
  (torso -64 deg, legs at the nose, `fit/v2_nohub/global_34_nomatch.json` and `fit/v1_sym/`).
- **Forced labels:** every part inside a measured wheel cylinder (tyre + rim + brake) -> the rig wheel group whose posed hub
  is nearest (`force_wheel_labels`). Hands needed no forcing: on the car the intake parts are HAND by the fit itself.
- Commands: `python3 scripts/fit_car.py global <s>`, `... chain <a> <b> --src global|chain`, `... relabel <json>`;
  `scripts/render_fit.sh <json...>` (Blender render + metrics + sheet); `scripts/fit_table.py`; `scripts/write_official.py`.

## 2. Results
**Which poses are official.** `blockout/chain/poses.json` = the robot-rig GLOBAL fits with the car rules, the in-between
ones written as exact stage-to-stage deltas from the previous global fit (`dpose(params_delta) @ W_prev` reproduces W to
<= 6.6e-6, `fit/checks/check_official.py` run through `with_car_rig.py`). Labels = the global fits' labels. Reason: the
global fits keep the semantic mapping on every stage (HOOD = nose/hood, ROOF = roof, doors = FOREARM, intakes = HAND, wheels
on wheels), the stage-to-stage fits do not (chain_34 puts mid3's left door on UPPERARM_L and its rear wheel on THIGH_L;
chain_32 ROOF/intake parts partly on FOOT_L/TORSO/SHIN_L), and they disagree with the global fits by 0.03-0.35 chain units
on nearly every group (TORSO pitch 123 / 112 / 104 vs 103 / 89 / 90). The stage-to-stage fits (spec 2.5: multistart from
zero and from the global fit's pitch, best kept, polish_delta) are kept as the alternative `blockout/chain/poses_chainfit.json`
(sequential: 41 global > 42 > 34 > 32) with labels `fit/labels_chainfit_<s>.json`; they move the previous stage's own
parts onto the next stage slightly better in places (src-parts IoU below). **Every group is flagged for a render check**
by the spec's 0.02 rule; the plan role's meeting IoU should decide which to build from, per pair.

**Torso pitch (deg, + = face down):** robot 0 -> mid1 74.8 -> mid2 102.7 -> mid3 88.9 -> car 89.6 (global). Mid2 overshoots
by about 13 deg (its nose dips; the planted right leg and the rising V plates hold the body). The tip is about 90 deg as
the spec expects; start pitches 0..120, keep 2, 8 polish rounds.

**Wheels.** Car: all four robot wheel hubs land on the car's hubs within 0.000-0.003 chain units (<= 1.5 cm), axles 1.9-6.9
deg off the car's X axle, spin about the own axle 0.0-0.5 deg (held fixed). Shoulder wheels -> front wheels, calf wheels ->
rear wheels on every stage after mid1. Mid stages: front hubs 0.018-0.046 from the measured tyre (mid1, mid2); mid3 on its
hub targets. The stage-to-stage fits let the spin drift (twist 14-33 deg on some wheels: swing-twist composition under big
swings; the prior only acts on the delta) - another reason they are not the official set.

**Labels.** Ties (best and second group within 6 mm, strict count, reported beside every result): 9 / 16 / 7 / 6 on the
global fits. Forced labels: wheel parts only (3 / 2 / 2 / 9). HEAD owns no part after the robot. Hands: car intakes
(CV_038 108 080 -> HAND_L, CV_041 064 048 057 -> HAND_R) by the fit itself; mid3's hands end on the open door tips
(C3_029 HAND_L, C3_009 HAND_R).

| result | stage | cost | IoU front | IoU side | torso pitch (deg) | label ties < 6 mm | forced labels | dev vs global > 0.02 |
|---|---|---|---|---|---|---|---|---|
| global_41 | 41 | 0.00037 | 0.813 | 0.823 | 74.8 | 9 | 3 | - |
| global_42 | 42 | 0.00383 | 0.718 | 0.701 | 102.7 | 16 | 2 | - |
| global_34 | 34 | 0.00468 | 0.598 | 0.655 | 88.9 | 7 | 2 | - |
| global_32 | 32 | 0.00276 | 0.788 | 0.690 | 89.6 | 6 | 9 | - |
| chain_42 | 42 | 0.00328 | 0.717 | 0.638 | 123.1 | 9 | 2 | TORSO, HEAD, HOOD, ROOF, SHOULDER_L, FWHEEL_L, UPPERARM_L, FOREARM_L, HAND_L, SHOULDER_R, FWHEEL_R, UPPERARM_R, FOREARM_R, HAND_R, THIGH_L, SHIN_L, RWHEEL_L, FOOT_L, THIGH_R, SHIN_R, RWHEEL_R |
| chain_34 | 34 | 0.00228 | 0.648 | 0.630 | 111.7 | 23 | 2 | TORSO, HEAD, HOOD, ROOF, SHOULDER_L, FWHEEL_L, UPPERARM_L, FOREARM_L, HAND_L, SHOULDER_R, FWHEEL_R, UPPERARM_R, FOREARM_R, HAND_R, THIGH_L, SHIN_L, RWHEEL_L, FOOT_L, THIGH_R, SHIN_R, RWHEEL_R, FOOT_R |
| chain_32 | 32 | 0.00254 | 0.687 | 0.657 | 103.7 | 25 | 9 | TORSO, HEAD, HOOD, ROOF, SHOULDER_L, FWHEEL_L, UPPERARM_L, FOREARM_L, HAND_L, SHOULDER_R, FWHEEL_R, UPPERARM_R, FOREARM_R, HAND_R, THIGH_L, SHIN_L, RWHEEL_L, FOOT_L, THIGH_R, SHIN_R, RWHEEL_R, FOOT_R |

| result | wheel | hub (chain) | to car hub | to stage's own wheel | axle vs car axle (deg) | spin twist (deg) |
|---|---|---|---|---|---|---|
| global_41 | FWHEEL_L | [0.2384, -0.3559, 0.1581] | 0.251 | 0.043 | 47.3 | -0.0 |
| global_41 | FWHEEL_R | [-0.2384, -0.3559, 0.1581] | 0.248 | 0.046 | 48.1 | 0.1 |
| global_41 | RWHEEL_L | [0.1429, 0.2598, -0.1471] | 0.106 | - | 19.3 | -0.0 |
| global_41 | RWHEEL_R | [-0.1343, -0.2369, -0.1543] | 0.553 | 0.034 | 40.5 | 0.5 |
| global_42 | FWHEEL_L | [0.2681, -0.3349, -0.1192] | 0.136 | 0.019 | 5.5 | 0.0 |
| global_42 | FWHEEL_R | [-0.2681, -0.3349, -0.1192] | 0.138 | 0.018 | 7.0 | 0.1 |
| global_42 | RWHEEL_L | [0.1342, 0.071, 0.038] | 0.257 | - | 69.6 | 0.0 |
| global_42 | RWHEEL_R | [-0.1281, -0.2173, -0.2353] | 0.554 | - | 31.6 | -1.3 |
| global_34 | FWHEEL_L | [0.1974, -0.316, -0.1058] | 0.082 | - | 2.0 | 0.0 |
| global_34 | FWHEEL_R | [-0.1974, -0.316, -0.1058] | 0.083 | 0.000 | 3.6 | 0.2 |
| global_34 | RWHEEL_L | [0.1979, 0.2863, -0.0941] | 0.046 | 0.000 | 5.0 | -0.0 |
| global_34 | RWHEEL_R | [-0.1977, 0.2862, -0.0941] | 0.046 | - | 7.0 | -0.4 |
| global_32 | FWHEEL_L | [0.1797, -0.251, -0.0598] | 0.002 | = car | 1.9 | -0.0 |
| global_32 | FWHEEL_R | [-0.1797, -0.251, -0.0598] | 0.003 | = car | 3.6 | 0.1 |
| global_32 | RWHEEL_L | [0.1772, 0.3056, -0.0579] | 0.000 | = car | 5.0 | 0.0 |
| global_32 | RWHEEL_R | [-0.1772, 0.3056, -0.0579] | 0.000 | = car | 6.9 | -0.5 |
| chain_42 | FWHEEL_L | [0.2681, -0.3349, -0.1192] | 0.136 | 0.019 | 15.1 | -14.3 |
| chain_42 | FWHEEL_R | [-0.2681, -0.3349, -0.1192] | 0.138 | 0.018 | 18.8 | -14.2 |
| chain_42 | RWHEEL_L | [0.0138, 0.1868, 0.009] | 0.213 | - | 71.2 | 15.3 |
| chain_42 | RWHEEL_R | [-0.1261, -0.2153, -0.2566] | 0.560 | - | 61.0 | -32.8 |
| chain_34 | FWHEEL_L | [0.1972, -0.316, -0.1056] | 0.082 | - | 2.1 | -0.4 |
| chain_34 | FWHEEL_R | [-0.1972, -0.316, -0.1056] | 0.083 | 0.000 | 3.6 | -0.5 |
| chain_34 | RWHEEL_L | [0.1976, 0.2861, -0.0941] | 0.046 | 0.000 | 5.1 | -15.0 |
| chain_34 | RWHEEL_R | [-0.1976, 0.2864, -0.0944] | 0.046 | - | 7.1 | -0.1 |
| chain_32 | FWHEEL_L | [0.1797, -0.2509, -0.0598] | 0.002 | = car | 2.1 | -1.4 |
| chain_32 | FWHEEL_R | [-0.1797, -0.2509, -0.0598] | 0.003 | = car | 3.6 | -1.4 |
| chain_32 | RWHEEL_L | [0.1772, 0.3056, -0.0579] | 0.000 | = car | 5.0 | -14.0 |
| chain_32 | RWHEEL_R | [-0.1772, 0.3056, -0.0579] | 0.000 | = car | 6.9 | -1.2 |
| chain result | previous stage parts moved onto this stage: IoU front | side |
|---|---|---|
| chain_42 | 0.777 | 0.724 |
| chain_34 | 0.698 | 0.729 |
| chain_32 | 0.658 | 0.741 |


IoU here = posed robot (HEAD hidden after the robot stage) vs the stage mesh, both rasterised from their triangles at 300 px
per chain unit, front (x, z) and side (y, z). For comparison the setup's stage-vs-reference IoUs were 0.84-0.93; a rigid-part
robot cannot fill Tripo's in-stride mids (mid3 has open doors, a cabin and a hollow cockpit the robot has no parts for).
The car's IoU was 0.829 / 0.750 without the part matches (`fit/v1_sym/global_32.json`): the matches trade about 0.05 of
silhouette for the right part mapping.

## 2b. Open items / blockers for the next roles
- The rig now has 93 parameters (right-side blocks). plan_chain / meet_iou / mid_poses / meet_correct must run through
  `scripts/with_car_rig.py` (checked only on the pose reconstruction, not on a full plan_chain run).
- `sched` rules that match by prefix also catch the `#R` blocks (`THIGH#R` starts with THIGH); rules by exact group name
  do not (plan_chain names the block `<base>#R_L`).
- MEET_LAB values are fractional lab frames on whole shot frames; the plan role confirms them and removes `meet_env`.
- The in-between stages' tyres are not all whole parts (mid1's trailing calf wheel is merged with its shin, mid3's rear
  right with its arch): spec 2.4 fallback (a) or (c) for the wheel role.
- Mid3 IoU front 0.60 is the weakest stage; check it in the lab render first.
- 480p gate calibration and the unfold fit are still open (not this role).


## 3. Files
- Fit results: `fit/global_<s>.json` (robot rig -> stage), `fit/chain_<s>.json` (stage to stage), each with params, cost,
  W per group, torso pitch, labels, multistart record; `fit/metrics.json`, `fit/table.md`.
- Official chain files for the plan role: `blockout/chain/poses.json`, `blockout/chain/labels_{41,42,34,32}.json`
  (`scripts/write_official.py`).
- Sheets (960 px): `screenshots/fit/check_<result>.png` = top row the stage's parts coloured by fitted label (front, side) =
  the colour-by-group check, bottom row the robot posed by the fit with the same cameras = the fit sheet.
  `screenshots/robot_groups_v3.png`, `screenshots/fit/run_pose_f10{0,1,2}.png`. Part-number sheets: `fit/render/parts_<s>.png`.
- Earlier runs kept for comparison: `fit/v1_sym/` (symmetric rig), `fit/v2_nohub/`, `fit/v3/`, `fit/chain_from_global/`.
