# lambo_proxy_car (file owner B4 for the proxy) · status

Role: the C7 proxy car of SPEC_LAMBO 3.10 (with 2.4, 2.7, 2.8, 2.11, 2.12, 3.1), so phase 2's Drive mode and the wheel
post-pass can run before the Tripo art. Branch `lambo`. Sat Nov 28 2026 13:21-13:40, fix round 13:47-14:10, fix round 2
14:27- (`lambo_proxy_car_fix2.md`). **DONE (all checks pass).** The rows below are CURRENT (fix round 2); the "Numbers" /
"How to resume" sections further down are the first round's and are kept for history.

## What exists (current, after fix round 2)
| Item | Where |
|---|---|
| Tools (copy of the proven `07_chain/export_tools`: 7 files byte-identical (char_config, compare_fbx, rj_skeleton, rules_check, selftest_skeleton, verify_clips, wheel_fit); `export_character.py` differs (socket kind `wheels_v2`, CarGun rotation from the hold, steer sign) and `export_clips.py` differs (faces.npz always rewritten)) | `Tools/blender/car/proxy_car/` |
| Config (scale 4.891, body rest 244.55 cm = 50 x H, one stage "32", feet = rear wheel groups, no nose, verify height 126.628 cm = E5 car hold; verify.robot_height_cm = the BIND mesh height 492.348777) | `Tools/blender/car/proxy_car/configs/proxy_car.json` |
| Geometry numbers (`car_wheels.json` x H, mirrored, radius = hub z - ground; HOLD_ROT_DEG, PIVOT_OFF, REST_OFF, PART_REL), master builder, P5 check, runner | `proxy_geom.py`, `build_proxy_master.py`, `check_wheels_p5.py`, `run_all.sh` |
| Master .blend + pivots (rig_proxy.json = REST pivots, steer rows) + build report + swatches | `SourceArt/car/proxy/src/` |
| Character FBX (18 bones, `SK_ProxyCar32`, 296 verts, slots MS_ProxyCar_0 paint / _1 tyre / _2 spoke mark) | `SourceArt/car/proxy/RJ_Character.fbx`, `materials.json`, `textures/` |
| Clips + sidecars (jet schema; 4 clips, all loop-free holds / check clips, foot_flat empty) | `SourceArt/car/proxy/clips/A_CarPose.*`, `A_WheelSpinTest.*`, `A_WheelSteerTest.*`, `A_CarPoseOffsetY.*` |
| Wheels (proof schema + `stage_hubs` with the part bones + `k_spokes` + `steer_sign`) and sockets | `SourceArt/car/proxy/wheels_proxy.json`, `proxy_sockets.json` |
| Checks | `SourceArt/car/proxy/verify/` (`verify.json`, `p5_wheels.json`, `ue/clipcheck_ue_car.json`, `ue/import_character_car.json`) |
| UE copies (never the jet's scripts) | `Tools/ue/content/import_character_car.py`, `clipcheck_prep_car.py`, `clipcheck_ue_car.py`, `make_config_car.py` (refuses to run without `RJ_MAKE_CONFIG_CAR=1`: phase 2 owns the data assets) |
| UE assets | `/Game/RobotJet/Car/Proxy/{SKEL_ProxyCar, SK_ProxyCar32, Anims/A_CarPose, A_WheelSpinTest, A_WheelSteerTest, A_CarPoseOffsetY, Materials/MI_ProxyCar_0..2 (parent = the jet's M_RobotMaster, read only), Textures/}` |

Bones (18): `root`, `body`, `TORSO`, `HOOD` (sockets `CarGun_L/_R`: +X = car forward, +Z = up IN A_CarPose, rotation computed
from the HOOD pose at the hold), `FWHEEL_L/R`, `RWHEEL_L/R` (group bones: REST pivots != hold; at the hold each group is
turned 75-131 deg and sits 27.8-29.1 cm off its hub; debug sockets `WheelHub_<group>`), one part bone per wheel
`PX_FWHEEL_L` ... `PX_RWHEEL_R` (head = the part's area centroid, 2.96-3.34 cm off the hub; own frame: turned 18 / 22 / 16 /
25 deg relative to its group about an axis perpendicular to the axle, so part_axle != axle_bone), `PX_CHASSIS`, `PX_CABIN`,
`PX_DECK`, `PX_HOOD`, `ik_foot_l/r` (non-deforming; at the hold 2.33 / 9.03 cm above the ground on the rotated rear-wheel
groups: phase 2 must NOT read them).
Car: 4.80 m long, 1.27 m tall, wheelbase 272.2 cm, track 173.9 / 173.3 cm, tyre radius 37.13 (front) / 38.04 cm (rear),
width 33.7 / 44.4 cm, 32 segments + painted mark + cap slot; c_car = 55.66 cm (A_CarPose centroid (0, 0, 55.66), UE space).
Steer sign (UE): Q(steer_axis_bone, +a) turns the front of the wheel toward the car's RIGHT (component -X); left = negative.

## Numbers (first round, 13:40; superseded, see the fix-round sections)
- Blender FBX round trip (verify_clips, fresh factory Blender 5.2.2): worst vertex 0.0001 cm, frames_ok, vis match, 18 bones.
- P5 Blender half (`p5_wheels.json`, 121 samples): wobble master 0.000084 cm, after FBX 0.000143 cm (limit 0.5); spin angle
  error 0.00006 deg (360.0 at the end); A_CarPose contact z 0.0 cm on all four; negative control (2 deg, 1 cm) 3.03 cm = caught.
- UE (`clipcheck_ue_car.json`, RAW / COMPRESSED): part bones 0.0 cm (limit 0.1); centroid vs sidecar 0.0023 cm; wheel
  vertices on their circles through all 121 keys 0.00009 cm (limit 0.5); vs the Blender vertices 0.00004 cm RAW / 0.096 cm
  COMPRESSED; spin angle vs `spin_sign_ue x 360 x t` 0.00007 deg RAW / 0.22 deg COMPRESSED (UE sign proven); hubs (part
  bone and WheelHub socket vs `hub_cm`) 0.00005 cm (limit 0.1); CarGun sockets vs export 0.00007 cm; skeleton 18 bones.
- Jet guard: `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` identical before and after.
  No Source/, Config/, Tools/test/ or jet script touched, so the 58-scenario suite was not rerun by this role.

## Open (for phase 2)
- `k_spokes` = 1 (one painted mark; the runtime cap 0.35 x 360 / 1 deg/frame). With k = 40 the cap (3.15 deg/frame) would clip
  the spin above ~1.2 m/s and the engineering-20 log check (`vL t / r` within 0.5 deg) could not pass on the proxy.
- A_CarPose `foot_flat` L/R = whole clip (the exporter marks the rear tyres as planted "feet"); phase 2 decides whether the
  car's clip data should drop it (the jet's A_JetPose has none).
