# Car chain setup: notes (role: setup), Sat Nov 28 2026

Foundation of the robot <-> car chain in `07_chain/car/`. The configurable tools in `07_chain/tools/` were used unchanged.
Three of them have car copies or car-only helpers in `scripts/`. Nothing was written outside `07_chain/car/`. One exception:
a `tools/__pycache__/` that Blender's Python created on its own when it imported `char_config` was deleted again. All later
runs set `PYTHONDONTWRITEBYTECODE=1`.

To re-run everything: `scripts/run_setup.sh` (zsh; Blender always `-b --factory-startup` under memgate).
```
export TCA_CONFIG=07_chain/car/configs/car.json TCA_PROJECT=07_chain/car PYTHONDONTWRITEBYTECODE=1
```

## 1. Config `configs/car.json` (from `tools/configs/jet.json`)
- **Stages.** Slot ids are kept as the spec section 2.1 says: 43 robot, 41 mid1, 42 mid2, 34 mid3, 32 car. `stages.source_id`
  maps each slot to the MBT id. Prefixes are `CR C1 C2 C3 CV`. Collections are `CarRobot_Seg CarMid1_Seg CarMid2_Seg
  CarMid3_Seg Car_Seg`, plus `Originals` (ORIG_<s>, hidden). The silhouette collection template is `Stage #{s}` (only in
  `blockout/stages_raw.blend`).
- **22 groups, ordered parent before child.** `TORSO` is the root. `HEAD`, `HOOD`, `ROOF`, `SHOULDER_L/R`, `UPPERARM_L/R`
  and `THIGH_L/R` hang on TORSO. `FWHEEL` hangs on SHOULDER, `FOREARM` on UPPERARM, `HAND` on FOREARM, `SHIN` on THIGH, and
  `RWHEEL` and `FOOT` on SHIN.
  - **Adaptation: UPPERARM's parent is TORSO, not SHOULDER.** On this robot the shoulder pod (with the wheel) sits on top
    of and outside the arm. In the reference the pod rotates forward and down to the front axle while the arm folds BACK
    to the doors. The pod therefore does not carry the arm, and with SHOULDER as parent the arm would have to undo the
    pod's big swing. The spec section 2.3 allows this choice.
- **Fit spec.** As in spec section 2.5: `HOOD ps`, `ROOF ps`, `SHOULDER rs`, `FWHEEL r` and `RWHEEL r`; CANOPY and WING
  are gone. HEAD is hidden from 41 on.
  - Multistarts: torso pitch 0/30/60/90 (spec), legs, arms and shoulders.
  - The `init_first_deg`, `refit` (head_tuck on; hand_rule and part_match OFF until the fit role checks mid1's first
    labels), `sched`, `meet` (car `rigid`, wheels excluded from hinge folds) and `build` values are starting points for
    the fit and plan roles (see `_todo`). Afterburners and the nose bend are off.
- **Reference.** 854x480, 24 fps, 193 frames. Background is measured as RGB (204, 193, 190) (median of the frame border),
  thresh 18. `split_mode: per_frame_gap`; `split: 427` is nominal only. `lab_t0_ref_frame: 102` (4.25 s).
  `frames_glob: video/fold_frames/r_*.png` (the extracted frames, 47 MB, kept for the later sheets).
- **Timing, from the fit (section 5).** Lab frame L = 13 + (t - 4.25 s) x 24.
  - TK: 43 = 13, 41 = 23, 42 = 43, 34 = 59, 32 = 94.
  - MEET_LAB: 18, 33, 51, and 94 for the last swap, on the car's own key.
  - Lab-to-shot factor (94 - 13) / 12 = 6.75. These are PLACEHOLDERS for the plan role.
- **`car` block.** L32, H, S, AIRZ_CM, s, f, stage times, scales and IoUs, written by `scripts/config_from_fit.py`.
- **Checks.** `char_config` loads it (22 groups, 4 pairs). `fit_rig.py` builds `pose()` and `Problem(s).residuals()` for
  all four stages with it (57 parameters, finite costs 0.0095-0.016 at the init pose). The fit itself was NOT run.

## 2. Import: `TransformerChain_car.blend`
- **Raw import** (`scripts/import_raw.py` -> `blockout/stages_raw.blend`). For each stage, `06_parts/<id>/parts.glb` goes
  into its `_Seg` collection, and `05_textures/final/<id>.glb` is joined into `ORIG_<s>` (geometry only, materials
  stripped). Each part is renamed `<prefix>_<tripo index>`.
- **Rotation, recorded.** Tripo built every stage facing +X; in raw Blender coordinates the robot is 1.0 tall along Z,
  0.52 wide along Y and 0.30 deep along X. Every stage is turned **-90 deg about Z**, baked into the mesh data. That puts
  robot +X forward onto -Y, so the robot and the car both face -Y, robot left = +X, and the side camera at +X sees them
  facing left, as in the video. Checked on the front, side and back label renders (face and headlamps toward -Y), and
  on the car's side silhouette overlay (nose to the left, side IoU 0.93).
