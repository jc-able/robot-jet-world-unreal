# SourceArt/character: Robot Jet World character (char_export)

Built headless from the frozen v5.3 master `~/RobotUltraBlender/master/v5_rev5/master.blend`, which is read only and never saved.
Scripts: `~/RobotJetWorld/Tools/blender/char/`. Contract: `docs/SPEC.md` 1.1-1.3 and `docs/INTERFACES.md` C.

## Rebuild (each run takes under 30 s)
```
G="Tools/memgate_opt.sh run --need 6 --"
B="/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup"
M=~/RobotUltraBlender/master/v5_rev5/master.blend; C=~/RobotJetWorld/Tools/blender/char
$G $B $M --python $C/export_character.py      # RJ_Character.fbx, textures/, materials.json, burner_sockets.json
$G $B $M --python $C/export_clips.py          # clips/*.fbx + *.json, verify/_data/*.npz, verify/clips_log.json
$G $B    --python $C/verify_clips.py          # fresh factory Blender: verify/verify.json + verify/<Clip>_sheet.png
/opt/homebrew/bin/python3 $C/rules_check.py   # adds SPEC 4 rules 1/3 to verify.json
```
`rj_skeleton.py` is the shared module (v1.0; its API is documented at the top of the file). char_locomotion imports it.

## Files
| File | What |
|---|---|
| `RJ_Character.fbx` (8.2 MB) | Skeleton (691 bones) and 5 skinned meshes at the bind pose, with no animation |
| `clips/<Clip>.fbx` | Animation only (armature, no mesh), 120 fps, frame 0 = clip time 0, one key per 1/120 s |
| `clips/<Clip>.json` | Sidecar in the INTERFACES C format, plus `keys`, `centroid_space`, `ground_cm`, `fixes`, `derived_from` |
| `textures/MS_*_{basecolor,normal,mask}` | Per slot: basecolor (sRGB, copied), normal (OpenGL +Y, copied), packed mask PNG (R roughness, G metallic, B coat) |
| `materials.json` | Slot -> mesh, textures, paint roughness/coat and normal strength (jet skin = MS_Jet32, MS_S34), film constants |
| `burner_sockets.json` | Burner_L/R/C: part bone, location (cm, UE bone space), rotation (UE FRotator, socket +X = exhaust) |
| `verify/` | `verify.json`, one sheet per clip, `character_report.json`, `clips_log.json`, and `_data/` (npz used by verify) |
| `SKELETON_READY` | Announces rj_skeleton v1.0 |

