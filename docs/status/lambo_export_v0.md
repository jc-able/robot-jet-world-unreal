# lambo_export_v0: P11 v0 export of the car character on the round-8 fold (fix8B) - Sun 2026-11-29

Role: P11 v0 export (SPEC_LAMBO v2.4 2.7 / 2.8 / 2.12, 6.1 P11; lead decisions D53-D58). Branch `lambo`. Input = the
current best fold, chain `07_chain/car/fix8B`, game master `SourceArt/car/master/fix8B` (round 8b, 4 stages 43 / 41 / 34 / 32).
Owned: `07_chain/export_tools/` (+ `configs/car_r8B.json`), `Tools/blender/car/export/` (new), `SourceArt/car/export/r8B/`.
Never written: the master / chain folders, `fix9*`, `Tools/blender/car/master/`, the jet's scripts and content.

**Verdict: PASS on every P11 check of this brief** (one ⚠: the wheel axles of the Tripo tyres, item 4 below).
Commit: `a88423c` (tools, json outputs, this file; FBX / npz / blend / textures are git-ignored or not added: rebuild with the command below).

## How to re-run (one command per step; a later fold round = a new tag)
    cd ~/RobotJetWorld/Tools/blender/car/export
    zsh run_car_export.sh r8B                                   # config character clips verify (~45 s in all)
    # a new fold round, e.g. round 9 once its master exists (2 or 3 stages work the same way):
    MASTER_DIR=~/RobotJetWorld/SourceArt/car/master/fix9X CHAIN_DIR=~/MiamiBlueTransformer/07_chain/car/fix9X \
      zsh run_car_export.sh r9X snapshot config character clips verify
Steps (logs in `SourceArt/car/export/<tag>/_run/<step>.log`; Blender 5.2 `-b --factory-startup --python-exit-code 1` under
memgate 4 / 12 / 8 / 6 GB):
- `snapshot` (`snapshot_inputs.sh`): copies `car_master_p10.blend`, `p10_result.json`, `clips/*.json|npz`, `work/chain.npz`,
  `timeline_master.npz`, `chain_src.json`, the master's `rig.json` (p2_retarget chain_copy), the chain config, the chain's
  wheel seeds `fit/wheels_p3.json` and P2's `A_Run.json` into `<tag>/_input/`, writes `SHA256SUMS` and re-hashes the source
  afterwards (fails if anything changed during the copy). r8B: 26 files, master sha256 `9067e18e...87c1`.
- `config` (`make_car_config.py`, Blender on the snapshot): writes `export_tools/configs/car_<tag>.json`. Stage list = the
  master's `Stage_<id>` collections in the chain order (r8B: 43 41 34 32); robot = first, vehicle = last; meshes
  `SK_CarRobot43`, `SK_CarStage41`, `SK_CarStage34`, `SK_Car32`; slots `MS_Car<id>`, the graphite sections keep their master
  names `M_Graphite_Mech_41` / `_34`, lamp slot `MS_CarLamp`; clips = every master marker that has a sidecar; A_Run junction
  keys from `p10_result.json` (`ka0`: L 80, R 34) and the unfold sidecars' anchors (R 28, L 74); scale H = 4.891 and body
  rest 50 x H = **244.55 cm** (the master's air rule uses 244.55; the chain config rounds AIRZ_CM to 244.6: DA_Car must
  use 244.55); `verify.robot_height_cm` = H x 100 = 489.1 (E5).
- `character` (`export_character_car.py`) - `clips` (`export_clips_car.py`) - `verify` (`verify_clips_car.py`, fresh
  factory Blender, no master).