- **Part matrices.** Part origins sit at their bounds centre, and the part matrices are pure translations.
- **ORIG vs parts.** ORIG and the parts share a frame: max bbox difference 0 to 1e-7 per stage. This is the README 6.1
  trap, checked and clean.
- **Chain frame** (`scripts/chain_frame.py`). The robot stage as imported is 1.0 tall and centred on its bbox (feet at
  z -0.5), the same convention as the jet's frame. Every other stage gets `chain = (k_s/k_r) p + offsets` from the
  silhouette fit. The scale is baked into the mesh, and `chain_mw`, `rest_mw` and `stage` are stored on every part.
  Report: `blockout/chain/import_report.json`.

| stage | parts | fit frame | t (s) | chain scale | chain size x/y/z |
|---|---|---|---|---|---|
| 43 robot | 68 | 8 | 0.292 | 1.0 | 0.522 / 0.301 / 1.000 |
| 41 mid1 | 72 | 113 | 4.667 | 0.899 | 0.639 / 0.899 / 0.774 |
| 42 mid2 | 103 | 133 | 5.500 | 1.045 | 0.608 / 1.045 / 0.616 |
| 34 mid3 | 126 | 149 | 6.167 | 1.049 | 0.840 / 1.049 / 0.382 |
| 32 car | 123 | 184 | 7.625 | 0.981 | 0.481 / 0.981 / 0.259 |

## 3. Robot grouping (`scripts/group_robot.py`, sheet `screenshots/robot_groups_v2.png`)
- **Assignment.** An explicit table, read from the part table (centroid, bbox, PCA disc test) and checked on the
  front/side/back colour sheet. The config's `grouping.rules` are now plain `names` lists.
  `blockout/robot_part_membership.json` = {group: parts}.
- **Group sizes:** TORSO 18, HEAD 2, HOOD 6 (chest shell halves, headlamp sliver, lower-chest band, centre strip),
  ROOF 2 (the two back plates), SHOULDER 2+2, FWHEEL 1+1, UPPERARM 1+1, FOREARM 2+2 (including the blue plate),
  HAND 5 (L) and 3 (R), THIGH 3+3, SHIN 4+4, RWHEEL 1+1, FOOT 2+2.
- **The four wheel discs are their own parts** (CR_002 = FWHEEL_L, CR_025 = FWHEEL_R, CR_001 = RWHEEL_L,
  CR_000 = RWHEEL_R):

  | wheel | hub (chain units) | radius | width | axle |
  |---|---|---|---|---|
  | FWHEEL_L | (0.209, 0.017, 0.301) | 0.069 | 0.046 | (0.87, -0.47, 0.13) |
  | RWHEEL_L | (0.169, 0.033, -0.265) | 0.071 | 0.066 | (0.99, 0.16, 0.07) |

  The shoulder wheels are toed about 28 deg in the robot pose.