### Skeleton and meshes (SPEC 1.1/1.2)
- The bone tree is `root` -> `body` -> 17 group bones in the RIG chain -> 670 part bones (one per part, named after the part, head at the part's area centroid, identity orientation). `ik_foot_l` and `ik_foot_r` sit under `root` and are non-deforming.
- `root` is at the origin, and `body` rests at (0, 0, 400) cm, so the robot stands with its soles at z = 0 and its top at 800 cm. The robot faces Blender -Y. In UE it faces +Y, so the leader mesh needs yaw -90.
- The ik_foot rest is the sole point under each robot FOOT (the mean of the sole vertices within 2 cm of its lowest point): L (99.6, -28.0, 0.0) and R (-100.4, -29.0, 0.0) cm. In clips these bones follow FOOT_L and FOOT_R rigidly.
- Meshes: SK_Robot43 (169 parts, 21,889 verts, 8 slots MS_Robot_0..7, shape key `NoseBend` = the -40 deg bend, weight = angle / -40), SK_Stage41 (MS_S41), SK_Stage42 (MS_S42), SK_Stage34 (MS_S34), SK_Jet32 (MS_Jet32). The skin is rigid (one bone per vertex, weight 1). Custom normals are kept, so import with recompute_normals off.
- FBX settings: centimetres (scale_length 0.01, apply_unit_scale, FBX_SCALE_NONE), axis_forward Y, axis_up Z, no leaf bones, all bones, mesh modifiers off, smoothing FACE. The header reads UnitScaleFactor 1.0, Up Z, Front -Y, CustomFrameRate 120.

### Clips (film frames inclusive, 120 fps)
| Clip | Film | Keys | Duration s | carrier m/s | take-off s | switch_t s | end_body pitch (UE) | take-off boundary cm |
|---|---|---|---|---|---|---|---|---|
| A_Run | 1-25 (loop) | 121 | 1.000 | 18.5 | - | - | - | - |
| A_FoldLevel_L | 522-545 | 116 | 0.958 | 20.5 | 0.343 | 0.9475 | -0.15 | 457.9 -> 400 |
| A_FoldLevel_R | 61-87 (derived) | 131 | 1.083 | 18.5 | 0.343 | 1.0308 | -0.07 | 493.1 -> 400 |
| A_FoldDive_R | 61-87 | 131 | 1.083 | 18.5 | 0.343 | 1.0308 | -69.55 | 493.1 -> 400 |
| A_FoldDive_L | 522-546 (derived) | 121 | 1.000 | 20.5 | 0.343 | 0.9475 | -61.88 | 457.9 -> 400 |
| A_JetPose | 300 (hold) | 61 | 0.5 | - | - | - | - | centroid (0,0,400) |
| A_UnfoldFall | 445-464 | 96 | 0.792 | 20.5 | (all air) | 0.3542 (robot solo 453.5) | 0 | - |
| A_FallPose | 464 (hold) | 61 | 0.5 | - | - | - | - | centroid 400 |
| A_LandRoll | 465-522 | 286 | 2.375 | 20.518 | - | - | - | touchdown 400 -> 489.5 |

- **Root (carrier rule).** `root` is keyed identity (in place). The carrier is the ground point under the visible centroid, moving at constant speed along forward. Ground phases put root z at the ground (roof 240 m, street 0). Air phases (after take-off, and all of UnfoldFall, JetPose and FallPose) put root z at the centroid minus 400 cm. `body` is RIG_WORLD relative to the carrier.
- **Anchors.** The carriers are placed so that relative centroids match at the junctions:
  - A_Run starts with its centroid over root (0, 0).
  - A_FoldLevel_L and A_FoldDive_L start like A_Run at loop frame 0.
  - A_FoldDive_R and A_FoldLevel_R start like A_Run at loop frame 12 (film 61 = loop frame 12).
  - A_UnfoldFall starts at (0, 0), matching A_JetPose.
  - A_FallPose equals the end of A_UnfoldFall.
  - A_LandRoll's carrier runs on a straight line from A_FallPose's relative centroid to A_Run's start, which makes its speed 20.518 m/s instead of 20.5 (+0.09 %). The xy jump at both of its ends is therefore 0.0 cm.
- **switch_t** is the fade edge where the last old stage hides: 544.74 (W3), 85.74 (W1), 453.5 (W2). At that moment the chain is exactly in the jet (or robot) pose.
- **end_body** is the body rotation at switch_t as a UE FRotator of the actor (+ pitch = nose up). `blender_yxz_deg` holds the raw film Euler (+x = nose down).
- **Events** come from events.json and timeline.json and the readers' notify tables:
  - Folds: `footstep` at the push touchdown; `pushoff` and `takeoff` at take-off; `fold_start` at W; `lock` one frame before ignition; `ignite`.
  - A_UnfoldFall: `unfold_start` at 0; `tuck` at 458 (film); `reach` at 458 (SPEC 2.4: the reach pose and completion, 0.5417 s). The film's events.json says reach 461; SPEC wins.
  - A_LandRoll: `touchdown` R 0; `hand_plant` 475; `shoulder_hit` 477; `roll_contact` 478 (1 frame after the shoulder, so the new INTERFACES E rule ignores it); `getup` and `plant` L 482; `footstep` 490 R, 500 L, 512 R.
  - A_Run: `footstep` L 0.0833, R 0.5833.
- **stages** are [on, off) intervals in clip seconds from the half-frame fade edges, clamped to the clip. An interval that ends at the clip end includes the last key. Every swap has a 1/24 s overlap, and a stage is visible at every 120 fps key. Hidden stages stay posed (no bone-scale hiding), so the component visibility must come from these intervals.
- **morph.NoseBend** is the weight (angle / -40) at every 1/120 s where it changes. The clip FBX has no mesh, so it carries no morph curve: ue_content must add the `NoseBend` curve from this list.
- **centroid** rows are [t, x, y, z] cm relative to root, every 1/24 s, in UE component space (Blender x, -y, z), where +y is forward.
- **foot_flat** gives the intervals where the robot FOOT's lowest vertex is within 5 cm of the ground in a ground phase.

### Game-only fixes (the film is untouched)
- (a) **Stage-34 hold.** Stage 34's A_out correction is held from the 34>32 meeting until #34 hides (85.24-85.74 and 544.24-544.74; 2 keys per fold). This removes the hidden 0.345 m snap.
- (b) **Take-off pitch ease.** The take-off pitch steps are spread over 3 frames: a smoothstep between the linear extrapolations of the curve before and after the step, centred at 69.5 and 530.5, rotating the whole robot about the visible centroid (centroid shift 0.000 cm). The largest change against the film is 5.23 deg in W1 and 2.14 deg in W3.
- (c) **Foot snap ease (481 -> 482).** FOOT_L is eased over 480-482 (65 -> 33 deg per film frame; L still plants at 482). FOOT_R is eased over 481-483 (88 -> 36 deg per frame). A shared 480-482 window pushed the right toe 24 cm into the street (probe: `Tools/blender/char/_run/footfix_probe.json`). With the per-foot windows the deepest point is the film's own -9.3 cm.

- (d) **Street -> roof lift (m1fix, Nov 27).** The street gait (film 522) sits 12.05 cm lower (relative centroid) than A_Run's roof gait. The whole posed robot (body, groups, parts, ik feet) is raised by a smoothstep offset, dz = A_Run start rel z - clip rel z = +12.047 cm:
  - A_FoldLevel_L and A_FoldDive_L: +dz at t 0, easing to 0 at the push touchdown 524 (0.0833 s). Both feet are in the air over that window (L 51.7 -> 1.4 cm, R 125-138 cm), so no planted foot moves.
  - A_LandRoll: 0 until the last foot contact of the get-up quick steps (R lifts off at film 517.0, 2.1667 s), then 0 -> +dz by the clip end (522, 2.375 s). Feet over that window: L >= 56 cm, R >= 4.4 cm (lifting off).
  - Sidecar key `lift` documents it (dz, window, foot heights). Boundaries, events, stages, morph, end_body and foot_flat are unchanged; the centroid rows change only inside the windows.

### Derived clips
- A_FoldLevel_R takes W1's chain and parts (61-87). RIG_WORLD's pitch is replaced by W3's lean profile at film t + 461 (eased per (b)), and the whole pose is rotated about the visible centroid of each sample, so the centroid track and the carrier rule are unchanged. It ends as a level jet (pitch -0.07 deg).
- A_FoldDive_L takes W3's chain (522-546) with W1's pitch profile at t - 461, by the same method. It ends at a 61.9 deg dive at switch_t.
- Their events and stage times come from their chain's window. The verify sheets show them against their untouched source: red is the source only and cyan is the derived clip only.

## Verification (`verify/verify.json`; RJ_Character.fbx and the clip FBX re-imported in a fresh factory Blender)
- **Character.** 691 bones, root `root`, robot 800.0 cm tall, NoseBend present, 12 slots with the names above.
- **Pose accuracy.** At 6 keys per clip, the largest vertex error of any visible part is at most 0.011 cm (A_FoldDive_L), against the intended pose: the film plus the fixes, with the NoseBend linear blend.
- **Frame counts.** The action range is 0..keys-1 for all 9 clips, the FBX stack is 0..duration at 120 fps, and the scene runs at 120 fps after import.
- **Visibility.** Master fade and sidecar intervals agree at every checked key.
- **Loop seam.** The A_Run seam (key 0 vs key 120) is 0.0021 cm.
- **Take-off boundaries.** The re-imported world centroid (relative centroid + carrier) stays within 0.001-0.004 cm of the master's around each take-off boundary, so the export adds no jump. The master's own second difference there, 2.3 cm (W3) and 3.8 cm (W1), is the film's take-off kick (vz 0 -> 4.5 or 6.2 m/s).
- **Cross-clip centroid (relative).** JetPose -> UnfoldFall 0 / 0 cm; UnfoldFall -> FallPose 0 / 0; FallPose -> LandRoll xy 0, z +89.54 (the swept touchdown boundary); LandRoll end -> FoldLevel_L start 0 / 0; after fix (d) A_Run end -> FoldLevel_L / FoldDive_L start and LandRoll end -> A_Run start are 0.00 / 0.00 cm, body angle 0.000 deg.
- **Junction poses (stage-43 vertices, re-imported).** Run end -> FoldLevel_L start, Run end -> FoldDive_L start and LandRoll end -> Run start: max 0.55 cm, mean 0.09 cm, mean dz 0.01 cm (was 12.38 / 12.04 / -12.04 before fix (d)). The 0.55 cm left is the gait difference.
- **Sheets.** `verify/<Clip>_sheet.png` (1368 x 780) has 6 columns (keys). The rows are the master (untouched source), the re-imported FBX, and an overlay (white = both).

## Known limits and open problems
1. **Street gait vs roof run (12 cm): fixed by (d).** The 12.05 cm offset is now baked into A_FoldLevel_L, A_FoldDive_L (start) and A_LandRoll (end); the junctions are 0.55 cm max (gait shape). The cost: over the first 0.083 s of the street folds the centroid sinks 12 cm faster than the film, and the last 0.21 s of the landing rises 12 cm.
2. **SPEC 4 rules 1 and 3 fail on the film's own centroid** (1/24 s differences, `verify.json` `rules`):
   - Folds dip 5.5 % (W3) and 6.1 % (W1) below entry in the push stance.
   - In the air the dip is 3.5-4.7 %, from the film's ±5 cm centroid wobble around the line.
   - In the landing roll, speed stays within 4.2 % of the carrier.
   - The lead should decide whether to loosen the rule's window or tolerance, or to have me zero the air-phase xy residual (rel = (0, 0, 400) in the air, blended over about 0.15 s after take-off).
3. **Feet below the ground in the film itself.** Push stances reach -13 cm (W3) and -9.7 cm (W1) after fix (b), up from -16 cm and -15 cm. A_Run reaches -6.3 cm and the landing -9.3 cm. The proxy's foot IK projects the feet to the ground.
4. **Bind pose of the clip FBX.** An animation-only FBX has no bind pose, so Blender rebuilds the clip armature's rest from frame 0. The verify script copies the clip pose onto the character armature instead. UE's skeleton-targeted animation import reads the joint curves, so this should not matter there, but importing animation-only FBX into UE is not tested here (no Unreal runs in this role). ue_content should spot-check one clip against `centroid` rows.
5. **NoseBend in UE.** The morph curve is not in the clip FBX (see above). It is exact at 0 and -40 deg and up to 4.7 cm off at mid-bend (linear blend).
6. **Mask texture.** It is computed per texel from the basecolor (ultra_shading's HSV rules on linear colour). The object-space roughness noise (scale 3 ±0.07, scale 60 ±0.05) is not baked. Masks are at most 2048 px; the basecolor and normal files are copied at native size (4K and 2K; robot 1K and 512).
7. **Robot textures.** The robot's textures are 512-1024 px (Tripo). Normal maps are OpenGL; UE needs the green channel flipped, to be checked under raking light.