- Shared: `car_export_lib.py` (config, safety: output only under `SourceArt/car/export/`, never the jet's folders).
  The wrappers import the proven `export_tools` (rj_skeleton, char_config, wheel_fit) unchanged.

## 1. E7 (spec 2.12) - done first, jet regression identical
- `export_tools/export_clips.py:305`: `faces.npz` + `parts.json` are now ALWAYS rewritten (was: only if missing). Backup of
  the old file: `export_tools/_history/export_clips.pre_e7.py`. The car wrapper does the same (`export_clips_car.py`).
- `export_tools/char_config.py`: new optional env `RJ_CHAR_OUT` (redirects `paths.out` / `run_dir`; the game-folder guard
  still applies), so the jet regression runs with `configs/jet.json` unchanged into a scratch folder.
- Regression (`export_tools/_e7/run_e7.sh`, the RESULTS.md method, output
  `07_chain/scratch_jet_export_e7`): character (`--notex`) + all 9 jet clips + verify, compared with the proven scratch
  `07_chain/scratch_jet_export` (= the game, RESULTS.md):
  - 9 sidecars byte-identical (`cmp`); `parts.json` identical;
  - 9 clip FBX + RJ_Character.fbx identical tree by tree (`compare_fbx.py`: 83,229 elements per clip, 0 diffs, max array
    difference 0.0, IDs mapped; report `scratch_jet_export_e7/compare_e7_fbx.json`);
  - `verify/_data` 9 npz (8,079 arrays each) + `faces.npz` (670 parts): max difference 0.0;
  - `verify.json`: identical apart from timing, the sheets (run `--nosheets`) and the rules block (rules_check not run).
  The scratch FBX / npz were deleted after the comparison (164 KB of logs and json kept).

## 2. Config (`export_tools/configs/car_r8B.json`)
robot 43, vehicle 32, feet FOOT_L/R, nose null, body bone = the chain origin (see 3), materials (5.3 classes + slots + lamp
rule), sockets (wheels_car, car_guns, muzzle), clips (order, stages per clip, spec roles, missing roles), verify (tolerances,
junctions, A_Run junctions, centroid clip). Nothing is hard-coded to 4 stages: stages, meshes, slots, stage_hubs, lamp stages,
visibility checks and junction pairs all come from the master / sidecars.

## 3. Export (`SourceArt/car/export/r8B/`)
| Item | Result |
|---|---|
| Skeleton | **424 bones** = root + body + 22 groups + 398 part bones + ik_foot_l/r (expected 4 + 22 + 398); rest round-off 7.6e-6 cm; rigid skin; bind = robot pose; robot faces Blender -Y (HEAD/HOOD parts mean y -24.7 cm); car nose -Y in A_CarPose (front hubs at UE +Y 134-135 cm) |
| Part rests | the master re-parents parts with an identity parent inverse, so the rest is rebuilt with the LAB parent inverse from `chain.npz` (lab local at the stage key = mpi @ chain_mw: 0.0 on 43 / 41 / 32; stage 34's keyed pose is 0.43 chain units off its binding pose, so its bind is the binding pose, as the jet's). Without this fix the rests were off by up to 9.55 cm (chain units x H) |
| body bone | = the chain origin (TORSO world - pivot x H, identity rotation), the meaning of P2's retargeted loco clips (body = RIG_WORLD ~2 m up); the master keeps RIG_WORLD on the road. All other bones exact |
| Meshes (triangles, imported at full count, 2.7) | SK_CarRobot43 **39,148** - SK_CarStage41 **38,676** - SK_CarStage34 **38,560** - SK_Car32 **37,730** = **154,114** |
| Slots | 43: MS_Car43 + MS_CarLamp (109 faces); 41: MS_Car41 + M_Graphite_Mech_41 (8,911 faces); 34: MS_Car34 + M_Graphite_Mech_34 (12,878 faces); 32: MS_Car32 + MS_CarLamp (22 faces) |
| Lamp faces | colour rule (V >= 0.8, S <= 0.2 in sRGB HSV at 3 corners + centroid) on HOOD parts or the car's rear 12 %: robot chest lamps CR_011 / CR_013 / CR_054 (HOOD); car headlamps CV_075 (UE x +70, y +205) / CV_103 (x -72, y +202) / CV_018 (centre, y +184). **No tail-lamp faces pass the white rule** (the tail lamps are not white): B6 decides |
| Textures (`textures/`) | T_MS_Car<id>_basecolor.jpg / _normal.jpg = the master's packed Tripo images byte for byte (4096^2 JPEG; normals OpenGL, flip green at import); T_MS_Car<id>_mask.png 2048^2 (R rough, G metal, B coat) from the 5.3 classes: paint (hue 0.522 +- 0.04, sat >= the stage's p10 of its painted texels) 19-26 %, graphite 17-23 %, rim 4-8 % and tyre 1.6-3.9 % (wheel member faces rasterised from the UVs, tyre = r > 0.8 R), glass 0.5-1.7 % (ROOF faces, dark), the rest keeps the Tripo ORM (42-51 %). Paint mask vs cyan basecolor texels: 97 % overlap (alignment checked) |
| materials.json | per slot files, sizes, sha256, class percentages; graphite sections: master colour (0.214, 0.223, 0.243 linear), roughness 0.42, metallic 0.25, mask constant 5.3 graphite, the stage's own normal atlas; MS_CarLamp faces per mesh |
| Clips (`clips/`) | A_FoldDrive_L 121 keys, A_CarPose 61, A_FoldDrive_R 121, A_UnfoldRun_R 326, A_UnfoldRun_L 326; animation-only FBX, 120 fps, FBX_COMMON, root keyed identity; carrier = the master's root (vs the master npz <= 0.0011 cm after the timeline offset) |
| Sidecars | the master's sidecar unchanged (phases, boundaries, **stages intervals, stage_fade** (ramps + solid_keys_t), events, centroid, foot_flat, takeoff_vz_cms, air, ...) + an `export` block (tag, master sha256, frames, carrier check, body rule, bones) |
| Spec roles | FoldLevelL/R + FoldDiveL/R -> A_FoldDrive_L/R, JetPose -> A_CarPose, UnfoldRun -> A_UnfoldRun_L/R. **Missing in the master: A_UnfoldFall** (2.11 air unfold). Not transform roles (P12): Idle, Walk, Run, falls, landings, punches, ShootAim |

