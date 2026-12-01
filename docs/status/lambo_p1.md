# lambo_p1 · P1 ground fold on a box proxy (spec v2.2 section 6.1 step P1)

Role lambo_p1, Sat Nov 28 2026. File owner of `Tools/blender/car/p1_fold/` and `SourceArt/car/p1_proxy/` only. No Unreal, no paid
API, nothing written in `MiamiBlueTransformer/07_chain/car` (read and copied once at the start).

**Verdict: partial.** The in-stride body path works on both push feet: run -> push stance -> toe-off free fall -> airborne robot
key -> front tyres down first (rolling) -> rear tyres last -> car rolling on at v_c. F1, F2, F5, F6, F7, F8 and F9 pass on both feet.
F3 fails ONLY on the support deceleration the measured contact needs (1.75 g against A20's 1.5 g) and on the car pose's own
hidden robot foot in the last 2 samples. F4 fails on the measured rear gap and, by 0.007 m/s, on one rear tyre's speed.

## 1. Inputs (copied to `Tools/blender/car/p1_fold/chain_copy/`, sha256 at copy time)
| file | sha256 |
|---|---|
| NOTES_setup.md | 2eb44c34d2499f2b43b5abcb3a7caadf89d901b8f9b5a92005ead94d7e820d3c |
| NOTES_fit.md | 95d328dd4fcfce68a08937d20a1bf72d5b49b3255a341da37062a1c5e33c4854 |
| configs/car.json | 8a5caa081deade1c2b6be9257cf94f59e20a874d533422f067c268351997ed72 |
| blockout/chain/poses.json | 175d885ea2701cfb9c61e009e0d3dbb1a5278602322b71feb8ec67c8214e4ec8 |
| blockout/chain/robot_grouping.json | 99de17337fcae49085d13eeb8c950bf6b0fcb750565d587932dc13946911ff79 |
| blockout/chain/stage_align.json | 2ee8dc1539e59095e014e9bd0bd80e03dbe0b00e44aabaf30585ceaeb988d9f4 |
| blockout/chain/ref_masks.npz | f9d97db6567030b40bfa994fe8afd9aeaa23385b7b12b2962df61ed7945cd614 |
| blockout/chain/ref_bboxes.json | 0a80b48c0c3f73e19aa61df4ef438b2b08e715fae0d0747a402aa14019993736 |
| blockout/chain/fitdata/rig.json | c8c68c649a1505b8d593fcf742a38a546ae66b8c3f39e1ea382d37a7ac8fcecf |
| blockout/chain/fitdata/tris_43.npz | 65d6777653e2e3bff244b15d5e14e020402fa3bb6d282342a4f8fc580d47db5f |
| blockout/robot_part_membership.json | 08d6df3fbf65c4f782cab0aef08b51942274c35cc07b8bbb33be48bc33b25982 |
| fit/car_wheels.json | a65ef2912bfa8da2bac0933f51adc0227497b694e7f42c92b81455b9c5cdad6b |
| fit/mid_wheels.json | 3dcb296215f4a136f148c0a1168b9aa63f97a1b855a8a19aac39e7e27b7a1727 |
| fit/run_pose_f101.json | e9d620e0212d3dd647e7d6e744e0c249dd4739e4d7409c787115965c4cb76e99 |
| scripts/with_car_rig.py | bb045504e529b75d801096884cda28d767c986a0521e245dfc96237b93699374 |
(`robot_groups.npz` 0b295b57... and `tris_32.npz` d9dfe154... were copied too, then deleted as unused.) The proxy uses the W
matrices of poses.json (rest -> stage), so the 93-parameter layout and with_car_rig.py are not needed to rebuild a pose.

## 2. What was built
- `fold_core.py` (numpy): proxy rig (22 groups from tris_43 + rig.json: vertices, area, area centroid, bbox; pivots and parents
  from car.json, UPPERARM on TORSO; wheel discs at the robot hubs with the CAR tyre radius per axle), the stand-in run, the
  window builder, the corrections, the descent plan.
- `car_master.py` (Blender 5.2): RIG/RIG_WORLD/RIG_<group> empties, Stage_43/41/42/34/32 collections (one box per group + wheel
  discs, `chain_mw`, CONSTANT `fade` + hide keys, 1/24 s overlap per swap), timeline RUN (2 cycles) -> W_L -> car hold; RUN_R
  (1 cycle) -> W_R -> car hold; ground line, 2 m ticks, centroid paths. Reads every 120 fps key back from the evaluated scene.
- `clip_rules_car.py`: F1-F9 at 1/24 s samples (contacts and tyre speeds also on the 120 fps keys), one table per push foot.
- `render_review.py` + `compose_review.py`: Workbench orthographic side/front renders following the root, strips, MP4s.
- `measure/measure_contacts*.py`, `measure/contacts_fold_a.json`: the tyre contact read on fold_a_ground.

Reproduce (each under memgate, `-b --factory-startup`): `Blender ... --python car_master.py -- --variant measured|a20`;
`python3 clip_rules_car.py measured|a20`; `Blender -b --factory-startup SourceArt/car/p1_proxy/car_master_p1_measured.blend
--python render_review.py -- measured work/render_measured`; `/opt/homebrew/bin/python3 compose_review.py work/render_measured
SourceArt/car/p1_proxy/review measured`.

## 3. Key numbers
| quantity | value | note |
|---|---|---|
| H, s_r | 4.891 m; s_r = hip_car / hip_jet = 2.746 / 4.64 = 0.592 | hip_jet = 0.58 x 8 m (spec 2.9) |
| stand-in run | cycle 0.7667 s (92 keys), v_c 14.28 m/s, stance 0.179 s, flight 0.204 s, stride 10.95 m | jet A_Run 1.0 s / 18.5 m/s / foot_flat 0.075-0.308 s, times x sqrt(s_r), lengths x s_r |
| run centroid | 2.25 m at touchdown (highest without IK clamps), +0.05 m flight apex; c at toe-off 2.170 | ballistic flights, 1.14 g stances |
| c_car | 0.585 m (car-pose tyres on z 0, residual +-0.38 cm) | poses.json 32 |
| drop D = c(lower_start) - c_car | **1.585 m** | spec expected 1.7-2.0 (the stand-in run is low) |
| measured contacts (fold_a_ground) | front **f141** (shot 5.78), rear **f143** (shot 6.07), gap 2 video frames = **0.29 shot frames (12 ms)**, front first | alt rear read f157 (shot 8.10) = when the trailing feet clear the axle line |
| support decel the measured front contact needs | **1.75 g** at D 1.585 (1.83 g at D 1.7, 2.02 g at D 2.0) | A20 = 1.5 g; the front contact for 1.5 g is shot <= 4.96 |
| free fall lower_start -> fold_start | 0.2125 s (measured), 0.2338 s (a20) | centroid 2.170 -> 1.948 m (measured) |
| body vz at front contact | -4.45 m/s | free fall 0.454 s |
| lowest sole at fold_start | **86.9 cm** (W_L), **90.3 cm** (W_R) | tucked key legs |
| tyre vz at contact (120 fps) | front -1.37 / -1.37, rear L -0.71, rear R **-2.01** m/s | rule <= 2.0 |

## 4. F1-F9 (variant `measured` = the measured front contact frame; both feet give the same window, as the jet's do)
| rule | W_L (push L) | W_R (push R) |
|---|---|---|
| F1 speed | PASS: min 14.2796 vs v_c 14.2796 (0.00 % below) | PASS: 0.00 % below |
| F2 junction | PASS: k 6 (0.050 s); centroid 0.00004 cm, pose 0.0001 cm | PASS: k 52 (0.433 s); 0.0001 / 0.0003 cm |
| F3 descent | FAIL: support a_z 1.751 g > 1.5 g (5 samples); vz at lower_start -0.019, at car key -0.072 m/s (120 fps; -0.36 at 1/24 s backward diff); toe clears 5 cm within 1 sample; soles 1.3 / -0.5 cm in the last 2 samples (the car pose's own FOOT_L) | FAIL: same numbers |
| F4 wheels | FAIL: order FL, FR, RL, RR; front shot 5.80 (measured 5.78), rear shot 11.6, gap 5.8 vs measured 0.29; tyre vz 1.37/1.37/0.71/**2.01** m/s; tyres stay on z 0 +-1 cm | FAIL: same |
| F5 spin | PASS: twist about the axle over the fold 0.00 / 0.20 / 0.00 / 1.75 deg | PASS |
| F6 swaps | PASS: 0.500 s = 12 shot frames, 4 overlaps of 1/24 s, never empty | PASS |
| F7 end | PASS: centroid vs A_CarPose 0.0003 cm, pose 0.0004 cm; chassis pitch -0.16, roll 0.00 deg | PASS (pose 0.0008 cm) |
| F8 underground | PASS: lowest sole -0.70 cm, lowest tyre -0.38 cm (info: the HOOD box goes **43 cm** below z 0 at shot ~5) | PASS |
| F9 order | PASS: lower_start 0.204 < fold_start 0.417 < ignite 0.917 <= switch_t 0.938 | PASS |

Variant `a20` (front contact moved to shot 4.96 so 1.5 g suffices): F1 F2 F5 F6 F7 F8 F9 PASS; F3 support max 1.500 g (pass
within 4e-6 g) but the same 2 car-pose sole samples; F4 FAIL (gap 6.8, rear R 2.14 m/s). It needs a **51 deg** nose-down body
pitch at contact (2 unsolved samples) and pushes the HOOD box **58 cm** into the ground: not a usable look. Files:
`SourceArt/car/p1_proxy/rules_{measured,a20}.json`, `master_p1_{measured,a20}.json`.

## 5. Decisions
1. Robot key (checker_v22 problem 1): f101 fitted upper body + tucked legs (L back 32/118/-20 deg, R forward -60/150/20), the
   SAME key for W_L and W_R (the chain window cannot be mirrored); W_R's legs scissor into it during the free fall.
2. Descent exactly as 2.10: Hermite push stance (vz -1.0 -> 0 at toe-off, stance 1.10 x run), a_z = -g from lower_start to the
   front contact, uniform support decel to vz 0 at the car key; fold_start and the car key snapped to the clip's 1/24 s grid
   by moving toe-off (< 1/48 s).
3. Between keys: one C1 curve (Catmull-Rom on quaternions + slides about the pivots) through toe-off pose, robot key, mid1-3 and
   car (zero tangent at the car key). Plain piecewise slerp made the landing pitch jump 17-35 deg per frame.
4. Landing: the SHOULDER lever (pivot to hub 0.2 m) cannot absorb the 4.4 m/s body speed, so the front tyres are put on the
   landing ramp (1.5 m/s, 0.06 s) and held on z 0 by pitching the whole body about the centroid (the centroid law is untouched):
   the body rotates on its front tyres; the rear sets down by itself (SHIN hinge only stops penetration).
5. Leg tuck: THIGH hinge, smallest angle, sign kept continuous, >= 8 cm clearance, blending to the car pose's own sole height
   between the mid3 key and the car key; zero at the car key (A_CarPose key 0 exact).
6. Wheels: one disc per wheel group with the car's tyre radius per axle (L/R mean), i.e. spec 2.4 fallback (c), so no radius pops
   at the swaps. HEAD stays in the centroid (tucked inside the chest; no jump at its hide).
7. Primary variant = `measured` (the video's contact frame, which the slerped pose also reaches by itself within 6 cm);
   `a20` built for the comparison only.

## 6. Review media (`SourceArt/car/p1_proxy/review/`)
`p1_strip_W_L_measured.jpg`, `p1_strip_W_R_measured.jpg` (every 1/24 s, side over front, ground line, events),
`p1_W_L_measured.mp4` (3.0 s), `p1_W_R_measured.mp4` (real speed, 960x540, centroid path in red),
`p1_compare_fold_a_measured.jpg` (13 shot frames under fold_a_ground f101 + 6.9167 n). Blends:
`car_master_p1_{measured,a20}.blend` (1 MB each, git-ignored like all SourceArt blends/jpgs).

## 7. Open: what P10 must change
1. **A20**: the measured front contact needs 1.75 g (2.0 g at D 2.0); lead's call: raise A20 to ~2.0 g, or a longer fold (JC),
   or an earlier front contact (on the proxy that costs a 51 deg pitch and a buried hood).
2. **Rear gap**: the video's rear tyre is level 2 video frames (0.29 shot frames) after the front; the fitted mid2->car poses put
   the rear tyres 0.5-1.8 m up at that time, and the SHIN lever (0.64 m) cannot bring them down. The proxy lands them at shot 11.6
   (gap 5.8). Either accept "rear at the car key" (the spec text: rear wheels last) or re-measure the gap (alt read f157 = 2.3).
3. **Chain approach speed**: the slerped front tyre comes in at 10-13 m/s relative (natural contact at shot 5.8 within 6 cm, then
   lifts 0.33 m, lands for good at shot 10.4). The real plan must ease SHOULDER/FWHEEL into the ground contact so the body-pitch
   correction (36 deg here) and the hood dip (43 cm) go away.
4. **mid1/mid2 legs**: the fitted planted leg sits 1.5 m (mid1) / 0.95 m (mid2) below the centroid; the no-support descent needs
   THIGH tucks of 65-78 deg (far over the 22 deg cap). Refit mid1/mid2 leg groups tucked or schedule the legs (sched) for P10.
5. **Car pose**: FOOT_L of the fitted car pose is at -0.5 cm (the robot foot in the tail) and TORSO robot parts 14 cm below the
   tyre plane, so F3's "no sole within 5 cm up to the car key" cannot hold at the key itself; either exempt the car key / hidden
   stage-43 FOOT or move the foot in the car fit.
6. **Car tyres**: the Tripo car's front tyres differ L/R (0.370 vs 0.423 m radius, 5.3 cm); the proxy uses the axle mean.
7. **Run**: replace the stand-in with P2's A_Run (it sets c_run, D and the touchdown vz); F2 re-run at its loop index k.
8. **Timing squeeze**: mid1 at shot 1.73 means the torso pitches 4 -> 75 deg in 72 ms; the plan role's meetings decide.
9. Sidecar: `rear_contact`/`ignite` events are written at the car key here (the measured rear contact is shot 11.6).

---

# p1_fix round (role p1_fix, Sat Nov 28 2026, 14:13-14:55): every blocker / major / medium of `MiamiBlueTransformer/12_game/spec/p1_review.json`

Same ownership as the builder (`Tools/blender/car/p1_fold/`, `SourceArt/car/p1_proxy/`, this file). No Unreal, no paid API,
nothing written in `07_chain/car`. Spec read: SPEC_LAMBO v2.3.1 (2.10 incl. the v2.3.1 leg-part clause). **Verdict: partial.**
The mechanical problems are fixed (pops, seams, rule literalness, sidecar, rebuild files). F3 (A20), F4 (rear gap, one rear tyre
over the last 2 frames) and F8 (visible-stage vertices) still fail; with numbers they are lead decisions, see 4.

## 1. Extra inputs copied (14:16, from `07_chain/car/blockout/chain/`, unchanged since; earlier copies re-checked: all equal)
| file | sha256 |
|---|---|
| fitdata/tris_41.npz | 55df2fe45d0332b51933c5c825a726742b3c4c75bfae1c7138b5dd1883eb300c |
| fitdata/tris_42.npz | 3f2447abdbe85aa9693d126868c8cf70fdc6d0be09863630312d74f659f04c1c |
| fitdata/tris_34.npz | 0c7e0ea6acdf64e532a2e263e00f56edfcd74d716dad7d1da53fa4ab010632d4 |
| fitdata/tris_32.npz | d9dfe154da89cb2857feb3bc1d40942a5894df9b5c7a77a721b59c506d805ddb |
| labels_41.json | d46d0ee684c5d80d9089034fc61f831c201965cb1db27ea36aa7f316d43610ad |
| labels_42.json | bad928414dedd21157ecb051fd010e3c68567aeadcac15acbb85599f2d2f93f5 |
| labels_34.json | 66cf22bf2c8cd1f4a997e29543e9da6ae1d4b1ef6df9faefe7096403668f011b |
| labels_32.json | 57e65e779a52a06ac5ef6c4d9296055ecec0d0fbd55a4d785f80722eb8adca5d |
Derived: `chain_copy/derived/stage_hulls.npz` (`stage_geom.py`: per stage and group, the vertices extreme along 2000 directions,
< 2 mm error at 1 m; sha256 3a66ea70ecb5e9730deb5bfc8d6dd0ea8cc6f89262b0cffdb9e95b8f4b3be6d2). Committed with `git add -f`:
`tris_43.npz`, `ref_masks.npz` (review minor: fresh-clone rebuild) and `stage_hulls.npz`. tris_41/42/34/32 stay ignored
(1.9 MB; source and sha256 above; only `stage_geom.py` reads them).

## 2. What changed, per review problem
| review problem | fix | result (variant measured, both feet) |
|---|---|---|
| BLOCKER pose pops 68-116 deg in one key | (a) run IK: pole-vector knee (`fwd` made perpendicular to hip->ankle; the old `cross(du, lat)` went to 0 when the swing ankle came up beside the hip and flipped the knee), swing lift 0.85 -> 0.6 m; (b) the window pose is a rotation-vector C1 curve per group (`RotCurve`, branch kept continuous) instead of Catmull-Rom on un-normalised quaternions; (c) no per-sample envelopes / final sweep: every correction is a planned channel solved per key with the root nearest the previous key and at most 8 deg per key; (d) new rule C | the 68/69/81/86/98/105/114/115 deg jumps are gone; 0 spikes (step > 15 deg and > 2.5x its neighbours); key 0 -> 1: 11.3 deg (= A_Run's own k -> k+1, 11.3) |
| BLOCKER F3 1.75 g > A20 | support deceleration eases (cosine) to 0 over the last 1.25 shot frames: vz at the car key -0.087 m/s on the 1/24 s grid (was -0.358), -0.0008 at 120 fps | peak **1.99 g** (uniform equivalent 1.79 g at this lower_start); a20 variant (contact frame that needs 1.5 g with the ease) = front contact shot 4.2, needs 68 deg body pitch: unusable. Lead's call (4.1) |
| BLOCKER F4 | front tyres under a speed envelope (20 m/s, then <= 1.84 m/s over the last 2.5 shot frames before the planned contact), held on z 0 after (whole-body pitch `phi`); rear tyres: floor before the front contact, the same envelope toward their own contact, then held (THIGH hinge); per-tyre first touch + lift-off detection | front 1/24 s vz -1.08 m/s, worst over the last 2 shot frames -1.67 (was 18.4 m/s over the last shot frame); no lift-offs (was: front lifted 0.33 m and landed again). Rear L/R land at shot 10.4 / 11.0 (vz -1.34 / -1.49; worst 2-frame -2.00 / **-9.67** on RR). Gap 5.4 vs 0.29: FAIL (4.2) |
| MAJOR parts underground (HOOD -43, TORSO -17) | the whole-body pitch is now one smooth channel (max 31 deg) instead of 38-40 deg swings per shot frame; F8 checks every vertex of the VISIBLE stage(s) (stage meshes through their group bones, both stages in a swap overlap) | robot-vertex reading: HOOD -10.3 cm (was -43.2), TORSO -14.1 only at shot 11.6 (the car pose's own robot torso). Visible-stage reading (new, stricter): mid2 HOOD -28.5, SHOULDER -20.8, FWHEEL_R -9.5, THIGH_R -12.1 (shot 5.6-6.4); mid3 UPPERARM_L **-148.6** at shot 11.2 (4.3), HAND_R -20.6; car-key THIGH_L -11.9, FOREARM_R -5.6. FAIL |
| MAJOR look (tuck jump, feet over the body, nose-first, rides on the front) | robot key: trailing L leg = f101's with the smallest lift (+4/+16/+20 deg), R leg in sprint recovery (knee up, foot under the hip); lowest sole at fold_start **15.7 cm** (was 86.9 / 90.3); the trailing thigh keeps its world angle while the torso dives (no scorpion legs), a planned knee fold (150 deg, sin^2) when it passes; TORSO pitch 4 -> 56 -> 86 -> 118 -> 123 -> 115 -> 110 -> 103 -> 97 -> 93 -> 91 -> 90 deg per shot frame (no 100 -> 138 -> 98 swing). The dive is NOT moved before fold_start: the 2.1 robot key is f101's fitted torso (4 deg), and the reference itself is upright at f101 (4.1). | `review/p1_strip_W_L_measured.jpg`, `p1_W_L/W_R_measured.mp4`, `p1_compare_fold_a_measured.jpg`. Still a nose-down landing on the front tyres (31 deg) with the rear down at shot 10.4-11: under choice (a) this is geometric, 4.1 |
| MEDIUM rule literalness | `clip_rules_car.py` rewritten: support per 1/24 s sample, straddling stencils reported as such (5 per foot: 0.04/0.17/0.21/0.625/0.667 s, all within [-g, A20]); ballistic test over the whole clip; vz on the 1/24 s grid (120 fps beside it); soles AND (v2.3.1) THIGH/SHIN/FOOT >= 5 cm on the visible stage until the rear contact; F4 first touch + lift-off fail, order = all front before all rear, gap tolerance = max(1 video frame 0.145, 1 key 0.2 shot frames), F4b = worst tyre vz over the last 2 shot frames; F5 zero spin <= 0.01 deg (the chain's residual wheel twist, up to 1.27 deg, is stripped from every key: F5 now 0.00004 deg; poses.json 32 loses 0.12 deg on FWHEEL_R and 0.47 deg on RWHEEL_R about their own axles); F2 centroid < 0.00005 m; F7 against an A_CarPose key 0 built from poses.json '32' (0.0001 cm / 0.0003 cm); C = new continuity rule | rules re-run on the Blender read-back samples |
| MINOR master seams | the window starts at master time = run start + n cycles + k/120 (W_L 1.5833 s = frame 190 = the RUN segment's length) | RUN -> W_L and RUN_R -> W_R steps 9.7-12.3 deg, TORSO 0.108-0.120 m per key (= the run) |
| MINOR sidecar events | `front_contact`, `rear_contact`, `ignite` (= all four down) and a new `wheel_contact` {tyre: t} come from the measured first-touch keys | front 0.650, RL 0.850, RR 0.875 = rear_contact = ignite <= switch_t 0.9375 (F9 PASS) |
| MINOR fresh-clone rebuild | force-added `tris_43.npz`, `ref_masks.npz`, `stage_hulls.npz` | |
| MINOR D below 1.7-2.0 | not changed (the stand-in run is P2's to replace) | needs: 4.1 table |
| (also) shared window | W_R reuses W_L's window from fold_start (spec 2.10: one chain window, not mirrored); each foot has its own lead-in curve, C1 at both ends | W_L vs W_R window: identical poses (max matrix difference 0.0) |

## 3. Rules now (`SourceArt/car/p1_proxy/rules_measured.json`, `logs/fix_rules_measured.txt`; W_L = W_R after fold_start)
| rule | W_L | W_R |
|---|---|---|
| F1 | PASS 0.00002 % below v_c | PASS |
| F2 | PASS k 6: centroid 0.00009 cm, pose 0.00015 cm | PASS k 52 |
| F3 | FAIL: support 1.99 g > 1.5 g (5 samples 0.708-0.875 s); vz key -0.087 (1/24 s), lower_start -0.070 (1/24 s); visible soles < 5 cm at shots 9-12 (car-stage FOOT parts 4.8 -> -0.5 cm); leg parts < 5 cm before the rear contact: 8 samples (mid2/mid3 THIGH parts, worst THIGH_R -8.0 cm at shot 6.0) | same |
| F4 | FAIL: gap 5.4 vs 0.29; order OK; 1/24 s tyre vz -1.08/-1.08/-1.34/-1.49 PASS; F4b RR -9.67 m/s | same |
| F5 F6 F7 F9 | PASS | PASS |
| F8 | FAIL (visible-stage vertices, see 2); tyres -0.38 cm | same |
| C | FAIL: 0 spikes; 30 keys > 15 deg: FOOT_L 17-25 deg/key in the 0.22 s free fall (push leg folding to clear 5 cm), HAND_L 16-20 and UPPERARM_L 16-19 deg/key from the fitted keys themselves (43 -> 41 HAND_L averages 14.4 deg/key); hull-vertex step 0.72 m/key vs v_c/120 + 0.10 = 0.22 m | 31 keys, 26.8 max |

Variant a20 (`rules_a20.json`): F3 support 1.50 g, but front contact at shot 4.2 needs phi 68 deg (7 solver misses), visible HOOD
-27 cm, F4 gap 6.6: not a usable look, kept only for the comparison.

## 4. For the lead (decisions this round cannot take)
1. **A20**: the measured front contact (shot 5.78) with D 1.585 m needs 1.79 g uniform / 1.99 g with the vz-0 ease (2.10 says "P1
   reports the needed value and the lead decides"); P2's A_Run (D 1.7-2.0) needs more. Also pick the vz sampling for 2.10's
   "vz 0 +-0.1 at the car key" (1/24 s backward difference or 120 fps): the ease costs +0.2 g.
2. **Choice (a) cannot land level at the measured contact.** At the front contact the free-fall centroid is 1.16 m up; mid2/mid3
   put the front tyres 0.6-0.66 m below the centroid and the front wheels sit on a 0.2 m SHOULDER lever, so the body must pitch
   nose-down (here 31 deg) to touch, and the rear tyres only reach the ground near the car key (10.4/11.0, gap 5.4 vs the video's
   0.29). The reference reaches f141-f143 flat because its legs carry the body until f140. Options: alternative (b) (leg support,
   to JC), or accept in 2.10 "rear tyres last, at the car key" plus a nose-down front landing, or a later front contact (more g).
3. **Chain-level F8 (P1b)**: mid3's UPPERARM_L parts (labels_34, 71 hull vertices over 2.85 m) follow the arm bone into the car
   pose and go 1.49 m below the ground at shot 11.2 while mid3 is still shown (34>32 meets at the car key). The labels or the
   34>32 meeting frame need a look before P10; mid2's HOOD/SHOULDER parts reach -21..-29 cm under the nose-down pitch.
4. **Rule C threshold**: the fitted keys alone move HAND_L/UPPERARM_L at 14-20 deg per 120 fps key; either a per-group allowance
   (e.g. 1.5x the fitted-key average rate) or re-timed keys. The 0.22 s free fall forces the push leg to fold at up to 25 deg/key.
5. F3 at the car key: the car stage's own FOOT-labelled parts sit at -0.5..+4.8 cm (shots 9-12); exempt the car pose or move them.

## 5. Reproduce (each under memgate, `-b --factory-startup`)
`Tools/blender/car/p1_fold/logs/run_fix.sh` (both masters + both rule tables, ~80 s), `logs/run_fix_render.sh` (review renders
+ compose, ~60 s). `python3 stage_geom.py` rebuilds `chain_copy/derived/stage_hulls.npz` from the tris/labels copies.
Commit: 8f3fad4 (p1_fix code, rules, media, this section).