- **Small limbs (the jet's most common fault).** Every hand part sits at hand height at |x| 0.17-0.24, and none is on a
  leg. All 68 parts are assigned once (the script asserts no duplicates or misses).
- **Pivots (config `pivots`, chain units, x = +L).**
  - Joints are the contact centre with the parent, L/R symmetrised. The asymmetry before symmetrising was <= 0.016,
    except FOOT at 0.038.
  - SHOULDER and UPPERARM are measured against the whole body (TORSO + HOOD + ROOF), because they do not touch the torso
    core.
  - Wheels pivot at the tyre-ring hub. TORSO = the midpoint of the hips. HOOD = the top-back edge of the chest shell (as
    the jet's CANOPY). ROOF = the top of the back plates.

  | pivot | position | pivot | position |
  |---|---|---|---|
  | TORSO | (0, -0.048, 0.022) | THIGH | (0.072, -0.048, 0.022) |
  | HEAD | (0, 0.030, 0.384) | SHIN | (0.101, 0.005, -0.141) |
  | HOOD | (0, 0.043, 0.373) | FOOT | (0.139, 0.035, -0.360) |
  | ROOF | (0, 0.065, 0.405) | RWHEEL | (0.169, 0.032, -0.268) |
  | SHOULDER | (0.133, 0.012, 0.345) | FWHEEL | (0.207, 0.015, 0.304) |
  | UPPERARM | (0.138, 0.021, 0.299) | FOREARM | (0.208, 0.033, 0.169) |
  | HAND | (0.222, -0.016, 0.029) | | |

  Full data: `blockout/chain/robot_grouping.json`.

## 4. Fit data (`tools/export_tris.py`, `export_fitdata.py`, `export_nohead_sdf.py`, unchanged)
- **Files.** `blockout/chain/fitdata/`: `rig.json` (22 groups, pivots, parents), `robot_groups.npz`,
  `stage_{43,41,42,34,32}.npz`, `tris_*.npz` and `sdf_43_nohead.npz` (box x +-0.22, y +-0.2, z -0.05..0.5).
- **SDF checks.**
  - Surface samples read |sdf| p50 0.002 and p95 0.005 on every stage.
  - Inside fractions are 43: 0.057, 41: 0.041, 42: 0.077, 34: 0.073 and 32: 0.135.
  - Probes: the chest is inside (-0.031); the car's front and rear are inside (-0.05/-0.06); the car's cabin centre is
    outside (+0.014), because the car has a hollow cockpit.

## 5. Reference masks and the silhouette fit
- **Masks** (`scripts/make_ref_masks_car.py`).
  - The split runs per frame at the centre of the widest empty-column run. It ranges from 355 to 442, median 403; the
    narrowest gap is 16 px at frame 138.
  - The masks are stored FULL WIDTH in absolute px. The car's side view crosses x 427 from about frame 113 on (frame
    193: side bbox x 438-822).
  - Checked on an overlay of frames 113/121/133/137/149/161: no bleed between the panels.
- **Silhouettes.** `tools/stage_silhouettes.py` (unchanged), run on `stages_raw.blend` with the `_Seg` collections
  hidden.
- **Fit** (`scripts/silhouette_fit_car.py`, a copy of the tool). Changes in the copy: absolute side px, work at 1/2
  resolution (`SIL_D=2`) for the 480p drafts, per-frame coarse scores stored, and a 3-column sheet.
  Sheet: `screenshots/46_stage_vs_reference.png`.

| stage | fit time | picked time | IoU front | IoU side |
|---|---|---|---|---|
| robot | 0.292 s (f8, standing) | 4.25 s | 0.912 | 0.908 |
| mid1 | 4.667 s (f113) | 4.667 s (f112) | 0.835 | 0.868 |
| mid2 | 5.500 s (f133) | 5.5 s (f132) | 0.852 | 0.880 |
| mid3 | 6.167 s (f149) | 6.167 s (f148) | 0.886 | 0.860 |
| car | 7.625 s (f184) | 7.5 s | 0.925 | 0.928 |

The picked frames are 0-based; the fit frames are 1-based, so each mid lands exactly on its picked frame. IoU spans
0.835-0.928, against 0.79-0.93 for the jet at 1080p.

### 5.1 Times
They increase robot < mid1 < mid2 < mid3 < car.
- **Robot: finding.** The robot stage is JC's STANDING sheet, so its best match is the standing intro (0.29 s), not the
  stride. Inside the 3.75-4.75 s stride window its best coarse score is f99 (4.083 s), only about 0.5 IoU per view
  (the robot mid-sprint is not the standing mesh).
  - The config therefore keys the robot at the stages.json stride time of 4.25 s, as a PLACEHOLDER.
  - Spec 2.1 asks for the robot key on a push-off frame. That pose must come from the run cycle (or a fitted run pose),
    not from the standing stage. This is a decision for the plan role.
- **Car:** 7.625 s, 3 frames after the 7.5 s estimate. The coarse best is f186.

### 5.2 Height
- `L32` = the car stage's length in chain units = **0.9814** (k_car / k_robot = 394.7 / 402.2). A direct pixel check
  agrees: car side length 385 px at frame 185 against robot height 392.5 px at frame 1, ratio 0.981.
- **H = S = 4.80 / 0.9814 = 4.891 m**, inside 4.0-5.5 (the spec expects 4.5-5.0).
- Derived: AIRZ_CM 244.6, s = H/8 = 0.611, f = 0.782.
- Car size in metres at this S: width 2.35 m and height 1.27 m (a real Aventador is about 2.03 to 2.26 m wide and 1.14 m
  tall). Tripo's car is about 15 % wide; this is only a note for the look.

## 6. Notes for the next roles
- **The car floats in the chain frame.** The video keeps the subject centred vertically (the treadmill), so the car's
  wheels sit at chain z -0.136 while the robot's feet are at -0.5. The ground and roll-on height are the game master's
  job (spec 2.10). The chain frame is only the video's frame.
- **The robot key needs a stride pose** (5.1). TK and MEET_LAB are placeholders.
- **The fit_delta trap.** The tipfit verifier warns that the stage-to-stage `fit_delta` can fall into a wrong minimum.
  For the car, watch SHOULDER and FWHEEL. The shoulder multistart (pitch 0/45/90, yaw +-20) is a first guess.
- **A plain PCA disc test is noisy on the in-between and car stages.** The car shows 13 disc-like parts, including rims,
  tyres and brake parts. The wheel role needs spec 2.4's clustering (`find_wheels.py`), not a single-part test.
- **IoU gates.** The gates were set at 1080p. The spec wants the jet's reference refit at 480p to calibrate them first;
  that was not done here.
- **Files.** `blockout/stages_raw.blend` (36 MB) is kept so `chain_frame.py` can be re-run. `video/fold_frames` (47 MB)
  is kept for `frames_glob`. The car folder totals 141 MB.