- `body_rest_z_cm` 244.55 (50 x 4.891); `07_chain/car/configs/car.json` rounds AIRZ_CM to 244.6: use one value in DA_Car.
- No data assets were made (DA_A_*, DA_GameConfig_Car, DA_Car = phase 2). Spin COMPRESSED error 0.22 deg comes from UE's
  default compression on the test clip only.

## How to resume / rerun
Not in git (the repo's .gitignore drops `SourceArt/**/*.fbx`, `*.blend`, `_data/`): `RJ_Character.fbx`, the two clip FBX,
`src/ProxyCar_master.blend`, `verify/_data/*.npz`. Step 1 rebuilds all of them deterministically before any re-import.
1. `zsh Tools/blender/car/proxy_car/run_all.sh` (build selftest character clips verify p5; ~10 s; logs `SourceArt/car/proxy/_run/`).
2. `/opt/homebrew/bin/python3 Tools/ue/content/clipcheck_prep_car.py`
3. `Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_character_car.py <tag>`, then `clipcheck_ue_car.py`;
   reports in `Tools/ue/content/_out/*_car.json` (copy to `SourceArt/car/proxy/verify/ue/`).

## Fix round (lambo_proxy_car_fix, Sat Nov 28 13:47-14:10) - proxy_car_review.json
Every medium problem and every minor one this role owns is fixed; Blender round trip, P5 and the UE clipcheck rerun: PASS.
Some lines above are now out of date: rest != hold (below), 4 clips, A_CarPose loop false, foot_flat empty, c_car 55.66 cm.
- (medium 1) `stage_hubs.<stage>.parts.<part>` keys are `part_hub_cm` / `part_axle` (SPEC_LAMBO 2.7 / 3.1); `stage_hubs` is
  written only per wheel (the top-level copy is gone, nit 10).
- (medium 2) runtime fields are no longer trivial, like the real rig: rig_proxy.json `pivots` are the REST pivots (hold +
  `proxy_geom.REST_OFF`, identity rotation = the bind pose); at the hold every group is rotated (`HOLD_ROT_DEG`: TORSO 90 deg
  pitch + 8 deg yaw, HOOD, each wheel a different 3-axis turn) and the wheel group pivots sit 22-29 cm off the hubs
  (`PIVOT_OFF`); part meshes carry R_group^-1 so the car hold is the same car. Each wheel disc has a cap slot
  (`SLOT_SEGS` 12-19, see-through) so the part bone head (area centroid) is 3.34 / 2.96 cm off the hub, in the wheel plane.
  Now: |hub_bone_cm| 27.8-29.1 cm, axle_bone e.g. (0.166, 0.936, 0.311), steer_axis_bone e.g. (0.766, -0.321, 0.557),
  part_hub_cm e.g. (2.56, -1.07, 1.86), part_axle non-axial. New check clip `A_CarPoseOffsetY` (A_CarPose hold, root 60 cm
  behind the centroid): sidecar centroid (0, +60, 55.66) UE.
- (minor 3) `k_spokes` 1 stays, marked `k_spokes_scope: "proxy only, never copied to DA_Car"`; the capped-vs-uncapped log
  wording is the spec editor's (open below).
- (minor 4) new check clip `A_WheelSteerTest` (film 30-78, 241 keys): front group bones +-28 deg about the vertical through
  the hub (keyed every 0.2 film frame, so no key interpolation enters the check); rows in rig_proxy.json `steer_test`.
- (minor 5) make_config_car.py: `mesh_robot43` (the leader, runs the anim instance) AND `mesh_jet32` = SK_ProxyCar32; at stage
  '32' only the follower is visible (mask bit 16), as in the jet's own jet form. Still not run (phase 2).
- (minor 6, nit 10) all 4 proxy clips: foot_flat {L: [], R: []} (`no_foot_flat`), A_CarPose loop false like A_JetPose.
  Note: ik_foot_l/r now rest under the rear wheels' REST pose, so at the hold they ride on the rotated wheel groups
  (2-9 cm above the ground), not at the tyre contact; no car code should read them (Drive / Fold / Unfold, phase 2).
- (minor 7) jet clipcheck_ue.py run once (lock held, 14:03 and 14:05): against the committed `_out/clipcheck_ref.json` (made
  11-27 00:22) A_FoldLevel_L / A_LandRoll show 12.05 cm on 3 parts because that REFERENCE is older than the jet clips'
  11-27 00:54 re-export (old ref vs current npz: 12.047 cm on R_165). Against a fresh reference (clipcheck_prep.py written to
  scratch, swapped in for the run, then both tracked `_out` files restored byte for byte): A_Run 0.008, A_FoldLevel_L 0.016,
  A_UnfoldFall 0.017, A_LandRoll 0.029 cm, centroids 2.544 / 1.558 / 1.616 / 6.171 = the last jet run. JET FINDING (not
  this role's file): the committed jet `clipcheck_ref.json` / `clipcheck_ue.json` are stale; the jet owner reruns
  clipcheck_prep.py + clipcheck_ue.py and commits them.
- (nit 9) `Tools/ue/content/_out/*_car.json` deleted after copying to `SourceArt/car/proxy/verify/ue/`; `_run/.gitignore`
  ignores the step logs.
- Tool fixes found on the way: export_clips wrote `verify/_data/faces.npz` only if missing (stale after a topology change,
  which made the first UE part check read 3.3 cm); now always. `verify.robot_height_cm` = the BIND mesh height 492.348777 cm
  (the FBX unit factor only; the car hold height stays 126.628 cm). import_character_car.py has a `fresh` step (deletes this
  copy's skeleton, mesh and clips under /Game/RobotJet/Car/Proxy before a bind-pose change); run once, then `clips` again.

### Numbers (fix round)
- Blender: verify_clips worst vertex 0.0001 cm on all 4 clips, frames_ok, vis match, 18 bones. P5 (master + FBX): wobble
  0.00021 cm, spin angle 0.00006 deg, contact z 0.0001 cm, negative control 3.03 cm; steer: hub move 0.00013 cm, angle err
  0.00003 deg (rear 0).
- UE (`verify/ue/clipcheck_ue_car.json`, pass true, RAW / COMPRESSED worst): part bones 0.0061 cm; centroid vs sidecar
  0.0069 cm, A_CarPoseOffsetY centroid y 60.0 cm (UE bone poses) = sidecar 60.0; runtime fields through the UE bone poses:
  hub_bone_cm / part_hub_cm -> hub_cm 0.0001 cm, axle_bone / steer_axis_bone / part_axle 0.00008 deg; spin runtime formula
  (hold x T(part_hub_cm) Q(part_axle, spin_sign_ue 2 pi t) T(-part_hub_cm)) vs the clip 0.0002 RAW / 0.133 cm COMPRESSED;
  steer: hub 0.01 cm, angle 0.007 deg, runtime group formula 0.016 cm; wheel circles 0.093 cm, spin angle 0.18 deg
  (COMPRESSED); WheelHub sockets 0.00012 cm, CarGun 0.0001 cm. Negative controls (must be large): T(hub) terms dropped 5.92
  cm (spin) / 9.24 cm (steer), part axle Y sign flipped 60.3 cm.

### Open (fix round)
- Spec editor (review minor 3): say that the engineering-20 log compares the UNCAPPED physical spin angle with vL t / r and
  logs the capped visual angle separately (rule 35); with k = 1 the cap still binds above ~49 m/s at 60 fps.
- Lead (nit 8): one AIRZ value (244.6 spec vs 244.55 = 50 x 4.891 here) for car config, proxy_car.json, DA_Car.AirCentroidZ.
- Nit 10, not done: the sidecars list only stage '32' (the proxy has one stage); phase 2 says if its visibility code needs
  all 5 ids. radius_cm 37.13 / 38.04 = hub z - floor is PROXY ONLY (2.5 / 1.8 cm under the fitted tread radii): DA_Car takes
  radii from the real wheels.json.
- Content/RobotJet/Car/Proxy re-imported fresh (new SKEL/SK/anim .uasset files; 2 new anims).