### wheels.json (2.7 schema, version 3)
- RUNTIME (UE bone space of the wheel group bone, posed at the A_CarPose hold): `hub_bone_cm` (|.| <= 1.1 cm: the group
  pivots are the hubs), `axle_bone` (car's left), `steer_axis_bone`, `radius_cm`, `width_cm`, `spin_sign_ue` -1, `steer`
  (front), `bone`, `group`. CHECK-ONLY (component space, ground root rule = A_CarPose's own carrier, z 0): `hub_cm`,
  `contact_cm`, `axle_ue`, `steer_axis_ue`, `hub_cm_blender`, `axle_blender`; `sign_check` ok on all four.
- Car: wheelbase 272.2 cm, track 174.3 / 173.7 cm; radius (centre-tread p99) FL 36.28, FR 37.31, RL 38.70, RR 38.82 cm
  (`radius_max_cm` 37.02-40.25 kept: the largest radial distance follows single Tripo spikes, up to 1.5 cm on RR);
  width 32.9-43.7 cm.
- `stage_hubs` for **every stage present (43, 41, 34, 32)** x 4 wheels: hub_bone_cm / axle_bone at that stage's fitted pose,
  and per wheel PART bone inside the measured cylinder (1.15 R, W/2 + 1.5 cm) `part_hub_cm` / `part_axle` (part bone
  space). Seeds = the chain's tyre parts (`wheels_p3.json` "after"); spun parts e.g. FWHEEL_L 32: CV_008 + CV_020, 43: CR_002,
  41: C1_000, 34: C3_002 + C3_028 + C3_114. Parts of a wheel group outside the cylinder are listed `group_parts_not_spun`
  (34 FWHEEL_R C3_118, 41 RWHEEL_R C1_068); no part of another group lies inside any cylinder. Mid-stage axle signs agree
  with the car stage's (dot > 0 in group bone space).
- `k_spokes` = **null** (the runtime uses k = 40): the symmetry search k = 2..40 on the car rims (r < 0.8 R) finds no
  self-map within 3 mm (best: k 40 at 4.6-5.0 cm max / 2.9-3.3 cm p95).

### sockets.json
- `CarGun_L` / `_R` on HOOD at the front intakes (rule: x = +-0.55 x half the car width, z = 0.35 x the car height, 2 cm in
  front of the front surface): component (+-64.75, 242.1 / 240.7, 44.6) cm; rotation from the HOOD pose at the hold
  (pitch 51.34, yaw -90, roll -180). B6 / phase 6 may move them.
- `Muzzle_R` on FOREARM_R: the jet's recipe x H / 8 (0.611) in the bind pose (fist end + 25 cm, 54.6 cm out to the robot's
  right): (-45.0, 41.1, -116.8) cm, pitch -69.9, yaw 105.6; `BlasterScale` 0.611. Re-check at A_ShootAim_R frame 0 (P12).
- `WheelHub_<wheel>` debug sockets at hub_bone_cm.

## 4. Verify (`verify/verify.json`, fresh factory Blender, anim_offset 0)
| Check | Pass line | Result |
|---|---|---|
| Round trip, visible-part vertices, 6 keys per clip | <= 0.02 cm | **PASS**, worst per clip: FoldDrive_L 0.0012, CarPose 0.0004, FoldDrive_R 0.0086, UnfoldRun_R 0.0059, UnfoldRun_L 0.0062 cm; frames 0..keys-1 on all; 424 bones |
| Sidecar stages vs master at the 6 keys | equal | PASS. On every key: 6 keys per transform clip differ = the first and last key of each 5-key swap overlap, where `stage_fade` draws the incoming / outgoing stage at 1/3 (the exporter's fade >= 0.5 rule calls it hidden). The runtime uses the sidecar's intervals + stage_fade, so this is expected |
| Junctions (shape, centroid aligned) | <= 1 cm | **PASS**: A_Run k80 -> FoldDrive_L 0.0007; A_Run k34 -> FoldDrive_R 0.0007; FoldDrive_L end -> CarPose 0.005; FoldDrive_R end -> CarPose 0.060; CarPose -> UnfoldRun_R / _L 0.360 / 0.361; UnfoldRun_R end -> A_Run k28 0.005; UnfoldRun_L end -> A_Run k74 0.007 cm. Root space: the fold ends in the AIR (root = centroid - 244.55), A_CarPose is a GROUND clip: the root-space step is 186.17 cm in z (= 244.55 - 58.38, the air rule), by design |
| Wheels P5 (part bones spun 0..360 about stage_hubs, runtime formula, 121 samples on the hold, 61 per stage at the bind) | <= 0.5 cm | **PASS: worst 0.00087 cm** over 4 stages x 4 wheels (1,134-2,399 vertices each); vs the runtime formula <= 0.00034 cm |
| bone_space unit test on posed bones (A_CarPose) | - | part_hub_cm -> hub_cm <= 0.0004 cm, part_axle <= 0.052 deg; hub_bone_cm <= 0.0003 cm, axle_bone <= 0.069 deg |
| contact_cm.z in A_CarPose | 0 +- 1 cm | **PASS**: FL +0.56, FR +0.97, RL -0.27, RR -0.95 cm (same through the FBX); lowest tyre vertex 0.000-0.006 cm (the master seats the tyres on z 0) |
| ⚠ independent axle check (tread points rotated about the axle, distance to the tyre surface, p95 at 5 / 30 / 90 / 180 deg) | - | FL 0.5 / 1.0 / 2.0 / 1.1, FR 1.1 / 1.8 / 2.5 / 3.1, RL 1.6 / 5.0 / 7.0 / 3.6, RR 2.6 / 5.4 / 2.7 / 2.1 cm. The fitted axles show 3.9-6.8 deg of "camber". Either the Tripo tyres are not surfaces of revolution or the fit axle is a few degrees off; a self-map optimiser (4 params, BVH) did not converge to a better axle (tried, not adopted). A wrong axle would make the spinning tyre wobble by ~r x tilt (2-4 cm). **Open: look at the spin in UE (P13) / a revolved replacement tyre if it shows** |
| CarGun sockets in A_CarPose | +X = forward, +Z = up within 0.1 deg | **PASS**: 0.00000 / 0.00001 deg, location vs component 0.0001 cm |

### Centroid sign (D46; spec 2.12 centroid row; seam `bSidecarYIsUE`), measured on A_FoldDrive_L
The sidecar centroid is written in UE component space (Blender x, **-y**, z: +Y = forward). Measured on the re-imported FBX
(visible-surface centroid, Blender armature axes): t 0.000 s sidecar y **-3.65** cm, FBX Blender y **+3.648** -> UE y
-3.648; t 0.167 s sidecar y **+2.41**, Blender y -2.278 -> UE y +2.278; the sign agrees with UE y on every lead-in row
(sidecar y = 0 from t 0.375: the D46 bridging; the visible centroid there moves up to 8.1 cm at the swaps). So the car's
sidecar y must be read **as it is**: `DA_Car.bSidecarYIsUE = true` (`RJCharacter.cpp:518 SidecarY`), never the jet's
`false` (the jet's double flip E1). Phase 4 should still run the 2.12 C++ `CentroidWorld()` vs UE bone-pose check (P13).

## Jet guard
`git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` empty before and after. No jet script,
content, Source, Config or test file touched; no Unreal run (P13 is a later step); no paid API.

## Disk
`SourceArt/car/export/r8B/` 141 MB (snapshot 38 MB, clips 37 MB, verify data 36 MB, textures 21 MB, FBX 8 MB). Probe scripts
and preview images were deleted. Free: 63 GB.

## Open
1. A_UnfoldFall is missing in the master (2.11 air unfold; master owner).
2. Wheel axles of the Tripo tyres (item 4 above): check the spin wobble in UE; if it shows, a revolved tyre per wheel or a
   better axle (e.g. sidewall-plane normal) in the exporter.
3. Tail lamps: no white tail-lamp faces; B6 to name them (colour rule or part list in the config).
4. CarGun / Muzzle_R positions are rule-based v0 placements (phase 6 / P12 re-check).
5. AIRZ: one value 244.55 for DA_Car.AirCentroidZ (the chain config says 244.6).
6. A_UnfoldRun_* sidecars mark the whole clip as one ground phase although it is a hop (D55); `A_CarPose` is `loop: true`
   (A_JetPose / the proxy: false). Both are the master's choices, left unchanged; phase 4 reads them.
7. Not done here (later steps): UE import + clipcheck (P13), retargets (P12), the C++ centroid check.
